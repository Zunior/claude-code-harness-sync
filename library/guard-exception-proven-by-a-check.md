---
id: guard-exception-proven-by-a-check
title: Let a guard's one exception be proven by a check script, not by words in the command
category: hooks
level: project
tier: advanced
mechanism: a PreToolUse guard hook that lets one exact command through while a file in the git folder names the current commit, and a skill's script that writes that file once its checks pass
applies-when: a guard hook refuses a command, such as a push, that one skill or procedure of the project should be able to run by itself
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - https://code.claude.com/docs/en/code-mode#permission-checks
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
requires:
  - block-destructive-git-hook
related:
  - guard-hooks-fail-closed
  - push-only-what-was-reviewed
---

## Practice
When a guard refuses a command that one procedure really needs, let exactly that command through, and only while a
check script has passed for the commit it is about. The script leaves its result in a file; the guard compares the
file with the current commit.

## Why
The easy exceptions are weak. A marker in the command (`# approved`) can be typed by anything that has read the guard,
a wider allow pattern also lets the bad variants through, and switching the guard off for one step leaves it off when
the step fails. A result that names a commit is good for that commit only: the next commit makes it stale by itself,
so nobody has to remember to take it back.

## How
- The check script runs the conditions the project wants (the right branch, nothing of other work in the commits, a
  clean review). When all hold, it writes the commit's id into the git folder:
  `git rev-parse HEAD > "$(git rev-parse --git-path <permit-file>)"`. When one fails, it deletes the file and prints the
  reason.
- The guard compares the whole command with the one allowed form (`git push origin <branch>`, nothing before or after
  it). It then checks the branch and that the file's content equals `git rev-parse HEAD`, both in the folder that the
  hook's input gives as `cwd`. Anything else goes the normal way: refused.
- The refusal message says how the exception is earned ("only after `<check-script>` passed for this commit"), so Claude
  runs the check instead of trying variants of the command.
- The skill says to run the allowed command on its own, never chained with another one.
- Tests for the guard: no file, a file with an older commit, another branch, and text before or after the exact command
  must all be refused; the exact command with a fresh file passes.

## Pitfalls
- It protects against shortcuts and mistakes, not against intent: a command could write the file directly. Where a
  person must decide, keep the command theirs.
- Keep the file in the git folder: there it can't be committed, and `--git-path` also gives the right place in a
  worktree.
- In Code Mode a command can reach the hook as `cd '<folder>' && <command>`. The exact comparison then refuses it: the
  strict side, and the person runs the command.
- One exception per guard. A list of them is hard to test, and each one widens what can run without a question.
- In a project shared through git, commit the guard, the script and their tests together.
