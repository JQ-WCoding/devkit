"""task_status.py against the shared case file (kitdeck reads a copy of the same file) and a real work folder.
Usage: python3 -I skills/check/scripts/task_status_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import task_status  # noqa: E402

FAILS = []


def check(name, cond, out=''):
    print(('ok    ' if cond else 'FAIL  ') + name)
    if not cond:
        FAILS.append(name)
        print('      ' + str(out)[:1500])


def test_cases():
    with open(os.path.join(HERE, 'task_status_cases.json'), encoding='utf-8') as f:
        cases = json.load(f)
    for c in cases:
        d = c['docs']
        got = task_status.status(d['analysis'], task_status.ts(d['approved_at']) if d['approved_at'] else None, c['records'])
        bad = {k: (got.get(k), v) for k, v in c['expect'].items() if got.get(k) != v}
        check(c['name'], not bad, bad)


def test_cli_on_a_work_folder():
    r = tempfile.mkdtemp(prefix='ts-')
    subprocess.run(['git', '-C', r, 'init', '-q'], check=True)
    folder = os.path.join(r, '.devkit', 'work', 'T-1')
    os.makedirs(os.path.join(folder, 'runs'))
    for n in ('analysis.md', 'analysis.approved.md'):
        open(os.path.join(folder, n), 'w').write('# a\n')
    os.utime(os.path.join(folder, 'analysis.approved.md'), (1, 1))
    rec = {'schema': 'devkit.run/1', 'kind': 'verifier', 'verdict': 'PARTIAL', 'summary': '1 not run',
           'finished_at': '2026-12-15T02:20:00+00:00', 'items': [{'name': 'R9', 'result': 'not run', 'detail': 'no request'}]}
    json.dump(rec, open(os.path.join(folder, 'runs', '20261215T022000Z-verifier.json'), 'w'))
    open(os.path.join(folder, 'runs', 'notes.json'), 'w').write('{"x": 1}')
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'task_status.py'), '--repo', r, '--task', 'T-1'],
                       capture_output=True, text=True)
    lines = p.stdout.strip().splitlines()
    check('CLI prints the remaining rows and ends with the STATUS line', p.returncode == 0
          and lines[-1] == 'STATUS: done (1 remaining)' and any('R9' in x for x in lines), p.stdout + p.stderr)
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'task_status.py'), '--repo', r, '--task', '../x'],
                       capture_output=True, text=True)
    check('a task id with a path separator is refused', p.returncode == 2, p.stderr)


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
    print('\n' + ('all passed' if not FAILS else f'{len(FAILS)} failed'))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
