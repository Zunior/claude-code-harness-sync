# Harness Sync

A Claude Code plugin that improves your existing harnesses: the user level (`~/.claude`), the Claude Desktop
config, and the CLAUDE.md, rules, skills, agents, hooks, settings and memory of the projects you pick. It checks
them against the current official Claude Code docs and a shared library of practices, publishes a proposal
report, and changes nothing until you have checked the report and confirmed.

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
   /plugin install harness@team-marketplace-dev
   /reload-plugins
   ```

   The dev catalog can sit next to the stable one (`team-marketplace`); they have different names. Installing
   `harness` from it changes nothing else. For a plugin you already have from the stable catalog, read the
   dev catalog's README before you install its develop build, or both copies load.

3. Run `/harness:harness-sync`. It first asks which projects it may scan (a checklist panel, or one list in the chat
   where the panel can't show, for example in a narrow terminal); later runs show your last pick already ticked. The
   first run copies the shared practice library to `~/.claude/harness-sync/library/` and reviews everything you
   picked.

## Updates

- **Library:** every run fetches the shared library from this repository's `main` with git and merges it into
  your local copy, keeping files you changed yourself. No plugin update is needed for it.
- **Skills:** `claude plugin marketplace update team-marketplace-dev`, then
  `claude plugin update harness@team-marketplace-dev`. Claude Code keeps an installed build until `version` in
  `.claude-plugin/plugin.json` changes; if an update doesn't arrive, uninstall and reinstall the plugin.
- **Renamed on 2026-11-26** from `harness-sync` to `harness`. If you installed it under the old name, run
  `/plugin install harness@team-marketplace-dev` once; your settings move to the new name by themselves.

## Skills

| Skill                                    | Does                                                                        |
|------------------------------------------|-----------------------------------------------------------------------------|
| `/harness:harness-sync`                  | asks which projects to scan; review with a security check, a plain-language report, confirmation, apply, record; proposes a shared skill where one does a job better than yours; notes good practices for the library |
| `/harness:harness-sync-advanced`         | the same run with its advanced suggestions too: part 2 of the report proposes techniques for people who use Claude Code a lot (a plain `/harness:harness-sync` only counts them) and maps, per place, your instructions and the checks behind them; Claude never starts it on its own |
| `/harness:harness-library-refresh`       | asks which of those projects may give their practices to the library and writes them; keeps a card for each useful skill in the marketplaces you tick as your team's, so colleagues with a similar skill hear about it; re-verifies the library against new Claude Code releases; writes only the library. Run `/harness:harness-sync` first |

## Layout

| Path                     | Contents                                                                   |
|--------------------------|----------------------------------------------------------------------------|
| `.claude-plugin/`        | plugin manifest                                                            |
| `skills/`                | the three skills (one of them only starts harness-sync with `--advanced`), with their scripts (`inventory.py`, `changelog.py`, `library.py`, `security.py`, `checks.py`), `library-source.json` (where the shared library is) |
| `hooks/`, `types/`       | the checklist panel the skills ask with, and its state contract            |
| `tests/`                 | the panel's tests (`claude plugin test .`) and, in `tests/python/`, the scripts' tests (`python -m unittest discover -s tests/python`) |
| `library/`               | the shareable practice library: one file per practice, `bundles/`, generated `INDEX.md` |
| `docs/`                  | how the skills work today, the security check's patterns and sources, and ideas and open decisions for later |
| `.claude/`               | for working on this repository, not part of the plugin: `CLAUDE.md` (instructions), `settings.json` (a Stop hook that runs `hooks/repo_check.py`, the check of those instructions, and a prompt before the version changes) |

Personal data never goes into this repository: each user's config, state, decisions, log, reports and library
copy stay in `~/.claude/harness-sync/`.

See [docs/CURRENT_SKILL.md](docs/CURRENT_SKILL.md) for how a run works and
[docs/FUTURE_SUGGESTIONS.md](docs/FUTURE_SUGGESTIONS.md) for what comes next.
