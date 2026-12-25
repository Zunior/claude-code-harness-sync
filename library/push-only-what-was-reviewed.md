---
id: push-only-what-was-reviewed
title: Push only what was reviewed and built, proven by a fingerprint of the staged files
category: workflow
level: project
tier: advanced
mechanism: a skill's script that takes the fingerprint of the staged files at the review and at the build, and lets the push through only when the commit has the same one
applies-when: a skill lets Claude review, build, commit and push a change in one run, without the person looking at each step
sources:
  - https://code.claude.com/docs/en/skills
  - https://git-scm.com/docs/git-write-tree
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
requires:
  - guard-exception-proven-by-a-check
related:
  - two-reviewers-before-the-push
  - set-aside-files-of-other-work
---

## Practice
Take a fingerprint of what is staged when the review starts and again when the build passes. The script that allows
the push compares both with the commit, and refuses when the commit holds anything else.

## Why
Between a clean review and the push, small edits slip in: a fix after a red build, a last wording change, a file staged
by accident. Nobody reviewed them, and the run still reports "reviewed and built". Comparing contents instead of
trusting the order of steps catches every one of them, needs no build server, and costs a second.

## How
- Fingerprint of the staged files: `git write-tree`. It prints one id for the whole staged content. After the commit,
  `git rev-parse 'HEAD^{tree}'` gives the same id when nothing changed in between.
- The skill notes the id at the review and at the build, for example in the plan's progress notes, and passes both to the
  check script, which refuses on a difference. That check is part of what earns the push
  (`guard-exception-proven-by-a-check`).
- Before taking the fingerprint, the script refuses when a file the build reads is changed but not staged: it would be
  built, and no reviewer would see it.
- Files that must change after the review, such as a plan's progress notes, stay out of the fingerprint:
  `git ls-files -s -- . ':(exclude)<docs-folder>' | git hash-object --stdin`. For a commit, read it into a temporary
  index first (`GIT_INDEX_FILE=<temp-file> git read-tree <commit>`) and run the same command on that index.
- A difference goes back to the review. The skill says so in words too: never pass another fingerprint to get through.

## Pitfalls
- Leave out only what can't change the program. A settings or build file on that list is a hole in the check.
- A rebase that brings in other people's code changes the fingerprint. That is right: the combination was never
  reviewed or built.
- A tool that rewrites files at commit time (a formatter in a git hook) makes the commit differ from what was staged. Run
  it before the review.
