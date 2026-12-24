#!/usr/bin/env python3
"""Claude Code changelog entries newer than the last scan-and-repair run.

Downloads the raw CHANGELOG.md from github.com/anthropics/claude-code (the source of
https://code.claude.com/docs/en/changelog). If that fails it falls back to the local
cache ~/.claude/cache/changelog.md, which can be months old, and says so.

By default it prints only Added/Changed/Removed-style lines about the harness (CLAUDE.md,
memory, rules, skills, agents, hooks, plugins, settings, permissions, MCP...), leaving out
fixes, "Improved" lines and surfaces such as self-hosted runners; --all prints every line.

Usage:
  python changelog.py                 # versions after the one recorded in state.json
  python changelog.py --since 2.1.300 # versions after 2.1.300
  python changelog.py --last 30       # the newest 30 versions
  python changelog.py --all           # no filter
  python changelog.py --grep "rules?|CLAUDE\\.md"   # only lines about these terms
  python changelog.py --mark 2.1.330  # record 2.1.330 + today in state.json (end of a run)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import warnings
from datetime import date, datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# Python 3.14 on Windows warns about an unrelated malformed cert in the OS store; harmless here.
warnings.filterwarnings("ignore", message="Bad certificate in Windows certificate store")

URL = "https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md"
_CFG_ENV = os.environ.get("CLAUDE_CONFIG_DIR")
CONFIG_DIR = Path(_CFG_ENV) if _CFG_ENV else Path.home() / ".claude"
CACHE = CONFIG_DIR / "cache" / "changelog.md"
STATE = CONFIG_DIR / "harness-sync" / "state.json"
DEFAULT_LAST = 10

# A line is shown when it announces a change (KIND), touches the harness (HARNESS) and is not
# about a surface this skill never configures (NOISE). --all bypasses all three.
KIND = re.compile(r"^\s*[-*]\s*(\[[^\]]+\]\s*)?([A-Z][\w ./-]{0,30}:\s*)?"
                  r"(Added|Changed|Removed|Deprecated|Renamed|Reverted|Breaking|New)\b")
HARNESS = re.compile(
    r"(?i)(claude\.md|agents\.md|claude\.local|memor(y|ies)|\.claude/|\brules?\b|\bskills?\b|sub-?agents?|"
    r"\bagents?\b|\bhooks?\b|\bplugins?\b|marketplace|settings|permission|allow ?list|\bsandbox|\bmcp\b|"
    r"slash command|frontmatter|output.style|status ?line|add-?dir|additionalDirectories|@-?import|"
    r"auto.?compact|context window|\beffort\b|worktree|/(init|memory|agents|hooks|skills?|plugin|config|"
    r"permissions|doctor|context|compact|fork|loop)\b)"
)
NOISE = re.compile(r"(?i)(self-hosted runner|remote control|opentelemetry|/metrics|\bbedrock\b|vertex|"
                   r"agent platform|enterprise admin console)")
VERSION_HEAD = re.compile(r"^##\s+v?(\d+(?:\.\d+)+)")


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def fetch() -> tuple[str, str]:
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "harness-sync-script"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace"), "GitHub (live)"
    except Exception as e:  # noqa: BLE001
        if CACHE.is_file():
            when = datetime.fromtimestamp(CACHE.stat().st_mtime).strftime("%Y-%m-%d")
            return (CACHE.read_text(encoding="utf-8", errors="replace"),
                    f"LOCAL CACHE from {when} - live fetch failed ({type(e).__name__}); "
                    f"newer releases are missing, check https://code.claude.com/docs/en/changelog")
        sys.exit(f"Could not fetch {URL} ({e}) and there is no local cache at {CACHE}")


def parse(text: str) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        m = VERSION_HEAD.match(line)
        if m:
            out.append((m.group(1), []))
        elif out and line.strip():
            out[-1][1].append(line.rstrip())
    return out


def installed_version() -> str:
    exe = shutil.which("claude")
    if not exe:
        return "unknown (claude not on PATH)"
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, timeout=30)
        return r.stdout.decode("utf-8", "replace").strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", help="show versions newer than this one")
    ap.add_argument("--last", type=int, help=f"show the newest N versions (default {DEFAULT_LAST} on a first run)")
    ap.add_argument("--all", action="store_true", help="print every line, not only harness-related ones")
    ap.add_argument("--grep", metavar="REGEX", help="keep only lines matching REGEX (case-insensitive), "
                                                    "e.g. the suggestion's key terms; combines with --all")
    ap.add_argument("--mark", metavar="VERSION", help="record VERSION and today's date in state.json, then exit")
    args = ap.parse_args()

    if args.mark:
        if not re.fullmatch(r"\d+(?:\.\d+)+", args.mark):
            sys.exit(f"--mark expects a version like 2.1.330, got {args.mark!r}")
        try:
            state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
        except ValueError:
            sys.exit(f"{STATE} is not valid JSON; fix or remove it before --mark (it also holds the file snapshot)")
        state.update(last_changelog_version=args.mark, last_run=date.today().isoformat())
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"Recorded {args.mark} ({state['last_run']}) in {STATE}")
        return 0

    text, source = fetch()
    versions = parse(text)
    if not versions:
        sys.exit("No '## <version>' headings found - the changelog format may have changed.")
    state = load_state()
    since = args.since or (None if args.last else state.get("last_changelog_version"))
    if since:
        chosen = [(v, ls) for v, ls in versions if vtuple(v) > vtuple(since)]
        scope = f"versions after {since}"
    else:
        n = args.last or DEFAULT_LAST
        chosen = versions[:n]
        scope = f"newest {n} versions (no earlier run recorded)" if not args.last else f"newest {n} versions"

    try:
        grep = re.compile(args.grep, re.I) if args.grep else None
    except re.error as e:
        sys.exit(f"--grep is not a valid regex: {e}")
    print(f"Source: {source}")
    print(f"Newest in changelog: {versions[0][0]} | installed: {installed_version()} | "
          f"last run: {state.get('last_run', 'never')} at {state.get('last_changelog_version', '-')}")
    if not chosen:
        print(f"Nothing newer than {since}.")
        return 0
    shown_total = hidden_total = 0
    blocks = []
    for v, lines in chosen:
        keep = lines if args.all else [l for l in lines
                                       if KIND.match(l) and HARNESS.search(l) and not NOISE.search(l)]
        if grep:
            keep = [l for l in keep if grep.search(l)]
        hidden = len(lines) - len(keep)
        shown_total += len(keep)
        hidden_total += hidden
        if keep:
            blocks.append(f"\n## {v}" + (f"  ({hidden} other lines hidden)" if hidden else ""))
            blocks += keep
    print(f"Showing {scope}: {len(chosen)} versions, {shown_total} lines"
          + ("" if args.all else f" ({hidden_total} fixes/unrelated lines hidden; --all shows them)"))
    print("\n".join(blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
