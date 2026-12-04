# Runbook: quarantine flaky tests

Trigger: `ci_pass_rate_main` crossed 3 sigma (`bands.yaml`).

1. List the last 30 `ci.yml` runs on main: `gh run list --workflow ci.yml --branch main --limit 30 --json databaseId,conclusion,headSha`.
2. A test is flaky if it failed in one run and passed on a rerun or the next run
   of the same commit. Read failures with `gh run view <id> --log-failed`.
3. If no test is flaky (the failures are real), stop: open an issue titled
   "Monitor: CI failures are not flaky" with an intent draft and the evidence.
4. Otherwise, on a new branch `quarantine/<date>`, mark each flaky test
   `@pytest.mark.skip(reason="quarantined <date>, see #<issue>")`.
5. Open one issue per test ("Fix flaky test <name>") and a PR titled
   "quarantine: <tests>" that links them.
6. Never touch production, workflows, or any non-test file. Never merge.
