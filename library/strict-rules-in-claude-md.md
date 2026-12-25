---
id: strict-rules-in-claude-md
title: Put rules that must hold every time in CLAUDE.md, not in auto memory
category: memory
level: either
mechanism: a CLAUDE.md line or a rules file for the rule itself, with auto memory keeping only the background
applies-when: auto memory holds corrections or preferences written as rules ("always", "never", "must"), and no CLAUDE.md, rules file or hook says the same
sources:
  - https://code.claude.com/docs/en/memory#claude-md-vs-auto-memory
  - https://code.claude.com/docs/en/memory#how-it-works
  - https://code.claude.com/docs/en/changelog
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - no-memory-duplicates-of-claude-md
  - team-knowledge-in-repo
  - turn-repeated-corrections-into-checks
  - no-standing-go-aheads-in-memory
---

## Practice
A correction that has to hold every time moves from auto memory into CLAUDE.md or a rules file. The memory keeps the
background (why, when it came up) or goes away.

## Why
Since 2.1.348 the memory index is no longer given to Claude as instructions to follow exactly; the changelog says to put
strict rules in CLAUDE.md. A rule that lives only in a memory therefore gets followed less reliably than it reads. The
index also loads only up to its first 200 lines or 25 KB, whichever comes first, so a rule further down is never seen.

## How
- Go through the memories (`/memory`) for lines that must hold every time. A preference, a lesson or a fact about the
  project can stay where it is.
- Move the rule to where it applies: `~/.claude/CLAUDE.md` when it is about the person or the machine, the project's
  CLAUDE.md when it is about the project, a rules file with `paths:` when it concerns certain files.
- Write it as one plain line there, and cut the memory to what the line doesn't say, or delete the memory with its line
  in the index.
- Asking Claude to "remember" something saves a memory. For a rule, ask it to add the line to CLAUDE.md.
- What must never happen, whatever Claude decides, needs a hook or a deny rule: CLAUDE.md is context too, not
  enforcement (`turn-repeated-corrections-into-checks`).

## Pitfalls
- Moving every memory over makes CLAUDE.md long, and then its rules get missed as well. Move only what is strict.
- Only the changelog says that memory is followed less strictly; the memory page calls both CLAUDE.md and auto memory
  context.
- Since 2.1.354 Claude Code warns at the start when the index is over its limit.
