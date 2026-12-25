---
id: scan-staged-files-before-commit-hook
title: Scan the staged files for credentials before Claude commits
category: hooks
level: project
mechanism: PreToolUse command hook on the Bash and PowerShell tools that matches git commit and runs the project's staged-file scanner
applies-when: the project's work keeps real credentials in the working tree (configs staged from a server, test environments), and the project has, or can add, a script that scans staged files for credentials
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - https://code.claude.com/docs/en/hooks#block-the-action-when-a-hook-fails
  - harvested from a user harness (2026-12-13)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-13
status: current
related:
  - block-credential-printing-hook
  - guard-hooks-fail-closed
  - deny-secret-file-reads
  - block-adding-everything-hook
---

## Practice
When Claude runs `git commit`, a hook first scans what is staged and refuses the commit if a credential (or another
value that must stay out of git, such as a production host name) is in it.

## Why
Where the work needs credentials in the working tree, `.gitignore` is the only thing between them and the history,
and one missed path is enough. A credential that reaches a pushed commit has to be replaced, because deleting it
from the file doesn't remove it from the history. A CLAUDE.md line asking to check first can be missed; a hook
runs every time.

## How
- In the project's `.claude/settings.json`, committed with the script, so teammates get it:
  a PreToolUse hook with matcher `Bash|PowerShell`, for example
  `{"type": "command", "command": "python", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/<commit-check>.py"], "onFailure": "block"}`.
- The script reads `tool_input.command` from stdin and returns at once unless it is a `git commit`, also with
  options before `commit` (`git -c <key>=<value> commit`, `git -C <path> commit`). It returns at once when nothing
  is staged (`git diff --cached --quiet`).
- Otherwise it runs the project's own scanner on the staged files and, on a finding, exits 2 with a message on
  stderr: the file, the kind of value, and the fix (unstage the file and add its exact path to `.gitignore`).
  Claude sees that message, so it must never contain the value itself.
- Ask in CLAUDE.md to stage in a command of its own before committing (no `git commit -a`, no
  `git add <file> && git commit`): the hook sees only what is staged when the command starts.
- Test it with a staged file that holds a fake credential and with a clean commit.

## Pitfalls
- It covers the commits Claude runs. A git pre-commit hook would also cover the person's own commits, but it lives
  outside the Claude harness and each clone has to install it.
- A scanner misses file types and formats it doesn't read: list what it skips, and check those files by hand.
- `git commit -a`, and `git add <file> && git commit` in one command, stage files after the hook has looked: the
  hook runs once, before any part of the command. Say in CLAUDE.md not to combine them.
