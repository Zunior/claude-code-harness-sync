---
id: rule-of-two-permissions
title: Don't let Claude read untrusted text, reach private data and send data out, all without asking
category: permissions
level: either
mechanism: permissions.allow rules across user, project and local settings (and the sandbox's network allow-list)
applies-when: the allow rules of one level, or of the user level and a project together, approve tools of all three kinds - reading text others write, reaching private data, and sending data out or changing things
sources:
  - https://ai.meta.com/blog/practical-ai-agent-security/
  - https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/
  - https://code.claude.com/docs/en/permissions
  - https://code.claude.com/docs/en/security
  - https://code.claude.com/docs/en/sandboxing
  - https://code.claude.com/docs/en/permission-modes#how-the-classifier-evaluates-actions
  - https://code.claude.com/docs/en/permissions#wildcard-patterns
  - https://code.claude.com/docs/en/sandbox-setup#block-hosts-you-havent-allowed
  - https://code.claude.com/docs/en/auto-mode-config#suspend-shell-allow-rules
  - https://code.claude.com/docs/en/sandbox-setup#turn-off-unsandboxed-retries
  - harvested from a user harness (2026-12-25)
verified-against: 2.1.358
verified-on: 2026-12-25
updated: 2026-12-25
status: current
---

## Practice
In any project, let at most two of these three run without a prompt: reading text that other people write,
reaching private data, and sending data out or changing things. Keep the third behind a prompt, usually the one
that sends data out.

## Why
Prompt injection has no reliable fix. When all three are approved, one hidden instruction in a web page, ticket,
e-mail or work item can make Claude read private data and pass it on, for example by opening a web address that
carries the data or by writing it into a ticket, without anyone seeing a prompt. The combination is known as the
"lethal trifecta"; Meta's Agents Rule of Two widens it to any change of state.

## How
- List what the allow rules approve for each project, the user level and the project together (allow lists from
  all levels combine):
  - reads text others write: web fetch for any site, web search, network commands with a wildcard, `gh` or `az`
    with a wildcard, MCP tools that read tickets, mail, wikis, work items or web pages, hooks that fetch text at
    session start;
  - reaches private data: secrets readable in the harness files, folder access to the home folder or a whole
    drive, MCP tools on databases, trackers, mail or drives;
  - sends data out or changes things: web fetch for any site (an address can carry data), network commands with a
    wildcard, `git push` with a wildcard, API clients with a wildcard (`gh api *` can POST and DELETE), a remote
    shell with a wildcard (`ssh <host> *`, a cloud command line's own ssh command), MCP tools that create, edit,
    send, navigate, click or fill forms.
- A remote-shell rule looks narrow because it names one host, but it approves every command on that machine. Remove
  it, or approve a script that runs one fixed remote command.
- When one project gets all three, remove the allow rules of one kind, usually the sending or changing ones (for
  example `mcp__<browser-server>__browser_navigate`, `mcp__<tracker-server>__edit<item>`), so Claude asks first.
  Read-only tools of the same server can stay approved.
- Check every project that approves the removed rules in its own settings: a project's allow rule keeps the
  combination alive there.
- Where the sandbox is available, its network allow-list limits where shell commands can send data, whatever the
  command looks like, but only with `sandbox.network.strictAllowlist: true` in user settings: without it, the
  permission mode decides about hosts that aren't listed. It lowers the risk but is not a security boundary: for strong
  isolation use a container or a VM, and set `sandbox.allowUnsandboxedCommands: false` so a command the sandbox
  blocks isn't retried outside it.

## Pitfalls
- Whole-tool `Bash` or `PowerShell` allow rules, or bypass mode, approve all three at once: fix those first.
  Interpreter rules with a wildcard count the same (`Bash(python -c *)`, `Bash(node -e *)`,
  `PowerShell(pwsh -Command *)`): a `*` matches any text, so they run any code.
- Auto mode doesn't replace this check: a call that an allow rule approves skips its safety check, except writes to
  protected paths, browser and simulator actions from MCP servers (since 2.1.340) and tools that always ask a
  person. Entering auto mode drops only broad rules that run any code: `Bash(*)`, interpreter wildcards, rules that
  start with a wildcard, package managers' run commands, `Agent` and `Monitor` rules. Narrower ones stay, a
  remote-shell rule too. Removing the allow rule is what puts the call in front of the check, or of you;
  `autoMode.classifyAllShell: true` in user settings does it for all shell rules at once while auto mode is on.
- `defaultMode: "dontAsk"` adds no safety here: calls the allow rules approve still run without a prompt.
- Deny rules match commands as written; a missing allow rule (so a prompt) is the dependable control for MCP tools.
- Judge an MCP tool by what it does (its description in a connected session), not only by its name.
