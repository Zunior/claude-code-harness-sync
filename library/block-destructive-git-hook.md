---
id: block-destructive-git-hook
title: Block destructive git commands with a PreToolUse hook
category: hooks
level: either
mechanism: PreToolUse command hook on the Bash and PowerShell tools
applies-when: Claude runs git in the user's repositories through the Bash or PowerShell tool
sources:
  - https://code.claude.com/docs/en/hooks#exit-code-2
  - https://code.claude.com/docs/en/hooks#hook-handler-fields
  - https://code.claude.com/docs/en/auto-mode-config#add-a-human-checkpoint
  - harvested from a user harness (2026-11-24)
  - harvested from a user harness (2026-12-13)
  - user suggestion (2026-12-12)
verified-against: 2.1.346
verified-on: 2026-12-14
updated: 2026-12-13
status: current
related:
  - guard-hooks-fail-closed
  - turn-repeated-corrections-into-checks
---

## Practice
A hook refuses git commands that discard work (`reset --hard`, `clean -f`/`-fd`, `branch -D`, `checkout .`,
`restore .`) and a forced push, before they run. Whether a plain `push` is refused too is decided per level.

## Why
A CLAUDE.md line can't stop a command. These commands lose uncommitted work or rewrite history with no undo, and a
forced push overwrites what others pushed: it is the push that loses work even where plain pushes are part of the
workflow. When one is really needed, the person runs it, or turns the hook off on purpose.

## How
- Matcher `Bash|PowerShell`: on Windows Claude uses both tools.
- The script reads `tool_input.command` from the JSON on stdin, matches the patterns, and exits 2 with the reason
  on stderr. Without a JSON parser it scans the raw input rather than allowing.
- A forced push comes in several forms: `--force`, `--force-with-lease`, `-f` alone or in a flag group (`-uf`), and
  a `+<branch>` refspec. Match `push` as a word rather than `git push`, so `git -C <path> push` and
  `git -c <key>=<value> push` are caught too, and end the match at `;`, `&`, `|` or a line break, so
  `pushd <dir> && rm -f <file>` passes. For example, in extended regex:
  `\bpush\b[^;&|]*[[:space:]](--force|-[a-zA-Z]*f[a-zA-Z]*([[:space:]]|$)|\+[^[:space:]])`.
- Write the block message for Claude: the command is the person's step; don't retry it in another form or through a
  script; say which command is needed and why, so the person can run it. A bare "the user has prevented this" stops
  the command but leaves Claude to guess its next move, and some agents then try a variant.
- At user level it covers every project. A project shared through git keeps its own copy for teammates. An identical
  handler defined in both runs once; copies that differ (another script path) both run.
- Combine with `guard-hooks-fail-closed`.
- Test it with commands it must refuse and commands it must let through: a plain push, `push -u origin <branch>`,
  `push --set-upstream`, `stash push`.

## Pitfalls
- Pattern matching is a guard against accidents, not a security boundary: an alias or a script bypasses it. It also
  refuses a command that only mentions a pattern, such as a search for `reset --hard`.
- Decide per level whether a plain `push` is refused: refused in a project where every push starts a pipeline,
  allowed where the project's own skills push feature branches. A middle way is an ask rule, `Bash(git push *)`, so
  the person approves each push; it doesn't match `git -C <dir> push`. Refuse a forced push everywhere.
- Keep only the wired copy. An old copy next to it (`.bak`) gets mistaken for the live one.
