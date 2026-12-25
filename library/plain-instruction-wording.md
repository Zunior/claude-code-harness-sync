---
id: plain-instruction-wording
title: Write harness instructions plainly, without emphasis meant for older models
category: claude-md
level: either
mechanism: wording of CLAUDE.md files, rules, skills and agent prompts
applies-when: harness files use ALL CAPS or IMPORTANT/CRITICAL/MUST emphasis, or phrases such as "think hard", "be thorough" or "think step by step"
sources:
  - https://code.claude.com/docs/en/best-practices#what-you-can-stop-doing
  - https://code.claude.com/docs/en/memory#write-effective-instructions
  - https://code.claude.com/docs/en/memory#audit-your-instruction-files
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-11-24
status: current
---

## Practice
State each instruction once, plainly and specifically. Drop emphasis markers and "think harder" phrases; use the
mechanism that actually controls the behaviour instead.

## Why
Current models follow a plainly worded line. Piled-on emphasis mostly makes Claude over-apply the rule, and
phrases like "think hard" or "be thorough" are ordinary prompt text, not a control. Lines such as "keep going" or
"don't be lazy" are more likely to cause over-work than to fix a stall.

## How
- Rewrite "IMPORTANT: NEVER do X" as "Don't do X", with the reason when it isn't obvious.
- A rule that must never bend: make it a hook or a permission deny rule rather than louder text.
- A rule that keeps getting missed in a long file: shorten the file and move procedures into skills.
- Reasoning depth: set the effort level (session setting, or `effort` in skill or agent frontmatter) instead of
  writing "think hard".
- To find these patterns, run `/doctor prompt-audit` (Claude Code 2.1.283+). It covers the user level and the
  current project, since 2.1.354 the saved memories too, and only proposes edits.

## Pitfalls
- `ultrathink` is still a documented keyword; prompt-audit keeps the thinking keywords the docs list.
- A project's emphasis may be deliberate team style. Propose the change per file; don't rewrite a shared repo's
  files without asking.
