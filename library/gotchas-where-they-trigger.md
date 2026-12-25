---
id: gotchas-where-they-trigger
title: Keep each recurring trap where it loads with the work it affects
category: context
level: project
mechanism: a Gotchas section in the skill that runs the procedure, a rules file with paths: for traps tied to certain files, a CLAUDE.md line only for traps that can bite in any task
applies-when: a project keeps recurring traps (known bugs, workarounds, silent failures) in a separate file or in memory that Claude has to remember to open
sources:
  - https://code.claude.com/docs/en/memory#path-specific-rules
  - https://code.claude.com/docs/en/skills
  - https://code.claude.com/docs/en/best-practices#keep-claude-md-short
  - harvested from a user harness (2026-11-30)
  - user suggestion (2026-11-30)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-30
status: current
related:
  - team-knowledge-in-repo
  - no-memory-duplicates-of-claude-md
---

## Practice
Put each recurring trap next to what triggers it: in the Gotchas section of the skill that runs the procedure, or
in a rules file whose `paths:` match the files it concerns. Only a trap that can bite in any task goes in CLAUDE.md.

## Why
A separate gotchas file, or a memory, is read only when Claude decides to open it, and the trap that matters is
often the one it didn't think to check. A path-scoped rule loads when Claude reads or edits a matching file, and a
skill's Gotchas section loads with the procedure, so the warning arrives when it applies and costs nothing in
other sessions.

## How
- Procedure traps: a `## Gotchas` section at the end of the skill's SKILL.md, one item per trap: the symptom, the
  cause, the fix, and when it was seen.
- File traps: `.claude/rules/<topic>.md` with `paths:` in its frontmatter, for example `"**/*.tsx"` or
  `"**/package.json"`.
- Traps that hold everywhere: one CLAUDE.md line each; keep CLAUDE.md short.
- In a shared repository these files are committed, so teammates get them too (`team-knowledge-in-repo`).

## Pitfalls
- A path-scoped rule loads when Claude reads, writes or edits a matching file, and when it views a single one with a
  Bash command such as `cat` or `head`. It doesn't load when a shell command such as `sed -i` changes the file. A trap
  that a command triggers, such as an install or a build, belongs in the skill that runs the command or in
  CLAUDE.md.
- A trap moved from memory into a rule or a skill leaves a duplicate behind: delete the memory
  (`no-memory-duplicates-of-claude-md`).
