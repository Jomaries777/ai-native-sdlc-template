# Review rules

## Passes (in this order)
1. Bugs: logic errors, unhandled errors, edge cases, missing tests
2. Security: secrets, injection, unsafe input, risky dependencies
   (apply `.claude/claude-security-guidance.md`)
3. Spec match: does the code do what `specs/<feature>/spec.md` says, and nothing extra?
   Every `AC-NNN` has a test in `tests/acceptance/`?

## Severity
- Important: wrong behaviour, security risk, missing test for new logic
- Nit: naming, style, small refactors

## Limits
- At most 3 nits per PR. Skip anything ruff already enforces.
- Ignore: uv.lock, generated files, specs/ wording, `.specify/`, `.agents/skills/speckit-*`
- Comment only; never push commits.
