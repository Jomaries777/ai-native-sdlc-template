# Guide map

Where each part of the *Weekend AI-native SDLC* guide lives in this template,
and what was left out on purpose. "Play" numbers refer to Anthropic's
[AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).

Built with: Spec Kit 1.4.8.dev0, Claude Code 2.1.329 (CI), uv 0.13,
Python 3.12, claude-code-action v1.0.284, mcp 2.x.

## Files by guide part

| Guide | Play | Files |
| --- | --- | --- |
| Part 1: setup | — | `.specify/`, `.agents/skills/speckit-*`, `.claude/skills/speckit-*`, `pyproject.toml`, `src/app/`, `uv.lock`, `.python-version` |
| Part 2 Step 1: test commands | 09 | `Makefile` |
| Part 2 Step 2: CLAUDE.md | 05 | `CLAUDE.md` |
| Part 2 Step 3: pre-commit | 07 | `.pre-commit-config.yaml`, `.gitleaksignore` |
| Part 2 Step 4: hooks | 07, 12 | `.claude/settings.json`, `.claude/hooks/guard.py` |
| Part 2 Step 5: CI | 09, 13 | `.github/workflows/ci.yml` |
| Part 2 Step 5b: AC coverage | 02, 09 | `scripts/check_ac_coverage.py`, `tests/acceptance/` |
| Part 2 Step 5c: UI gate | 02, 09 | `.mcp.json` (playwright), `.github/workflows/ui-review.yml`, `scripts/post_screenshots.sh` |
| Part 2 Step 6: write-intent | 01, 06 | `.agents/skills/write-intent/`, `.claude/skills/write-intent` (symlink) |
| Spec 001: issue → intent PR | 01 | `.github/workflows/issue-to-intent.yml`, `scripts/issue_intent.py`, `scripts/intent_pr.py`, the `intent` label (bootstrap) |
| Part 2 Step 7: security policy | 02, 06, 07 | `.claude/claude-security-guidance.md`, `.agents/skills/spec-policy/` |
| Part 3 Steps 1–2: review | 11 | `.github/workflows/claude-review.yml`, `REVIEW.md` |
| Part 3 Step 3: branch protection | 11, 12 | `scripts/bootstrap.sh` + `scripts/bootstrap.py` (ruleset, labels) |
| Part 3 Step 4 / Part 7 Steps 2, 9: release | 13 | `.github/workflows/release.yml` |
| Part 4: prompt templates | — | the guide itself (`docs/guide/`) |
| Part 4b Step 0: agent identity | 13 | `scripts/agent_token.py`, SETUP.md step 5 |
| Part 4b Step 1: other agents' rules | 08 | `.agent/rules/project.md`, `AGENTS.md` |
| Part 5 W3 Step 1: skill | 06 | `.agents/skills/python-style/` |
| Part 5 W3 Step 2: verifier | 08 | `.claude/agents/verifier.md` |
| Part 5 W3 Step 3: plan sync | 03 | `scripts/check_plan_sync.py` |
| Part 5 W4 Step 1: evals | 10 | `evals/`, `scripts/run_evals.py`, `.github/workflows/evals.yml` |
| Part 5 W4 Step 2: monitor | 14 | `scripts/detect.py`, `bands.yaml`, `.github/workflows/monitor.yml` |
| Spec 001: monitor finding → intent PR | 14 | `scripts/detect.py` (2σ: a `monitor` alert issue plus a draft intent PR), `scripts/intent_pr.py` |
| Part 5 W4 Step 3: security scans | 15 | `make security` (pip-audit, bandit, Semgrep), CodeQL via bootstrap, Dependabot |
| Part 7 Step 1: caching, slim runner | — | `ci.yml` (`enable-cache`, `ubuntu-slim` lint, unit reports) |
| Part 7 Step 3: smoke + rollback | 13 | `scripts/smoke.py`, `scripts/deploy.sh`, `.github/workflows/rollback.yml` |
| Spec 001: weekly staging rollback drill | 13 | `.github/workflows/rollback-drill.yml`, `scripts/drill.py`, `rollback.yml` (`target: staging`), `deploy-staging.yml`, the `drill` label (bootstrap) |
| Part 7 Step 4: feature flags | — | `src/app/flags.py`, `src/app/flags.toml` |
| Part 7 Step 5: pinned pipeline | — | SHA-pinned `uses:`, `.github/dependabot.yml`, `.github/CODEOWNERS` |
| Part 7 Step 6: CI diagnosis | 13 | `.github/workflows/ci-triage.yml` |
| Part 8 Gap 4: plan/design measures (and Part 7 Step 7's deploy counts) | 01, 02 | `.github/workflows/indicators.yml`, `scripts/indicators.py`: a weekly `indicators` issue with Plan, Design, PR, CI, Deploy and Incident rows |
| Part 8 Gap 1: 3σ runbooks | 14 | `runbooks/`, monitor's 3σ step |
| Part 8 Gap 2: locked tests | 09 | `guard.py` (`.claude/locked-tests.txt`) |
| Part 8 Gap 3: intent → spec PR | 02 | `.github/workflows/intent-to-spec.yml` |
| Part 8 Gap 5: security evals | 15 | `evals/sec-001…004`, `evals/_lib/` |
| Part 8 Gap 7: lessons | 16 | `LESSONS.md` |
| Part 8 Gaps 8–9: staging, deploy tools | 13 | `.github/workflows/deploy-staging.yml`, `tools/deploy_mcp.py`, `.mcp.json` (deploy) |
| Prompt 13: handoff | — | `NEXT.md` |

## Left as prompts or manual steps (by design)

| Guide item | Why not templated | How to add it |
| --- | --- | --- |
| Part 7 Step 7: lead time, change-failure rate, time to restore | Needs several weeks of real releases to mean anything; the weekly report has deploy counts only | The guide's Step 7 prompt, extending `scripts/indicators.py` |
| Part 8 Gap 6: monthly review tuning | A monthly human task | The guide's Gap 6 prompt, first Saturday of the month |
| Part 7 Step 8: `compose.test.yml` | Only for apps with services | Add when you add a database or cache |
| Constitution (Prompt 1) | Project-specific principles | Run Prompt 1 once per new project |
| Aikido, Semgrep platform, OWASP ZAP | External accounts | SETUP.md steps 4 and 7 |
| GitHub App, secrets, environments | Can't be copied by a template | SETUP.md steps 3, 5, 6 |
