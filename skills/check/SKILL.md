---
name: check
description: Run only the lint, type, build and test checks related to the change and report real results. Only when the user invokes it.
disable-model-invocation: true
argument-hint: "[lint | type | build | test] [paths...]"
---

# Selective verification

Pick and run only the checks that are needed. Skipping them never blocks work, commits or PRs.

## 1. Run through check-runner

Hand the run to `devkit:check-runner`; it finds the commands (`.devkit/checks.md`, repo rules, else candidates inferred from `discover.py` evidence), picks the ones for the change and follows its own run rules. Pass:

- repo root, and the changed paths: the argument paths, else `git status` and `git diff --name-only`
- the kinds from the argument, if any
- the absolute path of `${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/discover.py`, and the CI config path if there is one, to compare candidates against the checks CI actually runs

## 2. Unconfirmed candidates

When it ends `CHECKS: UNCONFIRMED`, show its candidates table and ask once with AskUserQuestion: run them as listed (recommended), change some (the user gives the commands), or skip checks. Write the confirmed rows to `<main repo>/.devkit/checks.md` (keep existing rows; if `git check-ignore -q .devkit/x` fails, add `.devkit/` to `.git/info/exclude` and say so), then call `devkit:check-runner` again. With 0 candidates, ask the user for the commands and record them the same way.

```markdown
| Subproject | Kind | Command | Evidence | Confirmed |
|---|---|---|---|---|
| `.` | test | `swift test` | README.md:12 (docs) | 2026-11-30 user |
```

## 3. Rows it did not run

For `needs install` and `not run` rows, ask the user once with the reason per row. Run only the approved ones yourself: a dependency install (lock files or installed modules may change), tests that need a DB or external service after confirming the target environment. Checks that need a running app use `devkit:run-app` when the repo has `.devkit/runtime.json`; otherwise the user starts it. Autofix (`--fix`, formatters) only after confirmation, and only on lines within the request. Do not stash, change the staging area or switch branches for a check.

## 4. Results

Report the commands run, exit codes, and only the errors related to the change (a count for pre-existing ones). Write checks that were not run as `not run`.

The final `CHECKS:` line is check-runner's last line; if you ran rows yourself, form it again (with its json rows block) over all chosen commands by the Report rules in `${CLAUDE_PLUGIN_ROOT}/agents/check-runner.md`. Record it (add `--task <ID>` when working from an analysis doc); a PARTIAL or FAIL line takes the json rows block on stdin, which names what is left:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/record_run.py" --repo <repo root> --line "<CHECKS: line>" [--items - <<'EOF'
<json rows block>
EOF]
```

Report the `verdict:` word it prints, never "passed" for a PARTIAL.

## Record kinds and task status

Record kinds: `checks` and `verifier` (from `--line`), `runtime` (a hands-on check of the running app, by Claude or the user with `--by user`), `db`, `baseline` and `up` (`run-app up`: started, not checked). How far an analysis got comes from one rule: `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/task_status.py" --repo <repo> --task <ID>` prints the remaining rows and ends with `STATUS: done`, `done (<k> remaining)`, `verify again`, `verify failed`, `not done (<kind> FAIL)` or the stage reached (cases in `task_status_cases.json`). That JSON record is the only evidence file; do not write other logs or reports into the repo.
