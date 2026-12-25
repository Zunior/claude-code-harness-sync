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
  - https://code.claude.com/docs/en/tools-reference#what-persists-between-commands
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-13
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
- `cd` in one Bash call carries over to the next only when the command succeeds and ends inside the project or an
  additional folder, and never in a subagent: prefer absolute paths.
- A tool that answers its own prompts on stdin (an SSH wrapper answering a host-key question) swallows redirected
  input: pass the content inside the command instead, for example base64-encoded.
- Multi-file edit scripts: assert that every anchor matches exactly once before writing anything.

## Pitfalls
- Keep only traps seen on this machine.
- Backslashes: since 2.1.340 the Bash tool treats them as Git Bash does. Re-tested on 2.1.346 (2026-12-13): two
  backslashes stay two in single quotes, quoted heredocs and program arguments, and become one in double quotes. A
  note saying they arrive halved is out of date: drop it.
- Remove any PreToolUse hook that doubles backslashes: since 2.1.341 Bash refuses most commands such a hook changed,
  and the hook can make `rm` delete the wrong files.
- Hooks receive paths with backslashes on Windows, also when they run in Git Bash.
- Delete project memories that repeat these lines (`no-memory-duplicates-of-claude-md`).
