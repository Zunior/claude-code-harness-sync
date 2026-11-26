# Harness Sync: current skill

As of 2026-11-26 (Claude Code 2.1.330 installed; docs and changelog checked up to 2.1.331).

Harness Sync is a pair of Claude Code skills, published as the `harness-sync` plugin in the team's dev catalog
(`team-marketplace-dev`), that improve a user's **existing harnesses as they are**:
the user level (`~/.claude`), the Claude Desktop config, and every project's harness. It checks them against
the current official docs and a library of good practices, publishes a report of proposed changes per target,
and applies only what the user confirms after checking it. Ideas outside this scope are in
[FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md).

## Scope

In scope: where harness content lives and how it is set up.

- Level (user, project, Desktop) and mechanism (CLAUDE.md line, rule, skill, hook, setting, subagent, memory).
- Wording, duplicates, conflicts between levels, dependencies between levels.
- References to harness parts that no longer exist (skills, agents, hooks, settings keys, memory pointers).
- How project memories are organised: index, types, duplicates of the user level, user preferences that belong
  at user level.

Out of scope:

- Whether a project's facts, domain rules, procedures or code references are right. The project owns them, and
  Claude Code's `/doctor prompt-audit` checks stale paths and contradictions inside a project.
- Anything beyond improving existing harnesses.

## The two skills

| Skill                      | Does                                                                                     | Writes |
|----------------------------|------------------------------------------------------------------------------------------|--------|
| `/harness-sync`            | reviews harnesses, updates the library, publishes a proposal report, applies what the user confirms, records decisions | library (no approval needed; a second time only for the user's own changes), harness files (confirmed changes only), decisions, state, log |
| `/harness-library-refresh` | re-verifies library entries against new Claude Code releases and adds practices the docs now recommend; built to run unattended | library and log only; its report is a private artifact ("Harness library refresh YYYY-MM-DD") |

## Files

The skills and the library live in this repository, pushed on 2026-11-26 to `plugin.harness-sync` in the
`<project>` Azure DevOps project (branches `main` and `develop`) and listed in the dev catalog at
`develop`. Colleagues install the plugin from that catalog; their library is a local copy that each run syncs from
`library/` on `main` (see "The library" below).

On the maintainer's machine, `~/.claude/skills/harness-sync` and `~/.claude/skills/harness-library-refresh` are
directory junctions to `skills/` here, so they load as personal skills; `library_dir` in
`~/.claude/harness-sync/config.json` points to `library/` here, and `library_sync` is `false` so a sync never
writes into this working copy. Personal data stays in `~/.claude/harness-sync/`.

| Path                                               | Contents                                                       | Shared later? |
|----------------------------------------------------|----------------------------------------------------------------|---------------|
| `skills/harness-sync/SKILL.md`                     | the procedure                                                  | yes           |
| `skills/harness-sync/LIBRARY.md`                   | library entry format and rules                                 | yes           |
| `skills/harness-sync/inventory.py`                 | inventory of every harness; change snapshot                    | yes           |
| `skills/harness-sync/changelog.py`                 | harness-related changelog lines since the last run             | yes           |
| `skills/harness-sync/library.py`                   | library lint, index, sync, decisions, dependencies, bundles    | yes           |
| `skills/harness-sync/library-source.json`          | where the shared library is: repository URL, branch, folder    | yes           |
| `skills/harness-library-refresh/SKILL.md`          | the refresh procedure                                          | yes           |
| `library/`                                         | practices, `bundles/`, generated `INDEX.md`                    | yes           |
| `.claude-plugin/plugin.json`, `README.md`          | plugin manifest and overview                                   | yes           |
| `.claude/CLAUDE.md`                                | instructions for working on this repository                    | yes (not loaded by the plugin) |
| `~/.claude/harness-sync/config.json`               | extra projects, folders to scan, excludes, library location, private terms and hosts | no |
| `~/.claude/harness-sync/state.json`                | last run, changelog version, file fingerprint snapshot (no content) | no       |
| `~/.claude/harness-sync/decisions.jsonl`           | which practice was applied or declined where, and why          | no            |
| `~/.claude/harness-sync/log.md`                    | run history, with each run's report link                       | no            |
| `~/.claude/harness-sync/library/`                  | the user's library copy (the default `library_dir`)            | its entries are the shared ones plus the user's own |
| `~/.claude/harness-sync/library-sync.json`, `library-upstream/` | the last library sync: file hashes, and the fetched shared copy | no   |
| private Claude artifacts "Harness sync report YYYY-MM-DD" | one report per run; `~/.claude/harness-sync/reports/` when no artifact can be published | no |

## How a run works

Two modes:

- **Suggestion:** the user shares a tip, article or idea. Its items drive the run, and only the area they touch
  is reviewed.
- **Review:** no suggestion. Incremental: changelog since the last run, harness files new, changed or deleted
  since the last snapshot, new projects in full, and library practices revised since their decisions. The first
  run, an empty library, or `--full` covers everything.

Steps (numbered as in `SKILL.md`):

1. **Docs:** `changelog.py` prints harness-related changelog lines since the last run and the installed version.
   The built-in `claude-code-guide` agent checks the docs for each item.
2. **Inventory (steps 2-3):** `inventory.py` lists every harness. Projects come from `~/.claude.json`, plus
   `extra_projects` and `scan_parents` in `config.json`. `--since last` compares with the snapshot.
3. **Library (step 4):** `library.py sync` first brings the shared library's new and changed practices into the
   local copy, keeping the user's own edits. Then `library.py list` and `matrix` show which practices are open for
   which target, and which bundles fit.
4. **Recommendations (step 5):** candidates from the suggestion, open practices, bundles and docs changes; a sweep
   (lift, push down, duplicates, stale references, conflicts between levels, drift between mirrored copies);
   harvest of good practices from the user's own harnesses; the impact check for every global candidate; one
   decision per candidate.
5. **Library update (step 6):** new and updated entries, `requires` links and bundles, written without asking.
   `library.py check` must report 0 problems.
6. **Proposal report (step 7):** one table grouped by target (user level, Desktop, each project). Missing
   prerequisites become earlier rows; bundle rows sit together; shared repos, memory deletions and Desktop rows
   are marked; each user-level row says how many projects it affects. The table is published as a private Claude
   artifact, one per run ("Harness sync report YYYY-MM-DD"), whose first line says no harness file has changed
   yet. The chat gets only the link, and the skill waits for the user's answer: rows to apply, changes to a row,
   or changes of the user's own. Without the Artifact tool, the report goes to
   `~/.claude/harness-sync/reports/YYYY-MM-DD.md` instead.
7. **Confirm (step 8):** the skill sums up what will happen and which outside folders the edits touch, asks "Is
   there anything you want adjusted before I start?" until the answer is no, then asks "Are you sure you want to
   start the adjustments?". On no, no harness file changes, and the next run finds the same changes again.
8. **Apply (step 9):** only the confirmed changes, in dependency order. Line endings are kept; each rule ends up
   in one place; mirrored copies follow; every change is verified by grep.
9. **Library, second update (step 10):** only for changes the user asked for that differ from the report, on yes
   or no. A change the report didn't propose becomes a generic practice (a one-off fix gets no entry); a changed
   row updates its entry only when the change improves the practice in general. Rows the user only picked or
   left out need nothing: step 6 already wrote them.
10. **Record (step 11):** a decision per proposed row, a `log.md` entry with the report link,
    `changelog.py --mark` and `inventory.py --record`. After a no, only the log entry.
11. **Final report (step 12):** the same artifact is updated with the outcome: what changed where, what was
    declined and why, the user's own changes, library changes, repos with uncommitted changes, and what the user
    must do next (Desktop edits, restarts). The chat gets the link, the counts and the next action.

## Change tracking

- At the end of a run, `inventory.py --record` saves a SHA-256 fingerprint of every harness file, grouped by level
  (user, desktop, each project), skill supporting files and memories included. No file content is stored.
- A run stopped at "Are you sure you want to start the adjustments?" records no snapshot, so the next run sees
  the same changes.
- `inventory.py --since last` marks files `NEW` or `CHANGED` and lists deleted files, new projects (reviewed in
  full) and, in a full scan, projects no longer scanned.
- A deleted file in a target means re-checking the decisions recorded as applied there.
- Without a snapshot it falls back to the last run's date and says what it can't detect.
- Both scripts refuse to overwrite a `state.json` that isn't valid JSON.

## Global changes: the impact check

A user-level change reaches every project, including ones created later. Before proposing one, the skill
compares it with each project's harness (never its code).

| What the check finds                                              | What it proposes                                   |
|-------------------------------------------------------------------|----------------------------------------------------|
| fits every project                                                | the global change                                  |
| only some projects want it                                        | the change in those projects only (the default when unsure) |
| most want it, and the others have a per-project switch            | the global change, plus a switch-off in each of the others |
| a mechanical condition narrows it (OS, `paths:` globs, a marker file) | a narrowed global change                       |
| a conflict, and no per-project switch exists                      | project changes only, never global                 |

It never writes a compromise rule ("usually X, unless ...") to fit everyone.

What a project can do about a user-level item (docs as of 2.1.331):

| User-level item              | Per-project switch                                                                 |
|------------------------------|------------------------------------------------------------------------------------|
| `~/.claude/CLAUDE.md` line   | none: both files load, and Claude may follow either when they contradict. A "project file wins" line is a convention, not enforced |
| `~/.claude/rules/<x>.md`     | `claudeMdExcludes` in the project's `.claude/settings.local.json`. The docs show no user-rules example, so test once |
| settings value (`model`, ...) | the project's value wins                                                          |
| permission rules             | lists combine; a user-level `deny` holds everywhere and no project can allow it    |
| hook                         | none for a single hook: hooks from all levels run. `disableAllHooks: true` in a project turns off every user and project hook and the status line |
| skill                        | a same-name project skill doesn't replace it; `skillOverrides` with `off` in project settings hides it |
| subagent                     | a same-name project agent replaces it                                              |

Sources: [memory](https://code.claude.com/docs/en/memory#how-claude-md-files-load),
[settings](https://code.claude.com/docs/en/settings#lists-merge-instead-of-overriding),
[permissions](https://code.claude.com/docs/en/permissions#manage-permissions),
[hooks](https://code.claude.com/docs/en/hooks#disable-or-remove-hooks),
[skills](https://code.claude.com/docs/en/skills),
[subagents](https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope).

## The library

- One generic practice per Markdown file. The frontmatter holds id, title, category, level, mechanism,
  applies-when, sources, verified-against, verified-on, updated, status, and optional `requires` and `related`.
  The body has Practice, Why, How and an optional Pitfalls section.
- It stores Claude's recommended current form, even when a project declined it (decided 2026-11-23).
- It is written once after the analysis, and again after the user's answer only for changes the user asked for
  that differ from the report (decided 2026-11-24).
- `level: global` is only for things about the person or the machine. `applies-when` must be testable from
  harness files and the machine, never from a project's code.
- `requires` links practices across levels. A shared project keeps its own copy of what it needs, because
  teammates don't have the user's `~/.claude`.
- **Bundles** are named sets of practices that work well together, complete under `requires`, and adopted
  member by member.
- **Nothing per user** (decided 2026-11-23): no copies of anyone's harness, no record of who applied what.
  Decisions stay in each user's own `decisions.jsonl`.
- Entries are never deleted, only superseded or retired. A change to what an entry recommends bumps `updated`,
  which makes the skill offer it again; a plain re-check bumps only `verified-*`.
- `library.py check` enforces the format, dependency rules, bundle completeness and sharing safety: private
  terms from `config.json`, the user's own name, absolute paths, emails, IP addresses, credentials and private
  hosts.
- **Shared copy and sync** (built 2026-11-26). The shared library is `library/` on `main` of the plugin
  repository (`library-source.json`; `library_source` in `config.json` overrides it). Every run of either skill
  starts with `library.py sync`: a shallow git clone or update of that branch into
  `~/.claude/harness-sync/library-upstream/`, then new and changed files are copied into the user's library copy
  and `INDEX.md` is regenerated. A file the user changed since the last sync is kept (deleting it takes the
  shared version next time); files only the local copy has stay; nothing is deleted. Without git access, the
  copy inside the installed plugin is used, and only missing files are added from it, because it can be older
  than the last fetch. A library change therefore reaches every user at their next run, with no plugin
  release. `library_sync: false` turns it off, for a library folder that is a clone of the shared repository.
  Entries a run adds stay in the local copy: pushing them back (item 11 in
  [FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md)) is not built yet.

## Safety rails

- Nothing in a harness changes until the user has checked the report and answered yes to "Are you sure you want
  to start the adjustments?".
- It never writes `~/.claude.json` and never prints credential values; the scripts print names only.
- No commits or pushes; the report lists repos with uncommitted harness changes.
- Each project's own rules on editing its harness are followed. An edit in a folder outside the session asks for
  permission each time. `/add-dir` or `--add-dir` in the terminal CLI skips those prompts, but the VS Code extension
  has no `/add-dir`. Never bypass mode.
- Models: Sonnet with low effort for inventory and excerpts; Opus for judgment and every edit.

## Script commands

| Command                                            | Does                                                        |
|----------------------------------------------------|-------------------------------------------------------------|
| `inventory.py [--project P] [--memories]`          | inventory of the user level, Desktop and every project (or one) |
| `inventory.py --since last` / `--since YYYY-MM-DD` | the same, with changes since the snapshot or a date         |
| `inventory.py --record`                            | save the fingerprint snapshot (end of a run)                |
| `changelog.py [--since V] [--last N] [--all] [--grep RE]` | harness-related changelog lines                      |
| `changelog.py --mark VERSION`                      | record the version and date of this run                     |
| `library.py list [--older-than V]`                 | entries and bundles with their last verification            |
| `library.py check` / `index`                       | lint the library / regenerate `INDEX.md`                    |
| `library.py matrix [--target T] [--revised]`       | latest decision per practice and target                     |
| `library.py deps ID --target T`                    | what a practice requires and whether the target has it      |
| `library.py bundle ID --target T`                  | a bundle's members in apply order and what the target has   |
| `library.py decide ID TARGET STATUS [--reason R]`  | record a decision                                           |
| `library.py sync [--no-fetch]`                     | bring the shared library into the local copy (`--no-fetch`: the plugin's own copy only) |

## Status

- Built 2026-11-23 and 2026-11-24. The scripts are tested against real harnesses and scratch data.
- The first full run was on 2026-11-24 (see `log.md`). The library holds 21 practices and 2 bundles.
- 2026-11-26: published to the dev catalog; library sync built and tested against scratch config folders and a
  local git source (first copy, no change, local edit kept, shared update, new entry, unreachable source,
  sync off).
- Not verified yet: a run from the installed plugin, where `${CLAUDE_SKILL_DIR}` points at the plugin copy.
