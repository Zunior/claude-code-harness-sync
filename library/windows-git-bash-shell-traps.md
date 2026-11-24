---
id: windows-git-bash-shell-traps
title: Record the Git Bash traps of a Windows machine at user level
category: claude-md
level: global
mechanism: CLAUDE.md section at user level
applies-when: the user works on Windows and Claude uses the Bash tool (Git Bash) with a Windows-native Python
sources:
  - https://code.claude.com/docs/en/memory#choose-where-to-put-claude-md-files
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
related:
  - mixed-line-endings-check
---

## Practice
A short user-level section lists the shell traps that silently break commands on this machine.

## Why
They are facts about the machine and hold in every project. Kept in one project's memory, they get rediscovered,
at a cost, in every other project.

## How
Typical lines:
- Python is Windows-native: inside scripts and heredoc bodies use `C:/...` paths, never `/c/...`; Git Bash rewrites
  `/c/` only in arguments it passes to programs.
- A quoted heredoc whose body has an unbalanced apostrophe fails to parse: write such text with the Write tool.
- `cd` in one Bash call persists into the next: prefer absolute paths.
- A tool that answers its own prompts on stdin (an SSH wrapper answering a host-key question) swallows redirected
  input: pass the content inside the command instead, for example base64-encoded.
- Multi-file edit scripts: assert that every anchor matches exactly once before writing anything.

## Pitfalls
- Keep only traps seen on this machine.
- Delete project memories that repeat these lines (`no-memory-duplicates-of-claude-md`).
