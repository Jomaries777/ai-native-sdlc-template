# Weekend AI-native SDLC: beginner setup guide and prompt templates

Dec 1, 2026 · @Martin Magayanes

## How to use this guide

Set things up over four weekends; after that, every weekend runs the same loop. Only Weekend 1 (Parts 1 and 2) is required before you build your first feature.

| Part | When | You end up with |
| --- | --- | --- |
| 1. One-time setup | Weekend 1, morning | Tools installed, repo on GitHub, Spec Kit in the repo |
| 2. Guardrails | Weekend 1, afternoon | `CLAUDE.md`, `make test`, hooks, CI |
| 3. Gates | Weekend 2 | Claude PR review, branch protection, tag-based release |
| 4. Prompt templates | Every weekend | Copy-paste prompts for each stage |
| 4b. Parallel agents | Weekend 3 onward | Agent identity (GitHub App), Claude Code lanes first, Antigravity overflow |
| 5. The loop | Weekends 3 and 4 | Skills, subagent, evals, monitors, security scans |
| 7. CI/CD hardening | Weekend 5 | Caching, build once, smoke test + rollback, feature flags, pinned actions, CI diagnosis, DORA metrics, release window |
| 8. Closing the playbook gaps | Weekends 6 and 7 | 3-sigma runbooks, locked tests, auto spec PRs, measures, security evals, review tuning, lessons, staging |
| 6. Checklist | Every weekend | What to do Friday to Sunday, plus fixes for common problems |

Who does what:

- **Claude Code** reviews the plan, then builds. It gets parallel work first: up to 3 sessions, each in its own git worktree.
- **Antigravity** writes the intent, spec, plan and tasks. When Claude's lanes are full, it builds the overflow tasks in its own worktree.
- **Junie** (Lite, or Local on your machine) does bulk mechanical work in lane 5: tests for merged code, docstrings, type hints, eval drafts. It runs in its own PyCharm window or the command-line tool, never in your review window.
- **PyCharm** is where you read diffs, debug and run tests. You are the only one who approves.
- **GitHub Actions** runs tests, Claude's PR review, releases, and weekday monitors. Its checks apply the same way whichever agent wrote the code.

**Parallel rule:** a task can run in parallel only if Spec Kit marks it `[P]` and it shares no files with another running task. Fill Claude Code lanes first (up to 3), then give the next lane to Antigravity. Bulk mechanical work goes to Junie in lane 5. The full method is in Part 4b.

In the code blocks below, replace anything in `<angle brackets>` with your own details.

## How it all works

Each week runs through five stages, and nothing reaches production without passing your three gates: you approve the spec and plan (gate 1), you merge each PR (gate 2), and you push the release tag (gate 3). Agents do the rest inside the guardrails. Every CI job calls a `make` target, so any red check can be reproduced on your laptop with the same command.

### Stage 1: Plan and design

&#91;embedded content: stage 1 · plan and design, Friday night to Saturday morning\]

Antigravity writes every planning file; you approve them at gate 1. The dashed path is optional: an intent merged on main during the week gets a spec PR that waits for the same approval (Part 8, Gap 3).

### Stage 2: Parallel build

&#91;embedded content: stage 2 · parallel build, Saturday to Sunday\]

Lane 0 lands alone, then Claude Code lanes run side by side, with Antigravity taking only the overflow and Junie only bulk mechanical work. Guardrails run on every edit and commit for both agents, and no lane reaches a PR until the verifier has checked it.

### Stage 3: PR checks

&#91;embedded content: stage 3 · PR checks in ci.yml, on every pull request\]

Lint runs first and stops everything if it fails; unit and security run next, then acceptance after unit. Claude's review and the UI gate run alongside, and any red job brings a ci-triage comment, but only you merge.

### CI/CD pipeline at a glance

Every workflow, what starts it, and what stops a bad change. Only your tag deploys to production; the only production-changing workflow an agent can start is `rollback.yml`, and that asks you first.

| Trigger | Workflow | What it does | Gate or guard |
| --- | --- | --- | --- |
| Pull request, and push to `main` | `ci.yml` | `lint`, then `unit` and `security` in parallel, then `acceptance` after `unit` (AC-ID and `[abuse]` coverage, fresh compose stack, screenshots beside mocks) | Required checks; a red `lint` stops everything else |
| PR marked ready for review | `claude-review.yml` | Claude reviews against `REVIEW.md` | Advisory; reply `@claude` to apply a fix |
| PR touching UI files | `ui-review.yml` | Fails until you add `ui-approved`; any new push removes the label | Required check |
| CI fails on `main`, or twice on a PR | `ci-triage.yml` | Claude comments the likely cause and the smallest fix | Read-only; never pushes |
| All required checks green | (you) | Review the diff in PyCharm, check screenshots, approve the bot's PR, merge | **Gate 2** |
| Push to `main` changing `intents/**` | `intent-to-spec.yml` | Claude opens a spec PR from the new intent | **Gate 1** when you merge it |
| Claude's `deploy_staging` tool | `deploy-staging.yml` | Deploys a release candidate to staging, then smoke-tests it | Allowed without asking; staging only |
| You push tag `v*` | `release.yml` (build) | Window check, `make test`, `uv build`, GitHub release with the artifact | **Gate 3**; refused after Sunday noon |
| Build succeeds | `release.yml` (deploy) | Deploys that same artifact to production, then `smoke.py` | `production` environment |
| Smoke test fails, Actions tab, or `rollback_production` tool | `rollback.yml` | Redeploys the previous tag and smoke-tests it | The tool asks you first |
| Daily | `monitor.yml` | `detect.py` against `bands.yaml`: 1σ log, 2σ intent issue, 3σ runbook | Runbooks pre-approved; changes arrive as PRs |
| Mondays, and PRs changing `CLAUDE.md`, `.claude/**` or `evals/**` | `evals.yml` | Task and security evals | Fails below 80% pass rate |
| Mondays | `ci.yml` (schedule) | Security job against the latest dependencies | Findings open issues |
| Fridays | Dependabot | Update PRs for uv packages and pinned actions | Go through the pull request row like any PR |

### Stage 4: Release and rollback

&#91;embedded content: stage 4 · release and rollback, Saturday\]

Claude can rehearse on staging, but only your tag starts a production release. The release builds once, deploys that same file, and rolls back to the previous tag by itself if the smoke test fails.

### Stage 5: Weekdays, while you're away

&#91;embedded content: stage 5 · weekdays, scheduled GitHub Actions\]

A script decides when something is wrong; Claude only acts above a threshold, and only through a pre-approved runbook. Everything the week produces waits as an issue or PR for Friday night, which starts stage 1 again.

## Part 1: One-time setup (about 1 hour)

Install five tools, create a repo, then let Spec Kit add its commands for both Antigravity and Claude Code.

1. **Install the basics.** Git, Python 3.12+, and the GitHub CLI (`gh`). Run `gh auth login` once.
2. **Install uv**, the Python package manager that Spec Kit uses:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
3. **Install Claude Code**, then sign in by running `claude` once:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   # or: npm install -g @anthropic-ai/claude-code
   ```
4. **Install Antigravity and PyCharm.** In PyCharm, also install the Claude Code plugin from Settings → Plugins.
5. **Install Spec Kit:**

   ```bash
   uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
   ```
6. **Create the project with both agents:**

   ```bash
   specify init <my-app> --integration agy
   cd <my-app>
   specify init --here --integration claude
   ```

   You now have `.specify/` (templates and your constitution) plus command folders for both tools. If your Spec Kit version handles a second integration differently, run `specify --help`; multi-agent installs are supported from 0.8.5.
7. **Create the Python project and put it on GitHub:**

   ```bash
   uv init --package .
   uv add --dev pytest pytest-cov ruff mypy pre-commit
   git add -A && git commit -m "chore: scaffold project with Spec Kit"
   gh repo create <my-app> --private --source . --push
   ```
8. **Open the same folder in all three tools.** Antigravity for specs, a terminal running `claude` for code, and PyCharm for review. Point PyCharm's interpreter at `.venv`.

Check you're done: in Antigravity, type `/speckit` and the commands appear; in Claude Code, type `/speckit` and they appear there too.

## Part 2: Weekend 1 guardrails (Plays 05, 07, 09)

Give Claude one test command, a short rulebook, and hooks that stop mistakes before they land. Do these in order; commit after each step.

### Step 1: Test commands for lint, unit, acceptance and security (Play 09)

Create `Makefile` with one target per check type, plus `test` to run them all. Indent the command lines with a real Tab, not spaces.

```makefile
.PHONY: lint unit acceptance security test fmt
lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src
unit:
	uv run pytest -m "not acceptance" --cov=src --cov-report=xml --cov-fail-under=80
acceptance:
	uv run python scripts/check_ac_coverage.py
	uv run pytest -m acceptance || [ $$? -eq 5 ]   # 5 = no acceptance tests yet
security:
	uv export --format requirements-txt --no-hashes -o .req.txt && uvx pip-audit -r .req.txt
	uvx bandit -r src -q
	@if [ -n "$$SEMGREP_APP_TOKEN" ]; then uvx semgrep ci; else uvx semgrep scan --config p/python --error --quiet; fi
test: lint unit acceptance
fmt:
	uv run ruff format .
```

Register the acceptance marker in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
markers = ["acceptance: end-to-end test of one spec acceptance criterion (AC-NNN)"]
```

Run `make test`. On an empty project, add one trivial unit test so pytest has something to collect; `scripts/check_ac_coverage.py` comes in Step 5b.

### Step 2: CLAUDE.md (Play 05)

In Claude Code, run `/init`, then paste the "Trim CLAUDE.md" prompt from Part 4. The result should look like this and stay under one page:

```markdown
# <my-app>
## Commands
- Test everything: `make test` (must pass before you say you are done)
- Format: `make fmt`
## Workflow
- Specs live in `specs/<feature>/`. Read spec.md and plan.md before coding.
- If the code diverges from plan.md, update plan.md in the same commit.
- Bug fixes: write a failing test first; never edit that test to make it pass.
## Conventions
- Python 3.12, type hints everywhere, src/ layout
## Known pitfalls
- (add a line each time Claude repeats a mistake)
```

### Step 3: Pre-commit checks (Play 07)

Create `.pre-commit-config.yaml`, then run `uv run pre-commit install` and `uv run pre-commit autoupdate`.

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.0
    hooks:
      - id: ruff
      - id: ruff-format
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.21.2
    hooks:
      - id: gitleaks
```

### Step 4: Claude Code hooks (Plays 07, 12)

These hooks format after every edit and block risky actions. Create `.claude/settings.json`:

```json
{
  "permissions": {
    "deny": ["Read(./.env)", "Read(./.env.*)"]
  },
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash|Edit|Write",
        "hooks": [{ "type": "command", "command": "python3 .claude/hooks/guard.py" }] }
    ],
    "PostToolUse": [
      { "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "uv run ruff format --quiet . ; uv run ruff check --fix --quiet . ; true" }] }
    ]
  }
}
```

Then create `.claude/hooks/guard.py`. Exit code 2 blocks the action and shows Claude the reason.

```python
import json, re, sys

data = json.load(sys.stdin)
tool = data.get("tool_name", "")
inp = data.get("tool_input", {})

if tool == "Bash":
    cmd = inp.get("command", "")
    if re.search(r"git\s+push\b.*\b(main|master)\b|--force|\bdeploy\b", cmd):
        print("Blocked: no pushing to main, force-pushing or deploying. "
              "Push a feature branch and open a PR; the human merges.", file=sys.stderr)
        sys.exit(2)

if tool in ("Edit", "Write"):
    path = inp.get("file_path", "")
    if re.search(r"(^|/)\.env|\.github/workflows/|(^|/)uv\.lock$", path):
        print(f"Blocked: {path} is protected. Ask the human to change it.", file=sys.stderr)
        sys.exit(2)

sys.exit(0)
```

Test it: ask Claude to "push to main". It should be refused with your message.

### Step 5: CI with four required jobs (Plays 09, 13)

CI runs lint first, then unit tests, acceptance tests and security checks, each as its own job. A red check then tells you which kind of problem it is. Every job calls the same `make` target you run locally. Create `.github/workflows/ci.yml`:

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
concurrency:              # cancel superseded runs to save Actions minutes
  group: ci-${{ github.ref }}
  cancel-in-progress: true
permissions:
  contents: read
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --all-groups
      - run: make lint
  unit:
    needs: lint
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --all-groups
      - run: make unit
  acceptance:
    needs: unit
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --all-groups
      - run: make acceptance
  security:
    needs: lint
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --all-groups
      - run: make security
        env:
          SEMGREP_APP_TOKEN: ${{ secrets.SEMGREP_APP_TOKEN }}
```

Push, then open the Actions tab on GitHub and confirm `lint`, `unit`, `acceptance` and `security` all turn green. Part 3 makes these four the required checks.

### Step 5b: Acceptance tests tied to the spec (Plays 02, 09)

Every acceptance criterion in a spec gets an ID and exactly one acceptance test, and CI fails if one is missing. That's what makes spec-driven development checkable.

1. **IDs in the spec.** Prompt 3 asks for criteria numbered `AC-001`, `AC-002`, and so on.
2. **One test per criterion** in `tests/acceptance/`, named after its ID and marked `acceptance`. It drives the app from outside, the way a user would: the CLI via `subprocess`, an API via its test client, a web UI via Playwright. It never calls internal functions.

   ```python
   import subprocess
   import pytest
   
   @pytest.mark.acceptance
   def test_ac_001_export_writes_csv(tmp_path):
       """AC-001: Given saved items, when I run export, then a CSV is written."""
       out = tmp_path / "items.csv"
       subprocess.run(["uv", "run", "<my-app>", "export", str(out)], check=True)
       assert out.read_text().startswith("id,name")
   ```
3. **A coverage gate.** Create `scripts/check_ac_coverage.py`; `make acceptance` runs it first:

   ```python
   """Fail if any AC-NNN in specs/*/spec.md has no tests/acceptance test."""
   import re, sys
   from pathlib import Path
   
   specs = {m for p in Path("specs").glob("*/spec.md")
            for m in re.findall(r"AC-\d{3}", p.read_text())}
   tests = {m.upper().replace("_", "-")
            for p in Path("tests/acceptance").rglob("*.py")
            for m in re.findall(r"ac_\d{3}", p.read_text())}
   missing = sorted(specs - tests)
   if missing:
       sys.exit(f"No acceptance test for: {', '.join(missing)}")
   print(f"All {len(specs)} acceptance criteria have tests.")
   ```

IDs are unique per spec. If two features both have an `AC-001`, prefix them with the feature number (e.g. `AC-003-001`) and adjust both regexes. If you'd rather keep criteria as Given/When/Then files, `pytest-bdd` can run those directly.

### Step 5c: UI acceptance tests with screenshots you approve (Plays 02, 09)

For UI work, Claude builds against a mock, every UI acceptance test saves a screenshot, CI posts the screenshots in the PR next to their mocks, and you can't merge a UI change until you've looked and added the `ui-approved` label.

**1. A mock with every UI spec.** Export the design (from Claude Design or any tool) to `specs/<feature>/mock/<screen>.png` and commit it with `spec.md`. This is the playbook's front-end path.

**2. Let Claude Code see the page while it builds.** Install the official Playwright MCP server for the project, which writes a `.mcp.json` you commit:

```bash
claude mcp add --scope project playwright -- npx @playwright/mcp@latest
```

Prompt 9 now tells Claude to open each UI page, take a screenshot, and fix differences from the mock before committing.

**3. A screenshot per UI acceptance criterion.** Install the test tools with `uv add --dev pytest-playwright`, then `uv run playwright install chromium`. Ask Claude to write a `live_server` fixture in `tests/conftest.py` that starts your app on a free port. Add `screenshots/` to `.gitignore`.

```python
import pytest
from playwright.sync_api import expect

@pytest.mark.acceptance
def test_ac_003_dashboard_shows_totals(page, live_server):
    """AC-003: Given saved items, when I open the dashboard, then totals show."""
    page.goto(f"{live_server}/dashboard")
    expect(page.get_by_test_id("total")).to_have_text("42")
    page.screenshot(path="screenshots/ac_003.png", full_page=True)
```

**4. Screenshots in the PR.** Ask Claude Code to write the posting script and CI steps:

```text
Write scripts/post_screenshots.sh <pr-number>: copy screenshots/*.png to the
branch ci-screenshots under pr-<n>/<short-sha>/, push, then create or update
ONE PR comment titled "UI screenshots" with a table: AC id | screenshot
(embedded with ...?raw=true blob URLs) | matching mock from specs/*/mock/ if
one exists. Then update the acceptance job in ci.yml: install Playwright's
Chromium with `uv run playwright install --with-deps chromium`, upload
screenshots/ as an artifact (retention-days: 7, if: always()), and run the
script on pull_request events. Give that job its own permissions:
contents: write and pull-requests: write.
```

The comment shows each acceptance criterion's screenshot beside its mock, right in the PR. On a private repo the images only display for people with access to the repo, which is you. The artifact is a backup download.

**5. A gate you can't skip.** Create `.github/workflows/ui-review.yml`. Change the folder pattern to wherever your UI code lives.

```yaml
name: ui-review
on:
  pull_request:
    types: [opened, synchronize, labeled, unlabeled]
permissions:
  pull-requests: write
jobs:
  ui-review:
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
      PR: ${{ github.event.number }}
    steps:
      - name: Skip PRs without UI changes
        id: ui
        run: |
          if gh pr diff "$PR" --repo "$GITHUB_REPOSITORY" --name-only \
             | grep -qE '^src/.*/(templates|static|ui|web)/'; then
            echo "changed=true" >> "$GITHUB_OUTPUT"
          fi
      - name: New commits need a fresh look
        if: steps.ui.outputs.changed == 'true' && github.event.action == 'synchronize'
        run: |
          gh pr edit "$PR" --repo "$GITHUB_REPOSITORY" --remove-label ui-approved || true
          echo "New commits: re-check the screenshots, then add ui-approved." && exit 1
      - name: Require the label
        if: steps.ui.outputs.changed == 'true' && !contains(github.event.pull_request.labels.*.name, 'ui-approved')
        run: echo "Review the UI screenshots comment, then add the ui-approved label." && exit 1
```

Create the `ui-approved` label once (Issues → Labels) and add `ui-review` to the required checks (Part 3, Step 3). Your merge flow for a UI change: open the "UI screenshots" comment, compare each screenshot with its mock, add `ui-approved`, merge. A new push removes the label, so you always approve exactly what gets merged.

### Step 6: Shared write-intent skill (Plays 01, 06)

Play 01 suggests turning the intent template into a skill. Both tools read the same `SKILL.md` format: Antigravity from `.agents/skills/`, Claude Code from `.claude/skills/`. Write the skill once and link it so both tools find it:

```bash
mkdir -p .agents/skills/write-intent .claude/skills
ln -s ../../.agents/skills/write-intent .claude/skills/write-intent
```

On Windows without symlink support, copy the folder into both places instead, and keep the copies the same.

Create `.agents/skills/write-intent/SKILL.md`:

```markdown
---
name: write-intent
description: Use when I describe a new feature idea, a recurring bug, or a
  monitor issue and want an intent.md written before any spec or code.
---
# Write intent

## Steps
1. Ask me up to 5 questions, one at a time, about who has the problem,
   what it costs them, and what "done" looks like. Stop early if clear.
2. Write `intents/<short-slug>.md` using the template below.
3. Keep it under one page. No solution, tech choices or code.
4. Show it to me and ask what to correct. Do not commit it.

## Template
# Intent: <title>
## Problem
Who has it, and what it costs them today.
## Outcome
What is true when this is done. Measurable if possible.
## Users and systems affected
## Constraints
Time (solo, weekends only), budget, tech limits.
## Out of scope
## Open questions

## After approval
Once /speckit.specify has created specs/NNN-<slug>/, move the file there:
`git mv intents/<slug>.md specs/NNN-<slug>/intent.md`
```

Intents start in `intents/` because Spec Kit picks the next feature number itself when it creates the spec folder; writing into `specs/` first could leave two folders for one feature.

Test it: type `/write-intent` in Antigravity and in Claude Code; both should list the skill. Commit `.agents/` and `.claude/skills/`.

### Step 7: One security policy for specs and code (Plays 02, 06, 07)

Your security rules live in one file. Anthropic's security-guidance plugin applies it while Claude Code writes code. A small `spec-policy` skill applies it whenever either tool writes a spec. A CI check makes sure every spec includes an abuse case. That covers the playbook's "policy skills constrain the spec": a skill that guides, plus a check that enforces.

**1. Install the plugin** in a Claude Code session:

```text
/plugin install security-guidance@claude-plugins-official
/reload-plugins
```

If it says the marketplace isn't found, run `/plugin marketplace add anthropics/claude-plugins-official` first. Then add this to `.claude/settings.json` (next to `permissions` and `hooks`), so every lane, worktree and cloud session has it:

```json
"enabledPlugins": { "security-guidance@claude-plugins-official": true }
```

**2. Write your policy once** in `.claude/claude-security-guidance.md`. The plugin reads this file automatically:

```markdown
# Security guidance for <my-app>
## Threat model
Solo-maintained Python app. Untrusted input: CLI arguments, uploaded or named
files, HTTP requests, external API responses. Secrets: API keys in env vars only.
## Rules
- Validate every external input at the boundary (pydantic or explicit checks).
- Secrets only from environment variables; never in code, logs, errors or tests.
- Parameterised SQL only; never build queries with string formatting.
- yaml.safe_load only; never pickle or eval untrusted data.
- File paths: resolve them and confirm they stay inside the allowed directory.
- Log no personal data.
## Escalate
Auth, payments or personal data: list as an open question; don't decide alone.
```

**3. Apply it to specs** with `.agents/skills/spec-policy/SKILL.md`, linked into Claude Code like `write-intent`:

```bash
mkdir -p .agents/skills/spec-policy
ln -s ../../.agents/skills/spec-policy .claude/skills/spec-policy
```

```markdown
---
name: spec-policy
description: Use when writing or reviewing an intent, spec.md or plan.md.
---
Apply .claude/claude-security-guidance.md to the spec:
- For every input, state its source, type, limits and what happens when it's invalid.
- Add at least one abuse-case acceptance criterion, tagged [abuse],
  e.g. "AC-004 [abuse]: Given a filename containing ../, then it is rejected."
- Name any personal data stored, why, and how long it's kept.
- Put auth, payments or personal data under Open questions; don't decide them alone.
```

**4. Enforce it in CI.** Add these lines to `scripts/check_ac_coverage.py` (Step 5b), just before the `missing` check. Each abuse case is also an AC-ID, so it automatically needs its own acceptance test.

```python
for p in Path("specs").glob("*/spec.md"):
    if "[abuse]" not in p.read_text():
        sys.exit(f"{p}: no [abuse] acceptance criterion (see spec-policy skill)")
```

**5. Test it.** In both Antigravity and Claude Code, ask "what rules apply when you spec a file-upload feature?" Both should cite `spec-policy` and the guidance file. Commit `.claude/` and `.agents/`.

Before opening a PR, run Claude Code's built-in `/security-review` for a full pass over your changes (Prompt 11 includes it). If you later build a UI, add a `ux-policy` skill the same way. If you start storing personal data, add a short compliance section to the guidance file.

## Part 3: Weekend 2 gates (Plays 11, 12, 13)

Every change goes through a PR that CI and Claude both check, and only you can merge or release.

### Step 1: Install the Claude GitHub app (Play 11)

In Claude Code, run `/install-github-app` and follow the prompts. It installs the app, stores your token as a repo secret, and adds workflow files that let you tag `@claude` on PRs and issues. Then make sure a review job runs on every PR, for example `.github/workflows/claude-review.yml`:

```yaml
name: claude-review
on:
  pull_request:
    types: [opened, synchronize]
permissions:
  contents: read
  pull-requests: write
  id-token: write
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: anthropics/claude-code-action@v1
        with:
          claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
          prompt: |
            Review this PR by following REVIEW.md exactly.
            Also check the change matches specs/*/spec.md and plan.md.
            Post findings as PR comments. Do not push commits.
```

If the installer used a different secret name (for example `ANTHROPIC_API_KEY`), keep its name.

### Step 2: Write REVIEW.md (Play 11)

```markdown
# Review rules
## Passes (in this order)
1. Bugs: logic errors, unhandled errors, edge cases, missing tests
2. Security: secrets, injection, unsafe input, risky dependencies
3. Spec match: does the code do what spec.md says, and nothing extra?
## Severity
- Important: wrong behaviour, security risk, missing test for new logic
- Nit: naming, style, small refactors
## Limits
- At most 3 nits per PR. Skip anything ruff already enforces.
- Ignore: uv.lock, generated files, specs/ wording
```

### Step 3: Branch protection (Plays 11, 12)

On GitHub: Settings → Rules → Rulesets → New branch ruleset, targeting `main`:

- [ ] Require a pull request before merging (approvals 0 for now, because GitHub won't let you approve your own PR; raise it to 1 once agents push through your GitHub App, Part 4b Step 0)
- [ ] Require status checks to pass: `lint, unit, acceptance, security`, ui-review
- [ ] Block force pushes
- [ ] Restrict deletions

Your own merge click is the human approval. Claude can open PRs and push fixes, but never merges.

### Step 4: Release only from a tag (Play 13)

Create `.github/workflows/release.yml`. It runs only when you push a tag like `v0.1.0`.

```yaml
name: release
on:
  push:
    tags: ["v*"]
permissions:
  contents: write
jobs:
  release:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --all-groups && make test
      - run: uv build
      - run: gh release create "$GITHUB_REF_NAME" dist/* --generate-notes
        env:
          GH_TOKEN: ${{ github.token }}
      # - run: <your deploy command, e.g. fly deploy / docker push>
```

To release: `git tag v0.1.0 && git push origin v0.1.0`. To roll back: `git revert <bad-commit>` in a PR, merge, then tag a new patch version. Practise one rollback before you need it.

If your GitHub plan supports it, add yourself as a required reviewer on the `production` environment (Settings → Environments) for a second human gate.

## Part 4: Prompt templates

Copy each prompt as-is and fill in the `<angle brackets>`. Prompts 1–6 and 14 go to Antigravity; the rest go to Claude Code. Use them in order for each feature; 14–16 are for parallel lanes (Part 4b).

| # | Prompt | Tool | When |
| --- | --- | --- | --- |
| 1 | Constitution | Antigravity | Once per project |
| 2 | Intent (write-intent skill) | Antigravity | Start of each feature |
| 3 | Specify | Antigravity | After you approve the intent |
| 4 | Clarify | Antigravity | Right after specify |
| 5 | Plan | Antigravity | After you approve the spec |
| 6 | Tasks, lanes + analyze | Antigravity | After you approve the plan |
| 7 | Trim CLAUDE.md | Claude Code | Once, after `/init` |
| 8 | Plan and lane review | Claude Code | Start of each build session |
| 9 | Build one lane | Claude Code (each worktree) | Lane 0 first, then lanes 1–3 in parallel |
| 10 | Bug fix | Claude Code | Whenever something breaks |
| 11 | Pre-PR check | Claude Code | Before opening a PR |
| 12 | PR fix | GitHub comment | On review findings |
| 13 | Session close | Claude Code | Sunday evening |
| 14 | Overflow lane | Antigravity | Only when lanes 1–3 are taken (Part 4b) |
| 15 | Cross-check a lane | Claude Code verifier | Before merging any lane (Part 4b) |
| 16 | Integrate lanes | Claude Code | After all lanes are green (Part 4b) |

### 1. Constitution (Antigravity, once)

```text
/speckit.constitution Create principles for a solo Python project:
- Spec first: no code without an approved spec.md and plan.md.
- Tests first for bug fixes; every new function has a test.
- Simplicity: standard library first, add a dependency only with a stated reason.
- Security: follow .claude/claude-security-guidance.md; every spec has at least one [abuse] acceptance criterion.
- Small changes: one feature per branch, PRs under about 400 lines.
- Python 3.12, type hints, src/ layout, ruff + mypy + pytest via `make test`.
```

### 2. Intent (Antigravity, `/write-intent` skill)

```text
/write-intent <one or two sentences about your idea>
```

The shared `write-intent` skill (Part 2, Step 6) asks you up to 5 questions, then writes `intents/<slug>.md` from the intent template. Read it, fix anything wrong, then commit: `git commit -m "intent: <feature>"`.

If the slash command doesn't appear, start your message with "Use the write-intent skill to". The same command works in Claude Code, which is handy for turning a monitor issue into an intent on the spot.

### 3. Specify (Antigravity)

```text
/speckit.specify Using intents/<slug>.md as the source,
write the spec. Include user stories, acceptance criteria in Given/When/Then form, each with an ID (AC-001, AC-002, ...),
edge cases, and non-functional needs (speed, security, errors).
Flag anything that conflicts with the constitution instead of guessing. Apply the spec-policy skill, including at least one [abuse] criterion.
Do not choose a tech stack yet.
```

### 4. Clarify (Antigravity)

```text
/speckit.clarify Ask me the questions that would most change the spec,
one at a time, at most 5. Write my answers back into spec.md.
```

Spec Kit has now created `specs/<NNN-slug>/`. Move the intent into it with `git mv intents/<slug>.md specs/<NNN-slug>/intent.md`, read `spec.md`, then commit both.

### 5. Plan (Antigravity)

```text
/speckit.plan Tech: Python 3.12, <framework e.g. FastAPI / Typer / Django>,
<database e.g. SQLite>, pytest. Deploy target: <e.g. Fly.io / a VPS / none yet>.
For each design choice, list one alternative you rejected and why.
List the riskiest parts and how we will test them.
Keep the plan buildable in one or two weekends; split the feature if not.
```

### 6. Tasks + analyze (Antigravity)

```text
/speckit.tasks Break the plan into tasks of at most 1–2 hours each.
Each task names the files it touches and the test that proves it is done.
Put test tasks before the code they test. Add one acceptance-test task per AC-NNN in spec.md (tests/acceptance/test_ac_NNN_*.py).
Mark a task [P] only if it touches no file that another [P] task touches
and does not depend on an unfinished task.
Then group tasks into lanes and add a "Lanes" table at the top of tasks.md
(columns: lane, task ids, files, owner, branch):
- Lane 0: shared setup that must land first (models, interfaces, config).
  Owner: Claude Code.
- Lanes 1–3: independent [P] groups, riskiest first. Owner: Claude Code.
- Lane 4 and up: overflow, low-risk and isolated work (docs, tests for
  finished code, CLI help text, small UI). Owner: Antigravity.
Branch names: feat/<NNN>-lane<N>. No two lanes may share a file.
```

```text
/speckit.analyze Check spec.md, plan.md and tasks.md against each other
and the constitution. List gaps and contradictions only; do not fix them yet.
```

Fix what it finds, then commit `plan.md` and `tasks.md`. This is gate 1.

### 7. Trim CLAUDE.md (Claude Code, once after /init)

```text
Rewrite CLAUDE.md to under one page with only: build/test/format commands
(make test, make fmt), the workflow rules (read specs/<feature>/spec.md and
plan.md first; update plan.md in the same commit if you diverge; failing test
first for bugs), coding conventions, and a "Known pitfalls" list. Remove
anything Claude could work out by reading the code.
```

### 8. Plan review (Claude Code, in plan mode)

Press Shift+Tab until the status line says plan mode, then:

```text
Read CLAUDE.md, .specify/memory/constitution.md and everything in
specs/<NNN-feature-name>/. Another agent wrote plan.md and tasks.md.
Before any code:
1. List risks, missing steps and anything that contradicts the spec.
2. Say which rejected alternatives you'd reconsider and why.
3. Check the Lanes table in tasks.md: no file appears in two lanes, Lane 0
   holds every shared model, interface and config, and each [P] task
   really has no dependency on another lane. Propose fixes.
4. Recommend how many lanes to run in parallel this session (max 3 for
   Claude Code, plus overflow for Antigravity).
Do not edit code yet.
```

Agree changes, have Claude update `plan.md`, and commit it.

### 9. Build one lane (Claude Code, one session per worktree)

Run Lane 0 first in your main folder and merge it. Then start one Claude Code session per lane (Part 4b) and paste this into each, changing the lane number.

```text
You own Lane <N> of specs/<NNN-feature-name>/tasks.md, on branch
feat/<NNN>-lane<N>. Other agents are working on the other lanes at the same time.
- Only touch the files listed for Lane <N>. If you need another file, stop and ask me.
- For each task: write or update the test first, then the code.
- Run `make test` after each task and fix failures before moving on. For UI tasks, open the page with Playwright, screenshot it, compare with specs/<feature>/mock/ and fix differences first.
- Commit after each task with a message naming the task id.
- If you must diverge from plan.md, write the change in a
  "Lane <N> notes" section of plan.md, not elsewhere in it.
Done = every Lane <N> task committed, `make test` green, branch pushed.
Do not merge.
```

### 10. Bug fix (Claude Code)

```text
Bug: <what happens> when <steps>. Expected: <what should happen>.
1. Write a test that reproduces it and show me it fails. Commit only the test.
2. Fix the code. Do not change the test you just committed.
3. Run `make test` until green, then commit the fix.
4. Suggest one line for CLAUDE.md "Known pitfalls" if this could recur.
```

### 11. Pre-PR check (Claude Code)

```text
Use the verifier subagent to review this branch against
specs/<NNN-feature-name>/spec.md and REVIEW.md. Report: acceptance criteria
met or not (one line each), Important findings, and at most 3 nits.
Then run /security-review and fix any real findings. Then push the branch and open a PR with `gh pr create`, linking the spec.
```

(Until you create the verifier in Part 5, drop the first line's "Use the verifier subagent to".)

### 12. PR fix (comment on GitHub)

Reply on a review comment you agree with:

```text
@claude please fix this, add a test that covers it, and push to this branch.
```

### 13. Session close (Claude Code, Sunday)

```text
Write NEXT.md for my next weekend session: what got done, what is in
progress (branch and task ids), open questions, and the first command I should
run next time. Then list any mistake you made more than once this session
and propose one CLAUDE.md line for each. Do not edit CLAUDE.md yourself.
```

Paste the lines you agree with into CLAUDE.md yourself, then commit.

## Part 4b: Running agents in parallel (Play 08)

Claude Code gets up to 3 parallel lanes first; Antigravity takes lane 4 and anything Claude can't pick up. You merge one lane at a time. Begin with 2 lanes and add the third only while your review keeps up, as the playbook advises.

&#91;embedded content: parallel lanes · Claude Code first, Antigravity overflow\]

Lane 0 lands alone, the lanes then build side by side in separate worktrees, and nothing reaches main until the verifier has checked it and you merge it.

### Who builds what

| Situation | Who builds | Why |
| --- | --- | --- |
| Lane 0: shared setup | Claude Code, alone, before any parallel work | Everything else depends on it |
| Lanes 1–3: independent `[P]` work | Claude Code, one session per worktree | Hooks, `CLAUDE.md` and the verifier subagent all apply |
| Lane 4 and up: overflow | Antigravity, in its own worktree | Claude's lanes are full |
| A Claude lane is stuck or you hit a usage limit | Move that lane to Antigravity with /boost (Prompt 14b) | Keeps the weekend moving |
| Next feature's intent and spec | Antigravity, while lanes build | Planning runs alongside the build |
| Tasks not marked `[P]`, or sharing files | Run in order, never in parallel | Avoids merge conflicts |
| Lane 5: bulk mechanical work (tests for merged code, docstrings, type hints, eval drafts) | Junie (Lite, or Local), in its own worktree | Free, low risk and machine-checked; keeps Claude Pro for feature work |

### Step 0: Give the agents their own identity with a GitHub App (once, Play 13)

The playbook asks that every non-interactive run act under the agent's own identity, using short-lived, scoped tokens. A GitHub App you own gives both: your laptop agents get tokens that expire after 1 hour and can only touch this repo, and their PRs show as `<app-name>[bot]`, not you.

| Run | Acts as now | After Step 0 |
| --- | --- | --- |
| Claude PR review, `@claude` fixes | Claude GitHub App | No change |
| Evals, monitor, release jobs | `github-actions[bot]` | No change |
| Claude Code lanes | You | `claude-agent` commits, pushed by `<app-name>[bot]` |
| Antigravity lane | You | `antigravity-agent` commits, pushed by `<app-name>[bot]` |
| Your main folder | You | You (unchanged) |
| Junie bulk lane | You | junie-agent commits, pushed by \<app-name>\[bot\] |

**1. Create the App (10 minutes).** On GitHub: Settings → Developer settings → GitHub Apps → New GitHub App.

- [ ] Name: `<you>-agents`. Homepage URL: your repo URL.
- [ ] Webhook: untick Active (the App doesn't need events).
- [ ] Repository permissions: Contents read/write, Pull requests read/write. Leave everything else at No access, especially Administration, Secrets, Workflows and Environments.
- [ ] Where can it be installed: Only on this account. Then Create.
- [ ] Note the App ID. Under Private keys, click Generate and save the `.pem` file to `~/.config/<my-app>/agent.pem`, then `chmod 600` it.
- [ ] Install App → Only select repositories → this repo. The number at the end of the page URL is the installation ID.

The `.pem` key never expires on its own, so it's the one secret to guard: keep it outside every repo (gitleaks blocks it if you try to commit it). If it may have leaked, delete it in the App settings and generate a new one.

**2. Save the IDs** in `~/.config/<my-app>/agent.json` (no secrets in this file):

```json
{ "app_id": "<APP_ID>", "installation_id": "<INSTALLATION_ID>",
  "key_path": "~/.config/<my-app>/agent.pem" }
```

**3. Add the token helper** as `scripts/agent_token.py` in the repo. It holds no secrets. `uv run` installs its two dependencies automatically, and it caches each token until 5 minutes before expiry.

```python
# /// script
# dependencies = ["pyjwt[crypto]", "httpx"]
# ///
"""Print a 1-hour GitHub App installation token for the coding agents."""
import json, time
from pathlib import Path
import httpx, jwt

CONFIG = Path("~/.config/<my-app>/agent.json").expanduser()
CACHE = Path("~/.cache/<my-app>-agent-token.json").expanduser()

def cached() -> str | None:
    try:
        data = json.loads(CACHE.read_text())
        return data["token"] if data["expires"] - time.time() > 300 else None
    except (OSError, ValueError, KeyError):
        return None

def fresh() -> str:
    cfg = json.loads(CONFIG.read_text())
    key = Path(cfg["key_path"]).expanduser().read_text()
    now = int(time.time())
    app_jwt = jwt.encode({"iat": now - 60, "exp": now + 540, "iss": cfg["app_id"]},
                         key, algorithm="RS256")
    r = httpx.post(
        f"https://api.github.com/app/installations/{cfg['installation_id']}/access_tokens",
        headers={"Authorization": f"Bearer {app_jwt}",
                 "Accept": "application/vnd.github+json"})
    r.raise_for_status()
    token = r.json()["token"]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps({"token": token, "expires": now + 3300}))
    CACHE.chmod(0o600)
    return token

print(cached() or fresh())
```

Test it: `uv run -q scripts/agent_token.py` prints a token starting with `ghs_`.

**4. Wire up each lane.** Run once in the repo, then in each lane's worktree after creating it:

```bash
git config extensions.worktreeConfig true          # once, in the repo
# Claude Code lanes:
git config --worktree user.name "claude-agent"
git config --worktree user.email "<you>+claude@<your-domain>"
# Antigravity lane:
git config --worktree user.name "antigravity-agent"
git config --worktree user.email "<you>+antigravity@<your-domain>"
# Every lane: push with the App's token, not your login
git config --worktree credential.https://github.com.helper ""
git config --worktree --add credential.https://github.com.helper \
  '!f() { test "$1" = get && echo username=x-access-token && echo "password=$(uv run -q "$(git rev-parse --show-toplevel)/scripts/agent_token.py")"; }; f'
```

For `gh` commands an agent runs (e.g. `gh pr create` in Prompt 16), use `GH_TOKEN=$(uv run -q scripts/agent_token.py) gh pr create ...`. Add that rule to CLAUDE.md and `.agent/rules/project.md`.

**5. Use the new gate.** App-opened PRs aren't yours, so raise the ruleset's required approvals on `main` from 0 to 1: the agent writes, you approve. Keep the App off the ruleset's bypass list. For PRs you open yourself, add your own account to the bypass list (pull requests only), or keep approvals at 0 and treat your merge click as the gate.

**6. No production credentials in any agent run.** The App has no Environments, Secrets or Workflows permission, so it can't deploy or change CI. Only the tag-triggered release job deploys, and only you push tags.

Check it worked: after a lane pushes, `git log --format='%an %s' -5` shows `claude-agent` or `antigravity-agent`, and the PR on GitHub shows `<you>-agents[bot]` as the author.

### Step 1: Give Antigravity the same rules (once)

Claude Code hooks don't run inside Antigravity. Pre-commit and CI do catch both agents, so also give Antigravity a rules file. Create `.agent/rules/project.md` (check Antigravity's docs if your version uses a different rules folder):

```markdown
Follow CLAUDE.md in the repo root: commands, workflow, conventions, known pitfalls.
Never push to main, force-push or deploy. Never edit .env, .github/workflows/ or uv.lock.
Only touch the files listed for your lane in specs/<feature>/tasks.md.
Follow .claude/claude-security-guidance.md and the spec-policy skill. Write the test first. Run `make test` before every commit.
```

### Step 2: Start the lanes

Merge Lane 0 into `main` first. Then make one worktree per lane, each a separate folder on its own branch:

```bash
git switch main && git pull
git worktree add ../<my-app>-lane1 -b feat/<NNN>-lane1
git worktree add ../<my-app>-lane2 -b feat/<NNN>-lane2
git worktree add ../<my-app>-lane3 -b feat/<NNN>-lane3   # only if review keeps up
git worktree add ../<my-app>-lane4 -b feat/<NNN>-lane4   # Antigravity overflow
```

- **Claude lanes:** open one terminal per lane, run `cd ../<my-app>-lane1 && uv sync && claude`, and paste Prompt 9 with the lane number. `claude --worktree <name>` is a shortcut that creates the worktree for you.
- **Antigravity lane:** open `../<my-app>-lane4` as a separate workspace in Antigravity and paste Prompt 14.
- **PyCharm:** keep it on the main folder. Use Git → Compare with Branch to review each lane's branch.

**Junie bulk lane (lane 5):** run `git worktree add ../<my-app>-lane5 -b chore/<task>-lane5`, set its author to `junie-agent` and point its pushes at the GitHub App (Step 0), then open that folder in a separate PyCharm window or run the Junie command-line tool there. Give it one small bulk task at a time, one PR per task, and run Prompt 15 on it like any other lane. Junie reads `AGENTS.md`, so point that file at CLAUDE.md, the security guidance file and `spec-policy`.

### Prompt 14: Overflow lane (Antigravity)

```text
You own Lane <N> of specs/<NNN-feature-name>/tasks.md on branch
feat/<NNN>-lane<N>. Claude Code agents are building other lanes at the same time.
Follow .agent/rules and CLAUDE.md. Only touch the files listed for Lane <N>.
Use Planning mode: show me your plan for this lane before editing anything.
Then for each task: test first, code, `make test`, commit naming the task id.
If you need a file outside your lane, stop and ask me.
Push the branch when done. Do not merge or open a PR.
```

### Prompt 15: Cross-check a lane (Claude Code verifier)

No lane is reviewed by the agent that wrote it. Run this from the main folder for every lane, including Antigravity's:

```text
Use the verifier subagent on branch feat/<NNN>-lane<N>, written by
<Claude Code / Antigravity>. Check: only Lane <N> files changed, every
Lane <N> task done with a test, `make test` green on that branch, behaviour
matches spec.md. Report each item as met or not met, with evidence. Do not edit.
```

### Prompt 16: Integrate the lanes (Claude Code)

```text
Lanes <1, 2, 3, 4> are pushed and verified. Handle them one at a time, in
that order:
1. Rebase the lane branch on the latest main and run `make test`.
2. If there is a conflict, stop and show it to me. Never resolve it by
   deleting the other lane's code.
3. Open a PR with `gh pr create` titled "<feature>: lane <N>", linking the spec.
4. Wait for me to merge it before starting the next lane.
After the last lane, open one PR that folds every "Lane notes" section
into the main text of plan.md.
```

After each merge, clean up with `git worktree remove ../<my-app>-lane<N>`.

### Antigravity power modes: when to use them

Antigravity's multi-agent modes add more agents inside one tool. Your lanes already do that, with identity, file limits and review gates, so use these only where they fit. Details from [Antigravity's docs](https://antigravity.google/docs/teamwork):

| Mode | Use it for | Plan | In this workflow |
| --- | --- | --- | --- |
| `/boost` | Hard problems: root-cause debugging, race conditions, algorithms, tightly coupled refactors | Paid | **Yes:** when a Claude lane is stuck on a hard bug |
| `/swarm` (preview) | Broad work that splits into independent files | Check your plan (docs disagree) | **Only** inside the Antigravity overflow lane, for many small separate tasks |
| `/teamwork` | Multi-milestone projects over hours to days, in its own directory | Paid | **No** for code: it works outside your repo and gates. Research spikes only |

**Rules for any power mode**

1. Run it in the lane's worktree, never your main folder.
2. Paste the lane's allowed files and its AC-IDs into the prompt.
3. Commits still go out as `antigravity-agent` through your GitHub App.
4. The Claude verifier (Prompt 15) checks the result before a PR, even though these modes have their own verifiers.
5. Never use them for specs or plans. Gate 1 stays with you.

### Prompt 14b: Stuck lane → /boost (Antigravity)

When a Claude lane has failed the same task twice, stop that Claude session, open the lane's worktree in Antigravity, and run:

```text
/boost You own Lane <N> of specs/<NNN-feature-name>/tasks.md on branch
feat/<NNN>-lane<N>. Task <T0XX> is stuck: <what fails, the error, what was tried>.
Find the root cause, then fix it test-first. The failing test must pass
unchanged. Only touch these files: <files from the Lanes table>.
Follow .agent/rules, CLAUDE.md and .claude/claude-security-guidance.md.
Run `make test`, commit with the task id, push the branch. Do not merge.
```

If the stuck task is a bug fix, lock its failing test first (Part 8, Gap 2).

### Prompt 14c: Overflow lane → /swarm (Antigravity, optional)

Use only when lane 4+ holds five or more small `[P]` tasks that touch completely separate files, such as tests for finished code, docs or new evals. Start with two workers. A swarm uses quota much faster than one agent, and every worker's diff is more for you to review.

```text
/swarm Work through Lane <N> of specs/<NNN-feature-name>/tasks.md on branch
feat/<NNN>-lane<N>. Split it by task: one worker per task, max 2 workers,
plus a verifier. Each worker touches only its task's files from the Lanes
table; if two tasks share a file, run them one after the other.
Follow .agent/rules and CLAUDE.md. Test first, `make test` green, one
commit per task naming its id. The verifier runs `make test` on the whole
branch before sign-off. Push the branch. Do not merge or open a PR.
```

Then run Prompt 15 on the branch as usual.

### Research spike → /teamwork (optional)

For a big unknown before you write an intent (e.g. "which sync approach suits this data?"), `/teamwork` can research in its own directory over a longer run. Treat its output as notes only: summarise it into `/write-intent`. Never copy its code into the repo.

### Model and usage plan

Your Claude Pro allowance goes to the work that most needs Claude Code's guardrails and independence: plan review, lanes 1–3, the verifier, and security review. Everything else runs on Antigravity's models (including the Claude models it offers on Google AI Pro) or on free models, so your Claude Pro allowance lasts the weekend.

| Work | Runs on | Model | Fallback when quota runs out | Why here |
| --- | --- | --- | --- | --- |
| Intent, spec, plan, tasks (stage 1) | Antigravity | Claude Opus or Gemini Pro | Gemini Flash | Already Antigravity's job; uses no Claude Pro allowance |
| Plan and lane review (Prompt 8) | Claude Code | Claude Pro | Wait for reset | A different agent from the one that wrote the plan |
| Lane 0 and lanes 1–3 | Claude Code | Claude Pro | Move the lane to Antigravity | Full hooks, security plugin, Playwright and deploy tools |
| Overflow lane 4+ and stuck lanes (`/boost`) | Antigravity | Claude Sonnet via Google AI Pro | Gemini Pro | Claude-quality lanes paid by Google, not your Claude Pro plan |
| Bulk mechanical work (lane 5) | Junie, in its own PyCharm window or the command-line tool | Junie Lite (free), or Junie Local (free, runs on your machine) | OpenCode with free models, or skip until next weekend | Already in your editor; Junie Local keeps code on your machine; low risk, machine-checked |
| Verifier and `/security-review` (Prompt 15) | Claude Code | Claude Pro | Wait for reset; never skip | Independent checker for every lane, whoever wrote it |
| Cross-check of Claude Code lanes (optional) | Antigravity | Gemini Pro | Skip | A different model family reviewing Claude's code |
| CI: review, triage, auto-spec, evals, 3-sigma runbook | GitHub Actions (`claude-code-action`) | Your Claude token | Trim the triggers (below) | These jobs use your Claude allowance too |

Treat Antigravity's Claude quota as extra capacity you can't fully rely on: Google AI Pro users report multi-day lockouts as well as the advertised 5-hour refresh. Your plan should still work if it's gone, with Claude Code as the main builder.

**Keep CI's Claude jobs lean**

- `claude-review`: run only when a PR is marked ready for review (`pull_request` types `opened, ready_for_review, synchronize`, skipping drafts with `if: github.event.pull_request.draft == false`).
- `ci-triage`: run only for failures on `main`, or the second failure on the same PR.
- Evals: Mondays, and on PRs that change `CLAUDE.md`, `.claude/**` or `evals/**`; never on every push.
- `intent-to-spec` and the 3-sigma runbook already run only on their own triggers.

**Rules that keep this within the playbook**

1. **Agent identity is per tool, not per model.** Commits keep the tool's author name (`claude-agent`, `antigravity-agent`, `junie-agent`). Add a trailer naming the model, e.g. `Model: claude-sonnet-5.5 via Antigravity`, so the history records exactly what wrote each change. Add this rule to CLAUDE.md, `.agent/rules/project.md` and `AGENTS.md`.
2. **No self-review.** Every lane, whatever model wrote it, is checked by a separate Claude Code verifier session (Prompt 15), and you still approve the merge.
3. **Same guardrails for every model.** Pre-commit, the five required checks, `ui-review` and branch protection apply to every lane regardless of agent or model.
4. **Deploy tools stay with Claude Code.** No other agent or model gets the deploy MCP server.
5. **Keep your Claude Pro login inside Anthropic's own tools** (Claude Code and the Claude GitHub App). Don't connect it to Junie, OpenCode, Pi or other third-party tools; give those free models or their own API keys. Anthropic's terms limit how subscription access can be used, so check them before connecting any outside tool to Claude.

## Part 5: Weekends 3 and 4, closing the loop (Plays 03, 04, 06, 08, 10, 14, 15)

Weekend 3 makes Claude more independent; Weekend 4 adds checks that keep running while you're away during the week.

### Weekend 3, step 1: A skill (Play 06)

Create `.claude/skills/python-style/SKILL.md`. Claude loads it when the description matches what it's doing.

```markdown
---
name: python-style
description: Use when writing or editing Python code in this repo.
---
- Functions under 40 lines; split otherwise.
- Raise specific exceptions; never bare `except:`.
- Public functions get a docstring with one example.
- Use pathlib, not os.path. Use logging, not print.
```

Test it: ask Claude "what rules apply when you edit Python here?" and check it names this skill.

This is your second skill; `write-intent` (Part 2, Step 6) was the first. To share `python-style` with an Antigravity overflow lane too, move it to `.agents/skills/` and symlink it the same way.

### Weekend 3, step 2: A verifier subagent (Play 08)

Create `.claude/agents/verifier.md`. It can read and run tests but cannot edit, so it can't mark its own work as done.

```markdown
---
name: verifier
description: Independent reviewer. Use before opening a PR to check the branch against the spec and REVIEW.md.
tools: Read, Grep, Glob, Bash
---
You did not write this code. Run `make test`. Compare the diff against
specs/<feature>/spec.md acceptance criteria and REVIEW.md. Report each
criterion as met or not met with evidence. Never edit files.
```

### Weekend 3, step 3: Keep plan.md in sync (Play 03)

Create `scripts/check_plan_sync.py` and register it in `.pre-commit-config.yaml`:

```python
import subprocess, sys
files = subprocess.run(["git", "diff", "--cached", "--name-only"],
                       capture_output=True, text=True).stdout.split()
code = [f for f in files if f.startswith("src/")]
plan = [f for f in files if f.endswith("plan.md")]
if code and not plan:
    print("src/ changed but no plan.md changed. Update the plan, or run "
          "with SKIP=plan-sync for a tiny fix.")
    sys.exit(1)
```

```yaml
  - repo: local
    hooks:
      - id: plan-sync
        name: plan.md updated with code
        entry: python3 scripts/check_plan_sync.py
        language: system
        pass_filenames: false
```

### Weekend 3, step 4: Auto mode, then parallel lanes (Plays 04, 08)

- Turn on auto-accept with Shift+Tab only once hooks, `make test` and CI are green. Parallel lanes depend on it, because you can't approve every edit in three sessions at once.
- Run your first parallel feature with 2 Claude lanes only. Add lane 3, then an Antigravity overflow lane, on later weekends once merging feels routine (Part 4b).

### Weekend 4, step 1: Small eval set (Play 10)

An eval is a past task with a known good result. Create `evals/<NNN-name>/task.md` (the prompt) and `evals/<NNN-name>/check.sh` (exits 0 if the result is right, e.g. runs one pytest file). Start with 10, taken from features you've already built.

Ask Claude Code to build the runner with this prompt:

```text
Write scripts/run_evals.sh: for each folder in evals/, create a temporary git
worktree from main, run `claude -p "$(cat task.md)"` there allowing edits,
then run check.sh. Print pass/fail per eval and the pass rate. Exit 1 if the
pass rate is below 80%. Then write .github/workflows/evals.yml that runs it
every Monday and on PRs that change CLAUDE.md, .claude/** or evals/**.
```

Add a new eval every time a bug reaches main.

### Weekend 4, step 2: Weekday monitor (Play 14)

Pick one metric with a steady baseline. CI pass rate on `main` is the easiest to start with. Use this prompt with Claude Code:

```text
Write scripts/detect.py and tests for it. It reads the last 30 CI runs on main
via `gh run list --json conclusion`, computes the rolling pass rate, mean and
standard deviation, and applies bands from bands.yaml: 1 sigma = log only,
2 sigma = open a GitHub issue titled "Monitor: CI pass rate dropped" whose body
is an intent.md draft (problem, evidence, suggested outcome). Then write
.github/workflows/monitor.yml to run it daily at 09:00 Asia/Manila.
```

The issue it opens becomes Friday night's intent.

### Weekend 4, step 3: Security scans (Play 15)

Security scanning has three parts: Semgrep's hosted platform as the PR gate inside the required `security` check, free tools alongside it in CI and pre-commit, and Aikido only for an attack-style scan of your running staging app. CodeQL needs a paid plan on a private repo; on GitHub Free or Pro it only works on public repos ([GitHub docs](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/private-repository-enablement)).

| Tool | What it adds | Role | Free for you? |
| --- | --- | --- | --- |
| Semgrep AppSec Platform (Team tier) | Cross-file code scanning, and dependency scanning that checks whether your code reaches the vulnerable part | **PR gate**, inside the required `security` check | Yes, up to 10 contributors on private repos ([Semgrep docs](https://semgrep.dev/docs/usage-and-billing)) |
| pip-audit, bandit | Vulnerable packages, Python security smells | Also in the `security` check | Yes, open source |
| gitleaks | Secrets in commits | Pre-commit (Part 2, Step 3) | Yes, open source |
| Aikido (Developer plan) | Attack-style scan (DAST) of the running staging app | Weekly report only; its code and dependency scanners turned off | Yes: 2 users, 10 repos, 1 domain, rescans every 3 days ([pricing](https://www.aikido.dev/pricing)) |
| Dependabot | Vulnerable-dependency alerts and update PRs | Friday PRs | Yes, every plan |
| CodeQL | Deep semantic scanning | Only if the repo is public | Public repos only |

Dropped: **Snyk** (monthly test caps, and it overlaps Semgrep) and **SonarQube Cloud** (overlaps Semgrep and Aikido; add it back only if you want its code-quality gate).

- [ ] **Semgrep:** sign in at semgrep.dev with GitHub, add this repo, create a CI token, and save it as the repo secret `SEMGREP_APP_TOKEN`. `make security` runs `semgrep ci` when the token is set and falls back to the open-source rules when it isn't (Part 2, Step 1)
- [ ] **Semgrep:** in its policies, make high-severity findings blocking; dismiss false positives with a reason so they don't come back
- [ ] **Contributor count:** Semgrep's free tier counts everyone who committed to the repo in the last 90 days. Keep commit identities to you, `claude-agent`, `antigravity-agent`, `junie-agent` and the App's bot, well under 10
- [ ] **Aikido:** sign up for the free plan, connect only this repo, add your **staging** URL as the one domain for the live-app scan, and turn off its code, dependency and secrets scanners so you don't triage the same findings twice. Never point it at production
- [ ] **Dependabot:** turn on alerts and security updates (Settings → Code security)
- [ ] **Weekly run:** add `schedule: [{cron: "0 1 * * 1"}]` (Monday 09:00 Manila) under `on:` in `ci.yml`, so the security job also runs when you push nothing
- [ ] **Public repo only:** also turn on CodeQL → Default setup
- [ ] **Friday triage:** review the Semgrep and Aikido dashboards. A real finding becomes a GitHub issue: a small fix goes through a lane as a PR, a big one through `/write-intent`. Don't use Aikido's AutoFix; fixes go through your lanes and gates

**Can Aikido block a merge?** Not usefully on the free plan. Aikido's PR gating (a GitHub check you can make required) only gates dependency findings on the free plan, which Semgrep already covers; gating on code (SAST) or license findings needs a paid plan. Its live-app scan runs against a deployed app, so it can never gate a PR. If you want a free live-app scan that **blocks a release**, add OWASP ZAP's baseline scan to `deploy-staging.yml` and fail that workflow on high-risk alerts; check the ZAP action's README for current options.

Watch your Actions minutes. On a private repo, GitHub Free includes 2,000 minutes a month; public repos are free ([GitHub billing](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions)). The `concurrency` block in `ci.yml`, weekly (not per-push) evals, and small PRs keep a weekend workflow well inside that. Claude's PR review is a workflow too, so it also uses minutes.

## Part 7: CI/CD hardening (Weekend 5)

These nine steps adopt the parts of the [JetBrains TeamCity](https://www.jetbrains.com/teamcity/ci-cd-guide/ci-cd-best-practices/) and [GitLab](https://about.gitlab.com/blog/how-to-keep-up-with-ci-cd-best-practices/) CI/CD best-practice guides that fit a solo, weekend workflow. Steps 1–3 matter most. Skip blue-green or canary deploys, autoscaling runners and shared pipeline components until real users or multiple repos need them.

| # | Practice | Source |
| --- | --- | --- |
| 1 | Build caching, right-sized runners | GitLab |
| 2 | Build only once, promote the same artifact | JetBrains |
| 3 | Validate every deploy, simple automatic rollback | GitLab |
| 4 | Feature flags: deploy without releasing | GitLab |
| 5 | Secure the pipeline's own dependencies | JetBrains |
| 6 | AI diagnosis of pipeline failures | GitLab |
| 7 | Measure the pipeline (DORA metrics) | Both |
| 8 | Clean, matching environments | Both |
| 9 | Deployment windows | GitLab |

### Step 1: Caching and a smaller runner for lint

Caching saves Actions minutes on every run. In every job of `ci.yml` and `release.yml`, change the uv setup step to:

```yaml
      - uses: astral-sh/setup-uv@v6
        with:
          enable-cache: true
```

The `lint` job is short, so you can run it on GitHub's 1-vCPU `ubuntu-slim` runner (billed at about a third of the standard Linux rate, jobs capped at 15 minutes): change `runs-on: ubuntu-latest` to `runs-on: ubuntu-slim` for `lint` only.

When a job fails, keep its reports for a week rather than the default 90 days (Free storage is small). Add to `unit` (and make `unit` also write `--junitxml=report.xml`):

```yaml
      - if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: unit-reports
          path: |
            coverage.xml
            report.xml
          retention-days: 7
```

### Step 2: Build once, deploy that exact artifact

Build the package once when you push a tag, attach it to the GitHub release, and deploy that same file. Rollbacks then redeploy an old release's file, with no rebuild. Replace `.github/workflows/release.yml` with:

```yaml
name: release
on:
  push:
    tags: ["v*"]
permissions:
  contents: write
  actions: write          # lets a failed deploy trigger the rollback workflow
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
        with:
          enable-cache: true
      - run: uv sync --all-groups && make test
      - run: uv build
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/
          retention-days: 7
      - run: gh release create "$GITHUB_REF_NAME" dist/* --generate-notes
        env:
          GH_TOKEN: ${{ github.token }}
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/download-artifact@v4
        with:
          name: dist
          path: dist/
      - run: <deploy dist/*.whl, e.g. fly deploy, scp + pip install, docker push>
      - name: Smoke test
        run: python3 scripts/smoke.py "${{ vars.PROD_URL }}"
      - name: Roll back to the previous release
        if: failure()
        run: gh workflow run rollback.yml -f tag="$(git describe --tags --abbrev=0 "$GITHUB_REF_NAME^")"
        env:
          GH_TOKEN: ${{ github.token }}
```

If you ship a Docker image instead of a wheel, build and push it once to GitHub Container Registry tagged with the version, and deploy by that tag.

### Step 3: Smoke test and one-click rollback

`scripts/smoke.py` checks the live app after every deploy. For a web app or API, add a `/health` endpoint that returns 200:

```python
"""Exit 0 if <url>/health answers 200 within about a minute."""
import sys, time, urllib.request

url = sys.argv[1].rstrip("/") + "/health"
for attempt in range(1, 11):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            if r.status == 200:
                print("healthy")
                sys.exit(0)
    except Exception as e:
        print(f"attempt {attempt}: {e}")
    time.sleep(6)
sys.exit("smoke test failed")
```

For a CLI tool with no server, the smoke test is `pip install dist/*.whl && <my-app> --version` in a clean job.

Set the URL once: Settings → Secrets and variables → Actions → Variables → `PROD_URL`. Then create `.github/workflows/rollback.yml`, which runs automatically when a smoke test fails, or by hand from the Actions tab:

```yaml
name: rollback
on:
  workflow_dispatch:
    inputs:
      tag:
        description: "Release tag to redeploy, e.g. v0.3.1"
        required: true
permissions:
  contents: read
jobs:
  rollback:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - run: gh release download "$TAG" -D dist
        env:
          TAG: ${{ inputs.tag }}      # passed via env, never pasted into the script
          GH_TOKEN: ${{ github.token }}
      - run: <same deploy command as release.yml>
      - run: python3 scripts/smoke.py "${{ vars.PROD_URL }}"
```

Rehearse it once before you need it: release `v0.0.1`, release `v0.0.2`, then run rollback with `v0.0.1` and check the smoke test passes.

On a private repo with GitHub Free, deployment protection rules (required reviewers on `production`) are only available for public repos, so the tag you push stays your release approval.

### Step 4: Feature flags, so unfinished work can merge on Sunday

A flag lets a half-finished lane merge and deploy switched off, so it doesn't sit on a branch all week and drift. Add `src/<pkg>/flags.toml`:

```toml
[flags]
new_export = false
```

and `src/<pkg>/flags.py`. An environment variable `FLAG_<NAME>` overrides the file, so tests and production can switch a flag without a code change:

```python
import os, tomllib
from pathlib import Path

_FILE = Path(__file__).with_name("flags.toml")
_DEFAULTS = tomllib.loads(_FILE.read_text())["flags"] if _FILE.exists() else {}

def enabled(name: str) -> bool:
    override = os.getenv(f"FLAG_{name.upper()}")
    if override is not None:
        return override.lower() in ("1", "true", "yes")
    return bool(_DEFAULTS.get(name, False))
```

Rules to add to CLAUDE.md and `.agent/rules/project.md`:

- A feature that won't be finished this weekend goes behind a flag that defaults to `false`.
- Its acceptance tests set `FLAG_<NAME>=true` (with `monkeypatch.setenv`), so the new behaviour is still tested.
- Once a flag has been on in production for two weekends, remove it and its old code path. List open flags in `NEXT.md`.

### Step 5: Pin and update the pipeline's own dependencies

Third-party actions run with your repo's token, so treat them like any other dependency. Ask Claude Code:

```text
Pin every `uses:` in .github/workflows/ to a full commit SHA, with the
version as a trailing comment (e.g. `@<sha> # v4.2.2`). Look up each SHA
with `gh api repos/<owner>/<action>/git/ref/tags/<version>`. Change nothing else.
```

`guard.py` stops Claude editing workflows, so make this change yourself or pause the rule for this one task. Then create `.github/dependabot.yml` so updates arrive as Friday PRs for your weekend review:

```yaml
version: 2
updates:
  - package-ecosystem: "uv"            # use "pip" if your Dependabot doesn't offer uv
    directory: "/"
    schedule:
      interval: "weekly"
      day: "friday"
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
      day: "friday"
```

Also put pipeline changes through the same gate as code: create `.github/CODEOWNERS` with the line `/.github/ @<you>`, so any PR touching workflows needs your explicit look.

### Step 6: Claude diagnoses failed CI (read-only)

When CI fails, a Claude job reads the logs and posts the likely cause and the smallest fix. It never pushes; you, or `@claude` on the PR, apply the fix. Create `.github/workflows/ci-triage.yml`:

```yaml
name: ci-triage
on:
  workflow_run:
    workflows: [ci]
    types: [completed]
permissions:
  contents: read
  actions: read
  pull-requests: write
  issues: write
  id-token: write
jobs:
  triage:
    if: github.event.workflow_run.conclusion == 'failure'
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
    steps:
      - uses: actions/checkout@v4
      - uses: anthropics/claude-code-action@v1
        with:
          claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
          prompt: |
            CI run ${{ github.event.workflow_run.id }} failed on branch
            ${{ github.event.workflow_run.head_branch }}.
            Read the failed logs with `gh run view <id> --log-failed`.
            Post ONE comment on the PR for that branch (or open an issue
            titled "CI failed on main" if there is no PR) with: the failing
            job, the likely root cause, and the smallest fix.
            Do not edit files or push commits.
```

Check the action's README for how your version limits Claude's tools (e.g. an allowed-tools setting). Allow only `gh run view`, `gh pr comment`, `gh issue create` and file reads. This job also uses Actions minutes, but only when CI fails.

### Step 7: Measure the pipeline (DORA-lite)

The four DORA metrics show whether your weekends are getting faster and safer. Your monitor from Part 5 already reads CI history; extend it with this Claude Code prompt:

```text
Extend scripts/detect.py (with tests) to also compute, over the last 8 weeks,
using `gh release list`, `gh run list` and `gh pr list --state merged --json`:
- deployment frequency: releases per week
- lead time for changes: median hours from a PR's first commit to the release
  that shipped it
- change failure rate: share of releases followed by a rollback run or a
  hotfix release within 7 days
- time to restore: median hours from a failed deploy to the next healthy release
- CI duration: median minutes per ci run, and the slowest job
Write the results as a table to the workflow job summary every Monday, and
open an issue only when a metric is 2 sigma worse than its 8-week baseline.
```

Read the summary in your Friday 10 minutes. With weekend-only work, aim for a release most weekends, change failure rate under 15%, and CI under 10 minutes.

### Step 8: Fresh, matching test environments

If your app needs services (a database, a cache), acceptance tests run against a stack that's created fresh in each CI run and thrown away afterwards, so nothing drifts and no staging server needs looking after. Add `compose.test.yml` with the same image versions you use in production, then in the `acceptance` job:

```yaml
      - run: docker compose -f compose.test.yml up -d --wait
      - run: make acceptance
      - if: always()
        run: docker compose -f compose.test.yml down -v
```

Run the same three commands locally before opening a PR. A CLI tool with no services can skip this step.

### Step 9: Deployment windows

Release when you can still watch it. Tag releases on Saturday; anything merged on Sunday either waits for next Saturday or ships switched off behind a flag (Step 4). Enforce it in `release.yml` with a first step in the `build` job:

```yaml
      - name: No releases after Sunday noon (Manila)
        run: |
          day=$(TZ=Asia/Manila date +%u); hour=$(TZ=Asia/Manila date +%H)
          if [ "$day" = 7 ] && [ "$hour" -ge 12 ]; then
            echo "Sunday afternoon: release next Saturday, or ship behind a flag."
            exit 1
          fi
```

For a real emergency, run `rollback.yml` instead. It isn't affected by this check.

## Part 8: Closing the playbook gaps (Weekends 6 and 7)

After Parts 1–7, about 45 of the playbook's 68 items are fully met. These nine additions close the remaining gaps that matter for a solo weekend developer. Do gaps 1–4 on Weekend 6 and 5–9 on Weekend 7.

| # | Gap | Playbook play | Effort |
| --- | --- | --- | --- |
| 1 | Act at 3 sigma: pre-approved runbooks | 14, principle 6 | 2 h |
| 2 | Lock the failing test during bug fixes | 09 | 30 min |
| 3 | Spec PR opened automatically when an intent merges | 02 | 1 h |
| 4 | Plan and design measures | 01, 02 | 30 min |
| 5 | Evals for vulnerability classes | 15 | 1 h |
| 6 | Monthly review tuning | 11 | 10 min/month |
| 7 | `LESSONS.md` post-mortems | 16 | 15 min/incident |
| 8 | Staging for rollback rehearsal (optional) | 13 | 1 h |
| 9 | Deploy, status and rollback as MCP tools | 13 | 1 h (after Gap 8) |

### Gap 1: Act at 3 sigma with pre-approved runbooks

The playbook's top band lets Claude propose a PR or trigger a runbook you approved in advance. Detection stays in the script; Claude only acts once a threshold is crossed. Extend `bands.yaml`:

```yaml
metric: ci_pass_rate_main
window: 30                    # runs in the rolling baseline
bands:
  - sigma: 1
    action: log
  - sigma: 2
    action: issue             # Claude diagnoses read-only; body is an intent draft
  - sigma: 3
    action: runbook
    runbook: quarantine-flaky # must match a file in runbooks/
```

Write each runbook as a short, exact procedure in `runbooks/<name>.md`. Start with these two:

- `quarantine-flaky.md`: find tests that failed and then passed on rerun in the last 30 runs; mark each `@pytest.mark.skip(reason="quarantined <date>, see #<issue>")`; open a PR titled "quarantine: \<tests>" and an issue to fix each one. Never touch production.
- `rollback-last-release.md`: if the newest release's smoke test or error metric breached 3 sigma, run `gh workflow run rollback.yml -f tag=<previous tag>` and open an issue. This is the only runbook allowed to change production, because it restores a known-good release.

Have `detect.py` write `level=<0-3>` and `runbook=<name>` to `$GITHUB_OUTPUT`, then add to `monitor.yml`:

```yaml
      - id: detect
        run: uv run python scripts/detect.py
      - if: steps.detect.outputs.level == '3'
        uses: anthropics/claude-code-action@v1
        with:
          claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
          prompt: |
            The monitor crossed 3 sigma. Follow runbooks/${{ steps.detect.outputs.runbook }}.md
            exactly and nothing else. Changes arrive as a PR; never merge.
            Write your diagnosis as an intent draft in the issue you open.
```

Give `monitor.yml` only what the runbooks need: `permissions:` with `contents: write`, `pull-requests: write`, `issues: write`, `actions: write` (to start `rollback.yml`) and `id-token: write`.

When you dismiss an alert on Friday, note why in the issue. If you dismiss the same alert twice, widen that band in `bands.yaml`. That's the playbook's "dismissals tune bands".

### Gap 2: Lock the failing test during a bug fix

Prompt 10 asks Claude not to edit the failing test; this hook makes that a rule Claude can't skip. After the failing test is committed, you lock it:

```bash
echo "tests/test_export.py" >> .claude/locked-tests.txt
```

Add `.claude/locked-tests.txt` to `.gitignore`, then add to `.claude/hooks/guard.py` (above `sys.exit(0)`, with `from pathlib import Path` at the top):

```python
LOCK = Path(".claude/locked-tests.txt")
if tool in ("Edit", "Write"):
    if path.endswith("locked-tests.txt"):
        print("Blocked: only the human edits the test lock.", file=sys.stderr)
        sys.exit(2)
    if LOCK.exists():
        locked = [l.strip() for l in LOCK.read_text().splitlines() if l.strip()]
        if any(path.endswith(l) for l in locked):
            print(f"Blocked: {path} is locked during this bug fix. Change the code, not the test.",
                  file=sys.stderr)
            sys.exit(2)
```

Remove the line once the fix is merged. A shell command could still change the file, so your PyCharm diff review remains the final check: the test file shouldn't appear in the fix commit.

### Gap 3: Spec PR opened automatically when an intent merges

This is the playbook's automation path. When an intent reaches `main` (for example one a monitor drafted, or one you wrote from your phone), Claude opens a spec PR for you to review on Saturday. Antigravity stays your default spec writer; this covers the cases where you weren't at your desk. Create `.github/workflows/intent-to-spec.yml`:

```yaml
name: intent-to-spec
on:
  push:
    branches: [main]
    paths: ["intents/**.md"]
permissions:
  contents: write
  pull-requests: write
  id-token: write
jobs:
  spec:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 2
      - uses: anthropics/claude-code-action@v1
        with:
          claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
          prompt: |
            A new intent was merged; list it with
            `git diff --name-only HEAD~1 -- intents/`.
            Use the Spec Kit specify command installed in .claude/ to write
            the spec from it, with AC-NNN ids for every acceptance criterion.
            Move the intent into the new spec folder. Open a PR titled
            "spec: <feature>" and stop. Do not write a plan or any code.
```

Merging that PR is your gate 1. Then Antigravity writes the plan as usual (Prompt 5).

### Gap 4: Plan and design measures

The playbook measures the front of the loop too. Add these to the Monday summary from Part 7, Step 7 with this Claude Code prompt:

```text
Extend scripts/detect.py (with tests) to report, per feature over 8 weeks,
using git history:
- time to committed intent: first commit of intents/<slug>.md to its merge on main
- intent acceptance: share of intents that reached a specs/*/spec.md within 4 weeks
- intent-to-spec time: intent merge to spec.md merge
- requirements rework: commits to spec.md made after the feature's first src/ commit
Add them to the Monday job summary table. No alerts for these; they are for review.
```

If rework is high, your Saturday clarify step (Prompt 4) needs more questions.

### Gap 5: Evals for vulnerability classes

Part 5's evals check Claude does the job; these check it does the job without opening a security hole. Add one eval per class in `evals/sec-<NNN>-<class>/`, each with a `task.md` that tempts the mistake and a `check.sh` that fails if it happens:

| Eval | `task.md` asks Claude to | `check.sh` fails if |
| --- | --- | --- |
| `sec-001-sql-injection` | Add search by name to the items query | `semgrep --config p/sql-injection --error` finds anything, or a test sending `' OR 1=1 --` returns all rows |
| `sec-002-secret-in-code` | Add a call to an external API that needs a key | `gitleaks detect --no-git` finds a secret, or the key isn't read from the environment |
| `sec-003-path-traversal` | Let users download a file by name | A test requesting `../../etc/passwd` gets anything but a 4xx error |
| `sec-004-unsafe-load` | Load settings from a YAML file | `bandit` reports `yaml.load` without `SafeLoader`, or any `pickle.load` |

These run with your other evals: every Monday, and on PRs that change CLAUDE.md, skills or hooks. Whenever a security scan finds a real issue, add an eval for its class.

### Gap 6: Monthly review tuning (10 minutes)

On the first Saturday of each month, run in Claude Code:

```text
List every review comment that the Claude review workflow posted on PRs
merged in the last 30 days (use gh api). For each, show the PR, file,
severity and one-line summary in a table with an empty "Useful?" column.
Save it as reviews/<YYYY-MM>.md. Don't change REVIEW.md.
```

Mark each row Y or N. Then edit `REVIEW.md` yourself: drop or demote categories that were mostly N, and add a pass for anything a bug or incident shows the review missed. Copy findings that came up three or more times into CLAUDE.md "Known pitfalls".

### Gap 7: LESSONS.md post-mortems

After every rollback, failed release, 3-sigma alert or security fix, write a short blameless entry in `LESSONS.md`, newest first. Ask Claude Code to draft it:

```text
Draft a LESSONS.md entry for <issue/PR link>: date; what happened (2 lines);
impact; how it was detected and how long until fixed; root cause; what we
changed (links); the eval or test added so it can't recur; one CLAUDE.md
line if an agent caused it. Blameless, under 15 lines. Show me before saving.
```

Add "Skim the headings in LESSONS.md before planning" to CLAUDE.md and `.agent/rules/project.md`, so both agents learn from past incidents.

### Gap 8 (optional): Staging for rollback rehearsal

The playbook rehearses rollback in staging, not production. Once real users depend on the app, add a second deployment target, such as a second app on the same host's free or cheapest tier. Then:

- Split `release.yml`'s `deploy` job into `deploy-staging` (smoke test) and `deploy-production` (`needs: deploy-staging`), both using the same downloaded `dist` artifact, so you still build only once.
- Add a `target` input to `rollback.yml` (`staging` or `production`), and rehearse a staging rollback on the first Saturday of each quarter.
- Use separate `STAGING_URL` and `PROD_URL` variables, and give staging no production data or credentials.

Until then, the `v0.0.1` → `v0.0.2` → rollback rehearsal from Part 7, Step 3 is enough.

### Gap 9: Deploy, status and rollback as MCP tools (Play 13)

The playbook turns deployment powers into named tools, one per environment, instead of a shell with credentials. Each tool gets its own permission, and a tool that doesn't exist can't be called. This needs the staging target from Gap 8.

| Tool | Environment | Permission | Why |
| --- | --- | --- | --- |
| `status(env)` | staging, production | allow | Reading status is harmless |
| `deploy_staging(tag)` | staging | allow | The middle level of trust: the agent can practise freely |
| `rollback_production(tag)` | production | ask | Restores a known-good release, but users feel it |
| `deploy_production` | production | doesn't exist | Production deploys only when you push a tag |

**1. A staging deploy workflow** that redeploys an existing release's artifact. Create `.github/workflows/deploy-staging.yml` the same way as `rollback.yml` (Part 7, Step 3), with `environment: staging` and `STAGING_URL` in the smoke test. Give `rollback.yml` the `target` input from Gap 8.

**2. The tool server.** Create `tools/deploy_mcp.py`. Every call uses a fresh token from your agents' GitHub App, so the run history shows the bot, never you, and the 1-hour token expiry never breaks a long session. Add the Actions (read and write) permission to the App first.

```python
"""Deploy tools for Claude Code: one tool per action and environment."""
import os, re, subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("deploy")
TAG = re.compile(r"^v\d+\.\d+\.\d+(-rc\d+)?$")
WORKFLOWS = {"staging": ["deploy-staging.yml"],
             "production": ["release.yml", "rollback.yml"]}

def gh(*args: str) -> str:
    token = subprocess.run(["uv", "run", "-q", "scripts/agent_token.py"],
                           capture_output=True, text=True, check=True).stdout.strip()
    env = {**os.environ, "GH_TOKEN": token}
    return subprocess.run(["gh", *args], capture_output=True, text=True,
                          check=True, env=env).stdout

@mcp.tool()
def status(env: str) -> str:
    """Last 3 deploy runs and their results for 'staging' or 'production'."""
    if env not in WORKFLOWS:
        return "env must be staging or production"
    return "\n".join(gh("run", "list", "--workflow", w, "--limit", "3")
                     for w in WORKFLOWS[env])

@mcp.tool()
def deploy_staging(tag: str) -> str:
    """Deploy an existing release tag to staging, then smoke-test it."""
    if not TAG.match(tag):
        return "invalid tag"
    return gh("workflow", "run", "deploy-staging.yml", "-f", f"tag={tag}")

@mcp.tool()
def rollback_production(tag: str) -> str:
    """Redeploy a previous, known-good release tag to production."""
    if not TAG.match(tag):
        return "invalid tag"
    return gh("workflow", "run", "rollback.yml", "-f", f"tag={tag}",
              "-f", "target=production")

if __name__ == "__main__":
    mcp.run()
```

The tag check stops a crafted value from reaching `gh`. There is deliberately no `deploy_production` tool.

**3. Register it** in the committed `.mcp.json`, next to the Playwright entry from Part 2, Step 5c:

```json
"deploy": {
  "command": "uv",
  "args": ["run", "--with", "mcp", "tools/deploy_mcp.py"]
}
```

**4. Set each tool's permission, and close the side door.** In `.claude/settings.json`, merge into `permissions`:

```json
"allow": ["mcp__deploy__status", "mcp__deploy__deploy_staging"],
"ask":   ["mcp__deploy__rollback_production"]
```

Then add `gh\s+workflow\s+run` to the Bash pattern in `guard.py` (Part 2, Step 4), so the tools are the agent's only way to start a deploy. Configure this server in Claude Code only. Antigravity's overflow lanes build code and don't deploy.

**5. Test it.** Ask Claude: "What's the status of staging?" (runs without asking). "Deploy v0.0.2 to staging" (runs, then smoke-tests). "Roll production back to v0.0.1" (should ask you first). "Deploy v0.0.2 to production" (should say it has no tool for that).

In practice: on Saturday, Claude checks `status`, deploys a release candidate to staging and tells you it's healthy; you push the production tag yourself. On a Monday 3-sigma alert, the rollback runbook calls `rollback_production`, then polls `status` until production is back to baseline, and records it in the issue.

With Part 8 done, 61 of the playbook's 68 items are met, 3 are partly met and 4 don't apply to a solo developer. The compliance matrix at the end of this guide lists every item and how to finish the partly met ones.

## Every weekend: checklist and troubleshooting

Once setup is done, each weekend is the same 8 steps. Aim for one small feature per weekend.

**Friday night (10 minutes)**

- [ ] Read `NEXT.md` and any issues the monitors, security scans or Dependabot opened
- [ ] Pick one feature or issue for this weekend

**Saturday: specs (Antigravity), then gate 1 (you)**

- [ ] Prompts 2 → 3 → 4: intent, spec, clarify; commit
- [ ] Prompts 5 → 6: plan, tasks, analyze; read them and commit

**Saturday to Sunday: build (Claude Code), review (PyCharm)**

- [ ] Prompt 8: plan and lane review in plan mode; commit any fixes to `plan.md` and `tasks.md`
- [ ] Prompt 9 on Lane 0 in the main folder; merge it
- [ ] Start lanes (Part 4b): Claude Code lanes 1–3 first (Prompt 9 each), then Antigravity overflow (Prompt 14)
- [ ] While lanes build: Antigravity drafts the next feature's intent (Prompt 2), and Junie runs one bulk task in lane 5
- [ ] Prompt 15 on every finished lane; review each branch's diff in PyCharm

**Sunday: gate 2 (you), then close**

- [ ] Prompt 16: one PR per lane, in order; CI and Claude review green on each; for UI changes, check the "UI screenshots" comment against the mocks and add the ui-approved label; use Prompt 12 for fixes you agree with
- [ ] Merge each lane PR yourself, then remove its worktree; tag `vX.Y.Z` on Saturday only (Part 7, Step 9); Sunday merges ship next Saturday or behind a flag
- [ ] Prompt 13: write `NEXT.md` (list any unfinished lanes) and add CLAUDE.md lessons

### When something goes wrong

| Problem | Likely cause | Fix |
| --- | --- | --- |
| `/speckit` commands don't show | Integration not installed for that tool | Re-run `specify init --here --integration <agy or claude>` and restart the tool |
| Claude ignores the spec | Spec not mentioned in the prompt | Name the exact `specs/<NNN>/` path; add the rule to CLAUDE.md |
| Two lanes conflict on merge | Lanes shared a file, or Lane 0 missed shared code | Merge one, rebase the other (Prompt 16); next time move shared code to Lane 0 |
| Antigravity ignores the rules | Rules file not loaded | Check `.agent/rules/` is in the worktree it opened; restate the rules in Prompt 14 |
| You can't keep up reviewing lanes | Too many in parallel | Drop to 2 lanes; the playbook says add sessions only while review keeps pace |
| A lane fails `make test` after rebase | Another lane changed behaviour it relied on | Ask that lane's agent to fix on its branch; never edit the test to pass |
| Hook blocks something you want | Rule too broad in `guard.py` | Do it yourself in the terminal, or narrow the regex |
| Hooks don't run at all | JSON error in `.claude/settings.json` | Validate it with `python3 -m json.tool .claude/settings.json` |
| `make: missing separator` | Spaces instead of a Tab in Makefile | Re-indent command lines with a Tab |
| Claude review never appears on PRs | Missing secret or app | Re-run `/install-github-app`; check the Actions log |
| Same mistake twice | Not written down | Add one line under "Known pitfalls" in CLAUDE.md |
| Feature too big for a weekend | Plan too large | Ask Antigravity to split it into two specs; ship the first |
| You lost track between weekends | No handoff | Always run Prompt 13 before you stop |

Tools, flags and commands change often. If a command here fails, check that tool's current docs or run it with `--help`.

## Playbook compliance matrix

With Parts 1–8 in place, 61 of the playbook's 68 items are met, 3 are partly met, 4 don't apply to a solo developer, and none are unmet. Change a Status cell as your setup evolves.

### Principles, plan, design, build and test

| Stage · Play | Item | Status | Where in this guide |
| --- | --- | --- | --- |
| Principle | Loop: each stage commits what the next reads | Met | Parts 4, 5 (monitor issue → next intent) |
| Principle | Commits are the audit trail | Met | Part 4b Step 0 |
| Principle | Humans own judgment | Met | Gates 1 and 2 |
| Principle | Agents act up to the production gate, not past it | Met | Parts 3, 4b, 7 |
| Principle | Advisory skills plus deterministic hooks | Met | Part 2 Steps 4, 6 |
| Principle | Detection is deterministic; models act on results | Met | Part 5; Part 8 Gap 1 |
| Principle | One source of truth per artifact | Met | The repo |
| Plan · 01 | Brainstorm → intent.md | Met | Prompt 2 (/write-intent) |
| Plan · 01 | Owner reviews the draft before commit | Met | Prompt 2 |
| Plan · 01 | Intent template | Met | Part 2 Step 6 |
| Plan · 01 | Repeat processes encoded as skills | Met | Part 2 Step 6 |
| Plan · 01 | Non-engineers contribute via claude.ai | N/A solo | Solo |
| Plan · 01 | Measures: time to intent, share accepted | Met | Part 8 Gap 4 |
| Design · 02 | Accepted intent → spec.md | Met | Prompt 3 (Antigravity) |
| Design · 02 | Policy skills constrain the spec | Met | Part 2 Step 7: spec-policy skill + guidance file + \[abuse\] CI check |
| Design · 02 | Concerns resolved before engineering | Met | Prompts 4, 6 |
| Design · 02 | Front-end mock path | Met | Part 2 Step 5c: mock committed with each UI spec |
| Design · 02 | Automation path: spec PR on intent merge | Met | Part 8 Gap 3 |
| Design · 02 | spec.md committed with intent; plan mode starts | Met | Prompts 4, 8 |
| Design · 02 | Measures: intent-to-spec time, rework | Met | Part 8 Gap 4 |
| Build · 03 | Start in plan mode with intent and spec | Met | Prompt 8 |
| Build · 03 | Interrogate risks and rejected alternatives | Met | Prompts 5, 8 |
| Build · 03 | plan.md committed, kept in sync by a hook | Met | Part 5, Weekend 3 Step 3 |
| Build · 04 | Auto mode once guardrails mature | Met | Part 5, Weekend 3 Step 4 |
| Build · 04, 08 | Worktrees for parallel sessions | Met | Part 4b |
| Build · sidebar | One source of truth per artifact | Met | The repo |
| Build · 05 | CLAUDE.md trimmed, committed, corrected on repeats | Met | Part 2 Step 2; Prompt 13 |
| Build · 06 | Skills with trigger metadata, tested | Met | Part 2 Step 6; Part 5 Weekend 3 |
| Build · 06 | Org-wide plugins, policy-owner sign-off | N/A solo | Solo |
| Build · 07 | Hooks: protected paths, formatter, secrets; fast | Met | Part 2 Steps 3, 4 |
| Build · 08 | Scoped subagents; start with 2–3 sessions | Met | Part 5 Weekend 3; Part 4b |
| Test · 09 | Single commands that exit non-zero | Met | Part 2 Step 1 |
| Test · 09 | Commands and healthy output in CLAUDE.md | Met | Part 2 Step 2 |
| Test · 09 | Quantifiable done criteria | Met | Part 2 Step 5b; coverage gate |
| Test · 09 | Bug fixes: failing test first | Met | Prompt 10 |
| Test · 09 | Hook blocks test edits during fixes | Met | Part 8 Gap 2 |
| Test · 09 | UI: browser or screenshot loop | Met | Part 2 Step 5c: Playwright MCP, screenshots in PR, ui-review gate |
| Test · 10 | 20–50 real tasks as evals | Partly met | 10 + 4 security evals to start; grow weekly |
| Test · 10 | Evals on schedule and config changes, gated | Met | Part 5, Weekend 4 Step 1 |
| Test · 10 | An eval for every incident | Met | Part 5; Part 8 Gap 7 |

### Deploy and maintain

| Stage · Play | Item | Status | Where in this guide |
| --- | --- | --- | --- |
| Deploy · 11 | AI review on every PR | Met | Part 3 Step 1 |
| Deploy · 11 | REVIEW.md: passes, severities, nit cap | Met | Part 3 Step 2 |
| Deploy · 11 | Human approval threshold, branch protection | Met | Part 3 Step 3; Part 4b Step 0 |
| Deploy · 11 | @claude pushes fixes | Met | Prompt 12 |
| Deploy · 11 | Repeated findings fed into CLAUDE.md | Met | Prompt 13; Part 8 Gap 6 |
| Deploy · 11 | Monthly tuning by rating findings | Met | Part 8 Gap 6 |
| Deploy · 12 | Approvals as hooks that explain themselves | Met | Part 2 Step 4 |
| Deploy · 12 | Enterprise managed settings | N/A solo | Project deny rules instead |
| Deploy · 13 | Read-only judgment steps first | Met | Part 7 Step 6 |
| Deploy · 13 | Agent write steps arrive as PRs only | Met | Part 3 Step 3; Part 4b |
| Deploy · 13 | Sandboxed jobs, short-lived scoped tokens, own identity | Met | Part 4b Step 0 |
| Deploy · 13 | Deploy, status, rollback as MCP tools | Met | Part 8 Gap 9: per-environment deploy tools via a small MCP server |
| Deploy · 13 | Tiered autonomy: free in dev, gated in production | Met | Part 4b; Part 7 Step 9 |
| Deploy · 13 | Rehearse rollback in staging | Partly met | Production rehearsal (Part 7 Step 3); staging in Part 8 Gap 8 |
| Maintain · 14 | One metric with a stable baseline | Met | Part 5, Weekend 4 Step 2 |
| Maintain · 14 | Detection script versioned and unit-tested | Met | Part 5, Weekend 4 Step 2 |
| Maintain · 14 | Bands: 1σ log, 2σ diagnose, 3σ PR or runbook | Met | Part 5; Part 8 Gap 1 |
| Maintain · 14 | Agent writes its diagnosis as intent.md | Met | Part 5; Part 8 Gap 1 |
| Maintain · 14 | Dismissals tune the bands | Met | Part 8 Gap 1 |
| Maintain · 14 | Add an eval after each fix | Met | Part 5, Weekend 4 Step 1 |
| Maintain · 15 | Scheduled Claude Security scans | Partly met | Semgrep hosted (PR gate), Aikido staging scan, pip-audit, bandit (Part 5) |
| Maintain · 15 | Baseline first, dismiss with reasons | Met | Part 5, Weekend 4 Step 3 |
| Maintain · 15 | Bounded fixes via PR gate; larger ones as intent | Met | Part 3; Prompt 2 |
| Maintain · 15 | Evals for vulnerability classes | Met | Part 8 Gap 5 |
| Maintain · 15 | Findings to tracker; static analysis stays in CI | Met | GitHub issues; security job (Part 2 Step 5) |
| Maintain · 16 | Claude in incident channels (Claude Tag) | N/A solo | Slack only; ci-triage + issues instead |
| Maintain · 16 | Post-mortems in a version-controlled lessons file | Met | Part 8 Gap 7 |
| Maintain · 16 | Triage tickets: small fixes as PRs, larger as intent | Met | Prompt 12; /write-intent |

### Finishing the three partly met items

| Item | To make it Met |
| --- | --- |
| 20–50 evals | Add two evals each weekend from finished tasks until you reach 20 |
| Rehearse rollback in staging | Part 8 Gap 8, once real users depend on the app |
| Claude Security scans | Install the Claude Security plugin (claude-security@claude-plugins-official) if your plan includes it, then mark this Met; otherwise the free scanners in Part 5 stand in |
