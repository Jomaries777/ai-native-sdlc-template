# Data model: 001-playbook-gaps

No database. These are the in-memory records the scripts build and the
artefacts they publish.

## StagingRelease
| Field | Type | Rule |
|---|---|---|
| tag | str | Matches `^v\d+\.\d+\.\d+(-rc\d+)?$`, otherwise the run is ignored |
| deployed_at | datetime | From the run's `createdAt` |
| source | `deploy` \| `rollback` | Which workflow put it on staging; drill runs are excluded |

## DrillPlan
| Field | Type | Rule |
|---|---|---|
| state | `ready` \| `skipped` | |
| current | str \| None | Newest StagingRelease.tag (B) |
| previous | str \| None | Newest earlier tag ≠ current (A) |
| reason | str | Required when skipped: `deploys off`, `fewer than two staging releases`, `previous release missing` |

## DrillResult
| Field | Type | Rule |
|---|---|---|
| outcome | `pass` \| `fail` \| `skipped` | `pass` only if both runs succeeded |
| back_run / forward_run | URL \| None | |
| left_on | str \| None | The release staging is on at the end (current if forward succeeded) |
| target | literal `staging` | Constant; any other value raises before a `gh` call (AC-004) |

State transitions: `planned → back → forward → pass`. A failure at `back`
still goes to `forward`. A failure at either step gives `fail` and an
alert issue.

## IntentSource
| Field | Type | Rule |
|---|---|---|
| kind | `issue` \| `monitor` | |
| ref | int \| str | Issue number, or the metric name |
| title | str | ≤ 200 characters, control characters removed |
| body | str | ≤ 20,000 characters; when cut, a `> Truncated` note is added |
| link | URL | Issue URL or monitor run URL |
| author | str \| None | Used **only** to strip the login from output; never written (Q3) |

## IntentFile
| Field | Type | Rule |
|---|---|---|
| path | str | `intents/<slug>.md`, slug `^[a-z0-9]+(-[a-z0-9]+)*$`, ≤ 60 characters; fallback `issue-<n>` or `monitor-<metric>` |
| content | str | Write-intent template headings in order: Problem, Outcome, Users and systems affected, Constraints, Out of scope, Open questions; ≤ 24,000 characters (room for a full 20,000-character `IntentSource.body` plus the template); a `Source:` line with `IntentSource.link` |
| branch | str | `intent/issue-<n>` or `intent/monitor-<metric>` |

Validation (`intent_pr.py publish`): exactly one changed path, and it
equals `path`; it resolves inside `intents/`; length ≤ 24,000 characters; all headings
present; author login absent; `@mentions` defused.

## IndicatorsReport
| Field | Type | Rule |
|---|---|---|
| window_end | date | The run date in UTC; the window is the previous 7 days (intent acceptance alone uses 4–8 weeks before `window_end`, and its label says so) |
| rows | 6 × Row | Fixed order: Plan, Design, PR, CI, Deploy, Incident |

Row: `name`, `values: list[(label, str)]`, `source: str`. Each value is a
number, `0`, `no activity` or `unavailable`, never blank (AC-014).

| Row | Values |
|---|---|
| Plan | intents merged; median h intent PR open→merge; intent acceptance % (merged 4–8 weeks ago → spec) |
| Design | specs merged; median days intent merge→spec merge; rework commits (spec.md after tasks.md) |
| PR | merged; median h open→merge; open now |
| CI | runs on main; pass rate |
| Deploy | releases (ok/failed); staging deploys; last drill outcome |
| Incident | monitor alert issues opened; drill alert issues opened; production rollbacks |
