# Harness Sync

A Claude Code plugin that improves your existing harnesses: the user level (`~/.claude`), the Claude Desktop
config, and every project's CLAUDE.md, rules, skills, agents, hooks, settings and memory. It checks them against
the current official Claude Code docs and a shared library of practices, publishes a proposal report, and changes
nothing until you have checked the report and confirmed.

Status: prepared, not published yet. It is meant to become its own repository and an entry in the team plugin
marketplace.

## Skills

| Skill                      | Does                                                                                      |
|----------------------------|-------------------------------------------------------------------------------------------|
| `harness-sync`             | review, proposal report, confirmation, apply, record; grows the library                    |
| `harness-library-refresh`  | re-verifies the library against new Claude Code releases; writes only the library          |

## Layout

| Path                     | Contents                                                                   |
|--------------------------|----------------------------------------------------------------------------|
| `.claude-plugin/`        | plugin manifest                                                            |
| `skills/`                | the two skills, with their scripts (`inventory.py`, `changelog.py`, `library.py`) |
| `library/`               | the shareable practice library: one file per practice, `bundles/`, generated `INDEX.md` |
| `docs/`                  | how the skills work today, and ideas and open decisions for later          |
| `.claude/CLAUDE.md`      | instructions for working on this repository (not part of the plugin)      |

Personal data never goes into this repository: each user's config, state, decisions, log and reports stay in
`~/.claude/harness-sync/`.

See [docs/CURRENT_SKILL.md](docs/CURRENT_SKILL.md) for how a run works and
[docs/FUTURE_SUGGESTIONS.md](docs/FUTURE_SUGGESTIONS.md) for what comes next.
