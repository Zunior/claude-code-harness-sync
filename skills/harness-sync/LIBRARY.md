# Harness practice library: format and rules

Shared reference for the `harness-sync` and `harness-library-refresh` skills.

## What it is

A catalog of practices for setting up a Claude Code harness: what to put in CLAUDE.md, rules, skills,
subagents, hooks, settings and memory, and how. Each entry holds **the recommended form as of the docs version
it names**: Claude's recommendation, checked against the official docs, whatever any one project chose. The
library is never loaded into a session; only these two skills read it.

**Nothing per user** (decided 2026-11-23): no per-user folders, no copies of anyone's actual harness, and no
record of who applied what. Good parts of a user's harness enter as generic practices and bundles; each user's
choices stay in their own `decisions.jsonl`.

## Shareable vs personal

| Where                                   | What                                              | Shared later? |
|-----------------------------------------|---------------------------------------------------|---------------|
| library folder (`library_dir`)          | `<id>.md` per practice, `bundles/<id>.md`, generated `INDEX.md` | yes |
| `~/.claude/harness-sync/decisions.jsonl`| which practice was applied/declined where, why    | never         |
| `~/.claude/harness-sync/config.json`    | library location, private terms and hosts         | never         |
| `~/.claude/harness-sync/state.json`, `log.md` | last run, changelog version, file fingerprints (no content), run history | never |
| run reports (private artifacts, or `~/.claude/harness-sync/reports/`) | what one run changed, with project names and paths | never |
| `~/.claude/harness-sync/library-sync.json`, `library-upstream/` | the last library sync: file hashes, and the fetched shared copy | never (local cache) |

The library folder defaults to `~/.claude/harness-sync/library/`; `library_dir` in config.json moves it.
Everything else stays in `~/.claude/harness-sync/`.

**The shared copy and the sync.** The shared library is `library/` in the plugin's repository, on the branch that
`library-source.json` next to `library.py` names (`library_source` in config.json overrides it). Every run starts
with `library.py sync`: it shallow-clones or updates that branch into `~/.claude/harness-sync/library-upstream/`
and copies new and changed files into the library folder, then regenerates `INDEX.md`. A file the user changed
since the last sync is kept (deleting it takes the shared version at the next sync), files only the local copy
has stay, and nothing is deleted; `library-sync.json` holds the hash of each file as last synced. When git can't
reach the shared copy, the copy inside the installed plugin is used, and from it only missing files are added,
because it can be older than the last fetch. A library folder that is itself a clone of the shared repository
(the maintainer's) sets `library_sync: false` in config.json. Entries a run adds stay in the local copy until
they are pushed back to the shared copy (not built yet).

## Entry format

File name = id, kebab-case: `block-credential-printing-hook.md`. LF line endings, UTF-8.

```markdown
---
id: block-credential-printing-hook
title: Block shell commands that would print credentials
category: hooks
level: project
mechanism: PreToolUse hook on the Bash and PowerShell tools
applies-when: the project's harness mentions tokens, passwords or secret stores used in shell commands
sources:
  - https://code.claude.com/docs/en/hooks
  - harvested from a user harness (2026-11-23)
verified-against: 2.1.330
verified-on: 2026-11-23
updated: 2026-11-23
status: current
---

## Practice
One or two sentences: what to do.

## Why
The failure it prevents or the gain it brings. Concrete, generic.

## How
The current recommended form: file locations, frontmatter, settings keys, a minimal example with placeholders
(`<project>`, `<secret-name>`, `src/**/*.java`). Name the docs page for details instead of copying it.

## Pitfalls
Optional: known traps, platform differences (Windows/macOS/Linux), interactions with other practices.
```

| Field              | Values                                                                                     |
|--------------------|--------------------------------------------------------------------------------------------|
| `category`         | claude-md, rules, skills, agents, hooks, settings, permissions, memory, mcp, plugins, workflow, models, context |
| `level`            | `global`: about the person or the machine, and safe in every project; `project`: about a kind of project or work; `either`: depends on the user's project mix (harness-sync's impact check decides) |
| `mechanism`        | the concrete harness feature: "CLAUDE.md line", "rule with paths:", "skill", "Stop hook"... |
| `applies-when`     | a condition testable from the harness files and the machine (OS, shells, mechanisms in use), never from a project's code |
| `sources`          | docs URLs, public article URLs, "user suggestion (date)", "harvested from a user harness (date)" |
| `verified-against` | Claude Code version whose docs/changelog the entry was last checked against                |
| `verified-on`      | date of that check                                                                          |
| `updated`          | date the **recommendation itself** last changed (not just re-verified)                    |
| `status`           | `current`, `superseded` (+ `superseded-by: <id>` or `superseded-by: native: <feature>`), `retired` |
| `requires`         | optional list of ids this practice needs to work as intended, at the same or another level   |
| `related`          | optional list of ids worth reading alongside; no effect on proposals                      |

## Rules for writing entries

- **Harness only.** An entry describes a harness mechanism and how to set it up. It never carries a project's
  facts, domain rules or procedures, even generically reworded.
- **`global` is strict.** Mark an entry `global` only when it is about the person or the machine (shell, OS,
  language, working preferences) and holds in every project. Anything about a kind of project or work is
  `project` or `either`. Global changes reach every project the user has, including future ones.
- **One practice per entry.** Before adding, read `INDEX.md` and extend an existing entry instead of
  duplicating it.
- **Current recommended form.** A practice harvested from a project is stored the way it should be done today,
  not copied as found. When the project's version works around something Claude Code now does natively, store
  the native way and say in Pitfalls what the old workaround was.
- **Generic, so it can be shared.** No names of clients, people, projects, products under NDA, hosts or
  internal URLs; no absolute paths, emails, IPs or credentials. Use placeholders. `library.py check` enforces
  the mechanical part using `private_terms` and `private_hosts` from config.json and the user's own name; add a
  term there whenever a new client or project name turns up. Wording the check can't catch (a customer's
  process described recognisably) is your job.
- **Dependencies between levels.** Practices often work as a pair across levels: a project rule that leans on a
  line in the user's global CLAUDE.md, a project skill that relies on a user-level agent or hook, a global
  preference that a project's hook enforces. Make each part its own entry, list the part it needs in `requires`,
  and keep every entry understandable on its own. `requires` must not form a cycle, and must point to a
  `current` entry (after superseding, point it to the replacement); `library.py check` enforces both.
- **Shared projects carry their own copy.** Teammates don't have this user's global harness. When a project's
  harness is shared through git, the How of a project entry says to keep the part it needs inside the project
  as well, even when the user's global harness already has it.
- **`updated` vs `verified-*`.** Re-checking an entry with no change bumps only `verified-against` and
  `verified-on`. Changing what the entry recommends also bumps `updated`, and that makes harness-sync offer it
  again to targets that applied or declined the older form.
- **Never delete entries.** Mark them `superseded` or `retired` with the reason in the body, so the same idea is
  not added again later.

## Bundles

A bundle is a named set of practices that work well **together**, for example a Windows workstation setup
(shell rules + line-ending rules + a guard hook) or a multi-agent workflow (per-stage model choice + a fan-out
skill + a read-only verifier agent). Someone can adopt it in one go instead of practice by practice. Bundles come
from combinations that prove themselves in a user's harnesses, global and project parts together, written
generically like everything else.

File `bundles/<id>.md`, LF, UTF-8; the id must differ from every practice id:

```markdown
---
id: windows-workstation-basics
title: Windows workstation basics for Claude Code
applies-when: the user works on Windows with Git Bash and PowerShell
practices:
  - <practice-id>
  - <practice-id>
optional:
  - <practice-id>
verified-against: 2.1.330
verified-on: 2026-11-23
updated: 2026-11-23
status: current
---

## Purpose
What the combination achieves, and why the parts work better together than alone.

## Notes
Optional: what to adapt per user or project, which parts are global and which are per project.
```

- **Complete under `requires`:** every practice a member requires is itself a member (`check` enforces it).
  `library.py bundle <id> --target <t>` prints the members in apply order.
- **No decisions of its own:** adopting a bundle means deciding each member practice for its target. Global
  members go to the user level, project members to the project.
- **Current members only:** when a member is superseded, swap in its replacement and bump `updated`
  (`check` flags it). `status`, `superseded-by` (another bundle) and the `verified-*` fields work as for practices.

## Decisions (personal)

`decisions.jsonl` has one JSON object per line: `date`, `practice` (entry id), `target` (`user`, `desktop` or a
project path), `status` (`applied`, `declined`, `not-applicable`, `proposed`) and an optional `reason`. The
latest line for a practice and target wins. Write it only through
`library.py decide <id> <target> <status> --reason "..."`, which validates the id and target.

A practice that is **already in place** somewhere (it was harvested from there, or the harness already does it)
is recorded as `applied` for that target, with the reason "already in place". Without that, `deps` cannot tell
that a project's requirement is met by the user level.

A requirement counts as met for a target when it is applied there, or, for `global`/`either` entries, applied at
`user` level. The second case holds only for this user: a teammate opening a shared project doesn't have it.

## Script

`library.py` next to this file:

| Command                               | Does                                                           |
|---------------------------------------|----------------------------------------------------------------|
| `list [--older-than VERSION]`         | entries with status and last verification; oldest version     |
| `check`                               | format + sharing-safety lint, exit 1 on any problem           |
| `index`                               | regenerate `INDEX.md` (never hand-edit it)                     |
| `matrix [--target T] [--revised]`     | latest decision per practice and target; flags REVISED and REQUIRES UNMET |
| `deps ID --target T`                  | the `requires` tree of ID and whether T has each part (directly or via user level) |
| `bundle ID --target T`                | a bundle's members in apply order, what T has, where missing ones belong |
| `decide ID TARGET STATUS [--reason]`  | append a decision                                              |
