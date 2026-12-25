---
id: multi-agent-workflow
title: Multi-agent implementation with per-stage models and a cold verifier
applies-when: the user delegates large mechanical changes to subagents
practices:
  - per-stage-subagent-models
  - fan-out-skill-with-manifest
  - read-only-verifier-agent
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Purpose
A model choice per stage at user level, a project skill with the fan-out rules, and a read-only verifier that judges
the result without the implementer's reasoning. The skill relies on both of the others.

## Notes
The model rule is global; the skill and the verifier belong to the project (commit both in a shared repository).
