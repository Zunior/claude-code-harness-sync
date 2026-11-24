---
id: permissions-hygiene
title: Keep permission allow lists and additional directories current
category: permissions
level: either
mechanism: permissions.allow and permissions.additionalDirectories in settings files
applies-when: a settings file holds many exact-command allow rules saved from approval prompts, or additionalDirectories entries
sources:
  - https://code.claude.com/docs/en/permissions#manage-permissions
  - https://code.claude.com/docs/en/permissions#additional-directories-grant-file-access-not-configuration
  - https://code.claude.com/docs/en/security#working-with-sensitive-code
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
related:
  - never-print-credentials
---

## Practice
Now and then remove allow rules that were one-time approvals (an exact long command, a path inside a deleted
session folder), every rule that holds a credential literal, and additionalDirectories entries that no longer
exist or concern only one project. Keep short wildcard rules for commands that recur.

## Why
Approvals saved from prompts pile up (an IDE approval card can save them to user settings). Exact rules never match
again but make review harder; a credential inside a rule sits in plain text in a settings file; a project folder in
user-level additionalDirectories gives every project prompt-free file access to it.

## How
- `/permissions` lists every rule with the file it comes from; remove rules there, or edit the JSON and validate it.
- Rules for one project go into that project's `.claude/settings.local.json`.
- additionalDirectories grants file access only (no skills, no CLAUDE.md): list only folders that are needed, and
  use `--add-dir` for a one-off.

## Pitfalls
- Removing a rule only brings its prompt back; it never breaks anything.
- Since 2.1.323, "don't ask again" no longer saves a rule that looks like it holds a secret, but older rules stay
  until someone removes them.
