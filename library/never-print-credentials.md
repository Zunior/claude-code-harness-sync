---
id: never-print-credentials
title: Tell Claude never to print credential values
category: claude-md
level: global
mechanism: CLAUDE.md line at user level
applies-when: the user works with tokens, passwords, MCP server configs or env files on this machine
sources:
  - https://code.claude.com/docs/en/security#working-with-sensitive-code
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
related:
  - block-credential-printing-hook
  - permissions-hygiene
---

## Practice
One user-level line: never print credentials; read configuration files with values masked; test that a variable
is set instead of echoing it.

## Why
It covers every project, including those without a guard hook, and also reads that a shell hook doesn't see
(the Read tool, MCP server configs).

## How
In `~/.claude/CLAUDE.md`: "Credentials (MCP server config, env files, tokens, passwords): never print them. Read
config files with values masked, and test that a variable is set instead of echoing it." Projects that use secrets
in shell commands add `block-credential-printing-hook`.

## Pitfalls
- Text asks, it doesn't enforce.
- A permission allow rule that contains a credential keeps it in plain text in a settings file
  (`permissions-hygiene`).
