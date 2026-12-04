# Runbook: roll back the last release

Trigger: the newest release's smoke test or error metric crossed 3 sigma.
This is the only runbook allowed to change production.

1. Confirm the newest release with `gh release list --limit 2` and find the
   previous tag (the one to restore).
2. Only if `DEPLOY_ENABLED` is `true` (`gh variable get DEPLOY_ENABLED`):
   run `gh workflow run rollback.yml -f tag=<previous tag> -f target=production`,
   or call the `rollback_production` tool where it exists.
3. Watch it with `gh run list --workflow rollback.yml --limit 1` until it finishes.
4. Open an issue titled "Rolled back <bad tag> to <previous tag>" with the
   evidence, the rollback run link, and an intent draft for the fix.
5. Add a LESSONS.md entry draft to the issue (guide Part 8 Gap 7). Never merge.
