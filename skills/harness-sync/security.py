#!/usr/bin/env python3
"""Security check of Claude Code harnesses, for harness-sync (read-only; never prints a secret value).

Looks for patterns a script can find reliably: secrets written into harness files, permission rules and modes
that let Claude act without asking, MCP servers that are unpinned or reached over plain HTTP, hooks that download
and run code or feed outside text into every session, and instructions that tell Claude to obey outside content.
It also adds up what each project lets Claude do without asking: reading text others wrote, reaching private
data, and sending data out or changing things. All three together is the "lethal trifecta" that Meta's Agents
Rule of Two warns against.
Each finding has a severity, where it is (file and line, or a settings key), why it matters in plain words, how
to fix it, the risk names it maps to in OWASP's Top 10 lists (LLM Applications, Agentic Applications, MCP), and
its CWE weakness type. Claude reviews every finding and adds what a script can't judge (SKILL.md, step 5).

Usage:
  python security.py                  # user level, Claude Desktop and every project inventory.py finds
  python security.py --project PATH   # user level, Claude Desktop and one project
  python security.py --selected       # user level, Claude Desktop and the projects picked with
                                      # inventory.py --select
  python security.py --json           # the same findings as JSON
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from bisect import bisect_left
from datetime import datetime
from json.decoder import scanstring
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventory as inv  # noqa: E402  (project discovery and helpers shared with the inventory)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SELF_DIRS = {Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent / "harness-library-refresh"}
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
        "An MCP server is downloaded in whatever version is newest each time it starts, so a bad release, or one "
        "whose tools quietly changed after you approved them, would run on your machine without anyone checking it.",
        "Pin a version you have checked, for example `package@1.2.3`."),
    "mcp-plain-http": (
        "LLM: Sensitive Information Disclosure; MCP: MCP01 Token Mismanagement & Secret Exposure",
        "An MCP server is reached over plain HTTP, so data and credentials travel unencrypted.",
        "Use the server's `https://` address."),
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
REDACT = [re.compile(p.pattern) for _, p in KNOWN_SECRETS] + [inv.SECRETISH]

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
    for p in REDACT:
        s = p.sub(lambda m: (m.group(1) + "***") if p is inv.SECRETISH else "<redacted>", s)
    return s


def known_secret(text: str) -> str | None:
    """The kind of the first known-format secret in `text`, skipping placeholders and variable references."""
    for name, pat in KNOWN_SECRETS:
        m = pat.search(text)
        if m and not (m.groups() and m.group(1) is not None
                      and (PLACEHOLDER.match(m.group(1)) or m.group(1)[:1] in "$%{<*")):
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

    def add(self, sev: str, check: str, level: str, path: Path | None, line: int | None, what: str) -> None:
        key = (check, str(path), line, what)
        if key in self.seen:
            return
        self.seen.add(key)
        risks, why, fix = CHECKS[check]
        self.items.append({"severity": sev, "check": check, "level": level,
                           "file": inv.tilde(path) if path else None, "line": line, "what": what,
                           "why": why, "fix": fix, "risks": risks, "cwe": CWE[check]})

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
        if re.search(r"(?i)[?&](token|key|api[_-]?key|access_token|secret|sig)=(?!\$\{)[^&\s]{8,}", url):
            sev, note = secret_severity(rep, path, base_sev)
            rep.add(sev, "secret-in-config", level, path, ln, f"{label}: a secret in its URL{note}")
        m = re.match(r"(?i)http://([^/:]+)", url)
        if m and m.group(1).lower() not in LOCAL_HOSTS:
            rep.add("high", "mcp-plain-http", level, path, ln, f"{label}: http://{m.group(1)}")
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
        m = re.match(r"(?i)\s*http://([^/:]+)", cmd)
        if m and m.group(1).lower() not in LOCAL_HOSTS:
            rep.add("medium", "mcp-plain-http", level, path, ln, f"{event} HTTP hook over http://{m.group(1)}")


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="check only this project (plus the user level and Claude Desktop)")
    ap.add_argument("--selected", action="store_true", help="check only the projects picked with inventory.py "
                                                            "--select (plus the user level and Claude Desktop)")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = ap.parse_args()
    if args.selected and args.project:
        ap.error("--selected and --project don't go together")
    if args.selected and not inv.load_selection():
        print("ERROR: no saved pick. Run inventory.py --list, ask the user which projects to scan, then --select")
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

    items = sorted(merge_secrets(rep.items),
                   key=lambda f: (ORDER.index(f["severity"]), f["level"], f["file"] or "", f["line"] or 0))
    counts = {s: sum(1 for f in items if f["severity"] == s) for s in ORDER}
    if args.json:
        print(json.dumps({"checked": {"projects": len(projects)}, "counts": counts, "findings": items,
                          "sources": SOURCES}, indent=2, ensure_ascii=False))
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
    print("\nSources: " + "; ".join(SOURCES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
