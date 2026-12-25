---
id: auto-mode-trusted-environment
title: Tell auto mode which repositories, hosts and services are yours
category: permissions
level: global
mechanism: autoMode.environment in user settings, drafted with /auto-mode-setup
applies-when: the user works in auto mode, and ~/.claude/settings.json has no autoMode.environment entries, or a list in autoMode lacks "$defaults"
sources:
  - https://code.claude.com/docs/en/auto-mode-config#define-trusted-infrastructure
  - https://code.claude.com/docs/en/auto-mode-config#where-the-classifier-reads-configuration
  - https://code.claude.com/docs/en/auto-mode-config#override-the-block-and-allow-rules
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - rule-of-two-permissions
  - no-standing-go-aheads-in-memory
---

## Practice
Describe your own infrastructure to auto mode's safety check in `autoMode.environment`: where the code lives, which
domains and storage are the company's, and which systems are production.

## Why
In auto mode a second model judges each action. It uses this list to decide what counts as outside: a destination that
isn't on it may be treated as a leak, so ordinary work with an internal server gets blocked, and the usual answer, a wide
allow rule, takes the check away for everything the rule matches. The docs say that for most organizations it is the only
auto mode field to set.

## How
- Run `/auto-mode-setup`. Claude Code drafts the entries from the project and recent sessions, shows them, and writes them
  to `~/.claude/settings.json` once you accept. Read the draft before you do.
- Or by hand, in plain sentences:

  ```json
  {
    "autoMode": {
      "environment": [
        "$defaults",
        "Source control: <git-host>/<organization> and all repositories under it",
        "Trusted internal domains: *.<internal-domain>",
        "Production systems: <name of the production project or host>"
      ]
    }
  }
  ```

- Keep `"$defaults"` in every `autoMode` list you set, or the built-in entries and rules are gone from that list.
- `claude auto-mode config` prints what is in effect, `claude auto-mode defaults` the built-in part.
- Add a system when you start to use it, and take it out when you stop.

## Pitfalls
- The check reads `autoMode` from personal and managed settings only, never from a project's settings files: a copied
  repository could otherwise approve itself.
- The list says what is trusted, not what is allowed. A single action that should pass every time is an `autoMode.allow`
  entry, written as narrowly as possible.
- Don't list a place where anyone can publish, such as a public code host as a whole. Name your own organization on it.
- No passwords, tokens or addresses that carry them: the entries are plain text in a settings file and are sent to the
  model that checks.
