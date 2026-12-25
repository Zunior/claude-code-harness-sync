---
id: wait-script-with-end-states
title: Wait for a slow outside step with one script that ends in a named result
category: workflow
level: project
tier: advanced
mechanism: a skill's script, started as a background command, that looks at intervals and ends with one of a few named results
applies-when: a skill or procedure of the project waits for something outside the session, such as a build server, an image or a restart, by asking again and again
sources:
  - https://code.claude.com/docs/en/tools-reference#background-commands
  - https://code.claude.com/docs/en/tools-reference#monitor-tool
  - https://code.claude.com/docs/en/skills#available-string-substitutions
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - rule-of-two-permissions
  - scheduled-headless-run-least-privilege
---

## Practice
Put the waiting into one script. It looks once a minute or so and ends by itself with a named result: ready, failed, or
gave up after a set time. Claude starts it in the background and goes on when it ends.

## Why
When Claude does the waiting itself, each look is a turn that costs tokens and fills the conversation, and it's easy to
stop too early or read a half-finished state as success. A script that ends in one of a few known ways wakes the session
once, with an answer the skill already knows how to handle.

## How
- Decide the results first, and give each its own exit code and first word: `READY`, `FAILED`, `GAVE UP`, and one for
  anything the person must do, such as `LOGIN EXPIRED`. The skill says what to do for each.
- Tell "not yet" apart from "the look itself failed". A dropped connection isn't a failed build: count failed looks in a
  row, and give up after about ten.
- Set a total time limit, and a limit for each look (`timeout 90 <command>`), so that one hanging call can't outlast the
  deadline.
- "It started" isn't enough for a restart: look for the program's own message that it is up, and treat a program that
  keeps stopping as failed.
- Start it with the Bash tool's `run_in_background`: Claude goes on, and hears about it when the script ends. In a session
  the person works in, such a command has no time limit. The script only reads, so it can be started again after an
  interrupted session, and answers at once when the thing has already happened.
- Approve the script, not the commands inside it: an approval for a remote shell or a cloud command line with a wildcard
  allows far more than looking (`rule-of-two-permissions`). The skill can approve its own script: put
  `allowed-tools: Bash("${CLAUDE_SKILL_DIR}/scripts/<script>" *)` in its frontmatter and the same path in its text.

## Pitfalls
- The Monitor tool also watches things, and suits a stream of events. Each watch ends after 5 minutes by default and 30 at
  most, so for one long wait with one result a background script is simpler.
- In a run without a person (`claude -p`, a cloud session), a background command gets 30 minutes by default and 2 hours at
  most: keep the script's own limit below that.
- A background check must not open a login window that nobody sees: switch prompts off
  (`GIT_TERMINAL_PROMPT=0`, or the tool's own no-prompt option) and report the expired login as a result.
- Don't let the look change what it measures. A health address that writes a log entry on each call is the wrong one to
  ask every minute.
- When the tool has a command that waits by itself (`gh run watch`, `kubectl rollout status --timeout`), use that and skip
  the script.
