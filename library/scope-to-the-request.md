---
id: scope-to-the-request
title: Keep each change to what the request needs, and report unrelated problems instead of fixing them
category: claude-md
level: either
mechanism: CLAUDE.md line at user level, or in a project CLAUDE.md
applies-when: no CLAUDE.md file already limits the scope of edits, and no project asks Claude to tidy up code it passes through
sources:
  - https://github.com/multica-ai/andrej-karpathy-skills
  - https://code.claude.com/docs/en/best-practices
  - https://code.claude.com/docs/en/memory#write-effective-instructions
  - user suggestion (2026-11-28)
verified-against: 2.1.332
verified-on: 2026-11-28
updated: 2026-11-28
status: current
related:
  - name-assumptions
  - plain-instruction-wording
---

## Practice
Every changed line traces to the request or to a rule of the project (such as docs that must change with the
code). Claude matches the surrounding style, names unrelated problems in its reply instead of fixing them, and
removes only what its own change left unused.

## Why
Small diffs are quicker to review and less likely to break something nobody asked about. Problems Claude notices
still reach the user, as a note instead of an unannounced edit in the diff.

## How
One line in `~/.claude/CLAUDE.md`, or in a project CLAUDE.md:

> Keep each change to what the request and the project's rules need, in the style of the surrounding code. Name
> unrelated problems in your reply instead of fixing them; remove only what your own change left unused.

Add only what Claude Code doesn't already say. Its built-in instructions (seen in 2.1.332) already ask for no
features, refactors or abstractions beyond the task, no surrounding cleanup in a bug fix, and no error handling for
cases that can't happen.

## Pitfalls
- Don't paste a long third-party guideline file wholesale. Much of it repeats the built-in instructions, and the
  docs warn that long CLAUDE.md files lower adherence (target under 200 lines).
- A project that wants code tidied as it is touched says so in its own CLAUDE.md. Then keep this line out of the
  user level (the impact check decides), because a user-level CLAUDE.md line has no per-project switch.
- The system prompt isn't published, so the built-in part rests on the installed program's text. When unsure,
  keep the line: it costs one line of context.
- `/simplify` and `/code-review` review a finished diff; this line keeps the diff small in the first place.
