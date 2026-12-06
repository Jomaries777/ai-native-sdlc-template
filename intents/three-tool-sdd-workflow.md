# Intent: The template runs the Three-Tool SDD workflow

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
- A new feature passes four human gates: intent approved, spec accepted,
  plan + tasks approved, code owner merges. A small change (spec tweak or
  bug fix) skips the first three, and still needs review and a code owner.
- Each tool owns its own steps. Elephant-Goldfish brainstorms the intent,
  reviews the spec and plan with fresh eyes, and reports drift. Spec Kit owns
  spec.md, plan.md and tasks.md. Superpowers builds with tests first.
  Claude Code and CI guard the merge.
- Antigravity writes every document. Claude Code writes code and tests, and
  edits plan.md or tasks.md only to record a deviation.
- Nothing merges without a check by a session that didn't write it.
- When tasks.md is approved, the build starts in one step, and only one
  path builds it.
- Once a bug's reproducing test is committed, the fix can't weaken it, and
  new tests can still be added.
- Review findings are ranked by severity, with few enough nits to read.
- Parallel lanes (Claude Code, Antigravity, Junie) and the small-changes path
  both work end to end.
- A new project is ready for its first intent within 30 minutes of
  "Use this template", counting every manual step.
- `make test` and `tests/template/` stay green, and every CI check passes on
  the first push of a new project.
- CLAUDE.md, README and GUIDE-MAP each say who owns which step. No rule is
  stated twice in a way that conflicts.

## Users and systems affected
- Me, in each new project made from the template.
- Agents: Claude Code, Antigravity, Junie.
- Spec Kit (`.specify/`, constitution, templates), `.claude/` (skills, hooks,
  verifier, test lock), `.agent/rules/`, `.agents/skills/`, CLAUDE.md,
  AGENTS.md, REVIEW.md, `evals/`, `tests/template/`, README, SETUP.md.
- What reads `intents/` today, among others: `specs/001-playbook-gaps` (Done)
  and its acceptance tests, the `write-intent` skill, `scripts/` (intent_pr,
  issue_intent, detect, indicators), `intent-to-spec.yml` and
  `issue-to-intent.yml`, README and the weekend guide.

## Constraints
- Solo, weekends only, small PRs (under ~400 lines each).
- Elephant-Goldfish, Superpowers and the bridge are third-party, each kept by
  one maintainer. Pin their versions and upgrade on purpose. Upgrades come
  from each tool's maintainer.
- Public template: nothing installed may reach secrets or run on fork PRs.
- Changes to `.github/workflows/` and `uv.lock` need my approval.
- Decided by me (source: `docs/guide/three-tool-sdd-workflow.html`):
  - Superpowers takes over tasks.md through a pinned bridge, and
    `/speckit-implement` is removed.
  - Elephant-Goldfish reviews run in Antigravity.
  - Intents move from `intents/` to `intent/`.
  - On `fix/` branches, the Three-Tool test lock (it starts at a
    `test: failing repro` commit) replaces `.claude/locked-tests.txt`.
  - REVIEW.md uses critical, major and minor, with at most 5 nits.

## Out of scope
- Replacing Spec Kit as the owner of spec, plan and tasks.
- Replacing the verifier subagent.
- Codex support, and Windows/PowerShell support.
- The claude.ai path for non-engineers (step 1). I'm the only user.
- Any OpenSDLC piece.

## Open questions
- [auth] Each new agent needs credentials: per-agent GitHub App tokens, a
  Junie API key, an Antigravity account, and branch protection with
  code-owner approval. Who holds them, and what can each one reach?
- How do Superpowers' own check and the verifier subagent split the work?
- How does everything that reads `intents/` move to `intent/` without
  breaking `specs/001-playbook-gaps`' Done acceptance criteria?
- Which skill names and hooks collide, and how is each collision resolved?
- When a maintainer releases a new version, what makes the template move
  its pin, and who checks it?
