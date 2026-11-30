# Runtime harness config

`<main repo>/.devkit/runtime.json` (local, like the rest of `.devkit/`; Git-excluded). Worktrees under the repo use the main repo's file. Write it from the repo's own evidence (run docs, build and task files, scripts); the harness knows no language or platform, only commands, ports and readiness checks.

```json
{
  "preflight": [
    {"name": "db-tunnel", "tcp": "127.0.0.1:11521", "hint": "Open the VPN and the DB tunnel, then run up again"}
  ],
  "path_prepend": ["/path/to/toolchain/bin"],
  "services": [
    {"name": "api", "cwd": "api", "port": 8080,
     "cmd": ["./gradlew", "--no-daemon", "bootRun", "--args=--server.port={port}"],
     "env": {"JAVA_HOME": "/path/to/jdk"}, "env_file": "api/local.env",
     "health": "http://localhost:{port}/actuator/health", "timeout": 420},
    {"name": "web", "cwd": "web", "port": 3000, "depends": ["api"],
     "cmd": ["npm", "run", "dev", "--", "--port", "{port}", "--strictPort"],
     "env": {"API_TARGET": "http://localhost:{api.port}"},
     "health": "http://localhost:{port}/", "open": "http://localhost:{port}/login", "timeout": 90}
  ]
}
```

| Key | Meaning |
|---|---|
| `env`, `path_prepend` | Added to every step's environment; service-level keys of the same names add more and win. Toolchain homes (`JAVA_HOME`, SDK paths) go here. Put no secrets in `env` |
| `env_file` | `KEY=VALUE` file (relative to the checkout, or to the main repo when a worktree has no such file; `#` comments, `export`, quotes allowed) loaded before `env`, top level or per service. Use it for secrets: its values go only to the process, never to output, state or records |
| `preflight[]` | TCP endpoints that must already accept connections. `hint` is shown on failure |
| `services[].mode` | `serve` (default): a long-running process the harness keeps and stops. `once`: runs to completion, exit 0 is PASS (build, install, boot a simulator); not tracked after. `launch`: hands the app to the OS, a simulator or a device and exits; needs `health` or `health_cmd`, stopped by `stop` |
| `services[].cmd` | Argument list, run without a shell from `cwd` (relative to the checkout) |
| `services[].port` | Optional. Port in the main checkout, for network services; pass it through `{port}` so worktree instances get theirs. Without it there is no port check or shift |
| `services[].health` | How to tell it is ready: `http(s)://…` (2xx/3xx; 4xx/5xx counts as not ready), `tcp://host:port`, `log:<regex>` (the step's log matches), `alive:<seconds>` (still running after that long; not for `launch`). Default: `tcp://localhost:{port}` with a port, else `alive:3` |
| `services[].health_cmd` | Argument list; exit 0 means ready (a process check, a device query). Takes the place of `health` |
| `services[].stop` | Argument list `down` runs for a `launch` step (quit the app, terminate it on the device) |
| `services[].open` | Where a person uses it, printed after `up`: a URL, an app name, a simulator or device. Default: the `health` URL when it is http(s) |
| `services[].timeout` | Seconds to become ready (default 120; a `once` step gets 1800) |
| `services[].depends` | Steps listed earlier that `up` runs first |

Placeholders in `cmd`, `env`, `path_prepend`, `health`, `health_cmd`, `stop` and `open`: `{port}` (this service), `{<service>.port}`, `{root}` (the checkout), `{instance}`.

## Shapes by platform

The harness does not know these platforms; these are only shapes to adapt from the repo's evidence.

| Platform | Steps |
|---|---|
| Web app with API | `serve` per server with `port` and an http `health`; `open` the page to try |
| Desktop app | `once` build (the repo's build or bundle script) → `launch` that opens the built app, `health_cmd` checking its process, `stop` quitting it; `open` names the window or menu-bar item |
| App run from a terminal | `serve` with no `port`, `health` `log:<ready line>` or `alive:<s>` |
| Mobile | `once` boot the simulator or emulator → `once` build and install → `launch` start the app on it, `health_cmd` querying the device, `stop` terminating it; `open` names the device |
| Game or editor-driven app | `once` build a playable build if the repo has a command for it, then `launch` it; otherwise no config: the user opens the editor and the hand-over checklist still applies |

## Instances, ports and files

- Instance: `main` for the main checkout, the worktree folder name for a worktree.
- Ports: the main checkout uses the configured ports. A worktree takes the first free slot k (1–9) and every port shifts by k×10 (8001 → 8011). The slot is kept until `down`. Steps without a port are not shifted; a launched app is usually one per machine, so check one instance at a time.
- State and logs: `<main repo>/.devkit/runtime/<instance>/state.json` and `<service>.log`. `devkit:clean-temp` never touches `.devkit/`.
- Records: `up` writes a `runtime` record with `record_run.py` (see [record_run.py](../../check/scripts/record_run.py)): `.devkit/work/<task>/runs/` with `--task`, else `.devkit/runs/`.
- The harness stops only the process groups it started and the launched apps whose `stop` it has. `down` waits for each port to free and warns when something else still holds it, or when a launched app has no `stop`.

## Guard

The devkit guard still asks before direct server commands (`npm run dev`, `bootRun` …). A repo can let specific ones through in `.devkit/guard.json`; each pattern must match a whole command segment:

```json
{"allow_server": [{"pattern": "npm run dev( .*)?", "reason": "web dev server for screen checks"}]}
```
