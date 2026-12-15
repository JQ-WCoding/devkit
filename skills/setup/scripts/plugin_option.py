"""Read or set one of the user's own devkit plugin options (the values /plugin > devkit > Configure options edits).

Claude Code keeps them in the user settings file under pluginConfigs["devkit@<marketplace>"].options.
Usage:
  python3 -I plugin_option.py get docs_language
  python3 -I plugin_option.py set docs_language 한국어     (an empty value clears it)
Prints the value (get) or "<key>: <old> -> <new>" (set). Takes effect after Claude Code restarts.
"""
import json
import os
import re
import sys

KEYS = {'docs_language': re.compile(r'[\w \-()/.]{1,40}')}


def settings_path():
    base = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'), '.claude')
    return os.path.join(base, 'settings.json')


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def plugin_id(cfg):
    ids = [k for k in (cfg.get('enabledPlugins') or {}) if k.startswith('devkit@')]
    ids += [k for k in (cfg.get('pluginConfigs') or {}) if k.startswith('devkit@') and k not in ids]
    return ids[0] if ids else 'devkit@devkit'


def main(argv):
    if len(argv) < 2 or argv[0] not in ('get', 'set') or argv[1] not in KEYS or (argv[0] == 'set' and len(argv) != 3):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    op, key = argv[0], argv[1]
    path = settings_path()
    try:
        cfg = load(path)
    except ValueError as e:
        print(f'cannot read {path}: {e}; change it in /plugin > devkit > Configure options instead', file=sys.stderr)
        return 1
    opts = cfg.setdefault('pluginConfigs', {}).setdefault(plugin_id(cfg), {}).setdefault('options', {})
    old = opts.get(key, '')
    if op == 'get':
        print(old)
        return 0
    new = argv[2].strip()
    if new and not KEYS[key].fullmatch(new):
        print(f'not a plain language name: {new!r}', file=sys.stderr)
        return 2
    if new == old:
        print(f'{key}: unchanged ({old or "empty"})')
        return 0
    if new:
        opts[key] = new
    else:
        opts.pop(key, None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.devkit-tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write('\n')
    os.replace(tmp, path)
    print(f'{key}: {old or "empty"} -> {new or "empty"} (restart Claude Code to apply)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
