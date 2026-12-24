# Harness Toolkit: future suggestions

As of 2026-11-25. Ideas and open decisions kept out of the current skill, whose scope stays "improve the user's
existing harnesses as they are" (see [CURRENT_SKILL.md](CURRENT_SKILL.md)). Nothing here is planned until it is
decided.

The plugin was called `harness`, and its skills `harness-sync`, `harness-sync-advanced`, `harness-library-refresh` and
`company-plugins`, until 2026-12-24; the items keep the names of their time ([Names](CURRENT_SKILL.md#names)).

| #  | Suggestion                                                  | Status                                         |
|----|-------------------------------------------------------------|------------------------------------------------|
| 1  | Ask users about their biggest pain with Claude Code setups  | not now: outside the scope                     |
| 2  | Deeper use of Claude Code's built-in check commands         | idea                                           |
| 3  | Review the community `harness-doctor` skill                 | idea: only the practice, kept 2026-12-18       |
| 4  | Where the shared library lives                              | settled: download and pull requests built      |
| 5  | Package both skills as a plugin in the team marketplace     | in the dev catalog 2026-11-26; stable later    |
| 6  | Keep the plugin current with new Claude Code releases       | decided: one scheduled cloud run, later        |
| 8  | How library additions are contributed and reviewed          | built 2026-12-23: pull request, one approver   |
| 9  | Bundles, or linked practices only                           | open                                           |
| 10 | Confirm before adjusting, then update the plugin repo       | built 2026-11-24 and 2026-12-23                |
| 11 | Library flow, branch rules and releases                     | built, without the pipeline; releases decided  |
| 12 | Security check of skills inside installed plugins           | built 2026-12-18                               |
| 13 | More secret formats and MCP checks                          | built 2026-12-21; the rest only on need        |
| 14 | The checklist panel: open questions                         | any terminal width built 2026-12-22; more open |
| 15 | A docs-only refresh                                         | idea                                           |
| 16 | Skill cards from marketplaces: open points                  | idea; the install line built 2026-12-22        |
| 18 | Guardrail coverage: next steps                              | decided 2026-12-22: start check built          |
| 19 | Advanced practices: a tier, not a second skill              | built 2026-12-18; one idea left (skill evals)  |
| 20 | Report answers that reach the chat by themselves            | built 2026-12-22                               |
| 21 | Secrets in one protected place: a notice in every report    | built 2026-12-14; practice extended 2026-12-22 |
| 22 | Checks for this repository's own rules                      | built 2026-12-18; last points settled 12-22    |
| 23 | Instructions and the checks behind them                     | built 2026-12-18; last points settled 12-22    |
| 24 | Library sync for users outside the team                     | solved: the public copy syncs from GitHub      |
| 25 | Library additions from people on GitHub                     | idea, kept 2026-12-24                          |

## 1. Ask users about their biggest pain

This was the first question in the feedback document "Harness Sync: idea for feedback": "Would you use it? What
is your biggest pain with Claude Code setups today?" It was removed on 2026-11-24. Anyone who runs the skill
already wants it, and the skill only improves existing harnesses.

What the question was for: finding setup problems the skill doesn't cover, such as permission prompts or the
context cost of skills and MCP servers, so the scope or the library could grow to meet them.

Possible forms later:

- one question in team feedback, asked before showing the tool, so its answers aren't shaped by it;
- an optional line at the end of a run ("anything about your setup that still bothers you?") whose answers
  become library candidates.

Open: whether to widen the scope at all.

## 2. Built-in check commands

The commands from the list shared on 2026-11-24, checked against the changelog and the docs:

| Command                                         | Since      | Checks                                                     | Covers                    | Changes files? |
|-------------------------------------------------|------------|------------------------------------------------------------|---------------------------|----------------|
| `/doctor prompt-audit` (`/checkup prompt-audit`) | 2.1.283   | CLAUDE.md, CLAUDE.local.md, AGENTS.md, rules, skills, commands, subagents and output styles: instructions written for older models, references to files or commands that don't exist, files that contradict each other | user level and the current project; a path narrows it | proposes edits, applies only when asked |
| `/skill-doctor`                                 | 2.1.261 in the changelog (the docs say 2.1.252) | each skill's context cost and how often it is used; never-invoked skills; plugins not used recently | the skills loaded in the session | report only |
| `/doctor` (`/checkup`)                          | long-standing | installation and setup health; since 2.1.206 it also proposes trimming checked-in CLAUDE.md content Claude could derive from the code | the machine and the current project | proposes |

A fourth entry in that list, the community `harness-doctor` skill, is item 3.

Today the skill doesn't use these commands. It only leaves stale code paths and contradictions inside one project
to prompt-audit.

Ideas:

- **A "Run these yourself" list at the end of each run.** Built on 2026-11-24 and taken out the same day, to keep
  the skill to its scope for now. The report would end with the commands below; Claude doesn't start them, the
  user types them in a session opened in the named folder, and only commands the installed version has are
  listed:
    - `/doctor prompt-audit` (2.1.283+) in each project with new or changed instruction files, ideally before the
      next harness-sync run;
    - `/skill-doctor` (2.1.261+) in a project with many skills, so unused ones can be switched off
      (`skillOverrides`) or removed;
    - `/doctor` once per machine after Claude Code updates or setup changes;
    - `/init` in a project the inventory lists as having no harness, if the user works there.
- **Run them headless per project** and feed the results into the proposal table, for example proposing
  `skillOverrides` `off` for skills a project never uses. Per the docs, `claude -p "/skill-doctor"` prints a text
  report, and bundled aliases such as `/checkup` work in `-p` mode since 2.1.233. Costs one extra Claude session
  per project; prompt-audit's proposed edits need approval, which `-p` can't show. Untested.
- **Read a prompt-audit report the user saved**, so the skill doesn't re-check the same things.
- **Let Claude start them itself.** The docs don't say whether Claude can invoke `/doctor`; today only the user
  types it.

Sources: [audit your instruction files](https://code.claude.com/docs/en/memory#audit-your-instruction-files),
[skills](https://code.claude.com/docs/en/skills) ("Check your setup with /doctor", "Find unused skills"),
[changelog](https://code.claude.com/docs/en/changelog).

## 3. Community `harness-doctor` skill

`jubscodes/harness-doctor` on GitHub, as of 2026-11-24: MIT license, 8 stars, 4 commits. Installed as a skill
folder (`git clone` into `~/.claude/skills/` or `npx skills add`). It audits one repo per run: the CLAUDE.md
contract, skill descriptions, guides and feedback sensors (tests, linters, CI), PreToolUse hooks and memory. It
outputs a scorecard with prioritised fixes and offers to apply the easy ones. Its `scripts/` folder was not
reviewed.

Recommendation: don't make it a dependency. It overlaps the built-in commands, its scripts are unreviewed, and
sharing Harness Sync would pass that risk to colleagues.

Worth taking: a library practice on **feedback sensors**, meaning the harness tells Claude which checks it can
run itself (tests, linters, type checks, CI). Write it only after reading the repo's reference files.

Decided (the user, 2026-12-18): keep only that practice, as an idea; the skill itself is neither used nor reviewed
further. The map of instructions and checks (item 23) already pairs rules with the checks behind them and proposes
missing checks; the practice would add what the map doesn't: telling Claude which of the project's own tests and
linters it can run.

## 4. Where the shared library lives

Decided on 2026-11-24: in the plugin's own repository, in `library/`. Settled by item 11 (2026-11-25) and by the
change of 2026-12-09 that left writing the library to `harness-library-refresh` alone.

- **Built (2026-11-26):** every run fetches `library/` from `main` into the user's local copy (`library.py sync`,
  with the address in `library-source.json`) and keeps the user's own edits; the copy inside the installed plugin
  is only a fallback. A library change reaches users once it is on `main`, without a plugin release.
- **Built (2026-12-23):** a refresh's additions go back as a pull request into `main` that the maintainer approves
  (item 8).
- On the maintainer's machine `library_dir` points to `library/` in this repository and `library_sync` is `false`,
  so a sync never writes into the working copy.

## 5. Plugin in the team marketplace

Prepared on 2026-11-24 in a local git repository, in the layout the team's plugins already use: each plugin in its
own `plugin.<name>` repository, listed by git URL in the marketplace repository's `marketplace.json` (today
`marketplace.team`). It holds `.claude-plugin/plugin.json`, `skills/`, `library/`, `docs/`, `README.md`, and
`.claude/CLAUDE.md` for working on the repository. Until it is published, the personal skills in `~/.claude/skills`
are directory junctions to `skills/` there.

Published to the dev channel on 2026-11-26: the local repository was pushed to `main` and `develop`, and the dev
catalog (`marketplace.team-dev`, `team-marketplace-dev`) lists it as a `url` source at `ref: develop`. Its README
explains the install. Colleagues get a local library copy that every run syncs from `main` (item 11). The
maintainer's machine doesn't install the plugin: since 2026-12-14 it loads the repository folder through
`CLAUDE_CODE_PLUGIN_DIRS` (before, the skills were directory junctions).

For the stable catalog later: add its entry to `marketplace.json` in `marketplace.team` as a `url` source at
`ref: main`, like the other plugins, then release by raising `version` on `main`.

Installed as a plugin, `${CLAUDE_SKILL_DIR}` points at the plugin copy, the data stays in `~/.claude/harness-sync/`,
and the commands become `/harness:harness-sync` (the plugin was renamed `harness` on 2026-11-26, so its main
skill doesn't read `harness-sync:harness-sync`). Claude Code doesn't load a CLAUDE.md shipped in a plugin,
and rules aren't a plugin component, so harness content stays in `~/.claude` and the projects.

## 6. Keeping the plugin current with new Claude Code releases

Decided on 2026-11-24, for later: one scheduled cloud run (`/schedule`) checks the newest Claude Code docs and
changelog and updates the plugin in the marketplace repo: its library entries, and the skills where the docs
change how they should work. It runs `/harness-library-refresh` and needs items 4 and 5.

Not chosen: a local Windows Task Scheduler job on each user's machine.

Open: whether the run opens a pull request or commits directly (see item 8). Decided on 2026-11-25 for its library
changes (item 11): a `library/*` branch that the pipeline merges, as for a user's run. Still open for its skill
changes, which need a release.

## 8. How library additions are contributed and reviewed

Moved here on 2026-11-24 from the feedback document's questions: "Would you add practices to a shared library,
and how should additions be reviewed: pull requests, one owner, something else?"

Open until the library is in the marketplace repo (item 4). With item 10, additions arrive automatically from
every user's runs, so the review step is what decides what reaches everyone.

Decided on 2026-11-25 (item 11): no review step. Every run's additions merge automatically once the pipeline's
checks pass (`library.py check` and a scan for client and person names).

**Changed and built on 2026-12-23** (the user's decision): pull requests with one approver. After a refresh the user
ticks what to send, `library.py share` pushes one branch, the user opens its pull request into `main` from a link, and
a rule on `main` adds the maintainer as reviewer ("Back to the shared copy" in [CURRENT_SKILL.md](CURRENT_SKILL.md)).
Into `main` and not `develop`, because every run reads the library from `main`: an approved practice needs no release.

Open:

- **Enforcing the approval.** The rule on `main` that adds the maintainer is optional: a project team member can still
  push there, or complete a pull request without the maintainer's approval (colleagues outside the team can do
  neither). Making it required would close both, but may also refuse the maintainer's own direct pushes to `main`,
  releases included: Microsoft's docs don't say whether a required rule limited to a folder does.
- Two colleagues who change the same practice: the second pull request conflicts, and the maintainer merges by hand.

## 9. Bundles, or linked practices only

Moved here on 2026-11-24 from the feedback document's questions: "Are bundles useful, or would linked practices
be enough?"

Today the library has both: `requires` links between practices, and bundles as named sets that are complete
under those links. Revisit once real runs have produced bundles.

## 10. Confirm before adjusting, then update the plugin repo

Proposed on 2026-11-24. The confirm part was built into the skill the same day; the repository update went to
item 11 and, since 2026-12-09, belongs to `harness-library-refresh`.

- **Built (2026-11-24):** the report is the proposal, and no harness file changes before the user has checked it.
  The skill asks "Is there anything you want adjusted before I start?" until the answer is no, then "Are you sure
  you want to start the adjustments?" (see "How a run works" in [CURRENT_SKILL.md](CURRENT_SKILL.md)).
- **Changed on 2026-12-09:** harness-sync no longer writes the library. It notes practices worth sharing in
  `library-candidates.md`, once after the analysis and again for the user's own changes that differ from the
  report, and `harness-library-refresh` writes the entries, only from the projects the user allows.
- **Built (2026-12-23):** a refresh sends its library changes back to the plugin repository, after its report and
  only what the user ticks, as a pull request (item 8).

## 12. Security check of skills inside installed plugins

Raised on 2026-11-26. The security check (see [CURRENT_SKILL.md](CURRENT_SKILL.md)) covers personal and project
skills but not the skills, hooks and MCP servers that installed plugins bring; it only lists marketplaces not
from Anthropic. Plugins run code on the user's machine, so a bad or compromised plugin is a supply-chain risk
(OWASP Supply Chain; ASI04 Agentic Supply Chain Vulnerabilities).

Ideas: run the same checks over `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/` (hooks in
`plugin.json`, `.mcp.json`, skills' `allowed-tools` and scripts), reported per plugin and separately from the
user's own files, since the user can't edit a plugin, only remove or report it.

Decided (the user, 2026-12-18) and built the same day ("Security check" in [CURRENT_SKILL.md](CURRENT_SKILL.md),
section 6 of [SECURITY_PATTERNS.md](SECURITY_PATTERNS.md)):

- **Skipped:** plugins from the company's own marketplaces (`team_marketplaces` in `config.json`, which
  `harness-library-refresh` saves) and from Anthropic's (the marketplaces `security.py` already treats as
  Anthropic's: source repository under `anthropics/`). The guard check still counts their hooks as guards; they
  are only not checked for harm.
- **Once per version:** `installed_plugins.json` gives each plugin's version. The check remembers the versions it
  has seen and checks only new plugins and new versions.
- **Only plugins that are on,** for the user level and the picked projects (`enabledPlugins`, as `checks.py`
  reads it). An installed plugin that is off doesn't run.
- **Only what runs:** the plugin's hooks, its MCP servers (the command it starts or the URL it calls), its
  skills' `allowed-tools`, and the scripts those name. Bundled code (`node_modules`, `dist`, minified files) is
  not read; one line counts it.
- **Harm only, from a fixed list:** sends data to an outside host; downloads and runs code (`| sh`, `iex`, an
  unpinned `npx` package); reads secrets (`.env`, credential files, the whole environment); pre-approves broad
  tools (any shell command without asking); turns off guards (`disableAllHooks`, bypass mode); starts an MCP
  server at an unknown remote host. Nothing about style or quality.
- **One line per plugin in the report** (name, marketplace, version, what it brings, "nothing found" or the
  count), details folded. High and Critical findings get a row with a tick box in the Security section; Medium
  and Low stay in the plugin's folded line, in part 2 (Advanced).
- **"Keep it" is remembered per plugin and version.** Built through the versions `inventory.py --record` saves
  at the end of a run, not as a separate decision: a plugin version shown in a report isn't shown again until
  a new version is installed, as an unticked row isn't proposed again. A run stopped before the adjustments
  saves nothing, so its plugins come back.
- **Only the user's real options:** turn the plugin off, uninstall it, or tell its author; never "edit the
  plugin".

On this machine on 2026-12-18 that leaves one of the five installed plugins to check (typesafe).

## 13. More secret formats and MCP checks

Raised on 2026-11-26. [SECURITY_PATTERNS.md](SECURITY_PATTERNS.md) lists the secret formats and checks to add to
`security.py`, for example SQL scripts
that set passwords, Azure Pipelines variables and Kubernetes Secret manifests. Done the same day:
- the five gaps found while writing it (names like `DB_PASSWORD=` in plain text files, connection URLs with an
  empty user name, PGP key blocks, Slack app tokens, passwords in SQL Server connection strings);
- 18 more formats: Google Cloud keys and tokens, Maven, WildFly, NuGet, npm, Docker, JFrog,
  Oracle, JDBC, Authorization headers;
- credential files found by name.

Decided (the user, 2026-12-21), in this order:
1. **The MCP02 check**, the one OWASP MCP Top 10 risk a configuration file can show: an allow rule for every
   tool of an MCP server (`mcp__server`, `mcp__server__*`) or of every server (`mcp__*`). Medium for every
   server or a server whose name says it changes things, otherwise Low.
2. **The 22 formats with a fixed prefix** from the list, since false alarms are rare for them.
3. **Context and confirm formats** only when a run shows a need for one.
4. **No whole rule set from an open-source scanner** for now: the formats are added one by one, each with a
   test and a false-alarm run.

Steps 1 and 2 were built on 2026-12-21 (tests in `tests/python/test_security.py`); a read-only run on the
maintainer's machine gave no false alarms from the new formats and three Low MCP02 findings. The list to add now
holds 18 context and confirm formats.

Later that day the user compared the check with a list of MCP advice and decided (2026-12-21) on three more checks,
built the same day: servers on the deprecated SSE transport, a server in a project's `.mcp.json` named like one of
the user's own (local scope wins, then project, then user), and container images without a tag. One read-only run
found one Low finding, a user-scope server on SSE.
- **For later, as an information line:** the organisation's MCP controls. The docs name `managed-mcp.json` (on
  Windows in `C:\Program Files\ClaudeCode\`), the managed setting `managedMcpServers` (since 2.1.259), and
  `allowedMcpServers` / `deniedMcpServers` with `allowManagedMcpServersOnly`. An entry matched by `serverName` only
  is no security control, the docs say, since the name is the user's own label.
- **Out of scope:** runs without a person. In `claude -p`, the Agent SDK and some cloud sessions, `.mcp.json`
  servers connect without asking, even in a folder never trusted; `--bare` or `--strict-mcp-config` keep them out,
  and `mcp_server_errors` in the stream-json `system/init` event lists only `--mcp-config` entries that failed
  validation. Pipeline files are project code, which the skill doesn't review; the user's own scheduled `claude -p`
  jobs could be looked at some day.

## 14. The checklist panel: open questions

Raised on 2026-12-09, when the project pick and its panel were built (see "The project pick" in
[CURRENT_SKILL.md](CURRENT_SKILL.md)).

- **The maintainer machine** (settled 2026-12-14). The junctions are gone: `CLAUDE_CODE_PLUGIN_DIRS` in
  `~/.claude/settings.json` loads the repository folder as the plugin, skills and panel together.
- **Narrow terminals** (built 2026-12-22). A panel that opens without being asked is placed only in a terminal of
  144 columns or more. Decided on 2026-12-21 not to build a row above the prompt for it, since the list in the chat
  worked; built the next day all the same, when the user found that the CLI only ever showed the list in the chat
  and asked for one way to answer in the CLI and VS Code. The row never showed in a real terminal, so the typed
  command now opens the panel itself, at any width; the panel takes typed row numbers as well as presses.
- **Remembering the library answer** (decided 2026-12-21: a new yes each time). The refresh's question keeps
  starting with nothing ticked, rather than with the sources allowed last time, as harness-sync's pick does. A
  shared practice reaches the library on `main`, and from there the public copy of the repository: each share
  gets a fresh look.
- **Declined practices** (idea, kept 2026-12-21). A source the user doesn't allow in the refresh has its notes
  removed; a later harness-sync run notes them again only when their files change. Open: whether "never share this
  project" should be a saved setting instead. Revisit when the refresh is no longer experimental, or when the same
  project is left unticked run after run.

## 15. A docs-only refresh

Raised on 2026-12-09. The refresh now stops when harness-sync has never run on the machine (the user's decision),
so a scheduled cloud routine (item 6), which has no `~/.claude/harness-sync/`, would stop too. A `--docs-only`
option that skips step 0 and step 4 (the practices harness-sync noted) and only re-verifies the library against
the docs would let such a routine run. Open: whether the routine is still wanted.

## 16. Skill cards from marketplaces: open points

Raised on 2026-12-09, when the refresh started carding the skills of the team's marketplaces (see "The library"
in [CURRENT_SKILL.md](CURRENT_SKILL.md)).

- **Sources git can't fetch.** `library.py marketplaces` reads a plugin from the marketplace's copy, a git, GitHub
  or git-subdir source, or the installed copy. An `npm` or `pip` source that isn't installed is reported as not
  read. A pinned `sha` isn't checked out either: the fetch reads the tip of the source's `ref`. A marketplace
  added from a folder or from a URL to a `marketplace.json` file isn't a git repository: its plugin list comes
  from the user's copy, which may be behind.
- **Cards reaching the shared library.** The refresh writes cards into the user's library folder. On the
  maintainer's machine that is this repository's `library/`, so they are shared once committed to `main`; a
  colleague's refresh keeps them in the local copy until item 11's flow pushes additions back.
- **Public marketplaces.** Any marketplace other than Anthropic's own can be ticked as the team's, including a
  public one. Open: whether cards should be limited to marketplaces whose source is on the team's own git host.
- **Cards for skills the user can't install** (built 2026-12-22). harness-sync shows no row for a card whose
  marketplace isn't added on the machine, only a line at the report's end. That line now names the marketplace and
  says how to add it: ask the team for its address (it is internal, so it can't come from the card), then
  `/plugin marketplace add <address>`.

## 18. Guardrail coverage: next steps

Raised on 2026-12-12, with the guardrail coverage check (`security.py`, SECURITY_PATTERNS.md section 5). Decided on
2026-12-22:

- **Commit scanning: no warning.** Neither OWASP cheat sheet asks for a secret scan before commits, and a git hook
  lives outside the Claude harness. The library offers it as a practice, `scan-staged-files-before-commit-hook`, and
  an advanced run proposes that practice where an instruction asks for it and nothing checks it.
- **What a guard blocks: not tested.** The check stays shallow: it judges guard hooks by their names and wiring, and
  Claude opens the ones it can't place. It doesn't read a guard's patterns or run its tests.
- **Whether a guard can start: built.** A guard whose program isn't on this computer looks present and never runs.
  `guardrail-weak` now looks the program up, without running it, and on Windows also names a `python` or `python3`
  that may be only a shortcut to the Microsoft Store.
- **The library: built.** `deny-secret-file-reads` (section 19) covers secret files, next to
  `block-credential-printing-hook` for shell commands. The docs back it only partly for `cat`: in Bash, the rules
  cover the file commands Claude Code recognises, and other commands can still read a denied file.

## 19. Advanced practices: a tier, not a second skill

Raised and decided on 2026-12-12, after a study of harness-engineering sources (OpenAI's harness engineering post,
Böckeler on martinfowler.com, Anthropic's articles on long-running agents and harness design, OWASP's agentic
guidance). Built on 2026-12-18, at the user's request: "not everybody needs everything".

- **Decision.** Practices for advanced harness techniques go into the same library and the same `harness-sync` run,
  not into a separate `harness-sync-advanced` skill. A second skill would copy most of the flow (project pick,
  inventory, report, confirm, apply, record, harvest), compete with `harness-sync` for the same requests, and share
  its `state.json` and `decisions.jsonl`. `applies-when` already keeps a practice quiet until a harness shows its
  signal.
- **Built.**
  - A `tier` field in the entry format (`baseline`, the default, or `advanced`; Tiers in `LIBRARY.md`), checked
    by `library.py check`, which also keeps a baseline practice from requiring an advanced one, and marked in
    `INDEX.md`, `list`, `matrix`, `deps` and `bundle`. `level` can't carry it, because it says where a practice
    belongs.
  - An `--advanced` flag for `harness-sync`, and a report in two parts. Part 1, "For everyone", holds the
    notice on secrets, security and every change except advanced practices. Part 2, "Advanced", is one line in a
    basic run (how many fit, and the command that shows them) and the advanced rows in an advanced run, with
    their own "tick all"; the closing Tick all then takes part 1 only, so a press of it doesn't take on part 2.
    A basic run reads no advanced entry in full. An advanced row left unticked gets no decision, so the next
    advanced run offers it again. `harness-library-refresh` re-verifies advanced entries like every entry and
    takes a note's tier when it writes one.
  - `/harness-sync-advanced`, a skill of a few lines with `disable-model-invocation: true` that starts
    harness-sync with `--advanced`. The decision above stands for a second procedure; the user asked for the
    advanced run to show in the `/` menu, where a flag can't be seen. This skill copies none of the flow,
    competes for no request (Claude can't start it; the docs keep such a skill in the menu) and shares the data
    because it is the same run.
  - Checked: an older `library.py` (0.4.1) checks, lists, indexes and syncs a library with `tier` without a
    problem; an older skill proposes the advanced practices in every run, as before.
- **Scope.** Harness files only. Platform work the same sources describe stays out: CI security gates, telemetry
  collectors and dashboards, sandbox VMs, agent identities, regulation. Only that would justify a separate skill,
  with its own inputs (CI configuration, infrastructure) and audience (a platform team).
- **First entries** (drafted 2026-12-12, verified against 2.1.346): `turn-repeated-corrections-into-checks`
  (advanced: the steering loop), `claude-md-as-a-map` (advanced: a short CLAUDE.md that points to rules, skills and
  docs) and `deny-secret-file-reads` (baseline: the library form of section 18's `guardrail-missing` fix). The
  first two carry `tier: advanced` since 2026-12-18, with `updated` unchanged: the tier changes where a practice
  is proposed, not what it recommends.
- **Later ideas, sorted on 2026-12-22** against the docs at 2.1.355:
  - Added: `format-and-lint-after-edits` (advanced), and a spending limit (`--max-budget-usd`) in
    `scheduled-headless-run-least-privilege`, which already had the limit on turns.
  - Still an idea: eval suites for shared skills. `claude plugin eval` runs them, and every run counts against the
    user's plan. Try it on this plugin first, then decide whether it makes a practice.
  - Dropped: a progress file and feature list for long work (the docs point to resuming a session, checkpoints and
    `/goal` instead); an evaluator with a written rubric (`/goal` does it, and `read-only-verifier-agent` covers a
    finished diff); telemetry export (prompts and tool content are left out by default, and it is platform work,
    outside the scope above).

## 20. Report answers that reach the chat by themselves

Since 2026-12-14 the report's Send saves the user's ticks and notes in the page's own data, and the user typed "sent"
in the chat so the skill read them. The user asked for Send to go back to the session's chat directly. That wasn't
possible then: a page couldn't start a turn in a local Claude Code session.

Built on 2026-12-22. Claude Code now watches the artifacts a session made and wakes it, a local one too, when a comment
is sent to Claude, and a page may send such a comment itself (its `comments` capability). Send saves the answers as
before, then sends one short comment without the answers in it: people who may read a page's comments may not read its
data. The session reads the answers and goes on with step 8.

- **Approval stays in the chat.** The page's code writes the comment, so it only delivers: the skill sums up and asks
  before it changes anything.
- **When it can't reach the session** (closed, idle for hours, the permission refused, no `comments` in this client),
  the page asks for "sent" in the chat, as before.
- **Not chosen.** Polling the page's data from the session (a loop would spend turns on nothing), and the answers as
  the comment's text (no tick per row, and visible to everyone who can read the comments).

## 21. Secrets in one protected place: a notice in every report

Raised by the user on 2026-12-14, during a review run, and decided the same day.

- **Built: a notice on secrets in every report** (SKILL.md and CURRENT_SKILL.md, step 7). Plain advice in a red
  frame, between the summary and the security section, shown also when the run found nothing about secrets, with no
  row number and no tick box. It says: one protected place per project for tokens, user names and passwords; an env
  file that git ignores and Claude is set up not to read, or a secret store service; environment variables set by
  hand are harder to manage; a secret that sits elsewhere is moved, and the code that reads it is changed. One line
  per place says how it appears to handle this, judged from the harness alone.
- **Decided: findings stay findings.** What the harness shows about secrets (a missing guard, a secret in a harness
  file, a credential file found by its name) stays a row in its usual section, as before. The notice names those
  rows and adds none.
- **Not chosen: reading project files.** A names-only pass over a project's tracked files (key names that look like
  secrets; values only measured and compared) was tried by hand in that run and dropped the same day: the skill
  reads harnesses only, and the project pick promises no more. It was noisy too: 214 literal-looking matches in one
  project held 2 real findings.
- **Not chosen: a row per secret that advises a code change.** The advice to move a secret and change the code that
  reads it is part of the notice's general text.
- **Decided on 2026-12-22**, closing the three points left open:
  - The notice's text stays in SKILL.md, not in a file of its own: two reports eight days apart gave the same advice
    in nearly the same words.
  - A missing Read deny rule is reported without an env file in sight: `guardrail-missing` already does it, at Low,
    and a test covers it.
  - No entry of its own for "one protected place for a project's secrets". The library had most of it
    (`deny-secret-file-reads`, `never-print-credentials`, `block-credential-printing-hook`), so
    `deny-secret-file-reads` got the two missing pieces: loading the env file inside the one command that needs it,
    and a committed example file with the names. Tried on 2.1.355 with a made-up value: with the rule on, the Read
    tool and `cat` were refused and the command still got the value.
  - Left out of the entry: `CLAUDE_ENV_FILE`, which gives a secret to every shell command of a session, and `${VAR}`
    in MCP config, which is filled from the process environment and not from a project's `.env`
    (`mcp-credentials-from-environment` covers those tokens).

## 22. Checks for this repository's own rules

Raised on 2026-12-18, from Böckeler's guides and sensors (martinfowler.com): a rule that nothing checks gets
broken. Built the same day, as the first piece of that work.

- **Built.**
  - Tests for the Python scripts in `tests/python/` (`unittest`, standard library only). Every script runs in a
    temporary home folder, with the network cut, and each test class fails when the real `~/.claude/harness-sync/`
    changed.
  - `.claude/hooks/repo_check.py`, run by a Stop hook in the repository's `.claude/settings.json`. It checks the rules
    of `.claude/CLAUDE.md` that a program can test, against the files changed since the last commit: docs kept in
    step with `skills/` and `hooks/`, generic skill text (with `library.py`'s own sharing check, lifted out of
    `check` into `sharing_scanner`), the library checked and indexed, no personal data, LF and UTF-8, the version
    and the manifest fields, the branch. It hands the turn back once per new set of findings and never blocks a
    commit. It runs by hand too.
  - An `ask` rule for `Edit(/.claude-plugin/plugin.json)`: the docs say auto mode still shows prompts from ask
    rules, so a version change needs the user's click.
  - `.gitignore` lines for the personal file names (`config.json`, `state.json`, `decisions.jsonl`, `log.md`, ...).
- **Not chosen.** A git pre-commit hook: it needs `core.hooksPath` set in each clone, VS Code's commit box hides its
  output unless it fails, and warning with a way out needs a commit-msg hook as well. A script run only by hand: a
  rule with nothing that runs it.
- **Not checked, on purpose.** "An idea not built yet goes to FUTURE_SUGGESTIONS.md" and "update the feedback
  document" need judgment (the second rule was removed on 2026-12-23). "Don't also install the plugin on this
  machine" is about the machine, not the repository.
- **Found by the new tests, fixed the same day.** Three places where a value could be printed, against the
  scripts' first promise. Their tests now run.
  - `inventory.py`'s mask needed `=` or `:` right after the word, so the token in `Authorization: Bearer <token>`
    (a hook command, for example) was printed in full. It now also takes `Authorization: Basic|token <x>`, a bare
    `Bearer <x>`, `--name <x>` and `"name": "<x>"`.
  - `security.py` quoted an `http://` address up to the first `/` or `:`, so a login in it
    (`http://<token>@host/...`) was printed, and it wasn't reported as a secret either. It now quotes the host
    alone (an IPv6 `[::1]` counts as this machine, which it didn't before), and a login in an MCP server's or HTTP
    hook's URL is reported as "a secret in its URL". Every quoted address hides its login part (`https://***@host`),
    in `inventory.py` too.
  - `security.py`'s `redact()` masked names through `inventory.SECRETISH`, which lacked `pwd`, `pat` and
    `access-key`, names the scan itself treats as secret. The mask now has them (`pat` only as a word of its own,
    so `path` and `compat` stay readable), and `redact()` ends with `inventory.mask()`.
  - Not chosen: a new known format "token in the user part of an address" for every file. Git addresses often
    carry a plain organisation or user name before the `@`, so it would need the false-alarm review that
    SECURITY_PATTERNS.md asks of a new format. The check covers MCP and HTTP hook addresses only, where a user
    part is a login.
- **Found by the new tests, also fixed the same day.** Their tests now run.
  - `library.py check` took a URL's host with its port, so `.internal`, `.local`, `.corp`, `.lan` and
    `private_hosts` hosts with a port passed. The host is now compared without its port and named without its
    user part (where a token may sit); the message still shows the port.
  - `plugins.py` read a plugin kept inside a catalog's repository from the catalog's sparse clone
    (`.claude-plugin/`, `skills/`, `commands/` only), so its README, agents and hooks were listed as empty. The same
    detail files as for a plugin in its own repository are now added to the catalog's clone first, one git call per
    catalog before the details are read side by side (two threads must not change one checkout). The user's own
    catalog copy, used when the catalog can't be read, is complete and left alone.
  - `inventory.py`: with a `config.json` or `state.json` that isn't valid JSON, `--list --json` printed a WARNING
    line before the JSON, so the output couldn't be parsed. The three WARNING lines now go to stderr; the Bash and
    PowerShell tools still show them.
  - `changelog.py --mark` wrote `state.json` with CRLF line endings on Windows; it now writes LF, as `inventory.py`
    does.
- **Found by the new tests, fixed on 2026-12-22.** Both have a test.
  - With a broken `state.json`, `--selected` said "no saved pick" in `inventory.py`, `checks.py` and `security.py`. It
    now names the broken file (`no_pick_error` in `inventory.py`, used by all three).
  - `plugins.py`'s home-folder check compared paths as written, so a home folder spelled by its short (8.3) name or
    through a link was missed, and a project install could have gone into the user settings. Both paths are now
    resolved first.
- **Decided on 2026-12-22**, closing the open points:
  - Both parts work live. The Stop hook handed a session its finding (a skill script changed, CURRENT_SKILL.md
    hadn't). In a throwaway project in auto mode, the version edit went through without the ask rule and was stopped
    with it.
  - No Azure DevOps pipeline yet: one person commits here, and the tests run before each commit. It is worth adding
    when a second person pushes. The tests also pass on Linux (Ubuntu 24.04 in WSL, Python 3.12, the Windows-only
    ones skipped). They have never run on macOS.

## 23. Instructions and the checks behind them

Raised on 2026-12-18, from Böckeler's [Harness engineering for coding agent
users](https://martinfowler.com/articles/harness-engineering.html) (martinfowler.com, 2 April 2026). A harness steers
Claude with guides before it acts (CLAUDE.md, rules, skills) and corrects it with sensors after it acts (hooks,
tests, a reviewer agent); a program decides some of them, a model the others. A rule with no check is followed until
it isn't; a check with no rule makes Claude fail and retry. Designed on 2026-12-18 and built the same day, once the
user agreed (choices under Decided, below).

- **What the user sees.** Only in an advanced run, in part 2 of the report, each place (personal settings, each
  picked project) opens with one plain line, such as "7 of your instructions could be checked by a program: 3 are,
  4 aren't. 1 check has no instruction.", and a folded table: the instruction in a few words, the check behind it or
  "none", checked by a program, by Claude or not at all, and the row that proposes a fix. The table has no tick
  boxes: its proposals are ordinary part 2 rows. The report says "instructions" and "checks", never "guides" and
  "sensors", and the glossary gets a line for each. A basic run's part 2 line adds "and a map of your instructions
  and the checks behind them".
- **What counts.**
  - Instructions: lines in CLAUDE.md and rules files, and `feedback` memories, that ask for something a program
    could test: an action with a command or a path ("never commit .env", "don't push to main"), a property of an
    edited file ("LF line endings"), something that must have happened before the turn ends ("run the tests before
    saying done"), a companion change ("update CURRENT_SKILL.md with the skill"). Rules that need judgment (clear
    names, plain words, "ask when unsure") and skills, which are procedures, stay out of the map.
  - Checks: hooks of every event and type (user, project and local settings, managed settings, and the plugins on
    for that place), permission deny and ask rules, the sandbox's rules, and subagents set up as reviewers. Each is
    marked as decided by a program (command hooks, rules) or by Claude (prompt and agent hooks, reviewer agents), as
    blocking or reporting, and as possibly not running (it fails open, `disableAllHooks`, its script is missing).
  - Out of scope, as for the whole skill: CI pipelines, git hooks, `.gitignore`, and linters or tests the project
    runs on its own. A project's tool counts only when a harness hook runs it. Nothing judges whether a rule is right.
- **What it proposes**, each as a part 2 row that waits for the user's confirmation like every row:
  - a check for an instruction that a program could enforce and nothing does, in the form of the library entry that
    fits (`stop-hook-verify-after-code-edits` for "run the tests", `scan-staged-files-before-commit-hook`,
    `block-destructive-git-hook`, or a PostToolUse hook from `turn-repeated-corrections-into-checks` for a property
    of the edited file), with the instruction cut to one line that names the check;
  - a check for a correction that keeps coming back: the same correction in two or more `feedback` memories, or in a
    memory and a CLAUDE.md line, in one place or across places (the signal of
    `turn-repeated-corrections-into-checks`). When part 1 already moves that correction to the user level, the check
    goes there too and its row "needs #n";
  - an instruction for a check that has none: a hook in the user's or the project's own settings that blocks
    something no instruction mentions gets one line where Claude reads it ("<what> is blocked by a hook: do
    <alternative> instead"). Plugin hooks are listed, never proposed for: the user can't edit them.
  - A check for a kind of rule that has no library form is noted for the library in step 6, like any harvest.
- **Built on what exists.**
  - Missing or weak guards against printing secrets, reading secret files and commands that can't be undone stay
    `guardrail-missing` and `guardrail-weak` findings in part 1. The map lists those guards as checks or points to
    their part 1 row, and proposes nothing twice.
  - A new read-only script, `checks.py`, prints per place (1) every check, with `security.py`'s resolution of
    settings files, plugin hooks and matchers (`managed_files`, `plugin_hook_files`, `matcher_covers`, `hook_script`)
    and `inventory.py`'s `hook_entries`, and (2) the instruction lines that look checkable, found by keywords, with
    `file:line`. It masks hook commands with `security.py`'s `redact`, never prints a value, and takes `--selected`
    and `--json`. The program lists; Claude (Opus) pairs each instruction with its check, drops what isn't
    checkable, and opens a hook's script when its name doesn't say what it does.
  - `inventory.py --memories` already gives each memory's type, name and description, for the corrections that come
    back.
  - Only an advanced run calls `checks.py`, so a basic run stays as fast as now.
- **Recording.** `library.py decide` keeps one decision per practice and place, so declining "turn this rule into a
  check" for one rule would decline it for every rule there. Proposed: an optional `--item "<the instruction, in
  short>"` on `decide`, kept in the decision and read by `matrix`, so each rule's check is decided on its own.
  `decisions.jsonl` is personal and doesn't travel from `main` the way the library does, so no older script meets
  the field. An unticked part 2 row still gets no decision.
- **Built:** SKILL.md steps 2-3 (`checks.py` in an advanced run), 5 (the sweep item "Instructions and checks"), 7
  (the map in part 2, the glossary lines, the basic run's line) and 11 (`--item`); `library.py decide --item` and
  `matrix` per item; `tests/python/test_checks.py` and item tests in `test_library.py`; CURRENT_SKILL.md, the
  README and the feedback document. Two things changed while building: an instruction is a whole paragraph or
  list item (its wrapped lines joined), not one line; and a Bash-only hook isn't flagged on Windows when the same
  script also runs for PowerShell at the same event. A first read-only run over the maintainer's pick found 4
  places and 56 candidate instructions.
- **Not chosen.**
  - A map of every instruction line: most need judgment, and the table would bury the few a program can check.
  - A reviewer subagent or prompt hook for the rules that need judgment: slower, costlier checks that a model
    decides. A candidate for later.
  - Reading CI configuration, git hooks or `.gitignore` for checks: outside the harness. Section 18's open point on
    commit scanning stays open.
  - The map in a basic run: it reads every instruction file of every picked place, which a basic run doesn't.
- **Decided** (the user, 2026-12-18): `checks.py` as a new script, not lists that Claude builds from `inventory.py`
  and `security.py` output each run (slower, and no test can hold it); a decision per rule with `--item`, not the
  rule named in the reason of a decision for the practice (one "no" would hide that practice for every rule in that
  place); the table folded under each place's count line (the recommendation, not changed).
- **Decided on 2026-12-22**, closing the open points after the first full advanced run with the map (4 places):
  - Claude reads each place's instruction files in full, and `checks.py` names them. The keywords had listed 57
    lines, about a third of them rules a program could check, and in this repository only 2 of the 11 such rules.
    They stay as they are: wider ones found all 11 but listed 16 of the file's 22 paragraphs and list items. The
    files are short (6 files, about 700 lines, for those 4 places).
  - The map also says when a check can't start because its program isn't on this computer (`program_gap` in
    `security.py`, which until then only looked at guards).
  - Still to see: the map's proposals applied, once the user has answered that report.

## 24. Library sync for users outside the team

Raised on 2026-12-21, when the repository got a public copy on GitHub: `library-source.json` names the team's own
repository, which someone who installs the plugin from GitHub can't reach.

**Solved, closed on 2026-12-22.** The script that builds the public copy puts the GitHub address in its
`library-source.json`, in every public release checked (from 0.5.0 on). Tried that day the way an outside user would,
with a fresh clone, an empty home folder and no sign-in: the first sync brought 38 practices and 2 bundles from
GitHub, the second found nothing new, and `library.py check` had no problems. Nothing else was needed.

## 25. Library additions from people on GitHub

Raised by the user on 2026-12-23, after additions from the team became pull requests in Azure DevOps (item 8). Someone
who installs the public copy can sync the library but has no way to send a practice back: the public copy leaves out
the `pull_requests` setting, and outsiders can't push a branch there. Kept as an idea on 2026-12-24.

- **The simple form, recommended first.** After the user ticks what to send, the skill gives the checked text of each
  practice and a link to GitHub's "new file" page. GitHub makes the fork and offers the pull request, so the user needs
  only a GitHub account.
- **Accepted practices go through Azure DevOps.** The public copy is rebuilt from there, so a pull request merged on
  GitHub would block the next publish or be lost. The maintainer adds the practice to `library/` here, publishes, and
  closes the GitHub pull request.
- **A stricter review than for colleagues.** The texts come from strangers, and Claude reads the library on every
  user's computer: a practice could carry hidden instructions or an unsafe command.
- **Later, if people outside do contribute:** the `gh` command line tool makes the fork, the branch and the pull
  request by itself.

Open:

- Whether the "new file" link can also fill in the text. That form of the link isn't documented, and the longest entry
  is about 24 KB, so the user may have to paste it.
- Whether it is worth building now: on 2026-12-23 the public copy had no forks, stars or pull requests.
