---
id: no-standing-go-aheads-in-memory
title: Keep standing go-aheads for actions that can't be undone out of auto memory
category: memory
level: either
mechanism: auto memory review, with the go-ahead moved to a permission rule or removed, and a guard hook for the action
applies-when: auto memory is on, and Claude works where it can push, delete, deploy or send things
sources:
  - https://code.claude.com/docs/en/changelog
  - https://code.claude.com/docs/en/memory
  - https://code.claude.com/docs/en/permission-modes
  - https://code.claude.com/docs/en/auto-mode-config#where-the-classifier-reads-configuration
  - https://code.claude.com/docs/en/auto-mode-config#add-a-human-checkpoint
verified-against: 2.1.346
verified-on: 2026-12-14
updated: 2026-12-13
status: current
related:
  - block-destructive-git-hook
  - rule-of-two-permissions
  - permissions-hygiene
---

## Practice
Don't let auto memory hold a standing go-ahead ("always push after you commit", "you may delete the build folders")
for an action that can't be undone. If it should happen without asking, grant it where it can be seen and
reviewed: a narrow permission rule, or in auto mode an `autoMode.allow` entry in personal settings (the
classifier doesn't read `autoMode` from project settings). Otherwise remove the memory.

## Why
Since 2.1.345 Claude can again act on a go-ahead it was asked to remember, without asking each time. A memory is
context, not configuration: nobody reviews it like settings, it is per project and per machine, and the next
session may read it more broadly than it was meant. A permission rule says exactly what is allowed, sits with the
other rules, and is checked by every tool call.

## How
- Look through each project's auto memory (`/memory` opens it) for lines that grant an action: "always", "you may",
  "no need to ask", together with push, delete, deploy, send or publish.
- For each: remove it, or replace it with the narrowest rule that does the job (`Bash(git push origin <branch>)`,
  not `Bash(git push *)`), in the project's settings.
- In auto mode Claude may push to the repository it works in without asking, by default, so removing a remembered
  "always push" adds no checkpoint. For one, add `Bash(git push *)` to `permissions.ask`; it doesn't match
  `git -C <dir> push` or `git -c <key>=<value> push`, which is what the guard hook is for.
- Keep a guard hook for what must never happen without the person (`block-destructive-git-hook`): a hook holds
  whatever a memory or a rule says.

## Pitfalls
- The auto mode classifier judges an action from the person's messages, the CLAUDE.md content loaded at launch and
  the tool calls; auto memory isn't among its documented inputs, and compaction can drop an earlier approval.
  Don't count on a remembered line to allow or to stop anything.
- A go-ahead the person gives for one task is not a standing one: say so when asking Claude to remember something.
