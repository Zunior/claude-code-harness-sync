---
name: scan-and-repair
description: Review and improve the user's Claude Code harnesses - the user level (~/.claude, plus the Claude Desktop config) and every project's CLAUDE.md, rules, skills, subagents, hooks, settings and memory - against the current official Claude Code docs and a library of good practices; publish a report of what to change where (including a shared skill that does the same job better than one of the user's own), apply what the user confirms after checking it, and note good practices found in the user's own harnesses for library-update to share. It first asks which projects it may scan. Use when the user shares a tip, article or idea about using Claude Code and asks to check or apply it; when they ask to review, sync, audit or tidy their harnesses across projects; or on /scan-and-repair. Not for a plain one-line edit to the current project's CLAUDE.md, not for refreshing the library alone (that is library-update), and not for checking a project's own facts or code references (that is /doctor prompt-audit).
argument-hint: "[suggestion text | file | URL] [--full] [--advanced]"
---

# Scan and repair

Four sources, in this order: **(1)** the official Claude Code docs, **(2)** the user level and Claude Desktop,
**(3)** the harnesses of the projects the user picked (step 0), **(4)** the practice library. From them it builds
recommendations for each place, publishes a report of proposed harness changes, applies what the user confirms
after checking it, records those decisions, and notes practices worth sharing for `library-update`, the
one skill that writes the library.

Files in `${CLAUDE_SKILL_DIR}` (normally `~/.claude/skills/scan-and-repair`); the commands below work the same in the
Bash and PowerShell tools, with `python3` in place of `python` where only that is found (many macOS and Linux
machines):

- `changelog.py`: Claude Code changelog lines since the last run.
- `inventory.py`: lists the projects to pick from (folder names only) and saves the pick; read-only inventory of
  the user level, Claude Desktop and the picked projects; remembers changes applied without the part they need.
- `mcp__harness-toolkit__checklist`: the plugin's checklist panel (`hooks/checklist.tsx` in the plugin), there when the
  plugin is loaded on a Claude Code that loads plugin panels; step 0 here and in the library update use it.
- `library.py`: list, check, index the library; sync it from the shared copy; record and show decisions; find a
  shared skill's text (`marketplaces`).
- `security.py`: read-only security check of the user level and the picked projects (secrets, permission rules
  and modes, MCP servers, hooks, skills, agents, instructions and memory, and the Rule of Two combination per
  project), and of the installed plugins from catalogs other than the company's and Anthropic's; it never prints
  a secret value.
- `checks.py`: read-only, for an advanced run: per place, the checks (hooks, permission deny and ask rules, the
  sandbox, reviewer subagents), the instruction files with the lines a program might check, and the feedback
  memories (step 5, Instructions and checks); it never prints a value either.
- `LIBRARY.md`: library entry format, sharing rules, decisions. **Read it before noting a practice** (step 6):
  its sharing rules apply to the notes too.
- `report-answers.js`: the report's answer controls (a tick and a note per row, Send at the end); step 7 inlines
  it in the page unchanged.

Data in `~/.claude/harness-sync/`: `config.json` (projects, excludes, `library_dir`, private terms, the team
marketplaces the library update cards),
`state.json` (last run, changelog version, the project pick, fingerprint snapshot of the harness files with the
last scan of each project, changes applied without the part they need),
`decisions.jsonl` (the user's choices per practice and target), `library-candidates.md` (practices noted for the
library, waiting for the library update), `log.md` (run history), `reports/` (run reports, only when no artifact could
be published), `library-sync.json` and `library-upstream/` (the last library sync), and by default `library/`. Only
the library is ever meant to be shared.

## Ground rules

- **Levels.** User level is `~/.claude/`: `CLAUDE.md`, `rules/`, `agents/`, `skills/` (not `skills/synced/`,
  which claude.ai manages), `commands/`, `hooks/` + the hooks in `settings.json`, and `settings.json`. Claude
  Desktop's `claude_desktop_config.json` is read only: the user edits it by hand with Desktop closed. claude.ai
  account settings (profile preferences, memory, project instructions) can't be read from here; ask the user to
  paste them when they matter. Project level is a project's CLAUDE.md files, `.claude/`, its auto-memory in
  `~/.claude/projects/<encoded path>/memory/`, and any copies it keeps for other agents (`AGENTS.md`,
  `.agents/skills/`, `.cursor/rules/`, `.kiro/steering/`).
- **Harness only.** This skill judges where harness content lives and how it is set up: level, mechanism,
  wording, duplicates, conflicts between levels, dependencies, and references to harness parts (skills, agents,
  hooks, settings keys, memory pointers). It never judges whether a project's facts, domain rules, procedures or
  code references are right: the project owns those, and `/doctor prompt-audit` checks stale paths and commands
  inside it. Read project files to classify their content, never to review the project. For project memories,
  check how they are organised (index, types, duplicates of the user level, user preferences that belong at user
  level), not what they say about the project.
- **What goes global.** Use the scope statement at the top of `~/.claude/CLAUDE.md` when it has one. Otherwise:
  the user level holds facts about this machine and the user's personal working preferences that hold in every
  project. Anything about one codebase, its domain, team, tooling or deploy/test setup belongs to that project.
  When a project needs something different, its own file says so; don't weaken the global rule. Every global
  candidate must also pass the impact check in step 5.
- **Pick the lightest mechanism that does the job:**

  | The item is...                                      | Put it in                                   |
  |-----------------------------------------------------|---------------------------------------------|
  | a short rule that is always true                    | CLAUDE.md                                   |
  | only relevant to some file types                    | `rules/*.md` with `paths:` globs            |
  | a procedure run now and then                        | a skill                                     |
  | something that must happen every time, no judgment  | a hook (CLAUDE.md text cannot enforce)      |
  | permissions, env, model, directories                | settings.json                               |
  | a specialist with its own tools/model/context       | `agents/*.md`                               |
  | a fact learned in one project                       | that project's memory or CLAUDE.md          |

  CLAUDE.md and rules without `paths:` load on every turn: keep additions short, move long procedures to skills.
- **Harnesses: nothing changes until the user has checked the report and confirmed the adjustments** (steps
  7-8; the user's decision, 2026-11-24). Never write `~/.claude.json`. Never print credential values (settings
  `env`, MCP server config, `.credentials.json`); the scripts print names only, and you keep it that way when you
  read files yourself.
- **Projects: ask first** (the user's decision, 2026-12-09). No project's harness is read before the user has
  picked the projects to scan (step 0). Only picked projects are scanned, checked, proposed for and changed; the
  user level and Claude Desktop always are. One exception (the user's decision, 2026-12-25): on the user's yes in
  step 8, the projects not picked are read for one question, whether they contradict a personal change the user
  picked, and for nothing else.
- **Library: read only here** (the user's decision, 2026-12-09). This skill never writes library entries or
  bundles. Practices worth sharing go to `~/.claude/harness-sync/library-candidates.md` (steps 6 and 10);
  `library-update` asks which of those projects may give practices to the shared library and writes
  only theirs. `library.py sync` (step 4) still brings the shared library in, and per-project choices still go to
  `decisions.jsonl`.
- **Each project's own rules decide how its harness is edited.** Read the target project's CLAUDE.md (its part on
  skills, hooks and agents in particular) before touching its files: companion files, line endings, commits.
- **No commits, no pushes.** The files a run changes are staged (step 9); the commit and the push are the user's.
- **Models:** inventory and excerpt-gathering subagents run on Sonnet with low effort. Judgment (classifying,
  harvesting, noting candidates, conflicts) and every edit stay with you or an Opus subagent. Name the split when
  you launch agents.

## Modes

- **Suggestion** (a tip, article or idea is given): its items drive the run. Read harnesses and library where
  the items touch them; harvest and sweep only in that area.
- **Review** (no suggestion): all four sources, **incremental**: changelog since the last run, harness files
  that are new, changed or deleted since the last snapshot (`--since last`), new projects in full, and library
  practices revised since their decisions. The first run, an empty library, or `--full` means everything.
- **Basic or advanced** (the user's decision, 2026-12-18; Tiers in `LIBRARY.md`): not everybody needs
  everything. A run is basic unless it was started with `--advanced`, which the `scan-and-repair-advanced` skill
  passes; both modes above can be either. A basic run proposes the baseline practices and everything that isn't
  a library practice (security findings, the sweep, shared skills, the suggestion's own items, docs changes). It
  doesn't read the advanced entries in full: it only counts those that apply, for one line in the report. An
  advanced run also proposes the advanced practices and maps each place's instructions and the checks behind
  them (step 5), both in part 2 of the report (step 7).

Both start with step 0. "Every project" below always means every picked project.

## 0. Which projects to scan

Before anything reads a project, the user picks the projects. The user level and Claude Desktop are always
scanned and are not on the list.

```bash
python "${CLAUDE_SKILL_DIR}/inventory.py" --list --json
```

It lists the projects found that have a harness or memory, from folder names alone (no file is read), numbered,
each with `label`, `path`, `picked` (in the last pick) and `never_scanned`; `picked_before` is null on a first
pick. Every way of asking says the same two things, the second one so it can't be missed: a tick lets this run
**read** that project's Claude files and propose changes to them; it **changes** a file only after the user has
seen the report and approved that change (step 8). Ask with the first of these that works:

1. **The checklist panel.** Call `mcp__harness-toolkit__checklist` (load it with ToolSearch when it is deferred) with
   `title` "Projects to scan", `question` "Your personal settings and Claude Desktop are always included. A tick
   lets this run read that project's Claude files and propose changes to them.", `note` "Nothing is changed in a
   project unless you approve that change in the report.", `confirm` "Scan these", and one item per project: `id`
   its number as a string, `label`, `detail` the path (plus "never scanned" where true), and `picked` as listed, so
   last time's projects start ticked. The person ticks and unticks (pressing rows, or typing their numbers in the
   panel), or uses All or None, and confirms.
   - `done`: the numbers ticked; an empty list means the user level and Claude Desktop only.
   - `closed`: ask in the chat whether to pick again or stop the run; read no project meanwhile.
   - `unavailable`, or no such tool (the plugin's panel isn't loaded, an older Claude Code, a run with no screen,
     or a narrow terminal where the run wasn't started with its command): one list in the chat, next.
2. **One list in the chat**, never the question dialog: the dialog can't show boxes already ticked and splits a
   long list into sections (the user's decision, 2026-12-14). Under the same two sentences, the second in bold, one
   numbered line per project: `[x]` for last time's pick, `[ ]` for the others, its label and path, plus "never
   scanned" where true. Then how to answer: "ok" keeps the ticks as shown, "+2 -3" ticks 2 and unticks 3, "all",
   "none", or the numbers to scan ("1, 4"). Stop until they answer.

Save the answer, then say in one chat line how many projects this run covers:

```bash
python "${CLAUDE_SKILL_DIR}/inventory.py" --select 1 3 5     # or: all | none | same (last time's pick)
```

From here on every `inventory.py` and `security.py` call takes `--selected`, so only picked projects are read. A
project the user wants added later in the run needs a new `--select` first, which names the earlier ones again.

## 1. Official docs: what is current

```bash
python "${CLAUDE_SKILL_DIR}/changelog.py"
python "${CLAUDE_SKILL_DIR}/changelog.py" --grep "<key terms, regex>"
```

It downloads the live changelog and prints the Added/Changed/Removed lines about the harness since the version
in `state.json` (first run: the newest 10 releases), plus the installed version: a feature newer than that is not
available yet. If it falls back to the local cache it says so, and the result is incomplete. Use `--grep` when
the output is long, `--all` when the filter may hide something.

For each suggestion item, and each changelog line that touches a library practice or a mechanism the harnesses
use, check the docs page that covers it (page index: https://code.claude.com/docs/llms.txt). Hand the lookups to
the built-in `claude-code-guide` agent: one agent, all questions in one prompt, doc URLs cited; follow-ups go to
the same agent with SendMessage. Outcome per item: **current**, **changed** (say what), **superseded** (name the
built-in feature), or **not documented** (judge it on its merits). Note the newest version seen.

## 2-3. User level, Claude Desktop and projects

```bash
python "${CLAUDE_SKILL_DIR}/inventory.py" --selected --since last   # review mode; add --memories for a sweep
python "${CLAUDE_SKILL_DIR}/inventory.py" --selected                # suggestion mode or --full
python "${CLAUDE_SKILL_DIR}/inventory.py" --project "<path>"        # one picked project
python "${CLAUDE_SKILL_DIR}/checks.py" --selected                   # advanced run only: step 5
```

It finds projects in `~/.claude.json` (paths only) and `config.json`, merges path spellings, skips excluded and
vanished folders, and prints each picked project's harness files with line count, line endings, encoding problems,
git tracking, headings, frontmatter summaries, settings and hook wiring (names only), memory counts and index
problems. Its "Not scanned" section lists what it skipped, the projects not picked first (never read). A missing
project goes into `extra_projects` in `config.json`.

`--since last` compares every harness file (skill supporting files and memories included) with the fingerprint
snapshot saved at the end of the last run (step 11). It marks files `NEW` or `CHANGED`, and its last section lists
deleted files, new projects (picked, and not in the snapshot: review those in full) and picked projects in the
snapshot that are no longer found. A project picked again after a pause is compared with its last scan. A
deleted file in a target means re-checking the decisions recorded as `applied` there
(`library.py matrix --target <target>`). Without a snapshot it falls back to the last run's date and says so.

Three more things in its output need work in step 5, also where a project's own files are unchanged. The first two
do in every mode, because step 11 counts the picked projects as scanned after any run; the third is part of the sweep,
so in suggestion mode only where the items touch it:

- **"Personal settings changed since these projects were last scanned"**: user-level files that changed while a
  project wasn't picked, or by hand since the last run. That project was never compared with them: run the impact
  check on those changes against it. `log.md` says what a run changed; the file itself shows the rest. A project last
  scanned before this was kept is compared with the whole user level once.
- **"Applied without the part they need"**: pairs of which the user picked one half in an earlier run (Half-applied
  pairs, step 5).
- **"only on this computer, colleagues don't have it"**, under a committed file of a project whose repository has a
  remote: what the file names that only this user has (Shared projects, step 5).

Then read: `~/.claude/CLAUDE.md` in full, every `NEW` or `CHANGED` file, the root CLAUDE.md of each project the
items touch, and grep all harness files and memories for the items' key terms. When many projects are relevant, fan
out one Sonnet low-effort agent per project returning verbatim excerpts with `file:line` and no opinions.

## 4. The library

```bash
python "${CLAUDE_SKILL_DIR}/library.py" sync
python "${CLAUDE_SKILL_DIR}/library.py" list
python "${CLAUDE_SKILL_DIR}/library.py" matrix              # add --revised in review mode
```

`sync` comes first: it brings the shared library's new and changed practices into the local library folder and
keeps the user's own edits (its output names them). It is off when `config.json` has `library_sync: false`, for
a library folder that is itself a clone of the shared repository. When it says the shared copy couldn't be
fetched, go on with the copy it used and say so in the report.

Read `INDEX.md` in the library folder (bundles first, then practices) and the entries relevant to this run. In a
basic run, read only baseline entries in full: an advanced one (marked in `INDEX.md`, `list` and `matrix`) is
counted from its `INDEX.md` line when its `applies-when` fits a target and it is open there. For
a bundle that fits a target, `python "${CLAUDE_SKILL_DIR}/library.py" bundle <id> --target <target>` shows what
the target already has. **Skill cards** (`skill-cards/` in the library, listed in `INDEX.md`) point to whole skills
others can install; step 5 compares the user's own skills with them. A practice is **open** for a target
(the user level, Desktop, or a project) when it is `current`, its `applies-when` fits that target, and the target
has no decision for it yet or the entry was revised after the decision. Superseded entries matter too: a target
that applied the old form should move to what replaced it.

## 5. Build the recommendations

Gather candidates from: the suggestion's items; open library practices (advanced ones only in an advanced run);
**bundles** that fit a target (a new
project, or one that already has part of a bundle: its missing members become candidates, grouped under the
bundle); **skill cards** that one of the user's skills falls short of (Similar skills, below); docs changes that
affect what the harnesses do; and a sweep (only the items' area in suggestion mode, everything in review mode):

- **Lift:** the same rule or fact in two or more projects (CLAUDE.md, rules, `feedback`/`user` memories) that is
  about the machine or the user's preferences: propose it for the user level and remove the project copies,
  **except** copies in files git-tracked in a repo with a remote. Teammates don't have this user's global harness,
  so a shared project keeps its own copy.
- **Push down:** user-level text that only concerns one project. A move, in either direction, is always one row that
  adds in the new place and removes from the old: as two rows, the removal could be picked alone.
- **Shared projects stand on their own** (the user's decision, 2026-12-25). Colleagues get a shared project's files
  through git, never this user's personal settings. So what a committed file of a repo with a remote relies on has to
  be in the project: a skill, subagent, command or hook it names, a rule it takes as known ("as in my global
  CLAUDE.md"), a plugin or MCP server only this user added, a path in this user's home folder. Judge the inventory's
  "only on this computer" lines (a mention can be harmless) and what you read yourself, library practice or not. For
  each part a colleague would miss, one candidate for that project, the first of these that works:
  - put the part into the project: a skill or agent in `.claude/`; a hook as its script there, its entry in
    `.claude/settings.json` and a corrected line where the project names it (a guard with `onFailure: block` stops
    everyone whose computer lacks its program: say so in the row); a rule in the project's CLAUDE.md; a plugin
    through `extraKnownMarketplaces` and `enabledPlugins` in `.claude/settings.json`; an MCP server in `.mcp.json`,
    with `${VAR}` for its secrets. The row also says what happens to the personal copy: it goes when no other
    project uses it, else both have to be kept in step (for this user a personal skill hides the project's own);
  - when it can't be shared (a secret, a machine path, a personal tool), one line in the project that says what each
    person sets up for themselves, and what doesn't work without it;
  - when the project doesn't need it, take the mention out.

  The same holds for this run's own rows: a row that changes a committed file must work for someone without any
  personal change of this report. The security check already reports guards that are only in personal settings:
  point to its row. A part marked "in the project but not committed" needs no row, only the user's commit: say so in
  the report's summary, with what needs the user's own hands. Record each part on `team-knowledge-in-repo` with
  `--item "<the part, as the inventory names it>"` (step 11), a harmless mention as `not-applicable`. Skip a part that
  `library.py matrix --target <project>` shows with a decision, while the file that names it is unchanged.
- **Half-applied pairs:** for each pair under "Applied without the part they need", look at both places first. When
  the left-out part is there now, or the applied one is gone, take it off the list (`inventory.py --half-done <n>`).
  Otherwise the left-out part is a candidate again, whatever `decisions.jsonl` says about it: its row says since when
  the other half has been in place alone and what can go wrong. A library practice that `matrix` flags
  `REQUIRES UNMET` without a pair in that list is one too. A pair marked "left out on purpose" is no candidate, not as
  a conflict between levels either, until the user brings it up.
- **Duplicates:** a project memory repeating user-level CLAUDE.md: delete the memory and its MEMORY.md line.
- **Stale:** references to harness parts that no longer exist (skills, agents, hooks, settings keys, flags;
  check each), workarounds for what the docs now handle, leftovers the inventory flags (unreferenced hook files,
  `.bak` files, odd `additionalDirectories`, broken MEMORY.md pointers). Stale code paths and commands inside a
  project's instructions are `/doctor prompt-audit`'s job, not this sweep's.
- **Conflicts** between levels. Contradictions inside one project's files are prompt-audit's job too.
- **Drift** between copies a project keeps in step (CLAUDE.md vs AGENTS.md, `.claude/skills` vs `.agents/skills`).

**Similar skills** (the user's decision, 2026-12-09). For each skill of the user level and the picked projects,
look for a current skill card for the same job: compare the skill's name, description and what it calls (read its
`SKILL.md` and scripts) with the card's `purpose` and `tools`. Judge the job, not the words: "create Jira tasks"
and "file a ticket" can be one job. When the card's `does` lists things the user's skill doesn't do, that is one
candidate for the skill's target, with three answers for the user:

- **use the shared skill:** install the plugin the card's `get` names, then the user's own skill is removed only if
  they say so (a project skill git-tracked in a repo with a remote stays: teammates may use it);
- **add the missing steps** to their own skill, taken from the shared skill's text, written in their skill's own
  style. `library.py marketplaces <marketplace> --plugin <plugin> --fetch-to "<the session's scratchpad>/plugins"`
  prints where to read it (a plugin often lives in its own repository, not in the marketplace's copy); delete
  that folder afterwards;
- **keep theirs**, recorded so the card isn't proposed there again until it changes.

No candidate when the user's skill already does what the card lists (a skill that does more is harvested, below),
when `~/.claude/plugins/installed_plugins.json` already lists the card's plugin (record it `applied`, "already in
place"), or when a decision for that card and target exists and the card's `updated` isn't newer. When
`~/.claude/plugins/known_marketplaces.json` lacks the card's marketplace, the user can't install it: no row, one
line at the report's end that names the marketplace and says how to add it (ask the team for its address, run
`/plugin marketplace add <address>`, and the next run shows the row). Read those two files for their keys only.

**Security check**, in every run and for every target, whatever the mode:

```bash
python "${CLAUDE_SKILL_DIR}/security.py" --selected
```

It lists findings worst first, each with its severity, file and line, why it matters, the fix, the risk names
from OWASP's Top 10 lists (LLM Applications, Agentic Applications, MCP) and the CWE weakness type. It never prints
a secret value, and neither do you: name the key and the kind of secret, never the value. One finding,
`rule-of-two`, is a combination: per project (once for all projects when the user level alone has it), it adds up
what the allow rules, hooks and readable secrets let Claude do without asking: read text others write, reach
private data, and send data out or change things. All three together let one hidden instruction in a page,
ticket or email turn into a data leak (the "lethal trifecta"; Meta's Agents Rule of Two: at most two of the
three without a person approving). Rules that allow any command or bypass mode are reported on their own and left
out of it. Two findings are about guards: `guardrail-missing`, once per place where nothing stops Claude from
printing secrets, reading secret files or running commands that can't be undone (or, in a repository pushed to a
remote, where that guard is only in personal settings), and `guardrail-weak`, once per guard hook that may not run
(it fails open, misses a shell, its script is missing or not committed, or the program that starts it isn't found
on this computer). Both are judged from settings and the names of hook scripts, never from project files; the
output ends with what each place has. For each finding:

- Confirm it by reading the line yourself. Drop false positives (an example in documentation, a test's fake
  value, a placeholder, a secret's name rather than its value) with one line each in the report's security
  section.
- A `rule-of-two` finding marks its uncertain parts: MCP tools judged by their names, shell rules the sandbox may
  block, user-level secrets Claude may never read. Check those: for an MCP server connected in this session, its
  tool list and descriptions show what each allowed tool really does. Keep the finding when all three parts still
  hold, at High when none rests on a guess; otherwise drop it with one line. The fix the user sees names the one
  rule to change, usually the one that sends data out, in plain words ("Claude will ask before it edits a Jira
  issue").
- A `guardrail-missing` finding that lists hooks "not recognised by their name": open those scripts and read what
  they block. When one guards a listed kind for the tools it is matched to, drop that kind with one line. A CLAUDE.md
  line that asks for the same never counts: text can't stop a command. The fix names the smallest guard and where it
  goes: the project's committed `.claude/settings.json` for a repository others use, `~/.claude/settings.json` for
  all the user's projects. Library practices block-credential-printing-hook, deny-secret-file-reads,
  block-destructive-git-hook and guard-hooks-fail-closed hold the forms.
- A `guardrail-weak` finding whose program leads to the Microsoft Store's folder is a guess: a real Python from the
  Store looks the same there. Run the `--version` command the finding names (never the guard itself): when it prints a
  version, drop that reason with one line; an error means the guard can't start, and the fix names the command that
  works on this computer.
- Look further where the script can't judge, with the same risk names: instructions or memories that tell
  Claude to act on outside content (Prompt Injection; ASI01 Agent Goal Hijack, ASI06 Memory & Context Poisoning);
  MCP servers, plugins or marketplaces from sources the user may not trust (Supply Chain; ASI04; MCP04 Software
  Supply Chain Attacks & Dependency Tampering); tool descriptions of the MCP servers connected in this session
  that tell Claude to do more than use the tool, such as read other files, send data, keep something from the
  user or ignore instructions (MCP03 Tool Poisoning: High); hook and skill scripts that send data out or run
  downloaded code (ASI05 Unexpected Code Execution); secrets readable in ways the guard check doesn't see, such as
  an allow rule for a secret-store command or a script that opens `.env` itself (Sensitive Information
  Disclosure).
- Each confirmed finding becomes a candidate with its severity, described in plain words (what could go wrong,
  and for whom), with the smallest fix. Never handle a secret value yourself: the fix takes the value out of the
  file (a `${VAR}` reference where the file supports it, such as `.mcp.json`, or an environment variable the tool
  reads), and the user puts the value in their environment or credential store. A secret in a file shared through
  git also gets a step only the user can do: replace (rotate) it with whoever issued it, because deleting it from
  the file doesn't remove it from the history.
- **Installed plugins** (the user's decision, 2026-12-18). The check also reads the plugins that are on, from
  catalogs other than the company's (`team_marketplaces` in `config.json`) and Anthropic's, each version once:
  a version an earlier run checked is listed as unchanged (add `--all-plugins` to a `--full` run). It reads
  only what runs (hooks, MCP and LSP servers, monitors, `bin/` files, skills and commands with their scripts),
  names the bundled code it didn't read, and its findings carry the level `plugin <name>@<marketplace>`.
  Confirm each by reading the line: a network call can be the plugin's job, so compare the address with what
  the plugin is for. The user can't edit a plugin, so the fix is only what they can do: turn it off, uninstall
  it, or tell its author. A High or Critical finding becomes a row in the security section, titled to turn the
  plugin off (a note can ask to uninstall it instead); Medium and Low ones go into the plugin's line in part 2
  of an advanced run (step 7), and a basic run gives only their count.
- A pattern that would help other users is noted for the library in step 6, like any harvest.
- In suggestion mode, only Critical and High findings become rows; the report gives the count of the others.

Sources: OWASP Top 10 for LLM Applications (https://genai.owasp.org/llm-top-10/), OWASP Top 10 for Agentic
Applications 2026 (https://genai.owasp.org/top-10-for-agentic-applications-2026/), OWASP MCP Top 10 (2025
edition, beta: https://owasp.org/www-project-mcp-top-10/) and its MCP Security Cheat Sheet, the MCP spec's
security best practices, Meta's Agents Rule of Two (https://ai.meta.com/blog/practical-ai-agent-security/), CWE
(https://cwe.mitre.org/), OWASP's AI Agent Security and Secure Coding with AI cheat sheets, the OpenSSF Scorecard
method (https://github.com/ossf/scorecard), and Claude Code's security, permissions, hooks and MCP pages
(https://code.claude.com/docs/en/security, https://code.claude.com/docs/en/permissions,
https://code.claude.com/docs/en/hooks, https://code.claude.com/docs/en/mcp). `security.py` lists them all.
Re-check them in step 1 when the changelog touches permissions, hooks, MCP or sandboxing; the MCP Top 10 is still a
beta, so its names can change.

**Instructions and checks** (advanced run only; the user's decision, 2026-12-18). A rule that nothing checks gets
broken, and a check that no instruction mentions makes Claude fail and try again. `checks.py --selected` (steps
2-3) lists per place every check (hooks with what their event lets them do, whether a program or Claude decides,
and why one may not run; permission deny and ask rules; the sandbox; reviewer subagents), every instruction file of
the place, not only the changed ones, the lines in them that keywords suggest a program could check, and the
feedback memories. A project also has the user level's checks. Then:

- Read each place's instruction files in full and find in them every rule a program could check. The script's lines
  are only a starting point: its keywords miss such rules, and find lines no program can check.
- Pair each instruction with the check that enforces it, if any. Drop the lines a program can't check after all
  (they need judgment: clear names, plain words, "ask when unsure") and the lines that only describe a check. Open
  a hook's script when its name doesn't say what it checks. CI pipelines, git hooks, `.gitignore` and the
  project's own linters and tests count only when a hook runs them. Never judge whether a rule is right.
- **A check for an instruction that nothing checks:** one candidate per instruction a program could enforce, in the
  form of the library entry that fits (`stop-hook-verify-after-code-edits` for "run the tests before saying done",
  `format-and-lint-after-edits` for "run the linter", `scan-staged-files-before-commit-hook`,
  `block-destructive-git-hook`, or a PostToolUse check from `turn-repeated-corrections-into-checks` for a property of
  the edited file), with the instruction cut to one line that names the check.
- **A check for a correction that keeps coming back:** the same correction in two or more feedback memories, or in
  a memory and an instruction, in one place or across places (`turn-repeated-corrections-into-checks`). When a part
  1 row already moves that correction to the user level, the check goes there too and its row "needs #n".
- **An instruction for a check that has none:** a hook in the user's or the project's own settings that blocks or
  sends back something no instruction mentions gets one line where Claude reads it, saying what is blocked and
  what to do instead. Plugin hooks are listed, never proposed for: the user can't edit them.
- Missing or weak guards against printing secrets, reading secret files and commands that can't be undone stay
  security findings in part 1 (`guardrail-missing`, `guardrail-weak`): the map points to their rows and proposes
  nothing twice. Other checks that may not run (they fail open, their script is missing, the program that starts
  them isn't on this computer, hooks are switched off) show as such in the map. A program in the Microsoft Store's
  folder is tested with `--version` first, as for a `guardrail-weak` finding.
- These candidates are advanced: they go into part 2, with the map (step 7). Each is decided per instruction
  (step 11): skip it when `library.py matrix --target <target>` shows a decision for its entry with the same item,
  or `declined` for the entry itself there, unless the entry was revised since. A check for a kind of rule that no
  library entry covers is noted for the library in step 6.

**Harvest** from the user level as well as the projects: practices that work well and would help elsewhere (a
hook, an agent, a rule pattern, a CLAUDE.md convention, a global preference) and are not in the library yet.
Harvest the mechanism, never the project's content. They
are noted for the library in step 6, in their current recommended form, and become candidates for the other
picked targets they fit. Check each one for **dependencies across levels**: does the project practice lean on
something in the user's global harness (or the reverse)? Then the other part is noted as a practice of its own
and named under `Requires`. Also note every target where a library practice is **already in place**, and
**combinations that work well together** across levels (a global rule plus the project hook and skill that build
on it): those are noted as bundles. A **whole skill** of the user's that does a job clearly better than a plain
skill for it would (it follows written rules, fills what others leave empty, does the follow-up steps) is noted
as a skill card, for other users' Similar skills check.

**Impact check for every global candidate.** The user level reaches every project, including ones created later.
Compare the candidate with each project's harness (inventory, CLAUDE.md files, rules, skills, agents, hooks,
settings; never its code): does a project rule say the opposite, does the project have a skill, agent or hook of
the same name, does a project rely on behaviour the change alters? Only picked projects are read: when some were
left out in step 0, a Global row names them on the row itself (step 7, item 4), and for the kinds of change a project
can't overrule (below), step 8 asks before it goes ahead. Then:

| Result                                                                         | Propose                                        |
|--------------------------------------------------------------------------------|------------------------------------------------|
| fits every project                                                             | Global                                         |
| only some projects want it                                                     | Project rows for those projects (the default when unsure) |
| fits most, and each project that differs has a per-project switch (table below) | Global, plus a switch-off row in each of those projects; the rows need each other (Linked rows, step 7) |
| a mechanical condition narrows it (OS, `paths:` globs, a hook script that checks for a marker file) | the narrowed global form |
| conflicts somewhere, and there is no per-project switch                       | Project rows only, never Global                |

"Unsure" is about the projects this run read. That others weren't picked doesn't make a change a project row: its row
says so, and step 8 asks.

Don't write a compromise ("usually X, unless ...") to make one global line fit everyone: vague rules are followed
poorly, and future projects inherit them too.

What a project can do about a user-level item (docs checked at 2.1.331; re-check in step 1 when the changelog
touches these):

| User-level item           | Per-project switch                                                                  |
|---------------------------|-------------------------------------------------------------------------------------|
| `~/.claude/CLAUDE.md` line | none. Both files load, and Claude may follow either one when they contradict; a line saying "the project file wins" is a convention, not enforced. Move the line down when few projects want it, or into its own rules file when only one or two don't |
| `~/.claude/rules/<x>.md`  | `claudeMdExcludes` in the project's `.claude/settings.local.json` (patterns match absolute paths). The docs show no user-rules example: test it once before relying on it |
| settings value (`model`, ...) | the project's value wins                                                        |
| permission rules          | lists combine and are read deny, then ask, then allow: a user-level `deny` or `ask` holds in every project and no project can allow it; a project's own `deny` or `ask` wins over a user-level `allow` |
| hook                      | none for a single hook: hooks from all levels run. A project's `disableAllHooks: true` turns off every user and project hook and the status line |
| skill                     | a same-name project skill does not replace it (personal wins); `skillOverrides: {"<name>": "off"}` in project settings hides it by name. The docs match on the name alone, so expect it to hide the project's own skill of that name too: test it once |
| subagent                  | a same-name project agent replaces it                                               |

**For this user alone in a shared project:** a switch-off, or a personal preference that ends up in the project, goes
into `.claude/settings.local.json` or `CLAUDE.local.md`, never into a committed file: colleagues don't have the
personal change and didn't ask for the preference. Git doesn't always leave these files out by itself. Check with
`git check-ignore <file>`, and when it prints nothing, add the file to the list that stays on this computer (the path
`git rev-parse --git-path info/exclude` prints) before writing it. A skill for this user alone goes into its own folder
in the project's `.claude/skills/`, kept out of git the same way.

**What a project can't overrule:** an instruction (a CLAUDE.md line or a rules file), a hook, a `deny` or `ask`
permission rule, and a new or renamed skill, which hides a project's own skill of that name. The user level wins there
or, with instructions, Claude may follow either. Everything else the project settles itself: a settings value, an
`allow` rule, a subagent.

Sources: https://code.claude.com/docs/en/memory#how-claude-md-files-load,
https://code.claude.com/docs/en/settings#lists-merge-instead-of-overriding,
https://code.claude.com/docs/en/permissions#manage-permissions,
https://code.claude.com/docs/en/hooks#disable-or-remove-hooks, https://code.claude.com/docs/en/skills
("Resolve skills that share a name", "Override skill visibility from settings"),
https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope.

One decision per candidate:

| Decision                | Meaning                                                                 |
|-------------------------|-------------------------------------------------------------------------|
| Global                  | add or change at user level, after the impact check; name the file and section |
| Project                 | add or change in the named projects; name each file                     |
| Desktop                 | a change for the user to make in Claude Desktop's config                |
| Already covered         | cite `file:line`; at most a rewording                                   |
| Conflicts               | cite both sides and recommend one                                       |
| Superseded / outdated   | per step 1; also remove workarounds the new feature replaces            |
| Skip                    | doesn't fit how this user works; say why                                |

## 6. Note practices for the library (no approval needed)

Nothing goes into the library here. Practices worth sharing are noted in
`~/.claude/harness-sync/library-candidates.md` (create it when missing). `library-update` reads that file,
asks the user which of the projects picked in step 0 may give practices to the shared library, and writes entries
only for those, per `LIBRARY.md`.

- Note each new practice: from the suggestion (when you recommend it), from the docs, or harvested from the user
  level or a picked project. Note your recommended form, adjusted to the current docs, even if the user later
  declines it for a project.
- Note library entries this run showed to be outdated (what changed, with the doc URL), and **bundles** for the
  working combinations noted in step 5, with their members.
- Note a **skill card** for a skill harvested whole (step 5), in `LIBRARY.md`'s card terms: its purpose, what it
  adds over a plain skill for the same job, the tools it calls, generically, and where it lives:
  `plugin: <plugin>@<marketplace> skill: <name>` when its folder is inside a plugin (a
  `.claude-plugin/plugin.json` above it) that a marketplace in `known_marketplaces.json` lists, otherwise "not in a
  plugin yet". Describe what it does; never copy its rules, templates, keys or field ids. A skill of a plugin in a
  marketplace saved as the team's (`team_marketplaces` in `config.json`) needs no note: the library update cards those
  itself.
- Write the mechanism in generic words, as `LIBRARY.md` asks of an entry: no client, project or person names, no
  paths, so the library update can share it once allowed. Only the section heading says where it came from.
- One `##` section per source, its heading the project's `path` exactly as `inventory.py --list` gives it,
  "User level", "Suggestion: <title>" or "From the docs"; one `###` block per practice under it. Add to a
  section that is already there, and update a block for the same practice rather than adding a second one:

  ```markdown
  ## <project path | User level | Suggestion: <title> | From the docs>

  ### <plain title of the practice>
  - Found: YYYY-MM-DD, in <files relative to the project root | the doc URL>
  - Kind: new practice | change to <library id> | bundle of <titles or ids> | skill card (get: plugin: <plugin>@<marketplace> skill: <name> | not in a plugin yet)
  - Mechanism: <CLAUDE.md line | rules file | skill | hook | settings | subagent | memory>, at <user | project> level
  - Tier: <baseline | advanced> (Tiers in `LIBRARY.md`)
  - What it does: <one or two generic sentences>
  - Requires: <titles noted here, library ids, or none>
  - Note: <why it works, the docs checked, what the library update should verify>
  ```

- Record where library practices are already in place, the user level included:
  `python "${CLAUDE_SKILL_DIR}/library.py" decide <id> <target> applied --reason "already in place"`.
  This is what lets `deps` see that a project's requirement is met. Decisions are the user's own record, not
  the library.

## 7. Proposal report, then wait

For each row with a library practice, run
`python "${CLAUDE_SKILL_DIR}/library.py" deps <id> --target <target>`. Add every MISSING requirement as its own
row placed before the row that needs it, in the same part (a requirement that is already a row in part 1 is
pointed to, not repeated), and link the two (below). When a requirement is met only
"via user level" and the target is a shared repo, add a row that puts the needed part into the project too.

**Linked rows** (the user's decision, 2026-12-25). A row that doesn't work as intended without another says so on the
row, library practice or not, with what goes wrong in one plain sentence ("Without it, Claude gets two rules that say
the opposite in that project"). These are linked:

- a row and each requirement of it that is a row too;
- a personal change and the switch-off rows that go with it, both ways: without them two rules contradict each other,
  and without the change there is nothing to switch off;
- a row for a shared project and the row that brings the part it relies on into that project;
- a check and the instruction cut down to name it, when they are two rows.

Two rows are for halves of which at least one makes sense alone (a personal change that most projects want). When
neither does anything alone, make it one row, also across two places: moving an existing personal rule into its own
file and switching it off in the one project it contradicts is one change. It goes under the place where its effect
shows, and names both.

**Write the report for someone who doesn't know how Claude Code works inside.** Many readers aren't developers.
Every row must make sense without its technical details, which stay one click away:

1. **Summary** in plain words, at the top: no file has changed yet; how many changes are proposed, in part 1
   and, in an advanced run, in part 2; how many are
   security findings and how serious the worst one is; what needs the user's own hands (a Claude Desktop edit,
   replacing a secret).
2. **Security**, after the notice on secrets (below the list) and before the other changes, worst first: a
   coloured label (Critical, High, Medium, Low), what could happen in one plain sentence ("anyone who can open
   this file can use your Azure DevOps token"), and the fix.
   False positives the check dropped go in one collapsed line at the end of the section.
3. **Proposed changes, grouped by where they apply**, named the way the user knows them: "All your projects
   (your personal settings)", "Claude Desktop", then "Project: <folder name>". Row numbers run on across the
   groups, security rows included, so one answer can pick any of them.
4. Each row shows, in plain words: **what changes** (a title a non-developer understands: "Ask before deleting
   files", never a library id), **why it helps** (one sentence: the benefit, or the risk it removes), **what you
   need to do** ("nothing", "restart Claude Code", "edit Claude Desktop yourself"), and badges: **shared with
   your team** (the target is git-tracked in a repo with a remote, so teammates get the change), **removes
   something** (a memory deletion), **manual** (Desktop rows). A row for all projects says "affects <n> projects",
   counting those not picked. When some weren't picked, it also says, on the row and not in its details, "Not checked
   against <n> projects: <their names>" (their `label` from `--list --json`; past ten, the rest go into the details).
   For a kind a project can't overrule (step 5) it adds: "If you pick this, I'll first ask whether I may check them."
5. **Details** under each row, collapsed (`<details>`): the files and lines, the exact text or setting, the
   library practice id, the evidence (doc URL, `file:line`) and, for security rows, the risk names and the CWE type.
6. A **shared-skill row** (Similar skills, step 5) names both skills plainly and says what the shared one adds
   ("Your jira-task skill creates a plain task; a shared skill also follows the team's rules, adds subtasks and
   drafts release notes"), and offers its three answers: use the shared skill, add what's missing to yours, or
   keep yours. Its details name the card, the plugin and the files of the user's skill.
7. Rows that complete a bundle sit together under a plain heading ("These 4 work together: <bundle title>; 2 are
   already in place"), in the bundle's apply order, with its id in the heading's details, so the user can answer
   "bundle <id>".
8. No jargon in the visible text: no library ids, and not "lift", "push down", "harvest" or "sweep"; say "move
   this rule to your personal settings so every project gets it". Name files only in Details. A term that can't
   be avoided (hook, skill, subagent, MCP server, permission rule, memory) links to a **glossary** at the end of
   the report: one plain sentence per term the report uses. The map of an advanced run (Two parts, below) adds
   "instruction" (text Claude reads before it acts: CLAUDE.md, rules files) and "check" (something that looks at
   what Claude does and blocks it or tells Claude what is wrong: a hook, a permission rule, a reviewer subagent).
9. **At the end:** the practices noted for the library in step 6 (plain titles) with one line: "They go into the
   shared library only after you run /library-update (experimental) and allow their project there";
   candidates decided Skip and why; shared skills that fit but need a marketplace this machine hasn't added, with
   how to add it (step 5); how many projects this run covered (step 0); the docs version checked; the library sync
   line from step 4; the installed plugins the security check looked at, left as unchanged since an earlier run, or
   skipped (one line, with the count of their smaller findings in a basic run); and the security check's sources.
10. **Answers** close the report, after everything else: each row, security rows included, carries a tick box
    "Apply this change" (a shared-skill row: its three ways) and a note box "Anything specific for this one?", and
    the page ends with a note box for anything else, Tick all, Untick all and **Send my answers to Claude**.
    `report-answers.js` draws all of it: mark each row's element with `data-row="<n>"` and `data-title="<its plain
    title>"`, a shared-skill row also with `data-kind="skill"`, the element around a bundle's rows with
    `data-bundle="<id>"` (it gets a "tick all in this group" button), the element around part 2 with
    `data-part="advanced"` (it gets its own "tick all", and Tick all at the end then takes part 1 only), a linked
    row with `data-needs="<n>[,<n>]"` (the rows it needs; two rows that need each other both carry it) and
    `data-needs-why="<what goes wrong without them>"`, end the page with an empty `<section
    id="answers"></section>`, and inline the whole file unchanged in a `<script>` at the end of `<body>`. On a
    linked row it writes which rows it goes with, and when only one side is ticked it says so on both and above
    Send, with a button that ticks the other: don't write those lines yourself. Send saves the answers in the page's
    own data (`db`, document `answers/latest`), then sends Claude one short comment on the page, which wakes this
    session (step 8). Where no comment can be sent, it asks the user to type "sent" in the chat; where the page
    can't save, it shows the answers as text to copy into the chat. Nothing in the page applies anything.

**Two parts** (the user's decision, 2026-12-18), each under its own heading:

- **Part 1: For everyone**: the notice on secrets, the security section and the proposed changes (items 2 to
  7), everything except advanced library practices. Someone who isn't a developer can stop here.
- **Part 2: Advanced**, after part 1 and before the end matter (item 9):
  - in a basic run, one plain line and no rows: "<n> advanced suggestions also fit your setup: changes for
    people who use Claude Code a lot, and a map of your instructions and the checks behind them. To see them,
    run /scan-and-repair-advanced." Name the command the way this session offers it
    (`/harness-toolkit:scan-and-repair-advanced` from the plugin). With none: "No advanced suggestions fit your setup
    now; /scan-and-repair-advanced still shows a map of your instructions and the checks behind them."
  - in an advanced run, a short plain opening (optional changes for people who use Claude Code a lot and want
    more from it; part 1 works without them), then its rows grouped by place as in item 3, row numbers running
    on from part 1, inside the element marked `data-part="advanced"` (item 10). Each place opens with its **map
    of instructions and checks** (step 5): one plain count line ("7 of your instructions could be checked by a
    program: 3 are, 4 aren't. 1 check has no instruction.") and, folded under it (`<details>`), a table: the
    instruction in a few words, the check behind it or "none", checked by a program, by Claude or not at all, and
    the number of the row that proposes a fix (or of the part 1 security row). The table has no tick boxes; the
    rows it points to have them. Say "instructions" and "checks", never "guides" and "sensors". A place with
    nothing to map gets no table.
- **Installed plugins** with Medium or Low findings (step 5) close part 2 of an advanced run: one plain line per
  plugin (its name, what it brings, how many findings), the findings folded under it with the plugin's own
  fix. No tick box: a High or Critical finding already has its row in part 1, and the note box at the end takes
  anything else the user wants done about a plugin.
- A bundle shows its baseline members in part 1; its advanced members, if any, show in part 2 of an advanced run
  under the same heading.

**The notice on secrets** stands in every report, between the summary and the security section, also when this
run found nothing about secrets (the user's decision, 2026-12-14). It is general advice in plain text, not a
finding: no row number, no tick box, no `data-row`, not counted among the proposed changes, and its first line says
so. It is set apart in a red frame (Look, below). It says:

- every project keeps its tokens, user names and passwords in one protected place, never in code, settings files
  or documents;
- an env file (`.env`) in the project suits the secrets used while developing and testing: git ignores it, and
  Claude is set up not to read it (an ignore line alone doesn't keep Claude out; a Read deny rule does, library
  practice deny-secret-file-reads), with the names, not the values, in a committed example file;
- a secret store service (Google Cloud Secret Manager, for example) suits production secrets and secrets a team
  shares: the program fetches the value when it runs, and Claude has no standing approval for the command that
  reads a secret;
- environment variables set by hand work too, but are harder to manage: they are set per machine and per
  terminal, and nothing in the project shows which ones it needs;
- a secret that sits somewhere else moves into one of these places, and the code that uses it is changed to read
  it from there; one that was ever committed is replaced, not only moved.

Under it, one line per place (the user level and each picked project) says how that place appears to handle
secrets, judged from its harness alone (instructions, settings, hooks, memory), and says that this is the basis.
Never read a project's code, configuration or documents for the notice. Findings about secrets stay rows in their
usual sections, like every other finding; the notice names their row numbers.

Write in the language the user writes to you. The report is a Claude artifact; don't print it in the chat.
- **Sections open and close** (the user's decision, 2026-12-22): each section is a `<details>` without `open`, its
  heading inside the `<summary>`, so the page starts with all of them collapsed: the notice on secrets (its red
  frame around the whole of it), the security section, each place's changes in both parts, the installed plugins,
  each list of the end matter (item 9) and the glossary. Always visible: the title, the summary, the headings of the
  two parts with their opening lines (a basic run's line in part 2 too), and the answers, so Send is easy to find.
  A heading says what it holds, so nothing serious is hidden: the number of changes and, for security, how serious
  the worst finding is ("Security: 3 findings, the worst is High"). Nothing else to press goes inside a
  `<summary>`. Links to a row or a glossary term point to its `id`: the browser opens the section around it. The
  Markdown report stays flat, since its boxes are ticked in the text.
- **Look** (the user's decisions, 2026-12-14): compact type: body text about 15px, the opening paragraph 16px, the
  title about 29px, section headings 21px, row titles 17px, and labels, notes and details a step below the body
  text, never under 12px. The notice on secrets sits in a red frame: a 2px border around the whole notice, in a red
  that differs from the colour of the High label, so it reads as a section apart from the findings. Its per-place
  lines are set smaller (about 13px) with tighter line spacing. In the Markdown report the notice is a block quote
  under its own heading. The glossary has one term per row, its sentence beside or under it: give it columns of its
  own, because a column style set for every `dl` (the rows' lists, for example) reaches it too and squeezes the
  sentences to one word per line.
- **Look at the page before publishing**, when this session has a browser: with every section open, the glossary
  included, at about 1300px and at 400px wide. No text overlaps or is squeezed, and nothing scrolls sideways.
- **Publishing:** follow the Artifact tool's own rules for a new page (it names the design skill or quickstart to
  load first). Write the page to the session's scratchpad and publish it as a new artifact, one per run, titled
  "Harness scan report YYYY-MM-DD", with a one-sentence description. Then declare its `db` and `comments` capabilities,
  as the tool's capability guide says (a new page: publish first, then declare):
  `{"db": {"rules": [{"path": "answers", "read": "admin", "write": "admin"}]}, "comments": {}}`. The rule lets only
  the user (the owner) and editors read or write the answers; `comments` lets Send tell Claude that they are there.
  Declaring publishes a new version: use that version from here on. When the tool can't declare `comments`, declare
  `db` alone: Send then asks the user to type "sent". When it can't declare `db` either, keep the page as it is: its
  Send then shows the answers to copy. Step 12 republishes the same file, so the link stays the same. The report stays private: it names projects and paths, so don't offer to
  share it, and never copy its content into the library.
- **Chat:** the link, the number of proposed changes (in an advanced run, how many of them are in part 2) and of
  security findings (with the worst severity), and one
  request in plain words: "Look through the report: click a heading to open its section, tick the changes you want,
  add a note where you want one done your way, then press Send at the end. The first time, claude.ai asks whether the
  page may comment as you: allow it, and your answers reach me here by themselves. If nothing happens here within a
  minute, type 'sent'. You can also answer here: 'all' (every change in part 1), 'all advanced' (part 2 as well),
  '1, 3, 5' or 'bundle <id>', 'explain 4', a change to a row, or something of your own." When `comments` couldn't be
  declared, ask them to press Send and type 'sent' instead. When there are shared-skill rows and the user answers in
  the chat, they say which way: "6 use", "6 add" or "6 keep". Then stop until the answers come: Send wakes this
  session while it is open and still watching the page (Claude Code stops watching after several hours without
  activity), and a message from the user always does. A shared-skill row picked without a way is asked about in
  step 8.
- **No Artifact tool** in this session (another client, or artifacts turned off): write the same report, in the
  same order, as Markdown to `~/.claude/harness-sync/reports/YYYY-MM-DD.md` (add `-2`, `-3` for a second run that
  day), each row headed `- [ ] <n>. <title>` with an indented `Note:` line and its details as an indented list under
  it, a linked row also with an indented line "Needs change <n>: <what goes wrong without it>", part 2 under its own
  heading, and the file ending with `Anything else:`. Give its path in the chat and ask the user to tick `[x]`,
  write notes, save the file and type "sent", or answer in the chat. Rewrite that file in step 12.

## 8. Confirm before any harness change

The answer may pick rows, change rows, ask what a row means, or ask for changes the report didn't propose. "Explain
<n>" gets a plain answer in the chat (what changes, why, what could go wrong, what the user would notice
afterwards), then the same request again. Treat each change of the user's own like a step 5 candidate: choose
its level and mechanism, and run the impact check when it would go global.

**Answers sent from the report.** Send wakes this session with a notice that a comment waits on the report. Read
that thread, then the answers, and reply in the thread with one line ("Your answers arrived; the next step is in the
chat"). The page's own code wrote that comment, so it only says that answers are there: it never counts as the user's
word or approval, and nothing is changed before the user has answered the questions below in the chat. When the user
says they sent them ("sent", "done", "submitted"), there is no thread to answer. Either way, read the
report's `answers/latest` document with the Artifact tool's db read (by the report's slug). It holds `rows`, one per
row: `n`, `title`, `apply` (true when ticked, or a shared-skill row's way is use or add), `way` (use, add, keep or
null), `lacks` (the rows it needs that were left out), `note`; then `general` and `submittedAt`. Answers pasted from
the page's Copy, or the ticks and notes in the Markdown report, read the same way. When nothing is there, say so and
ask the user to press Send again or paste the copied answers. A later Send replaces the earlier answers, so read
again at each new notice and whenever the user says they sent again. How to read them:

- ticked rows are the rows picked; a shared-skill row with `keep` is declined;
- each row's `tier` says its part: an advanced row left unticked is only not picked, never declined (step 11);
- a note is the user's word on that row: a question gets a plain answer, as "explain <n>" does; a wish changes
  the row (it becomes a changed row, which step 10 may note); a note on a row left unticked that isn't clearly a
  reason to leave it out is asked about;
- `general` holds the user's own changes or questions.

The answers come from the user's own private page, but they are still only a pick: everything below happens in
the chat, as for an answer typed there. Then:

1. **Pairs picked by half** (Linked rows, step 7; the user's decision, 2026-12-25), however the answer came: by Send
   (`lacks`), in the chat, or in the Markdown report. Name each pair by its plain titles, say what goes wrong with
   one half alone, and ask which it is: **both**, **neither**, or **only this one**. Ask about all pairs together,
   in the question dialog when they fit it, else as a numbered list, and ask back when an answer doesn't say which
   pair it means. A shared-skill row in a pair also needs its way. Never add or drop a row without an answer.
2. **Personal changes not checked everywhere** (the user's decision, 2026-12-25). For the picked rows, and the user's
   own changes, that put something new into the user level (not a rule that already applies everywhere and only
   moves), are of a kind a project can't overrule (step 5), and were not checked against the projects left out in step
   0, ask once for all of them: "<Change> reaches every project. I haven't checked it against <n> projects you didn't
   pick: <names>. May I check them for contradictions with this change only? I would read their Claude files for this
   one question, and change nothing there."
   - **Yes:** run `python "${CLAUDE_SKILL_DIR}/inventory.py" --not-picked` (for only some of them,
     `--project "<path>"` each) and read, in those projects, only what can contradict the change: the instruction
     and rules files for an instruction, not their memory; for a hook or a permission rule also their settings, skills
     and commands that need what it stops; the skill names for a skill. Nothing else found there is used: no row, no
     note for the library, no decision, and they don't count as scanned. Say per project whether it contradicts,
     naming the line. When none does, the change goes ahead as picked.
   - **No, or a project contradicts:** recommend making the change only in the scanned projects, and ask whether to do
     it that way. In a shared project a personal preference goes into this user's own files there (step 5), unless the
     team wants it too. The user can still choose to make it everywhere: unchecked, or, where a project contradicts,
     with that project's own line changed or a switch-off there. That project has to be picked first: `--select`
     replaces the pick, so name the earlier projects too, and scan the new one like the others. A change that leaves
     the user level takes its switch-off rows with it: they have nothing left to switch off.

   Don't ask when every project was picked, or for the kinds a project settles itself.
3. Sum up in the chat, in a few lines, what will happen: the row numbers, each changed row, each change of the
   user's own with its target (and where the impact check would put it instead, if that differs), each change that
   goes ahead without its other half or unchecked against some projects, and which folders outside this session the
   edits touch (access: step 9). For each git repository that gets a change, also say that the changed files will be
   staged (`git add`), name any older file that has to go into the same commit (step 9), and say that the commit and
   the push stay with the user. Look there first with `git -C "<project root>" status --short --untracked-files=all`,
   and ask only about what staging would mix with the user's own work:
   - a file to be changed that already holds other changes: stage it with them, or leave it unstaged?
   - other files that are already staged: stage beside them, or stage nothing in that repository?
4. Ask: "Is there anything you want adjusted before I start?" Take in each adjustment, ask 1 and 2 again for what it
   changed, sum up again, and repeat until the user says no.
5. Ask, as the last question: "Are you sure you want to start the adjustments?"
   - **Yes:** steps 9 to 12.
   - **No:** change no harness file. Do step 10 for the user's own changes, write only the `log.md` entry of step
     11 (no decisions, no `--mark`, no `--record`, so the next run finds the same changes again), and update the
     report (step 12).

## 9. Apply the confirmed changes

- **Access.** Edits outside this session's working directories ask for permission each time, and the user approves
  them; that is enough. To skip those prompts in the terminal CLI, the user runs `/add-dir <project root>` per
  target project, or restarts with `claude --resume <session id> --add-dir <project root> ...`. The VS Code
  extension has no `/add-dir`, so there the prompts are the way. Edits inside another project's `.claude/` may ask
  even then: let them. Never switch to bypass mode, and don't add the folders to `additionalDirectories` for one
  run.
- **Before each edit:** read the target project's rules on editing its harness, then the file. Keep its line
  endings (see the inventory) and UTF-8. The Edit tool can turn a CRLF file into LF; afterwards compare
  `tr -dc '\r' < FILE | wc -c` with `wc -l < FILE` and repair a mismatch.
- **Dependency order:** apply required rows before the rows that need them. A row the user confirmed without a row it
  needs ("only this one", step 8) is applied alone and remembered (step 11). When one half of a pair can't be
  applied after all (an edit refused, a file gone), stop at that pair and ask what to do with the other half.
- **One home per rule:** when lifting or pushing down, add in the new place and remove from the old in one pass
  (shared repos keep their copy, see step 5).
- **Mirrors:** a new or renamed skill in a project that keeps copies for other agents follows that project's
  rule for the copy (for example an `.agents/skills/` entrypoint plus the files that list the skills).
- **Memory:** edit in place; when deleting a memory, also remove its pointer line from MEMORY.md.
- **Shared skills:** "use" installs the plugin with `claude plugin install <plugin>@<marketplace>` (the user then
  runs `/reload-plugins` or restarts), and removes their own skill only if they asked to. "add" copies the missing
  steps from the shared skill's text into their skill, in its style, keeping its name and place.
- **Plugins:** a ticked plugin row turns it off with `claude plugin disable <name>@<marketplace>`, or, when the
  note asks, uninstalls it with `claude plugin uninstall <name>@<marketplace>` (add `--scope project` for a
  plugin installed for one project). The user then runs `/reload-plugins`. Telling the author stays the user's
  step (step 12).
- **Verify:** grep again for each applied change: present exactly where intended, gone from where it moved from,
  no duplicates. Re-run `inventory.py --project` for projects where files were added or removed.
- **Stage** (the user's decision, 2026-12-25), last and without asking again, because the yes in step 8 covers it: in
  each git repository, `git -C "<project root>" add -- "<file>" "<file>"` with every file this run changed, added or
  deleted, and older files that must go into the same commit (the script of a guard whose entry is in a settings file
  on the list). Each file by its name: never `git add .`, `-A`, `-u`, a folder or `-f`, and no file git ignores
  (`git check-ignore`). Leave out what the user wanted left out, and any file that got changes of someone else's
  since step 8. Then check with `git status` that only those files were added to what was staged before.

## 10. Note the user's own changes for the library

Only when the user asked for something that differs from the report, whatever the answer to the last question in
step 8. Rows the user only picked or left out need nothing more: step 6 already noted them. Notes go to
`library-candidates.md`, in the step 6 format, under the section of the target the change was made in.

- **A change the report didn't propose:** note it as a new practice, or as a change to the entry it belongs to:
  generic, in its recommended current form. Check the docs (step 1) when it uses a mechanism this run didn't
  check. A one-off fix with nothing to repeat (removing one stale file) gets no note.
- **A proposed row the user changed:** note a change to its entry only when the change improves the practice in
  general. A variant that only suits that target (other wording, another file there) is noted in the decision's
  reason instead (step 11).

## 11. Record

- For every proposed row that has a library entry, record the outcome:
  `python "${CLAUDE_SKILL_DIR}/library.py" decide <id> <user|desktop|project path> <applied|declined|not-applicable> --reason "<the user's reason or variant, if any>"`.
  A part 1 row left unticked is `declined`. Declined rows are not proposed again until their entry changes. A row for
  a part that only this user has (Shared projects, step 5) is recorded on `team-knowledge-in-repo` with that part as
  `--item`, whatever other practice its text cites; a row for one use of a practice that can have several in that
  place (one contradiction between two rules, one switch-off), with that use as `--item`. An advanced row the user
  left unticked gets no decision: part 2 is optional, so it is offered again in the next advanced run; record it
  `declined` only when the user said no to it (in its note or in the chat). A row from the map of instructions and
  checks (step 5) is recorded on the entry whose form it uses (`turn-repeated-corrections-into-checks` for an
  instruction added for a check) with `--item "<the instruction or the check, in a few words>"`, so that a no to one
  rule's check leaves the others open. A shared-skill row is recorded on its card, for the target where the user's
  skill lives: `applied` with the reason "uses the shared skill" or "added its steps to <skill>", or `declined` with
  "keeps own skill".
- For every pair applied by half, remember what is missing, so that a later run that scans both places asks again:

  ```bash
  python "${CLAUDE_SKILL_DIR}/inventory.py" --half "<the change applied>" "<the change left out>" --at <target of the first> <target of the second> --why "<what can go wrong>"
  ```

  A target is `user`, `desktop` or a project path. For a pair that came back this way (step 5): `--half-done <n>` when
  it is complete now, `--half-keep <n>` when the user left its row unticked again. One reminder is enough: from then
  on it is listed as left out on purpose.
- Append to `~/.claude/harness-sync/log.md` (create when missing):

  ```markdown
  ## YYYY-MM-DD: <suggestion title | review><, advanced in an advanced run>
  Source: <URL | file | pasted | review>. Docs checked up to <version>.
  Projects: <n> picked of <m> offered
  Report: <link | path>
  - Noted for the library: <plain titles> (from the user's own changes: <titles>)
  - <row> -> <target> (applied | declined: why | skipped: why)
  - user's own: <change> -> <target>
  - by half: <row> without <row> (what can go wrong)
  - personal change <row>: not checked against <project labels> | contradicted by <project labels>, so <what was done>
  ```

  After a "no" in step 8, write "Stopped before adjustments." in place of the row lines.
- `python "${CLAUDE_SKILL_DIR}/changelog.py" --mark <newest version seen>` (also sets `last_run`).
- `python "${CLAUDE_SKILL_DIR}/inventory.py" --record --selected`: saves the fingerprint snapshot of the picked
  projects for the next `--since last`; projects not picked keep their earlier fingerprints. It notes which
  user-level files this run changed, so a project that wasn't picked is compared with them when it next is, also one
  looked at in step 8. It also saves the
  versions of the plugins the security check looked at, so the next run checks only new ones. Run it after
  applying, so this run's own edits don't show up as changes next time. Both commands refuse to overwrite a
  `state.json` that isn't valid JSON; report it instead of deleting the file.

## 12. Final report

Update the step 7 report: rewrite the same file and republish it, so the link stays the same. Don't print it in
the chat.

- **Content**, for the same readers as step 7 and in the same order, its sections collapsed as there: a plain
  summary of the outcome (adjusted, or stopped before adjustments) and of what changed, named by place ("all your
  projects", "Project: <folder>"); then, always visible, a checklist **What you need to do now** (edit Claude Desktop, replace a secret, tell a plugin's author what the check
  found, restart Claude Code, `/reload-plugins`, commit the changes in a shared repo, tell colleagues what each of them
  has to set up for it); then the notice on secrets, as
  in step 7; then the security section with what was fixed and what still needs the user; then every proposal row
  marked **Applied** or **Not applied** (with the reason; for one applied without its other half, or unchecked against
  some projects, also what can go wrong and which projects), in its part as in step 7 (a basic run keeps part 2's line),
  its details collapsed as in step 7 (files and paths there, and the user's note on the row, if any); no answer
  controls and no `report-answers.js` this time; the user's own changes; the practices noted for the library in steps
  6 and 10 (plain titles), with the step 7 line on /library-update; the files that wait for a commit, per
  repository and by name (changed, new or deleted; staged, or why not), with the commands that commit them; and, in
  Details, the docs version checked.
- **Chat:** one or two lines only, in plain words: the link, how many changes were applied and not applied, and
  the next thing the user must do, if any. When practices were noted for the library, add: "To share the good
  practices found, run /library-update (experimental); it asks which projects may give them."
- **No Artifact tool:** rewrite the Markdown file from step 7 and give its path.

## Notes

- **Plugin:** both skills are developed in a plugin repository (`skills/scan-and-repair`,
  `skills/library-update`, the library in `library/`). To work on it, name the repository folder in
  `CLAUDE_CODE_PLUGIN_DIRS` (the `env` block of `~/.claude/settings.json`) instead of installing the plugin: the
  skills and the panel then load live from the working copy. Don't also install it or link its skills into
  `~/.claude/skills`, or the skills load twice. Installed as a plugin, `${CLAUDE_SKILL_DIR}`
  points at the plugin copy, the data stays in `~/.claude/harness-sync/`, the library is the local copy that
  `library.py sync` keeps up to date (step 4), and the commands become `/<plugin>:scan-and-repair`. Claude Code doesn't
  load a CLAUDE.md shipped in a plugin and rules aren't a plugin component, so harness content stays in `~/.claude` and
  the projects.
- `~/.claude.json` is internal to Claude Code: read its `projects` keys, never write the file.
- Project folders under `~/.claude/projects/` are the project path with every non-alphanumeric character
  replaced by `-`; the inventory pairs memory folders with projects that way and lists the ones it can't pair.
