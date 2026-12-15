---
name: run-app
description: Brings a repo's app up the way a user runs it (web and API servers, desktop app, simulator or emulator, game build …) from the repo's .devkit/runtime.json so a change can be tried hands-on, then checks and stops it. Use for "서버 띄워줘", "앱 실행해서 확인해 보자", "start the API and web", "launch the app to try it by hand", "stop the servers", and before screen, API or hands-on checks. Without the config it offers to write one; never opens tunnels or VPNs.
argument-hint: "[preflight | up | status | down | logs] [service...]"
---

# Run the app

The point is a hands-on check: after a change, the app runs the way a user runs it so someone can press the buttons. The harness script starts and stops it; this skill says when to call it, how to hand it over and what to record.

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/run-app/scripts/runtime.py" --repo <checkout> <command> [args]
```

| Command | Use |
|---|---|
| `preflight` | Check prerequisites only (tunnel ports and so on). Starts nothing |
| `up [svc...] [--task <ID>]` | Preflight, run each service (plus its `depends`) by its mode, wait until ready, print `open` lines, write an `up` run record (started, not checked) |
| `status [--json]` | What this harness started for this checkout: mode, pid, port, ready or not, commit |
| `down [svc...]` | Stop what the harness started for this checkout (a launched app through its `stop` command) |
| `logs <svc> [-n N]` | Tail a service log |

Each service has a mode: `serve` (a long-running process: server, dev server, app run from a terminal), `once` (runs to completion: build, install), `launch` (hands the app to the OS, a simulator or a device and exits). The config format, readiness checks and examples per platform are in [config.md](references/config.md).

## Rules

- Only when `<main repo>/.devkit/runtime.json` exists. Without it the script refuses: say the repo has not opted in and, unless the repo rules say the developer starts the app, offer to write the config ([config.md](references/config.md)) from the repo's run docs, build files and scripts — whatever the platform; no step without evidence for its command, secrets only through `env_file`. Show it, write it after approval, then run `status` (it reads the config and starts nothing). If the user declines, they start the app themselves.
- Only the central session or `devkit:develop` starts the app. Parallel workers never do (their brief forbids it); the central session starts one for a worktree with `--repo <worktree>` when a check needs it (an `env_file` missing from the worktree is read from the main checkout).
- Never open, close or restart tunnels, VPNs or IDE runs. A failed preflight is reported with its hint; the user fixes it.
- A port already in use is never taken over. Report the listener the script names (often the user's IDE run) and ask whether they will stop it or whether to check against that instance instead.
- Pass `--task <ID>` when working from an analysis doc, so the record lands in that work folder.
- Run `up` in the background when a step is slow (a first build can take minutes), and wait for its completion notice.
- A running app writes to whatever DB or account its config points to. Save and delete checks still need the target and scope approved first.
- Stop what you started when the check is done (`down`), unless the user wants it left running; say which ones are still up, and which launched apps have no `stop` command and must be closed by hand.

## Hand it over

After `RUNTIME: PASS`, the app is only up, not checked. Show:

1. The `open` lines: where to use it (a URL, an app window, a simulator or device).
2. A short checklist of what to try, taken from the analysis doc (requirement items, keep-as-is items and executable premises a user can observe), each with what should happen.

The user tries it. Claude drives it only when the user asks and a browser or desktop-control tool is available in the session; then follow the checklist the same way and report what each step showed.

Record the result per checklist item, whoever did it, as a `runtime` record: `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/record_run.py" --repo <repo> --task <ID> --kind runtime --verdict PASS|FAIL|PARTIAL --summary <text> --items <file>`, adding `--by user` when the user did the check (the verifier counts it as `human-verified`; status shows it as checked by the user). With `--task`, run `devkit:verifier` after this record, not before (see `devkit:develop` step 3). Take the user's result as they said it; an item they did not try is `not run`.

## Results

- Report from the script's output: each step's result line, the `open` lines and the last line `RUNTIME: PASS` / `RUNTIME: FAIL (<reason>)`. Never call a step up unless its line says `PASS`.
- On `FAIL`, quote the reason and the log tail the script printed, and read more with `logs <svc>` if needed. Do not retry the same `up` more than once without a change (config, freed port, opened tunnel).
- The `up` record path printed as `record …` is the evidence that it started; the `runtime` hands-on record is the evidence that it works.
