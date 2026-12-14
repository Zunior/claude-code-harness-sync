---
id: domain-glossary
title: Keep a glossary of domain terms and point to it from CLAUDE.md
category: claude-md
level: project
mechanism: glossary file in the repository, referenced by one CLAUDE.md line
applies-when: the project has domain terms, or words that mean different things in different places
sources:
  - https://code.claude.com/docs/en/memory#write-effective-instructions
  - harvested from a user harness (2026-11-24)
verified-against: 2.1.346
verified-on: 2026-12-13
updated: 2026-11-24
status: current
---

## Practice
A glossary file defines the domain terms and the words that are used in more than one sense. CLAUDE.md tells
Claude to check it before guessing what a term means, and to update it when a change adds or renames a concept.

## Why
CLAUDE.md stays short, and each term has one definition instead of drifting across documents.

## How
For example `docs/GLOSSARY.md`, one entry per term, and one CLAUDE.md line that names the file.

## Pitfalls
- Reference it by name rather than with an `@` import: an import loads the whole file in every session.
