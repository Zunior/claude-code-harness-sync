---
id: no-memory-duplicates-of-claude-md
title: Delete project memories that repeat a CLAUDE.md or a rules file
category: memory
level: either
mechanism: auto-memory files and their MEMORY.md index lines
applies-when: a project's auto memory holds entries whose content a user-level or project CLAUDE.md, or a project rules file, already states
sources:
  - https://code.claude.com/docs/en/memory#how-it-works
  - https://code.claude.com/docs/en/memory#path-specific-rules
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-30
status: current
related:
  - team-knowledge-in-repo
  - gotchas-where-they-trigger
  - strict-rules-in-claude-md
---

## Practice
When a fact moves into a CLAUDE.md or a rules file (often by lifting it to the user level, or into a path-scoped
rule), delete the memory that held it and its MEMORY.md line. Keep a memory only for details that those files
don't carry.

## Why
The first 200 lines or 25 KB of MEMORY.md load in every session, next to CLAUDE.md, so a rule kept in both costs
context twice. Two copies of one rule also drift apart, and the memory copy can contradict a rule that was
corrected later.

## How
Compare each memory with the CLAUDE.md files at both levels and the project's `.claude/rules/` files. Fully
covered: delete the file and its index line. Partly covered: keep it, or trim it to what is left.

## Pitfalls
- Other memories may link to the deleted one; a dangling link is harmless.
- Check the index file's line endings before editing it.
