"""How far an analysis got, by one rule every devkit skill and reader uses (kitdeck reads the same case file).

Usage:
  python3 -I task_status.py --repo <repo> --task <ID> [--work-dir <dir>] [--json]
Read-only. Prints the newest records it used and, last, one line:
  STATUS: done | done (<k> remaining) | verify again | verify failed | not done (<kind> FAIL) | <stage>

Stages: analyzing (analysis.md or plan.md) → approved (analysis.approved.md) → checked (a checks record) →
tried (a hands-on runtime or db record) → verified (a verifier record that does not make it done) → done.
done: the newest verifier is PASS or PASS (k not run), nothing recorded after it (checks, runtime, db, baseline) and
analysis.approved.md not edited after it, and the newest checks and hands-on records are not FAIL.
"up" records (run-app start) are not evidence; a legacy "runtime" record with started_at set is an "up" record.
A partial flow is a stage, not a failure: a task that stopped at "approved" is simply approved.
Cases: task_status_cases.json next to this file.
"""
import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import record_run  # noqa: E402

EVIDENCE = ('checks', 'runtime', 'db', 'baseline')
PASSING = record_run.PASSING


def ts(s):
    if not s:
        return 0.0
    try:
        return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return 0.0


def kind_of(rec):
    k = rec.get('kind')
    if k == 'runtime' and rec.get('started_at'):
        return 'up'  # written by run-app up before the up kind existed
    return k


def status(has_analysis, approved_at, records):
    """has_analysis: analysis.md or plan.md exists; approved_at: epoch seconds of analysis.approved.md or None;
    records: devkit.run/1 dicts. Returns the status dict (see the module doc)."""
    recs = sorted(enumerate(records), key=lambda p: (ts(p[1].get('finished_at')), p[0]))
    recs = [r for _, r in recs]
    newest = {}
    for r in recs:
        newest[kind_of(r)] = r
    ver = newest.get('verifier')
    hands = [r for r in recs if kind_of(r) in ('runtime', 'db')]
    out = {'stage': 'other', 'verdict': None, 'stale': False, 'remaining': [], 'remaining_count': 0,
           'human': any(r.get('by') == 'user' for r in hands), 'blocked_by': None}
    if ver:
        vt = ts(ver.get('finished_at'))
        later = [r for r in recs if kind_of(r) in EVIDENCE and ts(r.get('finished_at')) > vt]
        out['stale'] = bool(later) or (approved_at is not None and int(approved_at) > vt)
        out['verdict'] = ver.get('verdict')
        rows = [i for i in ver.get('items') or [] if str(i.get('result', '')).strip().upper() not in PASSING]
        out['remaining'] = rows
        m = re.fullmatch(r'(\d+) not run', ver.get('summary') or '')
        out['remaining_count'] = len(rows) if rows else (int(m.group(1)) if m and ver.get('verdict') == 'PARTIAL' else 0)
        if hands and hands[-1].get('verdict') == 'FAIL':
            out['blocked_by'] = kind_of(hands[-1])
        if newest.get('checks', {}).get('verdict') == 'FAIL':
            out['blocked_by'] = 'checks'
        done = ver.get('verdict') in ('PASS', 'PARTIAL') and not out['stale'] and not out['blocked_by']
        out['stage'] = 'done' if done else 'verified'
    else:
        ev = [r for r in recs if kind_of(r) in EVIDENCE]
        out['verdict'] = ev[-1].get('verdict') if ev else None
        if hands:
            out['stage'] = 'tried'
        elif 'checks' in newest:
            out['stage'] = 'checked'
        elif approved_at is not None:
            out['stage'] = 'approved'
        elif has_analysis:
            out['stage'] = 'analyzing'
    out['line'] = line(out)
    return out


def line(s):
    if s['stage'] == 'done':
        return 'STATUS: done' + (f' ({s["remaining_count"]} remaining)' if s['remaining_count'] else '')
    if s['stage'] == 'verified':
        if s['stale']:
            return 'STATUS: verify again'
        if s['verdict'] == 'FAIL':
            return 'STATUS: verify failed'
        return f'STATUS: not done ({s["blocked_by"]} FAIL)'
    return f'STATUS: {s["stage"]}'


def read_task(repo, task, work_dir=None):
    base = work_dir or os.path.join(record_run.main_root(repo), '.devkit', 'work')
    folder = os.path.join(base, task)
    if not os.path.isdir(folder):
        raise ValueError(f'no work folder {folder}')
    has = any(os.path.isfile(os.path.join(folder, n)) for n in ('analysis.md', 'plan.md'))
    ap = os.path.join(folder, 'analysis.approved.md')
    approved_at = os.path.getmtime(ap) if os.path.isfile(ap) else None
    records = []
    runs = os.path.join(folder, 'runs')
    for n in sorted(os.listdir(runs)) if os.path.isdir(runs) else []:
        if not n.endswith('.json'):
            continue
        try:
            with open(os.path.join(runs, n), encoding='utf-8') as f:
                r = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(r, dict) and r.get('schema') == record_run.SCHEMA:
            records.append(r)
    return status(has, approved_at, records)


def main(argv=None):
    p = argparse.ArgumentParser(description='How far an analysis got')
    p.add_argument('--repo', required=True)
    p.add_argument('--task', required=True)
    p.add_argument('--work-dir')
    p.add_argument('--json', action='store_true')
    a = p.parse_args(argv)
    if not record_run.TASK_ID.match(a.task):
        print(f'task_status: task id {a.task!r} must be letters, digits, ".", "_", "-" or "#"', file=sys.stderr)
        return 2
    try:
        s = read_task(a.repo, a.task, a.work_dir)
    except (ValueError, OSError) as e:
        print(f'task_status: {e}', file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return 0
    print(f'stage: {s["stage"]}  verdict: {s["verdict"] or "-"}' + ('  checked by the user' if s['human'] else ''))
    for r in s['remaining']:
        print(f'remaining: {r.get("name")}  {r.get("result")}' + (f'  {r["detail"]}' if r.get('detail') else ''))
    print(s['line'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
