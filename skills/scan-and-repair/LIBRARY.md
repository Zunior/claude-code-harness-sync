# Harness practice library: format and rules

Shared reference for the `scan-and-repair` and `library-update` skills.

## What it is

A catalog of practices for setting up a Claude Code harness: what to put in CLAUDE.md, rules, skills,
subagents, hooks, settings and memory, and how. Each entry holds **the recommended form as of the docs version
it names**: Claude's recommendation, checked against the official docs, whatever any one project chose. Beside
the practices it holds bundles and **skill cards**, which point to whole skills worth installing (below). The
library is never loaded into a session; only these two skills read it.

**Nothing per user** (decided 2026-11-23): no per-user folders, no copies of anyone's actual harness, and no
record of who applied what. Good parts of a user's harness enter as generic practices and bundles; each user's
choices stay in their own `decisions.jsonl`.

**Who writes it** (decided 2026-12-09): only `library-update`. `scan-and-repair` reads the library and
notes the practices it finds in `library-candidates.md`; the library update asks which of the projects picked in
`scan-and-repair` may give theirs, and writes entries only for those (and for practices from a suggestion or the
docs). It also writes the skill cards for the skills of the marketplaces the user ticks as the team's. The notes
follow this file's sharing rules too, apart from their section headings.

## Shareable vs personal

| Where                                   | What                                              | Shared later? |
|-----------------------------------------|---------------------------------------------------|---------------|
| library folder (`library_dir`)          | `<id>.md` per practice, `bundles/<id>.md`, `skill-cards/<id>.md`, generated `INDEX.md` | yes |
| `~/.claude/harness-sync/decisions.jsonl`| which practice was applied/declined where, why    | never         |
| `~/.claude/harness-sync/config.json`    | library location, private terms and hosts, the team marketplaces | never |
| `~/.claude/harness-sync/state.json`, `log.md` | last run, changelog version, the project pick, file fingerprints (no content) with each project's last scan, changes applied without the part they need; run history | never |
| `~/.claude/harness-sync/library-candidates.md` | practices scan-and-repair noted, by project, waiting for the library update | never as is: the library update writes allowed ones as entries |
| run reports (private artifacts, or `~/.claude/harness-sync/reports/`) | what one run changed, with project names and paths | never |
| `~/.claude/harness-sync/library-sync.json`, `library-upstream/` | the last library sync: file hashes, and the fetched shared copy | never (local cache) |

The library folder defaults to `~/.claude/harness-sync/library/`; `library_dir` in config.json moves it.
Everything else stays in `~/.claude/harness-sync/`.

**The shared copy and the sync.** The shared library is `library/` in the plugin's repository, on the branch that
`library-source.json` next to `library.py` names (`library_source` in config.json overrides it). Every run starts
with `library.py sync`: it shallow-clones or updates that branch into `~/.claude/harness-sync/library-upstream/`
and copies new and changed files into the library folder, then regenerates `INDEX.md`. A file the user changed
since the last sync is kept (deleting it takes the shared version at the next sync), files only the local copy
has stay, and nothing is deleted; `library-sync.json` holds the hash of each file as last synced. A new
`verified-against` or `verified-on` alone is not a change: such a file still takes the next shared version. When
git can't reach the shared copy, the copy inside the installed plugin is used, and from it only missing files are
added, because it can be older than the last fetch. A library folder that is itself a clone of the shared repository
(the maintainer's) sets `library_sync: false` in config.json.

**Back to the shared copy.** Entries a run adds stay in the local copy until the user sends them: `library.py share`
lists them, and `library.py share <id>...` sends the named ones as one branch and prints the page where the user opens
its pull request into the shared branch. It refuses when `check` would find a new problem there, and leaves `INDEX.md`
out, because each sync writes its own. `pull_requests` in `library-source.json` turns this on and names the folder for
the branches; without it the shared copy takes no pull requests. The shared repository adds the maintainer as reviewer
with a rule of its own (in Azure DevOps "Automatically included reviewers" on the shared branch, limited to the library
folder; set as optional, it doesn't stop the maintainer's own pushes).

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
| `level`            | `global`: about the person or the machine, and safe in every project; `project`: about a kind of project or work; `either`: depends on the user's project mix (scan-and-repair's impact check decides) |
| `tier`             | optional: `baseline` (the default, written by leaving the field out) or `advanced`; see Tiers below |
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
  `verified-on`. Changing what the entry recommends also bumps `updated`, and that makes scan-and-repair offer it
  again to targets that applied or declined the older form.
- **Never delete entries.** Mark them `superseded` or `retired` with the reason in the body, so the same idea is
  not added again later.

## Tiers

Not everybody needs everything. scan-and-repair splits its report in two: part 1, for everyone, holds the
security findings and the baseline practices; part 2 holds the advanced ones, and only an advanced run
(`scan-and-repair --advanced`, or the `scan-and-repair-advanced` skill) proposes them. A basic run counts the
advanced practices that apply in one line, judged from their `INDEX.md` line, without reading them in full.

- **`advanced`:** a technique that changes how the user steers Claude and pays off mainly for people who use
  Claude Code a lot and can look after hooks or restructured instructions: a correction turned into a check, a
  linter that runs after each edit, a CLAUDE.md rebuilt as a map that points to rules, skills and docs.
- **`baseline`** (leave the field out): everything else, and always what protects secrets and data, prevents
  lost work, or keeps the harness correct and tidy, and what someone who isn't a developer can accept with
  nothing new to learn. Security practices are never advanced.
- **Requirements follow the tier:** an advanced practice may require baseline ones; a baseline practice can't
  require an advanced one, because a basic run would propose it without its requirement (`check` enforces it).
- **Changing an entry's tier** changes where it is proposed, not what it recommends: don't bump `updated`.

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
- **No tier of its own:** its advanced members are proposed only in an advanced run, in part 2 of the report.
- **Current members only:** when a member is superseded, swap in its replacement and bump `updated`
  (`check` flags it). `status`, `superseded-by` (another bundle) and the `verified-*` fields work as for practices.

## Skill cards

Decided 2026-12-09. A skill card points to a whole skill that others can install because it does a job better
than the plain skills people write for themselves: for example one that creates Jira work items by written team
rules (issue type, parent, required fields, subtasks, release notes) where a plain one creates a bare task. The
card never copies the skill. The skill lives in a plugin in a marketplace; the card says what it is for, what it
adds, and how to install it. scan-and-repair compares each user's own skills with the cards (on their machine:
their skills never leave it) and proposes the better one; the user chooses.

Cards come from two places, both written by `library-update`: a skill `scan-and-repair` found in a user's
own harness, once it is published in a plugin (the library update's step 4), and the skills of the plugins in the
marketplaces the user ticks as the team's (its step 5, added 2026-12-09).

File `skill-cards/<id>.md`, LF, UTF-8; the id must differ from every practice and bundle id:

```markdown
---
id: jira-items-by-team-rules
title: Create Jira work items that follow the team's rules
purpose: create Jira work items (stories, tasks, subtasks, release notes) from a request in the chat
does:
  - chooses the issue type and parent by written team rules
  - creates the subtasks a task type needs
tools:
  - a Jira MCP server's create-issue tool
get: plugin: <plugin>@<marketplace> skill: <skill>
plugin-version: 1.4.0
updated: 2026-12-09
status: current
---

## Purpose
The job, in a sentence or two.

## What it adds
What it does that a plain skill for the same job usually doesn't.

## Get it
How to install it, and what to do with a similar skill of one's own: remove it, or hide it with
`skillOverrides`, so the two don't both trigger.
```

- **`purpose`** names the job so a similar skill can be recognised by it; **`does`** lists what the skill adds
  over a plain one; **`tools`** names what it calls, generically. `requires` (practice ids) is optional.
- **`get` is the only internal name on a card:** `plugin: <plugin>@<marketplace>`, then ` skill: <name>` with the
  plugin's skills the card covers (comma-separated when several skills are one job; every new card names them),
  nothing else (no URL). `check` exempts that one line from the private-name check, and enforces its form. A skill
  that isn't in a plugin yet gets no card: it has to be published in one first.
- **`plugin-version`** (optional) is the plugin's version the card was described from, or its short commit when
  the plugin has no version. `library.py marketplaces` compares it with the marketplace's current one, so the
  library update knows which cards to read again.
- **A product name is described by its kind** ("a workflow server", "an issue tracker") when it is a private term:
  the `get` line already says which plugin it is.
- **Described, never copied:** no rule text, project keys, field ids or templates from the skill, and no client,
  project or person names anywhere else on the card.
- **One card per job:** a better skill for the same job supersedes the card (`superseded-by` another card), and
  `check` refuses one skill on two current cards. `updated` bumps when what the skill adds changes, and that makes
  scan-and-repair offer it again to users who kept their own.
- **Retired** when its skill leaves the plugin or the plugin leaves the marketplace, with the reason in the body.
- **Decisions** use the card id, for the target where the user's similar skill lives: `applied` when they use the
  shared skill or added its missing steps to theirs (the reason says which), `declined` when they keep theirs.

## Decisions (personal)

`decisions.jsonl` has one JSON object per line: `date`, `practice` (entry id), `target` (`user`, `desktop` or a
project path), `status` (`applied`, `declined`, `not-applicable`, `proposed`), an optional `reason` and an
optional `item`. The latest line for a practice and target wins. Write it only through
`library.py decide <id> <target> <status> --reason "..." [--item "..."]`, which validates the id and target.

An `item` is one use of a practice, decided on its own: scan-and-repair's map of instructions and checks records the
instruction a proposed check is for, so that a no to one rule's check leaves the others open, and its check of shared
projects records each part only this user has on `team-knowledge-in-repo`. The latest line for
a practice, target and item wins (items compared without case and spacing). A decision on an item is not one on
the practice: requirements and `deps` don't count it.

A practice that is **already in place** somewhere (it was harvested from there, or the harness already does it)
is recorded as `applied` for that target, with the reason "already in place". Without that, `deps` cannot tell
that a project's requirement is met by the user level.

A requirement counts as met for a target when it is applied there, or, for `global`/`either` entries, applied at
`user` level. The second case holds only for this user: a teammate opening a shared project doesn't have it.

## Script

`library.py` next to this file:

| Command                               | Does                                                           |
|---------------------------------------|----------------------------------------------------------------|
| `list [--older-than VERSION]`         | entries, bundles and skill cards with status (and `advanced` where it applies) and last verification; oldest version |
| `check`                               | format + sharing-safety lint of entries, bundles and skill cards, exit 1 on any problem |
| `index`                               | regenerate `INDEX.md` (never hand-edit it)                     |
| `matrix [--target T] [--revised]`     | latest decision per practice and target, and per item; flags REVISED and REQUIRES UNMET |
| `deps ID --target T`                  | the `requires` tree of ID and whether T has each part (directly or via user level) |
| `bundle ID --target T`                | a bundle's members in apply order, what T has, where missing ones belong |
| `decide ID TARGET STATUS [--reason] [--item]` | append a decision on a practice or a skill card, or on one item of it |
| `marketplaces [--team A,B]`           | the marketplaces added on the machine, the team's marked; `--team` saves the team's in config.json |
| `marketplaces NAME... [--plugin P] [--fetch-to DIR]` | each plugin's skills, the file to read and the card covering each; cards whose skill is gone; `--fetch-to` reads the marketplace's repository as it is now (says when the user's copy is behind) and plugins kept in their own repository (manifest, skills, commands) |
