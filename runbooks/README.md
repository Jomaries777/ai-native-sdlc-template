# Runbooks

Pre-approved procedures the monitor may run at 3 sigma (`bands.yaml`,
guide Part 8 Gap 1). Each is short and exact; Claude follows it and nothing
else. Changes arrive as PRs you merge. Only `rollback-last-release` may touch
production, because it restores a known-good release.

When you dismiss an alert on Friday, note why in the issue. If you dismiss the
same alert twice, widen that band in `bands.yaml`.
