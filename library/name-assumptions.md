---
id: name-assumptions
title: Ask only when an open choice changes the result; otherwise state the assumption
category: claude-md
level: global
mechanism: CLAUDE.md line at user level
applies-when: the user wants fewer silent guesses without more questions, for example with auto mode or long unattended tasks
sources:
  - https://github.com/multica-ai/andrej-karpathy-skills
  - https://code.claude.com/docs/en/best-practices
  - user suggestion (2026-11-28)
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-28
status: current
related:
  - scope-to-the-request
---

## Practice
When a request leaves open a choice that would change the result, Claude asks. For smaller gaps it goes ahead and
states the assumption it made in its reply.

## Why
Silent guesses are the costly part: the user finds them only in the diff, or later. A blanket "stop and ask when
anything is unclear" rule trades that for a stream of questions and works against auto mode and unattended runs.
A named assumption keeps the work moving, and the user can correct it in one line.

## How
One line in `~/.claude/CLAUDE.md`:

> When a request leaves open a choice that would change the result, ask. For smaller gaps, go ahead and state the
> assumption in your reply.

For a task that is unclear from the start, ask Claude to interview you first (best practices, "Brainstorm with
Claude first"), or start in plan mode (`/plan`).

## Pitfalls
- Third-party guideline files often say "if something is unclear, stop and ask" and "bias toward caution over
  speed". With current models that produces many more questions; this line keeps the useful part.
- In `claude -p` and scheduled runs nobody can answer, and the line still works: Claude states the assumption.
