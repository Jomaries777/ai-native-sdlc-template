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
    # permission check (R6) first; then open + not a PR; dedupe; writes <dir>/issue.md (data,
    # author removed, mentions defused) and outputs skip, slug, branch, link, author;
    # <dir> must be outside the checkout
issue_intent.py fill --source <dir>/issue.md --slug <slug> --link <url>
    # no-AI template fill into intents/<slug>.md, the issue body blockquoted under Problem
issue_intent.py collect --out <dir>
    # copies every file changed in the checkout (git status: hidden, deleted and linked
    # files included) into <dir>, the artifact `publish --from` checks
```

## intent_pr.py (lane 2)

```text
intent_pr.py publish --from <dir> --slug <slug> --branch <branch> \
                     --source-kind issue|monitor --source-ref <n|metric> [--author <login>]
    # <dir> must hold exactly one file, intents/<slug>.md (no links); validate (data-model
    # IntentFile), strip author, defuse mentions, dedupe, (issue kind) re-check the issue is
    # open: closed -> exit 0, nothing written; create the branch from main and write the file
    # through `gh api` (no git push, no credentials in the checkout), open a DRAFT PR,
    # comment on the issue (issue kind); outputs intent_pr=<url>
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

At level ≥ 2 and not `--dry-run`, it first opens or finds the alert issue
(body: the reason and the run link), so the alert never depends on the PR. It
then calls `open_or_update_intent_pr` with `kind=monitor`, `ref=<metric>` and
content from `intent_draft()`, which links the run (`Source:`) and the alert
issue. When the PR or the issue is new, it comments `Intent PR: <url>` on the
issue. If the PR fails, it comments the error on the issue, prints a
`::warning::`, and still exits 0. Its `$GITHUB_OUTPUT` gains `intent_pr=<url>`
(empty when no PR).
