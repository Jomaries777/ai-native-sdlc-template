# Intent: AI-native SDLC template repository

Status: **APPROVED — gate 1, 2026-12-04**
Source: *Weekend AI-native SDLC beginner setup guide* (Dec 1, 2026), based on
Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).

## Problem
Every new weekend project means redoing Weekend 1–7 of the guide by hand:
copying the Makefile, CLAUDE.md, hooks, CI workflows, skills, review rules and
release pipeline, then fixing the typos and version drift each time. That is
roughly 4–7 weekends of setup before the first feature ships, and each copy
ends up slightly different, so the guardrails can't be trusted to behave the
same across projects.

## Outcome
- A public GitHub repository, marked as a **template**, that holds every
  file the guide asks you to commit.
- "Use this template" → run one bootstrap command → `make test` is green and
  all four CI checks (`lint`, `unit`, `acceptance`, `security`) pass on the
  first push, **with no code edits**.
- The things GitHub does not copy from a template (labels, branch ruleset,
  template flag) are applied by one script; the things that need a human
  (secrets, GitHub App, Semgrep, Aikido) are a short, ordered checklist.
- Target: a new project goes from "Use this template" to ready-for-first-intent
  in **under 30 minutes** instead of several weekends.

## Users and systems affected
- **Me** (solo developer), creating new Python projects from the template.
- **Agents**: Claude Code (lanes 0–3, verifier), Antigravity (specs, overflow
  lane), Junie (bulk lane). Each must find its rules/skills in the template.
- **GitHub**: repository, Actions, rulesets, labels, environments.

## Constraints
- Solo, weekends only; built in small PRs (under ~400 lines each).
- Free tiers: GitHub Free (public repo: free Actions minutes, CodeQL,
  environment protection rules), Semgrep Team free tier, Aikido free plan.
- Public means everything committed is world-readable, and pull requests
  from forks must never reach secrets or Claude-token workflows.
- Python 3.12+, uv, Spec Kit, Claude Code, Antigravity, PyCharm, Junie.
- No secrets or personal identifiers committed to the template.
- The template must stay *inert* until configured: no workflow may fail or try
  to deploy just because a secret or deploy target isn't set yet.

## Out of scope
- Any application feature code (the template ships an empty-but-tested package).
- Creating the GitHub App, secrets, Semgrep/Aikido accounts on my behalf.
- Non-Python stacks, monorepos, cookiecutter/copier-style generators.
- Actually deploying anywhere (deploy steps stay as switched-off placeholders).

## Decisions (answered 2026-12-04)
1. Repository: `ai-native-sdlc-template`, **public**, marked as a template.
2. Scope: all of Parts 1–8, delivered as 4 phased PRs.
3. Optional pieces included: UI gate (Playwright + `ui-review`) and the
   deploy MCP server + staging workflow (inert until enabled).
4. Placeholder package name: `app`.
