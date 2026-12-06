# Workflow contracts

Guard tests in `tests/template/test_workflows.py` assert every line marked ✓.

## rollback-drill.yml (new)
- ✓ `on`: `schedule: [{cron: "0 0 * * 6"}]` and `workflow_dispatch` with **no inputs**
- ✓ `permissions`: exactly `{contents: read, actions: write, issues: write}`
- ✓ `concurrency.group: rollback-drill`
- ✓ the file text contains no `production`
- One job: checkout, then `drill.py plan`, then `drill.py run --run-id "$GITHUB_RUN_ID" --attempt "$GITHUB_RUN_ATTEMPT"` if `state == ready`
- `DEPLOY_ENABLED: ${{ vars.DEPLOY_ENABLED }}` is passed via `env`

## issue-to-intent.yml (new)
- ✓ `on: issues: types: [labeled]`; job `if: github.event.label.name == 'intent'`
- ✓ job `draft` permissions are `{contents: read, issues: read}`; no `id-token`
- ✓ job `draft`'s Claude step: `HAS_TOKEN` pattern (TPL-021), `--allowedTools` limited to `Read` of the issue file, the write-intent skill and `intents/**` plus `Write(intents/**),Edit(intents/**)`, `--setting-sources user --strict-mcp-config`, no `Bash`, `continue-on-error: true`, `timeout-minutes: 5`; no `GH_TOKEN` in its environment
- ✓ job `draft` has a `check` step between Claude and `fill` that discards any draft `publish` would refuse
- ✓ job `draft` has a `fill` step that runs when `intents/<slug>.md` is missing (no token, or Claude failed)
- ✓ job `publish`: `needs: draft`, permissions `{contents: write, pull-requests: write, issues: write}`, no `claude-code-action` step
- ✓ no `${{ github.event.issue.* }}` or `${{ github.event.label.* }}` inside `run:`; the number and actor pass via `env`
- `concurrency.group: intent-issue-${{ github.event.issue.number }}`

## indicators.yml (new)
- ✓ `on`: `schedule: [{cron: "0 2 * * 6"}]`, `workflow_dispatch`
- ✓ `permissions`: `{contents: read, issues: write, actions: read, pull-requests: read}`
- checkout with `fetch-depth: 0`

## rollback.yml (changed)
- `run-name: rollback ${{ inputs.target }} ${{ inputs.tag }}${{ inputs.drill_id && format(' drill {0}', inputs.drill_id) || '' }}`
- new optional input `drill_id` (string, default `''`), validated against `^[0-9]+-[0-9]+-(back|forward)$` when it is set, and rejected unless `target` is `staging`
- everything else unchanged (production stays the default for human use)

## deploy-staging.yml (changed)
- `run-name: deploy-staging ${{ inputs.tag }}`
- ✓ its concurrency group (`deploy-staging`) equals `rollback.yml`'s group for `target=staging` (`deploy-${{ inputs.target }}`)

## monitor.yml (changed)
- ✓ TPL-025 still holds (daily cron, same permission set)
- ✓ `concurrency: {group: monitor, cancel-in-progress: false}`, so two runs never race on the intent branch
- 3σ prompt: "Comment your diagnosis on the intent PR `${{ steps.detect.outputs.intent_pr }}`" in place of "in the issue you open"

## ci.yml, ui-review.yml (changed)
- ✓ the `pull_request` types include `ready_for_review` (ci: `[opened, synchronize, reopened, ready_for_review]`)
- TPL-020 and TPL-050 still hold
