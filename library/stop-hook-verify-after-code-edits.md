---
id: stop-hook-verify-after-code-edits
title: Send a turn back once when code was edited but no check ran
category: hooks
level: project
mechanism: Stop command hook
applies-when: the project has a fast narrow check (compile, typecheck, one focused test) that should run after code edits
sources:
  - https://code.claude.com/docs/en/hooks#stop
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
---

## Practice
A Stop hook looks at the turn: when code files were edited and no build or typecheck command ran after the last
edit, it blocks the stop once, with a message that names the narrow check to run.

## Why
"It compiles" is easy to claim. The hook makes the check a habit without another CLAUDE.md line.

## How
The script reads the transcript path from stdin, looks for edits to the given file types and for a later shell
command that matches the check, and blocks with a reason that names the check. Check `stop_hook_active` so it
sends the turn back only once. Name the narrow check, never the full test suite.

## Pitfalls
- `onFailure` has no effect on Stop hooks.
- Without the `stop_hook_active` check the hook can loop.
