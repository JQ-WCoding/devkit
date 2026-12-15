---
name: develop
description: Implement an approved analysis doc — code, DB change and rollback SQL, regression check, per-requirement report. Use for "implement what we analyzed", "implement this", "fix the bug". Without an analysis, run devkit:analyze first.
argument-hint: "[task ID | analysis doc path]"
---

# Implement

Make no changes outside the approved plan. If something in the plan cannot be done as written, stop and say so.

## 0. Preconditions

- Find the analysis doc: argument → the analysis just approved in this conversation → an `analysis.md` in the work folder (the local work-folder rule in `docs/rules/`, else `.devkit/work/`) whose branch name or issue key matches → the most recent `analysis.md` (confirm which). If none, run `devkit:analyze` first. For a tiny change (one file, a few lines, no risk-check items), you may show a three-line summary without an analysis doc and proceed; a tiny bug fix still gets a `repro` row when one can run.
- If related files changed since the analysis's base commit (`git log <base commit>..HEAD -- <files>`), say so and ask whether to update the analysis.
- Branch: unless the user asks, work on the current branch. When asked for a new branch, follow the naming rule in `docs/rules/git.md` (else `feat/<task ID>-<short name>`, `fix/…`).
- If the working tree has changes unrelated to this task, say so and do not touch those files.

## 0.5 Baseline (before the first edit)

If there are `keep` or `repro` rows, capture each on the unchanged code with `baseline.py before` per [baseline.md](references/baseline.md). A `repro` that passes there means the cause is wrong: stop and go back to `devkit:analyze`. A row that cannot run is `not run` (PARTIAL), never a block.

## 1. Implement

- Do the plan one step at a time, in order. When a step is done, mark it `done` in the analysis doc.
- Follow the approach of the existing files you are imitating and `docs/rules/`. By default do not modify shared modules, shared styles or shared components; if it is truly needed, give the reason and confirm first.
- Every changed line must map to a requirement item. Defects you happen to see are not fixed; list them in the report.
- A change to `docs/rules` (or a glossary) follows the rules-change gate in `devkit:analyze`'s [cross-check.md](../analyze/references/cross-check.md#rules-change-gate): read only its `## Evidence types` and `## Rules-change gate` sections.
- When editing files with a script, preserve line endings (CRLF/LF) and encoding.

## 2. DB change (if any)

- If the repo manages the schema (migration tool, init scripts, DDL baseline, ORM entities), change it that way first. If there is a migration tool, create the executable SQL as a new migration file of that tool and include it in the commit.
- Executable SQL that the repo does not manage goes in the work folder. Numbers are the run order: `00_check.sql` (read-only pre-check, e.g. duplicate count) → `01_…`, `02_…` (data cleanup, change, inserts; re-runnable) → `99_rollback.sql` (rollback, including the previous definition if an existing object changed). With several DB vendors, split by suffix such as `01_change.<db>.sql`.
- If the repo applies the schema automatically at startup, a new constraint can fail on existing data and the app will not start. Explain the apply order (data cleanup → deploy) at the 🛑 gate.
- If the original definition is needed, fetch it with a read-only query or ask the user. Do not run write SQL.

## 3. Verify

Order: automated checks → hands-on and premise checks → the verifier, last. The verifier judges from the records that exist when it runs, so anything recorded after it (a check, a hands-on or DB result, a baseline, an edit of `analysis.approved.md`) means running it again before the report. A step the task does not need is simply not run; the status line says how far the task got, not that it stopped.

- Automated checks: when the analysis doc's verification plan or the user calls for them, run the checks for the changed subprojects through `devkit:check-runner`; otherwise name them and ask.
- Behavior check: if the repo has `.devkit/runtime.json`, start the app with `devkit:run-app` (`up --task <task ID>`), hand it over with its checklist (or drive it yourself when the user asks and a browser or desktop tool is available) and record the hands-on result as that skill says, and stop what you started afterwards; otherwise do not start the app yourself, hand the checklist over for an environment the user started, and record their result with `--by user`. Confirm saved values by querying again. Insert recognizable dummy test data and report what was left behind.
- Executable premises (the analysis doc's table): execute each before the report, through `devkit:run-app`, a read-only API call or query, or an environment the user started, and record it (`--kind runtime|db`; `keep`/`repro` rows: `baseline.py after`). With none of these available it stays `not run`, never assumed true. A false premise: stop before commit or merge and go back to `devkit:analyze`.
- Verifier input: the frozen `analysis.approved.md` (else `analysis.md`, and say there was no frozen copy), the base commit, the `check-runner` result and the run record paths; never your report.
- Record each verdict: pass the `CHECKS:` line from `devkit:check-runner` and the `VERDICT:` line from `devkit:verifier` to `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/record_run.py" --repo <repo> --task <task ID> --line "<line>"`, with the json rows block printed above a PARTIAL or FAIL line on stdin (`--items -`) (`run-app up` records itself as `up`, which is not a check). For a DB or API check, record `--kind db|runtime --verdict PASS|FAIL|PARTIAL --summary <text>` with `--items` (`[{"name","result","detail"}]`, no credentials).
- Regression: go through the analysis doc's **keep-as-is list** one by one.
- If there is a design or mockup, capture the result screen and compare item by item. Do not say "matches the requirement" just because the build passes.
- If something fails, fix it and run the same verification again. When a second fix resting on the same premise fails the same check, stop fixing: write the premise down and check it directly (read-only query, run-app, captured response); if it is false, go back to `devkit:analyze`. Write verification that was not run as `not run`.

## 🛑 DB apply

If there is a DB change, explain the target (local, dev, prod), run order, account and transaction COMMIT point, and let a human run it. After it runs, check object state and data with queries together. Applying to production is outside this skill.

## 4. Report

- Per requirement item: `implemented / deferred (reason) / needs confirmation`
- Changed files, SQL files, verification run and results (including `not run`) with the run record paths and the `verdict:` word `record_run.py` printed (`PARTIAL` is never "passed"), servers still running, test data left behind, defects found but not fixed
- The task status, last before next steps: run `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/task_status.py" --repo <repo> --task <task ID>` and quote its rows and its `STATUS:` line (`done`, `done (<k> remaining)` with the remaining rows, `verify again`, `verify failed`, `not done (<kind> FAIL)`, or the stage reached). On `verify again`, run the verifier again first.
- One line on next steps: commit with `devkit:commit`, push with `devkit:push`, PR/MR with `devkit:pr-publish` — done when requested
- Add decisions made during implementation to the analysis doc's "Decision log"
