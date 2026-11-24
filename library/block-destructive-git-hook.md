---
id: block-destructive-git-hook
title: Block destructive git commands with a PreToolUse hook
category: hooks
level: either
mechanism: PreToolUse command hook on the Bash and PowerShell tools
applies-when: Claude runs git in the user's repositories through the Bash or PowerShell tool
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
related:
  - guard-hooks-fail-closed
---

## Practice
A hook refuses git commands that discard work (`reset --hard`, `clean -f`/`-fd`, `branch -D`, `checkout .`,
`restore .`), and optionally `push`, before they run.

## Why
A CLAUDE.md line can't stop a command. These commands lose uncommitted work or rewrite history with no undo. When
one is really needed, the user turns the hook off on purpose.

## How
- Matcher `Bash|PowerShell`: on Windows Claude uses both tools.
- The script reads `tool_input.command` from the JSON on stdin, matches the patterns, and exits 2 with the reason
  on stderr. Without a JSON parser it scans the raw input rather than allowing.
- At user level it covers every project. A project shared through git keeps its own copy for teammates; both copies
  run, which is harmless.
- Combine with `guard-hooks-fail-closed`.

## Pitfalls
- Pattern matching is a guard against accidents, not a security boundary: an alias or a script bypasses it.
- Decide per level whether `push` is blocked, for example blocked in a project where every push starts a pipeline,
  allowed elsewhere.
- Keep only the wired copy. An old copy next to it (`.bak`) gets mistaken for the live one.
