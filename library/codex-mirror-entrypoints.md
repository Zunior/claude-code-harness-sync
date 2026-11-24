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
verified-against: 2.1.331
verified-on: 2026-11-24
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

## Pitfalls
- Claude Code features in the source (frontmatter such as `disable-model-invocation`, skill hooks) don't carry over
  to the other agent.
