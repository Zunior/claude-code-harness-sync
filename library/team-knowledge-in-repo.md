---
id: team-knowledge-in-repo
title: Put what the team needs in the repository, not in private auto memory
category: memory
level: project
mechanism: a section in the project CLAUDE.md that says where each kind of knowledge goes
applies-when: the project is a git repository shared with teammates
sources:
  - https://code.claude.com/docs/en/memory#claude-md-vs-auto-memory
  - https://code.claude.com/docs/en/memory#storage-location
  - https://code.claude.com/docs/en/memory#when-to-add-to-claude-md
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-24
status: current
related:
  - no-memory-duplicates-of-claude-md
---

## Practice
The project CLAUDE.md says where knowledge goes: team rules, decisions and recurring facts into the repository
(CLAUDE.md, skills, records), personal preferences into auto memory. Nothing counts as shared until it is committed
and pushed.

## Why
Auto memory is per user and per machine. A rule learned there helps one person, and teammates repeat the mistake.
The docs: add to CLAUDE.md what a new teammate would need to be productive.

## How
A short section that names the repository files for rules, decisions and recurring facts. When Claude would save a
memory that a teammate would also need, it writes the repository file instead.

## Pitfalls
- Committed content is visible to the whole team: keep personal notes and credentials out.
