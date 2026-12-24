#!/usr/bin/env python3
"""Practice library for scan-and-repair (format and rules: LIBRARY.md next to this script).

The library is shareable: one Markdown file per practice, with frontmatter, plus bundles/ and
skill-cards/ (one card per shared skill: what it is for, what it adds, where to install it). The
user's own choices (which practice or card was applied or declined where) are personal and live in
decisions.jsonl next to config.json, never inside the library.

Usage:
  python library.py list [--older-than VERSION]   # entries, bundles and skill cards, status, last verification
  python library.py check                         # format + sharing-safety lint; exit 1 on problems
  python library.py index                         # regenerate INDEX.md from the entries
  python library.py matrix [--target T] [--revised]
  python library.py deps ID --target T            # what ID requires, and whether T has it
  python library.py bundle ID --target T          # a bundle's practices in apply order, and what T has
  python library.py decide ID TARGET STATUS [--reason TEXT] [--item TEXT]
      ID: a practice or a skill card
      TARGET: "user" (user level), "desktop" (Claude Desktop config) or a project path
      STATUS: applied | declined | not-applicable | proposed
      --item: one use of the practice, decided on its own (the instruction a proposed check is for); without
              it the decision is for the practice at that target
  python library.py sync [--no-fetch]             # bring the shared library's new and changed entries into
                                                  # the local copy; local edits are kept
  python library.py share                         # what the local copy has that the shared library doesn't
  python library.py share ID...                   # send those entries as one branch, and print the page where
                                                  # their pull request to the maintainer is opened
  python library.py marketplaces                  # the marketplaces added here, the saved team pick marked
  python library.py marketplaces --team A,B       # save the team marketplaces (team_marketplaces in config.json)
  python library.py marketplaces NAME... [--plugin P] [--fetch-to DIR]
      # each plugin's skills, where to read them and the card that covers each; --fetch-to clones the plugins
      # that live in their own repository into DIR (only their manifest, skills and commands); delete DIR after

Overrides for testing: --library DIR, --decisions FILE; CLAUDE_CONFIG_DIR moves ~/.claude.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import quote

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOME = Path.home()
_CFG_ENV = os.environ.get("CLAUDE_CONFIG_DIR")
CONFIG_DIR = Path(_CFG_ENV) if _CFG_ENV else HOME / ".claude"
DATA_DIR = CONFIG_DIR / "harness-sync"
CONFIG_FILE = DATA_DIR / "config.json"

# Library sync: the shared copy is the plugin repository's library/ on one branch (library-source.json next to
# this script, or library_source in config.json); the installed plugin's own copy is the fallback.
SCRIPT_DIR = Path(__file__).resolve().parent
SOURCE_FILE = SCRIPT_DIR / "library-source.json"
BUNDLED_LIBRARY = SCRIPT_DIR.parent.parent / "library"
SYNC_STATE = DATA_DIR / "library-sync.json"
UPSTREAM_DIR = DATA_DIR / "library-upstream"
# The lines a re-check changes without changing the practice (LIBRARY.md): not an edit of the user's own.
CHECKED_LINES = re.compile(rb"(?m)^verified-(?:against|on):.*\n")
# Azure DevOps: a repository's address, and the resource its sign-in is for (the same in every organization).
AZURE_REPO = re.compile(r"^https://(?:[^/@\s]+@)?dev\.azure\.com/([^/\s]+)/([^/\s]+)/_git/([^/?#\s]+)/?$")

REQUIRED = ["id", "title", "category", "level", "mechanism", "applies-when", "sources",
            "verified-against", "verified-on", "updated", "status"]
BUNDLE_REQUIRED = ["id", "title", "applies-when", "practices", "verified-against", "verified-on", "updated",
                   "status"]
# A skill card points to a skill others can install; `get` is the one line allowed to name a plugin, its
# marketplace and the plugin's skills, which are often internal names.
CARD_REQUIRED = ["id", "title", "purpose", "does", "get", "updated", "status"]
CARD_SECTIONS = ["## Purpose", "## What it adds", "## Get it"]
_NAME = r"[A-Za-z0-9][A-Za-z0-9._-]*"
GET = re.compile(rf"^plugin: ({_NAME})@({_NAME})(?: skill: ({_NAME}(?:, {_NAME})*))?$")
PLUGIN_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
CATEGORIES = {"claude-md", "rules", "skills", "agents", "hooks", "settings", "permissions", "memory", "mcp",
              "plugins", "workflow", "models", "context"}
LEVELS = {"global", "project", "either"}
# baseline (the default) is proposed in every run; advanced only in an advanced run (scan-and-repair --advanced)
TIERS = {"baseline", "advanced"}
STATUSES = {"current", "superseded", "retired"}
DECISIONS = {"applied", "declined", "not-applicable", "proposed"}
SECTIONS = ["## Practice", "## Why", "## How"]
VERSION = re.compile(r"^\d+(?:\.\d+)+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# Sharing-safety patterns: anything that ties an entry to this machine, a person, a client or a network.
ABS_PATH = re.compile(r"(?<![\w`<])(?:[A-Za-z]:[\\/][^\s`)]*|/(?:Users|home|opt|srv|mnt|var|etc)/[^\s`)]+)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
URL = re.compile(r"https?://([^/\s)>\]`]+)[^\s)>\]`]*")
PRIVATE_HOSTS = re.compile(r"(?i)(dev\.azure\.com|visualstudio\.com|atlassian\.net|localhost|\.local$|\.internal$|"
                           r"\.corp$|\.lan$|^\d+\.\d+\.\d+\.\d+$)")
SECRET = re.compile(r"(?i)(\b(?:sk|ghp|gho|xox[abp]|AKIA)[-_][A-Za-z0-9]{8,}|(?:token|secret|password|passwd|"
                    r"api[_-]?key)\s*[=:]\s*[^\s<`*]{6,})")


def load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def library_dir(cfg: dict, override: str | None) -> Path:
    return Path(os.path.expanduser(override or cfg.get("library_dir") or str(DATA_DIR / "library")))


def frontmatter(text: str) -> tuple[dict[str, str], int]:
    """Return (fields, line number where the body starts). Lists stay as their raw text."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, 0
    end = text.find("\n---", 3)
    if end == -1:
        return {}, 0
    out: dict[str, str] = {}
    key = None
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            out[key] = m.group(2).strip().strip("\"'")
        elif key and line[:1] in (" ", "\t"):
            out[key] = (out[key] + "\n" + line.strip()).strip()
    return out, text[:end].count("\n") + 2


def entries(lib: Path) -> list[tuple[Path, dict[str, str], str]]:
    out = []
    if lib.is_dir():
        for p in sorted(lib.glob("*.md")):
            if p.name.upper() in ("INDEX.MD", "README.MD"):
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            fm, _ = frontmatter(text)
            out.append((p, fm, text))
    return out


def bundles(lib: Path) -> list[tuple[Path, dict[str, str], str]]:
    return entries(lib / "bundles")


def cards(lib: Path) -> list[tuple[Path, dict[str, str], str]]:
    return entries(lib / "skill-cards")


def ordered(members: list[str], es: dict) -> list[str]:
    """Members in apply order: each practice after the members it requires, otherwise as listed."""
    out: list[str] = []
    seen: set[str] = set()
    mset = set(members)

    def visit(n: str) -> None:
        if n in seen:
            return
        seen.add(n)
        for r in as_list(es.get(n, {}).get("requires")):
            if r in mset:
                visit(r)
        out.append(n)

    for m in members:
        visit(m)
    return out


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split(".")) if VERSION.match(v or "") else (0,)


def as_list(v: str | None) -> list[str]:
    """Frontmatter list: '[a, b]', a single value, or '- a' lines."""
    v = (v or "").strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
    out = []
    for line in v.split("\n"):
        line = line.strip()
        line = line[2:] if line.startswith("- ") else line
        line = line.strip().strip("\"'")
        if line:
            out.append(line)
    return out


def latest_decisions(dec: Path) -> dict[tuple[str, str], dict]:
    """The latest decision per practice and target. A decision on one item (--item) is not one on the practice."""
    latest: dict[tuple[str, str], dict] = {}
    for d in load_decisions(dec):
        if not d.get("item"):
            latest[(d.get("practice"), d.get("target"))] = d  # file order = time order; last wins
    return latest


def item_key(item: str) -> str:
    return " ".join(str(item).lower().split())


def latest_items(dec: Path) -> dict[tuple[str, str, str], dict]:
    """The latest decision per practice, target and item (decide --item), items compared without case and spacing."""
    latest: dict[tuple[str, str, str], dict] = {}
    for d in load_decisions(dec):
        if d.get("item"):
            latest[(d.get("practice"), d.get("target"), item_key(d["item"]))] = d
    return latest


def satisfied(pid: str, target: str, es: dict, latest: dict) -> str | None:
    """How `target` has practice `pid`: applied there, or (global/either entries) applied at user level."""
    d = latest.get((pid, target))
    if d and d.get("status") == "applied":
        return f"applied at target {d.get('date')}"
    if target != "user" and es.get(pid, {}).get("level") in ("global", "either"):
        u = latest.get((pid, "user"))
        if u and u.get("status") == "applied":
            return f"via user level {u.get('date')} (only for this user; teammates need their own)"
    return None


def unmet_requires(pid: str, target: str, es: dict, latest: dict) -> list[str]:
    unmet, seen, stack = [], set(), list(as_list(es.get(pid, {}).get("requires")))
    while stack:
        r = stack.pop()
        if r in seen:
            continue
        seen.add(r)
        if not satisfied(r, target, es, latest):
            unmet.append(r)
        stack += as_list(es.get(r, {}).get("requires"))
    return sorted(unmet)


# ---------- commands ----------

def tier_tag(fm: dict) -> str:
    """", advanced" for an advanced practice; nothing for baseline, the default, so those lines stay as they were."""
    return ", advanced" if fm.get("tier") == "advanced" else ""


def advanced_count(es: list) -> str:
    n = sum(1 for _, fm, _ in es if fm.get("tier") == "advanced")
    return f"; {n} advanced (proposed only in an advanced run)" if n else ""


def cmd_list(lib: Path, older_than: str | None) -> int:
    es = entries(lib)
    if not es:
        print(f"Library {lib} is empty.")
        return 0
    shown = 0
    for p, fm, _ in es:
        va = fm.get("verified-against", "?")
        if older_than and vtuple(va) >= vtuple(older_than):
            continue
        shown += 1
        print(f"- {fm.get('id', p.stem)} [{fm.get('category', '?')}, {fm.get('level', '?')}, "
              f"{fm.get('status', '?')}{tier_tag(fm)}] verified {va} on {fm.get('verified-on', '?')}, "
              f"updated {fm.get('updated', '?')}: {fm.get('title', '')}")
    bs = bundles(lib)
    if bs:
        print("\nBundles:")
        for p, fm, _ in bs:
            n, o = len(as_list(fm.get("practices"))), len(as_list(fm.get("optional")))
            print(f"- {fm.get('id', p.stem)} [{fm.get('status', '?')}] {n} practices"
                  + (f" + {o} optional" if o else "")
                  + f", verified {fm.get('verified-against', '?')}: {fm.get('title', '')}")
    cs = cards(lib)
    if cs:
        print("\nSkill cards:")
        for p, fm, _ in cs:
            print(f"- {fm.get('id', p.stem)} [{fm.get('status', '?')}] updated {fm.get('updated', '?')}: "
                  f"{fm.get('title', '')} ({fm.get('get', '?')})")
    versions = [fm.get("verified-against", "") for _, fm, _ in es + bs
                if VERSION.match(fm.get("verified-against", ""))]
    oldest = min(versions, key=vtuple) if versions else "-"
    print(f"\n{shown} of {len(es)} entries shown, {len(bs)} bundles, {len(cs)} skill cards; "
          f"oldest verified-against: {oldest}; library: {lib}")
    return 0


# Account names that are common words, not a person's name: containers, dev containers, CI runners and shared
# machines use them, and counting them would flag ordinary words ("user", "root") all over the library.
GENERIC_ACCOUNTS = {
    "admin", "administrator", "app", "builder", "codespace", "codespaces", "default", "dev", "developer", "docker",
    "guest", "home", "jenkins", "node", "owner", "root", "runner", "ubuntu", "user", "users", "vagrant", "vscode",
}


def private_terms(cfg: dict) -> list[str]:
    terms = [t for t in cfg.get("private_terms", []) if t and len(t) >= 3]
    # The user's own name, from the home folder (e.g. "first.last" -> "first", "last"); not a generic account name.
    terms += [t for t in re.split(r"[^A-Za-z]+", HOME.name) if len(t) >= 3 and t.lower() not in GENERIC_ACCOUNTS]
    return sorted(set(terms), key=str.lower)


def sharing_scanner(cfg: dict):
    """Sharing safety, for `check` and for the plugin repository's own check of its skill text: a function
    (rel, text, get_line_ok=False) -> problems, one per thing that ties the text to a machine, person, client or
    network. A skill card's `get:` line may name a plugin and its marketplace (get_line_ok); nothing else may."""
    terms = private_terms(cfg)
    term_res = [(t, re.compile(rf"(?i)(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])")) for t in terms]
    extra_hosts = [h.lower() for h in cfg.get("private_hosts", [])]

    def scan(rel: str, text: str, get_line_ok: bool = False) -> list[str]:
        problems: list[str] = []
        for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
            for rx, what in ((ABS_PATH, "absolute path"), (EMAIL, "email address"), (IPV4, "IP address"),
                             (SECRET, "credential-like value")):
                m = rx.search(line)
                if m:
                    problems.append(f"{rel}:{n}: {what} '{m.group(0)[:60]}' - use a placeholder")
            for m in URL.finditer(line):
                shown = m.group(1).lower().rsplit("@", 1)[-1]  # without its user part: a token may sit there
                host = re.sub(r":\d*$", "", shown)  # and compared without its port, so `.internal$` still matches
                if PRIVATE_HOSTS.search(host) or any(host == h or host.endswith("." + h) for h in extra_hosts):
                    problems.append(f"{rel}:{n}: private/internal URL host '{shown}'")
            if get_line_ok and line.startswith("get:") and GET.match(line[len("get:"):].strip()):
                continue
            for t, rx in term_res:
                if rx.search(line):
                    problems.append(f"{rel}:{n}: private term '{t}' (client, project, person or host name)")
        return problems

    return scan


def cmd_check(lib: Path, cfg: dict) -> int:
    problems: list[str] = []
    es = entries(lib)
    ids = {fm.get("id") for _, fm, _ in es}
    by_id = {fm.get("id"): fm for _, fm, _ in es}
    # requires must not form a cycle
    state: dict[str, int] = {}

    def visit(n: str, path: list[str]) -> None:
        if state.get(n) == 2 or n not in by_id:
            return
        if state.get(n) == 1:
            problems.append(f"requires cycle: {' -> '.join(path + [n])}")
            return
        state[n] = 1
        for r in as_list(by_id[n].get("requires")):
            visit(r, path + [n])
        state[n] = 2

    for n in sorted(i for i in ids if i):
        visit(n, [])
    sharing = sharing_scanner(cfg)

    def scan(rel: str, text: str, get_line_ok: bool = False) -> None:
        problems.extend(sharing(rel, text, get_line_ok))

    def dated(rel: str, fm: dict) -> None:
        if fm.get("status") and fm["status"] not in STATUSES:
            problems.append(f"{rel}: status '{fm['status']}' not in {sorted(STATUSES)}")
        if fm.get("verified-against") and not VERSION.match(fm["verified-against"]):
            problems.append(f"{rel}: verified-against '{fm['verified-against']}' is not a version")
        for k in ("verified-on", "updated"):
            if fm.get(k) and not DATE.match(fm[k]):
                problems.append(f"{rel}: {k} '{fm[k]}' is not YYYY-MM-DD")

    for p, fm, text in es:
        rel = p.name
        raw = p.read_bytes()
        if b"\r\n" in raw:
            problems.append(f"{rel}: CRLF line endings (library files are LF)")
        if not fm:
            problems.append(f"{rel}: no frontmatter")
            continue
        for k in REQUIRED:
            if not fm.get(k):
                problems.append(f"{rel}: missing frontmatter field '{k}'")
        if fm.get("id") and (fm["id"] != p.stem or not ID.match(fm["id"])):
            problems.append(f"{rel}: id '{fm['id']}' must be kebab-case and equal the file name")
        if fm.get("category") and fm["category"] not in CATEGORIES:
            problems.append(f"{rel}: category '{fm['category']}' not in {sorted(CATEGORIES)}")
        if fm.get("level") and fm["level"] not in LEVELS:
            problems.append(f"{rel}: level '{fm['level']}' not in {sorted(LEVELS)}")
        if fm.get("tier") and fm["tier"] not in TIERS:
            problems.append(f"{rel}: tier '{fm['tier']}' not in {sorted(TIERS)}")
        elif fm.get("tier", "baseline") == "baseline":
            advanced = [r for r in as_list(fm.get("requires")) if by_id.get(r, {}).get("tier") == "advanced"]
            if advanced:
                problems.append(f"{rel}: a baseline practice requires advanced {', '.join(advanced)}, which a basic "
                                f"run doesn't propose: mark it advanced too, or drop the requirement")
        dated(rel, fm)
        if fm.get("status") == "superseded":
            sb = fm.get("superseded-by", "")
            if not sb:
                problems.append(f"{rel}: superseded entries need superseded-by (an id, or 'native: <feature>')")
            elif not sb.startswith("native:") and sb not in ids:
                problems.append(f"{rel}: superseded-by '{sb}' is not an entry id")
        if fm.get("status") == "current":
            for s in SECTIONS:
                if not re.search(rf"(?m)^{re.escape(s)}\b", text):
                    problems.append(f"{rel}: missing section '{s}'")
        for field in ("requires", "related"):
            for r in as_list(fm.get(field)):
                if r == fm.get("id"):
                    problems.append(f"{rel}: {field} lists the entry itself")
                elif r not in by_id:
                    problems.append(f"{rel}: {field} '{r}' is not an entry id")
                elif field == "requires" and fm.get("status") == "current" and \
                        by_id[r].get("status") in ("superseded", "retired"):
                    problems.append(f"{rel}: requires '{r}', which is {by_id[r]['status']}; "
                                    f"point to its replacement ({by_id[r].get('superseded-by', '-')})")

        scan(rel, text)

    # ---- bundles ----
    bs = bundles(lib)
    bundle_ids = {fm.get("id") for _, fm, _ in bs}

    def closure(pid: str) -> set[str]:
        out: set[str] = set()
        stack = list(as_list(by_id.get(pid, {}).get("requires")))
        while stack:
            r = stack.pop()
            if r not in out:
                out.add(r)
                stack += as_list(by_id.get(r, {}).get("requires"))
        return out

    for p, fm, text in bs:
        rel = "bundles/" + p.name
        if b"\r\n" in p.read_bytes():
            problems.append(f"{rel}: CRLF line endings (library files are LF)")
        if not fm:
            problems.append(f"{rel}: no frontmatter")
            continue
        for k in BUNDLE_REQUIRED:
            if not fm.get(k):
                problems.append(f"{rel}: missing frontmatter field '{k}'")
        bid = fm.get("id", "")
        if bid and (bid != p.stem or not ID.match(bid)):
            problems.append(f"{rel}: id '{bid}' must be kebab-case and equal the file name")
        if bid in ids:
            problems.append(f"{rel}: id '{bid}' is also a practice id; give the bundle its own name")
        dated(rel, fm)
        if fm.get("status") == "superseded" and fm.get("superseded-by") not in bundle_ids:
            problems.append(f"{rel}: superseded bundles need superseded-by naming another bundle")
        practices, optional = as_list(fm.get("practices")), as_list(fm.get("optional"))
        members = practices + optional
        for m in members:
            if m not in by_id:
                problems.append(f"{rel}: '{m}' is not a practice id")
            elif fm.get("status") == "current" and by_id[m].get("status") != "current":
                problems.append(f"{rel}: '{m}' is {by_id[m].get('status')}; replace it with "
                                f"{by_id[m].get('superseded-by', 'its successor')}")
        for m in members:
            missing = sorted(r for r in closure(m) if r not in members)
            if missing:
                problems.append(f"{rel}: '{m}' requires {', '.join(missing)}, which the bundle does not include")
        if fm.get("status") == "current" and not re.search(r"(?m)^## Purpose\b", text):
            problems.append(f"{rel}: missing section '## Purpose'")
        scan(rel, text)

    # ---- skill cards ----
    cs = cards(lib)
    card_ids = {fm.get("id") for _, fm, _ in cs}
    carded: dict[str, str] = {}  # "plugin@marketplace[ skill s]" -> the current card naming it
    for p, fm, text in cs:
        rel = "skill-cards/" + p.name
        if b"\r\n" in p.read_bytes():
            problems.append(f"{rel}: CRLF line endings (library files are LF)")
        if not fm:
            problems.append(f"{rel}: no frontmatter")
            continue
        for k in CARD_REQUIRED:
            if not fm.get(k):
                problems.append(f"{rel}: missing frontmatter field '{k}'")
        cid = fm.get("id", "")
        if cid and (cid != p.stem or not ID.match(cid)):
            problems.append(f"{rel}: id '{cid}' must be kebab-case and equal the file name")
        if cid in ids or cid in bundle_ids:
            problems.append(f"{rel}: id '{cid}' is also a practice or bundle id; give the card its own name")
        dated(rel, fm)
        m = GET.match(fm.get("get", ""))
        if fm.get("get") and not m:
            problems.append(f"{rel}: get '{fm['get']}' must be 'plugin: <plugin>@<marketplace>', optionally "
                            f"followed by ' skill: <name>[, <name>]'")
        elif m and fm.get("status") == "current":
            for s in (m.group(3) or "").split(", "):
                key = f"{m.group(1)}@{m.group(2)} skill {s}" if s else f"{m.group(1)}@{m.group(2)}"
                if key in carded:
                    problems.append(f"{rel}: {key} is also on current card '{carded[key]}'; one card per job")
                carded.setdefault(key, cid)
        if fm.get("plugin-version") and not PLUGIN_VERSION.match(fm["plugin-version"]):
            problems.append(f"{rel}: plugin-version '{fm['plugin-version']}' must be a version or a commit")
        if fm.get("status") == "superseded" and fm.get("superseded-by") not in card_ids:
            problems.append(f"{rel}: superseded cards need superseded-by naming another skill card")
        for r in as_list(fm.get("requires")):
            if r not in by_id:
                problems.append(f"{rel}: requires '{r}' is not a practice id")
        if fm.get("status") == "current":
            for s in CARD_SECTIONS:
                if not re.search(rf"(?m)^{re.escape(s)}\b", text):
                    problems.append(f"{rel}: missing section '{s}'")
        scan(rel, text, get_line_ok=True)

    for line in problems:
        print(line)
    print(f"\n{len(problems)} problem(s) in {len(es)} entries, {len(bs)} bundles and {len(cs)} skill cards ({lib})")
    return 1 if problems else 0


def cmd_index(lib: Path) -> int:
    es = entries(lib)
    lib.mkdir(parents=True, exist_ok=True)
    lines = ["# Harness practice library", "",
             "Generated by `library.py index` - do not edit by hand. One file per practice; format and rules",
             "in LIBRARY.md of the scan-and-repair skill.", "",
             f"{len(es)} practices: " + ", ".join(
                 f"{sum(1 for _, fm, _ in es if fm.get('status') == s)} {s}" for s in sorted(STATUSES))
             + advanced_count(es), ""]
    bs = bundles(lib)
    if bs:
        lines += ["## Bundles", "", "Practices that work together; adopt them as a set.", ""]
        for p, fm, _ in sorted(bs, key=lambda x: x[1].get("title", "")):
            status = "" if fm.get("status") == "current" else f" **{fm.get('status')}**"
            n, o = len(as_list(fm.get("practices"))), len(as_list(fm.get("optional")))
            when = " ".join(fm.get("applies-when", "").split())
            lines.append(f"- [{fm.get('title', p.stem)}](bundles/{p.name}){status} - {n} practices"
                         + (f" + {o} optional" if o else "") + f"; applies when: {when}")
        lines.append("")
    cs = cards(lib)
    if cs:
        lines += ["## Skill cards", "", "Skills others can install; scan-and-repair compares a user's own skills with them.", ""]
        for p, fm, _ in sorted(cs, key=lambda x: x[1].get("title", "")):
            status = "" if fm.get("status") == "current" else f" **{fm.get('status')}**"
            purpose = " ".join(fm.get("purpose", "").split())
            lines.append(f"- [{fm.get('title', p.stem)}](skill-cards/{p.name}){status} - for: {purpose}; "
                         f"get it: `{fm.get('get', '?')}`")
        lines.append("")
    by_cat: dict[str, list] = {}
    for p, fm, _ in es:
        by_cat.setdefault(fm.get("category", "?"), []).append((p, fm))
    for cat in sorted(by_cat):
        lines += [f"## {cat}", ""]
        for p, fm in sorted(by_cat[cat], key=lambda x: x[1].get("title", "")):
            status = "" if fm.get("status") == "current" else f" **{fm.get('status')}**"
            when = " ".join(fm.get("applies-when", "").split())
            req = as_list(fm.get("requires"))
            tier = " (advanced)" if fm.get("tier") == "advanced" else ""
            lines.append(f"- [{fm.get('title', p.stem)}]({p.name}){status}{tier} - {fm.get('level', '?')}, "
                         f"{fm.get('mechanism', '?')}; applies when: {when}"
                         + (f"; requires: {', '.join(req)}" if req else ""))
        lines.append("")
    (lib / "INDEX.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {lib / 'INDEX.md'} ({len(es)} entries, {len(bs)} bundles, {len(cs)} skill cards)")
    return 0


def norm_target(t: str) -> str:
    if t in ("user", "desktop"):
        return t
    s = os.path.abspath(os.path.expanduser(t)).replace("\\", "/")
    return s[0].upper() + s[1:] if len(s) > 1 and s[1] == ":" else s


def load_decisions(path: Path) -> list[dict]:
    out = []
    if path.is_file():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    print(f"WARNING: {path.name}:{n} is not valid JSON, skipped")
    return out


def cmd_decide(lib: Path, dec: Path, pid: str, target: str, status: str, reason: str,
               item: str | None = None) -> int:
    if pid not in {fm.get("id") for _, fm, _ in entries(lib) + cards(lib)}:
        sys.exit(f"No library entry or skill card with id '{pid}' in {lib}")
    if status not in DECISIONS:
        sys.exit(f"STATUS must be one of {sorted(DECISIONS)}")
    if item is not None and not item.strip():
        sys.exit("ITEM must not be empty: leave --item out to decide on the practice itself")
    t = norm_target(target)
    if t not in ("user", "desktop") and not os.path.isdir(t):
        sys.exit(f"TARGET must be 'user', 'desktop' or an existing project folder: {t}")
    rec = {"date": date.today().isoformat(), "practice": pid, "target": t, "status": status}
    if item is not None:
        rec["item"] = " ".join(item.split())
    if reason:
        rec["reason"] = reason
    dec.parent.mkdir(parents=True, exist_ok=True)
    with dec.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    what = pid + (f" [{rec['item']}]" if item is not None else "")
    print(f"Recorded: {what} -> {t}: {status}" + (f" ({reason})" if reason else ""))
    return 0


def cmd_deps(lib: Path, dec: Path, pid: str, target: str) -> int:
    es = {fm.get("id"): fm for _, fm, _ in entries(lib)}
    if pid not in es:
        sys.exit(f"No library entry with id '{pid}' in {lib}")
    latest = latest_decisions(dec)
    t = norm_target(target)
    print(f"{pid} for {t}: {satisfied(pid, t, es, latest) or 'not applied'}")
    seen: set[str] = set()

    def walk(n: str, depth: int) -> None:
        for r in as_list(es.get(n, {}).get("requires")):
            fm = es.get(r)
            if fm is None:
                print(f"{'    ' * depth}- {r}: UNKNOWN entry")
                continue
            how = satisfied(r, t, es, latest)
            if not how:
                d = latest.get((r, t))
                how = "MISSING" + (f" ({d['status']} {d.get('date')}"
                                   + (f": {d['reason']}" if d.get("reason") else "") + ")" if d else "")
            extra = f", superseded by {fm.get('superseded-by')}" if fm.get("status") == "superseded" else ""
            print(f"{'    ' * depth}- {r} [{fm.get('level', '?')}, {fm.get('status', '?')}{extra}{tier_tag(fm)}]: "
                  f"{how}")
            if r not in seen:
                seen.add(r)
                walk(r, depth + 1)

    walk(pid, 1)
    if not as_list(es[pid].get("requires")):
        print("    requires nothing")
    return 0


def cmd_bundle(lib: Path, dec: Path, bid: str, target: str) -> int:
    es = {fm.get("id"): fm for _, fm, _ in entries(lib)}
    bs = {fm.get("id"): fm for _, fm, _ in bundles(lib)}
    if bid not in bs:
        sys.exit(f"No bundle with id '{bid}' in {lib / 'bundles'}")
    b = bs[bid]
    practices, optional = as_list(b.get("practices")), as_list(b.get("optional"))
    latest = latest_decisions(dec)
    t = norm_target(target)
    order = ordered(practices + optional, es)
    have, rows = 0, []
    for i, pid in enumerate(order, 1):
        fm = es.get(pid)
        if fm is None:
            rows.append(f"{i}. {pid}: UNKNOWN practice")
            continue
        how = satisfied(pid, t, es, latest)
        if how:
            have += 1
        else:
            d = latest.get((pid, t))
            how = "MISSING"
            if d:
                how += f" ({d['status']} {d.get('date')}" + (f": {d['reason']}" if d.get("reason") else "") + ")"
            if fm.get("level") == "global" and t not in ("user", "desktop"):
                how += " -> belongs at user level"
            elif fm.get("level") == "project" and t in ("user", "desktop"):
                how += " -> belongs in each project"
        opt = ", optional" if pid in optional and pid not in practices else ""
        rows.append(f"{i}. {pid} [{fm.get('level', '?')}{opt}{tier_tag(fm)}]: {how}")
    print(f"{bid} for {t}: {have} of {len(order)} in place [{b.get('status', '?')}]: {b.get('title', '')}")
    print("\n".join(rows))
    return 0


def cmd_matrix(lib: Path, dec: Path, target: str | None, revised_only: bool) -> int:
    es = {fm.get("id"): fm for _, fm, _ in entries(lib)}
    es.update({fm.get("id"): {**fm, "level": "skill card"} for _, fm, _ in cards(lib)})
    latest = latest_decisions(dec)
    items = latest_items(dec)
    want = norm_target(target) if target else None
    rows = 0
    for pid in sorted(es):
        fm = es[pid]
        decs = [d for (p, t), d in latest.items() if p == pid and (not want or t == want)]
        decs += [d for (p, t, _i), d in items.items() if p == pid and (not want or t == want)]
        out = []
        for d in sorted(decs, key=lambda x: (x["target"], item_key(x.get("item", "")))):
            revised = fm.get("updated", "") > d.get("date", "") and d.get("status") in ("applied", "declined")
            if revised_only and not revised:
                continue
            flag = "  REVISED since this decision" if revised else ""
            if d.get("status") == "applied":
                unmet = unmet_requires(pid, d["target"], es, latest)
                flag += f"  REQUIRES UNMET: {', '.join(unmet)}" if unmet else ""
            why = f" ({d['reason']})" if d.get("reason") else ""
            item = f" [{' '.join(str(d['item']).split())}]" if d.get("item") else ""
            out.append(f"    {d['target']}{item}: {d['status']} {d['date']}{why}{flag}")
        if revised_only and not out:
            continue
        rows += 1
        print(f"{pid} [{fm.get('status', '?')}, {fm.get('level', '?')}{tier_tag(fm)}, "
              f"updated {fm.get('updated', '?')}]")
        print("\n".join(out) if out else "    no decisions yet")
    if not rows:
        print("Nothing to show." if es else f"Library {lib} is empty.")
    return 0


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run git without ever prompting: a missing or expired login fails fast instead of hanging."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)


def git_error(r: subprocess.CompletedProcess) -> str:
    """git's own reason (its first 'fatal:' line), with any login inside a URL masked."""
    lines = [ln.strip() for ln in (r.stderr or r.stdout or "").splitlines() if ln.strip()]
    line = next((ln for ln in lines if ln.lower().startswith("fatal:")), lines[0] if lines else "")
    return USERINFO.sub("***@", line)[:200] or f"exit code {r.returncode}"


def fetch_upstream(src: dict) -> tuple[Path | None, str]:
    """Shallow clone or update of the shared repository; returns (its library folder, label) or (None, why)."""
    url, branch, sub = src.get("url"), src.get("branch") or "main", src.get("path") or "library"
    if not url:
        return None, "no shared library source is configured"
    try:
        if (UPSTREAM_DIR / ".git").is_dir():
            git("remote", "set-url", "origin", url, cwd=UPSTREAM_DIR)
            r = git("fetch", "-q", "--depth", "1", "origin", branch, cwd=UPSTREAM_DIR)
            if r.returncode == 0:
                r = git("reset", "-q", "--hard", "FETCH_HEAD", cwd=UPSTREAM_DIR)
        else:
            if UPSTREAM_DIR.exists():
                shutil.rmtree(UPSTREAM_DIR)
            UPSTREAM_DIR.parent.mkdir(parents=True, exist_ok=True)
            r = git("clone", "-q", "--depth", "1", "--single-branch", "--branch", branch, url, str(UPSTREAM_DIR))
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"git failed ({type(e).__name__})"
    if r.returncode != 0:
        return None, "git failed: " + git_error(r)
    head = git("rev-parse", "--short", "HEAD", cwd=UPSTREAM_DIR).stdout.strip()
    folder = UPSTREAM_DIR / sub
    if not folder.is_dir():
        return None, f"branch {branch} has no {sub}/ folder"
    return folder, f"{url} ({branch} @ {head})"


def library_files(folder: Path) -> dict[str, bytes]:
    """Every entry and bundle file under a library folder, LF-normalised, keyed by its relative path."""
    out: dict[str, bytes] = {}
    if folder.is_dir():
        for p in sorted(folder.rglob("*.md")):
            rel = p.relative_to(folder).as_posix()
            if rel.upper() != "INDEX.MD":
                out[rel] = p.read_bytes().replace(b"\r\n", b"\n")
    return out


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def content(data: bytes) -> str:
    """The digest of an entry without its verified-against and verified-on lines (the first two, its frontmatter)."""
    return digest(CHECKED_LINES.sub(b"", data, count=2))


def shared_source(cfg: dict) -> dict:
    """Where the shared library is: library-source.json, with library_source in config.json over it. Another
    address drops the pull request settings with it: they belong to the repository they were written for."""
    try:
        src = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        src = {}
    own = cfg.get("library_source") or {}
    if own.get("url") and own["url"] != src.get("url"):
        src.pop("pull_requests", None)
    src.update(own)
    return src


def sync_state() -> dict:
    try:
        return json.loads(SYNC_STATE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def save_sync_state(state: dict) -> None:
    SYNC_STATE.parent.mkdir(parents=True, exist_ok=True)
    SYNC_STATE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def cmd_sync(lib: Path, cfg: dict, no_fetch: bool) -> int:
    """Bring the shared library's new and changed files into the local library folder.

    A file the user changed since the last sync is kept as it is (deleting it takes the shared version next
    time); files only the local copy has are kept; nothing is ever deleted. Writes library-sync.json with the
    hash of each file as last synced, which is how a local edit is told apart from an older shared version, and
    the same without the lines a re-check changes ("content"): a file a library update only re-checked is not an edit,
    so it still takes the next shared version. An entry the user sent (cmd_share) and that is now shared, as it
    was sent or as the maintainer changed it, takes the shared version too.
    """
    if cfg.get("library_sync") is False:
        print(f"Library sync is off (library_sync: false in {CONFIG_FILE}); using {lib} as it is.")
        return 0
    src = shared_source(cfg)
    source, label, problem = None, "", ""
    if not no_fetch:
        source, label = fetch_upstream(src)
        if source is None:
            problem, label = label, ""
    if source is None and BUNDLED_LIBRARY.is_dir():
        source, label = BUNDLED_LIBRARY, "the copy inside the installed plugin"
    if source is None:
        print(f"Library not synced ({problem or 'no source found'}); using {lib} as it is.")
        return 0
    if lib.exists() and source.resolve() == lib.resolve():
        print(f"Library {lib} is the shared copy itself; nothing to sync.")
        return 0

    state = sync_state()
    synced: dict[str, str] = dict(state.get("files") or {})
    contents: dict[str, str] = dict(state.get("content") or {})
    sent: dict[str, dict] = dict(state.get("sent") or {})
    shared, local = library_files(source), library_files(lib)
    # The plugin's own copy can be older than what an earlier sync fetched: from it, only add missing files.
    add_only = source == BUNDLED_LIBRARY
    added, updated, kept, gone = [], [], [], []
    for rel, data in shared.items():
        cur = local.get(rel)
        if synced.get(rel) == digest(data):  # also fills in "content" for a file an older version synced
            contents[rel] = content(data)
        same = cur is not None and content(cur) == content(data)
        if cur == data or (same and synced.get(rel) != digest(cur)):  # the same practice; re-checked here at most
            synced[rel], contents[rel] = digest(data), content(data)
            sent.pop(rel, None)
        elif cur is None or (not add_only and (
                synced.get(rel) == digest(cur) or contents.get(rel) == content(cur)
                or (rel not in synced and sent.get(rel, {}).get("content") == content(cur)))):
            dest = lib / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            (added if cur is None else updated).append(rel)
            synced[rel], contents[rel] = digest(data), content(data)
            sent.pop(rel, None)
        elif not add_only:
            kept.append(rel)
    for rel, cur in local.items():
        if not add_only and rel not in shared and (synced.get(rel) == digest(cur)
                                                   or contents.get(rel) == content(cur)):
            gone.append(rel)
    only_local = [r for r in local if r not in shared and r not in gone]

    if added or updated or not (lib / "INDEX.md").exists():
        cmd_index(lib)
    save_sync_state({"source": label, "synced-on": date.today().isoformat(), "files": synced, "content": contents,
                     "sent": sent})

    print(f"Library synced from {label} into {lib}: {len(added)} added, {len(updated)} updated, "
          f"{len(kept)} kept with local edits, {len(only_local)} only in the local copy.")
    if problem:
        print(f"  The shared copy couldn't be fetched ({problem}), so the plugin's own copy was used. "
              f"To sign in once: git ls-remote {src.get('url')}")
    for rel in (added if len(added) <= 10 else []) + updated:
        print(f"  {'added' if rel in added else 'updated'}: {rel}")
    for rel in kept:
        print(f"  kept your edits: {rel} (delete the file to take the shared version at the next sync)")
    for rel in gone:
        print(f"  no longer in the shared copy, kept here: {rel}")
    return 0


# ---------- share: send local entries to the shared library as a pull request ----------
# library-source.json's "pull_requests" turns it on: "branches" is the folder the branches go into. The branch is
# pushed with the user's own git sign-in, and the user opens the pull request on the page linked. A rule in the shared
# repository adds the maintainer as its reviewer.

def offers(lib: Path, folder: Path, state: dict) -> tuple[list[dict], int]:
    """What the local copy has that the shared one doesn't: [{rel, id, title, new, problem, sent}], and how many
    entries differ only because they were re-checked (nothing to send)."""
    shared, local = library_files(folder), library_files(lib)
    synced, contents, sent = (state.get(k) or {} for k in ("files", "content", "sent"))
    out, checked = [], 0
    for rel, cur in local.items():
        data = shared.get(rel)
        if data == cur:
            continue
        if data is not None and content(data) == content(cur):
            checked += 1
            continue
        as_synced = synced.get(rel) == digest(cur) or contents.get(rel) == content(cur)
        if as_synced:  # the user's copy is an older shared version, or the shared copy dropped it
            continue
        fm, _ = frontmatter(cur.decode("utf-8", "replace"))
        problem = ""
        if data is not None and synced.get(rel) != digest(data) and contents.get(rel) != content(data):
            problem = "the shared version changed too since your last sync; sending yours would undo that change"
        before = sent.get(rel) or {}
        out.append({"rel": rel, "id": Path(rel).stem, "title": fm.get("title") or Path(rel).stem, "new": data is None,
                    "problem": problem, "sent": before if before.get("content") == content(cur) else None})
    return out, checked


def check_problems(lib: Path, cfg: dict) -> Counter:
    """What `check` reports for a library, without line numbers, so two states of it can be compared."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cmd_check(lib, cfg)
    return Counter(re.sub(r"(\.md):\d+:", r"\1:", ln) for ln in buf.getvalue().splitlines()
                   if ln.strip() and " problem(s) in " not in ln)


def create_page(url: str, branch: str, target: str, push_output: str) -> str:
    """The page to open the pull request on: the one the server named when the branch was pushed, else built."""
    m = re.search(r"https://\S*pullrequestcreate\S*", push_output)
    if m:
        return USERINFO.sub("", m.group(0))
    a = AZURE_REPO.match(url)
    if not a:
        return ""
    return (f"https://dev.azure.com/{a.group(1)}/{a.group(2)}/_git/{a.group(3)}/pullrequestcreate"
            f"?sourceRef={quote(branch, safe='')}&targetRef={quote(target, safe='')}")


def cmd_share(lib: Path, cfg: dict, ids: list[str]) -> int:
    """List what the local copy could give to the shared library, or send the named entries for one pull request.

    Sending makes a branch from the shared library as it is now, adds the entries, and refuses when `check` finds a
    problem the shared library doesn't have already. INDEX.md stays out: every sync writes its own, and two open
    requests would conflict in it. What was sent is kept in library-sync.json, so it isn't offered again.
    """
    if cfg.get("library_sync") is False:
        print(f"{lib} is a working copy of the shared library (library_sync: false in {CONFIG_FILE}): commit there.")
        return 1 if ids else 0
    src = shared_source(cfg)
    rules, url, target = src.get("pull_requests") or {}, src.get("url") or "", src.get("branch") or "main"
    if not rules:
        print(f"The shared library ({USERINFO.sub('', url) or 'none configured'}) takes no pull requests from "
              "here. To offer an entry, send its text to the person who maintains the library.")
        return 1 if ids else 0
    folder, label = fetch_upstream(src)
    if folder is None:
        print(f"The shared library couldn't be read ({label}). To sign in once: git ls-remote {USERINFO.sub('', url)}")
        return 1
    state = sync_state()
    found, checked = offers(lib, folder, state)
    if not ids:
        ready = [o for o in found if not o["problem"] and not o["sent"]]
        print(f"{len(ready)} to offer to the shared library ({label}):")
        for o in ready:
            print(f"  {o['id']} [{'new' if o['new'] else 'changed'}] {o['title']} ({lib / o['rel']})")
        for o in found:
            if o["sent"]:
                print(f"  already sent on {o['sent'].get('on', '?')}: {o['id']} (its pull request, if not opened yet: "
                      f"{o['sent'].get('link') or 'no link'})")
            elif o["problem"]:
                print(f"  not offered: {o['id']}: {o['problem']}")
        if checked:
            print(f"  {checked} more were only re-checked: nothing to send.")
        return 0

    by_id = {o["id"]: o for o in found}
    chosen, refused = [], []
    for i in dict.fromkeys(ids):
        o = by_id.get(i)
        if o is None:
            refused.append(f"{i}: not in the list of `share`")
        elif o["sent"]:
            refused.append(f"{i}: already sent on {o['sent'].get('on', '?')} ({o['sent'].get('link') or 'no link'})")
        elif o["problem"]:
            refused.append(f"{i}: {o['problem']}")
        else:
            chosen.append(o)
    if refused:
        print("Nothing sent.\n  " + "\n  ".join(refused))
        return 1

    new = sum(o["new"] for o in chosen)
    title = (f"Library: {'add' if new else 'change'} \"{chosen[0]['title']}\"" if len(chosen) == 1 else
             f"Library: {len(chosen)} entries ({new} new, {len(chosen) - new} changed)")
    text = "\n".join(["Sent from a library update, after its sender ticked it.", "",
                      *(f"- {'New' if o['new'] else 'Changed'}: {o['title']} (`{folder.name}/{o['rel']}`)"
                        for o in chosen), "",
                      "`library.py check` found no new problem. Once this is completed, everyone gets it with their "
                      "next review."])
    branch = (f"{(rules.get('branches') or 'library').strip('/')}/{date.today().isoformat()}-"
              f"{chosen[0]['id'][:40].rstrip('-')}-{uuid.uuid4().hex[:4]}")
    tmp = Path(tempfile.mkdtemp(prefix="library-share-"))
    tree = tmp / "repo"
    try:
        r = git("worktree", "add", "-q", "--detach", str(tree), "HEAD", cwd=UPSTREAM_DIR)
        if r.returncode != 0:
            print(f"Nothing sent: git couldn't prepare the branch: {git_error(r)}")
            return 1
        there = tree / (src.get("path") or "library")
        before = check_problems(there, cfg)
        for o in chosen:
            dest = there / o["rel"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(library_files(lib)[o["rel"]])
        problems = check_problems(there, cfg) - before
        if problems:
            print("Nothing sent: the shared library would no longer pass its check:\n  " + "\n  ".join(problems))
            return 1
        who = [] if git("config", "user.email", cwd=tree).stdout.strip() else \
            ["-c", "user.name=harness-sync", "-c", "user.email=harness-sync@example.invalid"]
        r = git("add", "--", *[str(there / o["rel"]) for o in chosen], cwd=tree)
        if r.returncode == 0:
            r = git(*who, "commit", "-q", "-m", title, "-m", text, cwd=tree)
        if r.returncode == 0:
            r = git("push", "origin", f"HEAD:refs/heads/{branch}", cwd=tree)
        if r.returncode != 0:
            print(f"Nothing sent: git: {git_error(r)}")
            return 1
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"Nothing sent: git failed ({type(e).__name__})")
        return 1
    finally:
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            remove_tree(tmp)
            git("worktree", "prune", cwd=UPSTREAM_DIR)

    page = create_page(url, branch, target, r.stderr)
    state["sent"] = {**(state.get("sent") or {}), **{o["rel"]: {
        "content": content(library_files(lib)[o["rel"]]), "on": date.today().isoformat(), "branch": branch,
        "link": page} for o in chosen}}
    save_sync_state(state)
    print(f"Sent {len(chosen)} to the shared library, on branch {branch}: {', '.join(o['id'] for o in chosen)}")
    print((f"One step is left. Open this page and press Create: {page}\n" if page else
           f"One step is left. Open a pull request from {branch} into {target} on the repository's site.\n")
          + "It reaches everyone once the library's maintainer has approved and completed it.")
    return 0


# ---------- team marketplaces: the skills skill cards can point to ----------
# Claude Code keeps the marketplaces a user added in ~/.claude/plugins/known_marketplaces.json, a copy of each in
# its installLocation (often only .claude-plugin/marketplace.json: a plugin can live in its own repository), and
# the installed plugins in installed_plugins.json. All three are read only; URLs are never printed with a login.

PLUGINS_DIR = CONFIG_DIR / "plugins"
USERINFO = re.compile(r"(?<=//)[^/@\s]+@")


def read_json(p: Path) -> dict:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def anthropic_source(src: dict) -> bool:
    repo, url = (src.get("repo") or "").lower(), (src.get("url") or "").lower()
    return repo.startswith("anthropics/") or "github.com/anthropics/" in url


def source_label(src: dict) -> str:
    kind = src.get("source") or "?"
    if src.get("repo"):
        return f"{kind}, {src['repo'].split('/')[0]}"
    m = re.match(r"^[a-z+]+://(?:[^/@]+@)?([^/:]+)", src.get("url") or "")
    return f"{kind}, {m.group(1)}" if m else kind


def save_team(names: list[str]) -> None:
    """Set team_marketplaces in config.json, keeping the rest of the file as the user wrote it."""
    raw = CONFIG_FILE.read_text(encoding="utf-8") if CONFIG_FILE.exists() else ""
    value = json.dumps(names, ensure_ascii=False)
    if not raw.strip():
        new = '{\n  "team_marketplaces": ' + value + "\n}\n"
    else:
        cfg = json.loads(raw)  # refuse to touch a file that isn't valid JSON
        m = re.search(r'"team_marketplaces"\s*:\s*\[[^\]]*\]', raw)
        if m:
            new = raw[:m.start()] + '"team_marketplaces": ' + value + raw[m.end():]
        else:
            end = raw.rstrip().rfind("}")
            sep = "," if cfg else ""
            new = raw[:end].rstrip() + f'{sep}\n  "team_marketplaces": {value}\n' + raw[end:]
    if json.loads(new).get("team_marketplaces") != names:
        raise ValueError("config.json could not be updated safely")
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_name(CONFIG_FILE.name + ".tmp")
    tmp.write_text(new, encoding="utf-8", newline="\n")
    os.replace(tmp, CONFIG_FILE)


def remove_tree(p: Path) -> None:
    """shutil.rmtree that also removes the read-only files git leaves on Windows."""
    def again(func, path, _exc):
        os.chmod(path, 0o700)
        func(path)
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=again)
    else:
        shutil.rmtree(p, onerror=again)


def repo_path(base: str, rel: str | None) -> str | None:
    """A path inside a repository, repository-relative with '/' ('' = the root); None when it leaves it."""
    p = posixpath.normpath(posixpath.join(base or ".", (rel or ".").replace("\\", "/")))
    if p == ".":
        return ""
    return None if p.startswith(("..", "/")) else p


def plugin_patterns(sub: str) -> list[str]:
    pre = f"/{sub}/" if sub else "/"
    return [f"{pre}.claude-plugin/", f"{pre}skills/", f"{pre}commands/"]


def extra_patterns(repo: Path, sub: str) -> list[str]:
    """Skill and command paths a plugin's manifest declares beyond skills/ and commands/."""
    manifest = read_json(repo / sub / ".claude-plugin" / "plugin.json")
    out = []
    for key in ("skills", "commands"):
        value = manifest.get(key)
        for e in [value] if isinstance(value, str) else value if isinstance(value, list) else []:
            p = repo_path(sub, e) if isinstance(e, str) else None
            if p:
                out.append(f"/{p}" + ("" if p.endswith(".md") else "/"))
    return out


def git_url(src: dict) -> str:
    kind = src.get("source")
    if kind == "github" and src.get("repo"):
        return f"https://github.com/{src['repo']}.git"
    return (src.get("url") or "") if kind in ("url", "git", "git-subdir") else ""


def sparse_clone(url: str, ref: str | None, dest: Path, patterns: list[str]) -> str | None:
    """Shallow clone of one branch with only the given paths checked out; returns why it failed, or None.

    Never prompts for a login. Replaces an earlier fetch at dest; refuses any other existing folder.
    """
    if dest.exists():
        if not (dest / ".git").is_dir():
            return f"{dest} exists and is not an earlier fetch; use an empty folder"
        remove_tree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = git("clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
                *(["--branch", ref] if ref else []), url, str(dest))
        if r.returncode == 0:
            r = git("sparse-checkout", "set", "--no-cone", *patterns, cwd=dest)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"git failed ({type(e).__name__})"
    return None if r.returncode == 0 else "git failed: " + git_error(r)


def sparse_add(dest: Path, patterns: list[str]) -> str | None:
    if not patterns:
        return None
    try:
        r = git("sparse-checkout", "add", *patterns, cwd=dest)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"git failed ({type(e).__name__})"
    return None if r.returncode == 0 else "git failed: " + git_error(r)


def head(repo: Path) -> str:
    if not (repo / ".git").exists():
        return ""
    try:
        return git("rev-parse", "--short", "HEAD", cwd=repo).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def fetch_plugin(src: dict, dest: Path) -> tuple[Path | None, str]:
    """A plugin kept in its own repository: its manifest, skills and commands only.

    Returns (the plugin's folder, its commit) or (None, why).
    """
    url = git_url(src)
    if not url:
        return None, f"a '{src.get('source') or '?'}' source can't be fetched with git"
    sub = repo_path("", src.get("path")) if src.get("source") == "git-subdir" else ""
    if sub is None:
        return None, "its path leaves the repository"
    why = sparse_clone(url, src.get("ref"), dest, plugin_patterns(sub)) or sparse_add(dest, extra_patterns(dest, sub))
    if why:
        return None, why
    return (dest / sub if sub else dest), head(dest)


def catalog_rel(src: str, plugin_root: str) -> str | None:
    """Where a plugin listed by a relative path sits inside its marketplace's repository."""
    return repo_path("", src if src.startswith(("./", "../")) or not plugin_root else f"{plugin_root}/{src}")


def fetch_catalog(info: dict, dest: Path) -> tuple[Path | None, str]:
    """The marketplace's repository as it is now: its catalog, and the plugins kept inside it (manifest, skills,
    commands). Returns (the copy, its commit) or (None, why); the user's own copy is never touched."""
    src = info.get("source") or {}
    url = git_url(src)
    if not url:
        return None, f"a '{src.get('source') or '?'}' marketplace isn't a git repository"
    why = sparse_clone(url, src.get("ref"), dest, ["/.claude-plugin/"])
    if why:
        return None, why
    data = read_json(dest / ".claude-plugin" / "marketplace.json")
    if not data:
        return None, "the repository has no .claude-plugin/marketplace.json at its root"
    plugin_root = ((data.get("metadata") or {}).get("pluginRoot") or "").strip("/")
    subs = {catalog_rel(p["source"], plugin_root) for p in data.get("plugins") or []
            if isinstance(p, dict) and isinstance(p.get("source"), str)} - {None}
    why = sparse_add(dest, [pat for sub in sorted(subs) for pat in plugin_patterns(sub)])
    why = why or sparse_add(dest, [pat for sub in sorted(subs) for pat in extra_patterns(dest, sub)])
    return (None, why) if why else (dest, head(dest))


def clean_description(text: str) -> str:
    return " ".join(re.sub(r"^[>|][-+]?\s*", "", text or "").replace('\\"', '"').split())


def plugin_skills(root: Path) -> list[tuple[str, str, Path]]:
    """(name, description, file) for each skill and command of a plugin folder."""
    manifest = read_json(root / ".claude-plugin" / "plugin.json")

    def paths(key: str, default: str) -> list[Path]:
        extra = manifest.get(key)
        extra = [extra] if isinstance(extra, str) else extra if isinstance(extra, list) else []
        return [root / default] + [root / e for e in extra if isinstance(e, str)]

    files: list[Path] = []
    for d in paths("skills", "skills"):
        files += [d / "SKILL.md"] if (d / "SKILL.md").is_file() else sorted(d.glob("*/SKILL.md")) if d.is_dir() else []
    for d in paths("commands", "commands"):
        files += [d] if d.is_file() and d.suffix == ".md" else sorted(d.glob("*.md")) if d.is_dir() else []
    out, seen = [], set()
    for f in files:
        if f.resolve() in seen:
            continue
        seen.add(f.resolve())
        fm, _ = frontmatter(f.read_text(encoding="utf-8", errors="replace"))
        name = fm.get("name") or (f.parent.name if f.name == "SKILL.md" else f.stem)
        out.append((name, clean_description(fm.get("description", "")), f))
    return out


def cmd_marketplaces(lib: Path, cfg: dict, names: list[str], only: str | None, fetch_to: str | None,
                     team: str | None) -> int:
    known = read_json(PLUGINS_DIR / "known_marketplaces.json")
    if team is not None:
        picked = list(dict.fromkeys(t.strip() for t in team.split(",") if t.strip()))
        unknown = [t for t in picked if t not in known]
        if unknown:
            print(f"Not added on this machine: {', '.join(unknown)}. Nothing saved.")
            return 1
        save_team(picked)
        print(f"Team marketplaces saved in {CONFIG_FILE}: {', '.join(picked) or 'none'}")
        return 0
    if not known:
        print(f"No marketplaces are added on this machine ({PLUGINS_DIR / 'known_marketplaces.json'}).")
        return 0 if not names else 1
    installed = read_json(PLUGINS_DIR / "installed_plugins.json").get("plugins") or {}
    saved = [t for t in cfg.get("team_marketplaces") or [] if isinstance(t, str)]

    def plugins_in(root: Path) -> tuple[list[dict], dict]:
        data = read_json(root / ".claude-plugin" / "marketplace.json")
        return [p for p in data.get("plugins") or [] if isinstance(p, dict) and p.get("name")], data

    def plugins_of(mname: str) -> tuple[list[dict], dict]:
        return plugins_in(Path((known.get(mname) or {}).get("installLocation") or "-"))

    if not names:
        print("Marketplaces added on this machine" + (" ([team]: saved as the team's, team_marketplaces in "
              "config.json)" if saved else "; none saved as the team's yet") + ":")
        for mname, info in sorted(known.items()):
            src = info.get("source") or {}
            if anthropic_source(src):
                print(f"- {mname}: Anthropic's own marketplace; not offered")
                continue
            plist, _ = plugins_of(mname)
            n_inst = sum(1 for k in installed if k.endswith("@" + mname))
            updated = (info.get("lastUpdated") or "?")[:10]
            print(f"- {mname}: {source_label(src)}; {len(plist)} plugin(s), {n_inst} installed here; "
                  f"your copy updated {updated}" + (" [team]" if mname in saved else ""))
        gone = [t for t in saved if t not in known]
        if gone:
            print(f"Saved as the team's but no longer added here: {', '.join(gone)}")
        return 0

    unknown = [n for n in names if n not in known]
    if unknown:
        print(f"Not added on this machine: {', '.join(unknown)}")
        return 1
    # Cards by the plugin they point to: (plugin, marketplace) -> [(card id, status, skills or None, version)]
    by_plugin: dict[tuple[str, str], list[tuple[str, str, list[str] | None, str]]] = {}
    for p, fm, _ in cards(lib):
        m = GET.match(fm.get("get", ""))
        if m:
            by_plugin.setdefault((m.group(1), m.group(2)), []).append(
                (fm.get("id", p.stem), fm.get("status", "?"), m.group(3).split(", ") if m.group(3) else None,
                 fm.get("plugin-version", "")))
    listed_in: dict[str, list[str]] = {}
    fetched_any, gone_lines = False, []
    for mname in names:
        info = known[mname]
        mine = Path(info.get("installLocation") or "-")
        catalog, listed_from, cat_commit = mine, f"your copy, updated {(info.get('lastUpdated') or '?')[:10]}", ""
        if fetch_to:
            fresh, cat_commit = fetch_catalog(info, Path(fetch_to) / mname / "_catalog")
            if fresh is not None:
                fetched_any = True
                catalog = fresh
                listed_from = f"the marketplace's repository as it is now ({cat_commit})"
            else:
                listed_from += f"; the repository couldn't be read ({cat_commit})"
                cat_commit = ""
        plist, data = plugins_in(catalog)
        print(f"\n== {mname} ({len(plist)} plugin(s); {source_label(info.get('source') or {})})")
        print(f"  plugin list from {listed_from}")
        if catalog != mine:
            mine_names = {p["name"] for p in plugins_of(mname)[0]}
            new = sorted({p["name"] for p in plist} - mine_names)
            dropped = sorted(mine_names - {p["name"] for p in plist})
            if head(mine) and head(mine) != cat_commit:
                print(f"  your copy is behind ({head(mine)})"
                      + (f"; new since: {', '.join(new)}" if new else "")
                      + (f"; no longer listed: {', '.join(dropped)}" if dropped else "")
                      + f". `claude plugin marketplace update {mname}` brings it up to date")
        plugin_root = ((data.get("metadata") or {}).get("pluginRoot") or "").strip("/")
        for entry in plist:
            pname = entry["name"]
            listed_in.setdefault(pname, []).append(mname)
            if only and pname != only:
                continue
            src = entry.get("source")
            inst = installed.get(f"{pname}@{mname}") or []
            inst = sorted(inst, key=lambda e: e.get("scope") != "user")[0] if inst else {}
            root, how, commit = None, "", ""
            if isinstance(src, str):
                rel = catalog_rel(src, plugin_root)
                where = "the marketplace's repository" if catalog != mine else "your copy of the marketplace"
                root = catalog / rel if rel is not None else None
                commit = cat_commit
                how = (where if root is not None and root.is_dir()
                       else f"{where}, which has no folder {src}")
                if root is not None and not root.is_dir():
                    root = None
            elif isinstance(src, dict) and fetch_to:
                root, commit = fetch_plugin(src, Path(fetch_to) / mname / pname)
                if root is not None:
                    fetched_any = True
                    how = f"a fresh copy ({src.get('ref') or 'default branch'} @ {commit})"
                else:
                    how, commit = f"not fetched: {commit}", ""
            if root is None and inst.get("installPath") and Path(inst["installPath"]).is_dir():
                root = Path(inst["installPath"])
                commit = (inst.get("gitCommitSha") or "")[:7]
                how = (how + "; " if how else "") + "the installed copy" + (
                    "" if fetch_to else " (the marketplace may have a newer one: --fetch-to DIR reads it)")
            manifest = read_json(root / ".claude-plugin" / "plugin.json") if root else {}
            version = manifest.get("version") or entry.get("version") or commit or "?"
            desc = clean_description(entry.get("description", ""))
            print(f"- {pname}, version {version}: {desc[:160]}")
            if root is None or not root.is_dir():
                print(f"  not read: {how or 'it lives in its own repository and is not installed here'}"
                      + ("" if fetch_to or how else "; --fetch-to DIR reads it"))
                continue
            print(f"  read from {how}: {root.as_posix()}")
            skills = plugin_skills(root)
            plugin_cards = by_plugin.get((pname, mname), [])
            other = [(m2, c) for (p2, m2), cs in by_plugin.items() if p2 == pname and m2 != mname for c in cs]
            for sname, sdesc, f in skills:
                print(f"  - skill {sname}: {sdesc[:160]}")
                print(f"    file: {f.as_posix()}")
                covering = [c for c in plugin_cards if c[2] is None or sname in c[2]]
                if not covering:
                    elsewhere = [f"{c[0]} (names {pname}@{m2})" for m2, c in other if c[2] is None or sname in c[2]]
                    print("    card: " + (", ".join(elsewhere) if elsewhere else "none"))
                for cid, status, _, cver in covering:
                    note = ("no plugin-version" if not cver else "up to date" if cver == str(version)
                            else f"described from {cver}; the plugin is now {version}")
                    print(f"    card: {cid} ({status}, {note})")
            if not skills:
                print("  no skills or commands")
            names_found = {s[0] for s in skills}
            for cid, status, cskills, _ in plugin_cards:
                missing = [s for s in cskills or [] if s not in names_found]
                if status == "current" and missing:
                    gone_lines.append(f"- card {cid}: {pname} no longer has {', '.join(missing)}")
        listed = {e["name"] for e in plist}
        for (p2, m2), cs in by_plugin.items():
            if m2 == mname and p2 not in listed and (not only or p2 == only):
                gone_lines += [f"- card {c[0]}: {mname} no longer lists {p2}" for c in cs if c[1] == "current"]
    if gone_lines:
        print("\nCurrent cards whose skill is gone:")
        print("\n".join(gone_lines))
    twice = {p: ms for p, ms in listed_in.items() if len(ms) > 1 and (not only or p == only)}
    if twice:
        print("\nListed in more than one of these marketplaces: "
              + "; ".join(f"{p} ({', '.join(ms)})" for p, ms in sorted(twice.items())))
    if fetched_any:
        print(f"\nFetched copies are in {Path(fetch_to).as_posix()}: delete that folder when done.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--library", help="library folder (default: config library_dir or ~/.claude/harness-sync/library)")
    ap.add_argument("--decisions", help="decisions file (default: ~/.claude/harness-sync/decisions.jsonl)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_list = sub.add_parser("list")
    p_list.add_argument("--older-than", metavar="VERSION")
    sub.add_parser("check")
    sub.add_parser("index")
    p_m = sub.add_parser("matrix")
    p_m.add_argument("--target")
    p_m.add_argument("--revised", action="store_true", help="only decisions whose practice changed since")
    p_dep = sub.add_parser("deps")
    p_dep.add_argument("id")
    p_dep.add_argument("--target", required=True)
    p_b = sub.add_parser("bundle")
    p_b.add_argument("id")
    p_b.add_argument("--target", required=True)
    p_d = sub.add_parser("decide")
    p_d.add_argument("id")
    p_d.add_argument("target")
    p_d.add_argument("status")
    p_d.add_argument("--reason", default="")
    p_d.add_argument("--item", help="one use of the practice, decided on its own (the instruction a check is for)")
    p_s = sub.add_parser("sync")
    p_s.add_argument("--no-fetch", action="store_true", help="use the installed plugin's copy, don't run git")
    p_sh = sub.add_parser("share")
    p_sh.add_argument("ids", nargs="*", metavar="ID", help="entries to send; none lists what could be sent")
    p_mk = sub.add_parser("marketplaces")
    p_mk.add_argument("names", nargs="*", help="marketplaces whose plugins and skills to list")
    p_mk.add_argument("--plugin", help="only this plugin")
    p_mk.add_argument("--fetch-to", metavar="DIR", help="clone plugins kept in their own repository into DIR")
    p_mk.add_argument("--team", metavar="NAMES", help="save these comma-separated marketplaces as the team's "
                                                      "(an empty string clears the pick)")
    args = ap.parse_args()

    cfg = load_config()
    lib = library_dir(cfg, args.library)
    dec = Path(args.decisions) if args.decisions else DATA_DIR / "decisions.jsonl"
    if args.cmd == "list":
        return cmd_list(lib, args.older_than)
    if args.cmd == "check":
        return cmd_check(lib, cfg)
    if args.cmd == "index":
        return cmd_index(lib)
    if args.cmd == "matrix":
        return cmd_matrix(lib, dec, args.target, args.revised)
    if args.cmd == "deps":
        return cmd_deps(lib, dec, args.id, args.target)
    if args.cmd == "bundle":
        return cmd_bundle(lib, dec, args.id, args.target)
    if args.cmd == "sync":
        return cmd_sync(lib, cfg, args.no_fetch)
    if args.cmd == "share":
        return cmd_share(lib, cfg, args.ids)
    if args.cmd == "marketplaces":
        return cmd_marketplaces(lib, cfg, args.names, args.plugin, args.fetch_to, args.team)
    return cmd_decide(lib, dec, args.id, args.target, args.status, args.reason, args.item)


if __name__ == "__main__":
    sys.exit(main())
