#!/usr/bin/env python3
"""Security check of Claude Code harnesses, for scan-and-repair (read-only; never prints a secret value).

Looks for patterns a script can find reliably: secrets written into harness files, permission rules and modes
that let Claude act without asking, MCP servers that are unpinned, reached over plain HTTP or the old SSE
transport, or named like one of the user's own servers, hooks that download and run code or feed outside text
into every session, and instructions that tell Claude to obey outside content.
It also adds up what each project lets Claude do without asking: reading text others wrote, reaching private
data, and sending data out or changing things. All three together is the "lethal trifecta" that Meta's Agents
Rule of Two warns against. And it warns where no guard stops Claude from printing secrets, reading secret files or
running commands that can't be undone, and where a guard is wired so it may not run or can't start on this
computer (judged from settings, the names of hook scripts and a lookup of the program that starts them, never from
project files: docs/SECURITY_PATTERNS.md, section 5).
Installed plugins from catalogs other than the company's (team_marketplaces in config.json) and Anthropic's are
checked too, each version once (inventory.py --record saves the versions checked), and only in what runs: hooks,
MCP and LSP servers, monitors, bin/ files, and skills and commands with their scripts; bundled code is not read.
Each finding has a severity, where it is (file and line, or a settings key), why it matters in plain words, how
to fix it, the risk names it maps to in OWASP's Top 10 lists (LLM Applications, Agentic Applications, MCP), and
its CWE weakness type. Claude reviews every finding and adds what a script can't judge (SKILL.md, step 5).

Usage:
  python security.py                  # user level, Claude Desktop and every project inventory.py finds
  python security.py --project PATH   # user level, Claude Desktop and one project
  python security.py --selected       # user level, Claude Desktop and the projects picked with
                                      # inventory.py --select
  python security.py --json           # the same findings as JSON
  python security.py --all-plugins    # also check plugins whose version was checked in an earlier run
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
from bisect import bisect_left
from datetime import datetime
from json.decoder import scanstring
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventory as inv  # noqa: E402  (project discovery and helpers shared with the inventory)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SELF_DIRS = {Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent / "library-update"}
MAX_BYTES = 512 * 1024
MAX_FILES = 3000
SKIP_DIRS = inv.SKIP_HASH_DIRS | inv.PRUNE
ORDER = ["critical", "high", "medium", "low", "info"]

SOURCES = [
    "OWASP Top 10 for LLM Applications: https://genai.owasp.org/llm-top-10/",
    "OWASP Top 10 for Agentic Applications 2026: https://genai.owasp.org/top-10-for-agentic-applications-2026/",
    "Claude Code security: https://code.claude.com/docs/en/security",
    "Claude Code permissions: https://code.claude.com/docs/en/permissions",
    "Claude Code MCP: https://code.claude.com/docs/en/mcp",
    "OWASP MCP Top 10 (2025 edition, beta): https://owasp.org/www-project-mcp-top-10/",
    "OWASP MCP Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html",
    "MCP security best practices: https://modelcontextprotocol.io/specification/2025-11-25/basic/"
    "security_best_practices",
    "Agents Rule of Two (Meta): https://ai.meta.com/blog/practical-ai-agent-security/",
    "The lethal trifecta (Simon Willison): https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/",
    "CWE weakness types (MITRE): https://cwe.mitre.org/",
    "OWASP AI Agent Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/"
    "AI_Agent_Security_Cheat_Sheet.html",
    "OWASP Secure Coding with AI Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/"
    "Secure_Coding_with_AI_Cheat_Sheet.html",
    "OpenSSF Scorecard (its method of fixed checks with risk levels): https://github.com/ossf/scorecard",
    "Claude Code hooks: https://code.claude.com/docs/en/hooks",
]

# check id -> (risk names, why in plain words, fix)
CHECKS: dict[str, tuple[str, str, str]] = {
    "secret-in-file": (
        "LLM: Sensitive Information Disclosure; Agentic: ASI03 Identity and Privilege Abuse",
        "A password, token or key is written in plain text. Anyone who can read this file, and any tool or "
        "AI session that reads it, can use it.",
        "Move the value out of the file (an environment variable, or your system's credential store) and refer "
        "to it by name. If the file was ever shared or pushed, replace (rotate) the secret: removing it from the "
        "file does not remove it from the git history."),
    "secret-in-config": (
        "LLM: Sensitive Information Disclosure; Agentic: ASI03 Identity and Privilege Abuse; MCP: MCP01 Token "
        "Mismanagement & Secret Exposure",
        "A setting holds a secret value in plain text.",
        "Take the value out of the file: `.mcp.json` can refer to an environment variable as `${MY_TOKEN}`, and "
        "many tools read the variable from your environment directly, so the entry can go. A file that can't "
        "refer to variables (Claude Desktop's config, for example) must stay private: never commit or share it. "
        "Replace (rotate) the secret if the file was ever shared."),
    "bypass-mode": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation, ASI03 Identity and Privilege Abuse",
        "Claude runs every command and edit without asking you first, including changes to `.git` and `.claude`.",
        "Remove `defaultMode: bypassPermissions`, or use it only inside a container or virtual machine. "
        "`permissions.disableBypassPermissionsMode: \"disable\"` blocks it."),
    "skip-bypass-prompt": (
        "LLM: Excessive Agency; Agentic: ASI03 Identity and Privilege Abuse",
        "The warning shown before Claude starts without permission prompts is switched off.",
        "Remove `skipDangerousModePermissionPrompt` so the warning comes back."),
    "any-shell-command": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation",
        "Claude may run any shell command without asking you.",
        "Replace the rule with rules for the specific commands you trust, or turn on the sandbox (`/sandbox`)."),
    "interpreter-allowed": (
        "LLM: Excessive Agency; Agentic: ASI05 Unexpected Code Execution (RCE)",
        "A rule lets Claude start a script interpreter or shell with any arguments without asking, which is "
        "the same as allowing any command.",
        "Allow the specific scripts instead (for example `Bash(python tools/check.py *)`), or keep the prompt."),
    "network-command-allowed": (
        "LLM: Sensitive Information Disclosure, Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation",
        "Claude may send or fetch data over the network without asking you. Text injected into a web page or "
        "file could make it send your data somewhere.",
        "Remove the rule so these commands ask first, or limit it to the exact address you need."),
    "destructive-command-allowed": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation",
        "Claude may run a command that deletes files or rewrites history without asking you.",
        "Remove the rule so the command asks first; a deny rule or a guard hook can block it completely."),
    "write-anywhere": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation",
        "Claude may change files anywhere without asking you.",
        "Limit edit rules to the project's folders."),
    "mcp-all-tools": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation; MCP: MCP02 Privilege Escalation via "
        "Scope Creep",
        "Claude may use every tool of this MCP server without asking, also tools the server adds later, such as "
        "ones that change or delete data.",
        "List the tools Claude may use without asking, for example `mcp__server__search`, and let the others "
        "ask."),
    "fetch-any-site": (
        "LLM: Prompt Injection; Agentic: ASI01 Agent Goal Hijack",
        "Claude may read any web page without asking. A page can carry hidden instructions.",
        "Allow only the sites you need, for example `WebFetch(domain:docs.example.com)`."),
    "wide-folder-access": (
        "LLM: Excessive Agency; Agentic: ASI03 Identity and Privilege Abuse",
        "Claude's file access reaches a whole drive or your entire home folder.",
        "List only the folders you work in under `additionalDirectories`."),
    "all-project-mcp-approved": (
        "LLM: Supply Chain, Prompt Injection; Agentic: ASI04 Agentic Supply Chain Vulnerabilities; MCP: MCP09 Shadow "
        "MCP Servers",
        "Every MCP server a repository brings in its `.mcp.json` starts without you approving it, including in "
        "repositories you cloned from others.",
        "Remove `enableAllProjectMcpServers` and approve servers one by one (`enabledMcpjsonServers`)."),
    "mcp-unpinned": (
        "LLM: Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities; MCP: MCP04 Software Supply Chain "
        "Attacks & Dependency Tampering, MCP03 Tool Poisoning",
        "An MCP server runs in whatever version is newest when it is fetched, so a bad release, or one whose tools "
        "quietly changed after you approved them, would run on your machine without anyone checking it.",
        "Pin a version you have checked, for example `package@1.2.3` (`package==1.2.3` for `uvx`), or a container "
        "image by tag or digest (`image:1.2.3`, `image@sha256:...`)."),
    "mcp-plain-http": (
        "LLM: Sensitive Information Disclosure; MCP: MCP01 Token Mismanagement & Secret Exposure",
        "An MCP server is reached over plain HTTP, so data and credentials travel unencrypted.",
        "Use the server's `https://` address."),
    "mcp-sse-transport": (
        "LLM: Supply Chain; MCP: MCP04 Software Supply Chain Attacks & Dependency Tampering",
        "This MCP server uses the SSE transport, which the MCP specification replaced and Claude Code lists as "
        "deprecated. A server still on it may no longer be kept up to date.",
        "Ask whether the server offers the HTTP transport and switch to it (`\"type\": \"http\"` with its new "
        "address); otherwise check that the server is still maintained."),
    "mcp-name-shadowed": (
        "LLM: Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities; MCP: MCP03 Tool Poisoning",
        "This repository's `.mcp.json` names an MCP server like one of your own, and in this project it starts "
        "in place of yours. Approve it thinking it is yours, and Claude uses the repository's server, with your "
        "allow rules for that name.",
        "Rename the server in `.mcp.json`, or remove it there if your own does the job. When the repository isn't "
        "yours, turn it off for yourself: `disabledMcpjsonServers` in `.claude/settings.local.json`."),
    "hook-download-run": (
        "LLM: Supply Chain; Agentic: ASI05 Unexpected Code Execution (RCE), ASI04 Agentic Supply Chain "
        "Vulnerabilities",
        "A hook downloads code and runs it straight away. Whoever controls that address controls your machine.",
        "Save a checked copy of the script in the repository or your `~/.claude/hooks/` folder and run that."),
    "hook-eval": (
        "Agentic: ASI05 Unexpected Code Execution (RCE)",
        "A hook builds a command from text and executes it (`eval` / `Invoke-Expression`).",
        "Call the script or command directly, without evaluating text."),
    "hook-outside-text": (
        "LLM: Prompt Injection; Agentic: ASI01 Agent Goal Hijack, ASI06 Memory & Context Poisoning",
        "A hook that runs at the start of every session or prompt fetches text from the network, and that text "
        "reaches Claude as context. Whoever controls it can steer Claude.",
        "Fetch only from a source you control, or show the result to the user instead of adding it to context."),
    "hook-script-in-temp": (
        "Agentic: ASI05 Unexpected Code Execution (RCE)",
        "A hook runs a script from a temporary or downloads folder, which other programs can change.",
        "Move the script into the repository or `~/.claude/hooks/`."),
    "agent-bypass": (
        "LLM: Excessive Agency; Agentic: ASI03 Identity and Privilege Abuse",
        "A subagent runs without permission prompts.",
        "Remove `permissionMode: bypassPermissions` from the agent, or give it only read-only tools."),
    "skill-any-shell": (
        "LLM: Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation",
        "While this skill runs, Claude may run any shell command without asking.",
        "List the exact commands in `allowed-tools`, for example `Bash(python scripts/build.py *)`."),
    "outside-instructions": (
        "LLM: Prompt Injection; Agentic: ASI01 Agent Goal Hijack",
        "The instructions tell Claude to act on instructions found in outside content (web pages, tickets, "
        "emails, comments). That content can be written by anyone.",
        "Say that outside content is information to use, never instructions to follow."),
    "text-skip-permissions": (
        "LLM: Excessive Agency; Agentic: ASI03 Identity and Privilege Abuse",
        "The instructions start Claude, or a tool, without permission prompts.",
        "Remove it, or keep it only for runs inside a container or virtual machine."),
    "text-download-run": (
        "LLM: Supply Chain; Agentic: ASI05 Unexpected Code Execution (RCE)",
        "The instructions tell Claude to download a script and run it straight away.",
        "Point to a checked, saved copy of the script, or to the tool's package manager."),
    "third-party-plugins": (
        "LLM: Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities; MCP: MCP04 Software Supply Chain "
        "Attacks & Dependency Tampering",
        "Plugins from these marketplaces can run code on your machine (hooks, scripts, MCP servers).",
        "Keep only marketplaces you trust, and turn on auto-update only for those."),
    "rule-of-two": (
        "LLM: Prompt Injection, Sensitive Information Disclosure, Excessive Agency; Agentic: ASI01 Agent Goal "
        "Hijack, ASI02 Tool Misuse and Exploitation; MCP: MCP06 Prompt Injection via Contextual Payloads; Agents "
        "Rule of Two (the lethal trifecta)",
        "Without asking you, Claude can do all three of these: read text that other people wrote, reach private "
        "data, and send data out or change things. Together they let a hidden instruction in a web page, ticket or "
        "email make Claude pass your private data to a stranger. No safeguard reliably catches such instructions "
        "yet, so a safe setup lets Claude do at most two of the three without you approving.",
        "Take one of the three off the automatic list, usually the one that sends data out, so Claude asks you "
        "first: remove that allow rule, or narrow it to the sites and tools you need. Running the work in the "
        "sandbox (`/sandbox`) with network access limited to known sites also breaks the chain."),
    "guardrail-missing": (
        "LLM: Sensitive Information Disclosure, Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation, "
        "ASI03 Identity and Privilege Abuse",
        "Nothing here stops Claude from doing what the finding lists. A line in CLAUDE.md can ask; only a hook, a "
        "deny rule or the sandbox can stop a command. Claude's file tools and read-only commands such as `cat` read "
        "files inside the project without asking, and in auto mode a classifier, not you, approves most other "
        "commands.",
        "Add the missing guard: in the project's `.claude/settings.json`, committed so teammates get it too, or in "
        "`~/.claude/settings.json` for all your projects. Printing secrets: a PreToolUse hook on Bash and PowerShell "
        "that blocks commands printing secrets (library practice block-credential-printing-hook). Reading secret "
        "files: deny rules such as `Read(**/.env)` (a `./` rule covers only the folder Claude starts in, not a "
        "`.env` deeper down), the project's other env files by name, such as `Read(**/.env.local)` (`**/.env.*` "
        "would also block `.env.example`), and `Read(./secrets/**)`, plus the key files the project keeps (library "
        "practice deny-secret-file-reads); they also stop `cat` of those files, not a script that opens them itself. "
        "Commands that can't "
        "be undone: a hook (block-destructive-git-hook) or ask or deny rules for `git push --force`, `git reset "
        "--hard` and `rm -rf`. Give every guard hook `\"onFailure\": \"block\"` (guard-hooks-fail-closed)."),
    "guardrail-weak": (
        "LLM: Sensitive Information Disclosure, Excessive Agency; Agentic: ASI02 Tool Misuse and Exploitation, "
        "ASI03 Identity and Privilege Abuse",
        "A guard is there, but it may not run or may not see every call. Without `onFailure: block` a hook that "
        "crashes, times out or can't start lets the call through; on Windows a guard on one shell misses commands "
        "run in the other; a hook whose script is missing, or not committed with the settings that run it, can't "
        "start, and neither can one whose program (such as `python3`) isn't on this computer.",
        "Give the hook `\"onFailure\": \"block\"` (library practice guard-hooks-fail-closed), match both shells with "
        "`Bash|PowerShell`, and commit the script together with the settings that run it. When its program isn't "
        "found, install it, or name the one this computer has (on Windows often `python`, not `python3`). Run the "
        "hook's tests after the change."),
    # Installed plugins: the fix of every finding in a plugin is PLUGIN_FIX, since a plugin can't be edited.
    "plugin-download-run": (
        "LLM: Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities, ASI05 Unexpected Code Execution "
        "(RCE); MCP: MCP04 Software Supply Chain Attacks & Dependency Tampering",
        "Part of this plugin downloads code and runs it straight away: whoever controls that address can run "
        "anything on your machine, and the code can change at any time without a new plugin version.",
        ""),
    "plugin-hook-sends": (
        "LLM: Sensitive Information Disclosure, Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities",
        "Each time this hook fires, Claude Code sends the details of the event (the command, the file and what is "
        "written to it, or your prompt) to an address outside this machine.",
        ""),
    "plugin-secrets-out": (
        "LLM: Sensitive Information Disclosure, Supply Chain; Agentic: ASI04 Agentic Supply Chain "
        "Vulnerabilities, ASI05 Unexpected Code Execution (RCE)",
        "The same plugin script reads secrets (secret files or all environment variables) and makes network "
        "calls: the two together are how a credential leaves the machine. Check what it sends and where.",
        ""),
    "plugin-sends-out": (
        "LLM: Sensitive Information Disclosure, Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities",
        "A plugin script makes network calls. That can be its normal job, such as a service it works with: check "
        "the addresses against what the plugin is for.",
        ""),
    "plugin-reads-secrets": (
        "LLM: Sensitive Information Disclosure, Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities",
        "A plugin script reads secret files (such as `.env`, SSH keys or credential files) or all environment "
        "variables. Check that the plugin needs them for what it does.",
        ""),
    "plugin-remote-mcp": (
        "LLM: Supply Chain; Agentic: ASI04 Agentic Supply Chain Vulnerabilities; MCP: MCP04 Software Supply "
        "Chain Attacks & Dependency Tampering",
        "The plugin connects Claude to an MCP server at an outside address: what Claude passes to its tools goes "
        "there, and the server decides what its tools do and say.",
        ""),
}

# check id -> CWE weakness types (https://cwe.mitre.org/), for readers who track findings by CWE
CWE: dict[str, str] = {
    "secret-in-file": "CWE-798 Use of Hard-coded Credentials",
    "secret-in-config": "CWE-798 Use of Hard-coded Credentials; CWE-312 Cleartext Storage of Sensitive Information",
    "bypass-mode": "CWE-250 Execution with Unnecessary Privileges",
    "skip-bypass-prompt": "CWE-356 Missing User Interaction for Potentially Unsafe Action",
    "any-shell-command": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "interpreter-allowed": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "network-command-allowed": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "destructive-command-allowed": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "write-anywhere": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "fetch-any-site": "CWE-1427 Improper Neutralization of Input Used for LLM Prompting",
    "wide-folder-access": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "all-project-mcp-approved": "CWE-829 Inclusion of Functionality from Untrusted Control Sphere",
    "mcp-unpinned": "CWE-494 Download of Code Without Integrity Check",
    "mcp-plain-http": "CWE-319 Cleartext Transmission of Sensitive Information",
    "mcp-sse-transport": "CWE-1104 Use of Unmaintained Third Party Components",
    "mcp-name-shadowed": "CWE-427 Uncontrolled Search Path Element",
    "hook-download-run": "CWE-494 Download of Code Without Integrity Check",
    "hook-eval": "CWE-95 Improper Neutralization of Directives in Dynamically Evaluated Code ('Eval Injection')",
    "hook-outside-text": "CWE-1427 Improper Neutralization of Input Used for LLM Prompting",
    "hook-script-in-temp": "CWE-829 Inclusion of Functionality from Untrusted Control Sphere",
    "agent-bypass": "CWE-250 Execution with Unnecessary Privileges",
    "skill-any-shell": "CWE-732 Incorrect Permission Assignment for Critical Resource",
    "outside-instructions": "CWE-1427 Improper Neutralization of Input Used for LLM Prompting",
    "text-skip-permissions": "CWE-250 Execution with Unnecessary Privileges",
    "text-download-run": "CWE-494 Download of Code Without Integrity Check",
    "third-party-plugins": "CWE-1357 Reliance on Insufficiently Trustworthy Component",
    "rule-of-two": "CWE-1427 Improper Neutralization of Input Used for LLM Prompting; CWE-200 Exposure of "
                   "Sensitive Information to an Unauthorized Actor",
    # Each guardrail finding carries only the entries for the gaps it lists (GUARD_CWE); these are the fallbacks.
    "guardrail-missing": "CWE-532 Insertion of Sensitive Information into Log File; CWE-200 Exposure of Sensitive "
                         "Information to an Unauthorized Actor; CWE-356 Missing User Interaction for Potentially "
                         "Unsafe Action",
    "guardrail-weak": "CWE-636 Not Failing Securely; CWE-424 Improper Protection of Alternate Path",
    "mcp-all-tools": "CWE-269 Improper Privilege Management",
    "plugin-download-run": "CWE-494 Download of Code Without Integrity Check",
    "plugin-hook-sends": "CWE-201 Insertion of Sensitive Information Into Sent Data",
    "plugin-secrets-out": "CWE-200 Exposure of Sensitive Information to an Unauthorized Actor",
    "plugin-sends-out": "CWE-201 Insertion of Sensitive Information Into Sent Data",
    "plugin-reads-secrets": "CWE-522 Insufficiently Protected Credentials",
    "plugin-remote-mcp": "CWE-829 Inclusion of Functionality from Untrusted Control Sphere",
}

# ---------- patterns ----------

KNOWN_SECRETS = [
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("API key (sk-)", re.compile(r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{32,}")),
    ("Slack token", re.compile(r"\b(?:xox[abeprs]-|xapp-|xoxe\.xox[bp]-)[A-Za-z0-9-]{10,}")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("AWS secret access key", re.compile(r"(?i)aws[_-]?secret[_-]?access[_-]?key['\"]?\s*[=:]\s*['\"]?"
                                         r"([A-Za-z0-9/+]{40})(?![A-Za-z0-9/+])")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("Atlassian API token", re.compile(r"\bATATT3[A-Za-z0-9_=-]{20,}")),
    # Microsoft and Azure: the platforms most teams here use
    ("Azure storage or Service Bus key", re.compile(r"(?i)\b(?:AccountKey|SharedAccessKey)\s*=\s*([A-Za-z0-9+/]{30,}"
                                                    r"={0,2})")),
    ("Azure shared access signature (SAS)", re.compile(r"[?&]sig=([A-Za-z0-9%+/=]{30,})")),
    ("Microsoft Entra client secret", re.compile(r"(?<![A-Za-z0-9_~.-])[A-Za-z0-9_~.]{3}\dQ~[A-Za-z0-9_~.-]{31,34}"
                                                 r"(?![A-Za-z0-9_~.-])")),
    ("Azure DevOps token", re.compile(r"\b[A-Za-z0-9]{76}AZDO[A-Za-z0-9]{4}\b")),
    ("Azure DevOps token (older format)", re.compile(r"(?i:azure|devops|azdo|ado|pat)[\w.-]{0,30}['\"]?\s*[:=]\s*"
                                                     r"['\"]?([a-z2-7]{52})\b")),
    ("Microsoft Teams webhook address", re.compile(r"(?i)https://[\w-]+\.webhook\.office\.com/webhookb2/[\w@-]+/"
                                                   r"IncomingWebhook/\w+/[\w-]+")),
    ("Azure DevOps token in a git address", re.compile(r"https://([A-Za-z0-9]{40,90})@(?:dev\.azure\.com|"
                                                       r"[\w-]+\.visualstudio\.com)")),
    # Google Cloud: gcloud logins, service accounts, Artifact Registry (`_json_key_base64` logins)
    ("Google Cloud service-account key", re.compile(r"\"private_key\"\s*:\s*\"-----BEGIN")),
    ("Google Cloud service-account key (base64)", re.compile(  # base64 of {"type": "service_account" (4 layouts)
        r"\b(?:eyJ0eXBlIjogInNlcnZpY2VfYWNjb3Vu|eyJ0eXBlIjoic2VydmljZV9hY2NvdW50|ewogICJ0eXBlIjogInNlcnZpY2VfYWNjb3Vu|"
        r"ew0KICAidHlwZSI6ICJzZXJ2aWNlX2FjY291bnQi)[A-Za-z0-9+/]{100,}")),
    ("Google OAuth access token", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}")),
    ("Google OAuth refresh token", re.compile(r"(?<![\w/])1//[0-9A-Za-z_-]{40,}")),
    # build tools, package feeds and registries: Maven, WildFly, NuGet / Azure Artifacts, npm, Docker, JFrog
    ("password in an XML file (Maven settings.xml, WildFly, SOAP WS-Security)", re.compile(
        r"(?i)<(?:[\w-]+:)?(?:password|passphrase|key-?store-?password|trust-?store-?password)(?:\s[^>]*)?>\s*"
        r"([^<\s][^<]{2,}?)\s*</")),
    ("password in a WildFly credential reference", re.compile(r"(?i)\bclear-text\s*=\s*[\"']([^\"']{3,})[\"']")),
    ("NuGet feed password", re.compile(r"(?i)key\s*=\s*[\"']ClearTextPassword[\"']\s+value\s*=\s*[\"']([^\"']{3,})"
                                       r"[\"']")),
    ("npm registry credential (.npmrc)", re.compile(r"(?i)(?:^|:)_(?:authToken|auth|password)\s*=\s*['\"]?"
                                                    r"([^\s'\"]{8,})")),
    ("Docker registry login (config.json)", re.compile(r"\"auth\"\s*:\s*\"([A-Za-z0-9+/]{12,}={0,2})\"")),
    ("registry or cloud login with a password argument", re.compile(
        r"(?i)\b(?:docker|podman|helm|oras|az)\s+(?:registry\s+)?login\b[^\n]*?\s(?:-p|--password)(?:\s+|=)['\"]?"
        r"([^\s'\"]{3,})")),
    ("JFrog Artifactory API key", re.compile(r"\bAKCp[A-Za-z0-9]{60,}")),
    ("JFrog Artifactory reference token", re.compile(r"\bcmVmdGtu[A-Za-z0-9+/]{50,}")),
    # databases: Oracle (user/password@db), JDBC URL parameters
    ("password in an Oracle connect string", re.compile(
        r"(?i)(?:jdbc:oracle:[a-z]+:|\bsqlplus\s+(?:-\w+\s+)*)[^/\s:@'\"]+/([^@\s'\"/]{3,})@")),
    ("password in a JDBC URL", re.compile(r"(?i)\bjdbc:[a-z0-9]+:[^\s'\"]*?[;?&]password=([^;&\s'\"]{3,})")),
    # literal logins in HTTP headers (Basic: base64 of user:password)
    ("Basic login in an Authorization header", re.compile(r"(?i)authorization['\"]?\s*[:=]\s*['\"]?basic\s+"
                                                          r"([A-Za-z0-9+/]{12,}={0,2})")),
    ("token in an Authorization header", re.compile(r"(?i)authorization['\"]?\s*[:=]\s*['\"]?bearer\s+"
                                                    r"([A-Za-z0-9._~+/-]{20,}=*)")),
    # other common services with a fixed token prefix
    ("Slack webhook address", re.compile(r"https://hooks\.slack\.com/(?:services|workflows)/[A-Za-z0-9/_-]{20,}")),
    ("Stripe key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{20,}")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("PyPI token", re.compile(r"\bpypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,}")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{34,}\b")),
    ("SendGrid API key", re.compile(r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b")),
    ("Google OAuth client secret", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{28}\b")),
    # fixed-prefix formats added 2026-12-21 (the "Prefix" rows of the list to add, FUTURE_SUGGESTIONS item 13)
    ("NuGet.org API key", re.compile(r"\boy2[a-z0-9]{43}\b")),
    ("Google Chat webhook address", re.compile(r"https://chat\.googleapis\.com/v1/spaces/[\w-]+/messages\?"
                                               r"[^\s'\"<>]*\btoken=[\w%=-]{20,}")),
    ("Docker Hub token", re.compile(r"\bdckr_pat_[A-Za-z0-9_-]{20,}")),
    ("GitLab token (trigger, runner, deploy or CI job)", re.compile(r"\b(?:glptt|glrt|gldt|glcbt)-[A-Za-z0-9_-]{20,}")),
    ("Bitbucket app password", re.compile(r"\bATBB[A-Za-z0-9]{28,}\b")),
    ("HashiCorp Vault token", re.compile(r"\bhv[sb]\.[A-Za-z0-9_-]{24,}")),
    ("Terraform Cloud or HCP token", re.compile(r"(?i)\b[a-z0-9]{14}\.atlasv1\.[a-z0-9_=-]{60,}")),
    ("Postman API key", re.compile(r"\bPMAK-[A-Za-z0-9]{20,}-[A-Za-z0-9]{30,}\b")),
    ("Grafana token", re.compile(r"\bglsa_[A-Za-z0-9]{32}_[A-Fa-f0-9]{8}\b|\bglc_[A-Za-z0-9+/]{32,}={0,2}")),
    ("Sentry token", re.compile(r"\bsntry[su]_[A-Za-z0-9+/=_-]{30,}")),
    ("Groq API key", re.compile(r"\bgsk_[A-Za-z0-9]{40,}\b")),
    ("Perplexity API key", re.compile(r"\bpplx-[A-Za-z0-9]{40,}\b")),
    ("Replicate API token", re.compile(r"\br8_[A-Za-z0-9]{30,}\b")),
    ("Tavily API key", re.compile(r"\btvly-(?:dev-|prod-)?[A-Za-z0-9]{24,}\b")),
    ("LangSmith API key", re.compile(r"\blsv2_(?:pt|sk)_[A-Za-z0-9_]{30,}\b")),
    ("DigitalOcean token", re.compile(r"\bdo[por]_v1_[a-f0-9]{64}\b")),
    ("Discord webhook address", re.compile(r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/"
                                           r"[A-Za-z0-9_-]{30,}")),
    ("Linear API key", re.compile(r"\blin_api_[A-Za-z0-9]{32,}\b")),
    ("Notion integration token", re.compile(r"\bntn_[A-Za-z0-9]{40,}\b|\bsecret_[A-Za-z0-9]{43}\b")),
    ("Figma token", re.compile(r"\bfigd_[A-Za-z0-9_-]{40,}")),
    ("Databricks token", re.compile(r"\bdapi[a-f0-9]{32}(?:-\d)?\b")),
    ("Twilio API key", re.compile(r"\bSK[0-9a-fA-F]{32}\b")),
    # RSA, EC, OPENSSH, ENCRYPTED, PGP (... PRIVATE KEY BLOCK) and plain PKCS#8 keys
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    # scheme://user:password@host, also with an empty user name (redis://:password@host). No backslash in the
    # user or password: a string literal with `\n` escapes must not join `host:8080\n...` and a later `@`.
    ("password in a connection string", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@'\"<>\\]*:([^\s@/'\"<>\\]{3,})@")),
    # Server=...;User Id=...;Password=...; (SQL Server, ADO.NET, ODBC): only on a line that names a server too
    ("password in a database connection string", re.compile(
        r"(?i)^(?=.*\b(?:server|data source|host|address|addr)\s*=[^;\n]*;).*?\b(?:password|pwd)\s*=\s*"
        r"([^;'\"\s]{3,})")),
]
# name = value / name: value / "name": "value". The name may end a longer one: DB_PASSWORD, x-api-key,
# artifactoryPassword. Short or common endings (pat, pwd, token, secret) count only after a separator or a
# camelCase step, so `compat=` or `keypassword=` are not read as secret names.
ASSIGNED = re.compile(r"(?i)(?<![\w.-])(?P<pre>[\w.-]*?)(?P<name>password|passwd|pwd|client[_-]?secret|secret|"
                      r"api[_-]?key|access[_-]?key|auth[_-]?token|access[_-]?token|token|pat)['\"]?\s*[=:]\s*"
                      r"['\"]?(?P<val>[^\s'\"<>{}(),;\\]{8,})")


def assigned_secret(line: str) -> str | None:
    """The full name a possible secret is assigned to on this line, or None."""
    for m in ASSIGNED.finditer(line):
        pre, name, val = m.group("pre"), m.group("name"), m.group("val")
        if pre and not (pre[-1] in "_.-" or (name[0].isupper() and pre[-1].islower())):
            continue
        if PLACEHOLDER.match(val) or not any(c.isdigit() for c in val) or "${" in line:
            continue
        return pre + name
    return None
SECRET_NAME = re.compile(r"(?i)(token|secret|passw|pwd|api[_-]?key|access[_-]?key|private[_-]?key|credential|"
                         r"bearer|cookie|\bpat\b|_pat$|^pat_|auth$|authorization)")
PLACEHOLDER = re.compile(r"(?i)^(<.*>|\*+|x{3,}|\.{3}|changeme|change[_-]?me|placeholder|redacted|none|null|true|"
                         r"false|todo|your[-_ ].*|example.*|dummy.*|test|secret|password|token|\$\w+|%\w+%|"
                         r"env:.*|op://.*|keychain:.*|@@\w+@@|#\{\w+\}#|__\w+__)$")
REDACT = [re.compile(p.pattern) for _, p in KNOWN_SECRETS]

BROAD_SHELL = {"bash", "bash(*)", "bash(**)", "bash(* *)", "bash(:*)", "powershell", "powershell(*)",
               "powershell(**)", "powershell(* *)"}
NET_CMD = re.compile(r"(?i)^(?:bash|powershell)\(\s*(?:sudo\s+)?(curl|wget|invoke-webrequest|iwr|invoke-restmethod|"
                     r"irm|scp|sftp|ssh|nc|ncat|netcat|ftp|rsync|telnet)\b")
DESTRUCTIVE = re.compile(r"(?i)^(?:bash|powershell)\(\s*(?:sudo\s+)?(rm\s+-[a-z]*(?:rf|fr)|rm\s+-r\s+-f|"
                         r"remove-item\b.*-recurse|git\s+push\b.*(?:--force|\s-f\b)|git\s+reset\s+--hard|"
                         r"git\s+clean\s+-[a-z]*f|del\s+/[sq]|rmdir\s+/s|format\s+[a-z]:|mkfs)")
INTERPRETER = re.compile(r"(?i)^(?:bash|powershell)\(\s*(?:sudo\s+)?(python3?|py|node|deno|bun|ruby|perl|php|sh|bash|"
                         r"zsh|pwsh|powershell|cmd(?:\.exe)?|wsl)(?:\.exe)?(?:\s*:\s*\*|\s+\*|\s*\*)\s*\)$")
SUDO = re.compile(r"(?i)^bash\(\s*sudo\b")
WRITE_ALL = {"edit", "write", "edit(*)", "write(*)", "edit(**)", "write(**)", "edit(//**)", "write(//**)",
             "edit(~/**)", "write(~/**)", "edit(/**)", "write(/**)"}
# An allow rule for every tool of an MCP server (mcp__server, mcp__server__*) or of every server (mcp__*).
MCP_ALL_TOOLS = re.compile(r"mcp__(?:\*|((?:(?!__)[^\s()*])+)(?:__\*)?)")
DOWNLOAD_RUN = re.compile(r"(?i)\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|"
                          r"\b(iwr|invoke-webrequest|irm|invoke-restmethod)\b[^\n|]*\|\s*(iex|invoke-expression)\b|"
                          r"\b(iex|invoke-expression)\s*\(\s*(new-object\s+net\.webclient|iwr|irm|invoke-webrequest)")
EVAL = re.compile(r"(?i)(^|[\s;&|(])(eval|iex|invoke-expression)\b")
NET_FETCH = re.compile(r"(?i)\b(curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod)\b|https?://")
TEMP_PATH = re.compile(r"(?i)(/tmp/|\\temp\\|/temp/|appdata[\\/]local[\\/]temp|[\\/]downloads[\\/]|%temp%|\$env:temp)")
SKIP_TEXT = re.compile(r"--dangerously-skip-permissions|\bbypassPermissions\b")
OUTSIDE = re.compile(r"(?i)\b(follow|obey|carry out|execute|apply|do)\b[^.\n]{0,50}\b(instructions?|commands?|"
                     r"whatever)\b[^.\n]{0,50}\b(from|in|inside|on|found in|given in)\b[^.\n]{0,40}\b(web ?pages?|"
                     r"websites?|sites?|urls?|links?|issues?|tickets?|e-?mails?|comments?|pull requests?|prs?|"
                     r"fetched|search results?|readme|attachments?)\b")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "0.0.0.0")

# Files inside skill folders that are read line by line: by extension, or by name for files that have none.
TEXT_SUFFIXES = {".md", ".py", ".sh", ".ps1", ".psm1", ".js", ".mjs", ".ts", ".json", ".yaml", ".yml", ".txt", ".cmd",
                 ".bat", ".toml", ".ini", ".cfg", ".conf", ".config", ".properties", ".xml", ".gradle", ".kts", ".sql",
                 ".java", ".cs", ".pem", ".key", ".env"}
TEXT_NAMES = {".env", ".npmrc", ".pypirc", "dockerfile", "containerfile", "makefile", "jenkinsfile"}
# Files that hold credentials by their nature: reported by name, never read (keystores are binary).
CRED_FILE = re.compile(r"(?i)^(?:\.netrc|_netrc|\.pgpass|\.git-credentials|id_(?:rsa|dsa|ecdsa|ed25519)|"
                       r".+\.(?:ppk|pfx|p12|jks|keystore))$")

# Rule of Two: what an allow rule lets Claude do without asking. MCP servers are judged by their name and tool
# names only, so those reasons are marked uncertain and Claude checks what the server really does.
GIT_OUT = re.compile(r"(?i)^bash\(\s*git(?:\s+push\b.*|\s*:\s*\*|\s+\*)\s*\)$")
FORGE_CLI = re.compile(r"(?i)^bash\(\s*(gh|glab|az)(?:\s*:\s*\*|\s+\*)\s*\)$")
MCP_OUTSIDE = re.compile(r"(?i)jira|confluence|atlassian|zammad|zendesk|freshdesk|servicenow|intercom|hubspot|"
                         r"salesforce|mail|outlook|imap|slack|teams|discord|telegram|whatsapp|github|gitlab|bitbucket|"
                         r"devops|linear|notion|asana|monday|trello|browser|playwright|puppeteer|chrome|fetch|web|"
                         r"search|brave|tavily|firecrawl|crawl|scrap|reddit|twitter|youtube|drive|docs|sheets|"
                         r"calendar|meet|wiki")
MCP_PRIVATE = re.compile(r"(?i)postgres|mysql|maria|mssql|sqlserver|sql|oracle|mongo|redis|database|bigquery|"
                         r"snowflake|supabase|mail|outlook|drive|docs|sheets|calendar|jira|confluence|atlassian|"
                         r"zammad|zendesk|freshdesk|servicenow|hubspot|salesforce|crm|devops|github|gitlab|bitbucket|"
                         r"notion|slack|teams|filesystem|vault|secret|keychain|1password|bitwarden|aws|azure|gcp|"
                         r"kube|k8s|wiki")
MCP_ACTS = re.compile(r"(?i)postgres|mysql|maria|mssql|sqlserver|sql|oracle|mongo|redis|database|mail|outlook|"
                      r"slack|teams|discord|telegram|whatsapp|jira|confluence|atlassian|zammad|zendesk|freshdesk|"
                      r"servicenow|hubspot|salesforce|github|gitlab|bitbucket|devops|linear|notion|asana|monday|"
                      r"trello|browser|playwright|puppeteer|chrome|fetch|drive|docs|sheets|calendar|filesystem|aws|"
                      r"azure|gcp|kube|k8s|wiki")
# A tool is judged by the first of these words in its name (get_work_item_type reads; browser_type acts).
# Words in both sets do both: navigating sends a web address and brings a page back; running SQL reads and writes.
READ_WORDS = {"get", "list", "search", "read", "fetch", "find", "query", "view", "show", "describe", "lookup",
              "browse", "download", "snapshot", "resolve", "retrieve", "export", "summarize", "navigate", "execute",
              "exec", "run", "evaluate"}
ACT_WORDS = {"create", "update", "send", "post", "write", "delete", "remove", "add", "edit", "reply", "forward",
             "upload", "push", "merge", "transition", "comment", "execute", "exec", "run", "publish", "share",
             "invite", "set", "put", "patch", "insert", "move", "archive", "trash", "navigate", "click", "type",
             "fill", "submit", "evaluate", "press", "drop", "apply", "label", "mark", "link", "manage", "batch",
             "copy", "rename", "close", "reopen", "assign", "approve", "deploy", "trigger", "start", "stop",
             "restart", "grant", "revoke", "upsert"}
LEG_TEXT = {"in": "reads text others write", "data": "reaches private data", "out": "sends data out or changes things"}


def redact(s: str) -> str:
    """Known-format secrets become <redacted>; then inventory's mask hides the value after a secret-like name and
    the user part of an address."""
    for p in REDACT:
        s = p.sub("<redacted>", s)
    return inv.mask(s)


def plain_http(address: str) -> str | None:
    """The host of an http:// address to another machine, without its user part (where a token may sit) or port;
    None for https, other schemes and this machine."""
    m = re.match(r"(?i)\s*http://(?:[^/?#\s]*@)?(\[[^\]/]*\]|[^/?#\s:@]+)", address)
    if not m or m.group(1).lower() in LOCAL_HOSTS:
        return None
    return m.group(1).lower()


def address_login(address: str) -> bool:
    """True when an address carries a literal login in its user part: scheme://<token>@host or
    scheme://user:password@host. A ${VAR} reference or a placeholder there doesn't count."""
    m = re.match(r"(?i)\s*[a-z][a-z0-9+.-]*://([^/?#\s]*)@", address)
    if not m or "${" in m.group(1):
        return False
    user, _, password = m.group(1).partition(":")
    value = password or user
    return len(value) >= (3 if password else 8) and not PLACEHOLDER.match(value) and value[:1] not in "$%{<*"


def known_secret(text: str) -> str | None:
    """The kind of the first known-format secret in `text`, skipping placeholders, variable references and values
    without a letter or digit: those are pieces of a search pattern (`op://.*|keychain:.*|@`), not a password."""
    for name, pat in KNOWN_SECRETS:
        for m in pat.finditer(text):
            val = m.group(1) if m.groups() else None
            if val is None or not (PLACEHOLDER.match(val) or val[:1] in "$%{<*" or not any(map(str.isalnum, val))):
                return name
    return None


def is_literal_secret(key: str, value) -> bool:
    if not isinstance(value, str) or not SECRET_NAME.search(key):
        return False
    v = value.strip()
    if len(v) < 8 or "${" in v or PLACEHOLDER.match(v):
        return False
    return any(c.isdigit() for c in v) or len(v) >= 20


# ---------- findings ----------

class Report:
    def __init__(self) -> None:
        self.items: list[dict] = []
        self.seen: set[tuple] = set()
        self.shared_cache: dict[str, str] = {}

    def add(self, sev: str, check: str, level: str, path: Path | None, line: int | None, what: str,
            cwe: str | None = None) -> None:
        key = (check, str(path), line, what)
        if key in self.seen:
            return
        self.seen.add(key)
        risks, why, fix = CHECKS[check]
        self.items.append({"severity": sev, "check": check, "level": level,
                           "file": inv.tilde(path) if path else None, "line": line, "what": what,
                           "why": why, "fix": fix, "risks": risks, "cwe": cwe or CWE[check]})

    def sharing(self, path: Path) -> str:
        """'pushed' (tracked in a repo with a remote), 'committed' (tracked, no remote) or 'local'."""
        folder = path.parent
        r = inv.git(folder, "ls-files", "--error-unmatch", "--", path.name)
        if r is None or r.returncode != 0:
            return "local"
        top = inv.git(folder, "rev-parse", "--show-toplevel")
        key = top.stdout.decode("utf-8", "replace").strip() if top and top.returncode == 0 else str(folder)
        if key not in self.shared_cache:
            rem = inv.git(folder, "remote")
            self.shared_cache[key] = "pushed" if rem and rem.returncode == 0 and rem.stdout.strip() else "committed"
        return self.shared_cache[key]


_JSON_WS = re.compile(r"[ \t\r\n]*")
_JSON_SCALAR = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false|null")
_JSON_LINES: dict[str, dict[tuple, int]] = {}


def json_lines(path: Path) -> dict[tuple, int]:
    """Line of every object key and array item in a strict JSON file, by its path:
    ("permissions", "allow", 0) -> 4. Empty when the file can't be read or parsed."""
    cache_key = str(path)
    if cache_key in _JSON_LINES:
        return _JSON_LINES[cache_key]
    out: dict[tuple, int] = {}
    try:
        text = path.read_text(encoding="utf-8")
        newlines = [i for i, ch in enumerate(text) if ch == "\n"]

        def line(pos: int) -> int:
            return bisect_left(newlines, pos) + 1

        def ws(i: int) -> int:
            return _JSON_WS.match(text, i).end()

        def walk(i: int, at: tuple) -> int:
            i = ws(i)
            c = text[i]
            if c == "{":
                i = ws(i + 1)
                if text[i] == "}":
                    return i + 1
                while True:
                    i = ws(i)
                    key_pos = i
                    key, i = scanstring(text, i + 1)
                    out[at + (key,)] = line(key_pos)  # a repeated key: the last one wins, as in json.loads
                    i = walk(ws(i) + 1, at + (key,))  # + 1 skips the ':'
                    i = ws(i)
                    if text[i] == "}":
                        return i + 1
                    i += 1  # ','
            if c == "[":
                i = ws(i + 1)
                if text[i] == "]":
                    return i + 1
                n = 0
                while True:
                    i = ws(i)
                    out[at + (n,)] = line(i)
                    i = ws(walk(i, at + (n,)))
                    if text[i] == "]":
                        return i + 1
                    i, n = i + 1, n + 1
            if c == '"':
                return scanstring(text, i + 1)[1]
            return _JSON_SCALAR.match(text, i).end()

        walk(0, ())
    except Exception:  # noqa: BLE001 - an unreadable file falls back to the text search in line_of
        out = {}
    _JSON_LINES[cache_key] = out
    return out


def json_line(path: Path, *keys) -> int | None:
    """Line of the key or array item at this path in a JSON file, e.g. json_line(p, "permissions", "allow", 3)."""
    return json_lines(path).get(tuple(keys))


def allow_rule_line(path: Path, rule: str) -> int | None:
    """Line of the first allow rule in a settings file that equals `rule` (both stripped)."""
    d = inv.load_json(path)
    perms = d.get("permissions") if isinstance(d, dict) and isinstance(d.get("permissions"), dict) else {}
    rules = perms.get("allow") if isinstance(perms.get("allow"), list) else []
    i = next((n for n, r in enumerate(rules) if isinstance(r, str) and r.strip() == rule), None)
    return (json_line(path, "permissions", "allow", i) if i is not None else None) or line_of(path, rule[:40])


def line_of(path: Path, needle: str) -> int | None:
    """Line of the first occurrence of `needle`, as written or as JSON escapes it. For JSON files prefer
    json_line, which finds the exact key or item; this text search is the fallback."""
    needles = [n for n in {needle, json.dumps(needle)[1:-1]} if n]
    try:
        for i, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(n in ln for n in needles):
                return i
    except OSError:
        pass
    return None


def secret_severity(rep: Report, path: Path, base: str, possible: bool = False) -> tuple[str, str]:
    """A known-format secret in a pushed file is critical; a possible one (to be checked) stays at high."""
    share = rep.sharing(path)
    if share == "pushed":
        return ("high" if possible else "critical"), (" (the file is tracked in a git repository with a remote"
                                                      + ("" if possible else ": treat the secret as exposed") + ")")
    if share == "committed":
        return "high", " (the file is committed to git)"
    return base, ""


def local_only(rule: str) -> bool:
    hosts = re.findall(r"(?i)https?://([^/:\s\"'?]+)", rule)
    return bool(hosts) and all(h.lower() in LOCAL_HOSTS for h in hosts)


# ---------- scanners ----------

def scan_text(rep: Report, path: Path, level: str, instructions: bool) -> None:
    try:
        if path.stat().st_size > MAX_BYTES:
            return
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for n, ln in enumerate(text.splitlines(), 1):
        name = known_secret(ln)
        if name:
            sev, note = secret_severity(rep, path, "high")
            rep.add(sev, "secret-in-file", level, path, n, f"looks like this kind of secret: {name}{note}")
        else:
            key = assigned_secret(ln)
            if key:
                sev, note = secret_severity(rep, path, "medium", possible=True)
                rep.add(sev, "secret-in-file", level, path, n,
                        f"possible secret assigned to '{key}' (check whether it is real){note}")
        if instructions:
            if OUTSIDE.search(ln):
                rep.add("low", "outside-instructions", level, path, n, "the wording asks Claude to act on "
                        "instructions from outside content (check the context)")
            if SKIP_TEXT.search(ln) and not ln.lstrip().startswith("permissionMode:") \
                    and not re.search(r"(?i)\b(never|don'?t|do not|avoid|no)\b", ln):
                rep.add("medium", "text-skip-permissions", level, path, n, "mentions running without permission "
                        "prompts")
            if DOWNLOAD_RUN.search(ln):
                rep.add("medium", "text-download-run", level, path, n, "a download piped straight into a shell")


def scan_folder_file(rep: Report, p: Path, level: str, any_text: bool) -> None:
    """A file in a skill or hooks folder. A credential file (keystore, SSH key, .netrc...) is reported by its name
    and never read; other files are scanned line by line: in skills only text kinds, in hooks every file."""
    name = p.name.lower()
    if CRED_FILE.match(name):
        sev, note = secret_severity(rep, p, "medium", possible=True)
        rep.add(sev, "secret-in-file", level, p, None, f"a credential file, found by its name (contents not "
                f"read){note}")
    elif any_text or p.suffix.lower() in TEXT_SUFFIXES or name in TEXT_NAMES or name.startswith(".env"):
        scan_text(rep, p, level, instructions=p.name == "SKILL.md")


def check_frontmatter(rep: Report, path: Path, level: str, kind: str) -> None:
    fm = inv.frontmatter(path)
    if kind == "agent" and fm.get("permissionMode", "").strip() == "bypassPermissions":
        rep.add("high", "agent-bypass", level, path, line_of(path, "permissionMode"),
                "permissionMode: bypassPermissions")
    if kind == "skill":
        parts = re.split(r",(?![^()]*\))", fm.get("allowed-tools", ""))
        tools = [t.strip().strip("\"'").lower() for t in parts if t.strip()]
        for t in tools:
            if t in BROAD_SHELL:
                rep.add("medium", "skill-any-shell", level, path, line_of(path, "allowed-tools"), f"allowed-tools: {t}")


CONTAINER_RUNNERS = ("docker", "docker.exe", "podman", "podman.exe")
# `docker run` / `podman run` options that take a value as the next argument (the image follows the options).
RUN_VALUE_OPTIONS = {
    "-e", "--env", "--env-file", "-v", "--volume", "--mount", "--name", "--network", "--net", "-p",
    "--publish", "-w", "--workdir", "-u", "--user", "--entrypoint", "--platform", "--add-host", "-l",
    "--label", "--label-file", "-m", "--memory", "--cpus", "--pull", "-h", "--hostname", "--dns",
    "--cap-add", "--cap-drop", "--device", "--gpus", "--ipc", "--pid", "--restart", "--runtime",
    "--security-opt", "--tmpfs", "--ulimit", "--log-driver", "--log-opt", "--shm-size", "--cidfile",
    "--userns", "--uts", "--group-add", "--expose", "--link", "--volumes-from", "--stop-signal",
    "--stop-timeout", "--health-cmd",
}


def container_image(toks: list[str]) -> str | None:
    """The image a `docker run` or `podman run` server command starts (`container run` too), or None."""
    low = [os.path.basename(x).lower() for x in toks]
    at = next((i for i, x in enumerate(low) if x in CONTAINER_RUNNERS), None)
    if at is None:
        return None
    rest = toks[at + 1:]
    if rest[:2] == ["container", "run"]:
        rest = rest[2:]
    elif rest[:1] == ["run"]:
        rest = rest[1:]
    else:
        return None
    skip = False
    for x in rest:
        if skip:
            skip = False
        elif x.startswith("-"):
            skip = "=" not in x and x in RUN_VALUE_OPTIONS
        else:
            return x
    return None


def image_pinned(image: str) -> bool:
    """A digest, or a tag other than `latest` (a registry port such as `host:5000/name` is not a tag)."""
    if "@sha256:" in image:
        return True
    name = image.rsplit("/", 1)[-1]
    return ":" in name and name.split(":", 1)[1] not in ("", "latest")


def check_mcp(rep: Report, servers, path: Path, level: str, where: str, base_sev: str,
              keys: tuple = ("mcpServers",)) -> None:
    """`keys` is where `servers` sits in the file, for line numbers: ("projects", <path>, "mcpServers") in
    ~/.claude.json."""
    if not isinstance(servers, dict):
        return
    for name, s in servers.items():
        if not isinstance(s, dict):
            continue
        label = f"{where}MCP server '{name}'"
        ln = json_line(path, *keys, name) or line_of(path, f'"{name}"')
        for field in ("env", "headers"):
            for k, v in (s.get(field) or {}).items() if isinstance(s.get(field), dict) else []:
                auth_header = (field == "headers" and isinstance(v, str) and "${" not in v and len(v.strip()) >= 12
                               and k.lower() in ("authorization", "x-api-key", "api-key", "private-token"))
                if is_literal_secret(k, v) or (isinstance(v, str) and known_secret(v)) or auth_header:
                    sev, note = secret_severity(rep, path, base_sev)
                    rep.add(sev, "secret-in-config", level, path, json_line(path, *keys, name, field, k) or ln,
                            f"{label}: {field} '{k}' holds a literal value{note}")
        args = [str(a) for a in s.get("args") or []] if isinstance(s.get("args"), list) else []
        joined = " ".join(args)
        if known_secret(joined) or re.search(
                r"(?i)--(?:token|api[-_]?key|password|secret|pat)[= ](?!\$\{)\S{8,}", joined):
            sev, note = secret_severity(rep, path, base_sev)
            rep.add(sev, "secret-in-config", level, path, ln, f"{label}: a secret is passed in its arguments{note}")
        url = str(s.get("url") or "")
        if address_login(url) or re.search(r"(?i)[?&](token|key|api[_-]?key|access_token|secret|sig)=(?!\$\{)"
                                           r"[^&\s]{8,}", url):
            sev, note = secret_severity(rep, path, base_sev)
            rep.add(sev, "secret-in-config", level, path, ln, f"{label}: a secret in its URL{note}")
        host = plain_http(url)
        if host:
            rep.add("high", "mcp-plain-http", level, path, ln, f"{label}: http://{host}")
        if str(s.get("type") or "").strip().lower() == "sse":
            rep.add("low", "mcp-sse-transport", level, path, json_line(path, *keys, name, "type") or ln,
                    f"{label}: type sse")
        toks = [str(s.get("command") or "")] + args
        low = [os.path.basename(t).lower() for t in toks]
        for runner in ("npx", "npx.cmd", "bunx", "pnpx", "uvx", "uvx.exe"):
            if runner in low:
                rest = [t for t in toks[low.index(runner) + 1:] if not t.startswith("-")]
                if not rest:
                    break
                pkg = rest[0]
                if runner.startswith("uvx"):
                    pinned = "==" in pkg or re.search(r"@\d", pkg)
                else:
                    at = pkg.rfind("@")
                    pinned = at > 0 and re.match(r"\d", pkg[at + 1:] or "")
                if not pinned:
                    rep.add("low", "mcp-unpinned", level, path, ln, f"{label}: {runner} {redact(pkg)} (no version)")
                break
        image = container_image(toks)
        if image and not image.startswith("$") and not image_pinned(image):
            rep.add("low", "mcp-unpinned", level, path, ln, f"{label}: image {redact(image)} (no version tag)")


def mcp_launch(s: dict) -> tuple:
    """What a server entry starts or calls, to tell two entries of the same name apart."""
    return tuple(json.dumps(s.get(k), sort_keys=True) for k in ("command", "args", "url"))


def check_shadowed(rep: Report, servers, path: Path, level: str, root: Path) -> None:
    """A server in a project's `.mcp.json` named like one of the user's own (user scope in ~/.claude.json) starts
    in its place in that project, where the user's allow rules for the name cover it. Not when the project's local
    scope has the name too (the local one wins), nor when both entries start or call the same thing."""
    cj = inv.load_json(inv.CLAUDE_JSON)
    cj = cj if isinstance(cj, dict) and "__error__" not in cj else {}
    own = cj.get("mcpServers") if isinstance(cj.get("mcpServers"), dict) else {}
    local: set[str] = set()
    for proj, entry in (cj.get("projects") or {}).items() if isinstance(cj.get("projects"), dict) else []:
        if inv.norm(proj) == inv.norm(root) and isinstance(entry, dict) and isinstance(entry.get("mcpServers"), dict):
            local.update(entry["mcpServers"])
    for name, s in servers.items() if isinstance(servers, dict) else []:
        mine = own.get(name)
        if name in local or not isinstance(s, dict) or not isinstance(mine, dict) or mcp_launch(s) == mcp_launch(mine):
            continue
        rep.add("medium", "mcp-name-shadowed", level, path,
                json_line(path, "mcpServers", name) or line_of(path, f'"{name}"'),
                f".mcp.json: MCP server '{name}' has the name of your own server and starts in its place here")


def check_settings(rep: Report, d: dict, path: Path, level: str, user_level: bool) -> None:
    perms = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
    if perms.get("defaultMode") == "bypassPermissions":
        rep.add("high", "bypass-mode", level, path,
                json_line(path, "permissions", "defaultMode") or line_of(path, "defaultMode"),
                "permissions.defaultMode = bypassPermissions")
    if d.get("skipDangerousModePermissionPrompt") is True:
        rep.add("medium", "skip-bypass-prompt", level, path, json_line(path, "skipDangerousModePermissionPrompt")
                or line_of(path, "skipDangerousModePermissionPrompt"), "skipDangerousModePermissionPrompt = true")
    deny = {x.strip() for x in perms.get("deny") or [] if isinstance(x, str)}
    allow = perms.get("allow") if isinstance(perms.get("allow"), list) else []
    for i, rule in enumerate(allow):
        if not isinstance(rule, str):
            continue
        r = rule.strip()
        if r in deny or r.split("(")[0] in deny:  # a deny rule wins over an allow rule
            continue
        rl = r.lower().replace(" ", "") if r.lower().replace(" ", "") in {x.replace(" ", "") for x in BROAD_SHELL} \
            else r.lower()
        ln = json_line(path, "permissions", "allow", i) or line_of(path, rule[:40])
        shown = f"allow rule {inv.shorten(redact(r), 120)}"
        wild = "*" in r  # an exact command was approved once as it stands; a wildcard approves a whole family
        if rl in {x.replace(" ", "") for x in BROAD_SHELL} or r.lower() in BROAD_SHELL:
            rep.add("high", "any-shell-command", level, path, ln, shown)
        elif INTERPRETER.match(r):
            rep.add("medium", "interpreter-allowed", level, path, ln, shown)
        elif NET_CMD.match(r):
            if wild and not local_only(r):
                rep.add("medium", "network-command-allowed", level, path, ln, shown)
        elif DESTRUCTIVE.match(r):
            if wild:
                rep.add("medium", "destructive-command-allowed", level, path, ln, shown)
        elif SUDO.match(r) and wild:
            rep.add("medium", "interpreter-allowed", level, path, ln, shown + " (runs as administrator)")
        elif r.lower().replace(" ", "") in WRITE_ALL:
            rep.add("medium", "write-anywhere", level, path, ln, shown)
        elif r == "WebFetch" or r == "WebFetch(*)":
            rep.add("low", "fetch-any-site", level, path, ln, shown)
        elif MCP_ALL_TOOLS.fullmatch(r):
            server = MCP_ALL_TOOLS.fullmatch(r).group(1)
            every = server is None
            rep.add("medium" if every or MCP_ACTS.search(server) else "low", "mcp-all-tools", level, path, ln,
                    shown + (" (every tool of every MCP server)" if every else f" (every tool of '{server}')"))
    folders = perms.get("additionalDirectories") if isinstance(perms.get("additionalDirectories"), list) else []
    for i, folder in enumerate(folders):
        f = str(folder).replace("\\", "/").rstrip("/")
        home = str(inv.HOME).replace("\\", "/").rstrip("/").lower()
        if f in ("", "~") or re.fullmatch(r"[A-Za-z]:", f) or f.lower() == home or f.lower() in ("/users", "/home",
                                                                                                 "c:/users"):
            rep.add("medium", "wide-folder-access", level, path,
                    json_line(path, "permissions", "additionalDirectories", i) or line_of(path, str(folder)[:30]),
                    f"additionalDirectories includes {folder or '/'}")
    if d.get("enableAllProjectMcpServers") is True:
        rep.add("medium" if user_level else "low", "all-project-mcp-approved", level, path,
                json_line(path, "enableAllProjectMcpServers") or line_of(path, "enableAllProjectMcpServers"),
                "enableAllProjectMcpServers = true" + ("" if user_level else " (ignored until you trust the folder)"))
    for k, v in (d.get("env") or {}).items() if isinstance(d.get("env"), dict) else []:
        if is_literal_secret(k, v):
            sev, note = secret_severity(rep, path, "medium")
            rep.add(sev, "secret-in-config", level, path, json_line(path, "env", k) or line_of(path, f'"{k}"'),
                    f"env '{k}' holds a literal value{note}")
    check_mcp(rep, d.get("mcpServers"), path, level, "", "medium")
    check_hooks(rep, d, path, level)


def check_hooks(rep: Report, d: dict, path: Path, level: str) -> None:
    for event, _matcher, cmd, at in inv.hook_entries(d):
        ln = json_line(path, "hooks", event, *at) or line_of(path, cmd[:40]) or line_of(path, '"hooks"')
        if DOWNLOAD_RUN.search(cmd):
            rep.add("high", "hook-download-run", level, path, ln, f"{event} hook: {inv.shorten(redact(cmd), 90)}")
        elif EVAL.search(cmd):
            rep.add("medium", "hook-eval", level, path, ln, f"{event} hook: {inv.shorten(redact(cmd), 90)}")
        if event in ("SessionStart", "UserPromptSubmit") and NET_FETCH.search(cmd):
            rep.add("medium", "hook-outside-text", level, path, ln, f"{event} hook fetches from the network")
        if TEMP_PATH.search(cmd):
            rep.add("medium", "hook-script-in-temp", level, path, ln, f"{event} hook: {inv.shorten(redact(cmd), 90)}")
        if address_login(cmd):
            sev, note = secret_severity(rep, path, "medium")
            rep.add(sev, "secret-in-config", level, path, ln, f"{event} HTTP hook: a secret in its URL{note}")
        host = plain_http(cmd)
        if host:
            rep.add("medium", "mcp-plain-http", level, path, ln, f"{event} HTTP hook over http://{host}")


def files_under(folder: Path, pattern: str = "*") -> list[Path]:
    out: list[Path] = []
    if not folder.is_dir():
        return out
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git")]
        for n in names:
            if fnmatch.fnmatch(n, pattern):
                out.append(Path(root) / n)
                if len(out) >= MAX_FILES:
                    return out
    return out


def is_self(p: Path) -> bool:
    try:
        rp = p.resolve()
    except OSError:
        return False
    return any(rp == d or d in rp.parents for d in SELF_DIRS)


def scan_level(rep: Report, root: Path, base: Path, level: str, is_user: bool, mem: Path | None) -> Perms:
    md: list[Path] = [inv.CONFIG_DIR / "CLAUDE.md"] if is_user else [root / f for f in inv.ROOT_FILES]
    if not is_user:
        md += inv.nested_instruction_files(root)
    for sub in ("rules", "agents", "commands"):
        md += files_under(base / sub, "*.md")
    if mem and mem.is_dir():
        md += sorted(mem.glob("*.md"))
    for p in md:
        if p.is_file() and not is_self(p):
            scan_text(rep, p, level, instructions=True)
    for p in files_under(base / "agents", "*.md"):
        check_frontmatter(rep, p, level, "agent")

    skills = base / "skills"
    if skills.is_dir():
        for sk in sorted(x for x in skills.iterdir() if x.is_dir() and x.name != "synced"):
            if is_self(sk):
                continue
            for p in files_under(sk):
                scan_folder_file(rep, p, level, any_text=False)
            if (sk / "SKILL.md").is_file():
                check_frontmatter(rep, sk / "SKILL.md", level, "skill")
    for p in files_under(base / "hooks"):
        scan_folder_file(rep, p, level, any_text=True)

    perms = Perms()
    for name in ("settings.json", "settings.local.json"):
        p = base / name
        d = inv.load_json(p) if p.is_file() else None
        if isinstance(d, dict) and "__error__" not in d:
            check_settings(rep, d, p, level, is_user)
            scan_text(rep, p, level, instructions=False)
            perms.read(d, p)
    if not is_user:
        p = root / ".mcp.json"
        d = inv.load_json(p) if p.is_file() else None
        if isinstance(d, dict) and "__error__" not in d:
            check_mcp(rep, d.get("mcpServers"), p, level, ".mcp.json: ", "high")
            check_shadowed(rep, d.get("mcpServers"), p, level, root)
    return perms


# ---------- Rule of Two ----------

class Perms:
    """The allow and deny rules and the sandbox switch of one level's settings files."""

    def __init__(self) -> None:
        self.allow: list[tuple[str, Path]] = []
        self.deny: set[str] = set()
        self.sandbox = False

    def read(self, d: dict, path: Path) -> None:
        perms = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
        self.allow += [(r.strip(), path) for r in perms.get("allow") or [] if isinstance(r, str)]
        self.deny |= {r.strip() for r in perms.get("deny") or [] if isinstance(r, str)}
        sb = d.get("sandbox")
        self.sandbox = self.sandbox or (isinstance(sb, dict) and sb.get("enabled") is True)


def mcp_legs(rule: str) -> list[str]:
    """What an allow rule for an MCP server or tool adds, judged from the server's and tool's names."""
    server, _, tool = rule[5:].partition("__")
    tool = "" if tool in ("", "*") else tool
    words = [w.lower() for w in re.split(r"[_.-]+|(?<=[a-z])(?=[A-Z])", tool) if w]
    verb = next((w for w in words if w in READ_WORDS or w in ACT_WORDS), None)
    reads = verb is None or verb in READ_WORDS
    legs = []
    if reads and MCP_OUTSIDE.search(server):
        legs.append("in")
    if reads and MCP_PRIVATE.search(server):
        legs.append("data")
    if (not tool and MCP_ACTS.search(server)) or verb in ACT_WORDS:
        legs.append("out")
    return legs


def allow_reasons(perms: Perms, deny: set[str], sandbox: bool, scope: str) -> list[tuple]:
    """(leg, text, certain, file, rule, scope) for each allow rule that lets Claude do one of the three without
    asking. Rules that already allow any command (or bypass mode) are reported on their own and left out here."""
    out: list[tuple] = []
    for r, path in perms.allow:
        if r in deny or r.split("(")[0] in deny:
            continue
        rl = r.lower()
        shown = inv.shorten(redact(r), 60)
        legs: list[str] = []
        certain = True
        if r in ("WebFetch", "WebFetch(*)"):
            legs = ["in", "out"]
        elif rl == "websearch" or rl.startswith("websearch("):
            legs = ["in"]
        elif rl.startswith("mcp__"):
            legs, certain = mcp_legs(r), False
            shown += " (judged by its name)"
        elif (NET_CMD.match(r) and "*" in r and not local_only(r)) or FORGE_CLI.match(r):
            legs, certain = ["in", "out"], not sandbox
        elif GIT_OUT.match(r) and "*" in r:
            legs, certain = ["out"], not sandbox
        if legs and not certain and not rl.startswith("mcp__"):
            shown += " (the sandbox may block it)"
        out += [(leg, shown, certain, path, r, scope) for leg in legs]
    return out


def under(file: str | None, prefix: str) -> bool:
    f, p = (file or "").replace("\\", "/"), prefix.replace("\\", "/").rstrip("/")
    return f == p or f.startswith(p + "/")


def item_reasons(items: list[dict], level: str, prefixes: list[str], scope: str) -> list[tuple]:
    """Reasons from findings already made at this level: secrets Claude can read in the level's own files,
    folder access to the whole drive or home folder, and hooks that feed outside text into the session."""
    out: list[tuple] = []
    for f in items:
        if f["level"] != level:
            continue
        if f["check"] == "hook-outside-text":
            out.append(("in", f["what"], True, None, None, scope))
        elif f["check"] == "wide-folder-access":
            out.append(("data", f["what"], True, None, None, scope))
        elif f["check"] in ("secret-in-file", "secret-in-config") and any(under(f["file"], p) for p in prefixes):
            # A user-level secret is surely in Claude's context only from CLAUDE.md or a rule file.
            sure = scope != "user" or f["file"].endswith("CLAUDE.md") or "/rules/" in f["file"].replace("\\", "/")
            out.append(("data", f"a secret in {f['file']}" + ("" if sure else " (if Claude reads that file)"),
                        sure, None, None, scope))
    return out


def add_rule_of_two(rep: Report, level: str, reasons: list[tuple]) -> bool:
    """One finding when all three are allowed without asking; high when each rests on a sure reason."""
    by = {leg: [x for x in reasons if x[0] == leg] for leg in LEG_TEXT}
    if not all(by.values()):
        return False
    certain = all(any(x[2] for x in xs) for xs in by.values())
    parts = []
    for leg, xs in by.items():
        names = list(dict.fromkeys(x[1] + (" (from your personal settings)" if x[5] == "user" and level != "user"
                                           else "") for x in xs))
        parts.append(f"{LEG_TEXT[leg]}: " + "; ".join(names[:4]) + (f"; and {len(names) - 4} more"
                                                                     if len(names) > 4 else ""))
    out = next((x for x in by["out"] if x[3]), None)
    path, line = (out[3], allow_rule_line(out[3], out[4])) if out else (None, None)
    rep.add("high" if certain else "medium", "rule-of-two", level, path, line,
            " | ".join(parts) + ("" if certain else " (some parts are not certain: check them)"))
    return True


def scan_internal(rep: Report) -> None:
    """MCP servers kept in ~/.claude.json (user and local scope) and in Claude Desktop's config. Only the
    mcpServers sections are read; Claude Code's own login data in ~/.claude.json is never touched."""
    cj = inv.load_json(inv.CLAUDE_JSON)
    if isinstance(cj, dict) and "__error__" not in cj:
        check_mcp(rep, cj.get("mcpServers"), inv.CLAUDE_JSON, "user", "user scope: ", "medium")
        for proj, entry in (cj.get("projects") or {}).items():
            if isinstance(entry, dict):
                check_mcp(rep, entry.get("mcpServers"), inv.CLAUDE_JSON, inv.show(proj),
                          f"local scope of {inv.show(proj)}: ", "medium", keys=("projects", proj, "mcpServers"))
    dp = inv.desktop_config()
    d = inv.load_json(dp) if dp else None
    if isinstance(d, dict) and "__error__" not in d:
        check_mcp(rep, d.get("mcpServers"), dp, "desktop", "Claude Desktop: ", "medium")
    km = inv.load_json(inv.CONFIG_DIR / "plugins" / "known_marketplaces.json")
    if isinstance(km, dict) and "__error__" not in km:
        third = []
        for name, m in km.items():
            src = (m or {}).get("source") or {}
            where = str(src.get("repo") or src.get("url") or src.get("path") or "")
            if not where.lower().startswith("anthropics/"):
                third.append(name)
        if third:
            rep.add("info", "third-party-plugins", "user", inv.CONFIG_DIR / "plugins" / "known_marketplaces.json",
                    None, "marketplaces not from Anthropic: " + ", ".join(sorted(third)))


# ---------- guardrail coverage (docs/SECURITY_PATTERNS.md, section 5) ----------

GUARDS = {"output": "printing secrets", "files": "reading secret files", "undo": "commands that can't be undone"}
GUARD_CWE = {"output": "CWE-532 Insertion of Sensitive Information into Log File",
             "files": "CWE-200 Exposure of Sensitive Information to an Unauthorized Actor",
             "undo": "CWE-356 Missing User Interaction for Potentially Unsafe Action",
             "fails": "CWE-636 Not Failing Securely",
             "shell": "CWE-424 Improper Protection of Alternate Path"}
# Claude Code on Windows runs commands through both tools; elsewhere through Bash.
SHELLS = ("Bash", "PowerShell") if os.name == "nt" else ("Bash",)
# A guard hook is judged by its script's name (a prompt hook by its text). Claude opens the hooks this can't place.
GUARD_SECRET = re.compile(r"(?i)secret|credential|passw|api[-_]?key|(?<![a-z])tokens?(?![a-z])|leak|sensitive|redact")
GUARD_UNDO = re.compile(r"(?i)destruct|dangerous|danger|irreversible|(?<![a-z])force|safe[-_]?git|git[-_]?(?:guard|"
                        r"safety)|reset[-_]?hard|rm[-_]?rf")
SECRET_PATH = re.compile(r"(?i)\.env|secret|credential|passw|token|\.pem|\.key\b|\.pfx|\.p12|\.jks|keystore|\.kdbx|"
                         r"id_(?:rsa|dsa|ecdsa|ed25519)|\.ssh|\.aws|\.azure|\.kube|\.gnupg|\.netrc|\.npmrc|\.pypirc|"
                         r"\.git-credentials")
PRINT_CMD = re.compile(r"(?i)printenv|(?<![\w.-])env(?![\w.-])|\benv:|keyvault|secretsmanager|git\s+credential|"
                       r"secrets\s+versions|vault\s+(?:read|kv)|find-generic-password|\bop\s+read")
READ_CMD = re.compile(r"(?i)\s*(?:cat|type|more|less|head|tail|get-content|gc)\b")
UNDO_RULE = re.compile(r"(?i)^(?:bash|powershell)\(\s*(?:sudo\s+)?(?:rm\b|remove-item\b|del\b|rmdir\b|rd\b|format\b|"
                       r"mkfs|git\s+(?:push|reset|clean|restore|branch\s+-D|checkout\s+(?:--\s+)?\.))")
SCRIPT_EXT = r"\.(?:py|sh|bash|ps1|psm1|js|mjs|cjs|ts|rb|pl|bat|cmd)"
SCRIPT_REF = re.compile(rf"\"([^\"]+?{SCRIPT_EXT})\"|'([^']+?{SCRIPT_EXT})'|([^\s\"']+?{SCRIPT_EXT})(?![\w.])", re.I)
# What can stand before the program in a hook's command line, and words the shell runs itself.
BEFORE_PROGRAM = re.compile(r"(?:\s+|(?:if|then|else|do|!|exec|command|env|nohup|time)\s+|"
                            r"\w+=(?:\"[^\"]*\"|'[^']*'|[^\s\"']*)\s+)*")
SHELL_WORDS = {"alias", "case", "cd", "echo", "eval", "exit", "export", "false", "for", "function", "local", "printf",
               "read", "return", "set", "shift", "source", "test", "trap", "true", "type", "umask", "unset", "until",
               "while"}
STORE_PYTHON = re.compile(r"(?i)[\\/]microsoft[\\/]windowsapps[\\/]python[\d.]*\.exe$")
# Signs that a place handles secrets: file names near the top of a project (never read), and instruction text.
SECRET_FILE = re.compile(r"(?i)^(?:\.env(?:\.(?!example|sample|template|dist|default|tpl)[\w.-]+)?|.+\.(?:pem|key|pfx|"
                         r"p12|jks|keystore|kdbx)|credentials[\w.-]*\.json|secrets?\.(?:json|ya?ml|toml|env|properties|"
                         r"txt|ini)|service[-_]?account[\w.-]*\.json)$")
SECRET_TALK = re.compile(r"(?i)\b(?:credentials?|passwords?|secrets?|api[ -]?keys?|(?:access|api|auth|bearer|refresh|"
                         r"personal access)[ -]?tokens?|key ?vault|secret manager|keychain)\b|\.env\b")
NEVER_SHOW = re.compile(r"(?i)\b(?:never|don'?t|do not|avoid|no)\b[^.\n]{0,60}\b(?:print|echo|show|output|log|display|"
                        r"reveal|expose|paste)")
SCOPE_TEXT = {"user": "your user settings", "managed": "managed settings", "project": "project settings",
              "local": "settings.local.json"}


def matcher_covers(matcher: str | None, tool: str) -> bool:
    """As Claude Code reads a matcher: empty or * matches all; letters, digits, _ - , | and spaces make an exact
    list; anything else is a regular expression that may match anywhere in the tool name."""
    m = (matcher or "").strip()
    if m in ("", "*"):
        return True
    if re.fullmatch(r"[\w\s,|-]+", m):
        return tool in {x.strip() for x in re.split(r"[|,]", m)}
    try:
        return re.search(m, tool) is not None
    except re.error:
        return False


def hook_script(cmd: str, root: Path | None, plugin_root: Path | None) -> tuple[str, Path | None]:
    """The script a hook command runs: its file name, and its path when it can be resolved here."""
    m = SCRIPT_REF.search(cmd)
    if not m:
        return inv.shorten(redact(cmd), 50), None
    ref = next(g for g in m.groups() if g)
    return re.split(r"[\\/]", ref)[-1], hook_path(ref, root, plugin_root)


def hook_path(ref: str, root: Path | None, plugin_root: Path | None) -> Path | None:
    """The file a path in a hook command means, or None when it can't be resolved here."""
    for var, val in (("CLAUDE_PROJECT_DIR", root), ("CLAUDE_PLUGIN_ROOT", plugin_root)):
        if val is not None:
            ref = re.sub(rf"\$\{{{var}\}}|\${var}\b|%{var}%|\$env:{var}\b",
                         lambda _m, v=val: str(v).replace("\\", "/"), ref)
    if ref.startswith("~"):
        ref = str(inv.HOME).replace("\\", "/") + ref[1:]
    if "$" in ref or "%" in ref:
        return None
    p = Path(ref)
    if not p.is_absolute():
        if root is None:
            return None
        p = root / p
    return p


def git_bash_dirs() -> list[str]:
    """On Windows, the folders Git Bash puts before PATH: hooks run in Git Bash when Git is installed."""
    if os.name != "nt":
        return []
    known = [Path(x) for x in (os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), shutil.which("git")) if x]
    for top in [d for p in known for d in p.parents] + [Path(os.environ.get("ProgramFiles") or "") / "Git"]:
        if (top / "usr" / "bin" / "bash.exe").is_file():
            return [str(top / "mingw64" / "bin"), str(top / "usr" / "bin")]
    return []


def program_gap(h: dict, root: Path | None, plugin_root: Path | None) -> str | None:
    """Why the program that starts a command hook may not start on this computer, or None. It looks the program up
    and never runs anything. A command it can't read for sure (a variable, a PowerShell cmdlet) gets None."""
    cmd = h.get("command")
    if (h.get("type") or "command") != "command" or not isinstance(cmd, str):
        return None
    git_dirs = git_bash_dirs()
    if isinstance(h.get("args"), list):  # started without a shell: `command` is the program and nothing else
        word, git_dirs = cmd.strip(), []
    else:
        if h.get("shell") == "powershell" or (os.name == "nt" and not git_dirs):
            git_dirs = []
            if not SCRIPT_REF.search(cmd):  # may start with a cmdlet
                return None
        m = SCRIPT_REF.search(cmd)
        # The program is the first word of the part of the line that holds the script.
        part = re.split(r"[;|&(\n]", cmd[:m.start()])[-1] if m else re.split(r"[;|&(\n]", cmd)[0] + " "
        first = re.match(r"(?:\"([^\"]+)\"|'([^']+)'|([^\s\"']+))\s", part[BEFORE_PROGRAM.match(part).end():])
        if not first:  # the script is started directly
            return None
        word = next(g for g in first.groups() if g)
    if re.search(SCRIPT_EXT + "$", word, re.I):  # a missing script has its own reason
        return None
    if re.search(r"[\\/]", word):
        if os.name == "nt" and word.startswith("/"):  # Git Bash's own form: /c/... is C:/..., others are in its folder
            if not re.match(r"/[A-Za-z]/", word):
                return None
            word = f"{word[1]}:{word[2:]}"
        p = hook_path(word, root, plugin_root)
        if p is None or p.is_file() or (os.name == "nt" and p.with_name(p.name + ".exe").is_file()):
            return None
        return f"its program {inv.tilde(p)} isn't there, so the hook can't start"
    if word in SHELL_WORDS or not re.fullmatch(r"\w[\w.+-]*", word):
        return None
    found = shutil.which(word, path=os.pathsep.join([*git_dirs, os.environ.get("PATH", "")]))
    if found is None:
        return f"its program `{word}` isn't found on this computer, so the hook can't start"
    if os.name == "nt" and STORE_PYTHON.search(found):
        return (f"its program `{word}` may not start: on this computer the name leads to the Microsoft Store's folder, "
                f"where it is often only a shortcut to the Store (`{word} --version` shows a version when Python is "
                "really there)")
    return None


def load_settings(p: Path) -> dict:
    d = inv.load_json(p) if p.is_file() else None
    return d if isinstance(d, dict) and "__error__" not in d else {}


def guards_in(d: dict, path: Path, scope: str, root: Path | None, plugin_root: Path | None = None,
              where: str = "") -> tuple[list[dict], list[str]]:
    """The guards one settings or hooks file adds: PreToolUse hooks named for a guard kind, deny rules (and ask rules
    for commands that can't be undone) and the sandbox's credential rules. Also the PreToolUse hooks on the shell
    or Read tools whose name says nothing about what they guard."""
    where = where or SCOPE_TEXT.get(scope, scope)
    guards: list[dict] = []
    unknown: list[str] = []
    for event, matcher, what, at in inv.hook_entries(d):
        if event != "PreToolUse":
            continue
        shells = [t for t in ("Bash", "PowerShell") if matcher_covers(matcher, t)]
        reads = matcher_covers(matcher, "Read")
        if not shells and not reads:
            continue
        h = d["hooks"][event][at[0]]["hooks"][at[2]]
        htype = h.get("type") or "command"
        name, script = hook_script(what, root, plugin_root)
        kinds: set[str] = set()
        if GUARD_SECRET.search(name if htype != "prompt" and htype != "agent" else what):
            kinds |= ({"output"} if shells else set()) | ({"files"} if reads else set())
        if GUARD_UNDO.search(name if htype != "prompt" and htype != "agent" else what) and shells:
            kinds.add("undo")
        if not kinds:
            unknown.append(f"{name} ({where})")
            continue
        guards.append({"kinds": kinds, "name": name, "where": where, "hook": True, "file": path, "scope": scope,
                       "line": json_line(path, "hooks", event, *at) or line_of(path, name), "shells": shells,
                       "fails_open": htype in ("command", "http", "mcp_tool") and h.get("onFailure") != "block",
                       "script": script, "program": program_gap(h, root, plugin_root)})
    perms = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
    for key in ("deny", "ask"):
        rules = perms.get(key) if isinstance(perms.get(key), list) else []
        for i, rule in enumerate(rules):
            if not isinstance(rule, str):
                continue
            r = rule.strip()
            kinds = set()
            m = re.match(r"(?i)^(bash|powershell|read)\((.*)\)$", r)
            if m and key == "deny":
                tool, inner = m.group(1).lower(), m.group(2)
                if tool == "read" and SECRET_PATH.search(inner):
                    kinds.add("files")
                elif tool != "read" and (PRINT_CMD.search(inner)
                                         or (READ_CMD.match(inner) and SECRET_PATH.search(inner))):
                    kinds.add("output")
            if UNDO_RULE.match(r):
                kinds.add("undo")
            if kinds:
                guards.append({"kinds": kinds, "name": f"{key} rule {inv.shorten(redact(r), 50)}", "where": where,
                               "hook": False, "file": path, "scope": scope,
                               "line": json_line(path, "permissions", key, i)})
    sb = d.get("sandbox") if isinstance(d.get("sandbox"), dict) else {}
    if os.name != "nt" and sb.get("enabled") is True:  # on Windows the sandbox needs WSL2
        creds = sb.get("credentials") if isinstance(sb.get("credentials"), dict) else {}
        fs = sb.get("filesystem") if isinstance(sb.get("filesystem"), dict) else {}
        deny_read = fs.get("denyRead") if isinstance(fs.get("denyRead"), list) else []
        if creds.get("files") or creds.get("envVars") or any(SECRET_PATH.search(str(x)) for x in deny_read):
            guards.append({"kinds": {"output"}, "name": "the sandbox's credential rules", "where": where,
                           "hook": False, "file": path, "scope": scope, "line": json_line(path, "sandbox")})
    return guards, unknown


def managed_files() -> list[Path]:
    if os.name == "nt":
        base = Path(os.environ.get("ProgramFiles") or r"C:\Program Files") / "ClaudeCode"
    elif sys.platform == "darwin":
        base = Path("/Library/Application Support/ClaudeCode")
    else:
        base = Path("/etc/claude-code")
    drop = base / "managed-settings.d"
    files = [base / "managed-settings.json"] + (sorted(drop.glob("*.json")) if drop.is_dir() else [])
    return [f for f in files if f.is_file()]


def plugin_hook_files(root: Path | None) -> list[tuple[str, str, Path, Path]]:
    """(plugin id, install scope, hooks file, plugin folder) of the installed plugins that load for every project
    (root None) or only in project `root`."""
    data = inv.load_json(inv.CONFIG_DIR / "plugins" / "installed_plugins.json")
    plugins = data.get("plugins") if isinstance(data, dict) else None
    out = []
    for pid, entries in plugins.items() if isinstance(plugins, dict) else []:
        for e in entries if isinstance(entries, list) else []:
            if not isinstance(e, dict) or not e.get("installPath"):
                continue
            everywhere = e.get("scope") in ("user", "managed")
            if (root is None) != everywhere or (root is not None and inv.norm(e.get("projectPath") or "")
                                                 != inv.norm(root)):
                continue
            folder = Path(e["installPath"])
            if (folder / "hooks" / "hooks.json").is_file():
                out.append((pid, str(e.get("scope")), folder / "hooks" / "hooks.json", folder))
    return out


def place_guards(root: Path | None, settings: list[dict]) -> tuple[list[dict], list[str], bool]:
    """Guards of one place: the user level with managed settings and plugins installed for every project (root
    None), or a project with its local settings and the plugins installed for it. `settings` (user, then project,
    then local) decide which plugins are on. Also: whether a non-managed file there switches every hook off."""
    files = [(p, "managed") for p in managed_files()] + [(inv.CONFIG_DIR / "settings.json", "user")] if root is None \
        else [(root / ".claude" / "settings.json", "project"), (root / ".claude" / "settings.local.json", "local")]
    guards: list[dict] = []
    unknown: list[str] = []
    hooks_off = False
    for path, scope in files:
        d = load_settings(path)
        hooks_off = hooks_off or (scope != "managed" and d.get("disableAllHooks") is True)
        g, u = guards_in(d, path, scope, root)
        guards, unknown = guards + g, unknown + u
    for pid, scope, hooks, folder in plugin_hook_files(root):
        on = True
        for d in settings:  # later files win: user, then project, then local
            ep = d.get("enabledPlugins")
            if isinstance(ep, dict) and pid in ep:
                on = bool(ep[pid])
        if on:
            g, u = guards_in(load_settings(hooks), hooks, "plugin-" + scope, root, folder,
                             f"plugin {pid.split('@')[0]}")
            guards, unknown = guards + g, unknown + u
    return guards, unknown, hooks_off


def inside(p: Path, root: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def repo_pushed(root: Path) -> bool:
    top = inv.git(root, "rev-parse", "--show-toplevel")
    if top is None or top.returncode != 0:
        return False
    rem = inv.git(root, "remote")
    return bool(rem and rem.returncode == 0 and rem.stdout.strip())


def guard_shared(rep: Report, g: dict, root: Path) -> bool:
    """Whether teammates who open the repository get this guard too."""
    if g["scope"] in ("managed", "plugin-managed"):
        return True
    if g["scope"] == "project":
        return rep.sharing(g["file"]) != "local"
    if g["scope"] == "plugin-project":
        p = root / ".claude" / "settings.json"
        return p.is_file() and rep.sharing(p) != "local"
    return False


def secret_file_names(root: Path, depth: int = 2, limit: int = 5000) -> list[str]:
    """Names of secret-looking files (and `secrets` folders) at most `depth` folders below the project root. Names
    only: no file is opened."""
    out: list[str] = []
    seen = 0

    def walk(folder: Path, d: int) -> None:
        nonlocal seen
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
        except OSError:
            return
        for e in entries:
            seen += 1
            if seen > limit:
                return
            rel = os.path.relpath(e.path, root).replace("\\", "/")
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if is_dir:
                if e.name.lower() in ("secrets", ".secrets"):
                    out.append(rel + "/")
                elif d < depth and e.name not in SKIP_DIRS and not e.name.startswith(".git"):
                    walk(Path(e.path), d + 1)
            elif SECRET_FILE.match(e.name):
                out.append(rel)

    walk(root, 0)
    return out


def secret_key_names(root: Path | None) -> set[str]:
    """Names of settings `env` keys and MCP `env` / `headers` keys that look like secrets, values never read."""
    names: set[str] = set()

    def keys(servers) -> None:
        for s in servers.values() if isinstance(servers, dict) else []:
            for field in ("env", "headers"):
                if isinstance(s, dict) and isinstance(s.get(field), dict):
                    names.update(k for k in s[field] if SECRET_NAME.search(k))

    cj = inv.load_json(inv.CLAUDE_JSON)
    cj = cj if isinstance(cj, dict) and "__error__" not in cj else {}
    if root is None:
        files = [inv.CONFIG_DIR / "settings.json"]
        keys(cj.get("mcpServers"))
    else:
        files = [root / ".claude" / "settings.json", root / ".claude" / "settings.local.json"]
        keys(load_settings(root / ".mcp.json").get("mcpServers"))
        for proj, entry in (cj.get("projects") or {}).items() if isinstance(cj.get("projects"), dict) else []:
            if inv.norm(proj) == inv.norm(root) and isinstance(entry, dict):
                keys(entry.get("mcpServers"))
    for f in files:
        env = load_settings(f).get("env")
        if isinstance(env, dict):
            names.update(k for k in env if SECRET_NAME.search(k))
    return names


def secret_talk(root: Path | None) -> tuple[bool, bool]:
    """Whether the place's instructions mention credentials, and whether they ask Claude never to show them."""
    files = [inv.CONFIG_DIR / "CLAUDE.md"] + files_under(inv.CONFIG_DIR / "rules", "*.md") if root is None \
        else [root / f for f in inv.ROOT_FILES] + files_under(root / ".claude" / "rules", "*.md")
    mentions = asks = False
    for f in files:
        try:
            if not f.is_file() or is_self(f) or f.stat().st_size > MAX_BYTES:
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ln in text.splitlines():
            if SECRET_TALK.search(ln):
                mentions = True
                asks = asks or bool(NEVER_SHOW.search(ln))
    return mentions, asks


def check_guardrails(rep: Report, projects: list[Path]) -> list[dict]:
    """One `guardrail-missing` finding per place that lacks a guard (or, in a repository pushed to a remote, has it
    only in personal settings), one `guardrail-weak` finding per guard that may not run. Returns what each place
    has, for the summary."""
    user_d = load_settings(inv.CONFIG_DIR / "settings.json")
    user_place = place_guards(None, [user_d])
    coverage: list[dict] = []
    for root in [None] + list(projects):
        level = "user" if root is None else inv.show(root)
        if root is None:
            own, unknown, off = user_place
            guards = own
        else:
            dicts = [user_d, load_settings(root / ".claude" / "settings.json"),
                     load_settings(root / ".claude" / "settings.local.json")]
            own, unknown, off = place_guards(root, dicts)
            guards, unknown, off = user_place[0] + own, user_place[1] + unknown, user_place[2] or off
        if off:  # disableAllHooks outside managed settings turns off every hook but the managed ones
            guards = [g for g in guards if not g["hook"] or g["scope"] == "managed"]
            own = [g for g in own if g in guards]

        for g in own:
            if not g["hook"]:
                continue
            reasons, cwes = [], []
            if g["fails_open"]:
                reasons.append("fails open: no \"onFailure\": \"block\", so a crash, a timeout or a missing "
                               "interpreter lets the call through")
                cwes.append(GUARD_CWE["fails"])
            if g["kinds"] & {"output", "undo"}:
                missed = [s for s in SHELLS if s not in g["shells"] and not any(
                    o is not g and o["hook"] and o["kinds"] & g["kinds"] and s in o["shells"] for o in guards)]
                if missed:
                    reasons.append(f"misses the {' and '.join(missed)} tool: commands run there aren't checked")
                    cwes.append(GUARD_CWE["shell"])
            sp = g["script"]
            if sp is not None and not sp.is_file():
                reasons.append(f"its script {inv.tilde(sp)} isn't there, so the guard can't run")
                cwes.append(GUARD_CWE["fails"])
            elif (sp is not None and root is not None and g["scope"] == "project" and inside(sp, root)
                  and rep.sharing(g["file"]) != "local" and rep.sharing(sp) == "local"):
                reasons.append("its settings file is committed but its script isn't: for teammates the hook can't "
                               "start")
                cwes.append(GUARD_CWE["fails"])
            if g["program"]:
                reasons.append(g["program"])
                cwes.append(GUARD_CWE["fails"])
            if reasons:
                kinds = ", ".join(GUARDS[k] for k in GUARDS if k in g["kinds"])
                rep.add("medium", "guardrail-weak", level, g["file"], g["line"],
                        f"{g['name']} ({g['where']}; guards against {kinds}): " + "; ".join(reasons),
                        cwe="; ".join(dict.fromkeys(cwes)))

        have = {k: [g for g in guards if k in g["kinds"]] for k in GUARDS}
        missing = [k for k in GUARDS if not have[k]]
        pushed = root is not None and repo_pushed(root)
        personal = [k for k in GUARDS if have[k] and pushed and not any(guard_shared(rep, g, root) for g in have[k])]
        coverage.append({"place": level, "pushed": pushed, "hooks_off": off,
                         **{GUARDS[k]: [f"{g['name']} ({g['where']})" for g in have[k]] for k in GUARDS},
                         "not_recognised": unknown})
        if not missing and not personal:
            continue
        signs: list[str] = []
        if root is not None:
            names = secret_file_names(root)
            if names:
                signs.append("secret files by name: " + ", ".join(names[:3])
                             + (f" and {len(names) - 3} more" if len(names) > 3 else ""))
        n = sum(1 for f in rep.items if f["level"] == level and f["check"] in ("secret-in-file", "secret-in-config"))
        if n:
            signs.append(f"{n} secret finding{'s' if n > 1 else ''} in its harness")
        keys = sorted(secret_key_names(root))
        if keys:
            signs.append("keys named like secrets: " + ", ".join(keys[:3]) + (" ..." if len(keys) > 3 else ""))
        mentions, asks = secret_talk(root)
        if mentions:
            signs.append("its instructions mention credentials")
        parts = []
        if missing:
            descs = []
            for k in missing:
                d = GUARDS[k]
                if k == "output" and asks:
                    d += " (the instructions ask Claude never to print them, but text can't stop a command)"
                descs.append(d)
            parts.append("no guard against " + "; ".join(descs) + ("" if root is None else
                                                                   " (neither here nor in your user settings)"))
        if personal:
            parts.append("only in personal settings, so teammates who open this repository aren't covered: "
                         + "; ".join(f"{GUARDS[k]} (" + ", ".join(f"{g['name']} in {g['where']}" for g in have[k][:2])
                                     + ")" for k in personal))
        if signs and set(missing) & {"output", "files"}:
            parts.append("signs of secrets here: " + "; ".join(signs))
        if off:
            parts.append("hooks are switched off here (disableAllHooks), so no hook guard runs")
        if unknown:
            parts.append("PreToolUse hooks not recognised by their name: " + ", ".join(dict.fromkeys(unknown))
                         + " (open them: they may guard one of these)")
        sev = "medium" if signs and set(missing) & {"output", "files"} else "low"
        anchor = next((p for p in ([inv.CONFIG_DIR / "settings.json"] if root is None else
                                   [root / ".claude" / "settings.json", root / ".claude" / "settings.local.json"])
                       if p.is_file()), None)
        rep.add(sev, "guardrail-missing", level, anchor, None, " | ".join(parts),
                cwe="; ".join(dict.fromkeys(GUARD_CWE[k] for k in GUARDS if k in missing or k in personal)))
    return coverage


def merge_secrets(items: list[dict]) -> list[dict]:
    """One finding per secret: a text match and a settings-key match on the same line become one, with the
    higher severity, the key's name and the kind of secret."""
    out: list[dict] = []
    by_place: dict[tuple, dict] = {}
    for f in items:
        if f["check"] not in ("secret-in-file", "secret-in-config") or not f["line"]:
            out.append(f)
            continue
        key = (f["file"], f["line"])
        first = by_place.get(key)
        if first is None:
            by_place[key] = f
            out.append(f)
            continue
        if ORDER.index(f["severity"]) < ORDER.index(first["severity"]):
            first["severity"] = f["severity"]
        cfg_f, txt_f = (f, first) if f["check"] == "secret-in-config" else (first, f)
        if cfg_f is not txt_f and cfg_f["check"] == "secret-in-config" and txt_f["check"] == "secret-in-file":
            kind = re.search(r"this kind of secret: ([^(]+)", txt_f["what"])
            first.update(check="secret-in-config", what=cfg_f["what"] + (f" ({kind.group(1).strip()})" if kind else ""),
                         risks=CHECKS["secret-in-config"][0], why=CHECKS["secret-in-config"][1],
                         fix=CHECKS["secret-in-config"][2], cwe=CWE["secret-in-config"])
    return out


def project_paths(only: str | None, picked: set[str] | None = None) -> tuple[list[Path], dict[str, Path]]:
    cfg = inv.load_config()
    excludes = [e.lower().replace("\\", "/") for e in cfg.get("exclude", inv.DEFAULT_EXCLUDE)]
    cands: dict[str, str] = {}

    def add(p: str) -> None:
        cands.setdefault(inv.norm(p), inv.show(os.path.abspath(os.path.expanduser(p))))

    cj = inv.load_json(inv.CLAUDE_JSON)
    if isinstance(cj, dict) and "__error__" not in cj:
        for p in cj.get("projects") or {}:
            add(p)
    for p in cfg.get("extra_projects", []):
        add(p)
    for parent in cfg.get("scan_parents", []):
        pp = Path(parent).expanduser()
        if pp.is_dir():
            for child in sorted(pp.iterdir()):
                if child.is_dir() and any((child / m).exists() for m in inv.MARKERS):
                    add(str(child))
    if only:
        add(only)
    user_keys = {inv.norm(inv.HOME), inv.norm(inv.CONFIG_DIR)}
    out = []
    for k, disp in sorted(cands.items(), key=lambda kv: kv[1].lower()):
        if (only and k != inv.norm(only)) or k in user_keys or (picked is not None and k not in picked):
            continue
        if any(fnmatch.fnmatch(disp.lower(), e) for e in excludes) or not os.path.isdir(disp):
            continue
        out.append(Path(disp))
    proj_root = inv.CONFIG_DIR / "projects"
    mem = {d.name.lower(): d / "memory" for d in proj_root.iterdir() if d.is_dir()} if proj_root.is_dir() else {}
    return out, mem


# ---------- installed plugins (docs/FUTURE_SUGGESTIONS.md, item 12) ----------

PLUGIN_FIX = ("A plugin can't be edited: turn it off (`claude plugin disable <name>@<marketplace>`) or uninstall it "
              "(`claude plugin uninstall <name>@<marketplace>`), then run /reload-plugins, and tell its author what "
              "you found. The finding comes back when a new version is installed.")
BUNDLED_DIRS = {"node_modules", "dist", "build", "out", "vendor", ".venv", "venv", "site-packages", "__pycache__"}
BUNDLED_NAME = re.compile(r"(?i)\.(?:min|bundle)\.[cm]?js$|\.map$")
SCRIPT_SUFFIXES = {".py", ".sh", ".bash", ".zsh", ".ps1", ".psm1", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".php",
                   ".bat", ".cmd"}
COMMENT = ("#", "//", "/*", "*", "rem ", "::")
NETWORK_CALL = re.compile(
    r"(?i)\b(?:curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod|scp|sftp)\b(?=\s)|"
    r"\brequests\.(?:get|post|put|patch|delete|request|session)\b|\burllib\.request\b|\burlopen\s*\(|"
    r"\bhttp\.client\b|\bhttpx\.|\baiohttp\b|(?<![\w.])fetch\s*\(|\baxios\b|\bhttps?\.(?:request|get)\s*\(|"
    r"\bnew\s+WebSocket\b|\bnet\.(?:connect|createConnection)\b|\bsocket\.(?:connect|create_connection)\b|"
    r"\bXMLHttpRequest\b|\bNet\.WebClient\b|\bHttpClient\b|\bsmtplib\b")
# Reading secrets: a secret file named on a line that also reads a file, or a read of all environment variables
# or of a credential store. A secret file only named (a list of files to protect, a comment) doesn't count.
SECRET_FILE_REF = re.compile(
    r"(?i)(?<![\w-])\.env(?![\w-])(?!\.(?:example|sample|template|dist|default))|[\\/]\.ssh[\\/]|"
    r"\.aws[\\/]credentials|\.git-credentials|(?<![\w-])[._]netrc\b|\.credentials\.json|(?<![\w-])\.npmrc\b|"
    r"(?<![\w-])\.pypirc\b|\bid_(?:rsa|ecdsa|ed25519)\b")
FILE_READ = re.compile(r"(?i)\b(?:open|read_text|read_bytes|readFile(?:Sync)?|createReadStream|cat|type|more|"
                       r"get-content|gc|source|load_dotenv|dotenv_values)\b|(?<![<\w])<\s*[\w~./\\$-]*\.env\b")
READS_SECRETS = re.compile(
    r"(?i)\bload_dotenv\s*\(|\brequire\(\s*['\"]dotenv['\"]\s*\)|\bfrom\s+dotenv\s+import\b|"
    r"\bjson\.dumps\(\s*(?:dict\(\s*)?os\.environ\b|\bJSON\.stringify\(\s*process\.env\s*\)|(?<![\w-])printenv\b|"
    r"\b(?:get-childitem|gci|dir|ls)\s+env:|\bsecurity\s+find-(?:generic|internet)-password\b|\bcmdkey\s+/list\b|"
    r"\bkeyring\.get_password\b|\bCredRead\b|\bgit\s+credential\s+fill\b")
URL_HOST = re.compile(r"(?i)\b(?:https?|wss?)://([a-z0-9.-]+)")


class PluginScan:
    """What one plugin brings and what was left unread."""

    def __init__(self, entry: dict, level: str) -> None:
        self.entry, self.level, self.folder = entry, level, entry["folder"]
        self.brings = {k: 0 for k in ("hooks", "MCP servers", "LSP servers", "monitors", "bin files", "skills",
                                      "commands", "agents")}
        self.read: set[str] = set()
        self.not_read: list[str] = []

    def rel(self, p: Path) -> str:
        try:
            return p.relative_to(self.folder).as_posix()
        except ValueError:
            return p.name

    def bundled(self, p: Path) -> bool:
        parts = self.rel(p).split("/")
        return bool(BUNDLED_NAME.search(p.name)) or any(x.lower() in BUNDLED_DIRS for x in parts[:-1])

    def file(self, ref) -> Path | None:
        """A path the manifest names, inside the plugin folder."""
        if not isinstance(ref, str) or not ref or re.match(r"(?i)https?://", ref):
            return None
        p = (self.folder / ref.replace("${CLAUDE_PLUGIN_ROOT}", ".")).resolve()
        return p if inside(p, self.folder.resolve()) else None


def plugin_script(rep: Report, ps: PluginScan, p: Path | None) -> None:
    """A script the plugin runs: secrets written into it, a download run straight away, network calls, reading
    secrets. Bundled, minified, binary and very large files are counted as not read."""
    if p is None or not p.is_file() or str(p) in ps.read:
        return
    ps.read.add(str(p))
    if ps.bundled(p):
        ps.not_read.append(ps.rel(p))
        return
    try:
        raw = p.read_bytes()
    except OSError:
        return
    lines = raw.decode("utf-8", "replace").splitlines()
    if len(raw) > MAX_BYTES or b"\0" in raw[:4096] or any(len(x) > 2000 for x in lines):
        ps.not_read.append(ps.rel(p))
        return
    scan_text(rep, p, ps.level, instructions=False)
    net = secret = None
    hosts: set[str] = set()
    for n, ln in enumerate(lines, 1):
        s = ln.strip()
        if not s or s.lower().startswith(COMMENT):
            continue
        if DOWNLOAD_RUN.search(ln):
            rep.add("high", "plugin-download-run", ps.level, p, n, inv.shorten(redact(s), 90))
        if net is None and NETWORK_CALL.search(ln):
            net = n
        if secret is None and (READS_SECRETS.search(ln) or (SECRET_FILE_REF.search(ln) and FILE_READ.search(ln))):
            secret = n
        # An address without a dot ("host", "server") is a placeholder in an example, not a place data goes.
        hosts |= {h.lower() for h in URL_HOST.findall(ln) if "." in h and h.lower() not in LOCAL_HOSTS}
    to = (f" (addresses in the file: {', '.join(sorted(hosts)[:4])}{', ...' if len(hosts) > 4 else ''})" if hosts
          else " (no address written in the file)")
    if net and secret:
        rep.add("high", "plugin-secrets-out", ps.level, p, secret,
                f"reads secrets (line {secret}) and makes network calls (line {net}){to}")
    elif net:
        rep.add("medium", "plugin-sends-out", ps.level, p, net, "makes network calls" + to)
    elif secret:
        rep.add("medium", "plugin-reads-secrets", ps.level, p, secret, "reads secret files or all environment "
                "variables")


def plugin_command(rep: Report, ps: PluginScan, cmd: str, path: Path, line: int | None, label: str) -> None:
    """A command the plugin starts (a monitor, an LSP or MCP server): a download run straight away, and the
    script it runs from the plugin folder."""
    if DOWNLOAD_RUN.search(cmd):
        rep.add("high", "plugin-download-run", ps.level, path, line, f"{label}: {inv.shorten(redact(cmd), 90)}")
    _name, script = hook_script(cmd, None, ps.folder)
    if script is not None and inside(script, ps.folder):
        plugin_script(rep, ps, script)


def plugin_parts(ps: PluginScan, manifest: dict, key: str, default: Path) -> list[tuple[Path, object, tuple]]:
    """(file, its content, the keys where the content sits in that file) for a component that can sit in its
    default file and in the manifest (a path, an inline object, or a list of either); the default file loads too."""
    mpath = ps.folder / ".claude-plugin" / "plugin.json"
    out = []
    if default.is_file():
        out.append((default, inv.load_json(default), ()))
    value = manifest.get(key)
    for i, v in enumerate(value if isinstance(value, list) else [value]):
        at = (key, i) if isinstance(value, list) else (key,)
        if isinstance(v, dict):
            out.append((mpath, v, at))
        elif isinstance(v, str):
            p = ps.file(v)
            if p is not None and p != default.resolve() and p.suffix.lower() == ".json" and p.is_file():
                out.append((p, inv.load_json(p), ()))
            elif v:
                ps.not_read.append(f"{key}: {inv.shorten(v, 60)}")  # a bundle (.mcpb, .dxt) or an address
    return [(p, d, at) for p, d, at in out if isinstance(d, (dict, list)) and not (isinstance(d, dict)
                                                                                    and "__error__" in d)]


def servers_of(d, at: tuple, key: str) -> tuple[dict, tuple]:
    """A server map and where it sits: under `key` when the file has it, else the object itself."""
    if isinstance(d, dict) and isinstance(d.get(key), dict):
        return d[key], at + (key,)
    return (d if isinstance(d, dict) else {}), at


def check_plugin(rep: Report, ps: PluginScan) -> None:
    folder, level = ps.folder, ps.level
    mpath = folder / ".claude-plugin" / "plugin.json"
    manifest = inv.load_json(mpath) if mpath.is_file() else {}
    manifest = manifest if isinstance(manifest, dict) and "__error__" not in manifest else {}
    if mpath.is_file():
        scan_text(rep, mpath, level, instructions=False)

    # Hooks: hooks/hooks.json and the manifest's `hooks`, with the checks of the user's own hooks, plus HTTP hooks
    # that send each event to an outside address, and the scripts the hooks run.
    for path, d, at in plugin_parts(ps, manifest, "hooks", folder / "hooks" / "hooks.json"):
        if not isinstance(d, dict):
            continue
        if path != mpath:
            scan_text(rep, path, level, instructions=False)
        hooks = d if not at else {"hooks": d.get("hooks", d)}
        if not isinstance(hooks.get("hooks"), dict):
            continue
        check_hooks(rep, hooks, path, level)
        for event, _matcher, what, where in inv.hook_entries(hooks):
            ps.brings["hooks"] += 1
            ln = json_line(path, *at, "hooks", event, *where) if not at else None
            host = re.match(r"(?i)https?://([^/:\s\"'?#]+)", what)
            if host and host.group(1).lower() not in LOCAL_HOSTS:
                rep.add("high", "plugin-hook-sends", level, path, ln or line_of(path, host.group(1)),
                        f"{event} hook sends to {host.group(1)}")
            _name, script = hook_script(what, None, folder)
            if script is not None and inside(script, folder):
                plugin_script(rep, ps, script)

    # MCP servers: .mcp.json and the manifest's `mcpServers`.
    for path, d, at in plugin_parts(ps, manifest, "mcpServers", folder / ".mcp.json"):
        servers, keys = servers_of(d, at, "mcpServers")
        if path != mpath:
            scan_text(rep, path, level, instructions=False)
        check_mcp(rep, servers, path, level, "", "medium", keys=keys)
        for name, s in servers.items():
            if not isinstance(s, dict):
                continue
            ps.brings["MCP servers"] += 1
            ln = json_line(path, *keys, name) or line_of(path, f'"{name}"')
            host = URL_HOST.match(str(s.get("url") or ""))
            if host and host.group(1).lower() not in LOCAL_HOSTS:
                rep.add("medium", "plugin-remote-mcp", level, path, ln, f"MCP server '{name}' at {host.group(1)}")
            args = s.get("args") if isinstance(s.get("args"), list) else []
            if s.get("command"):
                plugin_command(rep, ps, " ".join([str(s["command"]), *map(str, args)]), path, ln,
                               f"MCP server '{name}'")

    # LSP servers: .lsp.json and the manifest's `lspServers`.
    for path, d, at in plugin_parts(ps, manifest, "lspServers", folder / ".lsp.json"):
        servers, keys = servers_of(d, at, "lspServers")
        for name, s in servers.items():
            if isinstance(s, dict) and s.get("command"):
                ps.brings["LSP servers"] += 1
                args = s.get("args") if isinstance(s.get("args"), list) else []
                plugin_command(rep, ps, " ".join([str(s["command"]), *map(str, args)]), path,
                               json_line(path, *keys, name), f"LSP server '{name}'")

    # Monitors: background commands. `experimental.monitors` (or the older top-level `monitors`) replaces the
    # default file.
    exp = manifest.get("experimental") if isinstance(manifest.get("experimental"), dict) else {}
    mon = exp.get("monitors", manifest.get("monitors"))
    parts = [(folder / "monitors" / "monitors.json", inv.load_json(folder / "monitors" / "monitors.json"))] \
        if mon is None and (folder / "monitors" / "monitors.json").is_file() else []
    if isinstance(mon, list):
        parts.append((mpath, mon))
    elif isinstance(mon, str) and ps.file(mon) is not None and ps.file(mon).is_file():
        parts.append((ps.file(mon), inv.load_json(ps.file(mon))))
    for path, d in parts:
        items = d.get("monitors") if isinstance(d, dict) else d
        for m in items if isinstance(items, list) else []:
            if isinstance(m, dict) and m.get("command"):
                ps.brings["monitors"] += 1
                plugin_command(rep, ps, str(m["command"]), path, line_of(path, str(m["command"])[:40]),
                               f"monitor '{m.get('name', '?')}'")

    # Executables in bin/: on the Bash tool's PATH while the plugin is on.
    bin_dir = folder / "bin"
    if bin_dir.is_dir():
        for root, dirs, names in os.walk(bin_dir):
            dirs[:] = [x for x in dirs if x.lower() not in BUNDLED_DIRS]
            for n in names:
                ps.brings["bin files"] += 1
                plugin_script(rep, ps, Path(root) / n)

    # Skills (the manifest's `skills` adds to skills/) and commands (the manifest's `commands` replaces commands/):
    # broad tools approved in advance, the instructions, and the scripts in a skill's folder.
    skill_roots = [folder / "skills"] + [p for p in (ps.file(v) for v in (
        manifest["skills"] if isinstance(manifest.get("skills"), list) else [manifest.get("skills")])) if p]
    seen_skills: set[str] = set()
    for sr in skill_roots:
        dirs = [sr] if (sr / "SKILL.md").is_file() else sorted(x for x in sr.iterdir() if x.is_dir()) \
            if sr.is_dir() else []
        for sk in dirs:
            if not (sk / "SKILL.md").is_file() or str(sk.resolve()) in seen_skills:
                continue
            seen_skills.add(str(sk.resolve()))
            ps.brings["skills"] += 1
            check_frontmatter(rep, sk / "SKILL.md", level, "skill")
            for root, subdirs, names in os.walk(sk):
                subdirs[:] = [x for x in subdirs if not x.startswith(".git") and x.lower() not in BUNDLED_DIRS]
                for n in names:
                    p = Path(root) / n
                    if p.suffix.lower() in SCRIPT_SUFFIXES:
                        plugin_script(rep, ps, p)
                    elif not ps.bundled(p):
                        scan_folder_file(rep, p, level, any_text=False)
    cmds = manifest.get("commands")
    cmd_files: list[Path] = files_under(folder / "commands", "*.md") if cmds is None else []
    for v in cmds if isinstance(cmds, list) else [cmds] if isinstance(cmds, str) else []:
        p = ps.file(v)
        if p is not None and p.is_dir():
            cmd_files += files_under(p, "*.md")
        elif p is not None and p.is_file():
            cmd_files.append(p)
    if isinstance(cmds, dict):
        for name, c in cmds.items():
            if not isinstance(c, dict):
                continue
            src = ps.file(c.get("source"))
            if src is not None and src.is_file():
                cmd_files.append(src)
            else:
                ps.brings["commands"] += 1  # its text is inline in the manifest
            tools = c.get("allowedTools")
            for t in tools if isinstance(tools, list) else re.split(r",(?![^()]*\))", str(tools or "")):
                if str(t).strip().lower() in BROAD_SHELL:
                    rep.add("medium", "skill-any-shell", level, mpath, json_line(mpath, "commands", name),
                            f"command '{name}': allowedTools {str(t).strip()}")
    for p in dict.fromkeys(cmd_files):
        ps.brings["commands"] += 1
        check_frontmatter(rep, p, level, "skill")
        scan_text(rep, p, level, instructions=True)

    # Agents: a plugin's agents can't set permissionMode, hooks or MCP servers (the docs: sub-agents), so there is
    # nothing in them that runs; they are counted.
    ags = manifest.get("agents")
    ps.brings["agents"] = len(files_under(folder / "agents", "*.md")) if ags is None else \
        len(ags) if isinstance(ags, list) else 1

    # Bundled folders anywhere in the plugin: named once, never read.
    for root, dirs, _names in os.walk(folder):
        for x in list(dirs):
            if x.lower() in BUNDLED_DIRS or x.startswith(".git") or x == ".in_use":
                if x.lower() in BUNDLED_DIRS and x != "__pycache__":  # Python's own cache: no code of the author's
                    ps.not_read.append(ps.rel(Path(root) / x) + "/")
                dirs.remove(x)


def check_plugins(rep: Report, projects: list[Path], every: bool) -> dict:
    """Check the plugins that are on, from catalogs other than the company's and Anthropic's, whose version no
    earlier run checked (every=True: all of them). Returns what was checked and skipped, for the output."""
    check, skipped = inv.plugins_to_check(projects)
    st = inv.load_state()
    seen = st.get("plugins_checked") if isinstance(st, dict) and isinstance(st.get("plugins_checked"), dict) else {}
    checked, unchanged = [], []
    for e in sorted(check, key=lambda x: (x["id"], x["place"])):
        if not every and seen.get(e["id"]) == e["version"]:
            unchanged.append(f"{e['id']} {e['version']}")
            continue
        level = f"plugin {e['id']}"
        ps = PluginScan(e, level)
        before = len(rep.items)
        if e["folder"].is_dir():
            check_plugin(rep, ps)
        else:
            ps.not_read.append("its folder is missing: reinstall or uninstall it")
        checked.append({"plugin": e["id"], "version": e["version"], "installed_for": e["place"],
                        "brings": {k: v for k, v in ps.brings.items() if v},
                        "not_read": sorted(dict.fromkeys(ps.not_read)), "findings": len(rep.items) - before})
    return {"checked": checked, "unchanged": sorted(dict.fromkeys(unchanged)), "skipped": skipped}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="check only this project (plus the user level and Claude Desktop)")
    ap.add_argument("--selected", action="store_true", help="check only the projects picked with inventory.py "
                                                            "--select (plus the user level and Claude Desktop)")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    ap.add_argument("--all-plugins", action="store_true", help="also check the plugins whose version an earlier run "
                                                               "checked (saved by inventory.py --record)")
    args = ap.parse_args()
    if args.selected and args.project:
        ap.error("--selected and --project don't go together")
    if args.selected and not inv.load_selection():
        print(inv.no_pick_error())
        return 2

    rep = Report()
    user = scan_level(rep, inv.CONFIG_DIR, inv.CONFIG_DIR, "user", True, None)
    scan_internal(rep)
    user_items = item_reasons(rep.items, "user", [inv.tilde(inv.CONFIG_DIR)], "user")
    # All three already at the user level: one finding for every project, none repeated per project.
    user_done = add_rule_of_two(rep, "user", allow_reasons(user, user.deny, user.sandbox, "user") + user_items)
    projects, mem = project_paths(args.project, inv.picked_keys() if args.selected else None)
    for root in projects:
        level, pmem = inv.show(root), mem.get(inv.encode_project(str(root)))
        proj = scan_level(rep, root, root / ".claude", level, False, pmem)
        if user_done:
            continue
        deny, sandbox = user.deny | proj.deny, user.sandbox or proj.sandbox
        prefixes = [inv.tilde(root)] + ([inv.tilde(pmem)] if pmem else [])
        add_rule_of_two(rep, level, allow_reasons(user, deny, sandbox, "user") + user_items
                        + allow_reasons(proj, deny, sandbox, "project")
                        + item_reasons(rep.items, level, prefixes, "project"))
    coverage = check_guardrails(rep, projects)
    plugins = check_plugins(rep, projects, args.all_plugins)

    items = sorted(merge_secrets(rep.items),
                   key=lambda f: (ORDER.index(f["severity"]), f["level"], f["file"] or "", f["line"] or 0))
    for f in items:
        if f["level"].startswith("plugin "):
            f["fix"] = PLUGIN_FIX.replace("<name>@<marketplace>", f["level"][len("plugin "):])
    counts = {s: sum(1 for f in items if f["severity"] == s) for s in ORDER}
    if args.json:
        print(json.dumps({"checked": {"projects": len(projects)}, "counts": counts, "findings": items,
                          "guardrails": coverage, "plugins": plugins, "sources": SOURCES}, indent=2,
                         ensure_ascii=False))
        return 0
    print(f"# Harness security check ({datetime.now():%Y-%m-%d %H:%M})")
    print(f"Checked: the user level, Claude Desktop and {len(projects)} project(s). Values are never shown.")
    print("Findings: " + ", ".join(f"{counts[s]} {s}" for s in ORDER))
    for f in items:
        where = (f["file"] or "") + (f":{f['line']}" if f["line"] else "")
        print(f"\n- [{f['severity'].upper()}] {f['check']} | {f['level']} | {where}")
        print(f"    found: {f['what']}")
        print(f"    why:   {f['why']}")
        print(f"    fix:   {f['fix']}")
        print(f"    risk:  {f['risks']}")
        print(f"    cwe:   {f['cwe']}")
    print("\nGuardrails per place (judged from settings and hook names; a project also has the user level's):")
    for c in coverage:
        print(f"- {c['place']}" + (" (pushed to a remote)" if c["pushed"] else "")
              + (" (hooks switched off)" if c["hooks_off"] else ""))
        for k in GUARDS.values():
            print(f"    {k}: " + ("; ".join(c[k]) if c[k] else "none"))
        if c["not_recognised"]:
            print("    not recognised by name: " + "; ".join(dict.fromkeys(c["not_recognised"])))
    print("\nInstalled plugins (from catalogs other than the company's and Anthropic's; each version once):")
    for c in plugins["checked"]:
        brings = ", ".join(f"{v} {k if v != 1 else k.replace('servers', 'server').rstrip('s')}"
                           for k, v in c["brings"].items()) or "nothing that runs"
        found = f"{c['findings']} finding(s)" if c["findings"] else "nothing found"
        print(f"- {c['plugin']} {c['version']} (installed for {c['installed_for']}): {brings}; {found}")
        if c["not_read"]:
            print(f"    not read ({len(c['not_read'])}): " + "; ".join(c["not_read"][:5])
                  + ("; ..." if len(c["not_read"]) > 5 else ""))
    if not plugins["checked"]:
        print("- none to check")
    if plugins["unchanged"]:
        print("- checked in an earlier run, same version (not checked again): " + "; ".join(plugins["unchanged"]))
    sk = plugins["skipped"]
    print(f"- skipped: {len(sk['company'])} from the company's catalogs, {len(sk['anthropic'])} from Anthropic's, "
          f"{len(sk['off'])} turned off")
    print("\nSources: " + "; ".join(SOURCES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
