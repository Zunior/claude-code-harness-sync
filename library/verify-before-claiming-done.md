---
id: verify-before-claiming-done
title: Treat an unverified done as a claim
category: claude-md
level: global
mechanism: CLAUDE.md line at user level; shared repositories keep their own copy
applies-when: the user works with plans, subagents or work that spans sessions, where earlier results get repeated
sources:
  - https://code.claude.com/docs/en/best-practices
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Practice
A ticked plan step, a subagent's report, a memory or a summary from an earlier session is a claim. Re-run the
command that proves it before repeating it as done, or say that it is unverified.

## Why
Stale states get repeated with confidence, and a subagent's mistakes come back in the same tone as its findings.

## How
One line in `~/.claude/CLAUDE.md`. Projects shared through git keep their own copy for teammates. The line can ask
for the proof as well: the command that was run and what it printed.

## Pitfalls
- Phrase it as what to do (re-run, or say unverified), not as distrust in general, or Claude re-checks everything.
