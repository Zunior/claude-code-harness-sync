---
id: deny-unwanted-mcp-servers
title: Deny an MCP server you never want loaded instead of noting it in memory
category: mcp
level: global
mechanism: deniedMcpServers in user settings
applies-when: the user removed an MCP server and wants it never to load again, from any source
sources:
  - https://code.claude.com/docs/en/settings-reference#deniedmcpservers
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
---

## Practice
Add the server to `deniedMcpServers` in `~/.claude/settings.json`.

## Why
A memory note ("don't call X") only asks. The server can come back through a plugin, a project `.mcp.json` or a
re-add, and then loads its tools. The denylist stops it from loading.

## How
`"deniedMcpServers": [{"serverName": "<name>"}]`. Entries from every settings file merge into one list.

## Pitfalls
- The name must match the server's configured name.
- Since 2.1.330 a name entry for a claude.ai connector hides only that named connector; to block every connector
  at the same address, deny its exact URL.
