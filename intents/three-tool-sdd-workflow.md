# Intent: The template runs the Three-Tool SDD workflow

Source: `intents/Three-Tool SDD Workflow.html` (19 steps, 4 human gates,
setup S1–S6, parallel mode, small-changes path).

## Problem
I (solo developer) start every new project from this template. Spec Kit
takes an idea through spec.md, plan.md and tasks.md, but two parts of the
loop are missing. Nobody with fresh eyes reviews the intent, spec or plan
before code is written, and nothing checks later that the docs still match
the code. The build step also has no shared discipline: there is no handoff
from tasks.md to Superpowers, so each project would wire it up by hand, and
its skills would fight the template's own rules (TDD, verifier, lanes).
I want one written workflow that every new project follows. Nothing is
failing today. This adds a capability. It doesn't fix a bug.

## Outcome
- Every feature passes four human gates: intent approved, spec accepted,
  plan + tasks approved, code owner merges.
- Each tool owns its own steps. Elephant-Goldfish brainstorms the intent,
  reviews the spec and plan with fresh eyes, and reports drift. Spec Kit owns
  spec.md, plan.md and tasks.md. Superpowers builds with tests first and
  verifies before the PR. Claude Code and CI guard the merge.
- Antigravity writes every document. Claude Code writes only code and tests,
  and checks other agents' work. No lane is verified by the agent that wrote it.
- Superpowers takes over from tasks.md through a pinned bridge.
  `/speckit-implement` is removed from the template.
- Elephant-Goldfish reviews run in Antigravity.
- The skill names and hooks of Elephant-Goldfish, Superpowers and Spec Kit
  no longer collide.
- Intents live in `intent/`, not `intents/`.
- On a `fix/` branch, tests lock once a commit starting `test: failing repro`
  lands. Tests committed up to that point can't be edited, and new test files
  can still be added. This lock replaces `.claude/locked-tests.txt`.
- REVIEW.md uses three severity levels (critical, major, minor) and allows
  at most 5 nits per PR.
- Parallel lanes (Claude Code, Antigravity, Junie) and the small-changes path
  (spec tweak, bug fix) both work end to end.
- A new project is ready for its first intent in under 30 minutes after
  "Use this template", with no extra manual setup steps.
- `make test` and `tests/template/` stay green, and every CI check passes on
  the first push of a new project.
- CLAUDE.md, README and GUIDE-MAP each say who owns which step. No rule is
  stated twice in a way that conflicts.

## Users and systems affected
- Me, in each new project made from the template.
- Agents: Claude Code, Antigravity, Junie.
- Spec Kit (`.specify/`, constitution, templates), `.claude/` (skills, hooks,
  verifier), `.agent/rules/`, `.agents/skills/`, CLAUDE.md, AGENTS.md,
  REVIEW.md, `evals/`, `tests/template/` guard tests, README, SETUP.md.

## Constraints
- Solo, weekends only, small PRs (under ~400 lines each).
- Elephant-Goldfish and Superpowers are third-party, each kept by one
  maintainer. Their versions, and the bridge's, must be pinned and upgraded
  on purpose. Upgrades come from each tool's maintainer.
- Public template: nothing installed may reach secrets or run on fork PRs.
- Changes to `.github/workflows/` and `uv.lock` need my approval.

## Out of scope
- Replacing Spec Kit as the owner of spec, plan and tasks.
- Replacing the verifier subagent.
- Codex support, and Windows/PowerShell support.
- The claude.ai path for non-engineers (step 1). I'm the only user.
- Any OpenSDLC piece.

## Open questions
- Which names and hooks collide, and how is each collision resolved?
- When a maintainer releases a new version, what makes the template move
  its pin, and who checks it?
