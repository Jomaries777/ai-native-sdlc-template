# Intent: Close the last four playbook gaps without OpenSDLC

## Problem
The template claims to cover Anthropic's AI-native SDLC playbook. Four plays
are only partly met. As the solo maintainer, I pay for each:
1. **Rehearse rollback in staging (play 13).** Rollback has only been
   rehearsed against production. The first real staging rehearsal would
   happen during an incident.
2. **Measures for Plan and Design (Gap 4).** This is a manual prompt, so
   it gets skipped. Plan and Design numbers are never collected.
3. **Findings return as intent (play 14).** The monitor opens an *issue*
   with an intent draft. I copy it into `intents/` by hand.
4. **Ticket → intent (play 1).** No automation. A good issue becomes an
   intent only when I retype it.

OpenSDLC covers these, but it brings a second spec pipeline beside Spec Kit
(that adoption was closed on 2026-12-05). I want the same results from the
template's own code, with no OpenSDLC dependency.

## Outcome
- A rollback drill runs against staging every week without me. Its pass or
  fail result is visible, and a failure reaches me the same way a monitor
  breach does.
- A weekly indicators report is produced automatically with **all** rows
  filled: Plan, Design, PR, CI, deploy and incident. The Plan and Design
  numbers come from the Spec Kit `specs/` history.
- A monitor finding opens a pull request that adds an intent file. Nothing
  needs copying by hand.
- Labelling an issue `intent` opens a pull request that adds an intent file
  drafted from the issue.
- GUIDE-MAP marks all four as met. Nothing in the repo installs, imports or
  needs OpenSDLC (no `changes/` folder).
- `make test` and `tests/template/` stay green. A new project made from the
  template keeps its under-30-minute setup.

## Users and systems affected
- Me, as maintainer of the template and of each project made from it.
- GitHub: Actions (`monitor.yml`, `rollback.yml`, `deploy-staging.yml`),
  issues, labels, PRs, the staging environment.
- Agents: Claude Code, which drafts the intents.
- `intents/`, `specs/`, `docs/template/GUIDE-MAP.md`, the guide's Gap 4
  prompt.

## Constraints
- Solo, weekends only, small PRs (under ~400 lines each).
- Free tiers only (GitHub Free Actions on a public repo).
- Standard library first. Any new dependency needs a stated reason.
- `.github/workflows/` changes need my approval, announced one by one.
- A project with no staging deploy yet (the template default) must stay
  green, not fail weekly.

## Out of scope
- Adopting any part of OpenSDLC, or its `changes/` folder layout.
- Gap 6 (monthly review tuning stays a human task).
- Auto-merging intent PRs. I still approve every intent (gate 1).
- Production rollback changes.

## Open questions
- **Auth:** who may trigger an intent PR? Anyone can open an issue on a
  public repo. Should only my label, or a maintainer's, count?
- **Untrusted input:** issue text written by strangers flows into an intent
  and possibly into a Claude prompt. How are prompt injection and secrets
  kept out?
- **Personal data:** do issue authors' names or handles land in intent
  files or the weekly report? If so, why, and for how long?
- What exactly are the Plan and Design measures (e.g. intent → spec time,
  clarify rounds, plan changes after approval)?
- Where does the weekly report live (issue, file in the repo, job summary)?
- What does the drill roll back *to* when staging has only one release?
