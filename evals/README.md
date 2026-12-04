# Evals

An eval is a past task with a known good result (guide Part 5, Weekend 4).
Each folder `evals/<NNN-name>/` holds:

- `task.md`: the prompt, exactly as you'd give it to Claude Code.
- `check.sh`: exits 0 when the result is right, e.g. runs one pytest file.

`scripts/run_evals.py` runs each one in a throwaway worktree with
`claude -p`, then runs `check.sh` there. CI (`evals.yml`) runs them every
Monday and on PRs that change `CLAUDE.md`, `.claude/**` or `evals/**`, and
fails below an 80% pass rate.

- Start with 10, taken from features you've already built.
- Add one every time a bug reaches main, and one per vulnerability class
  (guide Part 8, Gap 5).
- Folders starting with `_` are skipped; `_example/` shows the shape.

Run locally:
```bash
uv run python scripts/run_evals.py            # all evals
uv run python scripts/run_evals.py --only 001-add-version-flag
```
