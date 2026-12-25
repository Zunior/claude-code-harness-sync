---
id: claude-md-as-a-map
title: Keep CLAUDE.md a short map that says where the details are
category: claude-md
level: either
tier: advanced
mechanism: a CLAUDE.md under about 200 lines that names the docs files to read and when, with path-scoped rules for instructions about part of the code and skills for procedures
applies-when: a CLAUDE.md at user or project level runs past about 200 lines, or holds multi-step procedures, long reference material or instructions that apply only to part of the code
sources:
  - https://code.claude.com/docs/en/memory
  - https://code.claude.com/docs/en/best-practices#keep-claude-md-short
  - https://code.claude.com/docs/en/skills
  - https://code.claude.com/docs/en/sub-agents
  - https://openai.com/index/harness-engineering/
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-12
status: current
related:
  - gotchas-where-they-trigger
  - plain-instruction-wording
  - domain-glossary
  - team-knowledge-in-repo
---

## Practice
Keep each CLAUDE.md under about 200 lines, the size the docs target. It should hold what the project is, its
commands, the few rules that hold in every task, and a short list of where the details live. Everything else goes
where it loads only when the work needs it.

## Why
CLAUDE.md loads in full in every session, so each extra line costs context in every task and buries the rules that
matter. OpenAI's team, building a large product mostly with agents, found that one big instruction file failed:
it crowded the task out of the context, held so much guidance that none of it stood out, went stale quickly, and
couldn't be checked mechanically. Their fix was a short entry file used as a table of contents for a docs folder.

## How
- In CLAUDE.md: a two- or three-line overview, the build and test commands, the rules that hold in every task, and a
  "Where to look" list with one line per docs file saying when to read it (`docs/architecture.md`: before adding a
  module).
- Instructions for part of the code: `.claude/rules/<topic>.md` with `paths:` in its frontmatter. It loads when
  Claude reads, writes or edits a matching file.
- Multi-step procedures: a skill, which loads when the task calls for it.
- Reference material (architecture, decisions, conventions): files under `docs/`, each named in the map.
- When a docs file is added, renamed or removed, update the map in the same change.
- To check what loaded, run `/context all` in a new session: **Memory files** lists the CLAUDE.md files loaded at
  launch. A CLAUDE.md in a subfolder loads later, when Claude works there, and isn't listed; an `InstructionsLoaded`
  hook can log which CLAUDE.md and rules files load, and when. `/memory` lists the CLAUDE.md files and opens them.

## Pitfalls
- `@path` imports don't save context: an imported file is expanded and loaded with the CLAUDE.md that imports it.
  To have a file read only when needed, name it in plain text instead of importing it.
- Claude reads a docs file named in the map only when it decides the task needs it. Say when to read each one, and
  keep anything that must never be missed in CLAUDE.md, a path-scoped rule or a hook.
- The same applies at user level: personal procedures go into user-level skills, not into `~/.claude/CLAUDE.md`.
- Skills follow the same idea: keep `SKILL.md` under 500 lines and move reference material into files beside it.
- So do subagents: their descriptions load in every session, so keep each `description` short and put the detail in
  the body, which loads only when that agent runs.
- With `CLAUDE_CONFIG_DIR` set, `~/.claude/CLAUDE.md` can stop loading (since 2.1.347): import it with
  `@~/.claude/CLAUDE.md` in that folder's own CLAUDE.md.
