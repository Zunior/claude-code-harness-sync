---
id: turn-repeated-corrections-into-checks
title: Turn a correction Claude keeps needing into a hook or a check, not another instruction
category: hooks
level: either
mechanism: a PreToolUse or PostToolUse command hook (or a Stop hook) that runs the check in place of the instruction it enforces
applies-when: the harness holds the same correction more than once (a CLAUDE.md or rules line that memory or another line repeats, or two or more auto memory entries about the same mistake), and the rule can be checked from a command, a path or the edited file
sources:
  - https://martinfowler.com/articles/harness-engineering.html
  - https://openai.com/index/harness-engineering/
  - https://code.claude.com/docs/en/hooks
  - https://code.claude.com/docs/en/memory
verified-against: 2.1.346
verified-on: 2026-12-12
updated: 2026-12-12
status: current
related:
  - guard-hooks-fail-closed
  - stop-hook-verify-after-code-edits
  - block-destructive-git-hook
  - read-only-verifier-agent
  - plain-instruction-wording
---

## Practice
When the same correction keeps coming back, stop rewording the instruction. Turn it into a check that runs without
Claude's cooperation: a hook that blocks the action, or one that checks the edit and tells Claude what to fix. Then
cut the instruction it replaces.

## Why
An instruction is advice. In a long context Claude can miss it again, and every rewording adds lines that each
session pays for. A deterministic check holds every time, costs nothing until it fires, and its message arrives at
the moment of the mistake. Böckeler describes this as steering the harness: when an agent repeats a mistake, improve
the controls around it so it can't happen again. OpenAI's agent-first team does the same with custom lint rules
whose error messages tell the agent how to fix the problem.

## How
1. Find the candidates: corrections recorded more than once in auto memory, CLAUDE.md or rules lines that repeat a
   rule in stronger words, and rules a reviewer keeps pointing out.
2. Pick the narrowest check that catches the mistake:
   - an action that must not happen (a command, a path): a PreToolUse hook that blocks it with exit code 2 and a
     reason;
   - a property of the edited file (a forbidden import, a naming rule): a PostToolUse hook on Edit and Write that
     runs the check; with exit code 2 its stderr is shown to Claude;
   - a check before the turn ends (build, typecheck): see `stop-hook-verify-after-code-edits`;
   - when the project already has a linter, add the rule there and let the hook run it, so CI enforces it as well.
3. Write the message as the instruction: what is wrong, and how to fix it.
4. Remove the old line from CLAUDE.md, or cut it to one line saying a hook enforces it, so the two don't drift.
5. Try the hook once with a case it must catch and one it must let through.

## Pitfalls
- A PostToolUse hook runs after the tool: it can't undo the edit, only report it. Use PreToolUse when the action
  itself must not happen.
- A rule that needs judgement (a good name, a design choice) can't be checked mechanically. Give it to a reviewer
  subagent instead (`read-only-verifier-agent`).
- A blocking hook that crashes lets the action through unless it fails closed (`guard-hooks-fail-closed`).
- In a shared project, put the hook in `.claude/settings.json` and commit its script, so the whole team gets the
  check.
