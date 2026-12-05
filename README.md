# ai-native-sdlc-template

A GitHub template for solo, weekend Python projects built with an AI-native
SDLC: Spec Kit writes specs, Claude Code and Antigravity build in parallel
lanes, and you own three gates:

1. **Gate 1:** you approve the spec and plan (by merging the spec PR).
2. **Gate 2:** you merge each code PR.
3. **Gate 3:** you push the release tag.

Agents do everything else, inside guardrails that run on every edit, commit
and pull request.

- [Part A: Set up a new project](#part-a-set-up-a-new-project) (details in [SETUP.md](SETUP.md))
- [Part B: Build a feature with Spec Kit](#part-b-build-a-feature-with-spec-kit)
- [Part C: Prompt templates](#part-c-prompt-templates)
- [Part D: Everyday commands](#part-d-everyday-commands)
- [What's inside](#whats-inside)

---

## Part A: Set up a new project

Once per project, about an hour. Create your repo from the template, then let
the guided setup walk you through the rest:

```bash
gh repo create budget-cli --template Jomaries777/ai-native-sdlc-template --public --clone
cd budget-cli && scripts/setup.sh
```

It installs the tools, bootstraps the repo through its first PR, connects
Claude to GitHub, and offers the optional Semgrep token, agents' GitHub App
and deploys. It asks before each step and skips what's done; run
`scripts/setup.sh --check` any time to see where you are.

**[SETUP.md](SETUP.md)** explains each step and has the same steps as bash
blocks, if you'd rather do them by hand.

---

## Part B: Build a feature with Spec Kit

Every feature follows the same path: you paste a [Part C](#part-c-prompt-templates)
prompt, the agent does the work and its own branches and commits, and you
review. Antigravity writes the planning files, Claude Code builds, and
nothing reaches `main` without you. Start each prompt from your project folder.

| # | Paste | Where | You |
| --- | --- | --- | --- |
| 1 | [Prompt 1](#1-constitution-antigravity-once) (once per project) | Antigravity | read it, [open its PR](#open-a-pr-for-the-agents-branch), merge it |
| 2 | [Prompt 2](#2-intent-write-intent-skill) | Antigravity or Claude Code | answer its questions, correct the intent |
| 3 | [Prompt 3](#3-specify-antigravity), then [Prompt 4](#4-clarify-antigravity) | Antigravity | answer up to 5 questions |
| 4 | [Prompt 5](#5-plan-antigravity) | Antigravity | read `plan.md` |
| 5 | [Prompt 6](#6-tasks-lanes-and-analyze-antigravity) | Antigravity | pick the gaps to fix, [open the spec PR](#open-a-pr-for-the-agents-branch), read it. **Gate 1:** merge it |
| 6 | [Prompt 8](#8-plan-and-lane-review-claude-code-plan-mode) | Claude Code, plan mode (Shift+Tab) | agree the changes, merge its PR |
| 7 | [Prompt 9](#9-build-one-lane-claude-code-one-session-per-worktree) for Lane 0 | Claude Code, project folder | merge its PR (steps 9–10) before any other lane |
| 8 | Prompt 9 per lane, [Prompt 14](#14-overflow-lane-antigravity) for overflow | one [lane worktree](#lane-worktrees) each | start with two lanes; add a third only while your reviews keep up |
| 9 | [Prompt 15](#15-cross-check-a-lane-claude-code-verifier) per lane | Claude Code, project folder | no lane is reviewed by the agent that wrote it |
| 10 | [Prompt 16](#16-integrate-the-lanes-claude-code) | Claude Code, project folder | **Gate 2:** merge each PR, then [clean up the lane](#review-and-merge-a-pr) |
| 11 | [Release commands](#release) | you | **Gate 3:** push the tag |

Bugs: [Prompt 10](#10-bug-fix-claude-code) (the failing test is committed
first and never edited to make it pass). Sunday evening:
[Prompt 13](#13-session-close-claude-code-sunday) writes `NEXT.md` and
proposes `CLAUDE.md` lines; you paste the ones you agree with. Unfinished
work can still merge behind a flag in `src/<package>/flags.toml` (default
`false`), listed in `NEXT.md`.

Older Spec Kit versions spell the commands `/speckit.specify`; this
template's version uses `/speckit-specify`. Shortcut for step 3: merge just the intent to `main`, and once Claude is
installed ([SETUP.md step 3](SETUP.md#3-connect-claude-to-github)) the
`intent-to-spec` workflow opens a draft spec PR for you.

### Open a PR for the agent's branch

Prompts 1 and 6 commit in your project folder, where Antigravity has no bot
login, so you push the branch yourself:

```bash
BRANCH=$(git branch --show-current); echo "$BRANCH"     # docs/constitution or spec/<slug>
if [ "$BRANCH" = main ]; then echo "On main: the commits belong on the agent's branch, stop here."
else git push -u origin "$BRANCH" && gh pr create --fill; fi
```

In the spec PR, check that every acceptance criterion has an ID (`AC-001`,
...) in Given/When/Then form and at least one is tagged `[abuse]`. Until
spec.md's Status is Done, `make acceptance` only lists the AC-NNN that have
no test yet, so the spec and lane PRs pass; Prompt 16 sets Done at the end.

### Lane worktrees

Each parallel lane gets its own folder, branch, author name and bot (Lane 0
runs in your project folder instead). Set `NNN` to the spec's number, e.g.
`001` for `specs/001-csv-export`:

```bash
NNN=001
git switch main && git pull                 # includes Lane 0 and the plan fixes
for N in 1 2; do
  DIR="../$(basename "$PWD")-lane$N"
  git worktree add "$DIR" -b "feat/$NNN-lane$N"
  git -C "$DIR" config extensions.worktreeConfig true
  git -C "$DIR" config --worktree user.name "claude-agent"
  git -C "$DIR" config --worktree user.email "you+claude@example.com"
  git -C "$DIR" config --worktree credential.https://github.com.helper ""
  git -C "$DIR" config --worktree --add credential.https://github.com.helper \
    '!f() { test "$1" = get && echo username=x-access-token && echo "password=$(AGENT_BOT=claude uv run -q "$(git rev-parse --show-toplevel)/scripts/agent_token.py")"; }; f'
done
```

`AGENT_BOT=claude` makes the lane push as Claude's own bot when you created one
([SETUP.md step 5](SETUP.md#5-give-the-agents-their-own-github-identity-before-parallel-lanes)),
and as the shared bot otherwise. Open one terminal per lane, start Claude
Code there and paste Prompt 9 with that lane's number:

```bash
cd ../"$(basename "$PWD")"-lane1 && uv sync && claude
```

Overflow work (docs, help text, small isolated tasks) can go to Antigravity
as Lane 4, with its own author and bot. Open the folder as its own
Antigravity workspace and paste Prompt 14:

```bash
DIR="../$(basename "$PWD")-lane4"
git worktree add "$DIR" -b "feat/$NNN-lane4"
git -C "$DIR" config extensions.worktreeConfig true
git -C "$DIR" config --worktree user.name "antigravity-agent"
git -C "$DIR" config --worktree user.email "you+antigravity@example.com"
git -C "$DIR" config --worktree credential.https://github.com.helper ""
git -C "$DIR" config --worktree --add credential.https://github.com.helper \
  '!f() { test "$1" = get && echo username=x-access-token && echo "password=$(AGENT_BOT=antigravity uv run -q "$(git rev-parse --show-toplevel)/scripts/agent_token.py")"; }; f'
```

### Review and merge a PR

Before merging, check the PR and, if it touches UI, approve its screenshots:

```bash
gh pr checks <number> --watch
gh pr diff <number> | less
gh pr edit <number> --add-label ui-approved     # only after looking at the screenshots comment
```

After merging a lane's PR on GitHub, remove its worktree and branch (for
Lane 0, which has no worktree, just the branch):

```bash
NNN=001; N=1
git switch main && git pull
git worktree remove ../"$(basename "$PWD")"-lane$N
git branch -d "feat/$NNN-lane$N"
```

### Release

Releases run only from a tag you push, and are refused after Sunday noon
(Asia/Manila) so you're around if something breaks.

```bash
git switch main && git pull && make test
git tag v0.1.0 && git push origin v0.1.0
gh run watch "$(gh run list --workflow release.yml --limit 1 --json databaseId -q '.[0].databaseId')"
```

The release builds the wheel once, smoke-tests it, publishes a GitHub
release and, when deploys are on ([SETUP.md step 6](SETUP.md#6-deploys-when-you-have-somewhere-to-deploy)), deploys that same file and rolls back
by itself if the smoke test fails.

---

## Part C: Prompt templates

Copy each prompt as-is and fill in the `<angle brackets>`. Prompts 1–6 and 14
go to Antigravity; the rest go to Claude Code (prompts 1–6 work there too).
Each prompt creates its own branch and commits; none of them merges.
[Part B](#part-b-build-a-feature-with-spec-kit) says which to paste when.

### 1. Constitution (Antigravity, once)

```text
/speckit-constitution Create principles for a solo Python project:
- Spec first: no code without an approved spec.md and plan.md.
- Tests first for bug fixes; every new function has a test.
- Simplicity: standard library first, add a dependency only with a stated reason.
- Security: follow .claude/claude-security-guidance.md; every spec has at least one [abuse] acceptance criterion.
- Small changes: one feature per branch, PRs under about 400 lines.
- Python 3.12, type hints, src/ layout, ruff + mypy + pytest via `make test`.
Work on a new branch docs/constitution from an up-to-date main; if it
already exists, stop and ask me. Show me the
result; once I agree, commit .specify/memory/constitution.md as
"docs: project constitution". Do not push.
```

### 2. Intent (write-intent skill)

```text
/write-intent <one or two sentences about your idea>
Use "<slug>" as the short slug. First create the branch spec/<slug> from an
up-to-date main; if it already exists, stop and ask me. Once I've corrected the intent, commit intents/<slug>.md as
"intent: <slug>".
```

If the command doesn't appear, start with "Use the write-intent skill to".

### 3. Specify (Antigravity)

```text
/speckit-specify Using intents/<slug>.md as the source, write the spec.
Use "<slug>" as the feature's short name.
Include user stories, acceptance criteria in Given/When/Then form, each with
an ID (AC-001, AC-002, ...), edge cases, and non-functional needs (speed,
security, errors). Flag anything that conflicts with the constitution instead
of guessing. Apply the spec-policy skill, including at least one [abuse]
criterion. Do not choose a tech stack yet.
Stay on the branch spec/<slug>. Then git mv intents/<slug>.md into the spec
folder you just created, as intent.md. Do not commit yet.
```

### 4. Clarify (Antigravity)

```text
/speckit-clarify Ask me the questions that would most change the spec,
one at a time, at most 5. Write my answers back into spec.md.
Keep the "**Status**: Draft" line near the top of spec.md. Run `make test`:
it lists the AC-NNN without tests and still passes; the lanes add those tests.
Then commit the spec folder and the moved intent as "spec: <slug>".
```

### 5. Plan (Antigravity)

```text
/speckit-plan Tech: Python 3.12, <framework e.g. FastAPI / Typer / Django>,
<database e.g. SQLite>, pytest. Deploy target: <e.g. Fly.io / a VPS / none yet>.
For each design choice, list one alternative you rejected and why.
List the riskiest parts and how we will test them.
Standard library first: give a reason for every new dependency.
Keep the plan buildable in one or two weekends; split the feature if not.
When I've read it, run `make test`, then commit the spec folder as
"plan: <slug>".
```

### 6. Tasks, lanes and analyze (Antigravity)

```text
/speckit-tasks Break the plan into tasks of at most 1–2 hours each.
Each task names the files it touches and the test that proves it is done.
Put test tasks before the code they test. Add one acceptance-test task per
AC-NNN in spec.md (tests/acceptance/test_ac_NNN_*.py, marked
@pytest.mark.acceptance, driving the app from outside).
Mark a task [P] only if it touches no file that another [P] task touches
and does not depend on an unfinished task.
Then group tasks into lanes and add a "Lanes" table at the top of tasks.md
(columns: lane, task ids, files, owner, branch):
- Lane 0: shared setup that must land first (models, interfaces, config).
  Owner: Claude Code.
- Lanes 1–3: independent [P] groups, riskiest first. Owner: Claude Code.
- Lane 4 and up: overflow, low-risk and isolated work (docs, tests for
  finished code, CLI help text, small UI). Owner: Antigravity.
Branch names: feat/<NNN>-lane<N>. No two lanes may share a file.
```

```text
/speckit-analyze Check spec.md, plan.md and tasks.md against each other
and the constitution. List gaps and contradictions only; do not fix them yet.
Then ask me which to fix, fix those, run `make test`, and commit the spec
folder as "tasks: <slug>". Leave spec.md's Status at Draft. Do not push.
```

### 7. Trim CLAUDE.md (Claude Code, only if you rewrite it)

```text
Rewrite CLAUDE.md to under one page with only: build/test/format commands
(make test, make fmt), the workflow rules (read specs/<feature>/spec.md and
plan.md first; update plan.md in the same commit if you diverge; failing test
first for bugs), coding conventions, and a "Known pitfalls" list. Remove
anything Claude could work out by reading the code.
```

### 8. Plan and lane review (Claude Code, plan mode)

```text
Read CLAUDE.md, .specify/memory/constitution.md and everything in
specs/<NNN-feature-name>/. Another agent wrote plan.md and tasks.md.
Before any code:
1. List risks, missing steps and anything that contradicts the spec.
2. Say which rejected alternatives you'd reconsider and why.
3. Check the Lanes table in tasks.md: no file appears in two lanes, Lane 0
   holds every shared model, interface and config, and each [P] task
   really has no dependency on another lane. Propose fixes.
4. Recommend how many lanes to run in parallel this session (max 3 for
   Claude Code, plus overflow for Antigravity).
Do not edit code yet. Once I agree the changes, create the branch
docs/<NNN>-plan-review from an up-to-date main (if it exists, stop and ask
me), update plan.md and tasks.md,
commit, push it and open a PR with `gh pr create`. Do not merge.
```

### 9. Build one lane (Claude Code, one session per worktree)

```text
You own Lane <N> of specs/<NNN-feature-name>/tasks.md, on branch
feat/<NNN>-lane<N>. Other agents are working on the other lanes at the same time.
- If this folder isn't on that branch yet (Lane 0), create it from an
  up-to-date main.
- Only touch the files listed for Lane <N>. If you need another file, stop and ask me.
- For each task: write or update the test first, then the code.
- Run `make test` after each task and fix failures before moving on. For UI
  tasks, open the page with Playwright, screenshot it, compare with
  specs/<feature>/mock/ and fix differences first.
- Commit after each task with a message naming the task id, as claude-agent
  with a trailer naming the model (e.g. "Model: claude-opus-5-5").
- If you must diverge from plan.md, write the change in a
  "Lane <N> notes" section of plan.md, not elsewhere in it.
Done = every Lane <N> task committed, `make test` green, branch pushed.
Do not merge.
```

### 10. Bug fix (Claude Code)

```text
Bug: <what happens> when <steps>. Expected: <what should happen>.
1. Write a test that reproduces it and show me it fails. Commit only the test.
2. Fix the code. Do not change the test you just committed.
3. Run `make test` until green, then commit the fix.
4. Suggest one line for CLAUDE.md "Known pitfalls" if this could recur.
```

### 11. Pre-PR check (Claude Code)

```text
Use the verifier subagent to review this branch against
specs/<NNN-feature-name>/spec.md and REVIEW.md. Report: acceptance criteria
met or not (one line each), Important findings, and at most 3 nits.
Then run /security-review and fix any real findings. Then push the branch
and open a PR with `gh pr create`, linking the spec.
```

### 12. PR fix (comment on GitHub)

```text
@claude please fix this, add a test that covers it, and push to this branch.
```

### 13. Session close (Claude Code, Sunday)

```text
Write NEXT.md for my next weekend session: what got done, what is in
progress (branch and task ids), open questions, open feature flags, and the
first command I should run next time. Then list any mistake you made more
than once this session and propose one CLAUDE.md line for each. Do not edit
CLAUDE.md yourself.
```

### 14. Overflow lane (Antigravity)

```text
You own Lane <N> of specs/<NNN-feature-name>/tasks.md on branch
feat/<NNN>-lane<N>. Claude Code agents are building other lanes at the same time.
Follow .agent/rules and CLAUDE.md. Only touch the files listed for Lane <N>.
Use Planning mode: show me your plan for this lane before editing anything.
Then for each task: test first, code, `make test`, commit naming the task id.
If you need a file outside your lane, stop and ask me.
Push the branch when done. Do not merge or open a PR.
```

### 15. Cross-check a lane (Claude Code verifier)

```text
Use the verifier subagent on branch feat/<NNN>-lane<N>, written by
<Claude Code / Antigravity>. Check: only Lane <N> files changed, every
Lane <N> task done with a test, `make test` green on that branch, behaviour
matches spec.md. Report each item as met or not met, with evidence. Do not edit.
```

### 16. Integrate the lanes (Claude Code)

```text
Lanes <1, 2, 3, 4> are pushed and verified. Handle them one at a time, in
that order:
1. Merge the latest main into the lane branch and run `make test`.
2. If there is a conflict, stop and show it to me. Never resolve it by
   deleting the other lane's code.
3. Open a PR with `GH_TOKEN=$(AGENT_BOT=claude uv run -q scripts/agent_token.py) gh pr create`
   titled "<feature>: lane <N>", linking the spec.
4. Wait for me to merge it before starting the next lane.
After the last lane, open one PR that folds every "Lane notes" section
into the main text of plan.md and sets spec.md's "**Status**:" to Done.
From then on `make test` fails if any AC-NNN in that spec has no test.
```

---

## Part D: Everyday commands

```bash
make test          # lint + unit + acceptance: run before every commit
make fmt           # format and auto-fix
make lint          # ruff + mypy only
make unit          # unit tests with the 80% coverage gate
make acceptance    # AC-NNN tests (required once a spec is Done), then the tests
make security      # pip-audit, bandit, Semgrep
uv run python scripts/run_evals.py            # task and security evals (runs Claude Code)
uv build && uv run python scripts/smoke.py --wheel dist/*.whl
```

```bash
gh pr list                                   # open PRs (yours, the agents', Dependabot's)
gh run list --limit 10                       # recent workflow runs
gh run view --log-failed                     # why the last run failed
gh workflow run rollback.yml -f tag=v0.1.0 -f target=production   # you, never an agent
git worktree list                            # lanes still open
```

Before a release, rehearse once with deploys on ([SETUP.md step 6](SETUP.md#6-deploys-when-you-have-somewhere-to-deploy)): tag `v0.0.1`, tag
`v0.0.2`, then run `rollback.yml` with `tag=v0.0.1` and check the smoke test
passes.

What runs without you:

| When | Workflow | What it does |
| --- | --- | --- |
| Every PR | `ci.yml` | `lint`, then `unit` + `security`, then `acceptance` |
| PR ready for review | `claude-review.yml` | Claude reviews against `REVIEW.md` |
| PR touching UI | `ui-review.yml` | Fails until you add `ui-approved` |
| CI fails on main, or twice on a PR | `ci-triage.yml` | Claude comments the likely cause |
| Intent merged to main | `intent-to-spec.yml` | Claude opens a spec PR |
| Tag `v*` | `release.yml` | Build once, smoke test, release, deploy |
| Daily | `monitor.yml` | CI pass-rate check; issue at 2σ, runbook at 3σ |
| Mondays | `evals.yml`, `ci.yml` | Evals; security against the latest dependencies |
| Fridays | Dependabot | Update PRs for packages and pinned actions |

---

## What's inside

- `make test` (lint, unit, acceptance) and `make security`, the same in CI
- Guardrails: `CLAUDE.md`, Claude Code hooks (no pushes to `main`, no force
  pushes or tags, no edits to `.env*`, workflows or `uv.lock`), pre-commit
  with gitleaks, an acceptance-criteria coverage gate with abuse cases
- Gates: Claude PR review, required checks, a UI screenshot gate, tag-only
  releases with build-once, smoke test, rollback and a release window
- The loop: evals (including security evals), a daily CI monitor with
  3-sigma runbooks, CI triage, intent-to-spec PRs, `LESSONS.md` and `NEXT.md`
- Agent rules for every tool: `CLAUDE.md` (Claude Code), `.agent/rules/`
  (Antigravity), `AGENTS.md` (Junie), shared skills in `.agents/skills/`

Every file is mapped to the guide in [docs/template/GUIDE-MAP.md](docs/template/GUIDE-MAP.md).
The full guide is in [docs/guide/](docs/guide/), and the template's own
intent, spec and plan are in [docs/template/](docs/template/).
`tests/template/` checks that the guardrails keep working.
