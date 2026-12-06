# Spec: AI-native SDLC template repository

Status: **APPROVED — gate 1, 2026-12-04**
Intent: [intent.md](intent.md)

> **ID scheme.** The template's own criteria use `TPL-NNN`, not `AC-NNN`, so
> they never collide with the `AC-NNN` IDs of the first real feature in a
> repo created from the template, and `scripts/check_ac_coverage.py` starts
> green (zero specs). Each `TPL-NNN` gets one test in `tests/template/`, which
> stays in derived repos as a guardrail regression suite (safe to delete).

## User stories
1. **As the template owner**, I click "Use this template", run one bootstrap
   command, and get a repo whose checks pass without editing any code.
2. **As the template owner**, I get a numbered checklist for the parts a
   template cannot carry (secrets, GitHub App, external scanners).
3. **As Claude Code**, I find `CLAUDE.md`, hooks, skills, the verifier
   subagent and the security guidance in the places the guide names.
4. **As Antigravity / Junie**, I find the same rules via `.agent/rules/`,
   `.agents/skills/` and `AGENTS.md`.
5. **As a reviewer (me)**, every guardrail the guide promises is checked by an
   automated test, so I know the template still enforces it.

## Acceptance criteria

### Bootstrap and first run
- **TPL-001** Given a fresh repo created from the template, when I run
  `scripts/bootstrap.sh <new-name>`, then the package, `pyproject.toml`
  project name, CLI entry point, CLAUDE.md title and security-guidance title
  use `<new-name>`, and the placeholder name (`app`) remains nowhere outside
  `docs/`.
- **TPL-002** Given a freshly bootstrapped repo, when I run `make test`, then
  `lint`, `unit` and `acceptance` pass, and `acceptance` reports
  "All 0 acceptance criteria have tests."
- **TPL-003** Given the first push of a bootstrapped repo, when CI runs, then
  `lint`, `unit`, `acceptance` and `security` all succeed with **no secrets
  configured** (Semgrep falls back to open-source rules).
- **TPL-004** Given `gh` is logged in, when `scripts/bootstrap.sh` runs, then
  it creates the `ui-approved` label and a `main` ruleset (PR required,
  required checks `lint, unit, acceptance, security, ui-review`, block force
  push, restrict deletion), and re-running it changes nothing (idempotent).
  Where GitHub has no rulesets for the repo (a private repo on GitHub Free),
  it skips the ruleset, says why, and applies the rest. Re-running it never
  rewrites code written after the first run.
- **TPL-005** Given a bootstrapped repo, then `SETUP.md` lists, in order, every
  manual step: `CLAUDE_CODE_OAUTH_TOKEN` via `/install-github-app`, GitHub
  App + `agent.json`, `SEMGREP_APP_TOKEN`, Aikido, Dependabot alerts,
  `production` environment, `PROD_URL`, enabling deploy.

### Guardrails (Part 2)
- **TPL-010** `make lint|unit|acceptance|security|test|fmt` exist and each
  exits non-zero on failure.
- **TPL-011** `CLAUDE.md` is under one page and contains the Commands,
  Workflow, Conventions and Known pitfalls sections from the guide.
- **TPL-012** `.pre-commit-config.yaml` runs ruff, ruff-format, gitleaks and the
  `plan-sync` local hook.
- **TPL-013** `.claude/settings.json` is valid JSON, denies reading `.env*`,
  registers `guard.py` as PreToolUse and the formatter as PostToolUse, and
  enables `security-guidance@claude-plugins-official`.
- **TPL-014** `scripts/check_ac_coverage.py` fails when a `specs/*/spec.md`
  has no `[abuse]` criterion, at any status. It fails when an `AC-NNN` has no
  `tests/acceptance` test and its spec's `Status:` line (at column 0, before
  the first `## ` heading) says Done, or the spec has no such line. While the status is Draft, Approved or Building, it lists
  the untested `AC-NNN` and passes, so the spec PR (gate 1), the plan-review
  PR and each lane PR can merge before the last lane adds its tests. An
  unknown status fails. It passes when there are no specs.
- **TPL-015** `write-intent` and `spec-policy` skills exist in
  `.agents/skills/` and are reachable from `.claude/skills/` (symlinks).
- **TPL-016** The tasks template Spec Kit resolves for `/speckit-tasks` is the
  project override `.specify/templates/overrides/tasks-template.md`. It makes
  tests required (no "OPTIONAL" or "if requested" wording): one
  `tests/acceptance/test_ac_NNN_*.py` task per `AC-NNN`, marked
  `@pytest.mark.acceptance`, plus `tests/unit/` tasks, each written first and
  failing before the code.

### Gates and pipeline (Parts 3, 7, 8)
- **TPL-020** `ci.yml` has jobs `lint` → (`unit`, `security`) → `acceptance`,
  uses uv caching, a concurrency group, and `permissions: contents: read`.
- **TPL-021** `claude-review.yml`, `ci-triage.yml`, `intent-to-spec.yml` and
  the monitor's 3σ step **skip cleanly** (not fail) when
  `CLAUDE_CODE_OAUTH_TOKEN` is not set.
- **TPL-022** `release.yml` builds once on a `v*` tag, refuses after Sunday
  12:00 Asia/Manila, and its `deploy` job is skipped unless the repo variable
  `DEPLOY_ENABLED` is `true`.
- **TPL-023** Every `uses:` in `.github/workflows/` is pinned to a full commit
  SHA with the version as a comment; `dependabot.yml` updates `uv` and
  `github-actions` weekly on Friday.
- **TPL-024** `REVIEW.md`, `CODEOWNERS`, `LESSONS.md`, `NEXT.md` stub,
  `bands.yaml` and `runbooks/{quarantine-flaky,rollback-last-release}.md` exist.
- **TPL-025** `scripts/detect.py` computes rolling pass rate, mean and σ from
  a fixture of CI runs and emits `level` and `runbook` outputs per
  `bands.yaml` (unit-tested without network).
- **TPL-026** `src/<pkg>/flags.py` returns the `flags.toml` default and lets
  `FLAG_<NAME>` override it.

### Parallel agents (Part 4b, 5)
- **TPL-030** `.agent/rules/project.md` and `AGENTS.md` point at CLAUDE.md,
  the security guidance and `spec-policy`.
- **TPL-031** `.claude/agents/verifier.md` lists only `Read, Grep, Glob, Bash`.
- **TPL-032** `scripts/agent_token.py` contains no secrets and reads its
  config from `~/.config/<pkg>/agent.json`. With `AGENT_BOT=<name>` it reads
  that agent's own bot, `agent-<name>.json`, if present, and the shared
  `agent.json` otherwise. Each config has its own token cache, so one bot
  never pushes with another's token. Each agent's rule file names its own bot.

### Abuse cases
- **TPL-040 [abuse]** Given the guard hook, when a tool call runs
  `git push origin main`, `git push --force` or a `deploy` / `gh workflow run`
  command, then it exits 2 with an explanation.
- **TPL-041 [abuse]** Given the guard hook, when an Edit/Write targets `.env`,
  `.github/workflows/*`, `uv.lock` or `.claude/locked-tests.txt`, or a path
  listed in `locked-tests.txt`, then it exits 2.
- **TPL-042 [abuse]** Given a commit that adds a string shaped like an API
  key, when pre-commit runs, then gitleaks blocks it.
- **TPL-043 [abuse]** Given `rollback.yml` is dispatched with
  `tag=v1; rm -rf /`, then the tag is passed via `env` and rejected by the
  `^v\d+\.\d+\.\d+(-rc\d+)?$` check before any command uses it.
- **TPL-044 [abuse]** Given `bootstrap.sh` is called with a name containing
  `/`, `..`, spaces or shell metacharacters, then it refuses and changes nothing.
- **TPL-045 [abuse]** Given a pull request **from a fork** (public repo), when
  CI, `claude-review`, `ci-triage` or `ui-review` run, then no job that holds
  a secret, a Claude token or write permission runs on the fork's code or
  logs (`ci-triage` only acts when `workflow_run.head_repository` is this
  repo; no `pull_request_target` checks out fork code).
- **TPL-046 [abuse]** Given `AGENT_BOT` set to anything but a lowercase
  name (e.g. `../x`), when `scripts/agent_token.py` runs, then it exits with an
  error before building any path.

### Optional pieces (included per decision 3)
- **TPL-050** `ui-review.yml` passes PRs with no UI-path changes, fails UI PRs
  without `ui-approved`, and removes the label on a new push.
- **TPL-051** `.mcp.json` registers the Playwright MCP server; the acceptance
  job installs Chromium and uploads `screenshots/` only when it exists.
- **TPL-052** `tools/deploy_mcp.py` exposes only `status`, `deploy_staging` and
  `rollback_production`, rejects tags not matching the tag regex, and has no
  `deploy_production`; `settings.json` allows the first two and asks for the
  third.
- **TPL-053** `deploy-staging.yml` and `rollback.yml` (with `target` input)
  are skipped unless `DEPLOY_ENABLED` is `true`.

## Edge cases
- `uv`, `specify` or `pre-commit` not installed → bootstrap stops with the
  install command, not a stack trace.
- Bootstrap run twice, or on a repo that already has a ruleset → no duplicates.
- Windows clone without symlink support → `SETUP.md` says to copy skill folders.
- Derived repo made private → `SETUP.md` notes CodeQL and environment
  protection rules stop working on GitHub Free; the tag stays the release gate.
- Template is public, derived repo may not be → bootstrap turns on CodeQL
  default setup only when the new repo is public.

## Non-functional requirements
- **Speed:** `make test` on the empty template < 60 s locally; full CI < 10 min.
- **Cost:** one CI run on the empty template uses < 10 Actions minutes.
- **Security:** no secrets, tokens, emails or personal identifiers in the
  repo; workflows use least-privilege `permissions:` per job; untrusted
  inputs pass through `env:`, never `${{ }}` inside `run:`.
- **Maintainability:** each file matches the guide section it came from;
  `docs/template/GUIDE-MAP.md` maps every file to its guide part and play.

## Decisions (answered 2026-12-04)
1. **Name / visibility** — `ai-native-sdlc-template`, **public**, template flag on.
2. **Scope** — all of Parts 1–8, in 4 phased PRs.
3. **Optional pieces** — included: UI gate (TPL-050–051) and deploy MCP +
   staging (TPL-052–053).
4. **Placeholder package name** — `app`.

## Open questions
None blocking. Auth, payments and personal data do not apply (no app code).
