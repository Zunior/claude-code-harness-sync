---
id: codex-mirror-entrypoints
title: Keep one skill source when other coding agents need the same skills
category: skills
level: project
mechanism: thin entrypoints in the other agent's skill folder that load the .claude/skills source
applies-when: the project keeps skills for another coding agent next to .claude/skills
sources:
  - https://code.claude.com/docs/en/skills
  - harvested from a user harness (2026-11-24)
  - https://code.claude.com/docs/en/memory#agents-md
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Practice
Each skill lives once, in `.claude/skills/<name>/`. The other agent's folder holds a short entrypoint that points
to it, and the project CLAUDE.md says that adding or renaming a skill also means adding the entrypoint and updating
every file that lists the skills.

## Why
Copies drift apart. One source plus a written rule keeps the agents in step.

## How
Entrypoint: frontmatter `name` and `description`, body "Read and follow `.claude/skills/<name>/SKILL.md`". After a
change, grep the files that list the skills.

The instruction file works the same way: keep the shared rules in `AGENTS.md` and import it from CLAUDE.md with a
line `@AGENTS.md`. On Windows use the import, not a symlink. Where there is no CLAUDE.md in the folder or above it,
Claude Code reads `AGENTS.md` by itself (since 2.1.277).

## Pitfalls
- Claude Code features in the source (frontmatter such as `disable-model-invocation`, skill hooks) don't carry over
  to the other agent.
