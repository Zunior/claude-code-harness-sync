---
id: fan-out-skill-with-manifest
title: Keep the rules for fanning out large mechanical changes in a skill
category: skills
level: project
mechanism: project skill
applies-when: the project makes large changes that repeat one transformation across many files
sources:
  - https://code.claude.com/docs/en/skills
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-24
status: current
requires:
  - per-stage-subagent-models
related:
  - read-only-verifier-agent
---

## Practice
A skill holds the rules for fan-out work: the lead keeps all judgment and builds a manifest of exact sites with
named exclusions; each file has one owner agent; agents edit only, never build or test; they report per site and
flag anything outside the manifest; a verifier judges the finished diff cold.

## Why
Parallel agents without a manifest overlap on files, drift and over-reach, and parallel builds collide.

## How
`.claude/skills/<name>/SKILL.md`, with a description that says when to use it and when not (small or
judgment-heavy changes). It points to the verifier agent and to the model split per stage.

## Pitfalls
- For small changes the overhead is bigger than the gain.
