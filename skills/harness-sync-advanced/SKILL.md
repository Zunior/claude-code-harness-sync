---
name: harness-sync-advanced
description: Run harness-sync with its advanced suggestions too - the same review of the user's Claude Code harnesses and the same report, whose second part then proposes advanced harness techniques (for example turning a correction Claude keeps needing into a check, or keeping CLAUDE.md a short map) for people who use Claude Code a lot. Started only when the user types it.
argument-hint: "[suggestion text | file | URL] [--full]"
disable-model-invocation: true
---

# Harness sync, advanced

The same run as the `harness-sync` skill, with `--advanced`: part 1 of its report stays as it is, and part 2
proposes the advanced practices instead of only counting them (`harness-sync`, Modes).

Start the `harness-sync` skill with the Skill tool (`harness:harness-sync` from the plugin, `harness-sync` where
it is installed on its own), with the arguments `--advanced $ARGUMENTS`, and follow it from its step 0. This skill
adds nothing else: the project pick, the report, the confirmation before any change and the records are all
harness-sync's.
