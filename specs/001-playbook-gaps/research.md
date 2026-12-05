# Research: 001-playbook-gaps

Each entry: Decision, Rationale, Alternatives considered.

## R1. CI on PRs opened by a workflow

- **Decision**: Intent PRs are opened as **drafts** using `GITHUB_TOKEN`.
  `ci.yml` and `ui-review.yml` add the `ready_for_review` type to their
  `pull_request` trigger. The maintainer clicks "Ready for review", which is
  a human event, so the required checks (`lint`, `unit`, `acceptance`,
  `security`, `ui-review`) run.
- **Rationale**: GitHub doesn't start workflows for events caused by
  `GITHUB_TOKEN`. A bot PR would otherwise sit with required checks that
  never report, and the `main` ruleset would block it. The draft-then-ready
  step is also the gate-1 review the spec wants (AC-007: no auto-merge).
- **Alternatives**: a GitHub App private key as a secret (the agent Apps
  are local-only today, so this adds a secret to manage); a PAT (long-lived,
  tied to a person); `workflow_dispatch` of CI on the branch (`ui-review`
  needs PR context, and `ci.yml` has no dispatch trigger); asking the
  maintainer to close and reopen (clumsy, easy to forget).

## R2. Sandbox for drafting from untrusted issue text (Q2)

- **Decision**: Two jobs.
  - `draft` has `permissions: contents: read, issues: read`. It writes the
    issue text to `$RUNNER_TEMP/issue.md` via `gh api` (never via
    `${{ github.event.issue.* }}`). When the Claude token exists, it runs
    `claude-code-action` with `--allowedTools "Read,Write(intents/**),Edit(intents/**)"`
    and no Bash. Its prompt says the file is data, not instructions.
    Otherwise it runs `intent_pr.py fill`. It uploads `intents/` as an
    artifact.
  - `publish` (no AI) downloads the artifact and runs `intent_pr.py publish`,
    which enforces the one-file rule. Only then does it push and open the PR.
- **Rationale**: Even a fully hijacked drafter can't write to the repo,
  read secrets or touch workflows. The worst it can do is produce one bad
  intent file, and that is reviewed in a draft PR. AC-011 is enforced by
  code, not by trusting the prompt.
- **To verify in implementation**: how to keep `claude-code-action` from
  exchanging OIDC for a Claude-App write token. The likely answer is passing
  `github_token: ${{ github.token }}` with no `id-token: write` in the job.
  If the action insists on a write token, the `draft` job stays read-only
  anyway, because the token it gets back is the job's. If the action fails
  outright without `id-token`, the Claude step is `continue-on-error`, and
  the plain `fill` step produces the file instead. The feature works either
  way. Which path ran is checked on a real run after merge (tasks T055).
- **Alternatives**: one job with Claude holding write (rejected, FR-011);
  no AI at all (rejected by Q2, but kept as the no-token fallback).

## R3. Knowing staging's current and previous release

- **Decision**: Add `run-name` to `deploy-staging.yml`
  (`deploy-staging <tag>`) and `rollback.yml`
  (`rollback <target> <tag> [drill <id>]`). `drill.py` reads successful
  runs of both workflows (`gh run list --json displayTitle,createdAt,conclusion`).
  It keeps the staging ones, ignores its own drill runs, and takes the newest
  tag as current (B) and the newest *different* earlier tag as previous (A).
  Each title's tag is re-checked against `^v\d+\.\d+\.\d+(-rc\d+)?$`.
  Before reporting `ready`, it runs `gh release view <A> --json tagName`.
  If that fails (the release was deleted), the plan is `skipped` with reason
  `previous release missing`, because `rollback.yml` downloads the release
  assets and would fail.
- **Rationale**: This needs no new storage. Run names are visible in the
  Actions UI, so the maintainer can check by eye. GitHub's Deployments API
  records the branch rather than the tag for `workflow_dispatch` jobs.
- **Alternatives**: the Deployments API (has no tag); a state file
  committed to the repo (needs a push to main); `gh release list` (lists
  releases, not what staging runs).

## R4. Running the rollback and waiting for it

- **Decision**: `drill.py run` dispatches
  `gh workflow run rollback.yml -f target=staging -f tag=<A> -f drill_id=<run_id>-<attempt>-back`
  (the attempt number keeps a re-run from matching the earlier attempt's runs).
  It polls `gh run list --workflow rollback.yml --json databaseId,displayTitle`
  (every 10 s, up to 2 min) for the run titled exactly `rollback staging <tag> drill <id>`, then
  waits with `gh run watch <id> --exit-status`. It does the same for `<B>`
  with `-forward`. The forward step always runs, even after a failed back
  step. `target` is a constant in the script, never an argument.
- **Rationale**: This reuses the exact rollback path production would use.
  The shared concurrency group (`deploy-staging`) queues the drill behind
  any running staging deploy, which covers that edge case. "Wired to your
  `rollback.yml`" is literal.
- **Limit**: GitHub keeps only one *pending* run per concurrency group. If a
  drill step is waiting and someone starts another staging deploy, GitHub
  cancels the waiting drill step. The drill then sees `cancelled`, records
  `fail` and alerts. That is acceptable, since it's rare and visible. A
  guard test pins both workflows to the same group string so the queueing
  can't drift apart unnoticed.
- **Alternatives**: `workflow_call` (rollback.yml's workflow-level
  concurrency and environment interplay is murkier, and a choice input
  becomes a string); deploying directly from the drill (would not rehearse
  `rollback.yml`).

## R5. Plan and Design measures

- **Decision**: Use the guide's own Gap 4 measures (guide Part 8, Gap 4).
  - **Plan**:
    - intents merged this week;
    - median hours from intent PR opened to merged ("time to committed
      intent");
    - intent acceptance: the share of intents merged 4–8 weeks ago that
      reached a `specs/*/spec.md`.
  - **Design**:
    - specs merged this week;
    - median days from intent merge to spec merge ("intent-to-spec time");
    - requirements rework: commits this week to a `spec.md` whose feature
      already has `tasks.md`.
- **Rationale**: These are the measures the template's guide already
  promises. "Spec merged" and "intent merged" come from
  `git log --follow --diff-filter=A` (an intent's history follows its
  `git mv` into `specs/NNN/intent.md`). PR open times come from
  `gh pr list --search "is:merged"`. Using `tasks.md` existing as the start
  of implementation keeps this inside `specs/` history (FR-013), where the
  guide's version needed a link from `src/` commits to a feature.
- **Spec update**: spec.md's Plan and Design assumptions are replaced
  with these in the same commit as this plan.
- **Alternatives**: the spec's first defaults (Status-line timings).
  Rejected because Status lines are optional steps (Approved and Building
  are optional) and would leave gaps.

## R6. Who may trigger (Q1)

- **Decision**: `intent_pr.py from-issue` calls
  `gh api repos/{repo}/collaborators/{actor}/permission` and continues only
  if `permission` is `admin` or `write`. GitHub reports `maintain` as
  `write` in that field, and `role_name` is checked too. Anything else
  exits 0 with a notice and writes nothing (AC-012).
- **Rationale**: This puts the decision in code that tests can reach. The
  job-level `if:` only filters on the label name.

## R7. Dedupe

- **Decision**: Use fixed branch names: `intent/issue-<number>` and
  `intent/monitor-<metric>`. Before creating anything, `intent_pr.py`
  checks `gh pr list --head <branch> --state open`. If a PR exists, it
  comments (monitor) or does nothing (issue).
- **Rationale**: This is stateless, readable, and the same rule for both
  sources.

## R8. Personal data and mentions (Q3)

- **Decision**: `publish` removes the issue author's login wherever it
  appears in the file. It also defuses every `@name` mention, by wrapping
  it in backticks, so a PR never pings anyone. The PR body is generated
  from fixed text plus `#<number>`.
- **Rationale**: This meets AC-016 and stops intent PRs from becoming a
  way to mass-mention people.

## R9. Alert channel for a failed drill

- **Decision**: The drill opens an issue titled
  "Drill: staging rollback failed", using the same find-or-open logic as
  the monitor (moved into `gh_cli.py`). The body holds the run link and
  the release staging was left on. The issue carries the `drill` label and is
  only reused when it has that label as well as the title, so a stranger's
  same-titled issue cannot take over the alert.
- **Rationale**: "The same way a monitor breach does" means an issue.
  GitHub notifies the owner by email and on mobile.

## R10. Where the weekly report lives

- **Decision**: One issue per week, titled `Indicators: week ending YYYY-MM-DD`
  and labelled `indicators`. Previous `indicators` issues are closed. The
  same table goes to `$GITHUB_STEP_SUMMARY`.
- **Rationale**: This matches the spec assumption. An issue is easy to read
  on a phone and needs no push to main.

## R11. Schedules

- **Decision**: The drill runs Saturday 00:00 UTC (08:00 Asia/Manila). The
  report runs Saturday 02:00 UTC, so it includes that day's drill.
- **Rationale**: Saturday is the maintainer's working day. The 2-hour gap
  covers slow deploys.

## R12. Guarding against workflow injection from issues

- **Decision**: Extend TPL-045's pattern to
  `github.event.(issue.(title|body)|label.name|comment)` across all
  workflows. Add a guard that the drill workflow contains no `production`
  and has no `workflow_dispatch` inputs.
- **Rationale**: These are new untrusted sources. The current guard only
  covers PR text.

## R13. Testing without GitHub

- **Decision**: A fake `gh` (an executable Python script in
  `tests/acceptance/fakes/`), driven by a JSON scenario file and logging
  every call. Acceptance tests put it first on `PATH` and run the real
  scripts as subprocesses ([contracts/fake-gh.md](contracts/fake-gh.md)).
- **Rationale**: This drives the scripts from outside, as CLAUDE.md asks,
  and needs no network. It also lets AC-004 assert that no call anywhere
  mentions production.
