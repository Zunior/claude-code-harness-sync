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
  - https://code.claude.com/docs/en/sandbox-reference#credentials-hidden-by-default
  - user suggestion (2026-12-14)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-22
status: current
related:
  - block-credential-printing-hook
  - block-reads-outside-working-directories
  - never-print-credentials
  - rule-of-two-permissions
---

## Practice
Add `Read(...)` deny rules for the secret files Claude never needs to open: `.env` files, private keys and
certificates, a secrets folder, and the credential folders in the home folder. Commands that load the file still
get the secrets, and a committed example file tells Claude their names.

## Why
Claude's file tools read files inside the working directories without asking, in every permission mode, so a `.env`
or a key file there is open to them unless a deny rule says otherwise. Once a secret is in the conversation it stays in the transcript and in anything that logs it, and hidden instructions in
text Claude reads can ask for exactly those files. OWASP's guidance for coding with AI says to keep `.env`, `*.pem`
and `*.key` files out of the agent's context. Deny rules are checked before ask and allow rules, so no allow rule
lifts them.

## How
- The project's secrets, in `.claude/settings.json` so the whole team gets them:
  ```json
  {"permissions": {"deny": ["Read(**/.env)", "Read(**/.env.*)", "Read(!.env.example)", "Read(**/*.pem)", "Read(**/*.key)", "Read(<secrets-folder>/**)"]}}
  ```
  A bare file name matches at any depth, so `Read(.env)` and `Read(**/.env)` are the same rule. Both cover the
  directory Claude started in and each additional directory.
- A secret Claude can use without seeing it: load the env file inside the one command that needs it, in Bash:
  `set -a; . ./.env; set +a; <command>`. The rule refuses the file to the Read tool and to `cat`, while the command
  still gets the values (tried on 2.1.355). A program that loads an env file itself works too
  (`docker run --env-file .env ...`). One line in the project's CLAUDE.md with the form it uses keeps Claude from
  looking for another way to the file.
- An example file in git: `.env.example` lists the name of every variable and no values, and git ignores the real
  file. Claude reads the names there. The user fills in the values: the rule also stops Claude's Edit and Write
  tools on `.env`.
- Credentials in the home folder, in `~/.claude/settings.json`: `Read(~/.ssh/**)`, `Read(~/.aws/**)`,
  `Read(~/<tool-config-with-tokens>)`.
- The rules reach the shell only in part. In a Bash command Claude Code can analyse, they also apply to input
  redirects (`< file`) and to the file commands it recognises, such as `cat`, `head`, `tail` and `sed` (output
  redirects and `tee` are checked against Edit rules). The docs warn that other commands can still read a denied
  file, and they describe this for Bash only, so keep `block-credential-printing-hook` for the shell.
- On macOS, Linux and WSL2 (native Windows has no Bash sandbox), sandboxed commands can't read the common login
  folders since 2.1.341: SSH keys (`known_hosts` and public keys stay readable), `~/.aws`, `~/.azure`,
  `~/.config/gcloud` and Claude Code's own token files, among others. `sandbox.credentials` in
  `~/.claude/settings.json` adds to that list: files under `files` (`{"path": "~/.npmrc", "mode": "deny"}`), and
  environment variables, which the default list leaves readable, under `envVars`
  (`{"name": "<VARIABLE>", "mode": "deny"}`); `sandbox.filesystem.allowRead` opens one path again, and
  `"preset": "none"` turns the list off. `sandbox.filesystem.ask` (2.1.354) is the middle way: a sandboxed command
  can't open the path until you allow it on a prompt. None of it covers the Read tool, which still needs its deny
  rule.

## Pitfalls
- `Read(**/.env.*)` also blocks `.env.example` and other templates, and no allow rule can lift a deny. The
  `!` rule above carves the example file out: it works only against rules from the same settings file, and a `!`
  rule listed before the broad one carves nothing out. It also can't reach a rule that starts with `/`, `~/` or `//`,
  or reopen a file in a folder that a rule blocks as a whole. Or deny the real files by name
  (`Read(**/.env.local)`).
- A `.claudeignore` file has no effect in Claude Code: only deny rules, a hook or the sandbox keep a file closed.
- A pattern starting with one slash is relative to the settings file's source, not to the filesystem root:
  `Read(/secrets/**)` in project settings means `secrets/**` under the primary working directory (where the session
  works), which isn't always the repository root. An absolute path starts with `//`. On
  Windows, paths are matched in POSIX form: `//c/**/.env` covers one drive, `//**/.env` all of them.
- A `.env` above the start directory or in another project is outside what a bare pattern covers. To deny every
  `.env` on the machine, put `Read(//**/.env)` in user settings.
- Loading an env file runs it as a shell script. Quote values that hold spaces or special characters: unquoted, part
  of the value can end up in an error message.
- A command that prints its own settings still shows the secret it was given, so `block-credential-printing-hook`
  stays beside the rule.
- Grep and Glob honour Read deny rules on a best-effort basis only.
