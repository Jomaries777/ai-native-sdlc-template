# app

## Commands
- Test everything: `make test` (lint, unit, acceptance; must pass before you say you are done)
- One check: `make lint`, `make unit`, `make acceptance`, `make security`
- Format: `make fmt`
- Healthy output: ruff "All checks passed!", mypy "Success", pytest all passed with
  coverage >= 80%, and "All N acceptance criteria have tests." (while a spec's
  Status is not Done, its untested AC-NNN are listed instead).

## Workflow
- Specs live in `specs/<NNN-feature>/`. Read intent.md, spec.md and plan.md before coding.
- New ideas start with the `write-intent` skill; specs follow the `spec-policy` skill.
- Spec Kit skills: `/speckit-specify`, `/speckit-clarify`, `/speckit-plan`, `/speckit-tasks`,
  `/speckit-analyze`.
- Every `AC-NNN` in a spec gets exactly one test in `tests/acceptance/test_ac_NNN_*.py`,
  marked `@pytest.mark.acceptance`, driving the app from outside. `make acceptance`
  requires them once spec.md says `**Status**: Done` (set by the finish-the-feature PR).
- If the code diverges from plan.md, update plan.md in the same commit.
- Bug fixes: write a failing test first; never edit that test to make it pass.
- Never push to main, force-push, push tags or deploy. Push a feature branch and open a PR;
  the human merges and tags releases.
- Never edit `.env*`, `.github/workflows/` or `uv.lock` by hand; ask the human.
- Follow `.claude/claude-security-guidance.md`.
- Before a PR, use the `verifier` subagent; no lane is reviewed by the agent that wrote it.
- Skim the headings in LESSONS.md before planning.
- Unfinished work merges behind a flag in `src/<pkg>/flags.toml` (default false); its
  acceptance tests set `FLAG_<NAME>=true` with monkeypatch. List open flags in NEXT.md.
- Deploys only through the `deploy` MCP tools; there is no production deploy tool.

## Parallel lanes
- Lane worktrees commit as `claude-agent` with a trailer naming the model,
  e.g. `Model: claude-opus-5-5`.
- In a lane, run `gh` as your GitHub App bot (falls back to the shared one):
  `GH_TOKEN=$(AGENT_BOT=claude uv run -q scripts/agent_token.py) gh pr create ...`.
- Only touch the files listed for your lane in `specs/<feature>/tasks.md`.

## Conventions
- Python 3.12, type hints everywhere (mypy strict), src/ layout, ruff for lint and format.
- Standard library first; add a dependency only with a stated reason in plan.md.
- `tests/template/` checks the template's own guardrails; keep them passing.

## Known pitfalls
- (add a line each time Claude repeats a mistake)
