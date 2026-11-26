#!/usr/bin/env python3
"""Practice library for harness-sync (format and rules: LIBRARY.md next to this script).

The library is shareable: one Markdown file per practice, with frontmatter. The user's own
choices (which practice was applied or declined where) are personal and live in
decisions.jsonl next to config.json, never inside the library.

Usage:
  python library.py list [--older-than VERSION]   # entries, status, last verification
  python library.py check                         # format + sharing-safety lint; exit 1 on problems
  python library.py index                         # regenerate INDEX.md from the entries
  python library.py matrix [--target T] [--revised]
  python library.py deps ID --target T            # what ID requires, and whether T has it
  python library.py bundle ID --target T          # a bundle's practices in apply order, and what T has
  python library.py decide ID TARGET STATUS [--reason TEXT]
      TARGET: "user" (user level), "desktop" (Claude Desktop config) or a project path
      STATUS: applied | declined | not-applicable | proposed
  python library.py sync [--no-fetch]             # bring the shared library's new and changed entries into
                                                  # the local copy; local edits are kept

Overrides for testing: --library DIR, --decisions FILE.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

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

REQUIRED = ["id", "title", "category", "level", "mechanism", "applies-when", "sources",
            "verified-against", "verified-on", "updated", "status"]
BUNDLE_REQUIRED = ["id", "title", "applies-when", "practices", "verified-against", "verified-on", "updated",
                   "status"]
CATEGORIES = {"claude-md", "rules", "skills", "agents", "hooks", "settings", "permissions", "memory", "mcp",
              "plugins", "workflow", "models", "context"}
LEVELS = {"global", "project", "either"}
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
    latest: dict[tuple[str, str], dict] = {}
    for d in load_decisions(dec):
        latest[(d.get("practice"), d.get("target"))] = d  # file order = time order; last wins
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
              f"{fm.get('status', '?')}] verified {va} on {fm.get('verified-on', '?')}, "
              f"updated {fm.get('updated', '?')}: {fm.get('title', '')}")
    bs = bundles(lib)
    if bs:
        print("\nBundles:")
        for p, fm, _ in bs:
            n, o = len(as_list(fm.get("practices"))), len(as_list(fm.get("optional")))
            print(f"- {fm.get('id', p.stem)} [{fm.get('status', '?')}] {n} practices"
                  + (f" + {o} optional" if o else "")
                  + f", verified {fm.get('verified-against', '?')}: {fm.get('title', '')}")
    versions = [fm.get("verified-against", "") for _, fm, _ in es + bs
                if VERSION.match(fm.get("verified-against", ""))]
    oldest = min(versions, key=vtuple) if versions else "-"
    print(f"\n{shown} of {len(es)} entries shown, {len(bs)} bundles; oldest verified-against: {oldest}; "
          f"library: {lib}")
    return 0


def private_terms(cfg: dict) -> list[str]:
    terms = [t for t in cfg.get("private_terms", []) if t and len(t) >= 3]
    # The user's own name, from the home folder (e.g. "first.last" -> "first", "last").
    terms += [t for t in re.split(r"[^A-Za-z]+", HOME.name) if len(t) >= 3]
    return sorted(set(terms), key=str.lower)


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
    terms = private_terms(cfg)
    term_res = [(t, re.compile(rf"(?i)(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])")) for t in terms]
    extra_hosts = [h.lower() for h in cfg.get("private_hosts", [])]

    def scan(rel: str, text: str) -> None:
        """Sharing safety: nothing that ties the file to a machine, person, client or network."""
        for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
            for rx, what in ((ABS_PATH, "absolute path"), (EMAIL, "email address"), (IPV4, "IP address"),
                             (SECRET, "credential-like value")):
                m = rx.search(line)
                if m:
                    problems.append(f"{rel}:{n}: {what} '{m.group(0)[:60]}' - use a placeholder")
            for m in URL.finditer(line):
                host = m.group(1).lower()
                if PRIVATE_HOSTS.search(host) or any(host == h or host.endswith("." + h) for h in extra_hosts):
                    problems.append(f"{rel}:{n}: private/internal URL host '{host}'")
            for t, rx in term_res:
                if rx.search(line):
                    problems.append(f"{rel}:{n}: private term '{t}' (client, project, person or host name)")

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

    for line in problems:
        print(line)
    print(f"\n{len(problems)} problem(s) in {len(es)} entries and {len(bs)} bundles ({lib})")
    return 1 if problems else 0


def cmd_index(lib: Path) -> int:
    es = entries(lib)
    lib.mkdir(parents=True, exist_ok=True)
    lines = ["# Harness practice library", "",
             "Generated by `library.py index` - do not edit by hand. One file per practice; format and rules",
             "in LIBRARY.md of the harness-sync skill.", "",
             f"{len(es)} practices: " + ", ".join(
                 f"{sum(1 for _, fm, _ in es if fm.get('status') == s)} {s}" for s in sorted(STATUSES)), ""]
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
    by_cat: dict[str, list] = {}
    for p, fm, _ in es:
        by_cat.setdefault(fm.get("category", "?"), []).append((p, fm))
    for cat in sorted(by_cat):
        lines += [f"## {cat}", ""]
        for p, fm in sorted(by_cat[cat], key=lambda x: x[1].get("title", "")):
            status = "" if fm.get("status") == "current" else f" **{fm.get('status')}**"
            when = " ".join(fm.get("applies-when", "").split())
            req = as_list(fm.get("requires"))
            lines.append(f"- [{fm.get('title', p.stem)}]({p.name}){status} - {fm.get('level', '?')}, "
                         f"{fm.get('mechanism', '?')}; applies when: {when}"
                         + (f"; requires: {', '.join(req)}" if req else ""))
        lines.append("")
    (lib / "INDEX.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {lib / 'INDEX.md'} ({len(es)} entries, {len(bs)} bundles)")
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


def cmd_decide(lib: Path, dec: Path, pid: str, target: str, status: str, reason: str) -> int:
    if pid not in {fm.get("id") for _, fm, _ in entries(lib)}:
        sys.exit(f"No library entry with id '{pid}' in {lib}")
    if status not in DECISIONS:
        sys.exit(f"STATUS must be one of {sorted(DECISIONS)}")
    t = norm_target(target)
    if t not in ("user", "desktop") and not os.path.isdir(t):
        sys.exit(f"TARGET must be 'user', 'desktop' or an existing project folder: {t}")
    rec = {"date": date.today().isoformat(), "practice": pid, "target": t, "status": status}
    if reason:
        rec["reason"] = reason
    dec.parent.mkdir(parents=True, exist_ok=True)
    with dec.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Recorded: {pid} -> {t}: {status}" + (f" ({reason})" if reason else ""))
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
            print(f"{'    ' * depth}- {r} [{fm.get('level', '?')}, {fm.get('status', '?')}{extra}]: {how}")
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
        rows.append(f"{i}. {pid} [{fm.get('level', '?')}{opt}]: {how}")
    print(f"{bid} for {t}: {have} of {len(order)} in place [{b.get('status', '?')}]: {b.get('title', '')}")
    print("\n".join(rows))
    return 0


def cmd_matrix(lib: Path, dec: Path, target: str | None, revised_only: bool) -> int:
    es = {fm.get("id"): fm for _, fm, _ in entries(lib)}
    latest = latest_decisions(dec)
    want = norm_target(target) if target else None
    rows = 0
    for pid in sorted(es):
        fm = es[pid]
        decs = [d for (p, t), d in latest.items() if p == pid and (not want or t == want)]
        out = []
        for d in sorted(decs, key=lambda x: x["target"]):
            revised = fm.get("updated", "") > d.get("date", "") and d.get("status") in ("applied", "declined")
            if revised_only and not revised:
                continue
            flag = "  REVISED since this decision" if revised else ""
            if d.get("status") == "applied":
                unmet = unmet_requires(pid, d["target"], es, latest)
                flag += f"  REQUIRES UNMET: {', '.join(unmet)}" if unmet else ""
            why = f" ({d['reason']})" if d.get("reason") else ""
            out.append(f"    {d['target']}: {d['status']} {d['date']}{why}{flag}")
        if revised_only and not out:
            continue
        rows += 1
        print(f"{pid} [{fm.get('status', '?')}, {fm.get('level', '?')}, updated {fm.get('updated', '?')}]")
        print("\n".join(out) if out else "    no decisions yet")
    if not rows:
        print("Nothing to show." if es else f"Library {lib} is empty.")
    return 0


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run git without ever prompting: a missing or expired login fails fast instead of hanging."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)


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
        lines = [ln.strip() for ln in (r.stderr or r.stdout or "").splitlines() if ln.strip()]
        line = next((ln for ln in lines if ln.lower().startswith("fatal:")), lines[0] if lines else "")
        return None, "git failed: " + (line[:200] or f"exit code {r.returncode}")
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


def cmd_sync(lib: Path, cfg: dict, no_fetch: bool) -> int:
    """Bring the shared library's new and changed files into the local library folder.

    A file the user changed since the last sync is kept as it is (deleting it takes the shared version next
    time); files only the local copy has are kept; nothing is ever deleted. Writes library-sync.json with the
    hash of each file as last synced, which is how a local edit is told apart from an older shared version.
    """
    if cfg.get("library_sync") is False:
        print(f"Library sync is off (library_sync: false in {CONFIG_FILE}); using {lib} as it is.")
        return 0
    src: dict = {}
    try:
        src = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        pass
    src.update(cfg.get("library_source") or {})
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

    try:
        state = json.loads(SYNC_STATE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        state = {}
    synced: dict[str, str] = dict(state.get("files") or {})
    shared, local = library_files(source), library_files(lib)
    # The plugin's own copy can be older than what an earlier sync fetched: from it, only add missing files.
    add_only = source == BUNDLED_LIBRARY
    added, updated, kept, gone = [], [], [], []
    for rel, data in shared.items():
        cur = local.get(rel)
        if cur == data:
            synced[rel] = digest(data)
        elif cur is None or (not add_only and synced.get(rel) == digest(cur)):
            dest = lib / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            (added if cur is None else updated).append(rel)
            synced[rel] = digest(data)
        elif not add_only:
            kept.append(rel)
    for rel, cur in local.items():
        if not add_only and rel not in shared and synced.get(rel) == digest(cur):
            gone.append(rel)
    only_local = [r for r in local if r not in shared and r not in gone]

    if added or updated or not (lib / "INDEX.md").exists():
        cmd_index(lib)
    SYNC_STATE.parent.mkdir(parents=True, exist_ok=True)
    SYNC_STATE.write_text(json.dumps({"source": label, "synced-on": date.today().isoformat(), "files": synced},
                                     indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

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
    p_s = sub.add_parser("sync")
    p_s.add_argument("--no-fetch", action="store_true", help="use the installed plugin's copy, don't run git")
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
    return cmd_decide(lib, dec, args.id, args.target, args.status, args.reason)


if __name__ == "__main__":
    sys.exit(main())
