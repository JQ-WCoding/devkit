"""devkit SessionStart hook: injects the using-devkit body (without frontmatter) into the session context.

Output is ASCII-escaped JSON, so it survives any OS or console code page.
"""
import json
import os
import re
import sys

ROOT = os.environ.get('CLAUDE_PLUGIN_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    with open(os.path.join(ROOT, 'skills', 'using-devkit', 'SKILL.md'), encoding='utf-8') as f:
        body = re.sub(r'\A---\n.*?\n---\n', '', f.read().replace('\r\n', '\n'), flags=re.S).strip().replace('${CLAUDE_PLUGIN_ROOT}', ROOT)
except OSError:
    sys.exit(0)
lang = (os.environ.get('CLAUDE_PLUGIN_OPTION_DOCS_LANGUAGE') or '').strip()
if lang and len(lang) <= 40 and re.fullmatch(r'[\w \-()/.]+', lang):
    body += ('\n- Work document language (devkit option): write analysis docs, decision logs, run record summaries and '
             f'rows, and the json rows blocks in {lang}, unless the repo rules set a language. Keep the template headings, '
             'item IDs, paths, commands, verdict words (PASS, FAIL, PARTIAL) and STATUS lines as they are.')
print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': body}}))
