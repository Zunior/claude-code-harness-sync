---
id: block-reads-outside-working-directories
title: Refuse file reads outside the working directories where Claude has no reason to read
category: permissions
level: either
mechanism: permissions.blockReadsOutsideWorkingDirectories in settings, with additionalDirectories in user settings for folders that must stay readable
applies-when: Claude's work in a project stays inside its working directories, and the machine keeps secrets or private data in other folders (tool configs in the home folder, credential files, other projects)
sources:
  - https://code.claude.com/docs/en/settings-reference#permissions-blockreadsoutsideworkingdirectories
  - https://code.claude.com/docs/en/settings#exceptions-to-managed-settings-precedence
  - https://code.claude.com/docs/en/permissions#where-a-pattern-anchors
  - https://code.claude.com/docs/en/settings-reference#permissions-blockwritesoutsideworkingdirectories
  - https://code.claude.com/docs/en/sandbox-reference
  - https://code.claude.com/docs/en/permission-modes
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-13
status: current
related:
  - rule-of-two-permissions
  - permissions-hygiene
---

## Practice
Set `"permissions": {"blockReadsOutsideWorkingDirectories": true}` where Claude has no reason to read outside the
project, so its file tools refuse such reads in every permission mode.

## Why
Outside the project is where private data sits: tokens in tool configs, credential files, other clients' work. A
hidden instruction in something Claude reads can ask it to open those files. Allow rules and permissive modes can
approve such reads; this setting refuses them in every mode, `bypassPermissions` included. A `true` in any settings
file applies, so a repository can turn the block on for itself but can't lift a user's `true`.

## How
- One project: `.claude/settings.json` (for the whole team) or `.claude/settings.local.json` (only you). Every
  project: `~/.claude/settings.json`.
- A folder outside that Claude must still read: list it in `additionalDirectories` in user (or managed) settings.
  Directories added only in repository settings don't count (`.claude/settings.json`, and
  `.claude/settings.local.json` unless git reports it as untracked), and no allow rule lets the file tools through.
- Remove broad read rules (`Read(//c/**)`, `Read(~/**)`) at the same time: they no longer help, and they suggest
  access that isn't there.
- What stays readable: the files Claude Code itself needs under the user's Claude folder (skills, plugins, rules,
  agents, commands, CLAUDE.md). The docs don't name the auto-memory folder or the scratchpad for reads: after
  turning the block on, check once that Claude can still open a memory file.
- `permissions.blockWritesOutsideWorkingDirectories` (2.1.314) does the same for Write, Edit and NotebookEdit. It
  doesn't cover shell commands, MCP tools or hooks.

## Pitfalls
- Without the sandbox it refuses only the file tools. Bash commands that read files, such as `cat`, ask instead, even
  in `bypassPermissions` mode, and so does a command Claude Code can't trace, also when it stays inside the project.
  The docs say this for Bash only, so keep PowerShell rules narrow as well. With the sandbox on (macOS, Linux,
  WSL2), sandboxed commands can't read the home folder and the other places that hold user files.
- A plugin that keeps its own data in the home folder, outside the user's Claude folder, can't read it under the
  block: list that folder in user-level `additionalDirectories`, or set the block per project.
- Work that reads across projects (a harness review, a search over several repositories) breaks under a user-level
  `true`: set it per project instead, or list the folders in user-level `additionalDirectories`.
