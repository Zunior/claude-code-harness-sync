---
id: team-plugins-in-project-settings
title: Name a plugin the project relies on in its settings, and say how each person installs it
category: plugins
level: project
mechanism: extraKnownMarketplaces and enabledPlugins in the committed .claude/settings.json, with the install command in the project's README
applies-when: a project shared through git uses the skills, agents or hooks of a plugin (its instructions or skills name them), and its committed settings or README don't say where the plugin comes from and how to install it
sources:
  - https://code.claude.com/docs/en/plugins/loading#enabled-in-project-settings-but-not-installed
  - https://code.claude.com/docs/en/plugins/org#require-plugins-per-repository
  - https://code.claude.com/docs/en/plugins/install#add-a-private-marketplace
  - https://code.claude.com/docs/en/changelog
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - personal-plugins-in-local-settings
  - team-knowledge-in-repo
---

## Practice
When a project's work relies on a plugin, its committed settings name the plugin and the marketplace it comes from, and
its README gives the one command each person runs.

## Why
A skill or instruction that calls a plugin's skill works for the person who has the plugin and quietly does nothing for
everyone else. The committed settings alone aren't enough: since 2.1.349 a plugin that only the project switches on
doesn't load until each person has installed it on their own computer.

## How
- In the project's `.claude/settings.json`:

  ```json
  {
    "extraKnownMarketplaces": {
      "<marketplace>": {"source": {"source": "github", "repo": "<organization>/<repository>"}}
    },
    "enabledPlugins": {"<plugin>@<marketplace>": true}
  }
  ```

- In the README, under what a new teammate needs: trust the folder when Claude Code asks, then run
  `claude plugin install <plugin>@<marketplace> --scope project` in the project and start a new session (or
  `/reload-plugins`). With `--scope user` one install covers all of a person's projects; with `--scope project` it is
  repeated in each clone.
- Say in the README what works without the plugin, so that someone who can't install it knows what they miss.
- To see whether it worked: the **Errors** tab in `/plugin` lists a plugin that is switched on but not installed.

## Pitfalls
- The marketplace entry counts only after the person has trusted the folder. Before that, Claude Code ignores it without
  a message.
- A private marketplace is fetched with the git sign-in already stored on the computer. Claude Code never asks for one,
  so the person signs in to that git server once beforehand.
- A plugin that only one person uses doesn't belong here (`personal-plugins-in-local-settings`).
- An unattended run doesn't install it either; `CLAUDE_CODE_SYNC_PLUGIN_INSTALL=1` makes a `claude -p` run do it first.
