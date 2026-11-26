# Harness Sync

A Claude Code plugin that improves your existing harnesses: the user level (`~/.claude`), the Claude Desktop
config, and every project's CLAUDE.md, rules, skills, agents, hooks, settings and memory. It checks them against
the current official Claude Code docs and a shared library of practices, publishes a proposal report, and changes
nothing until you have checked the report and confirmed.

Status: in testing. It is listed in the team's dev catalog, `team-marketplace-dev`, from this repository's
`develop` branch, and is not in the stable catalog yet.

## Install

You need read access to the `<project>` Azure DevOps project, git, and Python 3 on your PATH as
`python`.

1. Store your git login once. Claude Code runs git without showing a login prompt, so sign in from a terminal:

   ```
   git ls-remote https://dev.azure.com/<org>/<project>/_git/plugin.harness-sync
   ```

2. In Claude Code, add the dev catalog and install the plugin:

   ```
   /plugin marketplace add https://dev.azure.com/<org>/<project>/_git/marketplace.team-dev
   /plugin install harness-sync@team-marketplace-dev
   /reload-plugins
   ```

   The dev catalog can sit next to the stable one (`team-marketplace`); they have different names. Installing
   `harness-sync` from it changes nothing else. For a plugin you already have from the stable catalog, read the
   dev catalog's README before you install its develop build, or both copies load.

3. Run `/harness-sync:harness-sync`. The first run copies the shared practice library to
   `~/.claude/harness-sync/library/` and reviews everything.

## Updates

- **Library:** every run fetches the shared library from this repository's `main` with git and merges it into
  your local copy, keeping files you changed yourself. No plugin update is needed for it.
- **Skills:** `claude plugin marketplace update team-marketplace-dev`, then
  `claude plugin update harness-sync@team-marketplace-dev`. Claude Code keeps an installed build until `version` in
  `.claude-plugin/plugin.json` changes; if an update doesn't arrive, uninstall and reinstall the plugin.

## Skills

| Skill                                    | Does                                                                        |
|------------------------------------------|-----------------------------------------------------------------------------|
| `/harness-sync:harness-sync`             | review, proposal report, confirmation, apply, record; grows the library      |
| `/harness-sync:harness-library-refresh`  | re-verifies the library against new Claude Code releases; writes only the library |

## Layout

| Path                     | Contents                                                                   |
|--------------------------|----------------------------------------------------------------------------|
| `.claude-plugin/`        | plugin manifest                                                            |
| `skills/`                | the two skills, with their scripts (`inventory.py`, `changelog.py`, `library.py`) and `library-source.json` (where the shared library is) |
| `library/`               | the shareable practice library: one file per practice, `bundles/`, generated `INDEX.md` |
| `docs/`                  | how the skills work today, and ideas and open decisions for later          |
| `.claude/CLAUDE.md`      | instructions for working on this repository (not part of the plugin)      |

Personal data never goes into this repository: each user's config, state, decisions, log, reports and library
copy stay in `~/.claude/harness-sync/`.

See [docs/CURRENT_SKILL.md](docs/CURRENT_SKILL.md) for how a run works and
[docs/FUTURE_SUGGESTIONS.md](docs/FUTURE_SUGGESTIONS.md) for what comes next.
