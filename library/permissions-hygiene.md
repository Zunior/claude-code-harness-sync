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
  - https://code.claude.com/docs/en/permissions#wildcard-patterns
  - https://code.claude.com/docs/en/permissions#where-a-pattern-anchors
  - https://code.claude.com/docs/en/vs-code-settings
  - https://code.claude.com/docs/en/skills#pre-approve-tools-for-a-skill
  - harvested from a user harness (2026-11-24)
  - harvested from a user harness (2026-12-25)
  - https://code.claude.com/docs/en/permissions
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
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
- After cleaning the user level, read each project's `.claude/settings.local.json` for the same kinds of rules:
  "always allow" answers bring them back there. Look for interpreter wildcards, Read rules for the home folder or a
  whole drive, commands that read a secret store, and exact commands that print a config with its token. Drop the
  one-time exact rules first (one test run, a process id, a piece of a command): in a long list they hide the
  dangerous ones.
- An allow rule for a command that a guard hook refuses does nothing while the hook works, and lets the command
  through on the day it doesn't: remove the rule.
- additionalDirectories grants file access. A folder's skills, commands and subagents load too only when it is added
  with `--add-dir` or `/add-dir`, or listed in `.claude/settings.local.json` (since 2.1.349); its CLAUDE.md loads only
  with `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD` set. List only folders that are needed, and use `--add-dir`
  for a one-off.
- Stop the pile-up at its source: the VS Code approval card names where an "always allow" goes (all projects, the
  project, this session) and lets you switch it. Send commands that belong to one project to that project, not to
  all projects. In the CLI, saved rules go to the project's local file.
- A `*` matches any text, spaces included, and only the words before the first `*` limit the rule. A rule saved
  from a command that held a regex or glob star (`sed 's/.*//' <file>`) approves far more than that command, and
  Claude Code warns about it at every start, headless runs included. Remove such rules.
- Remove rules that print a secret (`gcloud secrets versions access`, `az keyvault secret show`, `vault read`):
  each use should ask.
- Approvals also come with skills: a skill can approve its own commands in `allowed-tools`. Read that field in the
  skills of a repository you didn't write before you start Claude Code there.
- In `~/.claude/settings.json`, `/path` in a Read or Edit rule means `~/.claude/path`. Use `~/path` or `//c/path`
  for other folders, and remove rules that point nowhere.

## Pitfalls
- Removing a rule only brings its prompt back; it never breaks anything.
- One clean-up doesn't hold while approvals keep going to all projects: check the destination on the card.
- Since 2.1.347 a rule such as `Bash(rm *)` or `Bash(sed *)` no longer covers the command when `xargs` runs it: that
  call asks, and is refused in `claude -p`.
- Since 2.1.323, "don't ask again" no longer saves a rule that looks like it holds a secret, but older rules stay
  until someone removes them.
