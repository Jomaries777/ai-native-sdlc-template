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

Every feature follows the same path. Antigravity writes the planning files,
Claude Code builds, and nothing reaches `main` without you.

The bash blocks below share a few variables. A feature spans several
sessions, so whenever you open a new terminal, set them again first:

```bash
NAME=$(basename "$(git rev-parse --show-toplevel)")   # your project folder
SLUG=csv-export                                       # this feature's short name
SPEC=$(ls -d specs/*-"$SLUG" 2>/dev/null | tail -1)   # set by B3, e.g. specs/001-csv-export
NNN=$(basename "$SPEC" | cut -d- -f1)                 # e.g. 001
echo "NAME=$NAME SLUG=$SLUG SPEC=$SPEC NNN=$NNN"
```

| Step | Where | You get | Gate |
| --- | --- | --- | --- |
| B1 Constitution | Antigravity | `.specify/memory/constitution.md` | once per project |
| B2 Intent | Antigravity or Claude Code | `intents/<slug>.md` | you correct it |
| B3 Specify + clarify | Antigravity | `specs/NNN-<slug>/spec.md` | |
| B4 Plan | Antigravity | `plan.md` | |
| B5 Tasks + analyze | Antigravity | `tasks.md` with lanes | **Gate 1**: merge the spec PR |
| B6 Plan review | Claude Code, plan mode | fixes to `plan.md` | |
| B7 Build lanes | Claude Code (+ Antigravity overflow) | one branch per lane | |
| B8 Verify + PR | Claude Code | one PR per lane | **Gate 2**: you merge |
| B9 Release | you | tag `vX.Y.Z` | **Gate 3**: you push the tag |

The prompts for every step are in [Part C](#part-c-prompt-templates). Older
Spec Kit versions spell the commands `/speckit.specify`; this template's
version uses `/speckit-specify`.

### B1. Write the constitution (once per project)

The template ships Spec Kit's blank constitution. Fill it once:

```bash
git switch main && git pull
git switch -c docs/constitution
```

In Antigravity, run [Prompt 1](#1-constitution-antigravity-once), read the
result, then:

```bash
git add .specify/memory/constitution.md
git commit -m "docs: project constitution"
git push -u origin docs/constitution && gh pr create --fill
```

### B2. Capture the intent

Start a spec branch, then describe the idea in plain words:

```bash
SLUG=csv-export                      # short name for the feature
git switch main && git pull
git switch -c "spec/$SLUG"
```

Run [Prompt 2](#2-intent-write-intent-skill). The `write-intent` skill asks
up to 5 questions and writes `intents/$SLUG.md`. Correct it, then:

```bash
git add "intents/$SLUG.md" && git commit -m "intent: $SLUG"
```

Shortcut: merge just the intent to `main` instead, and once Claude is
installed ([SETUP.md step 3](SETUP.md#3-connect-claude-to-github)) the `intent-to-spec` workflow opens a draft spec PR for you.

### B3. Specify and clarify

Run [Prompt 3](#3-specify-antigravity) and then
[Prompt 4](#4-clarify-antigravity). Spec Kit creates `specs/NNN-<slug>/`.
Move the intent next to its spec and commit:

```bash
SPEC=$(ls -d specs/*-"$SLUG" 2>/dev/null | tail -1)
[ -n "$SPEC" ] || SPEC=$(ls -dt specs/*/ | head -1)     # Spec Kit picked another name
SPEC=${SPEC%/}; echo "$SPEC"                            # e.g. specs/001-csv-export
NNN=$(basename "$SPEC" | cut -d- -f1)
git mv "intents/$SLUG.md" "$SPEC/intent.md"
git add "$SPEC" && git commit -m "spec: $SLUG"
```

Read `spec.md`. Every acceptance criterion has an ID (`AC-001`, ...) in
Given/When/Then form, and at least one is tagged `[abuse]`; `make acceptance`
fails otherwise.

### B4. Plan

Run [Prompt 5](#5-plan-antigravity), read `plan.md`, then:

```bash
git add "$SPEC" && git commit -m "plan: $SLUG"
```

### B5. Tasks, lanes and analysis (gate 1)

Run [Prompt 6](#6-tasks-lanes-and-analyze-antigravity): `/speckit-tasks`
splits the plan into tasks of 1–2 hours grouped into lanes, then
`/speckit-analyze` lists gaps between spec, plan and tasks. Fix what it
finds, then open the spec PR:

```bash
git add "$SPEC" && git commit -m "tasks: $SLUG"
git push -u origin "spec/$SLUG"
gh pr create --title "spec: $SLUG" --body "Intent, spec, plan and tasks for $SPEC."
```

Read the four files in the PR. **Merging it is gate 1**: the agents build
exactly what it says.

### B6. Review the plan with Claude Code

```bash
git switch main && git pull
claude
```

Press Shift+Tab until the status line says plan mode, then paste
[Prompt 8](#8-plan-and-lane-review-claude-code-plan-mode). Agree the changes,
let Claude update `plan.md`, and merge that through a small PR.

### B7. Build: Lane 0 first, then lanes in parallel

**Lane 0** (shared models, interfaces and config) lands alone, in your main
folder:

```bash
git switch main && git pull                 # includes the plan fixes from B6
git switch -c "feat/$NNN-lane0"
claude                                      # paste Prompt 9 with Lane 0
```

Then verify it, open its PR and merge it (B8). **Lanes 1–3** then run side by
side, one worktree and one Claude Code session each. Start with two lanes,
and add a third only while your reviews keep up:

```bash
git switch main && git pull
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
and as the shared bot otherwise.

Open one terminal per lane and paste [Prompt 9](#9-build-one-lane-claude-code-one-session-per-worktree)
with that lane's number:

```bash
cd ../"$NAME"-lane1 && uv sync && claude
```

Overflow work (docs, help text, small isolated tasks) can go to Antigravity
as Lane 4, with its own author and bot:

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

Open that folder as its own Antigravity workspace and paste
[Prompt 14](#14-overflow-lane-antigravity).

Unfinished work can still merge: put it behind a flag in
`src/<package>/flags.toml` (default `false`) and list the flag in `NEXT.md`.

### B8. Verify, open the PR, merge (gate 2)

No lane is reviewed by the agent that wrote it. From your main folder, run
[Prompt 15](#15-cross-check-a-lane-claude-code-verifier) on each lane, then
[Prompt 16](#16-integrate-the-lanes-claude-code) to open the PRs one at a time.
Watch a PR's checks from the terminal:

```bash
gh pr list
gh pr checks <number> --watch
gh pr diff <number> | less
```

If a PR touches UI, look at the screenshots comment, then approve them:

```bash
gh pr edit <number> --add-label ui-approved
```

Merge on GitHub (gate 2). Then clean up that lane:

```bash
git switch main && git pull
git worktree remove ../"$NAME"-lane1
git branch -d "feat/$NNN-lane1"
```

### B9. Release (gate 3)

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

### B10. Bugs and the end of a session

- **Bug:** paste [Prompt 10](#10-bug-fix-claude-code). The failing test is
  committed first and never edited to make it pass.
- **Sunday evening:** paste [Prompt 13](#13-session-close-claude-code-sunday).
  Claude writes `NEXT.md` for next weekend and proposes `CLAUDE.md` lines;
  you paste the ones you agree with.

---

## Part C: Prompt templates

Copy each prompt as-is and fill in the `<angle brackets>`. Prompts 1–6 and 14
go to Antigravity; the rest go to Claude Code (prompts 1–6 work there too).

### 1. Constitution (Antigravity, once)

```text
/speckit-constitution Create principles for a solo Python project:
- Spec first: no code without an approved spec.md and plan.md.
- Tests first for bug fixes; every new function has a test.
- Simplicity: standard library first, add a dependency only with a stated reason.
- Security: follow .claude/claude-security-guidance.md; every spec has at least one [abuse] acceptance criterion.
- Small changes: one feature per branch, PRs under about 400 lines.
- Python 3.12, type hints, src/ layout, ruff + mypy + pytest via `make test`.
```

### 2. Intent (write-intent skill)

```text
/write-intent <one or two sentences about your idea>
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
```

### 4. Clarify (Antigravity)

```text
/speckit-clarify Ask me the questions that would most change the spec,
one at a time, at most 5. Write my answers back into spec.md.
```

### 5. Plan (Antigravity)

```text
/speckit-plan Tech: Python 3.12, <framework e.g. FastAPI / Typer / Django>,
<database e.g. SQLite>, pytest. Deploy target: <e.g. Fly.io / a VPS / none yet>.
For each design choice, list one alternative you rejected and why.
List the riskiest parts and how we will test them.
Standard library first: give a reason for every new dependency.
Keep the plan buildable in one or two weekends; split the feature if not.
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
Do not edit code yet.
```

### 9. Build one lane (Claude Code, one session per worktree)

```text
You own Lane <N> of specs/<NNN-feature-name>/tasks.md, on branch
feat/<NNN>-lane<N>. Other agents are working on the other lanes at the same time.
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
into the main text of plan.md.
```

---

## Part D: Everyday commands

```bash
make test          # lint + unit + acceptance: run before every commit
make fmt           # format and auto-fix
make lint          # ruff + mypy only
make unit          # unit tests with the 80% coverage gate
make acceptance    # every AC-NNN has a test, then the acceptance tests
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
