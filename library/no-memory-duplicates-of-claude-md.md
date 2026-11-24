---
id: no-memory-duplicates-of-claude-md
title: Delete project memories that repeat a CLAUDE.md
category: memory
level: either
mechanism: auto-memory files and their MEMORY.md index lines
applies-when: a project's auto memory holds entries whose content a user-level or project CLAUDE.md already states
sources:
  - https://code.claude.com/docs/en/memory#how-it-works
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
related:
  - team-knowledge-in-repo
---

## Practice
When a fact moves into a CLAUDE.md (often by lifting it to the user level), delete the memory that held it and
its MEMORY.md line. Keep a memory only for details that the CLAUDE.md doesn't carry.

## Why
The first 200 lines or 25 KB of MEMORY.md load in every session, and auto memory is meant to skip what CLAUDE.md
already says. Two copies of one rule also drift apart.

## How
Compare each memory with the CLAUDE.md files at both levels. Fully covered: delete the file and its index line.
Partly covered: keep it, or trim it to what is left.

## Pitfalls
- Other memories may link to the deleted one; a dangling link is harmless.
- Check the index file's line endings before editing it.
