---
id: scheduled-headless-run-least-privilege
title: Run scheduled Claude jobs headless, with only the tools the job needs
category: workflow
level: either
mechanism: an OS scheduler (Task Scheduler, cron, launchd) running a wrapper script that calls claude -p with --permission-mode dontAsk, --allowedTools, --strict-mcp-config, --max-turns, --max-budget-usd and --append-system-prompt-file
applies-when: the user runs, or wants, a recurring unattended Claude Code job on their own machine (a scheduled task or cron entry that calls claude -p), or a project set to dontAsk mode so that background subagents run a skill unattended
sources:
  - https://code.claude.com/docs/en/headless
  - https://code.claude.com/docs/en/cli-reference
  - https://code.claude.com/docs/en/permission-modes#allow-only-pre-approved-tools-with-dontask-mode
  - https://code.claude.com/docs/en/permission-modes#how-the-classifier-evaluates-actions
  - https://code.claude.com/docs/en/changelog
  - harvested from a user harness (2026-12-09)
  - https://code.claude.com/docs/en/settings-reference#permissions-denyinsteadofprompting
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-22
status: current
related:
  - rule-of-two-permissions
  - permissions-hygiene
  - never-print-credentials
---

## Practice
Let a wrapper script do the scheduling, the cheap checks and the delivery, and start `claude -p` inside it in
`dontAsk` mode with an explicit allow list and no MCP servers unless the job names one.

## Why
Nobody watches a scheduled run: a prompt can't be answered, and whatever the rules allow happens unseen. A job that
reads text other people write (news, tickets, mail) must not also reach private data and send it out on its own,
so the allow list stays as small as the task. A cheap check in the script avoids a model run when there is nothing
new, and a script that delivers the result needs no sending tool in Claude's hands.

## How
- Script: check cheaply whether there is work (a fetch compared with a saved last-seen marker); only then run
  Claude; keep a copy of the output; deliver it from the script (mail, file share, chat webhook); on failure, put the
  marker back so the next run retries; append one line per run to a log.
- Call: `claude -p "<prompt or /<skill> <args>>" --permission-mode dontAsk --allowedTools "<rule>" "<rule>"
  --strict-mcp-config --max-turns <n> --max-budget-usd <amount> --append-system-prompt-file <delivery-notes.md>`.
  - `dontAsk` denies every call that would otherwise prompt; read-only actions and allowed calls still run.
  - `--strict-mcp-config` without `--mcp-config` skips the servers from `.mcp.json`, `~/.claude.json` and plugins;
    pass `--mcp-config <file>` for the one server the job needs.
  - Allow rules: the command and its fixed words first, the `*` only after them (`Bash(<command> <subcommand> *)`,
    `WebFetch(domain:<host>)`).
  - `--max-turns` caps a run that goes in circles; the exit code is 0 on success, non-zero on failure.
  - `--max-budget-usd` stops the run once its estimated spend reaches the amount. Set it well above what a normal
    run costs: it is a safety net for the day something goes wrong. Tested on 2.1.355: it also stops a run on a
    subscription login, with exit code 1 and "Reached maximum budget".
- Secrets the script needs (an SMTP app password, a webhook token) live in the OS credential store (Windows
  Credential Manager, macOS Keychain, libsecret). The script reads them; Claude never sees them.
- Keep the run's stderr: settings warnings, denied calls and a sign-in about to end show up there.
- The docs' other ways to keep a run from waiting on a prompt: `permissions.denyInsteadOfPrompting: true` in user or
  managed settings, or `--permission-prompts none` on the command line; each turns a prompt into a denial.
- The same holds for a project whose settings set `defaultMode: dontAsk` so that background subagents run a skill
  unattended in an open session: the skill writes each shell command in one fixed form, and the project allows
  exactly those forms. Never a bare `Bash` or `PowerShell` rule there: in `dontAsk` it lets every command run
  unseen.

## Pitfalls
- Tools that need a person to approve every call (some connector and MCP tools) are denied in `-p` runs even with an
  exact allow rule: let the script do that step, such as sending the mail.
- Since 2.1.340, accept edits mode asks before every `mv`, so an unattended run in that mode needs a rule such as
  `Bash(mv *)`. Re-tested on 2.1.346: a headless run in that mode was refused an `mv` inside its own folder, though
  the permission-modes page still lists `mv` among the commands it approves. `dontAsk` with explicit rules doesn't depend on what a mode approves by itself.
- `--bare`, which the docs recommend for scripted calls that need no hooks, never reads OAuth credentials or the
  keychain: it needs an API key and doesn't fit a run on a subscription login.
- Without `--bare`, `claude -p` runs the folder's project hooks and `.mcp.json` servers even when the folder was
  never trusted: start scheduled jobs only in folders you control.
- A job on a subscription sign-in stops when that sign-in ends; the CLI warns in stderr a few days before.
  `claude setup-token` makes a long-lived token meant for unattended jobs.
- Whether claude.ai connectors load in a `-p` run with `--strict-mcp-config` is not documented: if it matters,
  leave their tools out of the allow list, so `dontAsk` denies them.
- The budget is an estimate made on the machine, and it is checked after a call: a run can pass it, and the bill can
  differ.
- Background work, such as a subagent, is stopped 10 minutes after Claude's last turn and its partial result is lost
  (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` changes the limit). A background command that the main conversation started
  is the exception: the run waits until it ends or reaches its own time limit.
- A delete rule for a work folder (`Remove-Item -Recurse -Force "<temp folder>/<job>/*`) also matches a path that
  climbs out with `..` after the fixed part: let a small script check the name and delete, and allow the script.
- On Windows, a rule that names the temp folder must name its long path: since 2.1.339 Claude Code uses long names
  where `%TEMP%` has a short (8.3) name.
