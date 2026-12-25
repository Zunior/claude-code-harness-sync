---
id: worktree-per-parallel-session
title: Give each extra session that changes files its own git worktree
category: workflow
level: project
mechanism: a git worktree per extra session (EnterWorktree, claude --worktree, the Worktree control in Claude Desktop), .claude/worktrees/ in .gitignore, .worktreeinclude and worktree.symlinkDirectories for local files, and a short CLAUDE.md paragraph on working in a worktree
applies-when: two or more Claude sessions, or subagents, change files in the same git checkout at the same time
sources:
  - https://code.claude.com/docs/en/worktrees
  - https://code.claude.com/docs/en/desktop#run-a-session-in-its-own-worktree
  - https://code.claude.com/docs/en/vs-code
  - https://code.claude.com/docs/en/tools-reference#enterworktree-tool-behavior
  - https://code.claude.com/docs/en/settings-reference#worktree-symlinkdirectories
  - https://code.claude.com/docs/en/agent-teams
  - https://code.claude.com/docs/en/memory#storage-location
  - user suggestion (2026-11-30)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-30
status: current
related:
  - shared-coordination-file
  - fan-out-skill-with-manifest
---

## Practice
When a second session, or a subagent, will change files in a repository that another session is already changing,
start it in its own git worktree, and bring its branch back through git when it is done.

## Why
Sessions that share one checkout see each other's half-finished edits: a build or test picks up another session's
broken file, and a commit sweeps up changes that aren't ready. A worktree gives each session its own copy of the
files on its own branch, so the collision can't happen. A shared "who is doing what" file only asks sessions to
avoid each other. Auto memory belongs to the repository, so all its worktrees share one memory.

## How
- Start the session in a worktree: in a terminal `claude --worktree <name>` (or `-w`); in Claude Desktop the
  Worktree control under the prompt box (off by default); in the VS Code panel, ask Claude to work in a worktree
  (the EnterWorktree tool). Subagents that edit in parallel: `isolation: worktree` in the agent's frontmatter.
  Worktrees go to `.claude/worktrees/<name>/` on a branch `worktree-<name>`.
- Add `.claude/worktrees/` to `.gitignore`.
- A worktree is a fresh checkout: gitignored files and installed dependencies are missing. List the small local
  files it needs (`.env`, `.claude/settings.local.json`) in `.worktreeinclude` at the project root (gitignore
  syntax; the files are copied). Link large folders, such as a dependency folder, with
  `worktree.symlinkDirectories` in `.claude/settings.json`, or let the worktree install its own.
- A short CLAUDE.md paragraph: when to work in a worktree, what to set up there, what must not run in two copies
  at once, and how the branch comes back (merge or rebase onto the main branch, then one push).
- Cleanup: a worktree with no changes and no name is removed when its session ends; named ones and ones with
  changes ask first.

## Pitfalls
- Ports and local services (a dev server, a local database) are shared by every copy, and the docs don't cover
  it: name in CLAUDE.md the commands that must not run in two copies at once.
- A linked dependency folder is shared too: a session that changes dependencies there changes them for every copy.
- Each worktree takes disk space (the checkout plus its build output); remove it once its branch is merged.
- `.worktreeinclude` is skipped when a WorktreeCreate hook replaces the git logic; copy the files in the hook.
- `permissions.blockWritesOutsideWorkingDirectories` removes the EnterWorktree and ExitWorktree tools, or refuses
  calls to them.
- Work that already runs in a fresh clone per task (a clone in a scratch folder) is isolated already.
- Agent teams (experimental) coordinate who does which task through a shared task list; they don't give each
  teammate a separate copy of the files.
