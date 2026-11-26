---
name: harness-sync
description: Review and improve the user's Claude Code harnesses - the user level (~/.claude, plus the Claude Desktop config) and every project's CLAUDE.md, rules, skills, subagents, hooks, settings and memory - against the current official Claude Code docs and a library of good practices; publish a report of what to change where, apply what the user confirms after checking it, and grow the library with new practices, including good ones found in the user's own harnesses. Use when the user shares a tip, article or idea about using Claude Code and asks to check or apply it; when they ask to review, sync, audit or tidy their harnesses across projects; or on /harness-sync. Not for a plain one-line edit to the current project's CLAUDE.md, not for refreshing the library alone (that is harness-library-refresh), and not for checking a project's own facts or code references (that is /doctor prompt-audit).
argument-hint: "[suggestion text | file | URL] [--full]"
---

# Harness sync

Four sources, in this order: **(1)** the official Claude Code docs, **(2)** the user level and Claude Desktop,
**(3)** every project harness, **(4)** the practice library. From them it builds recommendations for each place,
updates the library with its own recommendations, publishes a report of proposed harness changes, applies what
the user confirms after checking it, and records those decisions.

Files in `${CLAUDE_SKILL_DIR}` (normally `~/.claude/skills/harness-sync`); the commands below work the same in the
Bash and PowerShell tools:

- `changelog.py`: Claude Code changelog lines since the last run.
- `inventory.py`: read-only inventory of the user level, Claude Desktop and every project.
- `library.py`: list, check, index the library; sync it from the shared copy; record and show decisions.
- `LIBRARY.md`: library entry format, sharing rules, decisions. **Read it before writing any entry.**

Data in `~/.claude/harness-sync/`: `config.json` (projects, excludes, `library_dir`, private terms),
`state.json` (last run, changelog version, fingerprint snapshot of the harness files), `decisions.jsonl` (the
user's choices per practice and target), `log.md` (run history), `reports/` (run reports, only when no
artifact could be published), `library-sync.json` and `library-upstream/` (the last library sync), and by default
`library/`. Only the library is ever meant to be shared.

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
- **Library: your recommendation, no approval needed** (the user's decision, 2026-11-23). It is written once after
  the analysis (step 6), and again after the user's answer only for changes the user asked for that differ from
  the proposal (step 10; decided 2026-11-24). It records the best current form of each practice whatever a project
  chose; per-project choices go to `decisions.jsonl`. It must stay shareable: generic wording per `LIBRARY.md`,
  and `library.py check` passing after every write.
- **Each project's own rules decide how its harness is edited.** Read the target project's CLAUDE.md (its part on
  skills, hooks and agents in particular) before touching its files: companion files, line endings, commits.
- **No commits, no pushes.** Report which repos now have uncommitted harness changes.
- **Models:** inventory and excerpt-gathering subagents run on Sonnet with low effort. Judgment (classifying,
  harvesting, writing entries, conflicts) and every edit stay with you or an Opus subagent. Name the split when
  you launch agents.

## Modes

- **Suggestion** (a tip, article or idea is given): its items drive the run. Read harnesses and library where
  the items touch them; harvest and sweep only in that area.
- **Review** (no suggestion): all four sources, **incremental**: changelog since the last run, harness files
  that are new, changed or deleted since the last snapshot (`--since last`), new projects in full, and library
  practices revised since their decisions. The first run, an empty library, or `--full` means everything.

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
python "${CLAUDE_SKILL_DIR}/inventory.py" --since last        # review mode; add --memories for a sweep
python "${CLAUDE_SKILL_DIR}/inventory.py"                     # suggestion mode or --full
python "${CLAUDE_SKILL_DIR}/inventory.py" --project "<path>"  # one project
```

It finds projects in `~/.claude.json` (paths only) and `config.json`, merges path spellings, skips excluded and
vanished folders, and prints each harness file with line count, line endings, encoding problems, git tracking,
headings, frontmatter summaries, settings and hook wiring (names only), memory counts and index problems. Its
"Not scanned" section lists what it skipped. A missing project goes into `extra_projects` in `config.json`.

`--since last` compares every harness file (skill supporting files and memories included) with the fingerprint
snapshot saved at the end of the last run (step 11). It marks files `NEW` or `CHANGED`, and its last section lists
deleted files, new projects (review those in full) and projects in the snapshot that are no longer scanned. A
deleted file in a target means re-checking the decisions recorded as `applied` there
(`library.py matrix --target <target>`). Without a snapshot it falls back to the last run's date and says so.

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

Read `INDEX.md` in the library folder (bundles first, then practices) and the entries relevant to this run. For
a bundle that fits a target, `python "${CLAUDE_SKILL_DIR}/library.py" bundle <id> --target <target>` shows what
the target already has. A practice is **open** for a target
(the user level, Desktop, or a project) when it is `current`, its `applies-when` fits that target, and the target
has no decision for it yet or the entry was revised after the decision. Superseded entries matter too: a target
that applied the old form should move to what replaced it.

## 5. Build the recommendations

Gather candidates from: the suggestion's items; open library practices; **bundles** that fit a target (a new
project, or one that already has part of a bundle: its missing members become candidates, grouped under the
bundle); docs changes that affect what the harnesses do; and a sweep (only the items' area in suggestion mode, everything in review mode):

- **Lift:** the same rule or fact in two or more projects (CLAUDE.md, rules, `feedback`/`user` memories) that is
  about the machine or the user's preferences: propose it for the user level and remove the project copies,
  **except** copies in files git-tracked in a repo with a remote. Teammates don't have this user's global harness,
  so a shared project keeps its own copy.
- **Push down:** user-level text that only concerns one project.
- **Duplicates:** a project memory repeating user-level CLAUDE.md: delete the memory and its MEMORY.md line.
- **Stale:** references to harness parts that no longer exist (skills, agents, hooks, settings keys, flags;
  check each), workarounds for what the docs now handle, leftovers the inventory flags (unreferenced hook files,
  `.bak` files, odd `additionalDirectories`, broken MEMORY.md pointers). Stale code paths and commands inside a
  project's instructions are `/doctor prompt-audit`'s job, not this sweep's.
- **Conflicts** between levels. Contradictions inside one project's files are prompt-audit's job too.
- **Drift** between copies a project keeps in step (CLAUDE.md vs AGENTS.md, `.claude/skills` vs `.agents/skills`).

**Harvest** from the user level as well as the projects: practices that work well and would help elsewhere (a
hook, an agent, a rule pattern, a CLAUDE.md convention, a global preference) and are not in the library yet.
Harvest the mechanism, never the project's content. They
become library entries in step 6, in their current recommended form, and candidates for the other targets they
fit. Check each one for **dependencies across levels**: does the project practice lean on something in the
user's global harness (or the reverse)? Then the other part becomes its own entry and goes in `requires`.
Also note every target where a library practice (new or old) is **already in place**, and **combinations
that work well together** across levels (a global rule plus the project hook and skill that build on it): those
become bundles.

**Impact check for every global candidate.** The user level reaches every project, including ones created later.
Compare the candidate with each project's harness (inventory, CLAUDE.md files, rules, skills, agents, hooks,
settings; never its code): does a project rule say the opposite, does the project have a skill, agent or hook of
the same name, does a project rely on behaviour the change alters? Then:

| Result                                                                         | Propose                                        |
|--------------------------------------------------------------------------------|------------------------------------------------|
| fits every project                                                             | Global                                         |
| only some projects want it                                                     | Project rows for those projects (the default when unsure) |
| fits most, and each project that differs has a per-project switch (table below) | Global, plus a switch-off row in each of those projects |
| a mechanical condition narrows it (OS, `paths:` globs, a hook script that checks for a marker file) | the narrowed global form |
| conflicts somewhere, and there is no per-project switch                       | Project rows only, never Global                |

Don't write a compromise ("usually X, unless ...") to make one global line fit everyone: vague rules are followed
poorly, and future projects inherit them too.

What a project can do about a user-level item (docs checked at 2.1.331; re-check in step 1 when the changelog
touches these):

| User-level item           | Per-project switch                                                                  |
|---------------------------|-------------------------------------------------------------------------------------|
| `~/.claude/CLAUDE.md` line | none. Both files load, and Claude may follow either one when they contradict; a line saying "the project file wins" is a convention, not enforced. Move the line down, or into its own rules file |
| `~/.claude/rules/<x>.md`  | `claudeMdExcludes` in the project's `.claude/settings.local.json` (patterns match absolute paths). The docs show no user-rules example: test it once before relying on it |
| settings value (`model`, ...) | the project's value wins                                                        |
| permission rules          | lists combine; a user-level `deny` holds in every project and no project can allow it |
| hook                      | none for a single hook: hooks from all levels run. A project's `disableAllHooks: true` turns off every user and project hook and the status line |
| skill                     | a same-name project skill does not replace it (personal wins); `skillOverrides: {"<name>": "off"}` in project settings hides it by name |
| subagent                  | a same-name project agent replaces it                                               |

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

## 6. Update the library (no approval needed)

Following `LIBRARY.md`:

- Add an entry for each new practice: from the suggestion (when you recommend it), from the docs, or harvested.
  Write your recommended form, adjusted to the current docs, even if the user later declines it for a project.
- Update entries this run showed to be outdated (`updated` bumps) and re-verified ones (`verified-*` only).
  Supersede or retire instead of deleting.
- Set `requires` for the cross-level dependencies found while harvesting.
- Add or update **bundles** for the working combinations noted in step 5 (format in `LIBRARY.md`); keep each
  bundle complete under `requires` and its members current.
- Run `library.py check` until it reports 0 problems. Reword, and add new client or project names to
  `private_terms` in `config.json`, rather than ignoring a finding. Then run `library.py index`.
- Record where practices are already in place, the user level included:
  `python "${CLAUDE_SKILL_DIR}/library.py" decide <id> <target> applied --reason "already in place"`.
  This is what lets `deps` see that a project's requirement is met.

## 7. Proposal report, then wait

For each row with a library practice, run
`python "${CLAUDE_SKILL_DIR}/library.py" deps <id> --target <target>`. Add every MISSING requirement as its own
row placed before the row that needs it, and mark the dependent row "needs #n". When a requirement is met only
"via user level" and the target is a shared repo, add a row that puts the needed part into the project too.

One table, **grouped by target**: user level first, then Claude Desktop, then each project; row numbers run on
across the groups. Columns: `#`, practice (library id, or a short name for a one-off cleanup), the change in a few
words, evidence (doc URL, library id or `file:line`). Each user-level row also says "affects <n> projects" and
names the switch-off rows that go with it (impact check, step 5). Rows that complete a bundle sit together under a
line "Bundle <id>: <have> of <total> in place", in the bundle's apply order, so the user can answer "bundle <id>"
to take all of them. Mark targets **git-tracked in a repo with a remote** (teammates get
the change), every **memory deletion**, and **Desktop** rows (the user applies those by hand).

The table goes into the run's report, a Claude artifact; don't print it in the chat.

- **Content:** a first line saying that no harness file has changed yet; the table; the library changes already
  made in step 6; candidates decided Skip, and why; the docs version checked; the library sync line from step 4.
- **Publishing:** follow the Artifact tool's own rules for a new page (it names the design skill or quickstart to
  load first). Write the page to the session's scratchpad and publish it as a new artifact, one per run, titled
  "Harness sync report YYYY-MM-DD", with a one-sentence description. Step 12 republishes the same file, so the
  link stays the same. The report stays private: it names projects and paths, so don't offer to share it, and
  never copy its content into the library.
- **Chat:** the link, the number of rows per target, and one request: check the report, then answer with the rows
  to apply ("all", "1,3,5", "bundle <id>"), changes to a row, or changes of your own. Then stop until the user
  answers.
- **No Artifact tool** in this session (another client, or artifacts turned off): write the same report as
  Markdown to `~/.claude/harness-sync/reports/YYYY-MM-DD.md` (add `-2`, `-3` for a second run that day), give its
  path in the chat, and rewrite that file in step 12.

## 8. Confirm before any harness change

The answer may pick rows, change rows, or ask for changes the report didn't propose. Treat each change of the
user's own like a step 5 candidate: choose its level and mechanism, and run the impact check when it would go
global. Then:

1. Sum up in the chat, in a few lines, what will happen: the row numbers, each changed row, each change of the
   user's own with its target (and where the impact check would put it instead, if that differs), and which
   folders outside this session the edits touch (access: step 9). When a picked row needs a row the user left
   out, say it won't work as intended alone.
2. Ask: "Is there anything you want adjusted before I start?" Take in each adjustment, sum up again, and repeat
   until the user says no.
3. Ask, as the last question: "Are you sure you want to start the adjustments?"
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
- **Dependency order:** apply required rows before the rows that need them. A row confirmed without a row it
  needs (step 8) is applied alone.
- **One home per rule:** when lifting or pushing down, add in the new place and remove from the old in one pass
  (shared repos keep their copy, see step 5).
- **Mirrors:** a new or renamed skill in a project that keeps copies for other agents follows that project's
  rule for the copy (for example an `.agents/skills/` entrypoint plus the files that list the skills).
- **Memory:** edit in place; when deleting a memory, also remove its pointer line from MEMORY.md.
- **Verify:** grep again for each applied change: present exactly where intended, gone from where it moved from,
  no duplicates. Re-run `inventory.py --project` for projects where files were added or removed.

## 10. Library: the user's own changes

Only when the user asked for something that differs from the report, whatever the answer to the last question in
step 8. Rows the user only picked or left out need nothing more: step 6 already wrote them.

- **A change the report didn't propose:** add it as a practice, or extend the entry it belongs to, per
  `LIBRARY.md`: generic, in its recommended current form. Check the docs (step 1) when it uses a mechanism this
  run didn't check. A one-off fix with nothing to repeat (removing one stale file) gets no entry.
- **A proposed row the user changed:** update its entry only when the change improves the practice in general. A
  variant that only suits that target (other wording, another file there) leaves the entry as it is and is noted
  in the decision's reason (step 11).
- Run `library.py check` until it reports 0 problems, then `library.py index`.

## 11. Record

- For every proposed row that has a library entry, record the outcome:
  `python "${CLAUDE_SKILL_DIR}/library.py" decide <id> <user|desktop|project path> <applied|declined|not-applicable> --reason "<the user's reason or variant, if any>"`.
  Declined rows are not proposed again until their entry changes. A change of the user's own that got an entry in
  step 10 is recorded as `applied` for its target.
- Append to `~/.claude/harness-sync/log.md` (create when missing):

  ```markdown
  ## YYYY-MM-DD: <suggestion title | review>
  Source: <URL | file | pasted | review>. Docs checked up to <version>.
  Report: <link | path>
  - Library: added <ids>; updated <ids>; superseded <ids>; from the user's own changes <ids>
  - <row> -> <target> (applied | declined: why | skipped: why)
  - user's own: <change> -> <target>
  ```

  After a "no" in step 8, write "Stopped before adjustments." in place of the row lines.
- `python "${CLAUDE_SKILL_DIR}/changelog.py" --mark <newest version seen>` (also sets `last_run`).
- `python "${CLAUDE_SKILL_DIR}/inventory.py" --record`: saves the fingerprint snapshot for the next
  `--since last`. Run it after applying, so this run's own edits don't show up as changes next time. Both commands
  refuse to overwrite a `state.json` that isn't valid JSON; report it instead of deleting the file.

## 12. Final report

Update the step 7 report: rewrite the same file and republish it, so the link stays the same. Don't print it in
the chat.

- **Content:** a first line with the outcome (adjusted, or stopped before adjustments); what changed where (file
  paths); what was declined or skipped and why; the user's own changes; library entries added or updated in steps
  6 and 10; repos with uncommitted harness changes (`git status --short` in each touched repo); the docs version
  checked; what the user must do next (Desktop edits, restart for new agents or hooks, `/reload-plugins`). Below
  that, keep the proposal table with each row marked applied or declined.
- **Chat:** one or two lines only: the link, the counts (rows applied and declined, library entries added or
  updated), and the next action the user must take, if any.
- **No Artifact tool:** rewrite the Markdown file from step 7 and give its path.

## Notes

- **Plugin:** both skills are developed in a plugin repository (`skills/harness-sync`,
  `skills/harness-library-refresh`, the library in `library/`). Until the plugin is installed they can be linked
  into `~/.claude/skills`; don't keep both, or the skills load twice. Installed as a plugin, `${CLAUDE_SKILL_DIR}`
  points at the plugin copy, the data stays in `~/.claude/harness-sync/`, the library is the local copy that
  `library.py sync` keeps up to date (step 4), and the commands become `/<plugin>:harness-sync`. Claude Code doesn't load a CLAUDE.md shipped in a plugin and rules aren't a plugin
  component, so harness content stays in `~/.claude` and the projects.
- `~/.claude.json` is internal to Claude Code: read its `projects` keys, never write the file.
- Project folders under `~/.claude/projects/` are the project path with every non-alphanumeric character
  replaced by `-`; the inventory pairs memory folders with projects that way and lists the ones it can't pair.
