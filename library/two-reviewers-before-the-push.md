---
id: two-reviewers-before-the-push
title: Review a change twice before the push, once against its criteria and once for bugs
category: agents
level: project
tier: advanced
mechanism: two read-only subagents started side by side by a skill, new ones in every round
applies-when: the project has a read-only reviewer subagent, and Claude finishes changes that are pushed or deployed without another person reading the diff first
sources:
  - https://code.claude.com/docs/en/best-practices
  - https://code.claude.com/docs/en/sub-agents
  - https://code.claude.com/docs/en/agent-teams#run-a-parallel-code-review
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
requires:
  - read-only-verifier-agent
related:
  - push-only-what-was-reviewed
  - per-stage-subagent-models
---

## Practice
Give a finished change to two reviewers at the same time: one judges it against its acceptance criteria, the other
only looks for bugs. Do it before the push, and start new reviewers for each round after a fix.

## Why
The two questions pull apart. A reviewer with a list of criteria checks the list and passes a change that meets it and
still loses data when a call fails halfway. A reviewer hunting for bugs doesn't notice that a requirement is missing.
A review after the deploy finds the same bugs, but each one then costs another build, push and deploy. A reviewer that
sees its own earlier verdict again tends to defend it, so each round starts fresh.

## How
- The criteria reviewer is the agent of `read-only-verifier-agent`. The bug finder is a second agent file with the same
  read-only tools and a pinned model. Its prompt lists where to look: empty, duplicate and old inputs; a failure halfway
  and the retry after it; two things at the same time; callers that relied on the old behaviour; tests that would pass
  with the bug still in place.
- For a review without such rules of its own, the built-in `/code-review` is the bug finder: it looks for bugs in a fresh
  context, and follows CLAUDE.md and a `REVIEW.md` in the project's root. Write the agent when each round has to get the
  named exclusions and the findings already judged wrong.
- What counts as a finding: a concrete trigger, what happens, and what should happen, with `file:line`. No trigger, no
  finding. "No bugs found" is a valid answer, and the agent file says so.
- Both get the diff as a file and the named exclusions, never the reasons for the change. Leave plans and notes that hold
  the reasoning out of the diff.
- The session that made the change checks each finding in the code before it acts. A finding that proves wrong goes to
  the next round's bug finder with the line that shows it, so it isn't raised again without new evidence.
- Set a limit in the skill (three rounds, for example), and fix what affects the result, not every remark: a run that
  fixes everything ends with extra layers and tests for cases that can't happen. After the last round the person
  decides, with the open findings in front of them.

## Pitfalls
- Two reviewers cost twice as much. For a typo or a change in documentation, one reviewer or none is enough: let the
  skill say when both run.
- A fix is new code. It goes through the next round, not straight to the push.
- Neither agent can run anything. A claim that only a test can settle comes back as "not verified", with the test to run.
