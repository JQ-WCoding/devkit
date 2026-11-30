"""Collect language-neutral evidence for a repository's check commands (lint, type, build, test). Runs nothing.

Usage: python3 -I discover.py <repo root>
Output (Markdown): files at the top of the tree, command lines from CI and pipeline files, shell blocks from docs,
and files in script folders. It names no language, package manager or build tool: the reader opens the files that
define builds, packages or tasks and infers the commands from them.
Requires: Python 3.8+. Inside a git repository the file list honors .gitignore.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_FILES = 20000
ROOT_FILES = 60
PER_DIR = 20
CI_LINES = 25
CI_TOTAL = 150
DOC_LINES = 20
DOC_TOTAL = 100
CI_PATH = re.compile(r'(?i)(^|[/._-])(ci|pipelines?|workflows?|builds?)([/._-]|$)')
SCRIPT_DIRS = {'scripts', 'script', 'bin', 'tools', 'tasks', 'hack', 'dev', 'ci'}
SHELL_FENCE = {'', 'sh', 'bash', 'shell', 'zsh', 'fish', 'console', 'shell-session', 'terminal',
               'powershell', 'ps1', 'pwsh', 'ps', 'cmd', 'bat', 'batch'}
FENCE = re.compile(r'^\s*(`{3,}|~{3,})\s*([\w+-]*)')
YAML_CMD = re.compile(r'^(-\s*)?(run|script|before_script|after_script|command|commands|cmd)\s*:\s*(.*)$')
GROOVY_SH = re.compile(r'\b(sh|bat|pwsh|powershell)\s*\(?\s*(?:script\s*:\s*)?(\'\'\'|"""|\'|")(.+?)\2')


def list_files(root):
    """Repo-relative paths: git's tracked plus untracked-not-ignored files, else a plain walk (without .git)."""
    try:
        p = subprocess.run(['git', '-C', str(root), 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                           capture_output=True, timeout=60)
        if p.returncode == 0:
            names = sorted({n for n in p.stdout.decode('utf-8', 'replace').split('\0') if n})
            return [Path(n) for n in names if (root / n).is_file()][:MAX_FILES]
    except (OSError, subprocess.TimeoutExpired):
        pass
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != '.git')
        files += [Path(dirpath, n).relative_to(root) for n in sorted(filenames)]
        if len(files) >= MAX_FILES:
            break
    return files[:MAX_FILES]


def read(root, rel):
    try:
        return (root / rel).read_bytes().decode('utf-8', 'replace')
    except OSError:
        return ''


def file_tree(files):
    out = ['## Files (top of the tree)', '']
    root_files = [f for f in files if len(f.parts) == 1]
    out += [f'- `{f}`' for f in root_files[:ROOT_FILES]]
    if len(root_files) > ROOT_FILES:
        out.append(f'- … {len(root_files) - ROOT_FILES} more root files')
    by_top = {}
    for f in files:
        if len(f.parts) > 1:
            by_top.setdefault(f.parts[0], []).append(f)
    for top, items in sorted(by_top.items()):
        children = {}
        for f in items:
            key = f.parts[1] + ('/' if len(f.parts) > 2 else '')
            children[key] = children.get(key, 0) + 1
        names = sorted(children, key=lambda k: (k.endswith('/'), k))
        shown = ', '.join(f'`{k}` ({children[k]})' if k.endswith('/') else f'`{k}`' for k in names[:PER_DIR])
        more = f' … {len(names) - PER_DIR} more' if len(names) > PER_DIR else ''
        out.append(f'- `{top}/` ({len(items)} files): {shown}{more}')
    return out


def capped(blocks, total, title):
    """blocks: (file, lines). Keep whole files' lines until the total is reached, then name the rest."""
    out, used, skipped = [], 0, []
    for f, lines in blocks:
        if used >= total:
            skipped.append(str(f))
            continue
        out.append(f'- `{f}`')
        out += [f'  - `{l}`' for l in lines[:total - used]]
        used += len(lines)
    if skipped:
        out.append(f'- not shown ({len(skipped)} more files; open them if needed): ' + ', '.join(f'`{s}`' for s in skipped[:30]))
    return ['', title, ''] + (out or ['- none found'])


def ci_lines(text):
    cmds, block, block_indent = [], False, 0
    for line in text.splitlines():
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if block:
            if not stripped:
                continue
            if indent > block_indent and not (stripped.endswith(':') and not stripped.startswith('-')):
                cmds.append(re.sub(r'^-\s*', '', stripped))
                continue
            block = False
        m = YAML_CMD.match(stripped)
        if m:
            value = m.group(3).strip()
            if value in ('', '|', '>', '|-', '>-', '|+', '>+'):
                block, block_indent = True, indent
            elif value != '[]':
                cmds.append(value.strip('[]').strip())
            continue
        for g in GROOVY_SH.finditer(line):
            cmds.append(g.group(3).strip())
    return [c for c in dict.fromkeys(cmds) if c and not c.startswith('#')][:CI_LINES]


def ci_section(root, files):
    blocks = []
    for f in files:
        is_yaml = f.suffix.lower() in ('.yml', '.yaml')
        in_root_dot_dir = len(f.parts) > 1 and f.parts[0].startswith('.')
        if f.name.lower().startswith('jenkinsfile') or (is_yaml and (CI_PATH.search(str(f)) or in_root_dot_dir)):
            lines = ci_lines(read(root, f))
            if lines:
                blocks.append((f, lines))
    return capped(blocks, CI_TOTAL, '## Command lines in CI and pipeline files')


def shell_blocks(text):
    lines, inside, keep, fence = [], False, False, ''
    for line in text.splitlines():
        m = FENCE.match(line)
        if m and not inside:
            inside, fence, keep = True, m.group(1)[0], m.group(2).lower() in SHELL_FENCE
            continue
        if inside and line.strip().startswith(fence * 3):
            inside = False
            continue
        if inside and keep and line.strip() and not line.strip().startswith('#'):
            lines.append(re.sub(r'^\s*[$>]\s+', '', line).strip())
    return [l for l in dict.fromkeys(lines) if not l.startswith(('{', '[', '<', '"'))][:DOC_LINES]


def docs_section(root, files):
    docs = [f for f in files if f.suffix.lower() in ('.md', '.markdown') and len(f.parts) <= 2]
    docs.sort(key=lambda f: (len(f.parts), str(f)))
    blocks = [(f, lines) for f in docs for lines in [shell_blocks(read(root, f))] if lines]
    return capped(blocks, DOC_TOTAL, '## Shell blocks in docs (root and first-level folders)')


def scripts_section(root, files):
    hits = [f for f in files if (len(f.parts) > 1 and f.parts[0].lower() in SCRIPT_DIRS)
            or (len(f.parts) == 1 and os.access(root / f, os.X_OK))]
    more = [f'- … {len(hits) - 60} more'] if len(hits) > 60 else []
    return ['', '## Script folders and executable root files', ''] + ([f'- `{f}`' for f in hits[:60]] or ['- none found']) + more


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    root = Path(argv[1]).expanduser().resolve()
    if not root.is_dir():
        print(f'not a repository root: {root}', file=sys.stderr)
        return 2
    files = list_files(root)
    out = [f'# Check-command evidence: {root}', '',
           'Evidence only; nothing was run or chosen. Open the files that define builds, packages, tasks or CI, '
           'infer lint / type / build / test commands with their evidence, and confirm them with the user before '
           'running any that are not in the repo rules.', '']
    out += file_tree(files) + ci_section(root, files) + docs_section(root, files) + scripts_section(root, files)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
