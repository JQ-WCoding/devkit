"""devkit hook for kitdeck: writes what this Claude Code session is doing to a small status file kitdeck shows.

Runs only inside a kitdeck terminal (KITDECK_SESSION and KITDECK_STATUS_DIR set) or a Herdr terminal (HC_TERMINAL_ID set,
for kitdeck's Herdr mods: the folder is ~/.local/state/kitdeck/status); anywhere else it exits at once.
Reads the hook event JSON on stdin and writes <KITDECK_STATUS_DIR>/<KITDECK_SESSION>.json:
  {"state": "working|waiting|idle", "skill": "devkit:analyze"|null, "agent": "devkit:verifier"|null, "since": epoch s, "cwd": "..."}
Never blocks or prints anything Claude sees; any error is swallowed.
"""
import json
import os
import re
import sys
import time

SLASH = re.compile(r'^\s*/([\w.-]+(?::[\w.-]+)?)')


def main():
    sid, folder = os.environ.get('KITDECK_SESSION', ''), os.environ.get('KITDECK_STATUS_DIR', '')
    if not sid and os.environ.get('HC_TERMINAL_ID'):
        sid, folder = os.environ['HC_TERMINAL_ID'], os.path.join(os.path.expanduser('~'), '.local', 'state', 'kitdeck', 'status')
    if not sid or not folder or not re.fullmatch(r'[\w.-]{1,80}', sid):
        return
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return
    path = os.path.join(folder, sid + '.json')
    try:
        with open(path, encoding='utf-8') as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    name, now = ev.get('hook_event_name'), int(time.time())
    tool, inp = ev.get('tool_name'), ev.get('tool_input') or {}
    if name == 'UserPromptSubmit':
        m = SLASH.match(ev.get('prompt') or '')
        st.update(state='working', skill=m.group(1) if m else None, agent=None, since=now)
    elif name == 'PreToolUse' and tool == 'Skill':
        st.update(state='working', skill=inp.get('skill') or st.get('skill'))
    elif name == 'PreToolUse' and tool in ('Agent', 'Task'):
        st.update(state='working', agent=inp.get('subagent_type') or 'agent')
    elif name == 'PostToolUse' and tool in ('Agent', 'Task'):
        st.update(agent=None)
    elif name == 'Notification':
        st.update(state='waiting')
    elif name == 'Stop':
        st.update(state='idle', agent=None, since=now)
    elif name == 'SessionEnd':
        try:
            os.remove(path)
        except OSError:
            pass
        return
    else:
        return
    st.setdefault('since', now)
    st['cwd'] = ev.get('cwd') or st.get('cwd')
    st['updated'] = now
    os.makedirs(folder, exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f)
    os.replace(tmp, path)


if __name__ == '__main__':
    try:
        main()
    except Exception:  # a status display must never get in the way of the session
        pass
