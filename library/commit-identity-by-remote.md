---
id: commit-identity-by-remote
title: Tell Claude which commit identity belongs to which remote host
category: workflow
level: global
mechanism: CLAUDE.md line at user level, narrowed by the repository's remote host
applies-when: the user commits to repositories on more than one host with different identities, such as work and personal
sources:
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-24
status: current
---

## Practice
State which author email belongs to which remote host, and have Claude check `git config user.email` before it
commits in such a repository.

## Why
A global git email that fits personal repositories gets used for work commits, which then don't link to the work
account. Fixing pushed commits is costly.

## How
"Commits to repositories whose remote is on `<work host>` are authored as `<work email>`: check
`git config user.email` first and commit with `git -c user.email=<work email> commit` when it differs. Don't
change the global config." Outside the harness, `git config --local user.email` per repository, or an
`includeIf "hasconfig:remote.*.url:..."` block in the global git config, does the same without Claude.

## Pitfalls
- The remote host is a mechanical condition, so the line doesn't conflict with personal repositories.
