---
name: scan-and-repair-advanced
description: Run scan-and-repair with its advanced suggestions too - the same review of the user's Claude Code harnesses and the same report, whose second part then proposes advanced harness techniques (for example turning a correction Claude keeps needing into a check, or keeping CLAUDE.md a short map) for people who use Claude Code a lot. Started only when the user types it.
argument-hint: "[suggestion text | file | URL] [--full]"
disable-model-invocation: true
---

# Scan and repair, advanced

The same run as the `scan-and-repair` skill, with `--advanced`: part 1 of its report stays as it is, and part 2
proposes the advanced practices instead of only counting them (`scan-and-repair`, Modes).

Start the `scan-and-repair` skill with the Skill tool (`harness-toolkit:scan-and-repair` from the plugin,
`scan-and-repair` where it is installed on its own), with the arguments `--advanced $ARGUMENTS`, and follow it from its
step 0. This skill adds nothing else: the project pick, the report, the confirmation before any change and the records
are all scan-and-repair's.
