---
id: windows-workstation-basics
title: Windows workstation basics for Claude Code
applies-when: the user works on Windows with Git Bash and PowerShell
practices:
  - windows-git-bash-shell-traps
  - mixed-line-endings-check
  - block-destructive-git-hook
optional:
  - guard-hooks-fail-closed
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Purpose
The user-level setup for a Windows machine: the shell traps and line-ending checks that hold in every project, and a
git guard that covers both shell tools. Together they stop the silent failures that Windows adds to edit and git
work.

## Notes
All members belong at user level. A project shared through git keeps its own copy of the git guard for teammates.
