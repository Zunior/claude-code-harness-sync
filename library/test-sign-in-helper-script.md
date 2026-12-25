---
id: test-sign-in-helper-script
title: Sign in to a test system through a helper script that never shows the secret
category: workflow
level: project
mechanism: a skill's script that reads the sign-in from a file outside the repository and stores a short-lived token, a Read deny rule for both files, and the guard hook against printing credentials
applies-when: a skill or instruction of the project tells Claude to call a system that needs a password, a key or a token, and the sign-in happens in the command itself
sources:
  - https://code.claude.com/docs/en/security#working-with-sensitive-code
  - https://code.claude.com/docs/en/permissions
  - https://code.claude.com/docs/en/skills
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
requires:
  - deny-secret-file-reads
  - block-credential-printing-hook
related:
  - never-print-credentials
  - rule-of-two-permissions
---

## Practice
Let one small script do the sign-in. It reads the secret from a file outside the repository, gets a short-lived token,
stores the token where the tests need it, and prints only a status such as "token stored, valid for 60 minutes".

## Why
When Claude builds the sign-in itself, the password or token ends up in a command, in its output, or in both, and from
there in the conversation and its logs. A script keeps the value out of all of them, and Claude can still test against
the real system.

## How
- The secret lives in a file outside the repository, such as `~/.<tool>/<system>-login`, that only the person fills in
  and only their account can read. The repository holds an example with the names and no values.
- The script checks that the file exists and is filled in, asks the system for a token with the shortest life that is
  enough, writes it to a file readable only by the user, and prints success or the reason for a failure. It never
  prints the answer it got: an error body can hold the secret too.
- Tests and later commands take the token from its file inside the command that needs it, without showing it
  (`curl -H @<header-file> ...` reads the header from a file).
- `Read(...)` deny rules for both files (`deny-secret-file-reads`), and the guard against printing commands
  (`block-credential-printing-hook`), keep Claude's other ways to them closed.
- Use an account made for tests, with the rights the tests need and no more.
- A command that deletes the token file ends the work.

## Pitfalls
- An approval for the script counts when you judge what runs without a question: whoever may run it, and any command
  beside it, can use the token until it expires (`rule-of-two-permissions`).
- `bash -x`, `set -x` and a client's verbose switch print the secret from inside the script. Leave them out.
- A secret passed as an argument shows in the machine's process list. Pass it through a file or standard input.
