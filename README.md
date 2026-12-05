# ai-native-sdlc-template

A GitHub template for solo, weekend Python projects built with an AI-native
SDLC: Spec Kit writes specs, Claude Code and Antigravity build in parallel
lanes, and you own three gates:

1. **Gate 1:** you approve the spec and plan (by merging the spec PR).
2. **Gate 2:** you merge each code PR.
3. **Gate 3:** you push the release tag.

Agents do everything else, inside guardrails that run on every edit, commit
and pull request.

- [Part A: Set up a new project](#part-a-set-up-a-new-project-once-about-1-hour)
- [Part B: Build a feature with Spec Kit](#part-b-build-a-feature-with-spec-kit)
- [Part C: Prompt templates](#part-c-prompt-templates)
- [Part D: Everyday commands](#part-d-everyday-commands)
- [What's inside](#whats-inside)

---

## Part A: Set up a new project (once, about 1 hour)

Commands assume macOS with Homebrew and the GitHub CLI logged in
(`brew install gh && gh auth login`).

### The quick way: one guided command

Create your repo from the template, then let the setup script walk you
through the rest:

```bash
gh repo create budget-cli --template Jomaries777/ai-native-sdlc-template --public --clone
cd budget-cli && scripts/setup.sh
```

For each step it says what it does and why, asks before changing anything,
and skips anything already done. If you stop halfway, run it again and it
continues where you left off. It covers:

1. **Tools:** installs whatever is missing (uv, gitleaks, Claude Code, Spec
   Kit) and logs `gh` in.
2. **Bootstrap:** renames the package (default: the repo name) and applies
   the GitHub settings.
3. **Bootstrap pull request:** commits on `chore/bootstrap`, opens the PR,
   watches its checks, and waits for you to merge it.
4. **Claude in GitHub:** starts Claude Code so you can run
   `/install-github-app`, then checks that the secret was saved.
5. **Optional steps:**
   - the Semgrep token;
   - the agents' GitHub App: opens the GitHub page, then asks for the IDs,
     stores the key privately and tests a token;
   - deploys: environments, URLs and `DEPLOY_ENABLED`.

Secrets are typed into `gh` or saved to files outside the repo, never printed.
To see what's done without changing anything:

```bash
scripts/setup.sh --check
```

Then go to [Part B](#part-b-build-a-feature-with-spec-kit). The manual steps
below do the same thing by hand, one bash block at a time;
[SETUP.md](SETUP.md) has more background.

### A1. Install the tools

```bash
brew install uv gh gitleaks
curl -fsSL https://claude.ai/install.sh | bash
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
gh auth login
```

Also install **Antigravity** (writes specs) and **PyCharm** (where you review
diffs). In PyCharm, add the Claude Code plugin from Settings → Plugins, and
after the bootstrap (A3) point the project interpreter at `.venv`.

Check that everything is on your PATH:

```bash
for tool in git uv gh gitleaks claude specify; do
  command -v "$tool" >/dev/null && echo "ok      $tool" || echo "MISSING $tool"
done
```

### A2. Create your repo from this template

Pick a name: lowercase letters, digits and single hyphens, e.g. `budget-cli`.

```bash
NAME=budget-cli
gh repo create "$NAME" --template Jomaries777/ai-native-sdlc-template --public --clone
cd "$NAME"
```

Use `--private` instead of `--public` if you prefer. On GitHub Free, a
private repo gets no branch ruleset, no CodeQL and no environment approvals,
so your own discipline is the only merge gate.

### A3. Run the bootstrap

```bash
scripts/bootstrap.sh "$NAME" --dry-run   # preview: changes nothing
scripts/bootstrap.sh "$NAME"
```

It renames the `app` package to your name, installs dependencies and
pre-commit hooks, runs `make test`, and applies the GitHub settings a
template can't copy: the `ui-approved` label, a `main` ruleset (PR required;
checks `lint`, `unit`, `acceptance`, `security`, `ui-review`; no force pushes
or deletion), Dependabot alerts, and CodeQL on public repos. Re-running it is
safe.

### A4. Commit the bootstrap through a pull request

`main` only accepts pull requests, so start the habit now:

```bash
git switch -c chore/bootstrap
git add -A
SKIP=plan-sync git commit -m "chore: bootstrap from template"
git push -u origin chore/bootstrap
gh pr create --fill
gh pr checks --watch     # wait for lint, unit, acceptance, security, ui-review
```

When every check is green, merge it on GitHub (gate 2), then:

```bash
git switch main && git pull && git branch -d chore/bootstrap
```

### A5. Connect Claude to GitHub

Start Claude Code in the repo and run the installer inside it:

```bash
claude
# then type:  /install-github-app
```

It stores `CLAUDE_CODE_OAUTH_TOKEN` as a repo secret. Until then, Claude's PR
review, CI triage, evals and intent-to-spec skip with a notice instead of
failing. Check it's there:

```bash
gh secret list | grep CLAUDE_CODE_OAUTH_TOKEN
```

### A6. Semgrep token (optional)

Without it, `make security` uses Semgrep's open-source rules. To use your
Semgrep account, sign in at semgrep.dev with GitHub, add the repo, create a
CI token, then:

```bash
gh secret set SEMGREP_APP_TOKEN    # paste the token when asked
```

Aikido (a free scanner that attacks your running app) is optional too; set it
up once you have a staging URL ([SETUP.md](SETUP.md) step 7).

### A7. Give the agents their own GitHub identity (before parallel lanes)

Agent lanes push as a GitHub App you own, with 1-hour tokens, never as you.

1. On GitHub: Settings → Developer settings → GitHub Apps → New GitHub App.
   Name it `<you>-agents`, untick Webhook → Active, and give it **Contents**
   and **Pull requests** read/write only. Create it, note the **App ID**,
   generate a private key (`.pem`), then install it on this repo only. The
   number at the end of the install page's URL is the **installation ID**.
2. Save the key and IDs outside the repo:

```bash
mkdir -p ~/.config/"$NAME"
mv ~/Downloads/<you>-agents.*.private-key.pem ~/.config/"$NAME"/agent.pem
chmod 600 ~/.config/"$NAME"/agent.pem
cat > ~/.config/"$NAME"/agent.json <<EOF
{ "app_id": "<APP_ID>", "installation_id": "<INSTALLATION_ID>",
  "key_path": "~/.config/$NAME/agent.pem" }
EOF
```

3. Check the token helper works (it prints a token starting with `ghs_`):

```bash
uv run -q scripts/agent_token.py | cut -c1-4
```

Never commit either file; gitleaks blocks the key if you try.

4. PRs the App opens aren't yours, so make them need your approval:
   Settings → Rules → `main` → **Require approvals: 1**, and keep the App off
   the bypass list. (Or keep 0 approvals and treat your merge click as the
   gate.) Check the current setting:

```bash
gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets" \
  -q '.[] | select(.name == "main") | .id' |
  xargs -I{} gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets/{}" \
  -q '.rules[] | select(.type == "pull_request") | .parameters.required_approving_review_count'
```

### A8. Deploys (when you have somewhere to deploy)

Every deploy stays off until you finish this step.

```bash
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)

# 1. Put your real deploy command in scripts/deploy.sh (it receives
#    staging|production and the folder holding the built wheel).
"${EDITOR:-nano}" scripts/deploy.sh

# 2. Environments: staging, and production with you as required reviewer.
gh api -X PUT "repos/$REPO/environments/staging" >/dev/null
gh api -X PUT "repos/$REPO/environments/production" --input - >/dev/null <<EOF
{"reviewers": [{"type": "User", "id": $(gh api user -q .id)}]}
EOF

# 3. Where each environment answers /health, then switch deploys on.
gh variable set STAGING_URL --body "https://staging.example.com"
gh variable set PROD_URL --body "https://example.com"
gh variable set DEPLOY_ENABLED --body true
```

Rehearse a release and a rollback once (see [Part D](#part-d-everyday-commands)),
then add the **Actions: read and write** permission to the agents' App so
Claude's `deploy` tools (`.mcp.json`) can start staging deploys and ask you
before a production rollback.

### A9. Check you're done

```bash
make test                                   # lint, unit, acceptance: all green
gh secret list                              # CLAUDE_CODE_OAUTH_TOKEN (+ SEMGREP_APP_TOKEN)
gh label list | grep ui-approved
gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets" -q '.[].name'
```

Then open Claude Code and Antigravity in the repo and type `/speckit`: the
Spec Kit commands (`/speckit-specify`, `/speckit-plan`, ...) appear in both.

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
installed (A5) the `intent-to-spec` workflow opens a draft spec PR for you.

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
    '!f() { test "$1" = get && echo username=x-access-token && echo "password=$(uv run -q "$(git rev-parse --show-toplevel)/scripts/agent_token.py")"; }; f'
done
```

Open one terminal per lane and paste [Prompt 9](#9-build-one-lane-claude-code-one-session-per-worktree)
with that lane's number:

```bash
cd ../"$NAME"-lane1 && uv sync && claude
```

Overflow work (docs, help text, small isolated tasks) can go to Antigravity
as Lane 4: create the worktree the same way with `user.name
"antigravity-agent"`, open that folder as its own Antigravity workspace and
paste [Prompt 14](#14-overflow-lane-antigravity).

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
release and, when deploys are on (A8), deploys that same file and rolls back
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
3. Open a PR with `GH_TOKEN=$(uv run -q scripts/agent_token.py) gh pr create`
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

Before a release, rehearse once with deploys on (A8): tag `v0.0.1`, tag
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
