---
id: no-contradictions-between-levels
title: Resolve contradictions between user-level and project instructions instead of declaring a winner
category: claude-md
level: either
mechanism: placement of CLAUDE.md lines and rules files; claudeMdExcludes in project settings
applies-when: a user-level CLAUDE.md line or rule says the opposite of a project's, or the user-level CLAUDE.md claims that project files win
sources:
  - https://code.claude.com/docs/en/memory#how-claude-md-files-load
  - https://code.claude.com/docs/en/memory#user-level-rules
  - https://code.claude.com/docs/en/memory#exclude-specific-claude-md-files
  - https://code.claude.com/docs/en/settings-reference#claudemdexcludes
  - https://code.claude.com/docs/en/settings-reference#includegitinstructions
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Practice
Keep user-level and project instructions consistent. When one project needs different behaviour, move the rule
to the projects that want it, or give the user-level rule its own rules file that the other project excludes.

## Why
All instruction files load together; none overrides another. When two of them contradict each other, Claude may
follow either one. A line such as "where the two differ, the project file wins" is a convention that Claude
Code doesn't enforce, so it doesn't make the outcome reliable.

## How
- Before adding a line at user level, check every project's harness for a rule that says the opposite.
- A rule only some projects want: put it in those projects' CLAUDE.md or `.claude/rules/`, not at user level.
- A rule most projects want: put it in its own `~/.claude/rules/<name>.md`, and in each project that must not
  get it, add an exclusion to `.claude/settings.local.json`:
  `"claudeMdExcludes": ["<absolute path to ~/.claude/rules/<name>.md>"]`. Patterns match absolute file paths, so
  keep it in the personal local file rather than a shared settings file.
- A precedence line in the user-level CLAUDE.md can stay as a hint, but don't rely on it.
- Claude Code brings instructions of its own for commits and pull requests. Where a CLAUDE.md sets different rules for
  them, turn the built-in ones off with `"includeGitInstructions": false`, or change only the closing lines with
  `attribution`. Turning them off also removes the git status that Claude gets at the start.

## Pitfalls
- The docs say exclusions apply to user, project and local memory files, but show no example for a
  `~/.claude/rules/` file. Test once that the excluded rule no longer loads in that project before relying on it.
- Managed policy CLAUDE.md files can't be excluded.
