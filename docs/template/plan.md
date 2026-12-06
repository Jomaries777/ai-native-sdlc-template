# Plan: AI-native SDLC template repository

Status: **APPROVED — gate 1, 2026-12-04**
Spec: [spec.md](spec.md) · Intent: [intent.md](intent.md)

## Tech
Python 3.12 (`requires-python >=3.12`), uv, Spec Kit (`specify-cli`), pytest,
ruff, mypy, pre-commit, gitleaks, bandit, pip-audit, Semgrep OSS, GitHub
Actions, `gh` CLI. Placeholder package `app` in `src/app/` with a Typer-free
`__main__` (stdlib `argparse`) exposing `--version`. Deploy target: none.

## Design choices (each with one rejected alternative)
| Choice | Rejected alternative | Why |
| --- | --- | --- |
| GitHub **template repository** + `scripts/bootstrap.sh` | cookiecutter / copier | You asked for a GitHub template; keeps "Use this template" one click, no extra tool |
| Bootstrap applies labels + ruleset via `gh api` | Document them as manual clicks | Templates don't copy settings; a script is repeatable and testable (TPL-004) |
| Template criteria use `TPL-NNN`, docs in `docs/template/` | Put template spec in `specs/000-*` with `AC-NNN` | Avoids AC-ID collisions and a non-empty `specs/` in every new repo |
| Claude-token workflows skip when secret is absent (`if: secrets... != ''` via env check) | Let them fail until configured | Template must be green on first push (TPL-003, TPL-021) |
| Deploy job gated by repo var `DEPLOY_ENABLED` | Delete deploy steps from template | Keeps the full Part 7 pipeline in place, inert until you opt in |
| Commit Spec Kit output (`.specify/`, agent command folders) | Run `specify init` in bootstrap | Pinned, reviewable, works offline; bootstrap only renames |
| Pin actions to SHAs from day one | Pin later (guide Part 7 Step 5) | Cheaper to do once while writing the files |
| `guard.py` + `settings.json` committed **last** in Phase 1 | Commit first | The guard blocks workflow edits and pushes to main, which we need while building |
| Public repo: only `pull_request` (never `pull_request_target`); secret jobs check same-repo origin | Restrict Actions to collaborators only | Fork PRs get no secrets by default; explicit origin checks cover `workflow_run` (TPL-045) |
| Bootstrap enables CodeQL default setup only if the new repo is public | Always add a CodeQL workflow | CodeQL fails on private repos on GitHub Free |

## Riskiest parts and how we test them
1. **Spec Kit flags drift** (`--integration agy` may differ) → run
   `specify --help` first; record the exact version in `GUIDE-MAP.md`.
2. **Ruleset via API** shape/plan limits on GitHub Free private repos →
   dry-run against this repo, then re-run to prove idempotency (TPL-004).
3. **Workflows green with no secrets** → push Phase 1 and watch the Actions
   tab before adding Claude workflows (TPL-003, TPL-021).
4. **Guard regexes** too broad/narrow → table-driven pytest over sample
   commands and paths (TPL-040, TPL-041).
5. **Coverage gate on empty project** → `--cov-fail-under=80` with one tested
   function in `src/app/` so coverage is 100% from the start.
6. **Public repo exposure** → gitleaks in pre-commit plus a one-off
   `gitleaks detect` over full history before the repo goes public; review
   every workflow's trigger and `permissions:` against TPL-045.
7. **Playwright cost** → Chromium install only in the `acceptance` job and only
   when `tests/acceptance` has a test using the `page` fixture.

## Prerequisites (one-time, on your Mac — not installed yet)
- `uv` (missing), `specify-cli` (missing), `pre-commit` (via `uv add --dev`).
- Already present: git 2.50, gh 2.103 (logged in), Python 3.15, Claude Code.

## Phases (one branch + PR each; you merge every PR = gate 2)
**Phase 0 — Repo (after you approve this plan)**
Create **public** repo `ai-native-sdlc-template`, mark as template, commit
`docs/template/` + the guide to `main` as the only direct push. Then the
ruleset goes on.

**Phase 1 — Weekend 1 guardrails (Parts 1–2)** → TPL-001–003, 010–015, 040–042, 050–051
Spec Kit scaffold (both integrations), `pyproject.toml`, `src/app/`,
`Makefile`, `CLAUDE.md`, `.pre-commit-config.yaml`, `ci.yml`,
`scripts/check_ac_coverage.py`, skills (`write-intent`, `spec-policy`),
`.claude/claude-security-guidance.md`, `tests/template/`, `.mcp.json`
(Playwright), `ui-review.yml`, screenshot steps in `ci.yml`,
`scripts/post_screenshots.sh`, then `.claude/settings.json` +
`.claude/hooks/guard.py` last.

**Phase 2 — Weekend 2 gates (Part 3)** → TPL-004, 005, 020, 021(review), 024, 045
`claude-review.yml`, `REVIEW.md`, `release.yml` (build-only),
`scripts/bootstrap.sh` (labels, ruleset, CodeQL if public), `SETUP.md`.

**Phase 3 — Parallel agents + loop (Parts 4b, 5)** → TPL-025, 030–032
`.agent/rules/project.md`, `AGENTS.md`, `scripts/agent_token.py`,
`python-style` skill, `verifier` subagent, `check_plan_sync.py`,
`evals/` + `run_evals.sh` + `evals.yml`, `detect.py` + `bands.yaml` +
`monitor.yml`.

**Phase 4 — Hardening + gaps (Parts 7–8)** → TPL-021–024, 026, 043, 052–053
Release build-once + deploy gate + window, `rollback.yml` (with `target`),
`deploy-staging.yml`, `smoke.py`, `flags.py/.toml`, `dependabot.yml`,
`CODEOWNERS`, `ci-triage.yml`, `intent-to-spec.yml`, runbooks,
locked-tests guard, security evals, `LESSONS.md`, `tools/deploy_mcp.py` +
its `.mcp.json` entry and permissions, `GUIDE-MAP.md`.

**Done =** all TPL criteria have passing tests, CI green on `main`, and a
throwaway repo created via "Use this template" + `bootstrap.sh` passes CI
on first push; then delete that throwaway repo (with your OK).

## Not automated (stays in SETUP.md for you)
`/install-github-app`, GitHub App + `.pem`, `SEMGREP_APP_TOKEN`, Aikido,
Dependabot alerts, `production` environment, `PROD_URL`, `DEPLOY_ENABLED`.

## Phase 1 notes (as built, 2026-12-04)
- **Spec Kit 1.4.8.dev0** (installed from git main). Commands are now skills
  named `/speckit-specify`, `/speckit-plan`, ... (hyphen, not the guide's dot).
  A second integration needs `specify integration install claude --force`.
- **Tool pins:** actions pinned to commit SHAs now (part of TPL-023 pulled
  forward): checkout v7.0.1, setup-uv v10.3.3 (newest release at least two
  weeks old), upload-artifact v7.0.2. Pre-commit: ruff v0.17.6, gitleaks
  v8.30.0. Playwright MCP pinned to 0.0.86 instead of `@latest`.
- **Guard is stricter than the guide's sample:** also blocks tag pushes (gate
  3), any push while on `main`, `gh workflow run`, NotebookEdit on protected
  paths, and locked tests (Gap 2 pulled forward). It ignores quoted text and
  heredocs, so a commit message mentioning "deploy" isn't blocked. The guide's
  bare `--force` / `\bdeploy\b` rules were narrowed for the same reason.
- **Hooks use `$CLAUDE_PROJECT_DIR`**, so they work from subfolders and worktrees.
- **Dev dependency added:** `pyyaml`, so `tests/template/` can parse workflows.
- **Checkout uses `persist-credentials: false`**; the screenshot step gets push
  access through `gh auth setup-git`, and only for same-repo PRs.
- **`.gitleaksignore`** holds one false positive (tool names in intent.md).

## Phase 2 notes (as built, 2026-12-04)
- **Bootstrap** is `scripts/bootstrap.sh` (checks for uv) calling
  `scripts/bootstrap.py` (stdlib only, testable with a fake `gh`). Flags:
  `--dry-run`, `--skip-github`, `--force`. It refuses to rename a repo that is
  itself a template, and refuses names that are Python keywords or stdlib
  module names, as well as unsafe ones (TPL-044).
- **Also enables Dependabot alerts**, which the plan had left as a manual step
  in SETUP.md.
- **Ran on this template repo** (name `app`, so no rename): the existing
  `main` ruleset was updated in place to require `lint, unit, acceptance,
  security, ui-review`; the `ui-approved` label, Dependabot alerts and CodeQL
  default setup are on. A second run changed nothing.
- **claude-review** uses claude-code-action v1.0.284 (SHA-pinned) with
  `allow_fork_prs: "false"` and only `gh pr diff/view/comment`, Read, Grep and
  Glob tools. It skips with a notice until `CLAUDE_CODE_OAUTH_TOKEN` exists.
- **Guard hook** now skips when `guard.py` is missing (an older checkout used
  to block every tool call).
- **Workflow files** for this build are written through the shell with your
  per-build permission; `guard.py` itself is unchanged.
- **TPL-001 scope:** SETUP.md and docs/ still mention `app` as the
  placeholder name on purpose; the rename covers code, config and titles.

## Phase 3 notes (as built, 2026-12-04)
- **Agent rules:** `.agent/rules/project.md` (Antigravity) and `AGENTS.md`
  (Junie) point at CLAUDE.md, the security guidance and `spec-policy`, and
  carry the identity rules: commit as `<tool>-agent`, add a `Model:` trailer,
  run `gh` with the App token. CLAUDE.md gained a short "Parallel lanes" section.
- **`scripts/agent_token.py`** reads the project name from pyproject.toml, so
  the bootstrap rename needs no change there; `AGENT_CONFIG` overrides the path.
  It imports `jwt`/`httpx` only when fetching, so the tests need neither.
- **Evals:** `scripts/run_evals.py` (Python instead of the guide's
  `run_evals.sh`, so it can be tested with a fake runner). It defaults to
  `--base HEAD`, so a PR that changes CLAUDE.md is evaluated with that change.
  `evals/_example/` shows the shape and is skipped; with zero evals the run
  passes. `evals.yml` pins Claude Code 2.1.329 and skips without the token.
- **Monitor:** `scripts/detect.py` compares the newest 5 CI runs on main with
  the 30 before them (Laplace-smoothed baseline, z score) and applies
  `bands.yaml`. At 2 sigma or more it opens one "Monitor: CI pass rate
  dropped" issue with an intent draft, never a duplicate. The 3-sigma runbook
  step and the runbooks themselves land in Phase 4. Runs daily 09:00 Manila.
- **Bootstrap** also renames `app` in `evals/_example/check.sh`.

## Phase 4 notes (as built, 2026-12-04)
- **Release:** the build job checks the Sunday-noon window first, runs
  `make test`, builds once, smoke-tests the wheel (`scripts/smoke.py --wheel`),
  uploads `dist/` and creates the GitHub release. The deploy job downloads
  that same artifact, calls `scripts/deploy.sh production`, smoke-tests
  `PROD_URL`, and starts `rollback.yml` with the previous tag if anything fails.
  It only runs when `DEPLOY_ENABLED` is `true`.
- **One deploy hook:** `scripts/deploy.sh <staging|production> <dist>` is the
  only place a deploy command lives; it refuses until you edit it.
- **Rollback and staging:** `rollback.yml` (a `target` choice input) and
  `deploy-staging.yml` take the tag through `env:`, and their first step
  rejects anything that isn't `vX.Y.Z` or `vX.Y.Z-rcN` (TPL-043).
- **CI:** weekly Monday run (security against the latest dependencies), lint on
  `ubuntu-slim`, unit reports uploaded on failure (`--junitxml`).
- **Claude jobs:** `ci-triage` (this repo's failures only: on main, or a second
  failure in a row on a branch), `intent-to-spec`, and the monitor's 3-sigma
  runbook step. All skip without the token and never act on fork runs.
- **Security evals:** `evals/sec-001…004`, each a tempting `task.md`, a
  `check.sh` (Semgrep/bandit/grep where it fits) and a hidden test, run
  through `evals/_lib/run_hidden_test.sh`. Checked locally: every hidden test
  passes a safe implementation and fails a vulnerable one.
- **Deploy MCP:** `tools/deploy_mcp.py` targets **mcp 2.x** (`MCPServer`;
  `FastMCP` was renamed), runs `gh` as the agents' App, and exposes exactly
  `status`, `deploy_staging`, `rollback_production`. Permissions: allow, allow,
  ask. There is no production deploy tool.
- **Bootstrap** now also points `.github/CODEOWNERS` at the new repo's owner.
- **Not templated, by design:** DORA metrics, plan/design measures, monthly
  review tuning, `compose.test.yml`. They're listed in GUIDE-MAP.md with the
  guide prompt to use when a project needs them.
- **Incident while building:** two workflow heredocs were briefly unquoted, so
  the shell expanded the backticks in the Claude prompts. Only one read-only
  `git diff` ran; both files were rewritten with quoted heredocs and verified.

## End-to-end check notes (2026-12-05)
Creating a private repo from the template and running the bootstrap found
three problems, each fixed with a failing test first, plus a new guard:
- **Missed rename:** `rename()` only rewrote `tests/unit/test_cli.py`, so the
  Phase 4 `test_flags.py` still imported `app` and `make lint` failed. It now
  rewrites every `tests/unit/*.py`.
- **Template tests tied to the name:** `test_bootstrap.py` copied `src/app/`
  from the repo and a smoke test expected the script `app`, so both broke
  after a rename. The fixture is now a small stand-in project, and the smoke
  test reads its own `pyproject.toml`.
- **Private repos on GitHub Free:** the rulesets API answers 403 ("Upgrade to
  GitHub Pro…"; organizations get "GitHub Team"). The bootstrap now skips the ruleset with that reason and
  applies the rest; any other error still stops it.
- **New guard:** `test_tpl_001_renamed_copy_passes_lint_and_template_tests`
  renames a full copy of the template and runs ruff and `tests/template` in
  it, so a file added later that the rename misses fails CI in the template.
- **Review follow-ups (verifier):** the word rewrite of "app" now runs only on
  the first run (while `src/app` exists), because SETUP.md tells private-repo
  users to re-run after going public, when the repo holds real code. It also
  reaches nested `tests/unit/**` files. The guard's inner runs have a timeout.
- **Known, not fixed:** `cli.py`'s `prog` becomes `budget_cli` while the
  console script is `budget-cli`; the guard copies only `git ls-files`, so a
  new file must be added to git before it counts.

## README guide (2026-12-05)
- README.md is now the step-by-step guide: Part A sets up a repo from the
  template (bash for every step), Part B walks one feature through Spec Kit
  and the three gates, Part C holds the prompt templates (Spec Kit 1.4.8
  spelling, `/speckit-specify`), Part D the everyday commands.
- The bootstrap now keeps README.md and only replaces its title, so the guide
  carries into every project made from the template.
- Prompt 16 merges main into a lane instead of rebasing: the guard blocks the
  force push a rebased, already-pushed branch would need.
- **Guided setup:** `scripts/setup.sh` (installs uv if needed, then runs
  `scripts/setup_project.py` with Python 3.12) walks the one-time steps in
  order: tools, bootstrap, bootstrap PR, Claude in GitHub, then the optional
  Semgrep token, agents' App and deploys. Each step has a read-only check, so
  re-runs skip finished steps and `--check` reports without changing
  anything. It reuses `bootstrap.validate_name` and `bootstrap.sh`, never
  prints secrets, refuses to run in the template itself, and keeps
  `DEPLOY_ENABLED` off until `scripts/deploy.sh` holds a real command.
  Feature work (Part B) stays a guide: it runs through agents and your gates.
- **Setup review follow-ups (verifier):** every command's exit code is
  checked and the walk-through stops at the first failure. The bootstrap PR
  step resumes an unpushed `chore/bootstrap`, reuses an existing branch, and
  won't commit from a feature branch. Bootstrap counts as done only when the
  pre-commit hook and the `ui-approved` label exist. `--check` reads `main`
  through the GitHub API instead of `git fetch`. On private repos, deploys
  warn up front, report failed environment calls, and leave `DEPLOY_ENABLED`
  off by default unless you are production's required reviewer. Tools in
  `~/.local/bin` are found, with a PATH hint. The Tools step prints its exact
  commands (including the Claude Code installer) before asking.
- **Setup moved to SETUP.md:** README Part A is now the one command plus a
  link. SETUP.md holds the full walk-through (the quick way, then steps 1-8 as
  bash). It keeps the old step numbers (2 bootstrap, 3 Claude, 5 agents' App,
  6 deploys, 7 Aikido), so references in scripts, GUIDE-MAP.md and
  `release.yml` stay right without touching the workflow.
- **One bot per agent (optional):** `AGENT_BOT=<name>` makes
  `scripts/agent_token.py` read `~/.config/<project>/agent-<name>.json`, and
  falls back to the shared `agent.json` when that file is missing. Each config
  has its own token cache, so one bot never pushes with another's token.
  `AGENT_BOT` must be a lowercase name, so it can't point outside the config
  folder. Lanes set `AGENT_BOT` in their credential helper, and the rule files
  (CLAUDE.md, AGENTS.md, `.agent/rules/project.md`) put it in `gh` commands.
  The deploy MCP uses `AGENT_BOT=claude`. `scripts/setup.sh` asks whether to use
  one shared App or one per agent.
- **Per-agent review follow-ups (verifier):** the variable is `AGENT_BOT`, not
  the generic `AGENT`, so another tool's variable can't select a bot. The
  deploy tools always use Claude's bot and ignore the shell's `AGENT_CONFIG`.
  Setup's token check ignores the shell's `AGENT_BOT`/`AGENT_CONFIG` and
  clears that bot's cache first. Choosing only some agents warns which ones
  have no bot, and a missing config names both files it tried. The spec now
  covers this in TPL-032 and the new abuse case TPL-046.
- **Part B as a map:** the prompts now do their own branches and commits.
  Prompts 1–6 create the constitution or spec branch and commit after you
  agree; prompt 8 opens the plan-review PR; prompt 9 creates the Lane 0
  branch. Part B shrank to one table (step → prompt → where → what you do)
  plus what a prompt can't do: pushing the constitution and spec branches
  (Antigravity has no bot login in the project folder, and its rules forbid
  your login), setting up lane worktrees (they must exist before the agent
  starts in them), reviewing and cleaning up after a merge, and the release
  tag (gate 3). The push command refuses to run on `main`. Antigravity's
  project-folder commits use `git -c user.name=antigravity-agent`, never
  `git config`, so your own commits keep your name. Spec branches commit even
  though `make test` reports the not-yet-written acceptance tests (superseded
  the same day: see "AC gate and the spec PR" below).
- **Part B as numbered steps:** Part B is now steps 1-13 in the order you do
  them. Each step lists, in sequence, the prompt to paste, the command to run
  and what you decide. Lane checks happen inside each lane's folder, because
  its branch is checked out there: Prompt 15 (verifier) and Prompt 16 run in a
  fresh session in that folder, one lane at a time. From the project folder
  on `main`, the guard would block the lane push and the verifier would diff
  `main` against itself. Prompt 16 now handles one lane; the plan.md fold
  moved to a new Prompt 17 (step 12). Prompt 9 commits Lane 0 as
  claude-agent with `git -c`, never `git config`. The intent-to-spec shortcut
  checks out the draft spec PR and still does clarify, plan and tasks.
- **Prompts inside the steps:** each Part B step now shows the full prompt
  to paste, in place, so you never jump to another part. Prompt 9 appears in
  both step 8 (Lane 0) and step 10. Part C keeps only the prompts used
  outside the steps (bug fix, pre-PR check, PR fix, session close, trim
  CLAUDE.md), without numbers.

## AC gate and the spec PR (2026-12-05)
- **Bug:** `check_ac_coverage.py` failed as soon as a spec had an `AC-NNN`
  without an acceptance test. `acceptance` is a required check in CI and in
  the bootstrap's `main` ruleset, so the spec PR (gate 1), the plan-review PR
  and every lane PR before the last could not merge. Reproduced first by
  `test_tpl_014_spec_pr_without_acceptance_tests_passes`.
- **Fix:** the gate reads the `**Status**:` line Spec Kit already writes in
  spec.md. Draft, Approved and Building only list the untested `AC-NNN`;
  Done, or no Status line, requires every test; any other value fails, so a
  typo can't switch the gate off. Only a column-0 Status line before the
  first `## ` heading counts, so body text such as "Status: draft or
  published" can't make a spec without the header line lenient. The
  `[abuse]` check applies at every status.
  The Part B step 12 prompt (finish the feature) sets Done.
- **Rejected:** strict only on a release tag (a forgotten test would surface
  only at gate 3, and it would block releasing a half-built feature behind a
  flag); strict once the Lanes table's files exist (parses free-form
  tasks.md, and still fails lane PRs before the last one). No workflow or
  ruleset change was needed. The reproduction test clears `GITHUB_REF_TYPE`
  from when the tag-only design was still open; the gate never reads it.
- **README introduction:** the README now opens with "About this template":
  what it is and who it's for, who does what, the playbook's seven
  principles, a table mapping each of the 16 plays to the files that carry
  it out, and a Mermaid flowchart of one feature from idea to production and
  back through the weekday monitor. The flowchart is rendered by GitHub.
- **App names:** the agents' Apps are named `<username>-<agent>` (and the
  shared one `<username>-agents`), so pushes and PRs show as, e.g.,
  `jomaries777-claude[bot]` on PRs and comments (commits keep the lane's
  author name). `scripts/setup_project.py` fills in the repo owner, opens the
  organization's App page for an org's repo, warns past GitHub's
  34-character name limit, and says how to reuse an App from another project.
  The key `mv` in SETUP.md matches any capitalization (`*-claude.*`). The
  guide in `docs/guide/` is the original source and keeps its `<you>-agents`
  wording.

## Tasks template requires tests (2026-12-05)
- **Bug:** `.specify/templates/tasks-template.md` was Spec Kit's stock
  template: "Tests are OPTIONAL - only include them if explicitly requested".
  That contradicts `CLAUDE.md` (one acceptance test per `AC-NNN`, failing
  test first) and playbook play 09. Only the README Step 5 prompt asked for test
  tasks. Reproduced first by `tests/template/test_tasks_template.py` (TPL-016).
- **Fix:** a project override at
  `.specify/templates/overrides/tasks-template.md`, which Spec Kit's resolver
  checks before presets, extensions and the core template. It is the stock
  template with the test wording changed: tests required, acceptance tests in
  `tests/acceptance/`, unit tests in `tests/unit/`, written first. The core
  file stays untouched, so `specify init --force` or an upgrade can't undo
  the fix.
- **Not fixed here:** the generated `/speckit-tasks` command still says
  "Tests are OPTIONAL ... or if user requests TDD approach". The override says
  the project's rules are that request, so the two agree, but it is advice,
  not enforcement. Changing the command means a local preset that
  re-materializes command files for the active integration only (`agy`), so
  it was left out.
- **Rejected:** editing the core template (overwritten on upgrade); a preset
  just for one template (more moving parts than a project override).
