---
id: personal-plugins-in-local-settings
title: Enable personal plugins in user or local settings, not in shared project settings
category: plugins
level: project
mechanism: enabledPlugins in .claude/settings.local.json or ~/.claude/settings.json
applies-when: a git-tracked .claude/settings.json enables a plugin that only one person uses
sources:
  - https://code.claude.com/docs/en/settings#settings-files
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
related:
  - team-plugins-in-project-settings
---

## Practice
The shared `.claude/settings.json` enables only the plugins the team uses. A personal plugin goes into
`.claude/settings.local.json` (this project only) or user settings (every project).

## Why
Shared settings reach every teammate. A plugin whose marketplace is declared only in one person's user settings
can't be resolved for anyone else.

## How
Move the `enabledPlugins` entry to the other file. Settings files merge, and the local file wins over the shared
one.

## Pitfalls
- `false` in the local file is also how one person turns off a team plugin for themselves.
- A plugin the whole team needs is the opposite case: see `team-plugins-in-project-settings`.
