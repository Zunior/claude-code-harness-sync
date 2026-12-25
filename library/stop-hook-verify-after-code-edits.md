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
  - https://code.claude.com/docs/en/hooks-guide
  - user suggestion (2026-12-12)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-13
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

- Structural tests (tests that scan source files for architecture rules, with no framework start-up) are cheap
  enough for this loop: give them one test tag and name the command that compiles and runs only that tag (with
  Maven Surefire and JUnit 5, `-Dgroups=<tag>`). Drift is then caught in the turn that causes it, not in a later
  full build, which matters most where CI skips tests.
- The same hook can check for a companion change: an edit to a file that needs a second one (a persistence entity
  and its schema migration, an API and its client) in a turn that wrote no such file. Send the turn back once with
  what is missing and why the tests won't catch it (for example, tests that build the schema from the entities), so
  Claude adds the file or says why none is needed.

## Pitfalls
- `onFailure` has no effect on Stop hooks.
- Without the `stop_hook_active` check the hook can loop. Claude Code overrides a Stop hook after eight
  continuations in a row with no tool call in between (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` changes the number): a
  safety net, not the loop guard.
