# Harness Toolkit plugin: working on this repository

This repository is the harness-toolkit plugin (`harness` until 2026-12-24): its skills, the shareable practice library
and their docs. Its remote is `plugin.harness-sync` in the `<project>` Azure DevOps project, and the
dev catalog `team-marketplace-dev` (repository `marketplace.team-dev`) lists it at `develop`.

## This copy is live
- `CLAUDE_CODE_PLUGIN_DIRS` in the `env` block of `~/.claude/settings.json` names this folder, so every session
  loads the plugin from here: its skills (`/harness-toolkit:scan-and-repair` and the others) and the checklist panel. An
  edit here reaches running sessions when they reload the plugin. Don't also install the plugin on this machine or link
  its skills into `~/.claude/skills`, or the skills load twice.
- `library_dir` in `~/.claude/harness-sync/config.json` points to `library/` here, and `library_sync` is `false`
  there, so `library.py sync` never writes into this working copy.

## Branches and releases
- Work on `develop`: the dev catalog installs the plugin from it.
- Every user's `library.py sync` reads the shared library from `library/` on `main`
  (`skills/scan-and-repair/library-source.json`): a library change reaches users once it is on `main`.
- Never raise `version` in `.claude-plugin/plugin.json`: the user releases.
- Each change a user would notice gets a line under `Unreleased` in `CHANGELOG.md`; a release moves those lines
  under its version and date.
- The public GitHub copy is built from `origin`'s `main` and `develop` by `.public/publish.py`, a local script
  outside git that leaves out what its rules name (`.public/PUBLISHING.md`). This repository has no GitHub remote,
  and a local pre-push hook refuses pushes to GitHub. Publish only when the user asks.
- When the plugin's name, description or author changes, change its entry in `marketplace.team-dev` too, and run
  `claude plugin validate . --strict` in both repositories.
- Personal data stays in `~/.claude/harness-sync/` and never comes into this repository: `config.json`,
  `state.json`, `decisions.jsonl`, `log.md`, `reports/`.

## Keep in step
- A change to how a skill behaves also updates `docs/CURRENT_SKILL.md`. An idea or decision that isn't built yet
  goes to `docs/FUTURE_SUGGESTIONS.md`.
- Skill text stays generic: no client, project or person names, no absolute paths. It is meant to be shared.

## Library
- Follow `skills/scan-and-repair/LIBRARY.md`. Never hand-edit `library/INDEX.md`.
- After any library change: `python skills/scan-and-repair/library.py check` (must report 0 problems), then
  `python skills/scan-and-repair/library.py index`.
- Colleagues' additions come as pull requests into `main` (`library.py share`). An optional rule on `main` adds the
  maintainer as reviewer when `library/` changes; only the user approves or completes one.
  Afterwards merge `origin/main` into `develop` and run `index`: the pull requests leave `INDEX.md` out.

## Checks
- The scripts' tests: `python -m unittest discover -s tests/python` (standard library only). They run every script
  in a temporary home folder and fail when the real `~/.claude/harness-sync/` changes; test script changes the same
  way, never against the real `state.json`.
- The panel's tests: `claude plugin test .`
- `python .claude/hooks/repo_check.py` checks the rules above that a program can test (docs kept in step, generic
  skill text, the library checked and indexed, no personal data, LF and UTF-8, the version, the branch). The Stop
  hook in `.claude/settings.json` runs it at the end of each turn and reports each new finding once: fix it, or say
  why it needs no change. Editing `.claude-plugin/plugin.json` asks first.
- `python skills/scan-and-repair/library.py check`
- `python skills/scan-and-repair/inventory.py --project "<path>"` and `--since last`
- `python skills/scan-and-repair/changelog.py --last 1`

## Files
- LF line endings and UTF-8 everywhere; `.gitattributes` enforces LF.
