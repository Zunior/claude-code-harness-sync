---
name: harness-library-refresh
description: Refresh the harness-sync practice library against the newest official Claude Code docs and changelog - re-verify each practice, rewrite those whose recommended form changed, mark those a built-in feature superseded, and add practices the docs now recommend. Edits only the library, never a CLAUDE.md, rule, skill, hook, setting or memory. Use when the user asks to refresh, update or re-verify the harness (practice) library, or on /harness-library-refresh; built to also run unattended on a schedule.
argument-hint: "[--full]"
---

# Harness library refresh

Keeps the practice library used by `harness-sync` in line with the newest Claude Code release. Applying the
results to harnesses is `harness-sync`'s job: this skill only writes library entries.

Shared files live in the `harness-sync` skill folder, `${CLAUDE_SKILL_DIR}/../harness-sync/` (normally
`~/.claude/skills/harness-sync/`):

- `LIBRARY.md`: entry format and sharing rules. **Read it first.**
- `library.py`: `list`, `check`, `index`, `matrix`.
- `changelog.py`: changelog lines since a version.

The library folder is `library_dir` in `~/.claude/harness-sync/config.json` (default
`~/.claude/harness-sync/library/`). Step 1 starts with `library.py sync`, which brings the shared library's newest
entries into it (off with `library_sync: false`, for a library folder that is a clone of the shared repository).

## Rules

- **Write only inside the library folder**, plus appending to `~/.claude/harness-sync/log.md`, the sync record
  `library.py sync` keeps next to it, and publishing the report (step 4). Never touch a harness, `decisions.jsonl`, `state.json`, `config.json` or `~/.claude.json`.
  Don't run `changelog.py --mark`: that state belongs to `harness-sync`.
- **No questions mid-run.** Everything that needs the user goes into the final report, so the skill also works
  unattended.
- **Shareable output:** generic wording per `LIBRARY.md`, and `library.py check` at 0 problems at the end.
  A private term you can't avoid goes in the report, not into an entry.
- **Never delete entries.** Supersede or retire them with the reason in the body.
- Judgment stays with you (or Opus); docs lookups go to the built-in `claude-code-guide` agent.

## 1. Scope

```bash
python "${CLAUDE_SKILL_DIR}/../harness-sync/library.py" sync
python "${CLAUDE_SKILL_DIR}/../harness-sync/library.py" list
```

Default: entries whose `verified-against` is older than the newest release. `--full`: every entry. An empty
library: skip to step 3.

## 2. Re-verify the entries in scope

1. Changelog since the oldest `verified-against` in scope:

   ```bash
   python "${CLAUDE_SKILL_DIR}/../harness-sync/changelog.py" --since <oldest verified-against>
   python "${CLAUDE_SKILL_DIR}/../harness-sync/changelog.py" --since <version> --grep "<entry's mechanism terms>"
   ```

2. Ask one `claude-code-guide` agent, in one prompt, whether each entry's **How** is still the documented way,
   citing doc URLs; send follow-ups to the same agent with SendMessage.
3. Outcome per entry:
   - **Unchanged:** bump `verified-against` and `verified-on` only.
   - **Changed:** rewrite How/Pitfalls to the current form, add the doc URL to `sources`, bump `updated` and the
     `verified-*` fields. The new `updated` date makes `harness-sync` offer the entry again to targets that
     applied or declined the old form.
   - **Superseded:** set `status: superseded` and `superseded-by:` (a new entry id, or `native: <feature>` with
     the doc URL in the body). Write the replacement entry when a practice remains, such as "use built-in X",
     and repoint the `requires` of entries that named the old one (`check` lists them).
   - **Wrong or harmful now:** `status: retired`, reason in the body.
4. **Bundles** (`bundles/` in the library): swap superseded or retired members for their replacements, drop a
   member that has no replacement, and bump `updated`; a bundle whose purpose no longer holds gets
   `status: retired`. Bump `verified-*` on every bundle checked.

## 3. New practices from the docs

Look for recommendations that change **how a user should set up a harness**, not every new feature:

- Added/Changed changelog lines in scope that introduce or alter a harness mechanism (rules, skills, agents,
  hooks, settings, memory, plugins, permissions).
- The docs pages on these topics, found via https://code.claude.com/docs/llms.txt (best practices, memory,
  skills, subagents, hooks, settings, permissions): ask the `claude-code-guide` agent for the explicit
  recommendations on those pages.

Check `INDEX.md` before adding anything: extend an existing entry rather than duplicating it. New entries cite
the doc URL in `sources`, with `verified-against` set to the newest release.

## 4. Close

```bash
python "${CLAUDE_SKILL_DIR}/../harness-sync/library.py" check
python "${CLAUDE_SKILL_DIR}/../harness-sync/library.py" index
python "${CLAUDE_SKILL_DIR}/../harness-sync/library.py" matrix --revised
```

- `check` must report 0 problems; fix the entries until it does.
- Append to `~/.claude/harness-sync/log.md`:

  ```markdown
  ## YYYY-MM-DD: library refresh (up to <version>)
  - Re-verified unchanged: <n>
  - Changed: <ids>; superseded: <ids>; retired: <ids>; new: <ids>
  - Bundles changed: <ids>
  ```

- **Report as a Claude artifact, not in the chat.** Content: the same lists, one line on what changed for each
  changed or superseded entry, the `matrix --revised` rows (targets whose decisions predate a change), and a
  suggestion to run `/harness-sync` when there are any. Follow the Artifact tool's own rules for a new page, write
  it to the session's scratchpad, and publish it as a new private artifact titled "Harness library refresh
  YYYY-MM-DD" with a one-sentence description. The chat gets one or two lines: the link and the counts. Append
  `Report: <link>` to this run's `log.md` entry.
- **No Artifact tool** in this session (another client, artifacts off, or an unattended run that can't publish):
  write the same report as Markdown to `~/.claude/harness-sync/reports/refresh-YYYY-MM-DD.md` and log its path
  instead.

## Scheduling (not set up yet)

To be decided by the user. Two options:

- **Plugin in the marketplace + a scheduled cloud routine** (`/schedule`). The library must be in a git repo the
  routine can reach; the routine runs this skill and opens a pull request with the entry changes.
- **Locally:** Windows Task Scheduler running `claude -p "/harness-library-refresh"` in a folder whose settings
  allow web fetches and edits in the library folder only.
