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
  - https://code.claude.com/docs/en/changelog
verified-against: 2.1.340
verified-on: 2026-12-09
updated: 2026-12-09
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
- 2.1.340 changed how the Bash tool treats backslashes ("to match Git Bash"), yet on 2.1.340 a doubled backslash
  still arrived as a single one, in single quotes, quoted heredocs and program arguments alike (Windows 11,
  2026-12-09). Re-test with one harmless `printf` before writing or dropping a note about it. In scripts, build the
  character in code (`chr(92)` in Python) or use forward slashes.
- Delete project memories that repeat these lines (`no-memory-duplicates-of-claude-md`).
