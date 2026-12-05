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

Keep Spec Kit's `**Status**: Draft` line at the top of spec.md. The status goes
Draft → (Approved, Building, optional) → Done; the PR after the last lane sets Done.

`make acceptance` fails if a spec has no `[abuse]` criterion, has a Status other
than those four, or is Done (or has no Status line) with an `AC-NNN` that has
no test in `tests/acceptance/`. Before Done it only lists the missing tests.
