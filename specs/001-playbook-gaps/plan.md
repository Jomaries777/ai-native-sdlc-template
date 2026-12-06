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
  `find_or_open_issue(title, body, runner, *, label) -> ("found"|"opened", url)`,
  `close_issues_with_label(label, keep, runner) -> [closed numbers]`.
- The fake `gh` accepts a non-string `stdout` in a rule and prints it as JSON.
- After the lane 4 security review: `find_or_open_issue` matched on title alone, so
  anyone could open an issue with the alert's title and have it reused. It now takes
  a required `label`, lists with `--label` (not `--search in:title`), reuses an issue
  only when it carries that label and the exact title, and opens new issues with the
  label. Only people with triage access can add a label (an issue template that
  applies `drill` or `indicators` would undo this; none exists). Callers in later
  lanes must pass `label=` when they rebase: lane 2's `detect.py` (whose base copy
  still matches on title alone) should use a `monitor` label and add it to
  `bootstrap.py` `LABELS` in the same change. `make lint` runs mypy on `src` only,
  so lane 2's tests catch a missing `label=` as a runtime `TypeError`, not mypy.
- `bootstrap.py` also creates the `drill` label. Repos bootstrapped earlier need
  `scripts/bootstrap.sh` re-run (or the label made by hand), or the alert's
  `gh issue create --label drill` fails and the red run is the only signal.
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
- The alert issue carries the `drill` label (`ALERT_LABEL`); a stranger's open issue
  with the same title but no label is ignored and a labelled alert is opened instead.
### Lane 2
- `intent_pr.py` writes through the GitHub API (`gh api` git refs + contents, with
  gh's `{owner}/{repo}` placeholders) instead of `git push`: monitor.yml checks out
  with `persist-credentials: false`, and the fake `gh` can see every write. A stale
  `intent/*` branch with no open PR is deleted and recreated from main.
- `publish` takes `--from <dir>` (the drafted folder); it refuses links and any file
  other than `intents/<slug>.md`.
- `detect.py` opens the alert issue *before* the PR, so the file can link the alert
  and a PR failure still alerts (commented on the issue, exit 0). The issue links the
  PR in a comment, not in its body (contracts/cli.md updated). It now imports its
  siblings `gh_cli` and `intent_pr`; its own `run` and issue dedupe are gone.
- Monitor slugs carry the date (`restore-the-ci-pass-rate-on-main-YYYY-MM-DD`), so a
  later breach never collides with a merged intent; the branch stays per metric.
- Added `tests/acceptance/monitor_helpers.py` (shared fake-gh scenarios for AC-005…007).
- Needs the repo setting "Allow GitHub Actions to create and approve pull requests"
  (Settings → Actions → General). Without it `gh pr create` fails and the alert issue
  says so. Draft PRs also need a public repo or a paid plan for private ones. Not set
  by `bootstrap.py`; lane 5 should add both to SETUP.md (T051).
- After the verifier pass:
  - dedupe asks `gh api …/pulls?state=open&head={owner}:<branch>` and keeps only PRs
    whose head repo is the base repo, so a fork PR reusing `intent/…` is never
    commented on, linked, or handed to the 3σ prompt, however many there are;
  - the author's login never reaches the slug (re-slugged by `slug_for`, refused by
    `validate`) and is also matched when spelled with spaces, dots or underscores;
  - mentions are defused by turning `@` into a full-width `＠` instead of backticks
    (R8): stray backticks can't undo it and it never lengthens the text, so a full
    20,000-character body still fits;
  - before deleting a stale branch it checks again for an open PR, and monitor.yml
    has `concurrency: monitor`, so two runs never race (contracts/workflows.md);
  - odd gh output exits 1 with "unexpected gh output" (publish) or is reported on the
    alert issue (detect), never a traceback; the `Source:` line must match whole.
- `contracts/cli.md` and `contracts/workflows.md` were synced in this lane.
- Lane 3's publish job must check out the repo or set `GH_REPO`, since `gh api` fills
  `{owner}/{repo}` from one of them. It must also pass the issue body through
  `IntentSource.body` (`clip_body`), which `publish` does not do by itself.
- Known behaviour: if the maintainer closes a monitor intent PR unmerged while the
  breach goes on, the next daily run opens a new one (new dated slug).
- `defuse_mentions` also changes `@` in code and URLs (`＠pytest.fixture`,
  `medium.com/＠user`) inside drafted intents; accepted, since the file is reviewed.
- For T055 (live check): confirm gh fills `{owner}` inside the `pulls?head=` query,
  and that a full-width at sign does not notify anyone.
- Lane 3's workflow keeps its per-issue `concurrency` group (contracts/workflows.md),
  which covers relabel races the same way `concurrency: monitor` does here.
- When the stack joined lane 2 with the lane 0 fix above: `detect.py` passes
  `label=ALERT_LABEL` (`monitor`), so a stranger's open issue titled like the alert is
  ignored, and `bootstrap.py` creates the `monitor` label. Repos bootstrapped earlier
  need `scripts/bootstrap.sh` re-run, as for `drill`.
- After the stack's review: `scripts/setup_project.py --check` counts the bootstrap as
  done only when every `bootstrap.LABELS` label exists, so an older repo is told to
  re-run it (the first alert after upgrading opens a new labelled issue; the old
  unlabelled one is no longer reused). `detect.py` writes `alert_issue=<url>`, and
  `monitor.yml`'s 3σ prompt names that issue instead of finding one by title.
### Lane 3
- `issue_intent.py` gained a third subcommand, `collect` (contracts/cli.md): the
  draft job uploads every file `git status` reports (hidden and deleted ones too,
  `include-hidden-files: true`; links are refused), not just `intents/`, so a drafter that also
  writes `.github/…` or `README.md` reaches `publish`, which refuses it (AC-011).
  Uploading `intents/` alone would have hidden those files and would also have
  carried every existing intent, failing the one-file rule.
- `from-issue` reads the issue with `gh api repos/{owner}/{repo}/issues/<n>` and asks
  for the permission first, so a non-writer's label makes exactly one API call.
  Permission API errors or odd answers count as "no". Bot actors are refused.
- `fill` blockquotes the issue body, so issue text can never add a heading or a
  `Source:` line; a body of many short lines is cut to keep the file under 24,000.
- The `draft` job keeps `github_token: ${{ github.token }}` and no `id-token`; if
  claude-code-action fails for that reason, `continue-on-error` hands over to `fill`
  (R2). Which path ran is checked live in T055.
- Added `tests/acceptance/issue_helpers.py`: the chain from-issue → (drafter) → fill →
  collect → publish, run from outside against the fake `gh`.
- All the scripts run with `python3` (stdlib only), like the drill; `GH_REPO` is set
  wherever `gh` runs, as the Lane 2 notes require.
- After the verifier pass:
  - Claude's `Read` is scoped to the issue file, the write-intent skill and `intents/**`
    (it could otherwise read `/proc/self/environ` and paste the Claude token into a
    public artifact or PR); `--setting-sources user --strict-mcp-config` keeps the
    repo's PostToolUse hooks and MCP servers out of the sandbox; `GH_TOKEN` lives only
    on the `from-issue` step. contracts/workflows.md updated (it pinned a bare `Read`).
  - New `check` subcommand and step between Claude and `fill`: unless the whole change
    is one `intents/<slug>.md` that publish would accept, it resets the checkout, so
    `fill` runs. A bad or hijacked draft never blocks the PR or reaches the artifact.
  - `intent_pr.validate` (lane 2 file) refuses secret-shaped text (GitHub tokens,
    `sk-ant-…`, private keys), in both `check` and `publish`.
  - After the re-check: `from-issue` and `fill` replace secret-shaped text in the issue
    with `[redacted secret]`, so an issue quoting a leaked token still gets a PR; the
    guard pins Claude's whole tool list (no `WebFetch` or `Glob(//**)` can slip in).
  - The Claude step has `timeout-minutes: 5` (job 15), so a stuck run leaves time for
    the fill; `continue-on-error` does not cover a job timeout.
  - `collect` refuses links (upload-artifact follows them) and lists both paths of a
    rename; outputs refuse line breaks; an odd actor name is never echoed.
  - After the security review: a private key is redacted as a whole block (to its
    `-----END` line, or to the end if cut off), not just its BEGIN line; the PR title,
    commit message and slug are redacted too, so a token in an issue title never
    reaches `gh` or the `intents/` path.
- Known, by design: the issue text is read when the job runs, not when the label was
  added, so the author can edit it in between. The draft PR review is the real gate.
- Open for the maintainer (spec-policy Escalate): `fill` quotes the whole issue body,
  so other people's handles (defused), names or emails in it reach the repo. FR-017
  says "or other personal data"; AC-016 only covers the author's handle.
- To check live in T055: `--setting-sources` and `--strict-mcp-config` are honoured by
  the pinned claude-code-action, and the absolute `Read(//…)` rule lets Claude read
  the issue file.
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
- Also touched, outside the lane's file list: `data-model.md` (`window_end` is the
  most recent Friday, as lane 4 noted) and `quickstart.md` step 1 (bootstrap now
  creates `drill` and `monitor` too).
- SETUP.md step 3 adds the "Allow GitHub Actions to create and approve pull
  requests" setting the intent PRs need; bootstrap does not set it.
- GUIDE-MAP keeps a narrowed Part 7 Step 7 row in "Left as prompts" (lead time,
  change-failure rate, time to restore): the report has deploy counts only.
- LESSONS.md: nothing added. No incident happened; the reviews' lessons are in this
  plan's lane notes.

## Complexity Tracking

No violations. One note: issue-to-intent uses two jobs rather than one.
That is deliberate. The job that reads untrusted text holds no write token
(FR-011).
