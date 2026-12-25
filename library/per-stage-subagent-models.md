---
id: per-stage-subagent-models
title: Choose the subagent model per stage
category: models
level: global
mechanism: CLAUDE.md section at user level; model and effort on each Agent call or workflow agent
applies-when: the user runs subagents or multi-agent workflows
sources:
  - https://code.claude.com/docs/en/sub-agents
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
related:
  - fan-out-skill-with-manifest
  - read-only-verifier-agent
---

## Practice
Tag each stage as mechanical or judgment and set the model on the call: a fast model with low effort for
mechanical stages (inventories, counts, byte-exact copies, applying a pattern), the strongest model for judgment,
verification and anything that writes to production or handles credentials. Name the split when launching.

## Why
Inheriting the session model spends the strongest model on copies and counts. A global
`CLAUDE_CODE_SUBAGENT_MODEL` overrides every per-call choice that has no explicit model.

## How
- Agent tool: the `model` and `effort` parameters; workflows: `agent(prompt, { model, effort })`.
- When unsure whether a stage needs judgment, treat it as judgment.
- Don't set `CLAUDE_CODE_SUBAGENT_MODEL` in settings.

## Pitfalls
- Which model a subagent gets: the model on the call, then the agent file's `model`, then
  `CLAUDE_CODE_SUBAGENT_MODEL`, then the session's model. With `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` on, the first two are
  ignored and every subagent runs on the one model, so the split per stage is gone.
- In an agent file, effort is the `effort` frontmatter field; on a call it is the Agent tool's own parameter.
- Bundled skills (such as the built-in code review) can't be steered per call and inherit the session model.
- A small model that once invented numbers is a reason to keep checking on the strong model, not to run every stage
  on it. A project that needs one model throughout says so for its own skill, without contradicting the user-level
  rule (`no-contradictions-between-levels`).
