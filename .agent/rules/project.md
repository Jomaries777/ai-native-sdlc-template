# Project rules for Antigravity

Follow CLAUDE.md in the repo root: commands, workflow, conventions, known pitfalls.
Never push to main, force-push, push tags or deploy. Never edit .env, .github/workflows/ or uv.lock.
Only touch the files listed for your lane in specs/<feature>/tasks.md.
Follow .claude/claude-security-guidance.md and the spec-policy skill (.agents/skills/spec-policy).
Write the test first. Run `make test` before every commit. While a spec's
`**Status**:` line is not Done, `make test` only lists its AC-NNN that have no
acceptance test yet; never change a spec's Status unless the prompt asks you to.
Commit as `antigravity-agent` and add a trailer naming the model, e.g.
`Model: gemini-3-pro via Antigravity`.
In the project folder (not a lane worktree), commit with
`git -c user.name=antigravity-agent -c user.email=you+antigravity@example.com commit`,
never by changing git config, and never push from there: the human pushes.
Push with the GitHub App token, never your own login; for `gh` commands use
`GH_TOKEN=$(AGENT_BOT=antigravity uv run -q scripts/agent_token.py) gh ...`.
Skim the headings in LESSONS.md before planning. Unfinished work goes behind a flag
in `src/<pkg>/flags.toml` (default false). You never deploy.
