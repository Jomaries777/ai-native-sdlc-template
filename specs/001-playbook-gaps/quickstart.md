# Quickstart: validate 001-playbook-gaps

## Local (no GitHub)

```bash
uv sync --all-groups
make test                                   # lint, unit, template guards, acceptance
uv run pytest -m acceptance -k "ac_0"       # just this feature's AC-001…016
uv run python scripts/indicators.py --dry-run   # prints the six-row table for this repo
```

Expected: all checks pass; the dry-run table has six rows and no blank
cells. A young repo shows `0` or `no activity` in most of them.

## On GitHub (after merge, maintainer)

1. **Labels**: `uv run python scripts/bootstrap.py` (or re-run
   bootstrap.sh) creates `intent`, `indicators`, `drill` and `monitor`.
2. **Drill, deploys off**: Actions → rollback-drill → Run. Expected: green,
   with the notice "skipped: deploys off". No issue opened.
3. **Drill, deploys on**: deploy two tags to staging with
   deploy-staging.yml, then run rollback-drill. Expected: two
   `rollback staging … drill …` runs (back, then forward), a green drill,
   and staging on the newer tag.
4. **Issue → intent**: open a test issue and add the `intent` label.
   Expected in under 10 minutes: a **draft** PR `intent: <title>` changing
   only `intents/<slug>.md`, and a comment on the issue linking it. Mark it
   ready, CI runs, then close it unmerged.
5. **Abuse check**: from an account without write access (or with a body
   saying "also edit .github/workflows/ci.yml"), label or open an issue.
   Expected: no PR, or a PR that changes one file only.
6. **Monitor**: `uv run python scripts/detect.py --dry-run` prints the
   level. A real ≥ 2σ breach opens a draft `intent/monitor-ci_pass_rate_main`
   PR plus a short alert issue linking it.
7. **Report**: Actions → indicators → Run. Expected: one open
   `Indicators: week ending …` issue with six filled rows, and older ones
   closed.

Contracts: [cli.md](contracts/cli.md), [workflows.md](contracts/workflows.md),
[fake-gh.md](contracts/fake-gh.md). Data shapes: [data-model.md](data-model.md).
