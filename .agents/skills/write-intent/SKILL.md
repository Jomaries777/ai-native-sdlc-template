---
name: write-intent
description: Use when I describe a new feature idea, a recurring bug, or a
  monitor issue and want an intent.md written before any spec or code.
---
# Write intent

## Steps
1. Ask me up to 5 questions, one at a time, about who has the problem,
   what it costs them, and what "done" looks like. Stop early if clear.
2. Write `intents/<short-slug>.md` using the template below.
3. Keep it under one page. No solution, tech choices or code.
4. Apply the `spec-policy` skill's Escalate rule: auth, payments or personal
   data go under Open questions.
5. Show it to me and ask what to correct. Do not commit it.

## Template
# Intent: <title>
## Problem
Who has it, and what it costs them today.
## Outcome
What is true when this is done. Measurable if possible.
## Users and systems affected
## Constraints
Time (solo, weekends only), budget, tech limits.
## Out of scope
## Open questions

## After approval
Once `/speckit-specify` has created `specs/NNN-<slug>/`, move the file there:
`git mv intents/<slug>.md specs/NNN-<slug>/intent.md`
