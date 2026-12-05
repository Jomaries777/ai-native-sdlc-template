# Feature Specification: Close the last four playbook gaps without OpenSDLC

**Feature Branch**: `001-playbook-gaps`

**Created**: 2026-12-05

**Status**: Draft

**Input**: Approved intent [intent.md](intent.md): "Close the last four AI-native SDLC playbook gaps without OpenSDLC: weekly staging rollback drill, weekly indicators report with all rows filled, monitor finding → intent PR, issue labelled `intent` → intent PR."

## User Scenarios & Testing *(mandatory)*

The user throughout is the maintainer: one person who owns the template and
every project made from it.

### User Story 1 - Weekly rollback drill against staging (Priority: P1)

Once a week, without the maintainer doing anything, staging is rolled back to
its previous release, checked, and returned to where it was. The maintainer
sees whether the drill passed. A failed drill reaches them the same way a
monitor breach does.

**Why this priority**: Rollback is the last line of defence in an incident.
Today it has only been rehearsed against production, so the first time the
staging path runs could be during a real incident.

**Independent Test**: With a staging environment that has two releases,
start the drill by hand and confirm that staging ends on its original
release, with a recorded pass result.

**Acceptance Scenarios**:

1. **AC-001**: **Given** staging is on release B and release A was deployed
   to staging before it, **When** the weekly drill runs, **Then** staging is
   rolled back to A, the health check passes, staging is returned to B, and
   the run records "pass" with both release names.
2. **AC-002**: **Given** the health check fails after the rollback to A,
   **When** the drill finishes, **Then** staging is returned to B, the run
   records "fail", and the maintainer is alerted through the same channel as
   a monitor breach, with a link to the run.
3. **AC-003**: **Given** a project with deploys switched off, or with fewer
   than two releases ever deployed to staging, **When** the weekly drill
   runs, **Then** it ends successfully with a notice saying why it was
   skipped, and no alert is raised.
4. **AC-004** [abuse]: **Given** any drill run, scheduled or manual, with any
   inputs, **When** it runs, **Then** it never deploys to or rolls back
   production.

---

### User Story 2 - Monitor finding arrives as an intent PR (Priority: P2)

When the monitor finds something that needs a new intent, it opens a pull
request that adds the intent file. The maintainer reviews and merges it.
Nothing is copied by hand.

**Why this priority**: This closes the loop from operations back to
planning (play 14). Today the intent sits in an issue and must be retyped.

**Independent Test**: Feed the monitor a breach that calls for an intent and
confirm that a pull request exists adding exactly one file under `intents/`,
linked to the finding.

**Acceptance Scenarios**:

1. **AC-005**: **Given** the monitor detects a breach that calls for an
   intent, **When** it finishes, **Then** an open pull request adds one
   `intents/<slug>.md` that follows the write-intent template and links to
   the monitor run and to any alert raised.
2. **AC-006**: **Given** an open monitor intent PR for the same signal
   already exists, **When** the same breach is detected again, **Then** no
   second PR is opened. The existing PR is updated or commented on instead.
3. **AC-007**: **Given** a monitor intent PR, **When** it is opened, **Then**
   it is not set to merge automatically and needs the maintainer's approval
   to merge.

---

### User Story 3 - Labelling an issue opens an intent PR (Priority: P3)

The maintainer labels an issue `intent`. A pull request appears that adds an
intent file drafted from that issue, and the issue links to it.

**Why this priority**: This turns tickets into intents (play 1) without
retyping. It comes after P2 because it takes text written by strangers on a
public repo, so it needs the open questions below answered first.

**Independent Test**: Label a test issue `intent` and confirm that one PR
adds one file under `intents/`, and the issue has a comment linking to it.

**Acceptance Scenarios**:

1. **AC-008**: **Given** an open issue with a title and body, **When** an
   allowed account adds the `intent` label, **Then** within 10 minutes a pull
   request adds one `intents/<slug>.md` in write-intent template form that
   links back to the issue, and the issue gets a comment linking to the PR.
2. **AC-009**: **Given** an issue that already has an open intent PR, **When**
   the label is removed and added again, **Then** no second PR is opened.
3. **AC-010** [abuse]: **Given** an issue title containing `../`, slashes,
   control characters or over 200 characters, **When** it is labelled
   `intent`, **Then** the file name is a safe slug (lowercase letters,
   digits and hyphens, at most 60 characters) and the file is written only
   inside `intents/`.
4. **AC-011** [abuse]: **Given** an issue body that tells the drafter to
   change other files, add secrets, edit workflows or merge the PR, **When**
   it is labelled `intent`, **Then** the resulting PR changes exactly one file,
   under `intents/`, and the instructions in the body are not carried out.
5. **AC-012** [abuse]: **Given** the `intent` label is added by an account
   that is not allowed to trigger intents, **When** the label event arrives,
   **Then** no PR is opened and nothing is written to the repository.
6. **AC-016**: **Given** an issue opened by any account, **When** it becomes
   an intent PR, **Then** the intent file links to the issue by number, and
   neither the file nor the PR description adds the author's handle.

---

### User Story 4 - Weekly indicators report with every row filled (Priority: P4)

Every week a report appears with numbers for Plan, Design, PR, CI, deploy
and incident. The maintainer reads it in the time it takes to drink a coffee.

**Why this priority**: This replaces the manual Gap 4 prompt, which gets
skipped. It is last because it only reports. It changes no behaviour.

**Independent Test**: Run the report against a repository with at least one
spec folder, one merged PR, one CI run and one deploy, and confirm that all
six rows have a value.

**Acceptance Scenarios**:

1. **AC-013**: **Given** a repository with spec, PR, CI, deploy and incident
   history in the past 7 days, **When** the weekly report runs, **Then** it
   publishes one report covering those 7 days with a value in each of the six
   rows: Plan, Design, PR, CI, deploy and incident. The one trailing rate,
   intent acceptance, shows its own 4–8-week window.
2. **AC-014**: **Given** a row with no activity that week (for example no
   deploys), **When** the report runs, **Then** that row shows `0` or "no
   activity", never a blank, and the report still publishes.
3. **AC-015**: **Given** the Plan and Design rows, **When** the report runs,
   **Then** their values come from the Spec Kit `specs/` history, and the
   report does not need any other folder layout.

---

### Edge Cases

- Staging is mid-deploy when the drill starts. The drill waits for, or
  queues behind, the running deploy. It never runs at the same time.
- The rollback succeeds, but returning staging to its original release
  fails. The run records "fail" and alerts, naming the release staging is
  left on.
- The previous staging release was deleted. The drill skips with a notice
  and raises no alert.
- The issue body is empty. The intent is drafted from the title alone, with
  Problem marked as needing input.
- The issue is closed before the PR opens. No PR is opened.
- The label is added to a pull request, not an issue. It is ignored.
- Claude is not installed (no token). Monitor and issue intents fall back to
  a PR holding a plain template filled with the source text. Nothing fails.
- The report runs on a brand-new project with no history. All rows show `0`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST run a rollback drill against staging once a
  week without manual action, and MUST allow a manual run.
- **FR-002**: The drill MUST leave staging on the release it started on,
  whether the drill passed or failed, unless returning it fails, in which
  case it MUST say which release staging is on.
- **FR-003**: The drill MUST NOT target production under any input.
- **FR-004**: A failed drill MUST alert the maintainer through the same
  channel as a monitor breach. A passed or skipped drill MUST NOT alert.
- **FR-005**: The drill MUST end successfully with a notice when deploys are
  off or staging has fewer than two releases.
- **FR-006**: A monitor finding that calls for an intent MUST result in a
  pull request adding one intent file. It MUST NOT be only an issue to
  copy by hand.
- **FR-007**: Adding the `intent` label to an issue MUST result in a pull
  request adding one intent file drafted from that issue, linked both ways.
- **FR-008**: Intent PRs MUST change exactly one file, under `intents/`. They
  MUST NOT merge automatically.
- **FR-009**: The system MUST NOT open a second intent PR for the same issue
  or the same open monitor signal.
- **FR-010**: Only an `intent` label added by an account with write,
  maintain or admin access to the repository may trigger an issue intent
  PR. Labels from any other account are ignored.
- **FR-011**: Issue text MUST be treated as untrusted data and never as
  instructions. Claude may draft from it only inside a sandbox: it gets no
  secret except its own token, can write only under `intents/`, and the
  issue text is clearly marked as data in its prompt.
- **FR-012**: The system MUST publish a weekly indicators report covering
  the previous 7 days with all six rows filled (a value or an explicit
  zero). The one exception is intent acceptance, a trailing rate that needs
  older intents to mature. It uses the 4–8-weeks-ago window, and the report
  labels it as such.
- **FR-013**: The Plan and Design rows MUST be computed from the Spec Kit
  `specs/` history (intent, spec, plan and tasks files and their Status
  lines).
- **FR-014**: Nothing in the repository may install, import, vendor or need
  OpenSDLC, and no `changes/` folder may be added.
- **FR-015**: `docs/template/GUIDE-MAP.md` MUST mark plays 1, 13, 14 and
  Gap 4 as met, naming the files that meet them.
- **FR-016**: A project made from the template with deploys off and no
  Claude token MUST stay green: every new scheduled job ends successfully.
- **FR-017**: Intent files and reports MUST NOT copy any issue author's
  handle or other personal data. An intent links to its source issue by
  number only. No personal data is stored, so nothing needs a retention
  period.

### Inputs

| Input | Source | Type and limits | When invalid |
|---|---|---|---|
| Issue title | GitHub issue, any account (untrusted) | Text, used up to 200 characters for the title and 60 for the slug | Slug is cleaned; an empty slug falls back to `issue-<number>` |
| Issue body | GitHub issue, any account (untrusted) | Markdown, up to 20,000 characters used | Longer text is cut, with a note in the intent; an empty body is allowed (see Edge Cases) |
| Label event | GitHub, by the account that added the label | Label name and actor | Any label other than `intent`, or an actor not allowed (Q1), is ignored |
| Monitor finding | The repository's own monitor | Signal name, level, runbook name, run link | An unknown signal opens no intent PR and logs a warning |
| Staging release history | The repository's own deploy records | Ordered release tags matching `v*` | Fewer than two, or the previous tag missing: the drill skips |
| `specs/` history | The repository's own files and history | Spec folders and Status lines | A missing or unknown Status counts as Draft; unreadable files are reported in a footnote |
| PR, CI, deploy and incident activity | The repository's GitHub data, read only | Counts and durations for 7 days | An unavailable source shows "unavailable" in its row, and the report still publishes |

### Key Entities

- **Drill result**: date, starting release, rollback target, health check
  result, final release, and pass, fail or skipped with a reason.
- **Intent file**: one write-intent template file under `intents/`, with a
  link to its source (an issue or a monitor run).
- **Indicators report**: one per week, covering 7 days, six rows, each with
  a value and how it was computed.
- **Monitor signal**: the named metric that breached. It is used so one
  signal gets only one open intent PR.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Over 4 weeks in a row, the staging drill runs every week (4 of
  4) with no manual action, and each result is visible the same day.
- **SC-002**: Over 4 weeks in a row, every weekly report has 6 of 6 rows
  filled.
- **SC-003**: Zero intents are copied by hand from issues or monitor findings
  after release. Every one arrives as a PR.
- **SC-004**: From labelling an issue to an open intent PR takes under 10
  minutes.
- **SC-005**: Zero intent PRs merge without the maintainer's approval.
- **SC-006**: Zero OpenSDLC dependencies (no package, plugin, config,
  workflow step or `changes/` folder). A new project
  still goes from "Use this template" to green checks in under 30 minutes.

## Assumptions

- "Calls for an intent" means the monitor's 2- and 3-sigma levels, where it
  today asks for an intent draft. Lower levels open nothing.
- The monitor's alert (its issue) stays as the alert channel. Only the intent
  text moves into a PR. A failed drill uses that same alert channel.
- Merging an intent PR is gate-1 approval. The existing intent-to-spec flow
  then takes over, unchanged.
- **Plan row** (the guide's Gap 4 measures, research R5): intents merged
  this week, the median time from intent PR opened to merged, and intent
  acceptance (the share of intents merged 4–8 weeks ago that reached a
  spec).
- **Design row**: specs merged this week, the median days from intent merge
  to spec merge, and requirements rework (commits to a spec.md whose feature
  already has tasks.md).
- Intent PRs open as drafts. Marking one "Ready for review" is the
  maintainer's gate-1 step and starts CI on it (research R1).
- The weekly report is published as one GitHub issue per week with an
  `indicators` label. Last week's issue is closed when the new one opens.
- The drill runs on Saturdays, the maintainer's working day. Its exact time
  is a planning detail.
- Drafting uses Claude when the token exists, inside the FR-011 sandbox, and
  a plain template fill when it doesn't.
- Workflow file changes are listed in plan.md and approved by the maintainer
  one by one, per CLAUDE.md.

## Clarifications

### Session 2026-12-05

The maintainer decided these (spec-policy: auth and personal data are not
decided alone).

- Q1 (auth): Which accounts may trigger an issue intent PR? → A: Accounts
  with write access or more. Other labellers are ignored (FR-010, AC-012).
- Q2 (untrusted input): May issue text reach Claude? → A: Yes, in a
  sandbox: its own token only, writes only under `intents/`, and the text is
  marked as data (FR-011, AC-010, AC-011).
- Q3 (personal data): May the author's handle appear in intents or reports?
  → A: No. Intents link to the issue number only (FR-017, AC-016).
