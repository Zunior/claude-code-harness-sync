# Harness Toolkit: current skill

As of 2026-12-21 (project pick, library writes moved to the library update, the checklist panel, skill cards for the
team's marketplaces, the `/show-company-plugins` skill, the guardrail coverage check, answers ticked and sent from the
report, basic and advanced runs, the map of instructions and checks, the security check of installed plugins, and
22 more secret formats and four MCP checks; docs and changelog last checked up to 2.1.331).

Harness Toolkit is a pair of Claude Code skills, published as the `harness-toolkit` plugin in the team's dev catalog
(`team-marketplace-dev`; commands `/harness-toolkit:scan-and-repair` and `/harness-toolkit:library-update`; see
[Names](#names) for the earlier ones), that improve a user's **existing harnesses as they are**:
the user level (`~/.claude`), the Claude Desktop config, and the projects the user picks. It checks them against
the current official docs and a library of good practices, publishes a report of proposed changes per target,
and applies only what the user confirms after checking it. Ideas outside this scope are in
[FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md).

## Names

The plugin and its skills were renamed on 2026-12-24, at the user's request:

| Now                        | Before                                          |
|----------------------------|-------------------------------------------------|
| plugin `harness-toolkit`   | `harness` (and `harness-sync` until 2026-11-26) |
| `scan-and-repair`          | `harness-sync`                                  |
| `scan-and-repair-advanced` | `harness-sync-advanced`                         |
| `library-update`           | `harness-library-refresh`                       |

- **Kept:** the data folder `~/.claude/harness-sync/`, so nobody loses their settings, decisions or history; the
  repositories `plugin.harness-sync` and `claude-code-harness-sync`.
- **Not possible:** `claude-harness`. Claude Code reserves plugin names that start with `claude-` for Anthropic, and
  `claude plugin validate` fails for such a plugin and for a catalog that lists it. An `&` in a skill's name works,
  but isn't documented, so the names use `and`.
- **Users who have the plugin** move over through the `renames` list in each catalog's `marketplace.json`: they update
  the catalog and install `harness-toolkit` once, and it replaces the old entry, settings included. Tried with a
  throwaway catalog on 2.1.355: `claude plugin update` finds neither name before that. Skills have no such list, so
  the old commands stop working.
- The dated notes under Status, the older items in [FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md) and the released
  versions in the changelog keep the names of their time.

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

## The skills

| Skill                       | Does                                                                                     | Writes |
|-----------------------------|------------------------------------------------------------------------------------------|--------|
| `/scan-and-repair`          | asks which projects it may scan, reviews their harnesses, publishes a proposal report, applies what the user confirms, records decisions, notes practices worth sharing | harness files (confirmed changes only), the project pick, decisions, state, log, `library-candidates.md`; never the library |
| `/library-update`           | experimental: asks which of the projects picked in scan-and-repair may give practices to the library and which marketplaces are the team's, writes those practices and the docs' new practices, keeps a skill card for each useful skill in the team's marketplaces, re-verifies entries against new Claude Code releases; stops when scan-and-repair never ran; built to run unattended; after its report the user can tick additions to send to the shared library | library, `library-candidates.md` (removes what it handled), new `private_terms` and the team marketplaces in `config.json`, log; for ticked additions a branch and a pull request in the shared repository; its report is a private artifact ("Library update YYYY-MM-DD") |
| `/scan-and-repair-advanced` | the same run as `/scan-and-repair` with `--advanced` (added 2026-12-18): part 2 of the report proposes the advanced practices instead of counting them, and maps each place's instructions and the checks behind them; only the user starts it (`disable-model-invocation`), and it adds nothing else | what `/scan-and-repair` writes |

## Files

The skills and the library live in this repository, pushed on 2026-11-26 to `plugin.harness-sync` in the
`<project>` Azure DevOps project (branches `main` and `develop`) and listed in the dev catalog at
`develop`. Colleagues install the plugin from that catalog; their library is a local copy that each run syncs from
`library/` on `main` (see "The library" below).

The public GitHub copy (`Zunior/claude-code-harness-sync`, built from `main` and `develop` without the company's
own parts) installs through `.claude-plugin/marketplace.json`, a catalog of this one plugin:
`/plugin marketplace add Zunior/claude-code-harness-sync`, then
`/plugin install harness-toolkit@claude-code-harness-sync`. The skills run their scripts as `python`, or as `python3`
where only that is found (many macOS and Linux machines).

On the maintainer's machine, `CLAUDE_CODE_PLUGIN_DIRS` in `~/.claude/settings.json` names this folder, so every
session loads the plugin from the working copy, panel included (since 2026-12-14; before, the skills came through
directory junctions in `~/.claude/skills` and the panel never loaded there);
`library_dir` in `~/.claude/harness-sync/config.json` points to `library/` here, and `library_sync` is `false` so a sync never
writes into this working copy. Personal data stays in `~/.claude/harness-sync/`.

| Path                                                            | Contents                                                       | Shared later? |
|-----------------------------------------------------------------|----------------------------------------------------------------|---------------|
| `skills/scan-and-repair/SKILL.md`                               | the procedure                                                  | yes           |
| `skills/scan-and-repair/LIBRARY.md`                             | library entry format and rules                                 | yes           |
| `skills/scan-and-repair/inventory.py`                           | the projects to pick and the saved pick; inventory of the picked harnesses; change snapshot | yes |
| `skills/scan-and-repair/changelog.py`                           | harness-related changelog lines since the last run             | yes           |
| `skills/scan-and-repair/library.py`                             | library lint, index, sync, decisions, dependencies, bundles    | yes           |
| `skills/scan-and-repair/library-source.json`                    | where the shared library is: repository URL, branch, folder    | yes           |
| `skills/scan-and-repair/security.py`                            | read-only security check of every harness; never prints values | yes           |
| `skills/scan-and-repair/checks.py`                              | read-only lists for an advanced run: each place's checks, its instruction files and the lines a program might check, feedback memories; never prints values | yes |
| `skills/scan-and-repair/report-answers.js`                      | the report's tick boxes, notes and Send, inlined in each report | yes          |
| `skills/scan-and-repair-advanced/SKILL.md`                      | starts scan-and-repair with `--advanced`; only the user starts it | yes           |
| `skills/library-update/SKILL.md`                                | the library update procedure                                          | yes           |
| `hooks/hooks.json`, `hooks/checklist.tsx`                       | the checklist panel (a plugin mod) the skills ask with         | yes           |
| `types/index.d.ts`                                              | the panel's state contract, named in `plugin.json`             | yes           |
| `tests/checklist.test.tsx`                                      | the panel's tests (`claude plugin test .`)                     | yes           |
| `tests/python/`                                                 | the scripts' tests (`python -m unittest discover -s tests/python`): each script runs in a temporary home folder; `support.py` holds the sandbox | yes |
| `.claude/settings.json`, `.claude/hooks/repo_check.py`          | this repository's own checks: a Stop hook that runs `repo_check.py` (the rules of `.claude/CLAUDE.md` a program can test), and a prompt before `.claude-plugin/plugin.json` is edited | yes (not loaded by the plugin) |
| `library/`                                                      | practices, `bundles/`, `skill-cards/`, generated `INDEX.md`    | yes           |
| `.claude-plugin/plugin.json`, `README.md`                       | plugin manifest and overview                                   | yes           |
| `.claude-plugin/marketplace.json`                               | a catalog of this one plugin, to install it from the repository | yes          |
| `CHANGELOG.md`                                                  | what changed in each release                                   | yes           |
| `docs/screenshot.png`                                           | the README's picture: a sample report with made-up projects    | yes           |
| `.claude/CLAUDE.md`                                             | instructions for working on this repository                    | yes (not loaded by the plugin) |
| `~/.claude/harness-sync/config.json`                            | extra projects, folders to scan, excludes, library location, private terms and hosts, the team marketplaces (`team_marketplaces`) | no |
| `~/.claude/harness-sync/state.json`                             | last run, changelog version, the project pick, file fingerprint snapshot (no content) with each project's last scan and the personal changes since, changes applied without the part they need | no |
| `~/.claude/harness-sync/library-candidates.md`                  | practices scan-and-repair noted, one section per project or source, waiting for the library update | no (the library update writes the allowed ones as entries) |
| `~/.claude/harness-sync/decisions.jsonl`                        | which practice was applied or declined where, and why          | no            |
| `~/.claude/harness-sync/log.md`                                 | run history, with each run's report link                       | no            |
| `~/.claude/harness-sync/library/`                               | the user's library copy (the default `library_dir`)            | its entries are the shared ones plus the user's own |
| `~/.claude/harness-sync/library-sync.json`, `library-upstream/` | the last library sync: file hashes, what was sent, and the fetched shared copy | no |
| private Claude artifacts "Harness scan report YYYY-MM-DD"       | one report per run; `~/.claude/harness-sync/reports/` when no artifact can be published | no |

## How a run works

Two modes:

- **Suggestion:** the user shares a tip, article or idea. Its items drive the run, and only the area they touch
  is reviewed.
- **Review:** no suggestion. Incremental: changelog since the last run, harness files new, changed or deleted
  since the last snapshot, new projects in full, and library practices revised since their decisions. The first
  run, an empty library, or `--full` covers everything.

Either mode runs **basic** or **advanced** (built 2026-12-18; FUTURE_SUGGESTIONS.md item 19). Not everybody
needs everything: a library practice is `baseline` or `advanced` (`tier` in its frontmatter). A basic run, the
default, proposes the baseline practices and everything that isn't a library practice (security findings, the
sweep, shared skills, the suggestion's own items, docs changes); it doesn't read the advanced entries in full,
only counts from `INDEX.md` those that apply. `--advanced`, which `/scan-and-repair-advanced` passes, also proposes
the advanced practices and maps each place's instructions and the checks behind them (built 2026-12-18;
"Instructions and checks" below), in part 2 of the report.

Steps (numbered as in `SKILL.md`):

0. **Pick the projects (step 0,** built 2026-12-09): before any project file is read, `inventory.py --list --json`
   lists the projects found (folder names only) with last time's pick marked, and the user ticks the ones to scan
   (details in "The project pick" below). The question says that a tick lets the run read the project and propose
   changes, and, in bold, that nothing in it changes unless the user approves that change in the report
   (2026-12-14). `inventory.py --select` saves the pick in `state.json`; every later
   `inventory.py` and `security.py` call takes `--selected`. The user level and Claude Desktop are always scanned.
1. **Docs:** `changelog.py` prints harness-related changelog lines since the last run and the installed version.
   The built-in `claude-code-guide` agent checks the docs for each item.
2. **Inventory (steps 2-3):** `inventory.py --selected` lists the picked harnesses. Projects come from
   `~/.claude.json`, plus `extra_projects` and `scan_parents` in `config.json`; projects not picked are named
   under "Not scanned" without being read. `--since last` compares with the snapshot. An advanced run also runs
   `checks.py --selected`.
3. **Library (step 4):** `library.py sync` first brings the shared library's new and changed practices into the
   local copy, keeping the user's own edits. Then `library.py list` and `matrix` show which practices are open for
   which target, and which bundles fit; they and `INDEX.md` mark the advanced practices, which a basic run only
   counts.
4. **Recommendations (step 5):** candidates from the suggestion, open practices, bundles, skill cards one of the
   user's skills falls short of (see "The library"), and docs changes; a sweep
   (lift, push down, duplicates, stale references, conflicts between levels, drift between mirrored copies); the
   **security check** (below); in an advanced run, the **map of instructions and checks** (below); harvest of good
   practices from the user's own harnesses; the impact check for every
   global candidate (a global row names the projects not picked, so not checked); one decision per
   candidate. Since 2026-12-25 also: shared projects that rely on something only this user has, pairs applied by half
   in an earlier run, and personal changes a project was never compared with ("Changes that belong together", below).
5. **Note practices for the library (step 6;** before 2026-12-09 this step wrote the library): new practices,
   changes to entries and bundles go to `~/.claude/harness-sync/library-candidates.md`, one section per project
   (its path), "User level", "Suggestion: <title>" or "From the docs", each practice with its kind, mechanism,
   level, a generic description, requirements and a note. Nothing goes into the library here: the library update writes
   them once the user allows their project. Practices already in place are still recorded as decisions.
6. **Proposal report (step 7),** written for readers who aren't developers (changed 2026-11-26): a plain summary
   first (nothing has changed yet, how many changes, the worst security finding, what needs the user's hands);
   then, since 2026-12-14, a **notice on secrets** in every report, also when nothing about secrets was found:
   plain advice, not a finding (no number, no tick box). It says to keep a project's tokens, user names and
   passwords in one protected place (an env file that git ignores and Claude is set up not to read, or a secret
   store service), that environment variables set by hand are harder to manage, and to move a secret that sits
   elsewhere and change the code that reads it. One line per place says how it appears to handle this, judged
   from the harness alone: no project code, configuration or document is read for it. The notice sits in a red
   frame, so it reads as a section apart from the findings, and its per-place lines are set smaller;
   then a **Security** section, worst first, with coloured severity labels; then the changes grouped by place in
   words the user knows ("All your projects", "Claude Desktop", "Project: <folder>"). Each row has a plain title,
   why it helps, what the user has to do, and badges (shared with your team, removes something, manual); files,
   exact text, library ids, evidence and risk names sit in a collapsed Details section. No jargon in the visible
   text; unavoidable terms link to a short glossary at the end. Missing prerequisites become earlier rows; bundle
   rows sit together; each row for all projects says how many projects it affects and which ones it wasn't checked
   against. Rows that need each other say so on the row (since 2026-12-25). It is published as a private
   Claude artifact, one per run ("Harness scan report YYYY-MM-DD"), in compact type since 2026-12-14 (body text
   about 15px, nothing under 12px). Each run writes its own page, so since 2026-12-22 the skill looks at it with
   every section open, wide and at phone width, before publishing, when the session has a browser: in one user's
   report the glossary had inherited the rows' columns and showed one word per line. Since 2026-12-14 each row has a tick box
   ("Apply this change"; a shared-skill row has its three ways) and a note box for how the user wants it done, and
   the report ends with a note for anything else and **Send my answers to Claude**. `report-answers.js`, inlined
   in the page, draws them; Send saves the answers in the page's own data (`db`, `answers/latest`, readable and
   writable only by the owner and editors), or, where the page can't save, shows them as text to paste. Since
   2026-12-22 Send then posts one short comment to Claude on the page (its `comments` capability, which claude.ai asks
   the user to allow the first time), and that wakes the session; the comment only delivers, and every approval stays
   in the chat. Where no session can be reached, the page asks for "sent" in the chat, as before. The chat gets the
   link and one plain request:
   tick and Send, or answer in the chat (numbers, "explain <n>", changes to a row, changes of the user's own).
   Without the Artifact tool, the same report goes to `~/.claude/harness-sync/reports/YYYY-MM-DD.md` instead,
   with `- [ ]` rows and a `Note:` line under each for the user to fill in.
   Since 2026-12-18 the report has **two parts**, so someone who isn't a developer can stop after the first:
   **Part 1: For everyone** (the notice on secrets, security, and every change except advanced practices) and
   **Part 2: Advanced**. In a basic run part 2 is one line: how many advanced suggestions fit, and the command
   that shows them (`/harness-toolkit:scan-and-repair-advanced`). In an advanced run it holds those rows, grouped by
   place, numbers running on from part 1, with its own "tick all"; the Tick all at the end then takes part 1 only. In
   the chat, "all" means part 1 and "all advanced" adds part 2. Each place in part 2 opens with its map of
   instructions and checks: a count line and a folded table (below).
   Since 2026-12-22 every section starts **collapsed** and a click on its heading opens it (`<details>`, the heading
   in its `<summary>`): the notice on secrets, security, each place's changes, installed plugins, the closing lists
   and the glossary. The heading says how many changes or findings are inside and how serious the worst one is. The
   summary, the headings of the two parts and the answers with Send stay visible. The Markdown report stays flat.
7. **Confirm (step 8):** answers sent from the report are read from the page's data: ticked rows are picked, a
   note is a question (answered like "explain <n>") or a wish that changes the row, and the closing note holds the
   user's own changes. Each row says its part: an advanced row left unticked is only not picked, never declined.
   "explain <n>" gets a plain answer in the chat first. Since 2026-12-25 the skill then asks about each pair of which
   only one half was picked (both, neither, or only this one) and, for a personal change a project can't overrule,
   whether it may check the projects that weren't picked. It sums up what will happen, which outside folders the edits
   touch and which repositories get staged files (it asks only where staging would mix with the user's own changes or
   staged files), asks "Is there anything you want adjusted before I start?" until the answer is no, then asks "Are
   you sure you want to start the adjustments?". On no, no harness file changes, and the next run finds the same
   changes again.
8. **Apply (step 9):** only the confirmed changes, in dependency order. Line endings are kept; each rule ends up
   in one place; mirrored copies follow; every change is verified by grep. Since 2026-12-25 the changed files are then
   staged (`git add`), each by its name, with older files that must go into the same commit; never files git ignores.
   The yes in step 8 covers it. The commit and the push stay with the user.
9. **The user's own changes, noted (step 10):** only for changes the user asked for that differ from the report,
   on yes or no. A change the report didn't propose is noted as a generic practice (a one-off fix gets no note);
   a changed row is noted as a change to its entry only when it improves the practice in general. Rows the user
   only picked or left out need nothing: step 6 already noted them.
10. **Record (step 11):** a decision per proposed row (an advanced row left unticked gets none, so the next
    advanced run offers it again), a `log.md` entry with the report link, the number of
    projects picked and the practices noted, `changelog.py --mark` and `inventory.py --record --selected` (projects
    not picked keep their earlier fingerprints). After a no, only the log entry.
11. **Final report (step 12):** the same artifact is updated with the outcome, in the same plain style: a summary
    of what changed where, a checklist "What you need to do now" (Desktop edits, replacing a secret, restarts,
    commits in shared repos), both always visible, then the sections, collapsed as before: the notice on secrets, the security section with what was fixed and what still
    needs the user, then every
    row marked Applied or Not applied with its details collapsed, the user's own changes and the practices noted
    for the library. The files that wait for a commit are listed per repository, by name. The chat gets the link, the
    counts and the next action; when practices were noted, it points to `/library-update`.

## The project pick

Built 2026-12-09, at the user's request: scan-and-repair scans no project before the user has picked it, a later
run shows last time's pick already ticked, and the library update offers only projects from that pick.

- **The list** (`inventory.py --list [--json]`): the projects from `~/.claude.json` and `config.json` that have a
  harness or memory, judged from file and folder names alone (nothing is read), numbered in a stable order, each
  with a short label (the folder name, or parent/name when two share one), its path, whether it was picked last
  time, and whether it was ever scanned. Excluded, vanished and harness-less folders, and picked projects no
  longer found, are listed apart.
- **Saving** (`inventory.py --select`): numbers ("1,3" or "1 3"), paths, or one of `all`, `none`, `same`. A wrong
  token saves nothing. The pick is `selection` in `state.json`: the date and the project paths.
- **Asking, first choice: the checklist panel.** The plugin's mod (`hooks/checklist.tsx`) registers a tool,
  `mcp__harness-toolkit__checklist`. The skill calls it with the items and which start ticked; a panel opens beside the
  chat with the question, an optional `note` in bold under it, a numbered row per project (`1  [x] name`) that a
  press ticks or unticks, a field for typed answers, All (a), None (n), the confirm button (d) and Cancel. The field
  takes the answers the list in the chat takes: "1 3 5" or "2-4" set the ticks, "+2 -3" changes them, "all",
  "none", and "ok" confirms; an answer it can't read keeps the ticks and the text and says why under the field. It
  has the keyboard when the panel opens, in the terminal and in VS Code alike, so the letter keys of the buttons
  reach them only after Tab (since 2026-12-22, when the user asked for one way to answer on both; before, rows had
  keys 1-9 and no number past the ninth). The buttons sit right under the last row: the list scrolls in a part
  of its own only when the pane is too short for it, since such a part takes every free row and, docked beside a
  fullscreen transcript, pushed the buttons to the bottom of the screen (fixed 2026-12-14). The
  tool waits for the answer and returns it as JSON text: `done` with the ticked ids, `closed`, or `unavailable`
  with a reason. It opens the pane once to learn whether it is drawn, then opens the same pane again with
  `wait`, which resolves at the close and doesn't count against the hook's time limit. Found in the first live
  calls on 2026-12-09: a registered tool must answer with text (the engine refuses an object), and a hook waiting
  on its own promise is cut off after about 10 seconds; the test kit checks neither.
- **When the panel can't show** (`unavailable`, or the tool is missing): one numbered list in the chat, `[x]`
  before last time's pick and `[ ]` before the others, answered with "ok", "+2 -3", "all", "none" or "1, 4". Until
  2026-12-14 this was the question dialog, split into "tick to drop" and "tick to add" sections because it can't
  pre-tick and holds 4 options per question; the user asked for one list with ticks instead. The library update and
  `/show-company-plugins` ask the same way, and the panel's own tool description says so (until 2026-12-21 it still
  named the question dialog).
- **Terminal and VS Code.** The panel is drawn by both. In the terminal CLI a pane Claude opens is placed only
  from 144 columns, but one the person asked for at any width, and a typed command counts as asking. So typing
  `/harness-toolkit:scan-and-repair`, `-advanced`, `library-update` or `show-company-plugins` opens the pane at once
  with one line ("The checklist opens here as soon as Claude has the list."), and the tool's call fills it; a turn that
  ends without a list closes it. From 110 columns it is docked beside a fullscreen transcript, else inline above
  the prompt. All calls share one pane id, `checklist`: an id the person opened before (and didn't close by hand
  since) is placed from 110 columns, so there a run started in plain words gets the panel too; below that it answers
  `unavailable` and the skill asks with the list in the chat. A second list while one waits is `unavailable` as well.
  Rows are ticked with the arrow keys and Enter or by typed numbers on both layouts, and by mouse only in Claude
  Code's fullscreen layout (`/tui fullscreen`, saved as `tui` in the settings, or `CLAUDE_CODE_NO_FLICKER=1`); on the
  classic layout the panel says so in a dim line, from the render's `viewport.isFullscreen`. The user wants the box
  beside a project tickable in the CLI as in VS Code (2026-12-22). What doesn't work, tried in a real terminal: a wait
  on an undrawn pane (it answers at once), and opening the pane after the person's answer to `$.ui.ask` (it doesn't
  count as asking). The panel needs a Claude
  Code that loads plugin mods and the plugin loaded (installed, or its folder in `CLAUDE_CODE_PLUGIN_DIRS`);
  skills linked into `~/.claude/skills` alone have no such tool and use the list in the chat.
- **The library update's question.** `library-update` starts with `inventory.py --show-selection`. When
  scan-and-repair has never run, or never saved a pick, it tells the user to run `/scan-and-repair` first and stops (an
  unattended run logs that and stops). Otherwise it offers the projects of the last pick that have practices
  waiting in `library-candidates.md`, plus the user level, none ticked, through the same panel or dialog. Ticked
  sources are written to the library (step 4 of the library update) and removed from the file; unticked ones are removed
  and logged; a closed or unanswered question, or a project no longer picked, leaves its practices waiting.
  Practices from a suggestion or the docs need no question. The same question lists the marketplaces added on the
  machine (`library.py marketplaces`; Anthropic's own is left out), those saved as the team's ticked; the answer
  is saved with `library.py marketplaces --team` (added 2026-12-09). A closed or unanswered question keeps the saved
  pick.

## Security check

Built 2026-11-26. Every run of `/scan-and-repair` runs `security.py --selected` over the user level, Claude Desktop
and every picked project, whatever the mode; in suggestion mode only Critical and High findings become rows.

- **What the script finds:** secrets written in harness files and configs: 65 known formats. Among them:
  - **Azure and Microsoft:** storage and Service Bus keys, SAS signatures, Entra client secrets, Azure DevOps
    tokens (also inside a git address), Teams webhook addresses, NuGet `ClearTextPassword`.
  - **Google Cloud:** service-account key files (also base64-encoded), OAuth access and refresh tokens.
  - **Build and registries:** Maven `settings.xml` and other XML passwords (WildFly datasources, SOAP
    WS-Security), WildFly `clear-text` credentials, `.npmrc` tokens, Docker `config.json` logins,
    `docker`/`az`/`helm login -p`, JFrog keys and reference tokens.
  - **Databases:** passwords in connection URLs, SQL Server, ADO.NET and ODBC connection strings, Oracle connect
    strings (`user/password@`) and JDBC `password=` parameters.
  - **Other:** Basic and Bearer `Authorization` headers; GitHub, GitLab, Atlassian, Slack, AWS (key ID and secret),
    Stripe, npm, PyPI, Hugging Face and SendGrid formats; private keys including PGP key blocks. Since 2026-12-21,
    22 more with a fixed prefix: NuGet.org, Docker Hub, GitLab trigger, runner, deploy and CI job tokens, Bitbucket,
    Vault, Terraform Cloud, Postman, Grafana, Sentry, DigitalOcean, Linear, Notion, Figma, Databricks and Twilio;
    Groq, Perplexity, Replicate, Tavily and LangSmith keys; Google Chat and Discord webhook addresses.

  Beyond known formats, it also finds: values assigned to secret-like names, also when the name is part of a
  longer one such as `DB_PASSWORD` or `artifactoryPassword`; credential files found by name (keystores, `.pfx`,
  `.ppk`, `id_rsa`, `.netrc`), never read; literal values under secret-like keys in `env`, MCP `env`,
  `headers`, arguments and URLs; and a login written into an MCP server's or HTTP hook's URL
  (`https://<token>@host`). In skill folders it reads text files by extension and also `.env`, `.npmrc`,
  `Dockerfile` and other files without one; in hook folders it reads every file.
- **Permissions, MCP, hooks and instructions:** `bypassPermissions` and the switched-off bypass warning; allow rules
  for any shell command, a script interpreter with any arguments, network commands to outside hosts, destructive
  commands, writes anywhere, or any web page; `additionalDirectories` reaching a whole drive or the home folder;
  `enableAllProjectMcpServers`; unpinned `npx`/`uvx` MCP servers and plain-HTTP servers; since 2026-12-21 also
  unpinned container images, servers on the deprecated SSE transport, and a server in a project's `.mcp.json` named
  like one of the user's own, which starts in its place there (Medium); hooks that download and run code, evaluate
  text, fetch outside text at session or prompt start, or run scripts from temp folders; subagents with
  `permissionMode: bypassPermissions`; skills whose `allowed-tools` allow any shell command; instructions and
  memories that tell Claude to act on outside content or start without permission prompts; marketplaces not from
  Anthropic (one information line); since 2026-12-21, allow rules for every tool of an MCP server (`mcp__server`,
  `mcp__server__*`) or of every server (`mcp__*`), OWASP MCP02: Medium for every server or one whose name says it
  changes things, otherwise Low. An allow rule that a deny rule cancels is not counted.
- **Rule of Two (combination):** per project, the script adds up what Claude may do without asking, from the user
  level and the project together: read text others write (any web page, web search, network commands, `gh`/`az`
  CLIs, hooks that fetch at session start, MCP tools that read tickets, mail, wikis or pages), reach private data
  (secrets in the project's own files and memory, folder access to a whole drive or the home folder, MCP tools on
  databases, trackers, mail or drives), and send data out or change things (network commands, any web page,
  `git push` with a wildcard, MCP tools that create, edit, send or navigate). All three together is one finding:
  High when each part is certain, Medium when a part is a guess (an MCP tool judged by its name, a shell rule the
  sandbox may block, a user-level secret Claude may never read). It is reported once at the user level when that
  level alone has all three. Rules that allow any command, and bypass mode, are reported on their own and left out.
  Based on Meta's Agents Rule of Two and Simon Willison's "lethal trifecta".
- **Guardrail coverage** (added 2026-12-12): for the user level and each picked project, whether anything stops
  Claude from printing secrets, reading secret files, and running commands that can't be undone. It counts
  PreToolUse hooks by the name of their script and the tools they are matched to, deny rules (ask rules too for
  commands that can't be undone), the sandbox's credential rules outside Windows, managed settings, and the hooks of
  installed plugins. A project also has the user level's guards. Findings:
  - `guardrail-missing`, one per place: the kinds with no guard; in a repository pushed to a remote, the kinds
    guarded only in personal settings, so teammates aren't covered; hooks it couldn't place by name, for Claude to
    open. Medium when a missing secret guard meets signs of secrets (secret files by name near the project root,
    secret findings, keys named like secrets, instructions about credentials), otherwise Low.
  - `guardrail-weak`, one per guard hook, Medium: it fails open (no `onFailure: block`), misses one of the two
    shells on Windows, its script is missing or not committed with the settings that run it, or (since 2026-12-22)
    the program that starts it isn't found on this computer. On Windows, a `python` or `python3` that leads to the
    Microsoft Store's folder is reported as "may not start", for Claude to check with `--version`. The program is
    looked up, never run.

  The output ends with what each place has. It never reads project files and never tests what a guard blocks.
  Based on OWASP's AI Agent Security and Secure Coding with AI cheat sheets and the OpenSSF Scorecard method.
- **Installed plugins** (added 2026-12-18, FUTURE_SUGGESTIONS.md item 12): the plugins that are on at the user
  level or in a picked project, except those from the company's catalogs (`team_marketplaces`) and Anthropic's.
  Each version is checked once: `inventory.py --record` saves the versions (`plugins_checked` in `state.json`),
  later runs list them as unchanged, and `--all-plugins` checks them again. Only what runs is read: hooks, MCP
  and LSP servers, monitors, `bin/` files, skills and commands, and the scripts they start or keep in a skill's
  folder; bundled code (`node_modules`, `dist`, minified files and the like) is named, never read. The user-level
  checks run on those files, plus `plugin-download-run`, `plugin-hook-sends` (an HTTP hook to an outside
  address) and `plugin-secrets-out` (a script that reads secrets and makes network calls) at High, and
  `plugin-sends-out`, `plugin-reads-secrets` and `plugin-remote-mcp` at Medium. Every plugin finding's fix is
  to turn the plugin off, uninstall it or tell its author. In the report, High and Critical become security rows
  that turn the plugin off when ticked; Medium and Low go into one line per plugin in part 2 of an advanced run.
- **Where it looks:** CLAUDE.md files, rules, agents, commands, skills (instructions, frontmatter and supporting
  scripts), hooks, settings, `.mcp.json`, project memory, the `mcpServers` sections of `~/.claude.json` (nothing
  else in that file), Claude Desktop's config, and installed plugins from other catalogs (above). Not: project
  code, skills synced from claude.ai, the plugin's own skills, or plugins from the company's and Anthropic's
  catalogs.
- **Severity:** a known-format secret in a file tracked in a git repository with a remote is Critical (treat it as
  exposed); a possible secret is at most High until confirmed. Each finding carries a plain reason, a fix, the
  risk names from the OWASP Top 10 for LLM Applications, the OWASP Top 10 for Agentic Applications 2026
  (ASI01-ASI10) and, for MCP findings, the OWASP MCP Top 10 (2025 edition, still a beta: MCP01-MCP10), and its CWE
  weakness type (for example CWE-798 Use of Hard-coded Credentials). The report shows risk names and CWE only in
  each row's collapsed details.
- **Never a value:** the script names keys and kinds of secrets only, masks anything secret-looking in the rules,
  commands and addresses it quotes (known formats, the value after a secret-like name, also `--name value` and
  `Authorization: Bearer ...`, and the login part of an address; `inventory.py` masks hook commands the same way),
  and Claude never prints, moves or stores a secret value: the fix takes the value out of the file and the user
  puts it in their environment or credential store, and rotates it when it was shared.
- **Claude's part:** confirm each finding by reading the line, drop false positives (noted in the report), check
  the uncertain parts of a Rule of Two finding against the tools the MCP servers really have, and look for what a
  script can't judge (prompt-injection wording, untrusted MCP servers or plugins, tool descriptions that carry
  hidden instructions (MCP03 Tool Poisoning), scripts that send data out).
- **Tested** on two scratch harnesses with planted problems: 29 findings, all expected, and 40 findings covering:
  - 6 Azure and Microsoft secret formats plus npm;
  - the 7 lines of the five fixed gaps;
  - 17 lines and 2 credential files of the survey formats, in real file kinds (`settings.xml`, `standalone.xml`,
    `nuget.config`, `.npmrc`, Docker `config.json`, a service-account key, `Dockerfile`, a deploy script);
  - five Rule of Two cases (all three certain; all three through one MCP server; two of three; a way out
    cancelled by a deny rule; inside the sandbox).

  Look-alike lines stayed quiet: placeholders, `$(gcloud auth print-access-token)`, `--password-stdin`,
  `sqlplus / as sysdba`, an organisation name in a git address, and `id_rsa.pub`. None of the 39 fake secret
  values was printed.
- **First real run** (review mode on the maintainer's machine, 2026-11-26): 10 projects, 15 findings in about 10
  seconds; the report turned them into 6 security rows after Claude's check.
  - The Rule of Two finding was confirmed against the connected tools and raised to High: Jira and Azure DevOps
    items read, Jira edited and the browser driven without asking.
  - Two false positives were dropped: secret names in a `gcloud` command and in a hook test.
  - A third, placeholders in a string with `\n` escapes, was fixed in the script during the run.
- **Installed from the public catalog** (2026-12-25): the check reported a search pattern in its own `security.py`
  as a High password, with the advice to turn the plugin off. Fixed the same day; a test now checks this plugin's own
  files as an installed plugin.
- **Patterns and sources** in detail, the 65 secret formats recognised today,
  18 to add later, the guardrail coverage check (section 5) and the plugin check (section 6):
  [SECURITY_PATTERNS.md](SECURITY_PATTERNS.md).

## Instructions and checks

Built 2026-12-18 (FUTURE_SUGGESTIONS.md item 23), for advanced runs only. From Böckeler's harness engineering
article: a harness steers Claude with instructions before it acts and catches mistakes with checks after it acts;
a rule that nothing checks gets broken, and a check that no instruction mentions makes Claude fail and retry.

- **`checks.py --selected`** lists per place (the user level, each picked project): every check, meaning hooks of
  every event and type from managed, user, project and local settings and from the plugins that are on there (each
  with what its event lets it do, whether a program or a model decides, and why it may not run: it fails open, its
  script is missing, the program that starts it isn't on this computer (since 2026-12-22, the start check of
  `security.py`), or on Windows it covers Bash but not PowerShell), permission deny and ask rules, the sandbox,
  and subagents whose name or description says they review; the instruction files, meaning CLAUDE.md files (with the
  files they import with `@`) and rules files; the lines in them a program might check, whole paragraphs and list
  items found by keywords and tagged with a kind (commit or push, command, file or path, file format, before the
  turn ends, companion change); and the feedback memories. Names and masked text only. Code blocks, headings and
  comments are skipped.
- **Claude reads the instruction files in full** (since 2026-12-22). The script's lines are only a starting point:
  the keywords miss rules, and wider ones list nearly the whole file.
- **Claude pairs them** and drops what a program can't check. It proposes, as part 2 rows: a check for an
  instruction nothing checks (in the form of the library entry that fits), a check for a correction that keeps
  coming back in feedback memories, and one line of instruction for a hook in the user's or the project's own
  settings that blocks something no instruction mentions. Guards for secrets and commands that can't be undone stay
  security findings in part 1; the map points to them.
- **In the report**, each place in part 2 opens with a plain count line ("7 of your instructions could be checked by
  a program: 3 are, 4 aren't. 1 check has no instruction.") and a table folded under it: instruction, check or
  "none", checked by a program, by Claude or not at all, and the row that proposes a fix. The words are
  "instructions" and "checks", with a glossary line for each.
- **Decided per instruction:** `library.py decide ... --item "<the instruction>"` records a map row on the entry
  whose form it uses, so a no to one rule's check leaves the others open. `matrix` shows item decisions apart;
  they never count as a decision on the practice.
- Out of scope: CI pipelines, git hooks, `.gitignore`, and the project's own linters and tests unless a hook runs
  them; whether a rule is right.

## Change tracking

- At the end of a run, `inventory.py --record --selected` saves a SHA-256 fingerprint of every harness file of the
  user level, Desktop and the picked projects, grouped by level, skill supporting files and memories included. No
  file content is stored. Projects not picked keep the fingerprints of their last scan, so a project picked again
  later is compared with that scan. It also saves the versions of the plugins the security check looked at.
- Each snapshot has a run number, the run each project was last scanned in (`scans`) and what each run found changed
  at the user level (`user_changes`: file names under `~/.claude`, a skill as one entry; kept until every project was
  scanned after it). With that, the inventory names for each picked project the personal settings that changed since
  its last scan, also when the project itself is unchanged (built 2026-12-25). It does so in a suggestion run too,
  since such a run also ends with `--record`. A snapshot saved before that doesn't know a project's last scan: the
  project is compared with all personal settings once.
- A run stopped at "Are you sure you want to start the adjustments?" records no snapshot, so the next run sees
  the same changes.
- `inventory.py --since last` marks files `NEW` or `CHANGED` and lists deleted files, new projects (reviewed in
  full) and picked projects no longer found.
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

Only the picked projects are read, so a global row names the others: "Not checked against <n> projects: ...". A
project can't overrule an instruction, a hook, a `deny` or `ask` rule, or a new or renamed skill (it hides a project's
own of that name). For these, step 8 asks whether it may check the projects that weren't picked, for that one question
(the user's decision, 2026-12-25). On yes, `inventory.py --not-picked` lists their Claude files, nothing else found
there is used, and they don't count as scanned. On no, or when one contradicts, it recommends the change in the
scanned projects only; the user can still choose to make it everywhere. A project that then needs a line changed or a
switch-off has to be picked first.

What a project can do about a user-level item (docs as of 2.1.331):

| User-level item              | Per-project switch                                                                 |
|------------------------------|------------------------------------------------------------------------------------|
| `~/.claude/CLAUDE.md` line   | none: both files load, and Claude may follow either when they contradict. A "project file wins" line is a convention, not enforced |
| `~/.claude/rules/<x>.md`     | `claudeMdExcludes` in the project's `.claude/settings.local.json`. The docs show no user-rules example, so test once |
| settings value (`model`, ...) | the project's value wins                                                          |
| permission rules             | lists combine and are read deny, then ask, then allow: a user-level `deny` or `ask` holds everywhere and no project can allow it; a project's own `deny` or `ask` wins over a user-level `allow` |
| hook                         | none for a single hook: hooks from all levels run. `disableAllHooks: true` in a project turns off every user and project hook and the status line |
| skill                        | a same-name project skill doesn't replace it; `skillOverrides` with `off` in project settings hides it, and probably the project's own of that name too (the docs match on the name alone): test once |
| subagent                     | a same-name project agent replaces it                                              |

In a shared project a switch-off, or a personal preference, goes into `.claude/settings.local.json` or
`CLAUDE.local.md`, after a check that git ignores the file; if not, it goes into the repository's `info/exclude` list.

Sources: [memory](https://code.claude.com/docs/en/memory#how-claude-md-files-load),
[settings](https://code.claude.com/docs/en/settings#lists-merge-instead-of-overriding),
[permissions](https://code.claude.com/docs/en/permissions#manage-permissions),
[hooks](https://code.claude.com/docs/en/hooks#disable-or-remove-hooks),
[skills](https://code.claude.com/docs/en/skills),
[subagents](https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope).

## Changes that belong together

Built 2026-12-25, after the user asked what happens when only one half of a change is picked (a personal change
without the project's part, or the reverse), and when colleagues get a shared project's files but not the user's
personal settings.

- **On the report page.** A row that needs another carries `data-needs` and `data-needs-why`; a personal change and
  its switch-off rows name each other. `report-answers.js` writes on both rows what goes with what and why. When only
  one side is ticked, both rows and the line above Send say so, with a button that ticks the rest and names every
  change it ticks. It never ticks one by itself, and a half-picked pair can still be sent: the answers hold it as
  `lacks`. A shared-skill row is linked but never ticked by the button, since it has three ways. A move from one place
  to another is always one row.
- **Before anything is applied.** Step 8 asks about each half-picked pair, also when the user answered in the chat:
  both, neither, or only this one, with what goes wrong.
- **Remembered.** A pair the user wants by half is saved with `inventory.py --half`. The next inventory that covers
  both places lists it ("Applied without the part they need"), and the missing part comes back as a row once; left
  out again, it is marked as left out on purpose (`--half-keep`) and not proposed again. `--half-done` forgets a pair
  that is complete now, or whose change is gone. A pair whose projects weren't picked is only counted.
- **Shared projects stand on their own.** In a project whose repository has a remote, `inventory.py` marks each
  committed file that names something only this user has: a personal skill, subagent, command or hook script, a plugin
  installed for the user alone (unless the project enables it), a path in the home folder. A part the project holds but
  hasn't committed yet stays on the list and says so. It is a hint, with names
  and lines only; Claude judges it and proposes to put the part into the project, to say in the project what each
  person sets up, or to take the mention out. MCP servers aren't in the hint: their names are in `~/.claude.json`,
  from which the script prints project paths only.

## The library

- One generic practice per Markdown file. The frontmatter holds id, title, category, level, mechanism,
  applies-when, sources, verified-against, verified-on, updated, status, and optional `tier`, `requires` and
  `related`.
  The body has Practice, Why, How and an optional Pitfalls section.
- It stores Claude's recommended current form, even when a project declined it (decided 2026-11-23).
- Only `library-update` writes it (decided 2026-12-09; until then scan-and-repair wrote it after its
  analysis). scan-and-repair notes what it finds in `library-candidates.md`, and the library update writes a project's
  practices only when the user allows that project in the library update's question.
- `level: global` is only for things about the person or the machine. `applies-when` must be testable from
  harness files and the machine, never from a project's code.
- `requires` links practices across levels. A shared project keeps its own copy of what it needs, because
  teammates don't have the user's `~/.claude`.
- `tier` (since 2026-12-18): `baseline`, the default, or `advanced`, for a technique that changes how the user
  steers Claude and pays off mainly for people who use Claude Code a lot. Security practices are never advanced,
  and a baseline practice can't require an advanced one (`check` enforces it). Changing a tier doesn't bump
  `updated`. Advanced so far: `turn-repeated-corrections-into-checks`, `claude-md-as-a-map` and
  `format-and-lint-after-edits`. An older `library.py` (0.4.1) checks, lists, indexes and syncs a library with `tier`
  without a problem (tried 2026-12-18 in a sandbox); an older skill simply proposes the advanced practices in every
  run, as before.
- **Bundles** are named sets of practices that work well together, complete under `requires`, and adopted
  member by member.
- **Skill cards** (built 2026-12-09, `skill-cards/` in the library) point to whole skills others can install,
  when one does a job better than the plain skill people write for themselves; for example a skill that creates
  Jira work items by written team rules, with subtasks and release notes, against one that creates a bare task.
  A card holds the job (`purpose`), what the skill adds (`does`), what it calls (`tools`) and one install line,
  `get: plugin: <plugin>@<marketplace>`; it never copies the skill. That line is the only place a card may name
  something internal, and `check` exempts it alone from the private-name check. A skill that isn't in a plugin
  gets no card. In every run scan-and-repair compares the user's own skills with the cards, on their machine, and
  for one that does less proposes a row with three answers: use the shared skill (install its plugin), add the
  missing steps to their own, or keep theirs (recorded on the card, not proposed again until the card changes).
  It proposes nothing when the plugin is already installed or its marketplace isn't added on the machine; for a
  missing marketplace the report's end names it and says how to add it (ask the team for its address, then
  `/plugin marketplace add <address>`), since a card can't carry an internal address (2026-12-22). A skill of the
  user's that does a job well is noted as a card, and the library update writes it once the user allows its source.
- **Cards for the team's marketplaces** (built 2026-12-09). The library update's step 5 reads the plugins of the
  marketplaces the user ticks as the team's: `library.py marketplaces <names> --fetch-to <scratch folder>` reads
  each marketplace's repository as it is now (a shallow, sparse clone), so a plugin added since the user's last
  marketplace update is listed too, and it says when the user's own copy is behind; that copy is never changed.
  A plugin kept in the marketplace's repository is read from there; one kept in its own repository (as in the
  team's catalogs, whose copy holds only `marketplace.json`) from a sparse clone of that (manifest, skills and
  commands only; git never asks for a login). When a repository can't be read it falls back to the user's copy
  or the installed plugin. It prints each skill with
  the file to read and the card that covers it, cards whose skill is gone, and plugins listed in two of the
  marketplaces. The library update gives a card to each skill that does a job people also write their own skills for,
  skips skills that only serve their plugin (setup, prerequisite checks, configuration migrations), puts the
  steps of one job on one card, re-reads a skill when its plugin's version differs from the card's
  `plugin-version`, retires cards whose skill is gone, and deletes the fetched folder. A card's `get` line now
  also names the skills it covers (`get: plugin: <plugin>@<marketplace> skill: <a>, <b>`), and `check` refuses
  one skill on two current cards. scan-and-repair's "add the missing steps" reads the shared skill through the same
  command, because the marketplace's copy often doesn't hold the plugin. A plugin in both a release and a dev
  catalog gets one card, naming the release catalog; a plugin only the dev catalog lists gets its card from there,
  and the card moves to the release catalog once that lists the plugin too (the user's rule, 2026-12-13).
- **Nothing per user** (decided 2026-11-23): no copies of anyone's harness, no record of who applied what.
  Decisions stay in each user's own `decisions.jsonl`.
- Entries are never deleted, only superseded or retired. A change to what an entry recommends bumps `updated`,
  which makes the skill offer it again; a plain re-check bumps only `verified-*`.
- `library.py check` enforces the format, dependency rules, bundle completeness and sharing safety: private
  terms from `config.json`, the user's own name (the parts of the home folder's name, except generic account names
  such as `root` or `user`), absolute paths, emails, IP addresses, credentials and private hosts.
- **Shared copy and sync** (built 2026-11-26). The shared library is `library/` on `main` of the plugin
  repository (`library-source.json`; `library_source` in `config.json` overrides it). In the public GitHub copy
  that file names the GitHub repository, so its users sync from there without a sign-in. Every run of either skill
  starts with `library.py sync`: a shallow git clone or update of that branch into
  `~/.claude/harness-sync/library-upstream/`, then new and changed files are copied into the user's library copy
  and `INDEX.md` is regenerated. A file the user changed since the last sync is kept (deleting it takes the
  shared version next time); files only the local copy has stay; nothing is deleted. Without git access, the
  copy inside the installed plugin is used, and only missing files are added from it, because it can be older
  than the last fetch. A library change therefore reaches every user at their next run, with no plugin
  release. `library_sync: false` turns it off, for a library folder that is a clone of the shared repository.
  Since 2026-12-23 a file that only a re-check changed (`verified-against`, `verified-on`) is not taken for the user's
  own edit: a library update touches those lines in every practice, and such files would never have taken a shared
  change again.
- **Back to the shared copy** (built 2026-12-23; the user's decision that day, replacing the automatic merge of item
  11 in [FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md)). After a library update's report the user ticks which additions
  to send. `library.py share <id>...` makes one branch, `library/<date>-<first id>-<4 characters>`, from the shared
  `main`, with only those entries, and one pull request into `main`.
  - **The maintainer decides.** A rule on `main` ("Automatically included reviewers", limited to `/library/*`) adds the
    maintainer to every pull request that changes the library, however it was opened. It is optional, so the
    maintainer can still push releases to `main`. An approved pull request reaches everyone at their next run, with no
    plugin release; a rejected one stays in the sender's copy.
  - **What is sent:** new entries and the user's changes. Not offered: entries only re-checked, entries already sent
    and unchanged since, and entries whose shared version changed too since the last sync (sending them would undo
    that change).
  - **Checked first:** the shared library with the additions must have no problem in `library.py check` that it
    doesn't have without them, so private terms, paths and secrets never leave the machine, and a practice whose
    requirement only exists locally is refused.
  - **`INDEX.md` stays out:** each sync writes its own, and open pull requests would conflict in it. The maintainer
    runs `library.py index` after merging `main` into `develop`.
  - **One way for everyone** (the user's decision, 2026-12-23): git's stored login pushes the branch, and the script
    prints the page where the user presses Create. Nothing else has to be installed or signed in; an earlier form that
    opened the pull request with the Azure command line was dropped the same day.
  - **Off** where `library-source.json` has no `pull_requests`, where `library_source` in `config.json` names another
    address without them, and with `library_sync: false` (the maintainer commits in the repository).

## Safety rails

- No project is read until the user has picked it (step 0), and nothing found in a project reaches the shared
  library until the user allows that project in the library update. The one exception needs its own yes in that run:
  a look at the projects not picked, for contradictions with one personal change (step 8).
- Nothing in a harness changes until the user has checked the report and answered yes to "Are you sure you want
  to start the adjustments?".
- It never writes `~/.claude.json` and never prints credential values; the scripts print names only.
- No commits or pushes in the user's repositories: the changed files are staged by name, and the report lists them. The
  one push is a library update's: the library entries the user ticked, on a branch of the shared library (since
  2026-12-23).
- Each project's own rules on editing its harness are followed. An edit in a folder outside the session asks for
  permission each time. `/add-dir` or `--add-dir` in the terminal CLI skips those prompts, but the VS Code extension
  has no `/add-dir`. Never bypass mode.
- Models: Sonnet with low effort for inventory and excerpts; Opus for judgment and every edit.

## Script commands

| Command                                                                           | Does                                                        |
|-----------------------------------------------------------------------------------|-------------------------------------------------------------|
| `inventory.py --list [--json]`                                                    | the projects to pick from, last time's pick marked (names only, nothing read) |
| `inventory.py --select 1 3 \| all \| none \| same`                                | save the pick (numbers from `--list`, or paths)             |
| `inventory.py --show-selection`                                                   | the last pick, or "scan-and-repair has not run on this machine yet" |
| `inventory.py [--selected] [--project P] [--memories]`                            | inventory of the user level, Desktop and the picked projects (or every project, or one) |
| `inventory.py --since last` / `--since YYYY-MM-DD`                                | the same, with changes since the snapshot or a date         |
| `inventory.py --record [--selected]`                                              | save the fingerprint snapshot and the checked plugin versions (end of a run); with `--selected`, unpicked projects keep theirs |
| `inventory.py --not-picked`                                                       | only the projects that weren't picked, for the one question the user said yes to; compares and saves nothing |
| `inventory.py --half "APPLIED" "LEFT OUT" --at T T [--why W]`                     | remember a change applied without the part it needs         |
| `inventory.py --half-keep N...` / `--half-done N...`                              | mark these as left out on purpose / forget them (complete now, or the change is gone) |
| `changelog.py [--since V] [--last N] [--all] [--grep RE]`                         | harness-related changelog lines                      |
| `changelog.py --mark VERSION`                                                     | record the version and date of this run                     |
| `library.py list [--older-than V]`                                                | entries, bundles and skill cards with their last verification |
| `library.py check` / `index`                                                      | lint the library, skill cards included / regenerate `INDEX.md` |
| `library.py matrix [--target T] [--revised]`                                      | latest decision per practice and target, and per item       |
| `library.py deps ID --target T`                                                   | what a practice requires and whether the target has it      |
| `library.py bundle ID --target T`                                                 | a bundle's members in apply order and what the target has   |
| `library.py decide ID TARGET STATUS [--reason R] [--item I]`                      | record a decision on a practice or a skill card, or on one item of it (the instruction a check is for) |
| `library.py sync [--no-fetch]`                                                    | bring the shared library into the local copy (`--no-fetch`: the plugin's own copy only) |
| `library.py share [ID...]`                                                        | what the local copy could give to the shared library; with ids, send those as one pull request |
| `library.py marketplaces [--team A,B]`                                            | the marketplaces added on the machine, the team's marked; `--team` saves the team's pick |
| `library.py marketplaces NAME... [--plugin P] [--fetch-to DIR]`                   | each plugin's skills, the file to read and the covering card; `--fetch-to` reads the marketplace's repository as it is now and plugins kept in their own repository |
| `security.py [--selected \| --project P] [--json] [--all-plugins]`                | security check of the user level, the picked projects (or every project, or one) and the installed plugins from other catalogs, worst first; `--all-plugins` also checks plugin versions an earlier run checked |
| `checks.py [--selected \| --project P] [--json]`                                  | for an advanced run: per place, the checks, the instruction files with the lines a program might check, and feedback memories |

## Status

- Built 2026-11-23 and 2026-11-24. The scripts are tested against real harnesses and scratch data.
- The first full run was on 2026-11-24 (see `log.md`). The library holds 21 practices and 2 bundles.
- 2026-11-26: published to the dev catalog; library sync built and tested against scratch config folders and a
  local git source (first copy, no change, local edit kept, shared update, new entry, unreachable source,
  sync off).
- 2026-11-26: plugin renamed `harness`; security check built; report rewritten for non-technical readers.
- 2026-12-09: project pick (step 0), library writes moved to the refresh, and the checklist panel. The new
  `inventory.py` and `security.py` options were tested against scratch copies of the state; the panel passes
  `claude plugin validate --strict` and 7 tests in `claude plugin test`.
- 2026-12-09: skill cards. `library.py` checks, lists and indexes them and records decisions on them, tested on a
  scratch library (a good card, a card with 6 faults, a private name on and off the `get:` line, a decision and
  the matrix). The library has no card yet.
- 2026-12-09: cards for the team's marketplaces. `library.py marketplaces` was tested against this machine's five
  marketplaces: the listing, the team pick saved into scratch configs (kept the file's own layout; an unknown name
  refused; cleared; empty and missing files), the installed and the fetched copies (the team catalog's five
  plugins in about a minute, 10 MB in all; a second fetch over the first), and a scratch library with test
  cards (a card behind its plugin's version, one skill on two cards, a bad version, a bad `get`, a gone skill, a
  gone plugin, a card naming the other catalog). No refresh has written a card yet: which skills get one is the
  refresh's judgment, not tested.
- 2026-12-10: the plugin list comes from the marketplace's repository as it is now, not from the user's copy.
  Tested on the two team catalogs (current), two public ones whose copies were behind (one had renamed its
  plugins since; both read from the fresh copy, skills found inside the catalog's own folders), and a catalog
  that can't be fetched (falls back to the user's copy, with git's reason).
- 2026-12-10: `/company-plugins`. `plugins.py` was tested on this machine and as a new colleague would run it
  (an empty `CLAUDE_CONFIG_DIR` and a scratch project, deleted afterwards). Cases tested:
  - the listing: the two team catalogs read as they are now; every plugin listed once, with its skills, agents and
    hook events read from its own repository (about a minute in all); installed plugins with an update notice
    when a newer version is out; the working copy noted;
  - catalogs: a stable catalog that can't be read (no dev build offered, the login steps printed), and the catalog
    declared for teammates by a project install;
  - installs: a stable plugin for the project and a dev-only plugin for the user alone in that project, a plugin
    already installed, a plugin whose other build is installed here (skipped), both builds asked for, a plugin
    not in the catalog (failed, with the steps by hand), a project install from the home folder (refused);
  - no `claude` command on PATH (the `/plugin` steps instead).

  The panel opened twice in VS Code and came back "closed" both times; no install has gone through the panel
  yet. Not tested yet: a colleague with no access to the repositories.
- 2026-12-12: guardrail coverage in `security.py`. Tested on a scratch config and five scratch projects with
  planted cases, all reported as expected: a guard script that is missing, one that isn't committed, a regex
  matcher that misses PowerShell, a user-level guard failing open, `.env` and key files found by name (an example
  file and a file three folders deep left out), a guard only in personal settings of a pushed repository,
  `disableAllHooks`, a plugin's hook counted for its project, Low without signs of secrets. Then read-only on this
  machine (3 picked projects, about 5 seconds): no secret guard at the user level; two projects with a shell guard
  for secrets but nothing on reading secret files; destructive-git guards only in personal settings for two pushed
  repositories; one hook left for Claude to open. No `guardrail-weak` finding: the guards here fail closed on both
  shells.
- 2026-12-14: the panel's buttons right under the list, its bold `note`, and answers sent from the report. The
  panel passes `claude plugin validate --strict` and 10 tests in `claude plugin test` (new: a short list in a tall
  dock draws no scroll part, a long list does, rows that wrap in a narrow dock count double, the note is kept and
  drawn bold). `report-answers.js` was tested in a browser on a sample report: controls on every row, the group
  button, the draft kept, Send with no `db` (the copy box opens with the answers as text) and with a stand-in `db`
  (saved as `answers/latest`; the last answers come back on reload). Not tried yet: a real report with the `db`
  capability declared, and the panel in a terminal docked beside a fullscreen transcript.
- 2026-12-14: where the panel can't show, the three skills ask with one numbered list in the chat, `[x]` for last
  time's pick, instead of the sectioned question dialog (the user found the sections confusing in VS Code). The
  maintainer's machine loads the plugin from the repository through `CLAUDE_CODE_PLUGIN_DIRS`, so the panel shows
  there too; the three skill junctions were removed. Not tried yet: a session started after that change.
- 2026-12-18: tests for the Python scripts (`tests/python/`, `unittest`): `library.py`, `inventory.py`,
  `changelog.py`, `security.py` (no planted value printed, in text and JSON), `plugins.py` (local catalogs and a
  stand-in `claude`, nothing installed) and the repository check. Every script runs in a temporary home folder
  with the network cut. They found seven problems (FUTURE_SUGGESTIONS.md item 22). The three that could print a
  secret value were fixed the same day: one mask in `inventory.py` (`SECRETISH`, `URL_USER`, `mask()`) now
  covers `pwd`, `pat` and `access-key`, `Authorization: Bearer|Basic|token <x>`, `--name <x>` and the login part
  of an address, and `security.py`'s `redact()` ends with it; `security.py` quotes an `http://` address by its
  host alone and reports a login in an MCP server's or HTTP hook's URL as a secret. Run read-only on the
  maintainer's machine, both scripts' output was unchanged. The other four were fixed too: `library.py check`
  compares a URL's host without its port; `plugins.py` fetches the README, agents and hooks of a plugin kept
  inside a catalog's repository; `inventory.py` prints its WARNING lines to stderr, so `--list --json` stays valid
  JSON; `changelog.py --mark` writes `state.json` with LF.
  `library.py`'s sharing check moved into `sharing_scanner()` so the repository check can use it; the move itself
  left its output unchanged.
- 2026-12-18: basic and advanced runs (FUTURE_SUGGESTIONS.md item 19). A `tier` field in the library:
  `library.py check` validates it and keeps a baseline practice from requiring an advanced one, and `INDEX.md`,
  `list`, `matrix`, `deps` and `bundle` mark the advanced practices. The report has two parts; `report-answers.js`
  gives part 2 its own "tick all" and each answer its tier, and its closing Tick all then takes part 1 only (tried
  in a browser with a test page). `/harness-sync-advanced` only starts harness-sync with `--advanced`. Not tried
  yet: a full run in either mode, and the new skill in the `/` menu after a plugin reload.
- 2026-12-18: the map of instructions and checks (FUTURE_SUGGESTIONS.md item 23): `checks.py`, `library.py decide
  --item` and `matrix` per item, the step 5 sweep and the part 2 map in `SKILL.md`. `tests/python/test_checks.py`
  covers every kind of check, whole-paragraph instructions with imports, the project pick, plugin hooks and
  disabled plugins, and that no planted value is printed. Run read-only on the maintainer's machine over the saved
  pick: 4 places, 56 instruction candidates, every hook and rule listed with its line. Not tried yet: a full
  advanced run with the map in a report.
- 2026-12-18: the security check of installed plugins (FUTURE_SUGGESTIONS.md item 12): `security.py` (the plugin
  part, `--all-plugins`), `inventory.py` (which plugins are on and which catalogs are skipped; `--record` saves
  the checked versions), `SKILL.md` steps 5, 7, 9, 11 and 12, and section 6 of `SECURITY_PATTERNS.md`.
  `tests/python/test_security.py` covers every component that runs, bundled code left unread, the skipped
  catalogs and turned-off plugins, project installs and the pick, once per version with `--record` and an
  update, and that no planted value is printed. Run read-only on the maintainer's machine: one plugin checked
  (one skill, nothing found), four skipped; three skipped company plugins scanned once for calibration gave five
  Medium network-call findings, one possible secret and nothing High. Not tried yet: a full run with plugin rows
  in a report.
- 2026-12-21: 22 more secret formats with a fixed prefix and the MCP02 check `mcp-all-tools` (FUTURE_SUGGESTIONS.md
  item 13, steps 1 and 2), in `security.py`, sections 2 to 4 of `SECURITY_PATTERNS.md`.
  `tests/python/test_security.py` plants one fake per format and checks that each is named and never printed, that
  look-alikes stay quiet, and the severity per MCP rule. Run read-only on the maintainer's machine: none of the new
  formats matched anything; the MCP02 check found three Low rules, for two read-only servers.
- 2026-12-21: three more MCP checks (FUTURE_SUGGESTIONS.md item 13): the SSE transport, a project server named like
  one of the user's own, and unpinned container images, in `security.py` and section 2 of `SECURITY_PATTERNS.md`, with
  tests in `tests/python/test_security.py`. Run read-only on the maintainer's machine: one Low finding, a user-scope
  server on the SSE transport.
- 2026-12-22: the checklist panel numbers every row and takes typed answers in a field, and in a terminal too
  narrow for it a row above the prompt offers it (open it, or answer in the chat). It passes
  `claude plugin validate --strict` and 22 tests in `claude plugin test` (new: the numbers and the field on both
  surfaces, each kind of typed answer, one it can't read, "ok", the line on clicks on the classic layout only, the
  waiting row offered and cleared, its two buttons, and no row while nothing waits or a survey holds the band). The
  row never showed in a real terminal: the call's wait ended at once there, and the tests had assumed it didn't.
- 2026-12-22: that row replaced by a pane the typed command opens (Terminal and VS Code, above); the tests now place
  panes by the rule a real terminal follows (24 tests). Tried live in real terminals (Claude Code 2.1.355), at 120
  columns on both layouts and at 90 on the fullscreen one: the line, then the list; ticks by typed numbers and by
  arrows and Enter; mouse clicks in fullscreen; "ok" and Esc at 120. Not tried again in VS Code.
- 2026-12-22: the report's sections start collapsed. `report-answers.js` now puts a group's "Tick all" under a
  heading that opens a section, not inside it. Tried in a browser on a sample page: all sections closed at first,
  a click opens and closes one, ticks and notes survive the closing, links to a row or a glossary term open the
  section around it, and Send stays visible. The first real report with it (an
  advanced run, 27 changes, the same day) was checked the same way at phone and desktop width; Send not yet.
- 2026-12-22: the start check for guard hooks (FUTURE_SUGGESTIONS.md item 18), in `security.py` and section 5 of
  `SECURITY_PATTERNS.md`, with tests in `tests/python/test_security.py`. Run read-only on the maintainer's machine:
  the findings for four projects and the user level stayed the same, with no gap in any of their 12 hooks; a sample
  guard on `python3` was reported, and `python3 --version` does fail there. Not tried on macOS or Linux.
- 2026-12-22: the later ideas of FUTURE_SUGGESTIONS.md item 19 sorted, against the docs at 2.1.355. New advanced
  practice `format-and-lint-after-edits`, which the map of instructions and checks also uses; a spending limit in
  `scheduled-headless-run-least-privilege`, tried in one small headless run (it stopped with exit code 1). The
  new practice's hook was tried in a throwaway project: Claude saw the reported line and fixed it, and a file type
  the hook doesn't handle was skipped. Not tried yet: an advanced run that proposes it.
- 2026-12-22: Send reaches the chat by itself (FUTURE_SUGGESTIONS.md item 20). `report-answers.js` was checked in a
  local browser with a stand-in for claude.ai: the comment sent, a second Send in the same thread, no session, the
  permission refused, no `comments`, and no `db`. Then once for real, on a private test page from a local VS Code
  session: the notice came within half a minute, and the ticks read back as set. Not tried yet: a real report, a
  terminal session, and a session that was resumed or idle for hours.
- 2026-12-22: the map of instructions and checks after its first full advanced run (FUTURE_SUGGESTIONS.md item 23).
  `checks.py` names the instruction files for Claude to read in full and says when a hook's program isn't on this
  computer, with tests in `tests/python/test_checks.py`. Run read-only on the maintainer's machine over the same 4
  places: 6 files named, the 12 hooks listed as before, no gap in any. Not tried yet: an advanced run that starts
  from the full files, and the map's proposals applied.
- 2026-12-25: changes that belong together, the look at projects that weren't picked, shared projects that rely on
  personal parts, and personal changes a project was never compared with. `tests/python/test_inventory.py` covers the
  new parts of `inventory.py`. `report-answers.js` was tried in a browser on a sample page, wide and at phone width:
  pairs both ways, a chain of three, a shared-skill row, a wrong number, both buttons, and Send with a stand-in `db`.
  The text was rehearsed twice by a fresh agent on made-up projects with a simulated user (the Markdown report, steps
  2 to 11): it stopped a personal rule that two unpicked projects contradict, asked about two half-picked pairs, and
  listed them in the next run. What it found unclear was corrected; the last corrections (one row for halves that do
  nothing alone, `--half-keep`) were not rehearsed again. Not tried yet: a real run.
- Not verified yet: a run from the installed plugin, where `${CLAUDE_SKILL_DIR}` points at the plugin copy; a
  full run with the new report layout; the panel's Cancel button; a full run of either skill with the pick.
- 2026-12-23: additions go to the shared library as a pull request (`library.py share`, step 7 of the refresh), and the
  sync tells a re-check from an edit. `tests/python/test_library_share.py` runs both against a local git repository:
  the list, the branch's content, the page to open, a refused push, private text, a missing requirement, and the sync
  after an approval. In Azure DevOps, with a test entry: the branch was sent, the page filled in the title and the
  text from the commit, pressing Create there added the maintainer from the rule, and the pull request was closed
  without merging. Not tried yet: a pull request from a colleague outside the project team (and the email to the
  maintainer), and the step in a real refresh.
- 2026-12-25: staging the changed files (end of step 9). It came out of a real advanced run on two projects, where ten
  files of one project were staged this way. The git commands were tried in a scratch repository: a changed, a deleted
  and a new file (a space and an accent in its path) went in, other changes stayed out, and an ignored file was
  refused. Not tried yet: a run that follows the written step from its start.
