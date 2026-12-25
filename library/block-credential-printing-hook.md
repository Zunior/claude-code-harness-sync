---
id: block-credential-printing-hook
title: Block shell commands that would print credentials
category: hooks
level: either
mechanism: PreToolUse command hook on the Bash and PowerShell tools
applies-when: the harness mentions tokens, passwords or secret stores used in shell commands
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - https://code.claude.com/docs/en/security#working-with-sensitive-code
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
related:
  - guard-hooks-fail-closed
  - never-print-credentials
---

## Practice
A hook refuses commands whose output would put a credential into the transcript: environment dumps, printing a
variable named like `*TOKEN`, `*SECRET`, `*PASSWORD` or `*PW`, verbose HTTP clients that log the authorization
header, uncaptured secret-store reads, container inspection without a narrow format, `git credential fill`.

## Why
Whatever a command prints enters the conversation, its logs and later summaries. A CLAUDE.md line asks; a hook
enforces.

## How
- Let the safe forms through: capture into a variable (`X=$(<secret read>)`), test that it is set
  (`[ -n "$X" ]`), mask values when reading files.
- Block with exit 2 and a message that names the safe form, so Claude can retry correctly.
- Keep the patterns in the project (each project has its own secret names) with a small test suite next to the
  hook.
- Combine with `guard-hooks-fail-closed`.

## Pitfalls
- Pattern lists miss new tools: review them when the project adds a secret store.
- Match printing verbs together with secret names, not names alone, or ordinary commands get blocked.
