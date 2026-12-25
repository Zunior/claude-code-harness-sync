# Changelog

What changed in each release of the `harness-toolkit` plugin (`harness` until 0.8.0). The version is `version` in
`.claude-plugin/plugin.json`; an installed plugin updates when it changes.

## 0.10.1 — 2026-12-25

- **The security check no longer reports this plugin itself** as holding a password. It mistook one of its own search
  patterns for a login, and advised turning the plugin off.
- A placeholder password (`changeme`) no longer hides a real one later on the same line.
- **The practice library is checked up to Claude Code 2.1.358** and has 11 new practices. Among them: a hook that stops
  `git add -A`, two reviewers before a push, pushing only what was reviewed and built, a script that signs in for tests
  without showing the password, and which strict rules belong in CLAUDE.md instead of memory.
- Five practices now say more and are offered again where you applied or declined them: the guard against git commands
  that discard work, line endings, tidying permissions, the read-only reviewer, and the Rule of Two.

## 0.10.0 — 2026-12-25

- **Changes that belong together now say so.** In the scan-and-repair report, a change that needs another one names it
  and says what goes wrong without it. Tick only one of the two and the page tells you, with a button that ticks the
  other.
- When you pick only one half anyway, Claude asks before it starts: both, neither, or only this one. A half you keep
  is remembered, and a later run reminds you of it once.
- **Projects you share with colleagues** are checked for things only you have: your own skills, hooks, plugins, or a
  path on your computer. The report offers to put them into the project, or to say there what each person must set up.
- A change to your personal settings now names the projects it was not checked against. When such a change could
  contradict a project, Claude asks whether it may look into those projects, for that one question only.
- A project you left out is compared with your newer personal settings the next time you pick it, even when nothing
  changed in the project itself.
- **You can see which files to commit.** The files a run changes are now staged for you (`git add`), each by its name,
  and the final report lists them per project. Claude tells you so before it starts, and asks only where that would mix
  with changes of your own. You still commit and push yourself.

## 0.9.0 — 2026-12-24

- **The plugin has a new name:** `harness` is now `harness-toolkit`. To move over, run
  `claude plugin marketplace update <catalog>`, then `claude plugin install harness-toolkit@<catalog>` once, with the
  name of the catalog you installed it from, and restart Claude Code. Your settings, decisions and library copy stay.
- **New command names;** the old ones stop working. The review is `/harness-toolkit:scan-and-repair` (it was
  `/harness:harness-sync`), and with the advanced suggestions `/harness-toolkit:scan-and-repair-advanced`. The library
  refresh is now the library update, `/harness-toolkit:library-update`.

## 0.8.0 — 2026-12-23

- harness-library-refresh can now send what it added to everyone, where the shared library takes pull requests (the
  team's does). After its report you tick the practices to share and press Create on the page it links; they go to
  the library's maintainer as one pull request, and reach everyone once it is approved. Nothing is sent without your
  tick.
- The library sync no longer takes a practice that a refresh only re-checked for your own edit. Until now such a
  practice stayed at its old text when the shared one changed.

## 0.7.0 — 2026-12-23

- harness-sync's security check now warns when a guard hook can't start because its program isn't on your computer,
  and on Windows when `python` or `python3` may be only a shortcut to the Microsoft Store. It looks the program up
  and never runs the guard.
- The library has a new advanced practice: run the project's formatter and linter on each file Claude edits. The
  practice for scheduled Claude jobs now also sets a spending limit.
- The library's practice for keeping Claude out of secret files now also says how a command can use a secret that
  Claude never sees, and to keep an example file with the names in git. harness-sync offers it again where you
  already decided on it.
- harness-sync's advanced run now reads each picked place's CLAUDE.md and rules files in full to find the
  instructions a program could check. Before, it started from a keyword search that missed some. Its map also says
  when a check can't start because its program isn't on your computer.
- harness-sync: when its saved state file is damaged, the scripts now say so instead of "no saved pick".
- harness-sync's report: Send now reaches the chat by itself, so you no longer type "sent". The first time, claude.ai
  asks whether the page may comment as you. Claude still sums up your answers and asks in the chat before it changes
  anything. When the session is closed or has been idle for hours, the page asks you to type "sent", as before.

## 0.6.1 — 2026-12-22

- The checklist panel now opens in a terminal of any width when you start a skill with its command
  (`/harness:harness-sync` and the others): at once, with a line saying the list is coming, then with the list. The
  row above the prompt that 0.6.0 announced for narrow terminals never appeared, and is gone.
- In the terminal the panel now says that the arrow keys and Enter tick a row too, on the layout where mouse clicks
  don't reach it.
- harness-sync's report: the list of terms at the end keeps one term per row; in one report it was squeezed to one
  word per line. Where Claude has a browser, it now looks at the whole page, wide and narrow, before publishing it.

## 0.6.0 — 2026-12-22

- The checklist panel numbers every row and has a field for typed answers, the same the list in the chat takes
  ("1 3 5", "2-4", "+2 -3", "all", "none", "ok"), in the terminal and in VS Code alike. Clicking the box beside
  a project in the terminal needs Claude Code's fullscreen layout (`/tui fullscreen`); on the classic layout the
  panel says so.
- In a terminal too narrow for the panel, a row above the prompt offers it: type 1 in the empty prompt to open it,
  or 2 to answer in the chat. Before, the skills went straight to the list in the chat there.
- harness-sync's report: every section starts collapsed, and a click on its heading opens it. The heading says how
  many changes or findings are inside; the summary and your answers with Send stay visible.

## 0.5.2 — 2026-12-22

- When the checklist panel can't be shown, the panel itself now points Claude to the numbered list in the chat,
  as the skills do, instead of the question dialog.
- harness-sync's report: a shared skill whose marketplace isn't added on your machine now comes with how to add it
  (ask your team for the marketplace's address, then `/plugin marketplace add <address>`).

## 0.5.1 — 2026-12-21

- `/harness:harness-library-refresh` is marked experimental: its steps and results may still change.

## 0.5.0 — 2026-12-21

- **Security check:** 22 more secret formats (65 in all). New checks for MCP servers: an allow rule for every tool
  of a server (OWASP MCP02), the deprecated SSE transport, a project server named like one of yours but started
  differently, and container images without a pinned version. Installed plugins are checked too, each version
  once, except those from Anthropic's catalog and your team's.
- **Advanced suggestions:** `/harness:harness-sync-advanced` runs the same review and adds a second part to the
  report: techniques for people who use Claude Code a lot, and a map of your instructions and the checks behind
  them.
- **Install from this repository:** a plugin catalog in `.claude-plugin/marketplace.json`, the MIT license, and a
  README for everyone.
- The skills use `python3` where `python` isn't found (many macOS and Linux machines).
- The library check no longer takes a generic account name (such as `root` or `user`) for the user's own name.
- Tests for every script.

## 0.4.1 — 2026-12-14

- Every report carries a notice on where secrets belong, before the security findings.
- Where the checklist panel can't show, the skills ask for the projects with one numbered list in the chat.

## 0.4.0 — 2026-12-14

- **Answer in the report:** each proposed change has a tick box and a note box, and Send at the end saves your
  answers in the report page; you type "sent" and Claude reads them.
- The checklist panel's buttons sit right under the list.
- **Library:** checked again against Claude Code 2.1.346, with eight practices changed and two added; skill cards
  for the plugins in the team's catalogs, also for plugins only the dev catalog lists.

## 0.3.1 — 2026-12-12

- **Library:** three practices: keep Claude from reading secret files, keep CLAUDE.md a short map, and turn a
  correction Claude keeps needing into a check.
- The security check suggests `Read(**/.env)` deny rules, which also cover `.env` files in subfolders.

## 0.3.0 — 2026-12-12

- **Guardrail check:** the security check names each place where nothing stops Claude from printing secrets,
  reading secret files or running commands that can't be undone, and each guard hook that may not run.

## 0.2.0 — 2026-12-11

- **Asks first:** harness-sync asks which projects it may read, with a checklist panel or a list in the chat.
- **Shared skills:** skill cards in the library point to whole skills, and harness-sync tells you when one does a
  job better than your own skill.
- The library refresh asks which projects may give practices to the shared library, and which plugin catalogs are
  your team's.
- The security check reports the exact line of each finding in a JSON file.
- **Library:** eight practices added (among them: scope changes to the request, name your assumptions, a Code Mode
  opt-in for the terminal) and eight updated.

## 0.1.0 — 2026-11-26

- harness-sync and harness-library-refresh, with a library of 21 practices and 2 bundles.
- **Library sync:** every run brings the shared library into your local copy and keeps your own edits.
- **Security check:** secrets written into harness files (43 formats; a value is never printed), risky permission
  rules and modes, MCP servers, hooks and instructions, and the Rule of Two per project, with OWASP and CWE names.
- **A plain-language report:** a summary, security first, plain rows with their details folded, and a glossary.
- Renamed from `harness-sync` to `harness`: the commands are `/harness:harness-sync` and
  `/harness:harness-library-refresh`.
