---
id: mcp-credentials-from-environment
title: Keep MCP server tokens in environment variables, not in config files
category: mcp
level: global
mechanism: ${VAR} references in an MCP server's env, headers, url or args
applies-when: an MCP server config (user or local scope in ~/.claude.json, a project .mcp.json, Claude Desktop's config) holds a literal token, password or Authorization header
sources:
  - https://code.claude.com/docs/en/mcp
  - https://owasp.org/www-project-mcp-top-10/
verified-against: 2.1.340
verified-on: 2026-12-09
updated: 2026-11-26
status: current
---

## Practice
Keep each MCP server's token in an environment variable and refer to it as `${VAR}` in the server config. Give
each server a token limited to what it needs.

## Why
A literal token sits in a file that other tools, backups and Claude itself read, and it travels whenever the
config is copied or shared; in a project `.mcp.json` tracked in git, everyone with access to the repository has
it. A full-access token there hands over everything its owner can do.

## How
- Set the variable in the user environment yourself, not through Claude (Windows: `setx <VAR> "<value>"` in a
  terminal; macOS and Linux: the shell profile), then restart the editor and Claude Code so they inherit it.
- In the server config: `"env": {"<VAR>": "${<VAR>}"}`, or `"headers": {"Authorization": "Bearer ${<VAR>}"}`.
- User- and local-scope servers live in `~/.claude.json`. Change them with every Claude Code window closed, or
  remove and re-add the server with `claude mcp add ... -e <VAR>='${<VAR>}'`. Claude doesn't edit that file.
- Ask the token's issuer for the narrowest scope the server needs (read-only where it can be) and an expiry date.
- A token that was ever in a shared file or repository: replace (rotate) it, since the old value stays in history.

## Pitfalls
- The docs describe `${VAR}` expansion under `.mcp.json` and refer to it for user- and local-scope entries too:
  check that the server starts after the change.
- For remote servers, credential-like variable names (`ANTHROPIC_API_KEY`, `NPM_TOKEN` and similar) read as
  empty in `url` and `headers`: use a name specific to the server.
- Claude Desktop's config: check whether your version expands variables; if not, keep that file private and never
  share or commit it.
- The same token often sits in other tools as well (other coding agents' MCP configs, the git credential store):
  renew or replace it everywhere at once.
