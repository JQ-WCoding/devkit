"""kitdeck_status.py: silent outside kitdeck, and the state each hook event leaves.
Usage: python3 -I hooks/kitdeck_status_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'kitdeck_status.py')
FAILS = []


def check(name, cond, out=''):
    print(('ok    ' if cond else 'FAIL  ') + name)
    if not cond:
        FAILS.append(name)
        print('      ' + str(out)[:800])


def fire(ev, env):
    p = subprocess.run([sys.executable, '-I', SCRIPT], input=json.dumps(ev), capture_output=True, text=True,
                       env={**os.environ, **env}, timeout=20)
    return p


def test_outside_kitdeck_does_nothing():
    d = tempfile.mkdtemp()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('KITDECK_', 'HC_'))}
    env['HOME'] = d
    p = subprocess.run([sys.executable, '-I', SCRIPT], input='{"hook_event_name": "Stop"}', capture_output=True, text=True, env=env)
    check('no KITDECK_SESSION or HC_TERMINAL_ID: exit 0, no output, nothing written', p.returncode == 0 and not p.stdout and not os.listdir(d))


def test_herdr_terminal():
    home = tempfile.mkdtemp()
    env = {k: v for k, v in os.environ.items() if not k.startswith(('KITDECK_', 'HC_'))}
    env.update(HOME=home, HC_TERMINAL_ID='t7')
    p = subprocess.run([sys.executable, '-I', SCRIPT], input='{"hook_event_name": "UserPromptSubmit", "prompt": "/devkit:check"}',
                       capture_output=True, text=True, env=env)
    path = os.path.join(home, '.local', 'state', 'kitdeck', 'status', 't7.json')
    ok = p.returncode == 0 and os.path.exists(path) and json.load(open(path)).get('skill') == 'devkit:check'
    check('a Herdr terminal (HC_TERMINAL_ID) writes ~/.local/state/kitdeck/status/<id>.json', ok, p.stderr)


def test_states():
    d = tempfile.mkdtemp()
    env = {'KITDECK_SESSION': 's-1', 'KITDECK_STATUS_DIR': d}
    read = lambda: json.load(open(os.path.join(d, 's-1.json')))
    p = fire({'hook_event_name': 'UserPromptSubmit', 'prompt': '/devkit:analyze ABC-1', 'cwd': '/r'}, env)
    s = read()
    check('a /devkit: prompt marks the skill and working', p.returncode == 0 and not p.stdout and s['state'] == 'working'
          and s['skill'] == 'devkit:analyze' and s['cwd'] == '/r', s)
    fire({'hook_event_name': 'PreToolUse', 'tool_name': 'Agent', 'tool_input': {'subagent_type': 'devkit:verifier'}}, env)
    check('an agent call shows the agent', read()['agent'] == 'devkit:verifier', read())
    fire({'hook_event_name': 'PostToolUse', 'tool_name': 'Agent', 'tool_input': {}}, env)
    check('the agent clears when it returns, the skill stays', read()['agent'] is None and read()['skill'] == 'devkit:analyze')
    fire({'hook_event_name': 'PreToolUse', 'tool_name': 'Skill', 'tool_input': {'skill': 'devkit:develop'}}, env)
    check('a Skill call switches the skill', read()['skill'] == 'devkit:develop')
    fire({'hook_event_name': 'Notification', 'message': 'needs permission'}, env)
    check('a notification means waiting for the user', read()['state'] == 'waiting')
    fire({'hook_event_name': 'Stop'}, env)
    check('Stop: idle, skill kept as the last one run', read()['state'] == 'idle' and read()['skill'] == 'devkit:develop')
    fire({'hook_event_name': 'UserPromptSubmit', 'prompt': 'fix the typo'}, env)
    check('a plain prompt: working, no skill', read()['state'] == 'working' and read()['skill'] is None)
    fire({'hook_event_name': 'SessionEnd'}, env)
    check('SessionEnd removes the file', not os.path.exists(os.path.join(d, 's-1.json')))
    p = fire({'hook_event_name': 'Stop'}, {'KITDECK_SESSION': '../x', 'KITDECK_STATUS_DIR': d})
    check('a session id with a path separator is ignored', p.returncode == 0 and not os.listdir(d))
    p = fire('not json', env)
    check('bad input is swallowed', p.returncode == 0 and not p.stdout and not p.stderr, p.stderr)


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
    print('\n' + ('all passed' if not FAILS else f'{len(FAILS)} failed'))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
