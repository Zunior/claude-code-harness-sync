---
id: code-mode-terminal-opt-in
title: Turn on Code Mode only where it runs, and try it before keeping it
category: settings
level: global
mechanism: CLAUDE_CODE_EXPERIMENTAL_CODE_MODE in the env block of user settings, or in the shell for one session
applies-when: the user works in interactive terminal sessions (not only the VS Code panel, Claude Desktop or cloud sessions), with the native build, a supported model, no API key helper and no LLM gateway
sources:
  - https://code.claude.com/docs/en/code-mode
  - https://code.claude.com/docs/en/env-vars
  - user suggestion (2026-11-27)
  - https://code.claude.com/docs/en/code-mode#requirements
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-27
status: current
related:
  - guard-hooks-fail-closed
  - rule-of-two-permissions
---

## Practice
Code Mode is an experimental opt-in in which Claude writes JavaScript that calls its tools. Try it for one
terminal session on a task with many related tool calls first; keep it on in user settings only when most work
happens in interactive terminal sessions. Someone who mostly works in the VS Code panel or Claude Desktop turns it on
per launch from the shell profile instead.

## Why
On tasks with many related tool calls (the same change across many files, searches that need filtering, commands
run in parallel) one script replaces many separate steps. The docs make no claim about token savings, so a tip
that sells it as a token saver goes beyond them: judge it on the work. Where Code Mode doesn't run, the setting
does nothing.

## How
- One session, PowerShell: `$env:CLAUDE_CODE_EXPERIMENTAL_CODE_MODE = "1"; claude`. Bash:
  `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1 claude`. The first session asks to turn it on and restarts.
- Every new session: `"env": { "CLAUDE_CODE_EXPERIMENTAL_CODE_MODE": "1" }` in `~/.claude/settings.json`.
  Project settings files ignore the variable (a cloned repository can't turn it on), so user settings, the shell
  or a `--settings` file are the only places.
- Terminal sessions only: the VS Code panel and Claude Desktop read `~/.claude/settings.json` too, but Code Mode
  doesn't work there. To keep the variable away from them, set it per launch in the shell profile. In
  PowerShell (`$PROFILE`), with scripted `-p` runs left as they are:

  ```powershell
  function claude {
      if ($args -contains '-p' -or $args -contains '--print') { & claude.exe @args; return }
      $env:CLAUDE_CODE_EXPERIMENTAL_CODE_MODE = '1'
      try { & claude.exe @args }
      finally { Remove-Item Env:CLAUDE_CODE_EXPERIMENTAL_CODE_MODE -ErrorAction SilentlyContinue }
  }
  ```

  Bash: `claude() { CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1 command claude "$@"; }` in `~/.bashrc`. Claude Code's
  own PowerShell tool starts with `-NoProfile`, so commands Claude runs don't go through the function.
- Off: remove it, or set `0` in any of those places; a `0` in one place wins over a `1` in another. An
  organization keeps it off with `0` in managed settings.
- A subagent with an explicit `tools` list needs `REPL` in that list to use Code Mode.
- PreToolUse guard hooks that must refuse calls set `onFailure: block` (`guard-hooks-fail-closed`). They also have to
  check each part of a command: in Code Mode a `git push` can reach the hook as `cd '<folder>' && git push`.

## Pitfalls
- Doesn't run in the VS Code panel, Claude Desktop, cloud sessions, background jobs or Remote Control. Check
  where the user's sessions actually run before proposing it.
- The docs list only an interactive `claude` session in a terminal. The changelog has fixed Code Mode in `claude -p`
  and the Agent SDK too, so a variable set for the whole shell can reach scripts: set it where the interactive
  sessions start.
- Requirements: version 2.1.323 or newer and the native build; a supported model (the docs list them); no API key
  helper; no gateway; not on Claude for Government or in an organization with the HIPAA configuration. On Windows it
  needs Git for Windows, and scripts' shell commands run in Git Bash.
- A session started in Code Mode can be resumed only with Code Mode on: turning it off later strands those
  sessions.
- Only shell commands are sandboxed; the script and its file, web and MCP calls run outside the sandbox. In auto
  mode the classifier reviews the script, not each call. Permission rules and PreToolUse hooks still apply to each
  tool under its usual name. An `ask` rule on `REPL` asks before each script, but the prompt doesn't show the code:
  press `Ctrl+O` and expand the **Code** row to read it first.
- Experimental: it may change or be removed in any release, and recent releases carry many Code Mode fixes.
  Re-verify this entry whenever the changelog mentions Code Mode.
