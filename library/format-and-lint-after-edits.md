---
id: format-and-lint-after-edits
title: Run the project's formatter and linter on each file Claude edits
category: hooks
level: project
tier: advanced
mechanism: PostToolUse command hook on the Edit and Write tools; for type errors, a code intelligence (language server) plugin
applies-when: the project's instructions or permission rules name a formatter, a linter or a type check, and no hook or language server plugin runs it after an edit
sources:
  - https://code.claude.com/docs/en/hooks-guide
  - https://code.claude.com/docs/en/hooks
  - https://code.claude.com/docs/en/plugins/code-intelligence
  - https://code.claude.com/docs/en/changelog
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-22
status: current
related:
  - stop-hook-verify-after-code-edits
  - turn-repeated-corrections-into-checks
---

## Practice
Let a hook run the project's own formatter and linter on each file Claude edits, instead of asking for it in
CLAUDE.md. For type errors, install the language's code intelligence plugin: Claude then gets the errors right
after the edit that caused them.

## Why
"Run the linter after changes" is an instruction Claude can miss in a long session, and one run at the end brings up
many problems at once, far from the edits that caused them. The hook runs every time, adds nothing to the
conversation when the file is fine, and reports a problem while Claude still works on that file. Formatting done by a
tool also keeps style changes out of the review.

## How
- In the project's `.claude/settings.json`, committed together with the script:

  ```json
  {
    "hooks": {
      "PostToolUse": [
        {
          "matcher": "Edit|Write",
          "hooks": [
            {
              "type": "command",
              "command": "<program> \"$CLAUDE_PROJECT_DIR/.claude/hooks/<check-edited-file>\"",
              "timeout": 30
            }
          ]
        }
      ]
    }
  }
  ```

- The script reads the hook's JSON from stdin and takes `tool_input.file_path`. It ends with exit code 0 for a file
  the tools don't handle. Otherwise it formats that one file, then lints it. When the linter still reports a problem,
  the script writes the file, line and rule to stderr and ends with exit code 2: Claude sees that text and fixes the
  problem.
- Check only the edited file, never the whole project, and set a short `timeout` (the default is 600 seconds): Claude
  waits for the hook after every edit.
- Use the version and the configuration the project already has (for example the tool in its own dependency folder),
  so the hook and CI agree.
- A type check usually needs the whole project, so it doesn't belong in this hook. Two other places do it: a code
  intelligence plugin (`/plugin install <language>-lsp@claude-plugins-official`, with the language server installed on
  each machine), or a check before the turn ends (`stop-hook-verify-after-code-edits`).
- Cut the instruction to one line that names the hook and the command for the whole project ("Each edited file is
  formatted and linted by <hook>; <command> checks everything").
- Try the hook on one file with a problem and on one without.

## Pitfalls
- The matcher covers only the Edit and Write tools. A file that a shell command changes isn't checked; run the same
  script from a Stop hook over the changed files where that matters.
- It isn't a guard: the edit has already happened, so leave `onFailure` unset.
- In a project that was never formatted, the first edit of a file reformats all of it, and the review fills up with
  style changes. Format the project once in a commit of its own first, or let the hook only lint.
- Automatic fixes that delete code can work against Claude: an import added in one edit and used in the next one is
  removed in between. Let the hook report unused code, not remove it.
- The program must start on every teammate's computer. On Windows, `python3` is often only a shortcut to the
  Microsoft Store.
- Language servers can use much memory while they index a large project, and cloud sessions don't start them.
- Before 2.1.90, an edit failed when a hook had reformatted the file just before it.
