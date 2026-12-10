---
id: learnings-file
title: Keep a hand-written learnings file that Claude updates after corrections
category: memory
level: either
mechanism: a learnings.md file, plus a CLAUDE.md line telling Claude to read it at start and add to it after corrections
applies-when: not for new setups; auto memory does this natively
sources:
  - https://code.claude.com/docs/en/memory
  - https://code.claude.com/docs/en/memory#storage-location
  - https://code.claude.com/docs/en/memory#import-additional-files
  - user suggestion (2026-11-28)
  - user suggestion (2026-11-30)
verified-against: 2.1.332
verified-on: 2026-11-30
updated: 2026-11-30
status: superseded
superseded-by: "native: auto memory"
related:
  - team-knowledge-in-repo
---

## Practice
Superseded. Claude Code's auto memory saves corrections and preferences per project and loads its index at every
session start, which is what a hand-made learnings file was for.

## Why
The docs describe auto memory as "notes Claude writes itself based on your corrections and preferences". It is on
by default in local sessions and loads the first 200 lines or 25KB of `MEMORY.md` at session start. A separate
learnings file imported from CLAUDE.md costs context in every session, and the two drift apart.

## How
- Personal lessons: leave auto memory on (`/memory` shows its entries and turns it on or off). After a correction
  that matters, say "remember ..." so it is saved.
- Lessons the team needs: auto memory is machine-local, so they go into a committed repository file instead
  (`team-knowledge-in-repo`).

## Pitfalls
- The old form was a `learnings.md` that CLAUDE.md told Claude to read at start and append to. Where a project has
  one, move personal entries to auto memory and team entries to the project's CLAUDE.md or its knowledge file.
- Auto memory decides what is worth keeping; it doesn't save after every correction.
- A larger form of the same idea, a hand-built memory folder with its own index and topic files that each
  project's CLAUDE.md tells Claude to "read first", is covered too: auto memory already keeps an index (loaded at
  start) plus topic files (read when needed), and `autoMemoryDirectory` moves its folder. Facts for every project
  go in the user-level CLAUDE.md, or in a file it imports with `@~/...`, which loads at launch instead of relying
  on Claude to open it.
