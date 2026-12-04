# ai-native-sdlc-template

A GitHub template for solo, weekend Python projects built with an AI-native
SDLC: Spec Kit writes specs, Claude Code and Antigravity build in parallel
lanes, and you own three gates: approving the spec and plan, merging each PR,
and pushing the release tag.

## Start a project
1. Click **Use this template** on GitHub, then clone your new repo.
2. `scripts/bootstrap.sh <new-name>`: renames the package, installs, runs
   `make test`, and applies the GitHub settings a template can't copy.
3. Follow [SETUP.md](SETUP.md) for secrets, the agents' GitHub App and deploys.
4. Your first feature: `/write-intent` in Antigravity or Claude Code.

## What's inside
- `make test` (lint, unit, acceptance) and `make security`, the same in CI
- Guardrails: `CLAUDE.md`, Claude Code hooks, pre-commit with gitleaks,
  an acceptance-criteria coverage gate with abuse cases
- Gates: Claude PR review, required checks, a UI screenshot gate, tag-only
  releases with build-once, smoke test, rollback and a release window
- The loop: evals (including security evals), a daily CI monitor with
  3-sigma runbooks, CI triage, intent-to-spec PRs, lessons and handoff notes

Every file is mapped to the guide in [docs/template/GUIDE-MAP.md](docs/template/GUIDE-MAP.md).
The template's own intent, spec and plan are in [docs/template/](docs/template/).
`tests/template/` checks that the guardrails keep working.
