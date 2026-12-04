# Setting up a repo created from this template

Do these in order. Steps 1–3 take about 10 minutes; the rest can wait until
the weekend the guide introduces them. Commands assume macOS with Homebrew.

## 1. Tools on your machine (once)
```bash
brew install uv gh gitleaks
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
gh auth login
```
Also install Claude Code, Antigravity and PyCharm (guide Part 1).

## 2. Bootstrap the new repo
After "Use this template" on GitHub and cloning it:
```bash
scripts/bootstrap.sh <new-name>
```
`<new-name>`: lowercase letters, digits and hyphens, e.g. `budget-cli`.
It renames the `app` package, installs dependencies and pre-commit hooks,
runs `make test`, and applies GitHub settings that templates don't copy:
the `ui-approved` label, a `main` ruleset (PR required; checks `lint`,
`unit`, `acceptance`, `security`, `ui-review`; no force pushes or deletion),
Dependabot alerts, and CodeQL default setup if the repo is public.
Re-running it is safe. Then commit on a branch and open a PR:
```bash
git switch -c chore/bootstrap
git add -A && SKIP=plan-sync git commit -m "chore: bootstrap from template"
```

## 3. Claude in GitHub (guide Part 3, Step 1)
In Claude Code, run `/install-github-app`. It stores `CLAUDE_CODE_OAUTH_TOKEN`
as a repo secret. Until then, `claude-review` skips without failing.

## 4. Semgrep (optional, guide Part 5)
Sign in at semgrep.dev with GitHub, add the repo, create a CI token and save
it as the repo secret `SEMGREP_APP_TOKEN`. Without it, `make security` uses
Semgrep's open-source rules.

## 5. Agent identity: GitHub App (guide Part 4b, Step 0)
Create `<you>-agents` (Contents and Pull requests read/write only), save its
key to `~/.config/<new-name>/agent.pem` (`chmod 600`) and its IDs to
`~/.config/<new-name>/agent.json`. Never commit either file.

## 6. Production (guide Parts 3 and 7)
- Settings → Environments → `production`: add yourself as a required reviewer
  (available on public repos; on a private repo on GitHub Free, your tag push
  is the only release gate).
- Repo variable `PROD_URL` (for the smoke test) and `DEPLOY_ENABLED=true`
  only once a deploy command exists.

## 7. Aikido (optional, guide Part 5)
Free plan, this repo only, staging URL as the one domain, code/dependency/
secret scanners off. Never point it at production.

## Notes
- Windows without symlinks: copy `.agents/skills/<name>` into `.claude/skills/`.
- If the repo becomes private: CodeQL and environment protection rules stop
  working on GitHub Free; turn CodeQL off in Settings → Code security.
- `tests/template/` checks that the template's guardrails still work. Keep it,
  or delete it once you've customised the guardrails.
