---
id: mixed-line-endings-check
title: Check line endings and encoding after edits in mixed CRLF/LF repositories
category: claude-md
level: global
mechanism: CLAUDE.md section at user level
applies-when: the user works on Windows in repositories that mix CRLF and LF files
sources:
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.331
verified-on: 2026-11-24
updated: 2026-11-24
status: current
related:
  - windows-git-bash-shell-traps
---

## Practice
Tell Claude to detect each file's newline style before matching or writing, and to check it again after an edit.

## Why
The Edit tool can rewrite a whole CRLF file as LF. `sed` or `cat -A` pipelines and some byte probes hide CRs and
double-encoded characters, which leads to confident "the file is clean" claims.

## How
- Detect the newline per file before building search strings.
- After an edit, compare `tr -dc '\r' < f | wc -c` with `wc -l < f` and repair a mismatch.
- Probe bytes with `LC_ALL=C grep` plus `od`.
- Keep files UTF-8; non-ASCII punctuation is normal, so never double-encode it.

## Pitfalls
- With `core.autocrlf`, git normalises on commit, so a diff can look clean while the working copy changed style.
