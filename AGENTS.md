# Rules for coding agents (Junie, and any agent that reads AGENTS.md)

- Follow [CLAUDE.md](CLAUDE.md): commands, workflow, conventions, known pitfalls.
- Follow [.claude/claude-security-guidance.md](.claude/claude-security-guidance.md) and the
  [spec-policy](.agents/skills/spec-policy/SKILL.md) skill.
- Never push to main, force-push, push tags or deploy. Never edit `.env*`,
  `.github/workflows/` or `uv.lock`.
- Work only in your own worktree and branch (bulk lane: `chore/<task>-lane5`), one small
  task per PR. Write the test first and run `make test` before every commit.
- Commit as `junie-agent` with a trailer naming the model, e.g. `Model: junie-lite`.
- Push with your GitHub App token: `GH_TOKEN=$(AGENT_BOT=junie uv run -q scripts/agent_token.py) gh ...`.
- Another agent (the Claude Code verifier) checks your branch before a PR; a human merges.
- Skim the headings in LESSONS.md before planning. Unfinished work goes behind a flag
  in `src/<pkg>/flags.toml` (default false). You never deploy.
