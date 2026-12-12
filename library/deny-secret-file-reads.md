---
id: deny-secret-file-reads
title: Deny Claude's file tools the secret files with Read deny rules
category: permissions
level: either
mechanism: Read(...) rules in permissions.deny, in project settings for the project's secret files and in user settings for credential folders in the home folder
applies-when: a project or the home folder holds secret files Claude has no reason to read (.env files, private keys and certificates, a secrets folder, SSH or cloud credentials), and no Read deny rule or PreToolUse hook on the Read tool covers them
sources:
  - https://code.claude.com/docs/en/permissions
  - https://code.claude.com/docs/en/sandbox-setup
  - https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html
  - https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
verified-against: 2.1.346
verified-on: 2026-12-12
updated: 2026-12-12
status: current
related:
  - block-credential-printing-hook
  - block-reads-outside-working-directories
  - never-print-credentials
  - rule-of-two-permissions
---

## Practice
Add `Read(...)` deny rules for the secret files Claude never needs to open: `.env` files, private keys and
certificates, a secrets folder, and the credential folders in the home folder.

## Why
Under allow rules or a permissive mode, Claude's file tools open a `.env` or a key file without asking. Once a
secret is in the conversation it stays in the transcript and in anything that logs it, and hidden instructions in
text Claude reads can ask for exactly those files. OWASP's guidance for coding with AI says to keep `.env`, `*.pem`
and `*.key` files out of the agent's context. Deny rules are checked before ask and allow rules, so no allow rule
lifts them.

## How
- The project's secrets, in `.claude/settings.json` so the whole team gets them:
  ```json
  {"permissions": {"deny": ["Read(**/.env)", "Read(**/.env.*)", "Read(**/*.pem)", "Read(**/*.key)", "Read(<secrets-folder>/**)"]}}
  ```
  A bare file name matches at any depth, so `Read(.env)` and `Read(**/.env)` are the same rule. Both cover the
  directory Claude started in and each additional directory.
- Credentials in the home folder, in `~/.claude/settings.json`: `Read(~/.ssh/**)`, `Read(~/.aws/**)`,
  `Read(~/<tool-config-with-tokens>)`.
- The rules reach the shell only in part. In a Bash command Claude Code can analyse, they also apply to redirection
  targets and to the file commands it recognises, such as `cat`, `head`, `tail`, `sed` and `tee`. The docs warn that
  other commands can still read a denied file, so keep `block-credential-printing-hook` for the shell.
- Outside Windows (on Windows, in WSL2), `sandbox.credentials` in `~/.claude/settings.json` also hides the listed
  files and environment variables from sandboxed commands, for example `{"path": "~/.npmrc", "mode": "deny"}`. It
  doesn't cover the Read tool, which still needs its deny rule.

## Pitfalls
- `Read(**/.env.*)` also blocks `.env.example` and other templates, and no allow rule can lift a deny. Where Claude
  needs the template, deny the real files by name instead (`Read(**/.env.local)`, `Read(**/.env.production)`).
- A pattern starting with one slash is relative to the settings file's source, not to the filesystem root:
  `Read(/secrets/**)` in project settings means `<project>/secrets/**`. An absolute path starts with `//`. On
  Windows, paths are matched in POSIX form: `//c/**/.env` covers one drive, `//**/.env` all of them.
- A `.env` above the start directory or in another project is outside what a bare pattern covers. To deny every
  `.env` on the machine, put `Read(//**/.env)` in user settings.
- Grep and Glob honour Read deny rules on a best-effort basis only.
