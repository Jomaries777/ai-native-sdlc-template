# ai-native-sdlc-template

A GitHub template for building Python projects on weekends, alone, with AI
agents doing most of the work. You decide what to build and approve the
result. Antigravity and Spec Kit turn your idea into a spec and plan, Claude
Code builds it in parallel lanes, and GitHub Actions checks every change.
Nothing reaches `main` or production without you.

- [About this template](#about-this-template)
  - [At a glance](#at-a-glance)
  - [Who does what](#who-does-what)
  - [Principles and workflow](#principles-and-workflow)
  - [The playbook](#the-playbook)
  - [End-to-end flow](#end-to-end-flow)
- [Part A: Set up a new project](#part-a-set-up-a-new-project) (details in [SETUP.md](SETUP.md))
- [Part B: Build a feature, step by step](#part-b-build-a-feature-step-by-step)
- [Part C: Other prompts](#part-c-other-prompts)
- [Part D: Everyday commands](#part-d-everyday-commands)
- [What's inside](#whats-inside)

---

## About this template

### At a glance

| | |
| --- | --- |
| **What it is** | A GitHub template repository. Create a repo from it, run `scripts/setup.sh`, and start building features with AI agents. It packages the [Weekend AI-native SDLC guide](docs/guide/weekend-ai-native-sdlc-guide.md) with its rules, hooks, workflows and prompts already in place; a few pieces stay manual ([what's left out](docs/template/GUIDE-MAP.md#left-as-prompts-or-manual-steps-by-design)). |
| **Who it's for** | A solo developer with a few hours each weekend who wants agents to write the code, but not to make the decisions. |
| **Principles** | Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook): its seven principles and 16 plays ([below](#principles-and-workflow)). |
| **Workflow** | [GitHub Spec Kit](https://github.com/github/spec-kit): specify → clarify → plan → tasks → analyze → implement, with implement split into parallel lanes. |
| **Your role** | Three gates: (1) approve the spec and plan by merging the spec PR, (2) merge each code PR, (3) push the release tag. Agents do the rest, inside guardrails that run on every edit, commit and pull request. |
| **AI agents** | Claude Code reviews the plan and builds; Antigravity writes the specs and builds overflow work; Junie (optional) does bulk mechanical work. |
| **Tools** | Python 3.12 and uv · ruff, mypy (strict) and pytest with an 80% coverage gate · pre-commit with gitleaks · Playwright for UI tests · pip-audit, bandit and Semgrep · GitHub Actions, the `gh` CLI and a GitHub App for agent identity · PyCharm for review |

### Who does what

| Who | Does |
| --- | --- |
| **You** | Describe the idea, answer questions, read diffs in PyCharm, and pass the three gates. You are the only one who merges or releases. |
| **Antigravity** | Writes the intent, spec, plan and tasks with Spec Kit, and builds overflow lanes. |
| **Claude Code** | Reviews the plan, then builds in up to three parallel lanes, each in its own git worktree. Also cross-checks lanes with its `verifier` subagent. |
| **Junie** | Optional bulk mechanical work in its own lane: tests for merged code, docstrings, type hints. |
| **GitHub Actions** | Runs the same checks on every PR whoever wrote it, Claude's PR review, releases, and the weekday monitors. |

### Principles and workflow

This template takes its principles from one source and its workflow from
another:

- **Principles:** Anthropic's
  [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).
  Its seven principles are below, with how this template carries each out.
- **Workflow:** [GitHub Spec Kit](https://github.com/github/spec-kit). After
  a one-time constitution, each feature goes specify → clarify → plan →
  tasks → analyze → implement, using Spec Kit's commands (`/speckit-specify`, `/speckit-plan`,
  ...). For the implement step, Claude Code and Antigravity build the tasks
  in parallel lanes ([Part B](#part-b-build-a-feature-step-by-step)) instead
  of one `/speckit-implement` session.

Read either link for the full detail. The seven principles we adopt:

1. **The loop.** Each stage commits what the next one reads: intent → spec →
   plan → tasks → code → monitor findings → the next intent.
2. **Commits are the audit trail.** Every agent commits under its own name
   with a `Model:` trailer. Parallel lanes push as a GitHub App bot (one per
   agent, if you set it up) with short-lived tokens, never as you.
3. **Humans own judgment.** Agents propose; you decide at the three gates.
4. **Agents act up to the production gate, not past it.** They open PRs and
   can deploy to staging. Production changes only when you push a tag, and
   an agent's rollback asks you first.
5. **Advisory skills, deterministic hooks.** Skills tell agents how to work;
   hooks, pre-commit and CI enforce the rules whether or not an agent
   listened.
6. **Detection is deterministic; models act on results.** A versioned script
   decides when something is wrong, and Claude acts only above a threshold,
   through a pre-approved runbook.
7. **One source of truth per artifact.** Intent, spec, plan, rules, prompts
   and lessons all live in the repo, reviewed like code.

### The playbook

The guide maps every step to one of the
[playbook's](https://claude.com/resources/articles/the-ai-native-sdlc-playbook)
16 plays. With every part
of the guide done, 61 of the playbook's 68 items are met, 3 partly and 4
don't apply to a solo developer (see the guide's
[compliance matrix](docs/guide/weekend-ai-native-sdlc-guide.md#playbook-compliance-matrix)).
Here is where each play lives in this template (the play summaries are ours):

| Stage | Play: what it covers | In this template |
| --- | --- | --- |
| Plan | 01 Capture the intent | `write-intent` skill writes `intents/<slug>.md`; you correct it before it's committed. Or label an issue `intent` and `issue-to-intent.yml` opens a draft intent PR |
| Design | 02 Spec from the intent | Spec Kit `/speckit-specify` and `/speckit-clarify`, the `spec-policy` skill, an ID and test for every acceptance criterion, at least one `[abuse]` case, UI mocks, and `intent-to-spec.yml` |
| Build | 03 Plan before code | `/speckit-plan` with rejected alternatives, Claude's plan-mode review, and a pre-commit hook that keeps `plan.md` in sync with the code |
| Build | 04 Auto mode once guardrails hold | Turn it on once the hooks and checks below are green |
| Build | 05 A short, living `CLAUDE.md` | Commands, workflow and a "Known pitfalls" list that grows each time an agent repeats a mistake |
| Build | 06 Skills for repeat work | `.agents/skills/`, shared by Claude Code and Antigravity |
| Build | 07 Hooks as guardrails | `.claude/hooks/guard.py` (no pushes to `main`, force pushes, tags or deploys; no edits to `.env*`, workflows or `uv.lock`) and pre-commit (ruff, gitleaks, plan-sync) |
| Build | 08 Subagents and parallel sessions | Lanes in git worktrees, the `verifier` subagent, and a GitHub App bot for lane pushes (optionally one per agent) |
| Test | 09 Tests agents can run | `make test` (lint, unit with 80% coverage, acceptance), one acceptance test per criterion, failing test first for bugs, a screenshot gate for UI |
| Test | 10 Evals | `evals/` (four security evals to start, plus the task evals you add) run by `evals.yml` weekly and whenever agent config changes |
| Deploy | 11 AI code review | `claude-review.yml` reviews every PR against `REVIEW.md`; comment `@claude` on a PR and the Claude GitHub app pushes a fix |
| Deploy | 12 Approvals that explain themselves | Every hook block says why and what to do instead; the `main` ruleset requires a PR and green checks |
| Deploy | 13 Agents in the pipeline | Read-only CI triage, agent changes only as PRs, deploy and rollback as MCP tools, tag-only releases that build once, smoke-test, roll back, and respect a release window, and a weekly staging rollback drill (`rollback-drill.yml`) |
| Maintain | 14 Monitoring | `monitor.yml`, `scripts/detect.py` and `bands.yaml`: 1σ logs, 2σ opens an alert issue and a draft intent PR, 3σ runs a runbook from `runbooks/`. `indicators.yml` posts a weekly report |
| Maintain | 15 Security scanning | `make security` (pip-audit, bandit, Semgrep), CodeQL on public repos, Dependabot, security evals, optional Aikido on staging |
| Maintain | 16 Incidents and lessons | `LESSONS.md` post-mortems, an eval for every incident, and CI triage comments |

### End-to-end flow

One feature, from idea to production and back. Orange is you: your idea and
the three gates. Black is the agents and automation.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"background": "#F0EEE6", "primaryColor": "#141413", "primaryTextColor": "#FAF9F5", "primaryBorderColor": "#141413", "lineColor": "#3D3D3A", "textColor": "#141413", "clusterBkg": "#E8E6DC", "clusterBorder": "#B0AEA5", "titleColor": "#141413"}}}%%
flowchart TD
    subgraph canvas[" "]
        direction TD
        idea(["Your idea"])

        subgraph plan["1 · Plan and design: Antigravity + Spec Kit"]
            direction LR
            intent["Intent"] --> spec["Spec + clarify<br/>AC-NNN, [abuse]"] --> planmd["Plan"] --> tasks["Tasks and lanes"]
        end

        gate1{{"Gate 1: you merge the spec PR"}}

        subgraph build["2 · Build in git worktrees: hooks check every edit and commit"]
            direction LR
            review["Plan review PR<br/>Claude Code, plan mode"] --> lane0["Lane 0: shared code<br/>through Gate 2 first, alone"] --> lanes["Then lanes 1-4<br/>in parallel"] --> verify["Cross-check each lane<br/>verifier subagent"]
        end

        subgraph checks["3 · PR checks: GitHub Actions"]
            direction LR
            ci["lint → unit + security<br/>→ acceptance"] ~~~ aireview["Claude PR review<br/>against REVIEW.md"] ~~~ ui["UI screenshot gate"]
        end

        gate2{{"Gate 2: you merge each lane's PR"}}
        finish["Finish the feature<br/>fold lane notes, spec Status: Done"]
        gate3{{"Gate 3: you push the release tag"}}

        subgraph release["4 · Release"]
            direction LR
            buildonce["Build the wheel once"] --> deploy["Deploy that file<br/>smoke test"] --> rollback["If the smoke test fails:<br/>roll back to the previous tag"]
        end

        subgraph week["5 · Weekdays, while you're away"]
            direction LR
            monitor["Monitor<br/>1σ log · 2σ issue · 3σ runbook"] ~~~ evals["Evals, Dependabot,<br/>security scans, CI triage"]
        end

        next(["Findings become the next intent:<br/>back to 1 next weekend"])

        idea --> plan --> gate1 --> build --> checks --> gate2 --> finish --> gate3 --> release --> week
        week -.-> next
    end

    classDef human fill:#D97757,stroke:#D97757,color:#FFFFFF
    class idea,gate1,gate2,gate3,next human
    style canvas fill:#F0EEE6,stroke:#F0EEE6
```

[Part A](#part-a-set-up-a-new-project) sets this up once; [Part B](#part-b-build-a-feature-step-by-step)
walks through it for each feature.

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

## Part B: Build a feature, step by step

Do the steps in order. Each line tells you what to do next:

- **Paste:** copy the prompt shown into the agent named, filling in the
  `<angle brackets>`.
- **Run:** type the command in a terminal, in your project folder unless the
  step says otherwise.
- **You:** read, answer or merge. Only you merge, and the three gates are
  marked.

The agents create their own branches and commits; they never merge. The
examples use a feature with the slug `csv-export` that Spec Kit numbers
`001`.

### Step 1. Constitution (once per project)

1. **Paste** this prompt into Antigravity:

   ```text
   /speckit-constitution Create principles for a solo Python project:
   - Spec first: no code without an approved spec.md and plan.md.
   - Tests first for bug fixes; every new function has a test.
   - Simplicity: standard library first, add a dependency only with a stated reason.
   - Security: follow .claude/claude-security-guidance.md; every spec has at least one [abuse] acceptance criterion.
   - Small changes: one feature per branch, PRs under about 400 lines.
   - Python 3.12, type hints, src/ layout, ruff + mypy + pytest via `make test`.
   Work on a new branch docs/constitution from an up-to-date main; if it
   already exists, stop and ask me. Show me the result; once I agree, commit
   .specify/memory/constitution.md as "docs: project constitution".
   Do not push.
   ```

2. **You:** read `.specify/memory/constitution.md`, ask for changes, then tell
   the agent it's OK. It commits on the branch `docs/constitution`.
3. **Run** this to push the branch and open its PR. Antigravity has no bot
   login in your project folder, so pushing is your job. It refuses to push
   `main`:

   ```bash
   BRANCH=$(git branch --show-current); echo "$BRANCH"
   if [ "$BRANCH" = main ]; then echo "On main: the commits belong on the agent's branch, stop here."
   else git push -u origin "$BRANCH" && gh pr create --fill; fi
   ```

4. **You:** merge the PR on GitHub.
5. **Run:** `git switch main && git pull && git branch -d docs/constitution`

### Step 2. Intent

1. **Paste** this prompt into Antigravity or Claude Code, with your idea and
   slug (e.g. `csv-export`):

   ```text
   /write-intent <one or two sentences about your idea>
   Use "<slug>" as the short slug. First create the branch spec/<slug> from an
   up-to-date main; if it already exists, stop and ask me. Once I've corrected
   the intent, commit intents/<slug>.md as "intent: <slug>".
   ```

   If the command doesn't appear, start with "Use the write-intent skill to".

2. **You:** answer its questions (at most 5) and correct the intent. It
   commits on the branch `spec/<slug>`.

Shortcut: once Claude is installed
([SETUP.md step 3](SETUP.md#3-connect-claude-to-github)), merge just the
intent to `main` through a PR, and the `intent-to-spec` workflow opens a
draft spec PR for you. **Run** `gh pr checkout <number>` on it, then do step
3.2 (clarify), steps 4 and 5, and in step 6 **run** only `git push`: the PR
already exists.

### Step 3. Specify and clarify

1. **Paste** this prompt into Antigravity. Spec Kit creates
   `specs/001-csv-export/`:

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

2. **Paste** this prompt:

   ```text
   /speckit-clarify Ask me the questions that would most change the spec,
   one at a time, at most 5. Write my answers back into spec.md.
   Keep the "**Status**: Draft" line near the top of spec.md. Run `make test`:
   it lists the AC-NNN without tests and still passes; the lanes add those tests.
   Then commit the spec folder and the moved intent as "spec: <slug>".
   ```

3. **You:** answer its questions (at most 5). It commits the spec.

Older Spec Kit versions spell the commands `/speckit.specify`; this
template's version uses `/speckit-specify`.

### Step 4. Plan

1. **Paste** this prompt into Antigravity, with your tech choices:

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

2. **You:** read `plan.md` and say when it's OK. It commits.

### Step 5. Tasks and lanes

1. **Paste** this prompt into Antigravity:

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

2. When it's done, **paste** this one:

   ```text
   /speckit-analyze Check spec.md, plan.md and tasks.md against each other
   and the constitution. List gaps and contradictions only; do not fix them yet.
   Then ask me which to fix, fix those, run `make test`, and commit the spec
   folder as "tasks: <slug>". Leave spec.md's Status at Draft. Do not push.
   ```

3. **You:** pick which gaps to fix. It fixes them and commits.

### Step 6. Spec PR (gate 1)

1. **Run** the same push command as in step 1:

   ```bash
   BRANCH=$(git branch --show-current); echo "$BRANCH"
   if [ "$BRANCH" = main ]; then echo "On main: the commits belong on the agent's branch, stop here."
   else git push -u origin "$BRANCH" && gh pr create --fill; fi
   ```

2. **You:** read the four files in the PR (intent, spec, plan, tasks). Every
   acceptance criterion has an ID (`AC-001`, ...) in Given/When/Then form,
   and at least one is tagged `[abuse]`. While spec.md's Status is Draft,
   `make acceptance` only lists the AC-NNN that have no test yet, so this PR
   and the lane PRs pass; step 12 sets it to Done.
3. **Gate 1:** merge it. From here the agents build exactly what it says.
4. **Run:** `git switch main && git pull && git branch -d spec/<slug>`

### Step 7. Plan review

1. **Run:** `claude`
2. **You:** press Shift+Tab until the status line says plan mode.
3. **Paste** this prompt, with your spec folder:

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

4. **You:** agree the changes. Claude updates `plan.md` and opens a PR.
5. **You:** merge it, then type `/exit` to leave Claude Code.
6. **Run:** `git switch main && git pull`

### Step 8. Lane 0 (shared code, alone)

Lane 0 holds the models, interfaces and config every other lane needs, so it
lands first, in your project folder.

1. **Run:** `claude`
2. **Paste** this prompt with `<N>` = 0 and your spec. It creates
   `feat/001-lane0`, builds and pushes:

   ```text
   You own Lane <N> of specs/<NNN-feature-name>/tasks.md, on branch
   feat/<NNN>-lane<N>. Other agents are working on the other lanes at the same time.
   - If this folder isn't on that branch yet (Lane 0), create it from an
     up-to-date main. If this folder's git user isn't claude-agent, commit with
     `git -c user.name=claude-agent -c user.email=you+claude@example.com commit`;
     never change git config.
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

3. Do steps [11.1 to 11.7](#step-11-check-and-merge-each-lane-gate-2) here,
   in this folder and terminal: cross-check, open the PR, merge it.
4. **Run**:

   ```bash
   git switch main && git pull && git branch -d feat/001-lane0
   ```

### Step 9. Set up the lane folders

Each parallel lane gets its own folder next to your project, on its own
branch, committing as `claude-agent` and pushing as Claude's bot instead of
your login. Start with two lanes, and add a third only while your reviews
keep up. **Run**, with your spec's number and lanes:

```bash
NNN=001                                     # from specs/001-csv-export
git switch main && git pull                 # includes Lane 0 and the plan fixes
for N in 1 2; do                            # the Claude Code lanes in tasks.md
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

`AGENT_BOT=claude` pushes as Claude's own bot when you created one
([SETUP.md step 5](SETUP.md#5-give-the-agents-their-own-github-identity-before-parallel-lanes)),
and as the shared bot otherwise.

If `tasks.md` has an overflow lane for Antigravity (Lane 4), **run** this too,
so it commits as `antigravity-agent` and pushes as its own bot:

```bash
NNN=001
DIR="../$(basename "$PWD")-lane4"
git worktree add "$DIR" -b "feat/$NNN-lane4"
git -C "$DIR" config extensions.worktreeConfig true
git -C "$DIR" config --worktree user.name "antigravity-agent"
git -C "$DIR" config --worktree user.email "you+antigravity@example.com"
git -C "$DIR" config --worktree credential.https://github.com.helper ""
git -C "$DIR" config --worktree --add credential.https://github.com.helper \
  '!f() { test "$1" = get && echo username=x-access-token && echo "password=$(AGENT_BOT=antigravity uv run -q "$(git rev-parse --show-toplevel)/scripts/agent_token.py")"; }; f'
```

### Step 10. Build the lanes in parallel

1. For each Claude Code lane, open a new terminal tab in your project folder
   (in PyCharm: the **+** in the Terminal panel). **Run** (lane 1 shown):

   ```bash
   cd ../"$(basename "$PWD")"-lane1 && uv sync && claude
   ```

2. **Paste** the same prompt as in step 8, with that lane's number:

   ```text
   You own Lane <N> of specs/<NNN-feature-name>/tasks.md, on branch
   feat/<NNN>-lane<N>. Other agents are working on the other lanes at the same time.
   - If this folder isn't on that branch yet (Lane 0), create it from an
     up-to-date main. If this folder's git user isn't claude-agent, commit with
     `git -c user.name=claude-agent -c user.email=you+claude@example.com commit`;
     never change git config.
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

3. For Lane 4, open the `-lane4` folder as its own Antigravity workspace and
   **paste** this prompt:

   ```text
   You own Lane <N> of specs/<NNN-feature-name>/tasks.md on branch
   feat/<NNN>-lane<N>. Claude Code agents are building other lanes at the same time.
   Follow .agent/rules and CLAUDE.md. Only touch the files listed for Lane <N>.
   Use Planning mode: show me your plan for this lane before editing anything.
   Then for each task: test first, code, `make test`, commit naming the task id.
   If you need a file outside your lane, stop and ask me.
   Push the branch when done. Do not merge or open a PR.
   ```

   Then open a terminal
   tab in your project folder for step 11 and **run**
   `cd ../"$(basename "$PWD")"-lane4`.
4. **You:** answer when an agent stops to ask (for example, it needs a file
   outside its lane). Each one pushes its branch when done.

### Step 11. Check and merge each lane (gate 2)

Do this one lane at a time, in that lane's own terminal tab, once its agent
has pushed. The checks run in the lane's folder, because its branch lives
there.

1. Type `/clear` in Claude Code to start a fresh session (no lane is reviewed
   by the agent that wrote it). For Lane 4, **run** `claude` instead.
2. **Paste** this prompt, with the lane's number and the agent that wrote it:

   ```text
   You are in the lane's folder, on branch feat/<NNN>-lane<N>. Use the verifier
   subagent on this branch, written by <Claude Code / Antigravity>. Check: only Lane <N> files changed, every
   Lane <N> task done with a test, `make test` green on that branch, behaviour
   matches spec.md. Report each item as met or not met, with evidence. Do not edit.
   ```

3. **You:** if anything is "not met", send those items to the agent that
   wrote the lane (for Lane 4, its Antigravity workspace; otherwise type
   `/clear` and ask Claude), then go back to 11.1.
4. **Paste** this prompt. It brings the lane up to date with `main` and opens
   its PR:

   ```text
   Lane <N> is pushed and verified, and this folder is on its branch
   feat/<NNN>-lane<N>.
   1. Merge the latest origin/main into this branch, committing the merge with
      `git -c user.name=claude-agent -c user.email=you+claude@example.com`,
      run `make test`, and push.
   2. If there is a conflict, stop and show it to me. Never resolve it by
      deleting the other lane's code.
   3. Open a PR with `GH_TOKEN=$(AGENT_BOT=claude uv run -q scripts/agent_token.py) gh pr create`
      titled "<feature>: lane <N>", linking specs/<NNN-feature-name>/spec.md.
   Do not merge.
   ```

5. Type `/exit`, then **run** these to wait for the checks and read the change:

   ```bash
   gh pr checks <number> --watch
   gh pr diff <number> | less
   ```

6. **You:** if the PR touches UI, look at the screenshots comment, then
   **run** `gh pr edit <number> --add-label ui-approved`.
7. **Gate 2:** merge it on GitHub.
8. In your project folder's terminal, **run** this to remove the lane's
   folder and branch (set `N` to the lane you just merged):

   ```bash
   NNN=001; N=1
   git switch main && git pull
   git worktree remove ../"$(basename "$PWD")"-lane$N
   git branch -d "feat/$NNN-lane$N"
   ```

Merge lanes one at a time, and finish 11.1–11.8 for one lane before the next
lane's step 11.4, so each lane is brought up to date with the lanes before
it. Unfinished work can still merge behind a flag in
`src/<package>/flags.toml` (default `false`), listed in `NEXT.md`.

### Step 12. Finish the feature

1. In your project folder, **run:** `claude`
2. **Paste** this prompt. It folds every "Lane notes" section into `plan.md`,
   sets spec.md's Status to Done (from then on every AC-NNN needs its
   acceptance test) and opens a PR:

   ```text
   Every lane of specs/<NNN-feature-name>/ is merged. Create the branch
   docs/<NNN>-finish from an up-to-date main (if it exists, stop and ask me).
   Fold every "Lane notes" section into the main text of plan.md and set
   spec.md's "**Status**:" to Done. Run `make test`: it now fails if any AC-NNN
   in that spec has no acceptance test; if so, stop and list them for me.
   Commit, push and open a PR with `gh pr create`. Do not merge.
   ```

3. **You:** merge it, then type `/exit`.
4. **Run:** `git switch main && git pull`

### Step 13. Release (gate 3)

Releases run only from a tag you push, and are refused after Sunday noon
(Asia/Manila) so you're around if something breaks. **Run:**

```bash
git switch main && git pull && make test
git tag v0.1.0 && git push origin v0.1.0
gh run watch "$(gh run list --workflow release.yml --limit 1 --json databaseId -q '.[0].databaseId')"
```

The release builds the wheel once, smoke-tests it, publishes a GitHub
release and, when deploys are on ([SETUP.md step 6](SETUP.md#6-deploys-when-you-have-somewhere-to-deploy)), deploys that same file and rolls back
by itself if the smoke test fails.

### Any time

- **Bug:** in Claude Code, **paste** the [bug fix prompt](#bug-fix-claude-code).
  The failing test is committed first and never edited to make it pass.
- **End of the weekend:** **paste** the [session close prompt](#session-close-claude-code-sunday).
  Claude writes `NEXT.md` and proposes `CLAUDE.md` lines; you paste the ones
  you agree with.

---

## Part C: Other prompts

Prompts you use outside the steps of Part B. Copy each one as-is and fill in
the `<angle brackets>`.

### Bug fix (Claude Code)

```text
Bug: <what happens> when <steps>. Expected: <what should happen>.
1. Write a test that reproduces it and show me it fails. Commit only the test.
2. Fix the code. Do not change the test you just committed.
3. Run `make test` until green, then commit the fix.
4. Suggest one line for CLAUDE.md "Known pitfalls" if this could recur.
```

### Pre-PR check (Claude Code)

```text
Use the verifier subagent to review this branch against
specs/<NNN-feature-name>/spec.md and REVIEW.md. Report: acceptance criteria
met or not (one line each), Important findings, and at most 3 nits.
Then run /security-review and fix any real findings. Then push the branch
and open a PR with `gh pr create`, linking the spec.
```

### PR fix (comment on GitHub)

```text
@claude please fix this, add a test that covers it, and push to this branch.
```

### Session close (Claude Code, Sunday)

```text
Write NEXT.md for my next weekend session: what got done, what is in
progress (branch and task ids), open questions, open feature flags, and the
first command I should run next time. Then list any mistake you made more
than once this session and propose one CLAUDE.md line for each. Do not edit
CLAUDE.md yourself.
```

### Trim CLAUDE.md (Claude Code, only if you rewrite it)

```text
Rewrite CLAUDE.md to under one page with only: build/test/format commands
(make test, make fmt), the workflow rules (read specs/<feature>/spec.md and
plan.md first; update plan.md in the same commit if you diverge; failing test
first for bugs), coding conventions, and a "Known pitfalls" list. Remove
anything Claude could work out by reading the code.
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
| Issue labelled `intent` | `issue-to-intent.yml` | Drafts `intents/<slug>.md` and opens a draft intent PR |
| Tag `v*` | `release.yml` | Build once, smoke test, release, deploy |
| Daily | `monitor.yml` | CI pass-rate check; alert issue and draft intent PR at 2σ, runbook at 3σ |
| Saturdays | `rollback-drill.yml` | Rolls staging back one release, checks it, returns it; `drill` issue on failure |
| Saturdays | `indicators.yml` | Weekly `indicators` issue: Plan, Design, PR, CI, Deploy, Incident |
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
