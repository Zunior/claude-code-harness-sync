---
id: read-only-verifier-agent
title: Judge a finished diff with a read-only subagent that never sees the implementer's reasoning
category: agents
level: either
mechanism: subagent file with a pinned model and read-only tools
applies-when: the user delegates implementation to subagents or wants an unanchored second read of risky changes
sources:
  - https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope
  - harvested from a user harness (2026-11-24)
  - https://code.claude.com/docs/en/sub-agents
  - https://code.claude.com/docs/en/best-practices#give-claude-a-check-to-run
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-24
status: current
related:
  - fan-out-skill-with-manifest
---

## Practice
Define a verifier agent pinned to the strongest model with tools `Read`, `Grep`, `Glob` only. The caller saves the
diff to a file and passes its path with the acceptance criteria, never the implementer's reasoning.

## Why
A reviewer handed the implementer's conclusion tends to confirm it. Read-only tools keep it from fixing what it
should judge.

## How
Frontmatter: `name`, `description` (when to use it and its input contract), `model`, `tools: Read, Grep, Glob`.
It returns a verdict with `file:line` evidence.

- A subagent has no conversation history: the prompt that launches it restates the criteria and the rules it judges
  by.
- Say what to check (the requirements, the definition of done) and what to skip (style). A reviewer asked only to
  find problems always finds some.

## Pitfalls
- In a shared repo, commit the agent file: skills that name it break for teammates otherwise.
- A project agent with the same name replaces a user-level one.
