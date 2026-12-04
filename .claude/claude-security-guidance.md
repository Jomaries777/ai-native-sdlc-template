# Security guidance for app

## Threat model
Solo-maintained Python app. Untrusted input: CLI arguments, uploaded or named
files, HTTP requests, external API responses. Secrets: API keys in env vars only.
The repository may be public: anything committed is world-readable.

## Rules
- Validate every external input at the boundary (pydantic or explicit checks).
- Secrets only from environment variables; never in code, logs, errors or tests.
- Parameterised SQL only; never build queries with string formatting.
- yaml.safe_load only; never pickle or eval untrusted data.
- File paths: resolve them and confirm they stay inside the allowed directory.
- Subprocesses: pass argument lists, never `shell=True` with untrusted input.
- Log no personal data.
- GitHub Actions: pass untrusted values (`inputs`, PR titles, branch names) through
  `env:`, never `${{ }}` inside `run:`; never check out fork code in a job that has
  secrets or write permissions.

## Escalate
Auth, payments or personal data: list as an open question; don't decide alone.
