---
id: set-aside-files-of-other-work
title: List the files that belong to other work before a long run's first commit
category: workflow
level: project
tier: advanced
mechanism: a skill's script that saves the list of changed and untracked files at the start of a run, and refuses a commit or push that holds one of them
applies-when: a skill lets Claude commit by itself in a working folder that also holds the person's own unfinished changes or untracked files
sources:
  - https://code.claude.com/docs/en/skills
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - block-adding-everything-hook
  - push-only-what-was-reviewed
  - worktree-per-parallel-session
---

## Practice
A run that commits by itself starts by writing down which changed and untracked files were there before it. Those files
are not its own: it stages files by name, and a script refuses a commit that holds one from the list.

## Why
Hours later, nobody can tell the run's files from the person's by looking at `git status`. A half-finished change or a
private export then goes out in a commit with an unrelated message. The list is made at the only moment when the answer
is certain, and a script compares it every time.

## How
- At the start: `git ls-files -mo --exclude-standard` (changed and untracked) and `git diff --cached --name-only`
  (staged), saved in the git folder (`git rev-parse --git-path <list-file>`) with the task's name on the first line, so
  that a resumed run keeps the first list instead of making a new one.
- The run asks at once when a file on the list is already staged, or would go into the build: the person commits,
  stashes or unstages it before the work starts.
- Staging is by name: `git add -- <file> <file>`. Before each commit the script compares
  `git diff --cached --name-only` with the list, and before a push the files of every commit that would go out.
- A file from the list that the task has to change too: ask the person first, then take it off the list on purpose.

## Pitfalls
- A separate worktree (`worktree-per-parallel-session`) avoids the problem where it can be used: the person's changes
  aren't in it. The list is for work that has to happen in the main folder.
- File names with other than plain letters are printed as escape codes: add `-c core.quotePath=false` to the git calls,
  or the comparison misses them.
- The list protects commits, not contents: Claude can still read the files on it. For private data see
  `deny-secret-file-reads`.
