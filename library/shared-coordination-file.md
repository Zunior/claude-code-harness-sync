---
id: shared-coordination-file
title: Coordinate parallel sessions through a shared in-progress file
category: workflow
level: project
mechanism: a markdown file that every session reads at start and updates with its task, the files it touches and its status, plus CLAUDE.md lines telling Claude to keep it current
applies-when: not for new setups; worktrees separate the files, and agent teams share a task list with locking
sources:
  - https://code.claude.com/docs/en/worktrees
  - https://code.claude.com/docs/en/agent-teams
  - https://code.claude.com/docs/en/cross-session-messaging
  - https://code.claude.com/docs/en/env-vars
  - user suggestion (2026-11-30)
verified-against: 2.1.332
verified-on: 2026-11-30
updated: 2026-11-30
status: superseded
superseded-by: worktree-per-parallel-session
related:
  - worktree-per-parallel-session
---

## Practice
Superseded. Give each session that changes files its own worktree (`worktree-per-parallel-session`) instead of
asking sessions to steer around each other through a shared file.

## Why
A shared file is a notice board, not a lock: two sessions can read the same state and both go ahead, an entry
left by a crashed session stays until someone removes it, and it works only while every session remembers to
update it. Claude Code covers each need natively: worktrees give each session its own copy of the files, agent
teams (experimental) share a task list whose claiming uses file locking, and cross-session messaging lets one
local session ask another directly.

## How
- Separate the files: a worktree per extra session (`worktree-per-parallel-session`).
- Split and track the work: an agent team's shared task list, where agent teams are enabled.
- Ask another session on the same machine: cross-session messaging.
- Current branch, uncommitted files and recent commits: Claude Code adds a git status snapshot at session start
  (`CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS` turns it off), so a file that lists them repeats git.

## Pitfalls
- Where a project has such a file, remove it and the CLAUDE.md lines that maintain it once the sessions use
  worktrees: leftover entries mislead later sessions.
