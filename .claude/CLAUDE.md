# Harness Sync plugin: working on this repository

This repository is the harness-sync plugin in preparation: the two skills, the shareable practice library and their
docs. It will become its own repository in the team plugin marketplace later.

## This copy is live
- `~/.claude/skills/harness-sync` and `~/.claude/skills/harness-library-refresh` are directory junctions to
  `skills/` here, so an edit here changes the skills in every session at once.
- `library_dir` in `~/.claude/harness-sync/config.json` points to `library/` here.
- Personal data stays in `~/.claude/harness-sync/` and never comes into this repository: `config.json`,
  `state.json`, `decisions.jsonl`, `log.md`, `reports/`.

## Keep in step
- A change to how a skill behaves also updates `docs/CURRENT_SKILL.md`. An idea or decision that isn't built yet
  goes to `docs/FUTURE_SUGGESTIONS.md`.
- When the flow a colleague would see changes, update the feedback document too:
  https://claude.ai/artifact/HJGkSDkFE99rLN27ZMeyFS
- Skill text stays generic: no client, project or person names, no absolute paths. It is meant to be shared.

## Library
- Follow `skills/harness-sync/LIBRARY.md`. Never hand-edit `library/INDEX.md`.
- After any library change: `python skills/harness-sync/library.py check` (must report 0 problems), then
  `python skills/harness-sync/library.py index`.

## Checks
- `python skills/harness-sync/library.py check`
- `python skills/harness-sync/inventory.py --project "<path>"` and `--since last`
- `python skills/harness-sync/changelog.py --last 1`
- There is no test suite yet. Test script changes against scratch copies of the state, never the real
  `~/.claude/harness-sync/state.json`.

## Files
- LF line endings and UTF-8 everywhere; `.gitattributes` enforces LF.
