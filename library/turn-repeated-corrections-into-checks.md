---
id: turn-repeated-corrections-into-checks
title: Turn a correction Claude keeps needing into a hook or a check, not another instruction
category: hooks
level: either
tier: advanced
mechanism: a PreToolUse or PostToolUse command hook (or a Stop hook) that runs the check in place of the instruction it enforces
applies-when: the harness holds the same correction more than once (a CLAUDE.md or rules line that memory or another line repeats, or two or more auto memory entries about the same mistake), and the rule can be checked from a command, a path or the edited file
sources:
  - https://martinfowler.com/articles/harness-engineering.html
  - https://openai.com/index/harness-engineering/
  - https://code.claude.com/docs/en/hooks
  - https://code.claude.com/docs/en/memory
  - https://code.claude.com/docs/en/best-practices#choose-who-a-rule-applies-to
  - harvested from a user harness (2026-12-13)
  - user suggestion (2026-12-12)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-13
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
     runs the check; with exit code 2 its stderr is shown to Claude. Check only the text the edit adds
     (`new_string`, or the written content), so violations already in the file don't fire it while older code still
     breaks the rule. It can't be a guard, because the edit has already run: leave `onFailure` unset, since with `block` a crash
     is shown to Claude as if it were a violation. Filter paths
     inside the script: the hook's `if` field holds one rule, relative to the working directory, which can change
     during a session;
   - a rule about the whole codebase (layering, forbidden dependencies): a structural test that scans the sources,
     run in the edit loop as well as in CI;
   - a check before the turn ends (build, typecheck): see `stop-hook-verify-after-code-edits`;
   - when the project already has a linter, add the rule there and let the hook run it, so CI enforces it as well.
3. Write the message for whoever reads the failure, which is often Claude: the rule, the offending file and line,
   and the replacement to use. The same goes for a test's failure message.
4. Remove the old line from CLAUDE.md, or cut it to one line that names the check ("Enforced by <check>, which
   fails when ..."), so Claude knows what to run after touching that area and the two don't drift. A rule with no
   check named beside it is then a visible gap.
5. Try the hook once with a case it must catch and one it must let through.

## Pitfalls
- A PostToolUse hook runs after the tool: it can't undo the edit, only report it. Use PreToolUse when the action
  itself must not happen.
- Keep the set small: every check fires now and then when it shouldn't, and someone has to look after it. A preference
  that Claude can weigh by itself stays an instruction.
- A rule that needs judgement (a good name, a design choice) can't be checked mechanically. Give it to a reviewer
  subagent instead (`read-only-verifier-agent`).
- A blocking hook that crashes lets the action through unless it fails closed (`guard-hooks-fail-closed`).
- A hook on Edit and Write doesn't see files that shell commands change. Where that matters, run the same check
  from a Stop hook over the files changed in the turn as well.
- In a shared project, put the hook in `.claude/settings.json` and commit its script, so the whole team gets the
  check.
