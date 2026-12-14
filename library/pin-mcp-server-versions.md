---
id: pin-mcp-server-versions
title: Pin MCP servers started through npx or uvx to a checked version
category: mcp
level: either
mechanism: version pin in the MCP server's args (<package>@<version> for npx, <package>==<version> for uvx)
applies-when: an MCP server config starts a package through npx, bunx, pnpx or uvx without a version
sources:
  - https://code.claude.com/docs/en/mcp
  - https://owasp.org/www-project-mcp-top-10/
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-26
status: current
---

## Practice
Name an exact version in the server's arguments, and raise it on purpose after checking the new release.

## Why
Without a version the runner fetches the newest release at every start. A compromised or broken release, or one
whose tools changed after you approved them, then runs on the machine without anyone looking at it.

## How
- npx, bunx, pnpx: `"args": ["-y", "<package>@<version>"]`. uvx: `"args": ["<package>==<version>"]`.
- Find the current version with `npm view <package> version` or `pip index versions <package>`.
- In a project `.mcp.json` shared through git, the pin protects every teammate at once.
- User- and local-scope servers live in `~/.claude.json`: change them with Claude Code closed, or re-add the
  server with `claude mcp add`.

## Pitfalls
- A pinned server doesn't get fixes until the pin is raised: check for new releases now and then.
- `-y` with a pin still installs without a prompt, but only the named version.
