---
id: mixed-line-endings-check
title: Check line endings and encoding after edits in mixed CRLF/LF repositories
category: claude-md
level: global
mechanism: CLAUDE.md section at user level
applies-when: the user works on Windows in repositories that mix CRLF and LF files
sources:
  - harvested from a user harness (2026-11-24)
  - https://code.claude.com/docs/en/changelog
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
related:
  - windows-git-bash-shell-traps
---

## Practice
Tell Claude to detect each file's newline style before it writes a file any other way than with the Edit tool, and to
check it again afterwards.

## Why
One script that reads a CRLF file and writes LF changes every line, and the real change disappears in the diff.
Tested on 2.1.355: the Edit tool keeps the line endings of CRLF and of mixed files (fixed in 2.1.339), while the
Write tool, `sed -i` in Git Bash and a Python script that writes LF turn the whole file into LF. `sed` or `cat -A`
pipelines and some byte probes also hide CRs and double-encoded characters, which leads to confident "the file is
clean" claims.

## How
- For a change in an existing file, use the Edit tool. It needs no check since 2.1.339.
- Before a script changes a file, detect its newline style, and write the same style back.
- After a script, `sed -i` or a full rewrite with the Write tool, compare `tr -dc '\r' < f | wc -c` with
  `wc -l < f` and repair a mismatch.
- Probe bytes with `LC_ALL=C grep` plus `od`.
- Keep files UTF-8; non-ASCII punctuation is normal, so never double-encode it.

## Pitfalls
- With `core.autocrlf`, git normalises on commit, so a diff can look clean while the working copy changed style.
- An older line saying that the Edit tool rewrites CRLF files is out of date: replace it.
