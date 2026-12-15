---
name: setup
description: Build or extend the team's shared rules skeleton (docs/rules), local CLAUDE.md and .gitignore from a repo fingerprint and a short interview. Use for "set up devkit", "make a dev rules skeleton", "add CLAUDE.md".
argument-hint: "[repo path]"
---

# devkit base setup

Follow [method.md](references/method.md): shared source of truth `docs/rules/` + local router `CLAUDE.md`, short table-first style, policies that go into every project. Fill rule-table rows only from the fingerprint and user answers; write nothing without evidence.

| Reference | When |
|---|---|
| [method.md](references/method.md) | At the start |
| [interview.md](references/interview.md) | 🛑A |
| [templates.md](references/templates.md) | Step 2 |
| [templates-onboarding.md](references/templates-onboarding.md) | Step 2, only when the onboarding guide was approved at 🛑B |

Run the scripts (no need to read them). Put their output in the scratchpad.

## 0. Check the target

- Check the repo root (argument or current directory), current branch and working-tree state. If it is not a git repo, ask whether to proceed without history.
- If `CLAUDE.md` or `docs/rules/` already exists, this is **extend** mode. Treat the existing docs as the source of truth and add only missing files and sections. Never overwrite.
- If `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `.cursorrules`, `.github/copilot-instructions.md` or install docs exist, read them as evidence (README often has run commands, ports and access paths). Do not delete or move them.

## 1. Collect the fingerprint

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/setup/scripts/scan_repo.py" <repo root> --out <scratchpad>/fingerprint.json > <scratchpad>/fingerprint.md
```

From `fingerprint.md` use only what this step needs: Layout (sub-projects), Runtime environment (versions, profiles, ports, proxies), CI, DB type, Existing rules and AI config, `.gitignore` and Tracked docs/ files count, Code style, Git (remote host, branches, Merge targets, commit convention, trailers). The fingerprint names no language, framework or tool: settle those by reading the build, package, task and config files its Layout shows, whatever the stack. For environment facts not in the fingerprint, read config files, CI and scripts directly and record each file read in the "Evidence files" table of `decisions.md`.

Check commands: run `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/check/scripts/discover.py" <repo root> > <scratchpad>/checks-evidence.md` and infer lint / type / build / test per subproject as `${CLAUDE_PLUGIN_ROOT}/agents/check-runner.md` "Find the commands" step 2 describes (evidence and source per row; run nothing). They are confirmed in the environment check.

If "Possible plaintext secrets" appears, report the locations only. Never print the values or copy them into docs.

## 🛑 A. Interview

Ask with AskUserQuestion only the [interview.md](references/interview.md) items the fingerprint did not settle. For environment values, show what the fingerprint found and ask only whether it is right. Record answers in `<scratchpad>/decisions.md`.

Read the user's own work document language option (the language devkit writes analysis docs and run records in) with `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/setup/scripts/plugin_option.py" get docs_language` (empty means English).

## 🛑 B. Setup plan approval

Show everything at once and get approval. Create no files in the repo before approval.

- Files to create, one line each, including the empty `docs/rules/glossary.md`. State that layer docs hold fact rows only (applies-to path, language, runtime, aliases, reference files) and that rule rows are added later by `devkit:suggest-skills`
- Whether to create an onboarding guide (`docs/guide/`) and its step list
- Lines to add to `.gitignore` (or "no change" and why if all are present) and the fingerprint's Tracked docs/ files count. Run `git check-ignore -v <path>` for every planned path — if a file meant to be shared is ignored, add it to the allow list or rename it to match an existing allowed name
- Whether repo-wide file checkers (nohttp, license headers, markdownlint, spell check, etc. — find them in CI and build config) also apply to the new docs, and if so, that the docs will follow those rules
- Settings file: the ".claude/settings.json" section of [templates.md](references/templates.md) — `attribution` or `DEVKIT_AI_TRAILER` depending on the AI attribution answer. If the team-devkit answer is yes, `.claude/settings.json` (no install keys; each teammate installs devkit); if no, `.claude/settings.local.json`
- `.devkit/checks.md` rows confirmed in the environment check (local, never in `docs/rules/`), in the format of `devkit:check` step 2
- If the app-start answer is yes, the target is a git repo (the harness needs one) and `.devkit/runtime.json` does not exist: its steps (`mode`, `cwd`, `cmd`, `port` when it has one, `health` or `health_cmd`, `stop`, `open`, `depends`) and preflight ports, each with its evidence file, in the format of [config.md](../run-app/references/config.md). Leave out a step whose command has no evidence and say so. Credentials go only in an `env_file` path, never in the config
- In extend mode, what will be added to each existing file
- Work document language option: when the document language answer differs from the current option, `<current or empty> → <answer>` (English means empty). It is the user's own setting for every repo, not a repo file; say so

## 2. Write

Order: `docs/rules/` (README → common → git → environments → glossary (empty skeleton; never overwrite an existing one) → layer docs) → `docs/guide/` (if created) → `CLAUDE.md` → `.gitignore` → `.claude/settings.json` or `.claude/settings.local.json` → `.devkit/checks.md` (if any rows were confirmed) → `.devkit/runtime.json` (if approved).

- Use [templates.md](references/templates.md) as the skeleton. Fill `{{…}}` slots from the fingerprint and answers; delete the whole row when there is no evidence.
- Write environment values with their source (link to the config file) and add "as of" and "checked scope". Values the user confirmed get "user confirmed"; otherwise "from config files · not verified by running or connecting". Values with no evidence at all are `unverified`. For credentials, write only how they are delivered.
- Only add to existing files with Edit, preserving line endings (CRLF/LF).
- If the plan changes the work document language option, run `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/setup/scripts/plugin_option.py" set docs_language "<language or empty>"`. If it fails, tell the user to set it in `/plugin` > devkit > Configure options > Work document language.
- Do not commit. If asked, use `devkit:commit`.

## 3. Check

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/setup/scripts/check_docs.py" <repo root>
```

It checks `CLAUDE.md`, `docs/rules`, `docs/guide`, `.claude/agents` and `.claude/skills`. ERROR: broken links, secret-shaped values, unfilled `{{…}}`, agent frontmatter. WARN: inline-code identifiers with no evidence in the repo, broken links from the root README into `docs/rules` or `docs/guide`, length.

- Fix every `ERROR` and run again.
- If `.devkit/runtime.json` was written, run `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/run-app/scripts/runtime.py" --repo <repo root> status`. It reads the config and starts nothing; fix what it rejects.
- For a no-evidence identifier WARN, check whether it was copied from another project or is a typo, and fix it. If it is an intended external name (a tool or standard in use), rerun with `--allow <identifier>` and report why.
- Check by hand: does `CLAUDE.md` only link to rules instead of copying them, are there no general-knowledge rows, can every row's evidence be found in `fingerprint.md` or `decisions.md`?

## 4. Report

Report files created or changed, interview decisions, the work document language option change (applies after Claude Code restarts), check results and remaining WARNs, `.gitignore` changes, `unverified` environment values, and `.devkit/runtime.json` as not verified by running until the first `devkit:run-app up`. Then suggest `devkit:suggest-skills` in one line as the next step (pinpoint rules, skills and agents for this repo).
