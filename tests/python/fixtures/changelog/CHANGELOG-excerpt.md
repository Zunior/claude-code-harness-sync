# Changelog

## 2.1.12

- Added `paths` frontmatter to rules in `.claude/rules/`, so a rule loads only for matching files
- Fixed hooks not firing after `/clear`
- Improved skill loading speed in large repositories

## 2.1.11

- Hooks: Added the `SessionEnd` hook event
- Added support for self-hosted runners in plugin marketplaces
- Added a new color theme for the terminal

## 2.1.10

- [VSCode] Added skills to the slash command menu
- Added OpenTelemetry metrics for hook runs
- Fixed a crash when settings.json is empty

## 2.1.9

- New `/loop` command to run a prompt on an interval
- Removed the deprecated `includeCoAuthoredBy` setting from settings.json; use `attribution` instead
- Bedrock: Added a region option for MCP servers

## 2.1.8

- Fixed a memory leak in long sessions

## 2.1.7

- Changed subagents to inherit the permission mode of the main conversation

## 2.1.6

- Improved startup time

## 2.1.5

- Added `--add-dir` support to the SDK

## 2.1.4

- Fixed scrolling in the transcript view

## 2.1.3

- Added the `/context` command to show what fills the context window

## 2.1.2

- Added memory imports from CLAUDE.md files in parent folders

## 2.1.1

- Added a `--settings` flag to load settings from a file
