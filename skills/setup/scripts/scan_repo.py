"""Collect a repository fingerprint (layout, conventions, history) as the starting point for pinpoint analysis. Never modifies files.

Usage: python3 -I scan_repo.py <repo root> [--since <YYYY-MM-DD | commit>] [--out <result.json>]
- stdout: human-readable summary (Markdown). --out writes the full result as JSON.
- --since limits history items (fix commits, hotspots, doc commits) to after that point (update mode).
It names no language, framework or tool: every signal is language-neutral (file names and layout, text shape,
names one file uses from another, quoted paths, URL schemes, comments, Git history). Read the build, package,
task and config files the Layout shows to settle the stack.
Requires: Python 3.8+. Inside a git repository the file list honors .gitignore; outside one, only Git items are skipped
and the root .gitignore's plain folder names are skipped.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Cap the number of files read so even very large repos finish in 1-2 minutes
MAX_WALK_FILES = 40000
MAX_READ_FILES = 15000
MAX_READ_BYTES = 1024 * 1024
STYLE_SAMPLE_PER_EXT = 300
STYLE_EXTS = 12
LAYOUT_ROOT_FILES = 60
LAYOUT_PER_DIR = 20
# Fix-commit hotspots matter for recent history, so look at this many commits only
HISTORY_LIMIT = 600

# Binary and media formats: not conventions, never read
ASSET_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.woff', '.woff2', '.ttf', '.eot',
              '.otf', '.rels', '.map', '.lock', '.DS_Store', '.pdf', '.zip', '.jar', '.class', '.mp4', '.mp3'}
# Prose formats: their quoted paths and words are not code references
PROSE_EXTS = {'.md', '.markdown', '.rst', '.txt', '.adoc', '.html', '.htm'}
# Data and config formats (by format, not by tool); also files whose name says config or settings, and .env files
CONFIG_EXTS = {'.yml', '.yaml', '.json', '.toml', '.ini', '.properties', '.conf', '.cfg', '.env', '.xml'}
CONFIG_NAME = re.compile(r'(?i)(^\.env|config|settings)')
CI_PATH = re.compile(r'(?i)(^|[/._-])(ci|pipelines?|workflows?|builds?)([/._-]|$)')
SCHEMA_DIR = re.compile(r'(?i)^(migrations?|migrate|schemas?|db|database|ddl|entities|entity|models?|changelogs?|changesets?)$')
INIT_SQL = re.compile(r'(?i)^(schema|data|init|seed)[\w-]*\.sql$')
VERSION_FILE = re.compile(r'(?i)(version|toolchain|sdkmanrc)')
URL_SCHEME = re.compile(r'\b([a-z][a-z0-9+.-]{1,20})://')
WEB_SCHEMES = {'http', 'https', 'ws', 'wss', 'file', 'ftp'}
PORT = re.compile(r'''(?i)["']?\b(?:[\w.-]*[._-])?port["']?\s*[:=]\s*["']?(\d{2,5})\b''')
PORT_MAP = re.compile(r'''^\s*-\s*["']?(\d{2,5}:\d{2,5})["']?\s*$''', re.M)
PROXY_TARGET = re.compile(r'target\s*:\s*[\'"]([^\'"]+)[\'"]')
STYLE_CONFIG = re.compile(r'(?i)(lint|fmt|format|style|editorconfig)')
WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
MEMBER_CALL = re.compile(r'\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*\(')
PATH_LITERAL = re.compile(r'''['"`](/[A-Za-z][\w-]*(?:/[\w{}:.-]+){1,4})['"`]''')

SECRET_IN_URL = re.compile(r'//[^/@\s]+@')
AI_CONFIG = ['CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md', 'AGENTS.local.md', '.cursorrules',
             '.windsurfrules', '.github/copilot-instructions.md', 'CONTRIBUTING.md', 'README.md',
             '.editorconfig']
# Warning marks left by authors are traces of incidents and pitfalls (S3 candidates). Korean markers stay so Korean repos still match
WARN_MARK = re.compile(r'(주의|반드시|금지|하지 말 것|하지 않는다|절대|IMPORTANT|WARNING|CAUTION|HACK|FIXME|XXX|'
                       r"[Dd]on't|[Dd]o not|[Mm]ust not|[Nn]ever |[Nn]eeds to stay|[Kk]eep in sync|[Cc]areful)")
# Defect-fix commits use verbs other than 'fix' too (Prevent HTTP 500…, Validate…, Mitigate…); Korean verbs match Korean repos
FIX_SUBJECT = re.compile(r'^(fix|hotfix|revert|prevent|validate|mitigate|handle|correct|resolve|avoid|guard)\b|\bfix(es|ed)?\b|^Revert |버그|오류 수정|장애|방지', re.I)
CONVENTIONAL = re.compile(r'^(\w+)(?:\(([^)]+)\))?!?: ?(.+)$')
HANGUL = re.compile(r'[가-힣]')
SECRET_KEY = re.compile(r'(?i)^\s*["\']?([\w.-]*(password|passwd|pwd|(?<![a-z])pass(?![a-z])|secret|api[_-]?key|access[_-]?key|token|private[_-]?key)[\w.-]*)["\']?\s*[:=]\s*["\']?([^\s"\'#,]+)')
# Skip keys that hold a name or format rather than a secret (tokenName, secretHeader, ...)
NAME_LIKE_KEY = re.compile(r'(?i)(name|header|type|url|uri|path|expire[sd]?|expiration|validity|length|prefix|enabled)$')
# ${VAR:default} / ${VAR:-default}: a plaintext default is also a secret left in the repo
ENV_DEFAULT = re.compile(r'^\$\{[\w.-]+:-?([^}]*)\}')
PLACEHOLDER = re.compile(r'^(\$\{|<|\{\{|%|changeme|change-me|your[_-]|xxx|\*+$|null$|none$|true$|false$|""$|\'\'$)', re.I)
# Archive or old-code folders; flagged in fix hotspots so they are not used as evidence
ARCHIVE_DIR = re.compile(r'(^|/)(archive|archived|old|deprecated|legacy|backup)(/|$)', re.I)

def run(cmd, cwd):
    try:
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120,
                             encoding='utf-8', errors='replace')
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def ignored_dirs(root):
    """Plain folder names from the root .gitignore, used only when git cannot list the files."""
    names = {'.git'}
    try:
        for line in (root / '.gitignore').read_text(errors='replace').splitlines():
            line = line.strip().strip('/')
            if line and not line.startswith(('#', '!')) and not re.search(r'[*?\[/]', line):
                names.add(line)
    except OSError:
        pass
    return names


def walk(root):
    out = run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], root)
    if out is not None:
        files = [Path(n) for n in sorted(set(out.split('\0'))) if n and (root / n).is_file()]
        return files[:MAX_WALK_FILES], len(files) > MAX_WALK_FILES
    skip, files = ignored_dirs(root), []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip)
        for name in sorted(filenames):
            files.append(Path(dirpath, name).relative_to(root))
            if len(files) >= MAX_WALK_FILES:
                return files, True
    return files, False


def read(root, rel):
    path = root / rel
    try:
        if path.stat().st_size > MAX_READ_BYTES:
            return None
        return path.read_bytes().decode('utf-8', errors='replace')
    except OSError:
        return None


def is_text(root, rel):
    if rel.suffix in ASSET_EXTS:
        return False
    try:
        with open(root / rel, 'rb') as f:
            return b'\0' not in f.read(4096)
    except OSError:
        return False


def is_config(rel):
    return rel.suffix.lower() in CONFIG_EXTS or bool(CONFIG_NAME.search(rel.name))


def scan_layout(files):
    """Root files in full and, per top-level folder, its direct children (folders with file counts)."""
    root_files = [str(f) for f in files if len(f.parts) == 1]
    dirs = {}
    for f in files:
        if len(f.parts) > 1:
            children = dirs.setdefault(f.parts[0], Counter())
            children[f.parts[1] + ('/' if len(f.parts) > 2 else '')] += 1
    tops = []
    for top, children in sorted(dirs.items()):
        names = sorted(children, key=lambda k: (k.endswith('/'), k))
        tops.append({'path': top + '/', 'files': sum(children.values()),
                     'children': [[k, children[k]] for k in names[:LAYOUT_PER_DIR]], 'more': max(0, len(names) - LAYOUT_PER_DIR)})
    return {'root_files': root_files[:LAYOUT_ROOT_FILES], 'root_files_more': max(0, len(root_files) - LAYOUT_ROOT_FILES),
            'dirs': tops}


def scan_ci(root, files):
    ci = [f for f in files if f.name.lower().startswith('jenkinsfile') or (
        f.suffix.lower() in ('.yml', '.yaml') and (CI_PATH.search(str(f)) or (len(f.parts) > 1 and f.parts[0].startswith('.'))))]
    detail = {}
    for f in ci:
        text = read(root, f) or ''
        lines = [l.strip() for l in text.splitlines()
                 if re.search(r'\b(only|except|rules|if|branches|when|stage|stages|on)\s*:', l)]
        if lines or CI_PATH.search(str(f)):
            detail[str(f)] = lines[:12]
    return detail


def scan_db(root, files):
    sql = [f for f in files if f.suffix.lower() == '.sql']
    schema_dirs = Counter()
    for f in files:
        for i, part in enumerate(f.parts[:-1]):
            if SCHEMA_DIR.match(part):
                schema_dirs['/'.join(f.parts[:i + 1])] += 1
                break
    schemes = Counter()
    for f in files:
        if is_config(f) and len(f.parts) <= 4:
            for s in set(URL_SCHEME.findall(read(root, f) or '')):
                if s not in WEB_SCHEMES:
                    schemes[s] += 1
    return {'sql_files': len(sql), 'sql_dirs': Counter(str(f.parent) for f in sql).most_common(8),
            'init_scripts': sorted(str(f) for f in sql if INIT_SQL.match(f.name))[:10],
            'schema_dirs': schema_dirs.most_common(10), 'url_schemes_in_config': dict(schemes.most_common(10))}


def scan_ai_config(root, files):
    names = set(map(str, files))
    present = [f for f in AI_CONFIG if (root / f).exists()]
    claude = root / '.claude'
    detail = {}
    if claude.is_dir():
        detail['.claude/agents'] = sorted(p.stem for p in (claude / 'agents').glob('*.md'))
        detail['.claude/skills'] = sorted(p.parent.name for p in (claude / 'skills').glob('*/SKILL.md'))
        detail['.claude/settings'] = sorted(p.name for p in claude.glob('settings*.json'))
    for d in ('docs/rules', '.cursor/rules', 'docs/guide', 'docs/conventions'):
        if (root / d).is_dir():
            detail[d] = sorted(p.name for p in (root / d).iterdir() if p.is_file())[:30]
    gitignore = (root / '.gitignore')
    ignored = []
    if gitignore.exists():
        for line in gitignore.read_text(errors='replace').splitlines():
            if re.search(r'CLAUDE|\.claude|AGENTS|\.codex|\.cursor|docs', line):
                ignored.append(line.strip())
    docs_top = sorted({str(f).split('/')[1] for f in files if str(f).startswith('docs/') and len(f.parts) > 1})
    tracked = run(['git', 'ls-files', 'docs'], root)
    docs_tracked = len(tracked.splitlines()) if tracked is not None else None
    return {'present': present, 'detail': detail, 'gitignore_lines': ignored, 'docs_tracked': docs_tracked,
            'docs_top': docs_top[:40], 'has_mcp_json': '.mcp.json' in names or (root / '.mcp.json').exists()}


def indent_of(text):
    """Estimate a file's indent unit: 'tab' | 2 | 4 | other number | None."""
    tabs, widths = 0, Counter()
    prev = 0
    for line in text.splitlines()[:400]:
        if not line.strip():
            continue
        lead = len(line) - len(line.lstrip(' \t'))
        if line.startswith('\t'):
            tabs += 1
            continue
        if lead and lead != prev:
            widths[abs(lead - prev)] += 1
        prev = lead
    if tabs > sum(widths.values()):
        return 'tab'
    for w, _ in widths.most_common():
        if w in (2, 4, 3, 8):
            return w
    return None


def scan_style_and_code(root, files):
    texts = [f for f in files if is_text(root, f)]
    by_ext = defaultdict(list)
    for f in texts:
        if f.suffix:
            by_ext[f.suffix].append(f)
    code_exts = [e for e, _ in sorted(by_ext.items(), key=lambda kv: -len(kv[1])) if e not in PROSE_EXTS][:STYLE_EXTS]
    style, words, bodies = {}, {}, {}
    read_count = 0
    path_shapes, warn_hits, warn_count = defaultdict(Counter), [], Counter()
    for ext in code_exts:
        crlf, indents = 0, Counter()
        for i, rel in enumerate(by_ext[ext]):
            if read_count >= MAX_READ_FILES:
                break
            text = read(root, rel)
            read_count += 1
            if text is None:
                continue
            if i < STYLE_SAMPLE_PER_EXT:
                if '\r\n' in text:
                    crlf += 1
                indents[str(indent_of(text))] += 1
            words[rel] = set(WORD.findall(text))
            if not is_config(rel):
                bodies[rel] = text
            for lit in set(PATH_LITERAL.findall(text)):
                path_shapes[lit.split('/')[1]][lit] += 1
            for n, line in enumerate(text.splitlines(), 1):
                m = WARN_MARK.search(line)
                if m and len(line) < 300 and re.match(r'\s*(//|#|\*|/\*|--|<!--|{/\*|;|%|\')', line):
                    warn_count[m.group(1)] += 1
                    if len(warn_hits) < 60:
                        warn_hits.append(f'{rel}:{n}: {line.strip()[:140]}')
        style[ext] = {'files': len(by_ext[ext]), 'sampled': min(len(by_ext[ext]), STYLE_SAMPLE_PER_EXT),
                      'crlf_files': crlf, 'indent': dict(indents.most_common(4))}
    internal, calls = internal_references(words, bodies)
    configs = sorted(str(f) for f in files if STYLE_CONFIG.search(f.name) and len(f.parts) <= 2)
    shapes = {seg: c.most_common(3) for seg, c in sorted(path_shapes.items(), key=lambda kv: -sum(kv[1].values()))[:15]}
    return {
        'style': style, 'style_configs': configs, 'internal_modules': internal, 'internal_calls': calls,
        'path_literals': shapes, 'warning_comments': {'counts': dict(warn_count.most_common()), 'samples': warn_hits},
    }


def internal_references(words, bodies):
    """Files whose name other files use as a word (shared modules), and receiver.method( calls on such names."""
    stems = defaultdict(list)
    for rel in bodies:
        if len(rel.stem) >= 4 and WORD.fullmatch(rel.stem):
            stems[rel.stem].append(rel)
    users = Counter()
    for stem, defs in stems.items():
        if len(defs) > 2:
            continue
        users[stem] = sum(1 for rel, ws in words.items() if rel not in defs and stem in ws)
    same_ext = Counter(rel.suffix for rel in bodies)
    internal = [(str(stems[s][0]), n) for s, n in users.most_common(60)
                if n and n < max(3, same_ext[stems[s][0].suffix] * 0.6)][:30]
    known = {s.lower() for s, _ in users.items() if users[s]}
    calls = Counter()
    for rel, text in bodies.items():
        for recv, meth in {(a, b) for a, b in MEMBER_CALL.findall(text)}:
            if recv.lower() in known or recv.lower().lstrip('_') in known:
                calls[f'{recv}.{meth}'] += 1
    return internal, calls.most_common(30)


def scan_env(root, files):
    """Runtime facts (version files, ports, profiles, proxies) and locations of plaintext secrets in tracked config
    files. Secret values are never output."""
    versions, ports, proxies, profiles, secrets = {}, [], [], set(), []
    for f in files:
        if len(f.parts) == 1 and VERSION_FILE.search(f.name):
            try:
                if (root / f).stat().st_size < 300:
                    versions[str(f)] = ((root / f).read_text(errors='replace').strip().splitlines() or [''])[0][:60]
            except OSError:
                pass
    configs = [f for f in files if is_config(f) and len(f.parts) <= 4 and f.suffix not in ASSET_EXTS]
    variants = defaultdict(set)
    for f in configs:
        m = re.match(r'^(\.?[\w]+)[.-]([\w]+)$', f.stem if f.suffix else f.name)
        if m:
            variants[(str(f.parent), m.group(1), f.suffix)].add(m.group(2))
    for (parent, base, suffix), names in variants.items():
        plain = Path(parent, base + suffix)
        if len(names) >= 2 or plain in configs:
            profiles.update(names)
    tracked = set((run(['git', 'ls-files'], root) or '').splitlines())
    for f in configs:
        text = read(root, f) or ''
        for v in list(dict.fromkeys(PORT.findall(text) + PORT_MAP.findall(text)))[:5]:
            ports.append(f'{f}: {v}')
        for t in list(dict.fromkeys(PROXY_TARGET.findall(text)))[:5]:
            proxies.append(f'{f}: {SECRET_IN_URL.sub("//", t)}')
        if (not tracked or str(f) in tracked) and not f.name.endswith(('.example', '.sample', '.template')):
            for n, line in enumerate(text.splitlines(), 1):
                sm = SECRET_KEY.match(line)
                if not sm or NAME_LIKE_KEY.search(sm.group(1)):
                    continue
                value = sm.group(3)
                default = ENV_DEFAULT.match(value)
                where = ''
                if default:
                    value, where = default.group(1), '(default · may be a dev value)'
                if value and not PLACEHOLDER.match(value) and len(value) >= 4:
                    secrets.append(f'{f}:{n} `{sm.group(1)}`{where}')
    return {'versions': versions, 'ports': ports[:20], 'proxy_targets': proxies[:10],
            'profiles': sorted(profiles), 'tracked_plain_secrets': secrets[:30]}


def scan_git(root, since):
    if run(['git', 'rev-parse', '--is-inside-work-tree'], root) is None:
        return {'available': False}
    remotes = sorted({SECRET_IN_URL.sub('//', l.split()[1]) for l in (run(['git', 'remote', '-v'], root) or '').splitlines() if l.split()})
    host_kind = 'gitlab' if any('gitlab' in r for r in remotes) else 'github' if any('github' in r for r in remotes) \
        else 'bitbucket' if any('bitbucket' in r for r in remotes) else ('other' if remotes else 'none')
    if host_kind in ('other', 'none'):
        # If the remote URL doesn't tell, infer the host from the CI config
        if (root / '.gitlab-ci.yml').exists():
            host_kind = 'gitlab (inferred from CI config)'
        elif (root / '.github' / 'workflows').is_dir():
            host_kind = 'github (inferred from CI config)'
    remote_names = set((run(['git', 'remote'], root) or '').split())
    branches = [b for b in (run(['git', 'branch', '-a', '--format=%(refname:short)'], root) or '').split()
                if b not in remote_names and not b.endswith('/HEAD')]
    rng = []
    if since:
        # With a bare date git uses the current time of day and drops same-day commits, so pin it to midnight
        rng = [f'--since={since}T00:00:00'] if re.match(r'\d{4}-\d{2}-\d{2}$', since) else [f'{since}..HEAD']
    log = run(['git', 'log', '--no-merges', f'-n{HISTORY_LIMIT}', '--date=short', '--name-only',
               '--format=%x1e%h%x1f%ad%x1f%s%x1f%b%x1d'] + rng, root) or ''
    commits = []
    for chunk in log.split('\x1e')[1:]:
        head, _, names = chunk.partition('\x1d')
        h, d, s, b = (head.split('\x1f') + ['', '', '', ''])[:4]
        commits.append({'hash': h, 'date': d, 'subject': s, 'body': b,
                        'files': [n for n in names.strip().splitlines() if n]})
    types, scopes, trailers = Counter(), Counter(), Counter()
    conv = hangul = 0
    hot_files, hot_dirs, churn = Counter(), Counter(), Counter()
    fixes, doc_commits = [], []
    for c in commits:
        m = CONVENTIONAL.match(c['subject'])
        if m:
            conv += 1
            types[m.group(1)] += 1
            if m.group(2):
                scopes[m.group(2)] += 1
        if HANGUL.search(c['subject']):
            hangul += 1
        for t in re.findall(r'^([A-Z][\w-]+-by):', c['body'], re.M):
            trailers[t] += 1
        for f in c['files']:
            if (root / f).exists():
                churn[f] += 1
        if FIX_SUBJECT.search(c['subject']):
            fixes.append(f"{c['hash']} {c['date']} {c['subject']}")
            for f in c['files']:
                hot_files[f] += 1
                hot_dirs[str(Path(f).parent)] += 1
        if any(re.search(r'(^docs/|CLAUDE\.md|AGENTS\.md|CONTRIBUTING|rules)', f) for f in c['files']):
            doc_commits.append(f"{c['hash']} {c['date']} {c['subject']}")
    merge_subjects = (run(['git', 'log', '--merges', '-n300', '--format=%s'], root) or '').splitlines()
    merge_into = Counter()
    for subj in merge_subjects:
        m = re.search(r"into '?([\w./-]+)'?", subj)
        if m:
            merge_into[m.group(1)] += 1
        elif re.match(r"Merge (branch|pull request|remote-tracking branch)", subj):
            merge_into['(default branch)'] += 1
    shallow = (run(['git', 'rev-parse', '--is-shallow-repository'], root) or '').strip() == 'true'
    total = run(['git', 'rev-list', '--count', 'HEAD'], root)
    merges = run(['git', 'rev-list', '--merges', '--count', 'HEAD'], root)
    n = len(commits)
    return {
        'available': True, 'remotes': remotes, 'host_kind': host_kind, 'shallow': shallow,
        'branches': branches[:40], 'total_commits': int(total) if total else None,
        'merge_commits': int(merges) if merges else None, 'merge_into': merge_into.most_common(6),
        'analyzed_commits': len(commits),
        'since': since, 'conventional_ratio': round(conv / n, 2) if n else None,
        'hangul_subject_ratio': round(hangul / n, 2) if n else None,
        'types': types.most_common(10), 'scopes': scopes.most_common(12), 'trailers': dict(trailers),
        'subject_samples': [c['subject'] for c in commits[:12]],
        'fix_commits': fixes[:50], 'fix_hot_files': hot_files.most_common(20),
        'fix_hot_dirs': hot_dirs.most_common(12), 'churn_files': churn.most_common(15),
        'doc_commits': doc_commits[:30],
    }


def to_markdown(r):
    out = [f"# Repository fingerprint: {r['root']}", '']
    if r['walk_truncated']:
        out.append(f'> More than {MAX_WALK_FILES} files; only part was scanned. Rerun on a subfolder if needed.\n')
    lay = r['layout']
    out.append('## Layout')
    out.append('- Root files: ' + (', '.join(f'`{f}`' for f in lay['root_files']) or 'none')
               + (f" … {lay['root_files_more']} more" if lay['root_files_more'] else ''))
    for d in lay['dirs']:
        kids = ', '.join(f'`{k}` ({n})' if k.endswith('/') else f'`{k}`' for k, n in d['children'])
        out.append(f"- `{d['path']}` ({d['files']} files): {kids}" + (f" … {d['more']} more" if d['more'] else ''))
    out.append(f"- Top extensions: {', '.join(f'{e} {c}' for e, c in r['ext_counts'])}")
    out.append('\n## CI')
    for f, lines in r['ci'].items():
        out.append(f'- `{f}`: ' + ' / '.join(lines[:8]))
    if not r['ci']:
        out.append('- none')
    d = r['db']
    out.append('\n## DB traces')
    out.append(f"- SQL files {d['sql_files']} {d['sql_dirs'][:5]} · Init scripts {d['init_scripts'] or 'none'}")
    out.append(f"- Schema-like folders (migrations, schema, db, entities, models …): {d['schema_dirs'] or 'none'}")
    out.append(f"- URL schemes in config files: {d['url_schemes_in_config'] or 'none'}")
    a = r['ai_config']
    out.append('\n## Existing rules and AI config')
    out.append(f"- Present: {a['present'] or 'none'} · .mcp.json {'yes' if a['has_mcp_json'] else 'no'}")
    for k, v in a['detail'].items():
        out.append(f'- `{k}`: {v}')
    out.append(f"- Related .gitignore lines: {a['gitignore_lines'] or 'none'}")
    out.append(f"- docs/ top level: {a['docs_top'] or 'none'} · Tracked docs/ files {a['docs_tracked'] if a['docs_tracked'] is not None else 'unknown'}")
    e = r['env']
    out.append('\n## Runtime environment (from config files · not verified by running)')
    out.append(f"- Version files: {e['versions'] or 'none'}")
    out.append(f"- Profiles (config file variants): {e['profiles'] or 'none'}")
    out.append('- Ports: ' + (' · '.join(e['ports']) if e['ports'] else 'none'))
    out.append('- Proxy targets: ' + (' · '.join(e['proxy_targets']) if e['proxy_targets'] else 'none'))
    if e['tracked_plain_secrets']:
        out.append(f"- ⚠ Possible plaintext secrets in Git-tracked config files: {len(e['tracked_plain_secrets'])} (values not shown): "
                   + ', '.join(e['tracked_plain_secrets'][:12]))
    c = r['code']
    out.append('\n## Code style')
    for ext, s in c['style'].items():
        out.append(f"- `{ext}` {s['files']} files · indent {s['indent']} · CRLF {s['crlf_files']}/{s['sampled']} (sampled)")
    out.append(f"- Style configs: {c['style_configs'] or 'none'}")
    out.append('\n## Most-used internal modules (S1 candidates, by number of files that use the name)')
    out.append('- Modules: ' + (', '.join(f'`{m}` {n}' for m, n in c['internal_modules'][:20]) or 'none'))
    if c['internal_calls']:
        out.append('- Calls on them (receiver.method): ' + ', '.join(f'`{m}` {n}' for m, n in c['internal_calls'][:20]))
    out.append('\n## Path shapes (S2 candidates)')
    for seg, items in c['path_literals'].items():
        out.append(f'- `/{seg}/…`: ' + ', '.join(f'`{p}` {n}' for p, n in items))
    w = c['warning_comments']
    out.append(f"\n## Warning comments (S3 candidates) {w['counts']}")
    out.extend(f'- {s}' for s in w['samples'][:30])
    g = r['git']
    out.append('\n## Git')
    if not g.get('available'):
        out.append('- not a git repository, or git is unavailable')
    else:
        out.append(f"- Remotes {g['remotes']} ({g['host_kind']}) · branches {g['branches'][:15]}")
        if g.get('shallow'):
            out.append('- ⚠ Shallow clone: commit counts and repetitions are lower than the full history')
        out.append(f"- Commits {g['total_commits']} (merge {g['merge_commits']}, Merge targets {g['merge_into'] or 'none'}) · analyzed {g['analyzed_commits']}"
                   f"{' · since ' + g['since'] if g['since'] else ''}")
        na = lambda v: 'n/a' if v is None else v
        out.append(f"- conventional ratio {na(g['conventional_ratio'])} · Korean-subject ratio {na(g['hangul_subject_ratio'])}"
                   f" · type {g['types']} · scope {g['scopes']} · trailers {g['trailers'] or 'none'}")
        out.append('- Subject samples: ' + ' | '.join(g['subject_samples'][:8]))
        out.append(f"\n### Fix commits: {len(g['fix_commits'])} (S3 candidates)")
        out.extend(f'- {s}' for s in g['fix_commits'][:30])
        mark = lambda f: ' (archive?)' if ARCHIVE_DIR.search(f) else ''
        out.append('- Fix hotspots (files): ' + ', '.join(f'`{f}` {n}{mark(f)}' for f, n in g['fix_hot_files'][:12]))
        out.append('- Fix hotspots (folders): ' + ', '.join(f'`{f}` {n}{mark(f)}' for f, n in g['fix_hot_dirs'][:8]))
        out.append('- Most-changed files: ' + ', '.join(f'`{f}` {n}' for f, n in g['churn_files'][:10]))
        out.append(f"\n### Rule and doc commits: {len(g['doc_commits'])} (how the rules grew)")
        out.extend(f'- {s}' for s in g['doc_commits'][:20])
    return '\n'.join(out)


def main(argv):
    args = argv[1:]
    if args and args[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    if not args:
        print(__doc__)
        return 2
    root = Path(args[0]).expanduser().resolve()
    if not root.is_dir():
        print(f'not a repository root: {root}; check the path and rerun.', file=sys.stderr)
        return 2
    since = args[args.index('--since') + 1] if '--since' in args else None
    out = args[args.index('--out') + 1] if '--out' in args else None
    files, truncated = walk(root)
    result = {
        'root': str(root), 'walk_truncated': truncated, 'file_count': len(files),
        'ext_counts': Counter(f.suffix or f.name for f in files
                              if (f.suffix or f.name) not in ASSET_EXTS).most_common(15),
        'layout': scan_layout(files), 'ci': scan_ci(root, files),
        'db': scan_db(root, files), 'ai_config': scan_ai_config(root, files),
        'code': scan_style_and_code(root, files), 'env': scan_env(root, files), 'git': scan_git(root, since),
    }
    if out:
        Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    print(to_markdown(result))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
