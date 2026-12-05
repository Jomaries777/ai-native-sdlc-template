# CLI contracts

All scripts run with `uv run python scripts/<name>.py …`. Every script:

- reaches GitHub only through `gh`, run via an injectable `runner`;
- writes `key=value` lines to `$GITHUB_OUTPUT` when that is set;
- exits `0` for success and for every "skip" (with a `::notice::` line),
  `1` for a real failure, and `2` for bad arguments.

## drill.py

```text
drill.py plan                       # prints state/current/previous/reason; outputs the same keys
drill.py run --run-id <id> [--attempt <n>]   # dispatches + watches rollback.yml twice; alerts on failure
```

| Env | Meaning |
|---|---|
| `DEPLOY_ENABLED` | Anything other than `true` → skipped (`deploys off`) |
| `GITHUB_REPOSITORY`, `GITHUB_SERVER_URL` | For links |

Guarantees: no `gh` argument ever contains `production`, and every dispatch
sets `target=staging` (AC-004). Drill ids are `<run id>-<attempt>-back|forward`,
and runs are matched by their full title. A gh error fails only that step, so
the forward step always runs. A `gh release view` error other than "not found"
fails the job instead of skipping. `run` exits 1 when the outcome is `fail`, after
the alert issue is opened or found.

## issue_intent.py (lane 3)

```text
issue_intent.py from-issue --number <n> --actor <login> --out <dir>
    # permission check (R6); open + not a PR; dedupe; writes <dir>/issue.md (data) and
    # outputs slug, branch, skip=true|false; <dir> must be outside the checkout
issue_intent.py fill --source <dir>/issue.md --slug <slug> --link <url>
    # no-AI template fill into intents/<slug>.md
```

## intent_pr.py (lane 2)

```text
intent_pr.py publish --slug <slug> --branch <branch> --source-kind issue|monitor \
                     --source-ref <n|metric> [--author <login>]
    # validate (data-model IntentFile), strip author, defuse mentions, commit, push,
    # open DRAFT PR, comment on the issue (issue kind); just before pushing, dedupe again
    # and (issue kind) re-check the issue is open: closed -> exit 0, nothing pushed
```

Library API used by `detect.py`:
`open_or_update_intent_pr(source: IntentSource, content: str, runner) -> str`
returns `"opened <url>"`, `"commented <url>"` or `"skipped: <reason>"`.

## indicators.py

```text
indicators.py [--end YYYY-MM-DD] [--dry-run]
    # builds IndicatorsReport; prints markdown; writes $GITHUB_STEP_SUMMARY;
    # unless --dry-run: opens this week's `indicators` issue, closes older ones
```

Reads `git log` (full history needed), `gh pr list`, `gh run list` and
`gh issue list`. A failing source sets its row values to `unavailable` and
the report is still published (exit 0).

## detect.py (changed)

At level ≥ 2 and not `--dry-run`, it calls `open_or_update_intent_pr` with
`kind=monitor`, `ref=<metric>`, and content from the existing
`intent_draft()`. It then opens or finds the alert issue, now with a short
body that links the PR instead of carrying the draft. Its `$GITHUB_OUTPUT`
gains `intent_pr=<url>`.
