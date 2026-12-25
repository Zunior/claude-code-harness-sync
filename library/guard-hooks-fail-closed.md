---
id: guard-hooks-fail-closed
title: Make guard hooks fail closed with onFailure block
category: hooks
level: either
mechanism: onFailure block on PreToolUse command, http or mcp_tool hooks
applies-when: a settings file wires a PreToolUse hook whose job is to refuse calls (destructive git, credential printing, commit scanning)
sources:
  - https://code.claude.com/docs/en/hooks#block-the-action-when-a-hook-fails
  - https://code.claude.com/docs/en/hooks#other-exit-codes
  - https://code.claude.com/docs/en/code-mode#tool-call-ran-after-a-hook-failed
  - https://code.claude.com/docs/en/permissions#precedence-among-rules-hooks-and-mods
  - https://code.claude.com/docs/en/changelog
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
related:
  - block-destructive-git-hook
  - block-credential-printing-hook
---

## Practice
Set `"onFailure": "block"` on every hook that guards tool calls, so a hook that can't start, crashes, times out or
prints invalid output blocks the call instead of letting it through.

## Why
By default a failed hook is a non-blocking error and the action goes ahead. A guard with a wrong path, a missing
interpreter or an uncaught exception silently stops guarding, and on PreToolUse a timed-out hook doesn't block
either. The docs recommend `"block"` for hooks that guard calls.

## How
```json
{"hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [
  {"type": "command", "command": "python \"$CLAUDE_PROJECT_DIR/.claude/hooks/<guard>.py\"",
   "timeout": 15, "onFailure": "block"}
]}]}}
```
- The script blocks with exit 2 and a reason on stderr, and exits 0 on every allowing path: with `"block"`, any
  other exit code blocks too.
- Inside the script, fail closed as well: when the command can't be parsed from the input, check the raw input
  instead of allowing.
- Available for command and http hooks since 2.1.295, for mcp_tool hooks since 2.1.328.

## Pitfalls
- A bug in the guard now blocks every matched call (every shell command, for a `Bash|PowerShell` matcher). Run the
  hook's tests after each change.
- No effect on Stop, SubagentStop, TaskCompleted and TeammateIdle hooks, or on async hooks.
- In Code Mode (2.1.329+) a hook that times out refuses the call by itself, but after any other failure, such as a
  missing script, the call goes on unless `onFailure` is `"block"`. When several settings files hold the same hook,
  give it the same value in each.
- An `mcp_tool` hook whose server restarts is tried again since 2.1.354, so it may run twice. Only `"block"` stops the
  call when the second try fails too.
- A plugin with a module of its own (a mod) can approve a call that a hook refused, except where managed settings, a
  `managed-mcp.json` or a Team or Enterprise login is in place. Install such plugins only from people you trust.
