# Set up a new project from this template

Do this once per project (about an hour). Commands assume macOS with Homebrew
and the GitHub CLI logged in (`brew install gh && gh auth login`). When
you're done, build your first feature with
[README Part B](README.md#part-b-build-a-feature-step-by-step).

- [The quick way: one guided command](#the-quick-way-one-guided-command)
- [1. Install the tools](#1-install-the-tools)
- [2. Create the repo and bootstrap it](#2-create-the-repo-and-bootstrap-it)
- [3. Connect Claude to GitHub](#3-connect-claude-to-github)
- [4. Semgrep token (optional)](#4-semgrep-token-optional)
- [5. Give the agents their own GitHub identity](#5-give-the-agents-their-own-github-identity-before-parallel-lanes)
- [6. Deploys](#6-deploys-when-you-have-somewhere-to-deploy)
- [7. Aikido (optional)](#7-aikido-optional)
- [8. Check you're done](#8-check-youre-done)
- [Notes](#notes)

## The quick way: one guided command

Create your repo from the template, then let the setup script walk you
through the rest:

```bash
gh repo create budget-cli --template Jomaries777/ai-native-sdlc-template --public --clone
cd budget-cli && scripts/setup.sh
```

For each step it says what it does and why, asks before changing anything,
and skips anything already done. If you stop halfway, run it again and it
continues where you left off. It covers steps 1 to 6 below:

1. **Tools:** installs whatever is missing (uv, gitleaks, Claude Code, Spec
   Kit) and logs `gh` in.
2. **Bootstrap:** renames the package (default: the repo name), applies the
   GitHub settings, then commits on a branch, opens the PR, watches its
   checks and waits for you to merge it.
3. **Claude in GitHub:** starts Claude Code so you can install the Claude
   GitHub app, then checks that its secret was saved.
4. **Optional steps:**
   - the Semgrep token;
   - the agents' GitHub App: opens the GitHub page, then asks for the IDs,
     stores the key privately and tests a token;
   - deploys: environments, URLs, and switching deploys on.

Secrets are typed into `gh` or saved to files outside the repo, never printed.
To see what's done without changing anything:

```bash
scripts/setup.sh --check
```

The steps below do the same thing by hand, one bash block at a time.

## 1. Install the tools

```bash
brew install uv gh gitleaks
curl -fsSL https://claude.ai/install.sh | bash
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
gh auth login
```

Also install **Antigravity** (writes specs) and **PyCharm** (where you review
diffs). In PyCharm, add the Claude Code plugin from Settings → Plugins, and
after the bootstrap (step 2) point the project interpreter at `.venv`.

Check that everything is on your PATH:

```bash
for tool in git uv gh gitleaks claude specify; do
  command -v "$tool" >/dev/null && echo "ok      $tool" || echo "MISSING $tool"
done
```

If `claude` or `specify` is missing right after installing, run
`uv tool update-shell` and open a new terminal.

## 2. Create the repo and bootstrap it

### Create your repo from the template

Pick a name: lowercase letters, digits and single hyphens, e.g. `budget-cli`.

```bash
NAME=budget-cli
gh repo create "$NAME" --template Jomaries777/ai-native-sdlc-template --public --clone
cd "$NAME"
```

Use `--private` instead of `--public` if you prefer. On GitHub Free, a
private repo gets no branch ruleset, no CodeQL and no environment approvals,
so your own discipline is the only merge gate.

### Run the bootstrap

```bash
scripts/bootstrap.sh "$NAME" --dry-run   # preview: changes nothing
scripts/bootstrap.sh "$NAME"
```

It renames the `app` package to your name, installs dependencies and
pre-commit hooks, runs `make test`, and applies the GitHub settings a
template can't copy: the `ui-approved`, `intent`, `indicators`, `drill` and
`monitor` labels, a `main` ruleset (PR required;
checks `lint`, `unit`, `acceptance`, `security`, `ui-review`; no force pushes
or deletion), Dependabot alerts, and CodeQL on public repos. Re-running it is
safe. On a private repo on GitHub Free it skips the ruleset and says why.

### Commit the bootstrap through a pull request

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

## 3. Connect Claude to GitHub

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

The monitor and `issue-to-intent.yml` open intent PRs with the workflow's own
token, so allow that once (Settings → Actions → General → "Allow GitHub
Actions to create and approve pull requests"). The command also keeps the
default workflow token read-only; every workflow here asks for what it needs:

```bash
gh api -X PUT "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/actions/permissions/workflow" \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true
```

Intent PRs open as **drafts**, and draft PRs need a public repo or a paid
plan. A PR opened with the workflow token starts no CI by itself: read the
intent, then click **Ready for review** to start CI.

## 4. Semgrep token (optional)

Without it, `make security` uses Semgrep's open-source rules. To use your
Semgrep account, sign in at semgrep.dev with GitHub, add the repo, create a
CI token, then:

```bash
gh secret set SEMGREP_APP_TOKEN    # paste the token when asked
```

## 5. Give the agents their own GitHub identity (before parallel lanes)

Agent lanes push as a GitHub App you own, with 1-hour tokens, never as you.

1. On GitHub: Settings → Developer settings → GitHub Apps → New GitHub App
   (for a repo owned by an organization, use the organization's Settings →
   Developer settings instead; you need to be an owner or App manager there).
   Name it `<username>-agents` (e.g. `Jomaries777-agents`; at most 34
   characters, so use a shorter prefix if yours is long), untick Webhook →
   Active, and give it **Contents**
   and **Pull requests** read/write only. Create it, note the **App ID**,
   generate a private key (`.pem`), then install it on this repo only. The
   number at the end of the install page's URL is the **installation ID**.
2. Save the key and IDs outside the repo:

```bash
NAME=$(basename "$(git rev-parse --show-toplevel)")
mkdir -p ~/.config/"$NAME"
mv ~/Downloads/*-agents.*.private-key.pem ~/.config/"$NAME"/agent.pem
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

**Second project?** App names are unique across GitHub, so reuse the Apps you
already made: on each App's page, Install App → the gear → add the new repo,
then generate a new private key and save it as above. The App ID and
installation ID stay the same. Add a suffix to a name only if someone else
already took it; the bot is then named after the new name.

**One bot per agent (optional).** With one shared App, every agent's PRs show
the same bot, and commits tell agents apart only by author name. Instead, you
can give each agent its own App named `<username>-<agent>`: `Jomaries777-claude`,
`Jomaries777-antigravity`, `Jomaries777-junie`. GitHub then shows each agent's
PRs and comments as its own bot, e.g. `jomaries777-claude[bot]` (GitHub
lowercases the name), and you can revoke one without the others. Create one
App per agent with the same settings as above, then save each one under the
agent's name:

```bash
NAME=$(basename "$(git rev-parse --show-toplevel)")
AGENT_BOT=claude                         # then antigravity, then junie
mkdir -p ~/.config/"$NAME"
mv ~/Downloads/*-$AGENT_BOT.*.private-key.pem ~/.config/"$NAME"/agent-$AGENT_BOT.pem
chmod 600 ~/.config/"$NAME"/agent-$AGENT_BOT.pem
cat > ~/.config/"$NAME"/agent-$AGENT_BOT.json <<EOF
{ "app_id": "<APP_ID>", "installation_id": "<INSTALLATION_ID>",
  "key_path": "~/.config/$NAME/agent-$AGENT_BOT.pem" }
EOF
AGENT_BOT=$AGENT_BOT uv run -q scripts/agent_token.py | cut -c1-4    # ghs_
```

Each agent asks for its own token with `AGENT_BOT=<name>`. The lanes set it for
you ([README step 9](README.md#step-9-set-up-the-lane-folders)), and the agents' rule files tell them to. An agent without
its own App falls back to the shared `agent.json`, and each bot's token is
cached separately. `scripts/setup.sh` offers this choice too.

4. PRs the agents open aren't yours, so make them need your approval:
   Settings → Rules → `main` → **Require approvals: 1**, and keep every
   agents' App off the bypass list. (Or keep 0 approvals and treat your merge click as the
   gate.) Check the current setting:

```bash
gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets" \
  -q '.[] | select(.name == "main") | .id' |
  xargs -I{} gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets/{}" \
  -q '.rules[] | select(.type == "pull_request") | .parameters.required_approving_review_count'
```

## 6. Deploys (when you have somewhere to deploy)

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

On a private repo on GitHub Free, production can't have a required reviewer,
so your tag push is the only release gate.

Rehearse a release and a rollback once
([README Part D](README.md#part-d-everyday-commands)). The Saturday
`rollback-drill.yml` needs two releases on staging before it does anything
(it skips with a notice until then): deploy two tags with `deploy-staging.yml`.
Then add the
**Actions: read and write** permission to Claude's App (or the shared one) so its
`deploy` tools (`.mcp.json`) can start staging deploys and ask you before a
production rollback.

## 7. Aikido (optional)

Aikido is a free scanner that attacks your running app. Use the free plan,
this repo only, with the staging URL as its one domain, and turn its code,
dependency and secret scanners off (CI already does those). Never point it at
production.

## 8. Check you're done

```bash
make test                                   # lint, unit, acceptance: all green
gh secret list                              # CLAUDE_CODE_OAUTH_TOKEN (+ SEMGREP_APP_TOKEN)
gh label list --limit 200 --json name -q '.[].name' | grep -cxE 'ui-approved|intent|indicators|drill|monitor'   # 5
gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets" -q '.[].name'
scripts/setup.sh --check                    # the same checks, as a summary
```

Then open Claude Code and Antigravity in the repo and type `/speckit`: the
Spec Kit commands (`/speckit-specify`, `/speckit-plan`, ...) appear in both.
Next: [README Part B](README.md#part-b-build-a-feature-step-by-step).

## Notes

- Windows without symlinks: copy `.agents/skills/<name>` into `.claude/skills/`.
- If the repo becomes private: CodeQL and environment protection rules stop
  working on GitHub Free; turn CodeQL off in Settings → Code security.
- `tests/template/` checks that the template's guardrails still work. Keep it,
  or delete it once you've customised the guardrails.
