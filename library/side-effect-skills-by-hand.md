---
id: side-effect-skills-by-hand
title: Let only a person start skills that deploy, publish or send something
category: skills
level: either
mechanism: disable-model-invocation in the skill's frontmatter
applies-when: a skill or command of the user or the project deploys, releases, pushes, sends or deletes something outside the project folder, and its frontmatter doesn't set disable-model-invocation
sources:
  - https://code.claude.com/docs/en/skills#control-who-invokes-a-skill
  - https://code.claude.com/docs/en/best-practices#put-team-procedures-in-skills
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - no-standing-go-aheads-in-memory
  - block-destructive-git-hook
---

## Practice
Add `disable-model-invocation: true` to skills with an effect outside the project folder, so they run only when someone
types their name.

## Why
Claude starts a skill by itself when its description fits the conversation. That is what you want for a checklist, and not
for a release: "the code looks ready" is a judgment the person makes. With the field set, Claude Code itself refuses the
call, so it doesn't depend on Claude reading a warning.

## How
- In the skill's frontmatter:

  ```yaml
  ---
  name: <skill>
  description: <what it does>
  disable-model-invocation: true
  ---
  ```

- The person starts it with `/<skill>`, or names it in a sentence ("go ahead and /<skill> to staging").
- For a skill whose file you don't want to change, set `"skillOverrides": {"<skill>": "user-invocable-only"}` in settings.
- Put a short question before the last step in the skill as well, when the effect can't be undone.

## Pitfalls
- Another skill can't start it either, and it can't be preloaded into a subagent. A skill that is one step of a longer
  procedure keeps the field off; the procedure that calls it gets the field.
- It stops the skill, not the commands in it: Claude can still run a deploy command by itself when an allow rule approves
  it. Look at the rules too.
- Leave skills that only read, check or draft alone. Claude finding those by itself is their use.
