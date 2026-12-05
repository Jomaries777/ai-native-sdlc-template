# Implementation Plan: Close the last four playbook gaps without OpenSDLC

**Branch**: `001-playbook-gaps` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-playbook-gaps/spec.md`

## Summary

Four standard-library Python scripts in `scripts/`, in the same style as
`scripts/detect.py`. Each is driven by a small workflow and talks to GitHub
only through the `gh` CLI:

- `drill.py` + `rollback-drill.yml`: every Saturday it finds staging's
  current and previous release from the run history, runs the existing
  `rollback.yml` twice with the target hard-wired to staging (back to the
  previous release, then forward again), and opens an alert issue only if
  the drill fails.
- `intent_pr.py`: the one place that turns text into a write-intent file
  and opens a **draft** pull request for it. It is shared by the monitor
  (`detect.py` at 2σ and above) and by the new `issue-to-intent.yml`.
- `issue-to-intent.yml`: runs when the `intent` label is added. It works
  in two jobs. A read-only Claude job (or a plain template fill when there
  is no Claude token) writes one file. A separate job with no AI checks
  that file, commits it and opens the PR.
- `indicators.py` + `indicators.yml`: every Saturday it publishes one
  `indicators` issue with six rows. The Plan and Design rows use the guide's
  own Gap 4 measures, taken from `specs/`/`intents/` git history and intent
  PRs.

Intent PRs open as drafts. Marking one "Ready for review" is a human
event, so CI runs on it, which works around GitHub's rule that PRs opened
with `GITHUB_TOKEN` never trigger workflows (research R1).

## Technical Context

**Language/Version**: Python 3.12 (mypy strict, ruff), Bash only in workflow steps

**Primary Dependencies**: standard library; `pyyaml` (already a dev dependency, used by `detect.py`); `gh` CLI (preinstalled on GitHub runners); `anthropics/claude-code-action` (already pinned in the repo). No new dependency.

**Storage**: none. State lives in GitHub (run history, issues, PRs, labels) and git history.

**Testing**: pytest. Unit-level tests in `tests/template/test_<script>.py` use an injected `runner` (the pattern from `test_detect.py`). Acceptance tests in `tests/acceptance/test_ac_NNN_*.py` run each script as a subprocess, with a fake `gh` on `PATH` and a temporary git repository ([contracts/fake-gh.md](contracts/fake-gh.md)). Workflow shape is checked by YAML tests in `tests/template/test_workflows.py`.

**Target Platform**: GitHub Actions `ubuntu-latest`/`ubuntu-slim`; the maintainer's macOS for local runs.

**Project Type**: repository automation (CLI scripts plus workflows) inside the template.

**Performance Goals**: issue label to draft PR in under 10 minutes (SC-004). Most of that is runner start-up and Claude.

**Constraints**: free GitHub Actions minutes on a public repo; least-privilege `permissions:`; actions pinned to a SHA (TPL-023); no `${{ github.event.* }}` text inside `run:` (TPL-045, extended to issues); every new scheduled job is green with deploys off and no Claude token (FR-016).

**Scale/Scope**: one maintainer, at most tens of PRs and a few releases a week. One report and one drill a week.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` is still the unfilled template (Prompt 1 is
run per project), so the gates come from CLAUDE.md and the spec-policy skill.

| Gate | Status |
|---|---|
| Standard library first; any dependency has a stated reason | Pass. No new dependency. |
| Type hints, mypy strict, ruff | Pass. Same tooling as `detect.py`. |
| Every AC-NNN has exactly one `tests/acceptance/test_ac_NNN_*.py` | Planned. The 16 tests are listed in tasks.md. |
| [abuse] criteria present (AC-004, 010, 011, 012) | Pass |
| Auth and personal data decided by the human | Pass (spec Clarifications Q1–Q3) |
| Never edit `.github/workflows/` without the human | **Needs approval.** The workflow changes are listed below and announced one by one before writing. |
| Unfinished work behind a flag in `flags.toml` | Not used. Each lane ships one complete user story; template scripts are not app code. |
| `tests/template/` stays green | Planned. The guard tests are extended, never loosened. |

Re-check after Phase 1: all gates pass. The workflow edits still need the
human's go-ahead.

## Workflow changes (need the human's approval)

| File | Change | Why |
|---|---|---|
| `rollback-drill.yml` | **new**. Saturday 00:00 UTC plus a manual run with **no inputs**; `actions: write`, `issues: write`, `contents: read` | US1 |
| `issue-to-intent.yml` | **new**. `issues: [labeled]`; job `draft` is read-only (Claude or template fill); job `publish` has `contents/pull-requests/issues: write` and no AI | US3 |
| `indicators.yml` | **new**. Saturday 02:00 UTC plus manual; `contents: read`, `issues: write`, `actions: read`, `pull-requests: read`; full git history | US4 |
| `rollback.yml` | add `run-name`, plus an optional `drill_id` input | Drill finds its own runs; staging history is readable |
| `deploy-staging.yml` | add `run-name: deploy-staging ${{ inputs.tag }}` | Staging history (R3) |
| `monitor.yml` | 3σ prompt: comment the diagnosis on the intent PR instead of writing it into an issue | US2 |
| `ci.yml`, `ui-review.yml` | add the `ready_for_review` PR type | CI runs on bot-opened draft intent PRs (R1) |

## Project Structure

### Documentation (this feature)

```text
specs/001-playbook-gaps/
├── intent.md
├── spec.md
├── plan.md              # this file
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1: CLI, workflow, file-format and fake-gh contracts
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
scripts/
├── gh_cli.py            # new: run gh, parse JSON, open/find issues (shared, extracted from detect.py)
├── intent_pr.py         # new: slug, sanitise, one-file check, draft PR, dedupe; `publish` CLI
├── issue_intent.py      # new: `from-issue` (permission check, issue → data file) and `fill`
├── drill.py             # new: plan + run the staging rollback drill
├── indicators.py        # new: six-row weekly report
└── detect.py            # changed: ≥2σ opens an intent PR (via intent_pr) and a short alert issue
.github/workflows/       # see "Workflow changes"
scripts/bootstrap.py     # changed: also creates the `intent` and `indicators` labels
docs/template/GUIDE-MAP.md, README.md, docs/guide/…  # plays 1, 13, 14 and Gap 4 marked met
tests/
├── acceptance/
│   ├── fakes/gh         # fake gh CLI (contracts/fake-gh.md)
│   ├── conftest.py      # fixtures: fake gh on PATH, temp git repo with specs/ history
│   └── test_ac_001_…py … test_ac_016_…py
└── template/
    ├── test_drill.py, test_intent_pr.py, test_issue_intent.py, test_indicators.py, test_gh_cli.py
    ├── test_detect.py   # updated for intent PR
    ├── test_workflows.py  # lane 0: TPL-045 widened to issue text, ready_for_review
    └── test_wf_drill.py, test_wf_monitor.py, test_wf_issue_intent.py, test_wf_indicators.py
                           # one guard file per lane, so lanes never share a file
```

**Structure Decision**: The scripts sit in `scripts/` next to `detect.py`,
not in `src/app/`. They are template tooling, and `src/app` belongs to the
project made from the template. Coverage (`--cov=src`) doesn't measure
them, so they are tested in `tests/template/` the way `detect.py` is.

## Lanes (input to /speckit-tasks)

| Lane | Story | Files | Depends on |
|---|---|---|---|
| 0 | shared | `scripts/gh_cli.py`, `tests/acceptance/fakes/gh`, `tests/acceptance/conftest.py`, `ci.yml`/`ui-review.yml` trigger, `bootstrap.py` labels, `test_workflows.py` guards, no-OpenSDLC guard | — |
| 1 | US1 drill | `drill.py`, `rollback-drill.yml`, `rollback.yml`, `deploy-staging.yml`, AC-001…004 | 0 |
| 2 | US2 monitor | `intent_pr.py`, `detect.py`, `monitor.yml`, AC-005…007 | 0 |
| 3 | US3 issue | `issue_intent.py`, `issue-to-intent.yml`, AC-008…012, AC-016 (uses `intent_pr.py`) | 2 |
| 4 | US4 report | `indicators.py`, `indicators.yml`, AC-013…015 | 0 |
| 5 | docs | GUIDE-MAP, README, guide, NEXT.md, LESSONS headings check | 1–4 |

Lanes 1, 2 and 4 can run in parallel after lane 0. tasks.md has the
exact file list for each lane.

## Changes during implementation

Each lane appends here, under its own heading only, in the same commit as
the code that drifts from this plan.

### Lane 0
- `scripts/gh_cli.py` API for later lanes: `run(cmd)`, `run_json(cmd, runner)`,
  `find_or_open_issue(title, body, runner, labels=()) -> ("found"|"opened", url)`,
  `close_issues_with_label(label, keep, runner) -> [closed numbers]`.
- The fake `gh` accepts a non-string `stdout` in a rule and prints it as JSON.
### Lane 1
- Added `tests/acceptance/drill_helpers.py` (shared fake-gh scenarios for AC-001…004);
  imported as `drill_helpers` because `tests/acceptance/` is not a package.
- `rollback-drill.yml` runs `python3 scripts/drill.py` directly (stdlib only, no uv
  step) and sets `GH_REPO` so `gh` needs no git remote.
- `drill.py` imports its sibling `gh_cli`; unit tests add `scripts/` to `sys.path`.
- AC-004 checks every gh argument, alert text included, so the alert never says
  "production".
- After the verifier pass: each step catches gh errors so the forward step and
  the alert always happen; drill ids carry `$GITHUB_RUN_ATTEMPT`; runs match by
  full title; `left_on` is only claimed after a passing forward run; a repeat
  failure comments on the open alert; a `gh release view` error other than
  "not found" fails the job; `rollback.yml` rejects `drill_id` unless the
  target is staging; `gh_cli.run` echoes gh's stderr.
- Known limit (not fixed): a human staging deploy started *during* a drill can be
  cancelled or overwritten (one pending run per concurrency group, R4); a job
  timeout raises no alert issue (the red run is the signal).
### Lane 2
### Lane 3
### Lane 4
- Added `tests/acceptance/indicators_helpers.py` (shared fake-gh scenarios and table
  parsers for AC-013…015); imported as `indicators_helpers` because `tests/acceptance/`
  is not a package.
- `indicators.yml` runs `python3 scripts/indicators.py` directly (stdlib only, no uv
  step) with `GH_REPO` set; `indicators.py` imports its sibling `gh_cli` and takes an
  optional `repo` path alongside the injectable `runner`.
- `Deploy` splits `releases (ok/failed)` into two separate values (`releases ok` and
  `releases failed`), and its last drill value reports the latest completed
  `rollback-drill.yml` run's `conclusion` (`no activity` when none completed).
- The 7-day window is the 7 UTC days ending on `--end` inclusive
  (`[end - 6d 00:00Z, end + 1d 00:00Z)`), and the 4–8-week intent-acceptance window is
  `[end + 1d - 8w, end + 1d - 4w)`.
- `read_history` walks `git log --first-parent -m --reverse -M --name-status -- intents specs`
  instead of per-file `git log --follow --diff-filter=A`, so `git mv` renames are followed
  without `--follow`'s copy detection misattributing distinct intents that share identical text.
- History semantics: rework counts first-parent (merged) changes; times are merge times.
- After review: the report covers the previous Sat..Fri week ending the most recent Friday before
  the run (`--end` defaults to the most recent Friday before the run in UTC), `last drill` is the
  newest completed `rollback-drill.yml` run by `createdAt` regardless of window, same-week reruns
  update the open `--label indicators` issue via `gh issue edit` (listing `--label indicators`
  directly instead of `gh_cli.find_or_open_issue`), deleted loose `intents/*.md` retain their add
  time, and closing older issues is skipped with `::warning::` when no issue number can be parsed.
- data-model.md says window_end is the run date; it is the most recent Friday before the run (lane 5 updates data-model.md).
- Lane 4 lands as three stacked PRs: 4a the `specs/` history rows (Plan, Design) and
  AC-015; 4b the gh rows (PR, CI, Deploy, Incident); 4c publishing the issue,
  `indicators.yml`, AC-013 and AC-014. Until 4c every run is a dry run, and the notes
  above on publishing, the workflow and the gh rows describe 4b and 4c.
### Lane 5

## Complexity Tracking

No violations. One note: issue-to-intent uses two jobs rather than one.
That is deliberate. The job that reads untrusted text holds no write token
(FR-011).
