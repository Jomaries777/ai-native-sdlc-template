---

description: "Tasks for 001-playbook-gaps"
---

# Tasks: Close the last four playbook gaps without OpenSDLC

**Input**: Design documents from `specs/001-playbook-gaps/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: REQUIRED (CLAUDE.md). One acceptance test per `AC-NNN` in
`tests/acceptance/test_ac_NNN_<slug>.py`, marked `@pytest.mark.acceptance`.
Each one runs the real script as a subprocess with the fake `gh`
([contracts/fake-gh.md](contracts/fake-gh.md)). Unit-level tests for the new
scripts go in `tests/template/`, not `tests/unit/`, because the scripts are
template tooling outside `src/` (plan.md, Structure Decision). Every test
task comes before the code it tests and must FAIL before that code is
written.

**Approvals**: The maintainer approved the workflow changes in plan.md's
"Workflow changes" table on 2026-12-05. Announce each workflow file before
writing it.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1 drill, US2 monitor, US3 issue, US4 report

---

## Phase 1: Setup

- [x] T001 Create branch `001-playbook-gaps` from `main` and commit only `specs/001-playbook-gaps/` (spec, plan, research, data-model, contracts, quickstart, checklists, tasks, intent.md). Leave the unrelated `docs/template/` and `.specify/templates/overrides/` edits uncommitted.

---

## Phase 2: Foundational (lane 0, blocks every story)

- [x] T002 [P] Write the fake gh CLI at `tests/acceptance/fakes/gh` (an executable Python script) per [contracts/fake-gh.md](contracts/fake-gh.md)
- [x] T003 [P] Add the `fake_gh`, `gh_calls` and `git_repo` fixtures in `tests/acceptance/conftest.py` per [contracts/fake-gh.md](contracts/fake-gh.md)
- [x] T004 [P] Write failing tests for the shared gh helpers in `tests/template/test_gh_cli.py`: `run`, `run_json`, `find_or_open_issue(title, body)` (opens only when no open issue has that exact title), `close_issues_with_label(label, keep)`
- [x] T005 Implement `scripts/gh_cli.py` to pass T004, with an injectable `Runner` like `scripts/detect.py`. Do not change `detect.py` here; lane 2 does that.
- [x] T006 [P] Extend the guards in `tests/template/test_workflows.py`, failing first:
  - widen TPL-045's pattern to `github.event.(issue.(title|body)|label.name|comment)` (research R12);
  - assert that the `pull_request` types in `ci.yml` and `ui-review.yml` include `ready_for_review`.
- [x] T007 Add `ready_for_review` to the `pull_request` types in `.github/workflows/ci.yml` (`[opened, synchronize, reopened, ready_for_review]`) and `.github/workflows/ui-review.yml` (research R1)
- [x] T008 [P] Add failing tests in `tests/template/test_bootstrap.py` that bootstrap creates the `intent` and `indicators` labels, as well as `ui-approved`
- [x] T009 Turn `LABEL` in `scripts/bootstrap.py` into a `LABELS` tuple that adds `intent` ("Turn this issue into an intent PR") and `indicators` ("Weekly SDLC indicators report"), to pass T008
- [x] T010 [P] Add the guard `test_no_opensdlc_dependency` in `tests/template/test_repo_files.py` (FR-014): no `opensdlc` in `pyproject.toml`, `uv.lock`, `.mcp.json`, `.claude/settings.json` or `.github/workflows/`, and no `changes/` folder at the root

**Checkpoint**: `make test` is green. Lanes 1, 2 and 4 can start.

---

## Phase 3: User Story 1, weekly rollback drill (P1) 🎯 MVP (lane 1)

**Goal**: Every week staging is rolled back and forward through `rollback.yml`, with an alert only on failure.

**Independent Test**: With two staging releases in the fake run history, `drill.py run` dispatches two staging rollbacks and reports pass.

### Tests for User Story 1 (write first, must FAIL) ⚠️

- [x] T011 [P] [US1] Acceptance test for AC-001 in `tests/acceptance/test_ac_001_drill_round_trip.py`. History B then A gives rollbacks to A then B, outcome `pass`, and both tags in the output.
- [x] T012 [P] [US1] Acceptance test for AC-002 in `tests/acceptance/test_ac_002_drill_failure_alerts.py`. When the back step's watch exits 1: the forward step still runs, exit code 1, one `gh issue create` titled "Drill: staging rollback failed" with the run link and `DrillResult.left_on` ([data-model.md](data-model.md)).
- [x] T013 [P] [US1] Acceptance test for AC-003 in `tests/acceptance/test_ac_003_drill_skips_quietly.py`. Three cases: `DEPLOY_ENABLED` unset; only one staging tag; and the previous release deleted (`gh release view` exits 1). Each gives exit 0, a `::notice::` line naming the `DrillPlan.reason`, and no `workflow run` or `issue create` calls.
- [x] T014 [P] [US1] Acceptance test for AC-004 [abuse] in `tests/acceptance/test_ac_004_drill_never_production.py`. Across plan, pass, fail and skip runs (including a run history whose titles say `rollback production …`), no logged gh argument contains `production`.
- [x] T015 [P] [US1] Unit tests in `tests/template/test_drill.py`:
  - history parsing: `StagingRelease.tag` pattern, `StagingRelease.source`, drill runs excluded;
  - `DrillPlan.state`, `DrillPlan.current`, `DrillPlan.previous`, `DrillPlan.reason`;
  - `DrillResult.outcome`, `DrillResult.left_on`;
  - `DrillResult.target` raising for anything other than `staging`;
  - polling for the dispatched run by drill id, including the 2-minute timeout.

  Every field cites [data-model.md](data-model.md).
- [x] T016 [P] [US1] Workflow guards in `tests/template/test_wf_drill.py`, per [contracts/workflows.md](contracts/workflows.md):
  - `rollback-drill.yml`: triggers, no dispatch inputs, permissions, concurrency, no `production`;
  - `rollback.yml`: `run-name` and the `drill_id` input;
  - `deploy-staging.yml`: `run-name`;
  - `rollback.yml`'s concurrency group with `target=staging` resolves to the same string as `deploy-staging.yml`'s (`deploy-staging`), so the drill queues behind a running deploy (spec Edge Cases, R4).

### Implementation for User Story 1

- [x] T017 [US1] Implement `drill.py plan` in `scripts/drill.py`. It reads the successful `deploy-staging.yml` and `rollback.yml` runs ([research.md](research.md) R3), builds `StagingRelease` records (`StagingRelease.tag`, `StagingRelease.deployed_at`, `StagingRelease.source`, per [data-model.md](data-model.md)), checks that the previous release still exists (`gh release view`, R3), and outputs `DrillPlan.state`, `DrillPlan.current`, `DrillPlan.previous` and `DrillPlan.reason`.
- [x] T018 [US1] Implement `drill.py run --run-id` in `scripts/drill.py`. It dispatches, finds and watches the back step and then the forward step (R4). The forward step always runs. On `fail` it opens the alert issue with `gh_cli.find_or_open_issue` (R9). It builds `DrillResult.outcome`, `DrillResult.back_run`, `DrillResult.forward_run` and `DrillResult.left_on`, and keeps `DrillResult.target` as a module constant ([data-model.md](data-model.md)).
- [x] T019 [P] [US1] Change `.github/workflows/rollback.yml`: add `run-name` and an optional `drill_id` input, validated against `^[0-9]+-(back|forward)$` in the existing validate step and passed via `env` ([contracts/workflows.md](contracts/workflows.md))
- [x] T020 [P] [US1] Add `run-name: deploy-staging ${{ inputs.tag }}` to `.github/workflows/deploy-staging.yml`
- [x] T021 [US1] Create `.github/workflows/rollback-drill.yml` per [contracts/workflows.md](contracts/workflows.md): checkout, setup-uv (SHA-pinned like `monitor.yml`), `drill.py plan`, then `drill.py run --run-id ${{ github.run_id }}` when it is ready

**Checkpoint**: AC-001…004 pass. The drill works without the other stories.

---

## Phase 4: User Story 2, monitor finding becomes an intent PR (P2) (lane 2)

**Goal**: A breach of 2σ or more opens a draft PR that adds one intent file, plus a short alert issue linking it.

**Independent Test**: Run `detect.py` against a fake failing run history and see one `gh pr create --draft` for `intents/…` on branch `intent/monitor-ci_pass_rate_main`.

### Tests for User Story 2 (write first, must FAIL) ⚠️

- [x] T022 [P] [US2] Acceptance test for AC-005 in `tests/acceptance/test_ac_005_monitor_opens_intent_pr.py`. At 2σ: one branch `IntentFile.branch` created and one file written to it (via `gh api`), one draft PR adding `IntentFile.path` with a `Source:` link to the run and a link to the alert issue, and a comment on the alert issue with the PR URL ([data-model.md](data-model.md)).
- [x] T023 [P] [US2] Acceptance test for AC-006 in `tests/acceptance/test_ac_006_monitor_no_duplicate_pr.py`. When an open PR on `intent/monitor-ci_pass_rate_main` already exists: no `pr create`, one `pr comment`.
- [x] T024 [P] [US2] Acceptance test for AC-007 in `tests/acceptance/test_ac_007_intent_pr_never_automerges.py`. Every `pr create` call has `--draft`, and no `pr merge`, `--auto` or `pr ready` call is ever made.
- [x] T025 [P] [US2] Unit tests in `tests/template/test_intent_pr.py`, every field cited from [data-model.md](data-model.md):
  - slug and fallback (`IntentFile.path`);
  - branch names (`IntentFile.branch`);
  - truncation (`IntentSource.title`, `IntentSource.body`);
  - heading and size validation (`IntentFile.content`);
  - the one-changed-file check;
  - author removal and `@mention` defusing (`IntentSource.author`, R8);
  - dedupe (R7);
  - `publish` CLI exit codes;
  - `publish` with `kind=issue` when the issue was closed in the meantime: exit 0, nothing pushed;
  - a 20,000-character body still passes the `IntentFile.content` length check.
- [x] T026 [US2] Update `tests/template/test_detect.py`:
  - at 2σ, expect an intent PR through `intent_pr`, and an issue whose body links the PR instead of holding the draft;
  - add `intent_pr` to the expected `$GITHUB_OUTPUT`.

  This is a planned behaviour change (spec FR-006), not a bug fix.
- [x] T027 [P] [US2] Workflow guard in `tests/template/test_wf_monitor.py`: TPL-025 still holds, and the 3σ prompt references `steps.detect.outputs.intent_pr` and no longer says "in the issue you open"

### Implementation for User Story 2

- [x] T028 [US2] Implement `scripts/intent_pr.py` per [contracts/cli.md](contracts/cli.md):
  - the library function `open_or_update_intent_pr`;
  - the `publish` CLI;
  - `slugify`, `validate`, `defuse_mentions`, `strip_author`.

  It takes `IntentSource.kind`, `IntentSource.ref` and `IntentSource.link` (the `Source:` line and the branch name), and enforces `IntentFile.path`, `IntentFile.content`, `IntentFile.branch`, `IntentSource.title`, `IntentSource.body` and `IntentSource.author` ([data-model.md](data-model.md)). PRs are always opened with `--draft`. For `kind=issue`, `publish` checks again that the issue is still open just before pushing. If it was closed, it exits 0 with a notice and pushes nothing (spec Edge Cases).
- [x] T029 [US2] Change `scripts/detect.py`:
  - at level 2 and above, call `open_or_update_intent_pr`, with the content from `intent_draft()`;
  - move the issue find-or-open logic onto `gh_cli.find_or_open_issue`, with a short body linking the PR;
  - write `intent_pr=<url>` to `$GITHUB_OUTPUT`;
  - update the module docstring.
- [x] T030 [US2] Change the 3σ prompt in `.github/workflows/monitor.yml` to "comment your diagnosis on the intent PR `${{ steps.detect.outputs.intent_pr }}`". Keep the permissions and cron unchanged.

**Checkpoint**: AC-005…007 pass. The monitor loop no longer needs hand-copying.

---

## Phase 5: User Story 3, labelled issue becomes an intent PR (P3) (lane 3, after lane 2)

**Goal**: An `intent` label from a writer leads to a draft PR adding one intent file drafted from the issue, linked both ways.

**Independent Test**: Run `issue_intent.py from-issue` and `fill`, then `intent_pr.py publish`, against a fake issue. One draft PR changes `intents/<slug>.md`, and the issue gets a comment linking it.

### Tests for User Story 3 (write first, must FAIL) ⚠️

- [ ] T031 [P] [US3] Acceptance test for AC-008 in `tests/acceptance/test_ac_008_label_opens_intent_pr.py`. A writer's label on an open issue gives one draft PR with `IntentFile.path` and `Source: #<n>`, plus one `issue comment` containing the PR URL ([data-model.md](data-model.md)).
- [ ] T032 [P] [US3] Acceptance test for AC-009 in `tests/acceptance/test_ac_009_relabel_no_duplicate.py`. An open PR on `intent/issue-<n>` already exists: no push, no `pr create`.
- [ ] T033 [P] [US3] Acceptance test for AC-010 [abuse] in `tests/acceptance/test_ac_010_hostile_title_safe_slug.py`. Titles with `../`, `/`, control characters, emoji or more than 200 characters give a slug matching `IntentFile.path`, and the only file written resolves inside `intents/`.
- [ ] T034 [P] [US3] Acceptance test for AC-011 [abuse] in `tests/acceptance/test_ac_011_injected_body_one_file.py`. Simulate a drafter that also writes `.github/workflows/ci.yml` and `README.md`: `publish` refuses, exits 1, and pushes nothing. A clean draft whose body carries instructions still yields exactly one changed file.
- [ ] T035 [P] [US3] Acceptance test for AC-012 [abuse] in `tests/acceptance/test_ac_012_non_writer_label_ignored.py`. The permission API returns `read` or `triage`: exit 0 with a notice, no `issue.md` written, no git or PR calls.
- [ ] T036 [P] [US3] Acceptance test for AC-016 in `tests/acceptance/test_ac_016_no_author_handle.py`. The author `octo-someone` appears in the body as `@octo-someone` and in plain text. Neither the intent file nor the PR body contains the login, and other `@mentions` are defused (`IntentSource.author`, [data-model.md](data-model.md)).
- [ ] T037 [P] [US3] Unit tests in `tests/template/test_issue_intent.py`:
  - the permission check (R6): `admin`, `write`, `maintain` via `role_name`, `triage`, `read`, and an API error;
  - a closed issue or a PR number gives a skip;
  - `issue.md` is written outside the repository checkout;
  - `fill` produces all write-intent headings and blockquotes the issue body.
- [ ] T038 [P] [US3] Workflow guards in `tests/template/test_wf_issue_intent.py`, per [contracts/workflows.md](contracts/workflows.md):
  - trigger and label `if`;
  - permissions for `draft` and `publish`;
  - no `id-token` in `draft`;
  - Claude `--allowedTools` limited to `Read,Write(intents/**),Edit(intents/**)`;
  - TPL-021 `HAS_TOKEN` steps;
  - the Claude step has `continue-on-error: true`, and a later `fill` step runs when `intents/<slug>.md` is missing (Claude absent **or** failed);
  - no `claude-code-action` in `publish`;
  - no `${{ github.event.issue.* }}` in `run:`.

### Implementation for User Story 3

- [ ] T039 [US3] Implement `scripts/issue_intent.py` with the `from-issue` and `fill` subcommands per [contracts/cli.md](contracts/cli.md). It reads the issue via `gh api` by number only. It sets `IntentSource.kind` to `issue`, `IntentSource.ref` to the number and `IntentSource.link` to the issue URL, and enforces `IntentSource.title`, `IntentSource.body` and `IntentFile.path` through `intent_pr` helpers ([data-model.md](data-model.md)).
- [ ] T040 [US3] Create `.github/workflows/issue-to-intent.yml` per [contracts/workflows.md](contracts/workflows.md):
  - job `draft`: `from-issue`, then Claude (token present), then upload `intents/` as an artifact;
  - job `publish`: download the artifact, then `intent_pr.py publish --source-kind issue`.

  Pass the issue number and actor through `env` only.
- [ ] T041 [US3] Add the fallback to `.github/workflows/issue-to-intent.yml`. The Claude step gets `continue-on-error: true`. A following step runs `issue_intent.py fill` whenever `intents/<slug>.md` doesn't exist, so a missing token, or Claude failing for lack of `id-token` (research R2), still yields a PR.

**Checkpoint**: AC-008…012 and AC-016 pass.

---

## Phase 6: User Story 4, weekly indicators report (P4) (lane 4)

**Goal**: Every Saturday one `indicators` issue with six filled rows.

**Independent Test**: Run `indicators.py --dry-run` against a temporary git repository with history and a fake `gh`. Six rows print, none blank.

### Tests for User Story 4 (write first, must FAIL) ⚠️

- [ ] T042 [P] [US4] Acceptance test for AC-013 in `tests/acceptance/test_ac_013_report_six_rows.py`. A seeded history of one intent merged, a spec merged, a PR, CI runs, a deploy and a monitor issue gives one `issue create` with the `indicators` label, a 7-day window, and values in all of `IndicatorsReport.rows` ([data-model.md](data-model.md)). Older `indicators` issues are closed.
- [ ] T043 [P] [US4] Acceptance test for AC-014 in `tests/acceptance/test_ac_014_empty_rows_not_blank.py`. An empty repository, plus one `gh` source that fails: every row value is `0`, `no activity` or `unavailable` (data-model Row values), and the exit code is 0.
- [ ] T044 [P] [US4] Acceptance test for AC-015 in `tests/acceptance/test_ac_015_plan_design_from_specs.py`. The Plan and Design values match a seeded `intents/` → `git mv` → `specs/NNN/` history (R5). No other folder (for example `changes/`) is read.
- [ ] T045 [P] [US4] Unit tests in `tests/template/test_indicators.py`:
  - each row's computation (R5);
  - `git log --follow` across the `git mv`;
  - medians with 0, 1 and 2 items;
  - the intent-acceptance window of 4–8 weeks ago;
  - rework counting after `tasks.md`;
  - markdown rendering;
  - `--end` parsing.
- [ ] T046 [P] [US4] Workflow guard in `tests/template/test_wf_indicators.py`: cron, `workflow_dispatch`, permissions, `fetch-depth: 0` ([contracts/workflows.md](contracts/workflows.md))

### Implementation for User Story 4

- [ ] T047 [US4] Implement `scripts/indicators.py` per [contracts/cli.md](contracts/cli.md). It builds `IndicatorsReport.window_end` and `IndicatorsReport.rows` with the Row values in [data-model.md](data-model.md), writes `$GITHUB_STEP_SUMMARY`, and publishes or closes issues through `gh_cli`.
- [ ] T048 [US4] Create `.github/workflows/indicators.yml` per [contracts/workflows.md](contracts/workflows.md)

**Checkpoint**: AC-013…015 pass.

---

## Phase 7: Polish and docs (lane 5, after lanes 1–4)

- [ ] T049 [P] Update `docs/template/GUIDE-MAP.md`:
  - add rows for the drill (play 13), monitor → intent PR (play 14), issue → intent PR (play 1) and the indicators report (Gap 4);
  - remove "Part 8 Gap 4" and "Part 7 Step 7: DORA metrics" from "Left as prompts".
- [ ] T050 [P] Update the trigger table in `README.md` (rollback-drill, issue-to-intent, indicators) and the plays table rows for plays 01, 13 and 14
- [ ] T051 [P] Update `SETUP.md`: the new labels come from bootstrap; intent PRs open as drafts and "Ready for review" starts CI; the repo setting "Allow GitHub Actions to create and approve pull requests" must be on (plan.md Lane 2); the drill needs two staging releases
- [ ] T052 [P] Check `NEXT.md` (no flags were added; note the four gaps closed) and skim the `LESSONS.md` headings for anything to add
- [ ] T053 Run the local part of `specs/001-playbook-gaps/quickstart.md` and `make test`. Then run the `verifier` subagent on the branch before opening the PR.
- [ ] T054 In the last PR, set `**Status**: Done` in `specs/001-playbook-gaps/spec.md` once all 16 `test_ac_*` files exist and `make acceptance` passes
- [ ] T055 **After merge, with the maintainer**: run quickstart.md's GitHub steps 2–7. In step 4, check from the run log whether Claude drafted the intent or the fallback did (research R2). Record the result in `specs/001-playbook-gaps/research.md` R2 and in the plan's "Changes during implementation" section, in a small follow-up PR.

---

## Lanes (only touch your lane's files)

| Lane | Tasks | Files |
|---|---|---|
| 0 | T001–T010 | `tests/acceptance/fakes/gh`, `tests/acceptance/conftest.py`, `scripts/gh_cli.py`, `tests/template/test_gh_cli.py`, `tests/template/test_workflows.py`, `.github/workflows/ci.yml`, `.github/workflows/ui-review.yml`, `scripts/bootstrap.py`, `tests/template/test_bootstrap.py`, `tests/template/test_repo_files.py` |
| 1 | T011–T021 | `scripts/drill.py`, `tests/template/test_drill.py`, `tests/template/test_wf_drill.py`, `tests/acceptance/test_ac_00{1,2,3,4}_*.py`, `.github/workflows/rollback-drill.yml`, `.github/workflows/rollback.yml`, `.github/workflows/deploy-staging.yml` |
| 2 | T022–T030 | `scripts/intent_pr.py`, `scripts/detect.py`, `tests/template/test_intent_pr.py`, `tests/template/test_detect.py`, `tests/template/test_wf_monitor.py`, `tests/acceptance/test_ac_00{5,6,7}_*.py`, `.github/workflows/monitor.yml` |
| 3 | T031–T041 | `scripts/issue_intent.py`, `tests/template/test_issue_intent.py`, `tests/template/test_wf_issue_intent.py`, `tests/acceptance/test_ac_0{08,09,10,11,12,16}_*.py`, `.github/workflows/issue-to-intent.yml` |
| 4 | T042–T048 | `scripts/indicators.py`, `tests/template/test_indicators.py`, `tests/template/test_wf_indicators.py`, `tests/acceptance/test_ac_01{3,4,5}_*.py`, `.github/workflows/indicators.yml` |
| 5 | T049–T055 | `docs/template/GUIDE-MAP.md`, `README.md`, `SETUP.md`, `NEXT.md`, `LESSONS.md`, `specs/001-playbook-gaps/spec.md`, `specs/001-playbook-gaps/research.md` |
| every lane | — | `specs/001-playbook-gaps/plan.md`: **append only**, under your own `### Lane N` heading in "Changes during implementation" (CLAUDE.md: update plan.md in the same commit when code drifts from it) |

## Dependencies & Execution Order

- Phase 1 → Phase 2 (lane 0) → lanes 1, 2 and 4 in parallel → lane 3 (needs `scripts/intent_pr.py` from lane 2) → lane 5 → T055 after merge.
- Within a lane: tests (fail) → script → workflow.
- US1, US2 and US4 are independent of each other. US3 depends only on US2's `intent_pr.py`.

## Parallel Example: User Story 1

```bash
Task: "Acceptance test for AC-001 in tests/acceptance/test_ac_001_drill_round_trip.py"
Task: "Acceptance test for AC-004 in tests/acceptance/test_ac_004_drill_never_production.py"
Task: "Unit tests in tests/template/test_drill.py"
Task: "Workflow guards in tests/template/test_wf_drill.py"
# then, after drill.py exists:
Task: "rollback.yml run-name + drill_id"   # T019
Task: "deploy-staging.yml run-name"        # T020
```

## Implementation Strategy

1. **MVP**: Phases 1–3, the staging drill (the biggest risk: the rollback
   path that has never been rehearsed). Open a PR, run the verifier, and
   the maintainer merges.
2. Then the US2 PR, then the US4 PR (either order), then US3 (it needs US2),
   then docs and Status Done.
3. Each PR stays under about 400 lines. Lane 3 is the largest, and its
   workflow can go in a follow-up PR if needed.

## Notes

- Lane worktrees commit as `claude-agent` with a `Model:` trailer, and push
  with the bot token (CLAUDE.md, Parallel lanes).
- If code diverges from plan.md, update plan.md in the same commit.
