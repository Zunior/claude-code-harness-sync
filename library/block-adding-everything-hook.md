---
id: block-adding-everything-hook
title: Refuse adding every file at once to a commit where private files lie beside the code
category: hooks
level: project
mechanism: PreToolUse command hook on the Bash and PowerShell tools that refuses git add and git commit forms which take every file
applies-when: private or unfinished files (exports, customer data, local notes) lie untracked in the project folder, and Claude makes commits there
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - https://code.claude.com/docs/en/permissions#wildcard-patterns
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - block-destructive-git-hook
  - guard-hooks-fail-closed
  - scan-staged-files-before-commit-hook
  - set-aside-files-of-other-work
---

## Practice
A hook refuses the git commands that take every file at once, and tells Claude to add the files by name.

## Why
One `git add -A` puts everything in the folder that git doesn't ignore into the next commit, a private export included.
Once pushed it stays in the history, and taking it out means rewriting that history for everyone. The risk is highest
where approvals such as `Bash(git add *)` and `Bash(git commit *)` let both commands run without a question. Claude
Code has no setting for this. A line in CLAUDE.md asks for the same, but can be missed.

## How
- Best first step: move the private files out of the project folder, or add them to `.gitignore`. The hook covers what is
  left and what turns up later.
- Refuse, on both shell tools:
  - `git add` with `-A`, `--all`, `-u` or `--update` and no path after it;
  - `git add` with a path that means everything: `.`, `./`, `*`, `:/`;
  - `git commit` with `-a` or `--all`, also inside a group of short flags (`-am`).
- Let through: `git add -- <file> <file>`, `git add .gitignore` (a path that only starts with a dot), `git add -A <folder>`
  when the project is fine with whole folders, `git commit -m`, and `git commit --amend`.
- The message names the way forward: "Add the files by name (`git add -- <file> <file>`), then commit."
- Where the project already has a git guard (`block-destructive-git-hook`), add this to the same script rather than
  running a second one before every command, and set `"onFailure": "block"` (`guard-hooks-fail-closed`).
- In a project shared through git, put it in the project's committed `.claude/settings.json`: a guard in one person's own
  settings protects only that person's commits.

## Pitfalls
- A deny rule such as `Bash(git add -A*)` is no substitute: it matches that one spelling, not `git add --all`,
  `git add .` or `git -C <path> add -A`.
- Adding by name still takes a private file when Claude names it. A scan of the staged files
  (`scan-staged-files-before-commit-hook`) looks at the content.
- It covers the commits Claude makes. The person's own `git add .` in a terminal doesn't go through the hook.
- In a project where nothing private can lie in the folder, the refusal only gets in the way: leave it out there.
