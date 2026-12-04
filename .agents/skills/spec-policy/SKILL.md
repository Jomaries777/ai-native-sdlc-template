---
name: spec-policy
description: Use when writing or reviewing an intent, spec.md or plan.md.
---
Apply `.claude/claude-security-guidance.md` to the spec:
- For every input, state its source, type, limits and what happens when it's invalid.
- Number every acceptance criterion `AC-NNN` in Given/When/Then form.
- Add at least one abuse-case acceptance criterion, tagged [abuse],
  e.g. "AC-004 [abuse]: Given a filename containing ../, then it is rejected."
- Name any personal data stored, why, and how long it's kept.
- Put auth, payments or personal data under Open questions; don't decide them alone.

`make acceptance` fails if a spec has no `[abuse]` criterion or an `AC-NNN`
has no test in `tests/acceptance/`.
