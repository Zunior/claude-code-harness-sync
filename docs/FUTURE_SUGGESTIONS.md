# Harness Sync: future suggestions

As of 2026-11-25. Ideas and open decisions kept out of the current skill, whose scope stays "improve the user's
existing harnesses as they are" (see [CURRENT_SKILL.md](CURRENT_SKILL.md)). Nothing here is planned until it is
decided.

| #  | Suggestion                                                  | Status                                         |
|----|-------------------------------------------------------------|------------------------------------------------|
| 1  | Ask users about their biggest pain with Claude Code setups  | not now: outside the scope                     |
| 2  | Deeper use of Claude Code's built-in check commands         | idea                                           |
| 3  | Review the community `harness-doctor` skill                 | idea                                           |
| 4  | Where the shared library lives                              | decided: in the plugin's repo; flow in item 11 |
| 5  | Package both skills as a plugin in the team marketplace     | in the dev catalog 2026-11-26; stable later    |
| 6  | Keep the plugin current with new Claude Code releases       | decided: one scheduled cloud run, later        |
| 7  | Starter bundles for projects without a harness              | dropped 2026-11-24                             |
| 8  | How library additions are contributed and reviewed          | decided 2026-11-25: automatic (item 11)        |
| 9  | Bundles, or linked practices only                           | open                                           |
| 10 | Confirm before adjusting, then update the plugin repo       | confirm part built 2026-11-24; repo update decided in item 11 |
| 11 | Library flow, branch rules and releases                     | decided 2026-11-25; download built 2026-11-26  |
| 12 | Security check of skills inside installed plugins           | idea                                           |
| 13 | More secret formats and MCP checks                          | idea: list of 40 in SECURITY_PATTERNS.md       |
| 14 | The checklist panel: open questions                         | idea                                           |
| 15 | A docs-only refresh                                         | idea                                           |
| 16 | Skill cards from marketplaces: open points                  | idea                                           |
| 18 | Guardrail coverage: next steps                              | idea; secret-file practice drafted (item 19)   |
| 19 | Advanced practices: a tier, not a second skill              | decided 2026-12-12; three entries drafted      |
| 20 | Report answers that reach the chat by themselves            | idea: needs a way to wake a local session      |
| 21 | Secrets in one protected place: a notice in every report    | notice built 2026-12-14; file scan not chosen  |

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

## 4. Where the shared library lives

Decided on 2026-11-24: in the plugin's own repository. Prepared the same day: the local plugin repository holds
`library/`, and `library_dir` in `~/.claude/harness-sync/config.json` points to it. The scheduled cloud run
(item 6) and the plugin repo updates (item 10) work on that repository once it is pushed.

Open: how an installed user reads and writes the library. An installed plugin is a read-only cached copy, but
harness-sync writes library entries (steps 6 and 10). Either each user points `library_dir` at their own clone of
the plugin repository, or new entries reach the shared copy through pull requests (item 8).

Decided on 2026-11-25 (item 11): every run downloads the library from the repository's `main` and pushes its
additions to a `library/*` branch, which a pipeline merges automatically. The copy inside the installed plugin is
only a fallback.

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

## 7. Starter bundles for projects without a harness (dropped)

Proposed on 2026-11-24: offer a fitting bundle to a project that has no harness yet. Dropped the same day,
because choosing a bundle needs the project's code, which is outside the scope. Pointing such projects to
`/init` (item 2) is the alternative.

## 8. How library additions are contributed and reviewed

Moved here on 2026-11-24 from the feedback document's questions: "Would you add practices to a shared library,
and how should additions be reviewed: pull requests, one owner, something else?"

Open until the library is in the marketplace repo (item 4). With item 10, additions arrive automatically from
every user's runs, so the review step is what decides what reaches everyone.

Decided on 2026-11-25 (item 11): no review step. Every run's additions merge automatically once the pipeline's
checks pass (`library.py check` and a scan for client and person names).

## 9. Bundles, or linked practices only

Moved here on 2026-11-24 from the feedback document's questions: "Are bundles useful, or would linked practices
be enough?"

Today the library has both: `requires` links between practices, and bundles as named sets that are complete
under those links. Revisit once real runs have produced bundles.

## 10. Confirm before adjusting, then update the plugin repo

Proposed on 2026-11-24. Everything except the plugin repo update was built into the skill the same day (see "How
a run works" in [CURRENT_SKILL.md](CURRENT_SKILL.md)):

- **Built:** the report is the proposal, and no harness file changes before the user has checked it. The skill
  asks "Is there anything you want adjusted before I start?" until the answer is no, then "Are you sure you want
  to start the adjustments?". The library is written once after the analysis, and again only for changes the user
  asked for that differ from the report, on yes or no. Rows the user only picked or left out are already in it.
- **Later, with items 4 and 5:** after the adjustments, update the plugin repo in the background. The user may
  make several suggestions or changes in one session, so the repo is updated once, when the user has finished,
  not after each change. A harness-sync run that ends with its final report updates the plugin repo the same way.

Open: how "finished" is recognised (the user says so, or the session ends).

Decided on 2026-11-25 (item 11): the update is a push of the run's library changes to a `library/<user>-<date>`
branch, which a pipeline checks and merges automatically. No commit to `main` and no pull request.

## 12. Security check of skills inside installed plugins

Raised on 2026-11-26. The security check (see [CURRENT_SKILL.md](CURRENT_SKILL.md)) covers personal and project
skills but not the skills, hooks and MCP servers that installed plugins bring; it only lists marketplaces not
from Anthropic. Plugins run code on the user's machine, so a bad or compromised plugin is a supply-chain risk
(OWASP Supply Chain; ASI04 Agentic Supply Chain Vulnerabilities).

Ideas: run the same checks over `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/` (hooks in
`plugin.json`, `.mcp.json`, skills' `allowed-tools` and scripts), reported per plugin and separately from the
user's own files, since the user can't edit a plugin, only remove or report it. Open: whether to skip plugins
from marketplaces the user marks as trusted, and how to keep the noise down for large plugins.

## 13. More secret formats and MCP checks

Raised on 2026-11-26. [SECURITY_PATTERNS.md](SECURITY_PATTERNS.md) lists 40 secret formats and checks to add
to `security.py`, for example SQL
scripts that set passwords, Azure Pipelines variables and Kubernetes Secret manifests. Done the same day:
- the five gaps found while writing it (names like `DB_PASSWORD=` in plain text files, connection URLs with an
  empty user name, PGP key blocks, Slack app tokens, passwords in SQL Server connection strings);
- 18 more formats: Google Cloud keys and tokens, Maven, WildFly, NuGet, npm, Docker, JFrog,
  Oracle, JDBC, Authorization headers;
- credential files found by name. It also lists the OWASP MCP Top 10 risks the
check doesn't cover yet; MCP02
(allow rules for every tool of a server) is the one a configuration file can show. Open: which to add first,
and whether to take a whole rule set from an open-source scanner instead of adding formats one by one.

## 14. The checklist panel: open questions

Raised on 2026-12-09, when the project pick and its panel were built (see "The project pick" in
[CURRENT_SKILL.md](CURRENT_SKILL.md)).

- **The maintainer machine** (settled 2026-12-14). The junctions are gone: `CLAUDE_CODE_PLUGIN_DIRS` in
  `~/.claude/settings.json` loads the repository folder as the plugin, skills and panel together.
- **Narrow terminals.** A panel that opens without being asked is placed only in a terminal of about 144 columns
  or more. A row above the prompt ("Pick projects: open") that the person presses would open it at any width.
  Open: whether that is worth a second piece of UI, since the list in the chat already works.
- **Remembering the library answer.** The refresh's question starts with nothing ticked each time. It could start
  with the sources allowed last time ticked, as harness-sync's pick does. Open: whether a standing yes to share is
  wanted, or a new yes each time is safer.
- **Declined practices.** A source the user doesn't allow in the refresh has its notes removed; a later
  harness-sync run notes them again only when their files change. Open: whether "never share this project" should
  be a saved setting instead.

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
- **Cards for skills the user can't install.** harness-sync shows no row for a card whose marketplace isn't added
  on the machine, only a line at the report's end. Open: whether that line should say how to add the team's
  marketplace (its URL is internal, so it can't come from the card).

## 18. Guardrail coverage: next steps

Raised on 2026-12-12, with the guardrail coverage check (`security.py`, SECURITY_PATTERNS.md section 5). Not built:

- **Commit scanning.** Whether harness-sync should also warn when a project has no secret scan before commits (a
  git pre-commit hook, or a guard that scans staged files before `git commit`). Neither OWASP cheat sheet asks for
  it, and a git hook lives outside the Claude harness. Open: is it in this plugin's scope?
- **What a guard blocks.** The check judges guard hooks by their names. A next step could read a guard's script for
  the patterns it blocks, or run its tests, and say what it misses (the Read tool, `printenv`, the project's own
  secret names). Open: how deep is still "shallow".
- **The library.** `block-credential-printing-hook` covers shell commands only. A practice for secret files
  (`Read(...)` deny rules for `.env` and key files, which also stop `cat` of them in Bash) would give the
  `guardrail-missing` fix a library form. Drafted on 2026-12-12 as `deny-secret-file-reads` (section 19). The docs
  back the `cat` part only partly: in Bash, the rules cover the file commands Claude Code recognises, and other
  commands can still read a denied file.

## 19. Advanced practices: a tier, not a second skill

Raised and decided on 2026-12-12, after a study of harness-engineering sources (OpenAI's harness engineering post,
Böckeler on martinfowler.com, Anthropic's articles on long-running agents and harness design, OWASP's agentic
guidance). Not built yet.

- **Decision.** Practices for advanced harness techniques go into the same library and the same `harness-sync` run,
  not into a separate `harness-sync-advanced` skill. A second skill would copy most of the flow (project pick,
  inventory, report, confirm, apply, record, harvest), compete with `harness-sync` for the same requests, and share
  its `state.json` and `decisions.jsonl`. `applies-when` already keeps a practice quiet until a harness shows its
  signal.
- **To build.** A `tier` field in the entry format (`baseline`, the default, or `advanced`), checked by
  `library.py check` and shown in `INDEX.md`; `level` can't carry it, because it says where a practice belongs. An
  `--advanced` flag for `harness-sync`: without it, the advanced practices that apply are counted in one line at the
  end of the report; with it, they are proposed like the others. `harness-library-refresh` re-verifies them like
  every entry. When built, update CURRENT_SKILL.md and the feedback document.
- **Scope.** Harness files only. Platform work the same sources describe stays out: CI security gates, telemetry
  collectors and dashboards, sandbox VMs, agent identities, regulation. Only that would justify a separate skill,
  with its own inputs (CI configuration, infrastructure) and audience (a platform team).
- **First entries** (drafted 2026-12-12, verified against 2.1.346): `turn-repeated-corrections-into-checks`
  (advanced: the steering loop), `claude-md-as-a-map` (advanced: a short CLAUDE.md that points to rules, skills and
  docs) and `deny-secret-file-reads` (baseline: the library form of section 18's `guardrail-missing` fix). Until
  `tier` exists they are ordinary entries, and harness-sync proposes them in normal runs.
- **Candidates for later**, each to be checked against the docs first: turn and budget limits on headless runs,
  PostToolUse checks (lint, typecheck) after edits, a progress file and feature list for long-running work, an
  evaluator with a written rubric, eval suites for shared skills, and telemetry export without prompt content.

## 20. Report answers that reach the chat by themselves

Since 2026-12-14 the report's Send saves the user's ticks and notes in the page's own data, and the user types "sent"
in the chat so the skill reads them (CURRENT_SKILL.md, step 7). The user asked for Send to go back to the session's
chat directly. That isn't possible now: a page can't start a turn in a local Claude Code session, and the artifacts
server's `watch` wakes only cloud sessions, on comments.

- **When it could change.** A Claude Code feature that lets a page or a comment wake a local session, or harness-sync
  running in a cloud session. Then the step 7 chat line drops "type 'sent'", and step 8 starts when the answers
  arrive.
- **Not chosen.** Polling the page's data from the session (no tool waits on it, and a loop would spend turns on
  nothing), and sending the answers as a comment (a comment is a single text, with no tick per row).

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
- **Open.**
  - Whether the notice's fixed text should live in its own file in the skill folder, so its wording stays the same
    from run to run and across languages.
  - Whether `security.py` should report a project whose settings have no Read deny rule for env files even when no
    env file is seen near its root (today `deny-secret-file-reads` applies only when such files are found by name).
  - The practice is noted for the library (one protected place for a project's secrets); the refresh decides
    whether it becomes an entry of its own or stays the notice plus the entries it rests on.
