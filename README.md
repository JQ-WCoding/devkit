# devkit

English | [한국어](README.ko.md)

A Claude Code team dev kit that sets up the same development workflow in any repository and any business domain. It ships no project rules up front and depends on no task tracker (Jira, Notion, Obsidian, GitHub Issues …). It contains the **workflow** (analyze → implement → verify → commit → push → PR/MR), **working principles** (minimal scope, claim only what was checked, optional verification, human approval points), and **tools that grow evidence-based rules and skills for each repository**.

Skills and docs are written in English; Claude answers in the language of each request (Korean in, Korean out; English in, English out), a rule the session hook injects (to pin one reply language, add `"language": "korean"` or your language to your own `~/.claude/settings.json`, not to repo settings), and `devkit:setup` writes repository docs in the language chosen in its interview.

## What's inside

| Stage | Name | What it does |
|---|---|---|
| Always | Session hook `using-devkit` | Injects the judgment principles (8 lines) at session start, resume, clear and compaction. A repo's `CLAUDE.md` and `docs/rules/` take precedence |
| Always | Guard hook `hooks/guard.py` | Enforces Git and server-start rules in code right before shell commands run (see "Guard hook") |
| Analyze | `/devkit:analyze` | Reads a requirement, issue or bug from any source; traces current code → gap → impact → common risk check → implementation plan in an analysis doc; asks for approval and freezes the approved copy. On request, a cross-check mode has separate analysts read intent sources and current state, compares them with a script that keeps code-only findings from becoming rules, and asks only the disagreements |
| Implement | `/devkit:develop` | Implements the approved plan, DB change and rollback SQL (`00_check` → `01_change` → `99_rollback`, run by a person), verification and regression check (executable premises run before the report; a false one goes back to analyze; `keep`/`repro` rows are captured on pre-change code before the first edit with `skills/check/scripts/baseline.py` and compared after, and a repro that already passes goes back to analyze), per-requirement report |
| Screens | `/devkit:develop-screen` | Builds screens from a screen design document (attached or local pptx, pdf, slide images, or a link a connected tool reads): splits pages, writes a per-screen spec with status, traces impact, designs DB changes, approval gate, implements, writes SQL, compares the result with the mockup and reports per feature number. Repo specifics (folders, layers, status symbols, glossary, checks) come from the local `.devkit/develop-screen/profile.md` |
| Verify | `/devkit:check` | Runs only the lint, type, build and test commands related to the change, then writes a run record. Commands come from the local `.devkit/checks.md` or the repo rules; otherwise Claude infers them from language-neutral evidence (files, CI command lines, shell blocks in docs), confirms them with you once and records them (user-invoked only) |
| Run | `/devkit:run-app` | Brings the app up the way a user runs it — web and API servers, a desktop app, a simulator or emulator, a game build — from the repo's local `.devkit/runtime.json`, so a change can be tried hands-on: steps that serve, run once (build, install) or launch (hand the app to the OS or a device), readiness by URL, port, log line, process or a command, preflight (DB tunnel), logs and state per checkout, separate ports per worktree. After `up` it prints where to open it and hands over a checklist from the analysis doc; the user's result is recorded with `--by user` and counted as human-verified. Without the config it offers to write one. Never opens tunnels, never takes over a port in use |
| Commit | `/devkit:commit` | Commits named files following the repo's Git rules |
| Push | `/devkit:push` | Checks outgoing commits and whether the remote is ahead, blocks protected-branch and force pushes, then pushes |
| PR/MR | `/devkit:pr-publish` | Review → title and body draft → confirmation → create or update the PR/MR with `gh`/`glab`. Pins the remote SHA, publishes only what it reviewed and stops if the remote moved. Branches that change `docs/rules/` or `.claude/` get a "Rules / devkit changes" section |
| Parallel | `/devkit:parallel-work` | Splits a request into independent tasks and runs them in parallel workers (subagents; Orca or Herdr sessions when started inside those terminals), each edit task in its own git worktree. After confirmation it commits, merges, runs the integrated check and cleans up; fixes go to a fresh worker with the consolidated brief |
| Cleanup | `/devkit:clean-temp` | Lists temp files left during work (dry-run folders, `.bak`/`.tmp`, root temp scripts, captures) and other sessions' scratchpads, and moves only the chosen ones to the OS trash. Never touches tracked files or protected paths; repo-specific protections go in `.devkit/clean-temp/config.json` (user-invoked only) |
| Review | `/devkit:peer-review` | Reviews teammates' commits on a shared branch since the last review (commit format per `docs/rules/`, must-fix vs optional defects; findings that conflict with the glossary or rest on unrecorded premises become questions; changes to configured shared paths by anyone but their steward are listed as proposals), drafts per-developer feedback and tracks findings until fixed |
| Setup | `/devkit:setup` | Lays down the shared rules skeleton `docs/rules/` (common, Git, environments, an empty glossary; layer docs and onboarding when needed), the local router `CLAUDE.md` and `.gitignore` |
| Setup | `/devkit:suggest-skills` | Proposes rule rows, project skills and agents from code pinpoints, repeated tasks and user corrections, each at the highest level that would stop the mistake (structure, type, lint/hook, test, doc); builds only the chosen ones and hands code-level enforcers to `analyze` |
| Setup | `/devkit:improve-skill` | While you work in a project, fixes one of that project's own skills (e.g. `.claude/skills`) that you keep correcting: checks it for overlap with the skills you already use, diagnoses each correction against the authoring rules, edits only that skill after approval and checks it. Not for plugin or user-level skills (user-invoked only) |
| Explore | Agent `devkit:code-reader` | Handles multi-file exploration and returns only conclusions (session model, low effort, read-only) |
| Verify | Agent `devkit:check-runner` | Runs the lint, type, build and test commands for a change and returns exit codes and only the related errors, ending in `CHECKS: PASS`, `CHECKS: PASS (<k> not run)` or `CHECKS: FAIL`. Commands it only inferred are not run: it returns them as candidates, ending in `CHECKS: UNCONFIRMED`. Skips installs, DB-backed tests and servers and lists them as `needs install` / `not run` (session model, low effort, no source edits) |
| Screens | Agent `devkit:spec-analyst` | Reads design document pages (text, notes, mockups) into the develop-screen spec template; marks guesses `Estimate:` and unclear status as needs confirmation (session model; writes only the spec file) |
| Verify | Agent `devkit:verifier` | Judges the diff against an analysis doc's or screen spec's requirement and keep-as-is items as met / not met / cannot tell with `file:line` evidence, plus executable premises from run records (`keep` met = before + after `same`; `repro` met = before `red` + after `green`), ending in `VERDICT: PASS` / `VERDICT: PASS (<k> not run)` (recorded as PARTIAL) / `VERDICT: FAIL` (session model and effort, read-only) |

The common risk checklist in `analyze` covers failure points that recur in every domain. It answers only the questions this change touches, with `file:line` evidence or `needs confirmation`:

| Area | Sample question |
|---|---|
| Data and transactions | What is left behind if it fails half-way? |
| Concurrency and duplicates | What if two people change it at once, or the same request arrives twice? |
| State | Does a cancel reverse every trace of the original? |
| Numbers and time | Where does rounding happen? Which time zone is "today"? |
| Permissions and security | Can changing an ID expose someone else's data? |
| External integrations | If the other side does not answer, how is the result confirmed? |
| Volume and performance | Is the DB called once per list row? |
| History and operations | Is who changed what recorded? Can a failure be rerun? |
| Deployment and compatibility | Does old code run on the new schema? Can it be rolled back? |
| Display and errors | Is a failure hidden as success? |

It also recommends at most 3 design principles (SOLID, DRY, composition over inheritance, language idioms) for the languages of the changed files — the GitHub Octoverse 2025 top 10 plus Kotlin — only where this change shows the signal. They are recommendations, not requirements: a project records adopt or decline in its layer doc, and declined ones are not suggested again.

Blueprints `suggest-skills` proposes when the conditions fit: a project-specific flow skill (adds this repo's own steps on top of `analyze` and `develop`), `db-analyst`, `knowledge-reader` and format-analyst agents, `visual-docs`, and external-tool skills.

## Workflow

Every repository follows the same order. A person decides at the highlighted points; the plan approval stops only when a human must decide (open questions, a DB change, shared modules, a delete), otherwise the plan is shown and work goes on.

```mermaid
flowchart LR
  A["analyze"] --> H1(["approve the plan (when needed)"]) --> D["develop"] --> C["check (optional)"] --> CM["commit"] --> P["push"] --> R["pr-publish: review"] --> H2(["confirm"]) --> PR["PR/MR published"]
  classDef human fill:#e8eefb,stroke:#2f5bd3,color:#1e3a8a
  class H1,H2 human
```

1. First time in a repo: `/devkit:setup` → answer a few interview questions and approve the setup plan to get the rules skeleton.
2. Per task: `/devkit:analyze <issue link, file or requirement>` → approve when asked → `/devkit:develop` (checks run through `check-runner`, and `verifier` judges the result against the analysis doc before it is reported done) → `/devkit:check` if needed → `/devkit:commit` → `/devkit:push` → `/devkit:pr-publish`.
3. As a reviewer: `/devkit:peer-review` → review what teammates pushed to the shared branch since last time. The first run builds `.devkit/peer-review/config.json` from `docs/rules/git.md`.
4. Several independent requests at once: `/devkit:parallel-work <numbered requests>` → approve the task split when it has open points → workers run in parallel → confirm commit, merge and the integrated check.
5. Occasionally: `/devkit:suggest-skills` → get evidence-backed candidates for this repo's rule rows, skills and agents, and build only the chosen ones. Claude does not suggest it on its own; run it when you think something repeats often. To fix a project skill you keep correcting, run `/devkit:improve-skill <name>`.

Analysis docs, the frozen `analysis.approved.md`, cross-check runs (`cross-check/`) and work SQL live in `<repo>/.devkit/work/<task ID>/` (excluded from Git). Run records (`check-runner`, `verifier`, runtime, DB and baseline verdicts) are JSON files in its `runs/` folder, written by `skills/check/scripts/record_run.py` (schema `devkit.run/1`; `.devkit/runs/` without a task). It prints the verdict word (`PASS`, `FAIL`, `PARTIAL`) that reports quote. A PARTIAL or FAIL check or verifier record names the rows left. `run-app up` writes an `up` record (started, not checked); a hands-on check of the app, by Claude or the user, is a `runtime` record.

How far a task got comes from one rule, `skills/check/scripts/task_status.py` (cases in `task_status_cases.json`, which kitdeck reads too): analyzing → approved → checked → tried (hands-on) → verified → **done** when the newest verifier is PASS or PASS (k not run), nothing was recorded after it and the newest checks and hands-on records are not FAIL. A check by the user is a mark, not a required step; a task that stops early simply shows the stage it reached. `devkit:develop` runs the verifier last and ends its report with the `STATUS:` line.

## Setting up a repository

`/devkit:setup` reads the repository first and asks only what it cannot find out.

| Step | What happens |
|---|---|
| 1. Scan | A script collects language-neutral evidence (layout, CI, config ports and profiles, schema folders, shared modules, the existing commit convention); Claude reads the build and config files it points to to settle the stack and infer check commands |
| 2. Interview | Asks only what the scan cannot settle, in two or three rounds, each question with a recommended answer |
| 3. Plan approval | Shows the list of files to create. Nothing is written before approval |
| 4. Write | Writes only what has evidence. Existing docs are extended, not overwritten. If you allowed Claude to start the app, it also writes the local `.devkit/runtime.json` for `/devkit:run-app` |
| 5. Check | Looks for broken links, secret-shaped values and unfilled placeholders |

Questions the interview asks, for example:

- May Claude start and stop the app (servers, desktop app, simulator …) for hands-on checks?
- Who runs DB write SQL?
- How far may Claude go with commit, push and PR?
- Add AI attribution to commits and PRs?
- Will every teammate use devkit?
- Are the local ports and profiles found in the scan right?

What the repository gets:

```text
my-repo/
├─ docs/rules/              # in Git: the single source of team rules
│  ├─ README.md             #   index
│  ├─ common.md             #   working principles, what to ask first, running, verification
│  ├─ git.md                #   commit format, branches, PR/MR, never-do list
│  ├─ environments.md       #   local and deploy values with their sources
│  └─ backend.md …          #   layer docs, when needed
├─ docs/guide/              # in Git: onboarding for new teammates (optional)
├─ .gitignore               # lines added for local files
├─ CLAUDE.md                # local by default: links to docs/rules only
└─ .claude/settings*.json   # AI attribution setting: settings.json if the whole team uses devkit, else settings.local.json
```

`CLAUDE.md` copies no rules and only links to `docs/rules/`, so there is one place to change a rule.

### Rolling out to a team

Each person installs devkit; setup runs once per repository.

| Who | Steps |
|---|---|
| First person | Install devkit → `/devkit:setup` in the repo → commit and push the created files |
| Everyone else | Install devkit → `git pull` → start with `/devkit:analyze`. No setup needed |

devkit skills read `docs/rules/` directly. To change a rule for everyone, edit that folder and commit.

## Requirements

**Python 3.8+.** Hooks, scans and checkers all run on Python. No other runtime is needed, except Git Bash on Windows to start the hooks.

| OS | Install | Check |
|---|---|---|
| macOS | Included (otherwise `xcode-select --install` or `brew install python`) | `python3 --version` |
| Linux | Distribution package (`apt install python3` etc.) | `python3 --version` |
| Windows | Python from python.org or the Microsoft Store, plus Git Bash (Git for Windows) | `py --version` in a new terminal |

Hooks run the command in the plugin option **Python command**, or `python3` when it is unset, through `sh` (Git Bash on Windows). On Windows, `python3` is often the Microsoft Store stub in `WindowsApps` rather than a real Python, and the legacy python.org installer provides no `python3` at all; then the hooks fail. Set the option to `py` (the launcher in `C:\Windows\py.exe`) or the full path to `python.exe` (check with `where.exe python py`): `/plugin` > devkit > Configure options > Python command, then restart Claude Code. A hook that fails to start never blocks the session (`onFailure: continue`).

**Work document language.** devkit writes analysis docs, decision logs and run record text in English. `/devkit:setup` sets this to the document language you choose in its interview; to change it yourself, set `/plugin` > devkit > Configure options > Work document language (for example `Korean`) and restart Claude Code; a language set in the repo rules wins. Template headings, IDs, verdict words and `STATUS:` lines stay as they are, so readers such as kitdeck work the same.

**kitdeck.** Inside a [kitdeck](https://github.com/JQ-WCoding/kitdeck) terminal (`KITDECK_SESSION` set) or a Herdr terminal (`HC_TERMINAL_ID` set; the file goes to `~/.local/state/kitdeck/status`, which kitdeck's Herdr mods read), a hook writes which devkit skill or agent the session is running, or whether it waits for you, to a status file kitdeck shows per session. Elsewhere the hook does nothing.

## Install

Needs: Claude Code, Python 3.8+, Git. `gh` or `glab` for publishing PRs/MRs.

From GitHub ([JQ-WCoding/devkit](https://github.com/JQ-WCoding/devkit)):

```bash
claude plugin marketplace add JQ-WCoding/devkit
claude plugin install devkit@devkit
```

Inside a session: `/plugin marketplace add JQ-WCoding/devkit`, then `/plugin install devkit@devkit`. Restart Claude Code after installing.

From a zip file (for teammates without access to the GitHub repo):

1. Unzip `devkit.zip` somewhere permanent, not a downloads folder you clean up; updates reuse this folder. The `.claude-plugin` folder must sit directly inside it (if unzipping created `devkit/devkit/`, use the inner one).
2. Register and install:

   ```bash
   claude plugin marketplace add <unzipped folder>
   claude plugin install devkit@devkit
   ```

3. Restart Claude Code and type `/devkit:`. If skills such as setup, analyze and commit appear, it is installed.

To update from a new zip, delete the old folder, unzip the new one in the same place, then run the update commands below.

Update: `claude plugin marketplace update devkit`, then `claude plugin update devkit@devkit`, then restart Claude Code.

## Enable by default in a team repo

Optional, by hand: `devkit:setup` does not write these keys, because teammates who got devkit as a zip may not reach the GitHub repo. If every teammate can reach it, add this to the team repo's `.claude/settings.json` (tracked in Git). When a teammate trusts the repo, the marketplace is registered and the plugin is enabled.

```json
{
  "extraKnownMarketplaces": {
    "devkit": { "source": { "source": "github", "repo": "JQ-WCoding/devkit" } }
  },
  "enabledPlugins": { "devkit@devkit": true }
}
```

- For a mirror on another Git host: `{ "source": "git", "url": "https://<host>/<group>/devkit.git" }`.
- Each teammate may need to download it once with `claude plugin install devkit@devkit --scope project`.
- In that case set `.gitignore` to `.claude/*` plus `!.claude/settings.json` rather than ignoring all of `.claude/` (`devkit:setup` asks about this in its interview).

## Guard hook

Rules that must hold every time, without exception, are enforced in code (deterministic) rather than prose (advisory). Prose keeps only the principles that need judgment, which cuts per-session tokens. The hook runs the Python command option (`python3` when unset) through `sh` on macOS and Linux and Git Bash on Windows.

| Decision | Commands (Bash and PowerShell tools) |
|---|---|
| Deny | `git add .`, `-A`, `-u`; `git commit -a`, `-n`, `--no-verify`; `git push -f`, `--force`, `+ref`, `--no-verify`; commit messages containing AI attribution (`Co-Authored-By: Claude`, `Generated with Claude Code`) via `-m`, heredoc or a `-F` file |
| Ask | `--force-with-lease`, `--amend`, pushes to protected branches (`main`, `master`, `release/*`, `prod*`), server and container starts (`bootRun`, `spring-boot:run`, `npm run dev`, `docker compose up` etc.), unless they match the repo's `.devkit/guard.json` `allow_server` patterns; with `.devkit/runtime.json` the message points to `devkit:run-app` |
| Deny (zsh only) | Unquoted words zsh fails on but bash passes through: a word starting with `==` such as an `echo ====` separator or `[ "$a" == "$b" ]`, a `VAR==x` value, and an option glob such as `--include=*.java`. The message gives the quoted form (`'===='`, `--include='*.java'`) |

- Turn off: `/plugin` > devkit > Configure options > Git guard (per user), or `DEVKIT_GUARD=off` in the settings `env` (use this to set it for a whole repo). Restart Claude Code after changing an option.
- Repos that want AI attribution: `DEVKIT_AI_TRAILER=allow` in the settings `env`.
- The setting that stops attribution from being written at all (`"attribution": {"commit": "", "pr": ""}`) is written by `devkit:setup` according to the interview answer.
- A guard error never blocks work (`onFailure: continue`). Ambiguous commands pass (missed detection over false positives).
- Tests: `python3 -I hooks/guard_test.py`, `python3 -I hooks/session_start_test.py`, `python3 -I hooks/kitdeck_status_test.py`, `python3 -I skills/setup/scripts/plugin_option_test.py`; harness and run records: `python3 -I skills/run-app/scripts/runtime_test.py`, `python3 -I skills/check/scripts/record_run_test.py`, `python3 -I skills/check/scripts/task_status_test.py`; design document split: `python3 -I skills/develop-screen/scripts/extract_deck_test.py`; cross-check: `python3 -I skills/analyze/scripts/cross_check_test.py`

## Changing principles or adding skills

- Working principles: `skills/using-devkit/SKILL.md`. It goes into every session, so keep only short judgment rules there. Rules that code can decide go into `hooks/guard.py`, with cases in `guard_test.py`.
- New skills: follow `skills/suggest-skills/references/skill-authoring.md` and check with `python3 -I skills/suggest-skills/scripts/check_skill.py skills/<name>`.
- Manifest check: `claude plugin validate .`
- The installed copy is per version. To ship changes to the team, bump `version` in `.claude-plugin/plugin.json` (`plugin update` ignores changes at the same version). Pushing that bump to `main` creates the `vX.Y.Z` tag and GitHub release (`.github/workflows/release.yml`); edit the generated notes on GitHub if needed.
- Anything that differs per project (module names, paths, naming) does not belong in devkit. Put it in each repo's `docs/rules/` and `.claude/`.
- A new rule or skill step cites a real failure it would have prevented (a commit, a session excerpt or a run record). An idea from a review or another tool stays a candidate until such a failure shows up.
- Keep prompts to their core and load text only when it is needed: a reference file is linked from its `SKILL.md` (or a linked reference) with when to read it. `python3 -I tests/load_structure_test.py` checks this and prints the always-loaded and per-skill word counts (no limits). Every `*_test.py` runs on pull requests and pushes to `main` (`.github/workflows/test.yml`) and again before tagging.

## Status

0.15.4 · 2026-11-23. Released under the MIT License (see `LICENSE`).
