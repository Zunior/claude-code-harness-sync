#!/usr/bin/env python3
"""Inventory of every Claude Code harness on this machine.

For the user level (~/.claude) and each project it prints the harness files with
line counts, line endings, git tracking, CLAUDE.md headings, skill/agent/rule
frontmatter, settings summaries and auto-memory counts.

It never prints file bodies, settings values that can hold credentials (env,
MCP server config) or anything from ~/.claude.json except project paths. The only
file it writes is ~/.claude/harness-sync/state.json, and only with --record, --select and the --half options.

Usage:
  python inventory.py --list [--json] # the projects that can be scanned, numbered, last pick marked;
                                      # looks at folder names only, reads no harness file
  python inventory.py --select 1 3 5  # save the projects the user picked: numbers from --list,
                                      # paths, or one of all / none / same (the last pick)
  python inventory.py --show-selection   # the saved pick and whether scan-and-repair has run here
  python inventory.py --selected      # user level + Claude Desktop + the picked projects
  python inventory.py                 # user level + Claude Desktop + every project
  python inventory.py --project PATH  # user level + Claude Desktop + one project
  python inventory.py --not-picked    # only the projects that can be scanned but were not picked: for one
                                      # question the user said yes to (does a personal change contradict
                                      # them?); compares and saves nothing
  python inventory.py --memories      # also list each memory's type, name and description
  python inventory.py --since last    # compare with the snapshot of the last scan-and-repair run
  python inventory.py --since 2026-11-01   # mark files modified on or after a date
  python inventory.py --record        # save the snapshot (end of a scan-and-repair run); with
                                      # --selected only the picked projects are fingerprinted
                                      # and the others keep their earlier entries; also saves the
                                      # versions of the plugins security.py checks, which it then
                                      # skips until they change
  python inventory.py --half "APPLIED" "LEFT OUT" --at TARGET TARGET [--why "..."]
                                      # remember a change applied without the part it needs; a later
                                      # inventory that covers both places (user, desktop or a project
                                      # path) lists it again
  python inventory.py --half-keep 2   # the user leaves this half out on purpose: listed as such from now on
  python inventory.py --half-done 1 3 # forget these: the other half was added, or the change is gone

The snapshot is a SHA-256 fingerprint of every harness file, grouped by level
(user, desktop, each project). It holds no file content. Against it, --since last
marks files NEW or CHANGED, lists deleted files and new projects, and (in a full
scan) projects no longer scanned. It also keeps the run each project was last
scanned in and which user-level files each run found changed, so every inventory
can name the personal changes a project was never compared with. Without a
snapshot --since last falls back to the last_run date in state.json.

In a project whose repository has a remote, a committed file that names something
only this user has (a personal skill, subagent, command or hook script, a plugin
installed for the user alone, a path in the home folder) gets a line that says so.

Projects come from the `projects` map in ~/.claude.json, plus `extra_projects` and
the children of `scan_parents` in ~/.claude/harness-sync/config.json. Paths that
match `exclude` (fnmatch, lower-case, forward slashes) are skipped.
"""
from __future__ import annotations

import argparse
import contextlib
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOME = Path.home()
_CFG_ENV = os.environ.get("CLAUDE_CONFIG_DIR")
CONFIG_DIR = Path(_CFG_ENV) if _CFG_ENV else HOME / ".claude"
CLAUDE_JSON = (CONFIG_DIR if _CFG_ENV else HOME) / ".claude.json"
CONFIG_FILE = CONFIG_DIR / "harness-sync" / "config.json"
STATE_FILE = CONFIG_DIR / "harness-sync" / "state.json"
SINCE: str | None = None  # date mode: YYYY-MM-DD; files modified on or after it are marked CHANGED
OLD_LEVELS: dict[str, dict[str, str]] | None = None  # snapshot mode: level -> {path: sha256}
OLD_FILES: dict[str, str] = {}  # snapshot mode: norm(path) -> sha256, all levels
SEEN: dict[str, dict[str, str]] = {}  # this run: level -> {path: sha256}
MARKS: dict[str, str] = {}  # this run: norm(path) -> " NEW" / " CHANGED" / ""
LEVEL = "user"  # level whose files are being hashed: "user", "desktop" or the project path
NEW_COUNT = 0
CHANGED_COUNT = 0
SKIP_HASH_DIRS = {"__pycache__", ".git", "node_modules", ".venv", "venv"}

DEFAULT_EXCLUDE = ["?:/windows/*", "*/appdata/*"]
# Never walked when looking for nested CLAUDE.md / AGENTS.md files (dot-dirs are skipped too).
PRUNE = {"node_modules", "target", "build", "dist", "out", "bin", "obj", "venv", "__pycache__",
         "coverage", "vendor"}
NESTED_DEPTH = 4
ONLY_HERE_MAX = 8  # mentions of personal parts listed per shared file
INSTRUCTION_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md"}
ROOT_FILES = ["CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "AGENTS.md", "GEMINI.md",
              ".github/copilot-instructions.md"]
MARKERS = ["CLAUDE.md", "CLAUDE.local.md", ".claude", "AGENTS.md"]
MIRRORS = [(".agents/skills", "*/SKILL.md"), (".cursor/rules", "*"), (".kiro/steering", "*.md")]
# Settings keys whose scalar values are safe to print. Everything else: key name only.
SAFE_SCALARS = {"model", "effortLevel", "theme", "outputStyle", "autoUpdatesChannel", "cleanupPeriodDays",
                "includeCoAuthoredBy", "autoMemoryEnabled", "autoMemoryDirectory", "language",
                "alwaysThinkingEnabled", "respectGitignore"}
# A secret-like name and what stands between it and its value: `name=`, `name: `, `"name": "`, `--name `, and
# the login schemes after it (`Authorization: Bearer `, `Basic `, `token `). Group 1 is kept, the value becomes
# ***. The names follow the ones security.py's scan reports (ASSIGNED there); `pat` only as a word of its own,
# so `path` and `compat` stay readable.
SECRET_NAMES = r"token|secret|password|passwd|pwd|api[_-]?key|access[_-]?key|bearer|(?<![a-z0-9])pat(?![a-z0-9])"
SECRETISH = re.compile(
    rf"(?i)((?:authorization|(?:{SECRET_NAMES})[\w-]*)['\"]?\s*[=:]\s*['\"]?(?:(?:bearer|basic|digest|token)\s+)?"
    rf"|\bbearer\s+"
    rf"|--[\w-]*?(?:{SECRET_NAMES})[\w-]*\s+(?!--))\S+")
# The user part of an address (scheme://<token>@host, scheme://user:password@host), where a token is often put.
URL_USER = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^\s/@'\"<>\\]+@")


# ---------- small helpers ----------

def norm(p: str | Path) -> str:
    return os.path.normcase(os.path.abspath(os.path.expanduser(str(p))))


def show(p: str | Path) -> str:
    s = str(p).replace("\\", "/")
    return s[0].upper() + s[1:] if len(s) > 1 and s[1] == ":" else s


def tilde(p: Path) -> str:
    try:
        return "~/" + show(p.relative_to(HOME))
    except ValueError:
        return show(p)


def shorten(s: str, n: int) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def mask(s: str) -> str:
    return URL_USER.sub(r"\1***@", SECRETISH.sub(r"\1***", s))


def encode_project(p: str) -> str:
    """Folder name Claude Code uses under ~/.claude/projects/ (lower-cased for matching)."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(p)).lower()


def track(path: Path, data: bytes | None = None) -> str:
    """Fingerprint a harness file for the snapshot. In snapshot mode return ' NEW', ' CHANGED' or ''."""
    global NEW_COUNT, CHANGED_COUNT
    key = norm(path)
    if key in MARKS:
        return MARKS[key]
    if data is None:
        try:
            data = path.read_bytes()
        except OSError:
            return ""
    digest = hashlib.sha256(data).hexdigest()
    SEEN.setdefault(LEVEL, {})[show(path)] = digest
    mark = ""
    if OLD_LEVELS is not None:
        old = OLD_FILES.get(key)
        if old is None:
            NEW_COUNT += 1
            mark = " NEW"
        elif old != digest:
            CHANGED_COUNT += 1
            mark = " CHANGED"
    MARKS[key] = mark
    return mark


def support_marks(folder: Path, skip: Path) -> list[str]:
    """Fingerprint every file in a skill folder except `skip`; return the ones marked NEW or CHANGED."""
    out = []
    for f in sorted(folder.rglob("*")):
        if f.is_file() and f != skip and not SKIP_HASH_DIRS.intersection(f.relative_to(folder).parts):
            m = track(f)
            if m:
                out.append(show(f.relative_to(folder)) + m)
    return out


def file_info(path: Path) -> str:
    global CHANGED_COUNT
    try:
        data = path.read_bytes()
        mtime = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    except OSError as e:
        return f"unreadable ({e.strerror})"
    mark = track(path, data)
    if OLD_LEVELS is None and SINCE and mtime >= SINCE:
        CHANGED_COUNT += 1
        mark = " CHANGED"
    mtime += mark
    lf = data.count(b"\n")
    crlf = data.count(b"\r\n")
    lines = lf + (1 if data and not data.endswith(b"\n") else 0)
    if lf == 0:
        nl = "no newline"
    elif crlf == lf:
        nl = "CRLF"
    elif crlf == 0:
        nl = "LF"
    else:
        nl = f"MIXED {crlf}/{lf} CRLF"
    enc = ""
    if data.startswith(b"\xef\xbb\xbf"):
        enc = ", BOM"
    else:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            enc = ", NOT UTF-8"
    return f"{lines} lines, {nl}{enc}, {mtime}"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def frontmatter(path: Path) -> dict[str, str]:
    text = read_text(path).replace("\r\n", "\n")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    out: dict[str, str] = {}
    key = None
    for line in text[3:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            out[key] = m.group(2).strip().strip("\"'")
        elif key and line[:1] in (" ", "\t"):
            out[key] = (out[key] + " " + line.strip()).strip()
            sub = re.match(r"^\s+([A-Za-z0-9_-]+):\s*(.*)$", line)
            if sub:  # one level of nesting, e.g. metadata.type
                out[f"{key}.{sub.group(1)}"] = sub.group(2).strip().strip("\"'")
    return out


def heading_lines(path: Path, limit: int = 30) -> list[str]:
    heads, in_code = [], False
    for line in read_text(path).splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code and re.match(r"^#{1,3} ", line):
            heads.append(line.strip())
    if not heads:
        return []
    more = f" | (+{len(heads) - limit} more)" if len(heads) > limit else ""
    return ["headings: " + " | ".join(heads[:limit]) + more]


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except Exception as e:  # noqa: BLE001 - report, never crash the inventory
        return {"__error__": type(e).__name__}


# ---------- settings ----------

def hook_entries(settings: dict) -> list[tuple[str, str, str, tuple[int, str, int]]]:
    """(event, matcher, what it runs, where it sits under hooks.<event>: (group index, "hooks", hook index))."""
    out = []
    for event, groups in (settings.get("hooks") or {}).items():
        for gi, g in enumerate(groups or []):
            if not isinstance(g, dict):
                continue
            for hi, h in enumerate(g.get("hooks") or []):
                if isinstance(h, dict):
                    what = h.get("command") or h.get("url") or h.get("prompt") or h.get("type", "?")
                    if isinstance(h.get("args"), list):
                        what = " ".join([str(what), *map(str, h["args"])])
                    out.append((event, g.get("matcher", "*") or "*", str(what), (gi, "hooks", hi)))
    return out


def hook_commands(settings: dict) -> list[tuple[str, str, str]]:
    return [(event, matcher, what) for event, matcher, what, _ in hook_entries(settings)]


def settings_summary(d: dict) -> list[str]:
    if "__error__" in d:
        return [f"UNPARSEABLE ({d['__error__']})"]
    out, scalars, others = [], [], []
    for k, v in d.items():
        if k in ("permissions", "hooks", "env", "enabledPlugins", "mcpServers"):
            continue
        if k in SAFE_SCALARS and not isinstance(v, (dict, list)):
            scalars.append(f"{k}={v}")
        else:
            others.append(k)
    perms = d.get("permissions") or {}
    if perms:
        parts = [f"{k} {len(v)}" for k, v in perms.items() if isinstance(v, list) and k != "additionalDirectories"]
        if "defaultMode" in perms:
            parts.append(f"defaultMode={perms['defaultMode']}")
        out.append("permissions: " + (", ".join(parts) or "-"))
        if perms.get("additionalDirectories"):
            out.append("additionalDirectories: " + ", ".join(show(x) for x in perms["additionalDirectories"]))
    for event, matcher, what in hook_commands(d):
        out.append(f"hook {event}[{shorten(matcher, 40)}]: {shorten(mask(what), 130)}")
    if d.get("env"):
        out.append("env (names only): " + ", ".join(sorted(d["env"])))
    if d.get("enabledPlugins"):
        out.append("plugins: " + ", ".join(k + ("" if v else " (off)") for k, v in d["enabledPlugins"].items()))
    if d.get("mcpServers"):
        out.append("mcpServers (names only): " + ", ".join(sorted(d["mcpServers"])))
    if scalars:
        out.append("values: " + ", ".join(scalars))
    if others:
        out.append("other keys: " + ", ".join(others))
    return out


# ---------- git ----------

def git(root: Path, *args: str) -> subprocess.CompletedProcess | None:
    if not shutil.which("git"):
        return None
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_info(root: Path) -> tuple[str, set[str] | None]:
    """Return (description, set of normalized tracked paths or None when not a repo)."""
    top = git(root, "rev-parse", "--show-toplevel")
    if top is None or top.returncode != 0:
        return "not a git repo", None
    toplevel = top.stdout.decode("utf-8", "replace").strip()
    remotes = git(root, "remote")
    rem = remotes.stdout.decode().split() if remotes and remotes.returncode == 0 else []
    desc = "git repo" + (f", remotes: {', '.join(rem)}" if rem else ", no remote (local only)")
    if norm(toplevel) != norm(root):
        desc += f", inside {show(toplevel)}"
    return desc, set()


def tracked_set(root: Path, files: list[Path]) -> set[str]:
    rels = [os.path.relpath(f, root).replace("\\", "/") for f in files]
    if not rels:
        return set()
    r = git(root, "ls-files", "-z", "--", *rels)
    if r is None or r.returncode != 0:
        return set()
    return {norm(root / p) for p in r.stdout.decode("utf-8", "replace").split("\0") if p}


# ---------- harness collection ----------

def nested_instruction_files(root: Path) -> list[Path]:
    found = []
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).parts) - base_depth
        if depth >= NESTED_DEPTH:
            dirnames[:] = []
        else:
            dirnames[:] = sorted(d for d in dirnames if d not in PRUNE and not d.startswith("."))
        if depth == 0:
            continue
        found += [Path(dirpath) / n for n in sorted(filenames) if n in INSTRUCTION_NAMES]
    return found


def skill_line(fm: dict) -> str:
    flags = []
    if fm.get("disable-model-invocation", "").lower() == "true":
        flags.append("manual only")
    if fm.get("user-invocable", "").lower() == "false":
        flags.append("model only")
    if fm.get("context") == "fork":
        flags.append("forked")
    for k in ("model", "effort", "agent"):
        if fm.get(k):
            flags.append(f"{k} {fm[k]}")
    tail = f" [{', '.join(flags)}]" if flags else ""
    return f"{fm.get('name', '?')}: {shorten(fm.get('description', '(no description)'), 120)}{tail}"


def agent_line(fm: dict) -> str:
    bits = [fm.get("name", "?")]
    if fm.get("model"):
        bits.append(f"model {fm['model']}")
    if fm.get("tools"):
        bits.append(f"tools {shorten(fm['tools'], 60)}")
    return ", ".join(bits) + f": {shorten(fm.get('description', ''), 100)}"


def collect(root: Path, base: Path, is_user: bool) -> tuple[list[tuple[Path, list[str]]], list[str]]:
    """Return (file entries, extra note lines). `base` holds skills/, agents/, rules/... ."""
    entries: list[tuple[Path, list[str]]] = []
    notes: list[str] = []

    instr = [CONFIG_DIR / "CLAUDE.md"] if is_user else [root / f for f in ROOT_FILES]
    for p in instr:
        if p.is_file():
            entries.append((p, heading_lines(p)))
    if not is_user:
        for p in nested_instruction_files(root):
            entries.append((p, heading_lines(p, limit=8)))

    hook_cmds: list[str] = []
    for name in ("settings.json", "settings.local.json"):
        p = base / name
        if p.is_file():
            d = load_json(p) or {}
            entries.append((p, settings_summary(d)))
            hook_cmds += [c for _, _, c in hook_commands(d)] if "__error__" not in d else []
    if not is_user and (root / ".mcp.json").is_file():
        d = load_json(root / ".mcp.json") or {}
        names = sorted((d.get("mcpServers") or {}).keys()) if "__error__" not in d else ["UNPARSEABLE"]
        entries.append((root / ".mcp.json", ["mcpServers (names only): " + (", ".join(names) or "-")]))

    rules = base / "rules"
    if rules.is_dir():
        for p in sorted(rules.rglob("*.md")):
            fm = frontmatter(p)
            scope = f"paths: {shorten(fm['paths'], 100)}" if fm.get("paths") else "no paths: loads every session"
            entries.append((p, [scope] + heading_lines(p, limit=6)))

    skills = base / "skills"
    if skills.is_dir():
        for p in sorted(skills.glob("*/SKILL.md")):
            extra = sorted(x.name for x in p.parent.iterdir() if x.name != "SKILL.md")
            lines = [skill_line(frontmatter(p))]
            if extra:
                lines.append("also: " + ", ".join(extra))
            changed = support_marks(p.parent, p)
            if changed:
                lines.append("supporting files: " + ", ".join(changed))
            entries.append((p, lines))
        synced = skills / "synced"
        if synced.is_dir():
            n = len(list(synced.glob("*/*/SKILL.md")))
            notes.append(f"skills/synced: {n} skills synced from claude.ai (managed there, not edited here)")

    agents = base / "agents"
    if agents.is_dir():
        for p in sorted(agents.rglob("*.md")):
            entries.append((p, [agent_line(frontmatter(p))]))

    commands = base / "commands"
    if commands.is_dir():
        for p in sorted(commands.rglob("*.md")):
            entries.append((p, [shorten(frontmatter(p).get("description", "(no description)"), 120)]))

    hooks = base / "hooks"
    if hooks.is_dir():
        for p in sorted(x for x in hooks.iterdir() if x.is_file()):
            wired = any(p.name in c for c in hook_cmds)
            entries.append((p, ["wired in settings" if wired else
                                "not referenced by this level's settings (helper, leftover or wired elsewhere)"]))
        for d in sorted(x for x in hooks.iterdir() if x.is_dir()):
            n = sum(1 for x in d.rglob("*") if x.is_file())
            notes.append(f"{tilde(d) if is_user else show(os.path.relpath(d, root))}/: {n} files (not listed)")

    if not is_user:
        for sub, pat in MIRRORS:
            d = root / sub
            if d.is_dir():
                items = sorted({(x.parent.name if x.name == "SKILL.md" else x.name) for x in d.glob(pat) if x.is_file()})
                if items:
                    notes.append(f"{sub} ({len(items)}): {shorten(', '.join(items), 200)}")
    return entries, notes


def personal_parts() -> list[tuple[str, str]]:
    """(name, kind) of what only this user has: the user level's skills, commands, subagents and hook scripts, and
    the plugins installed for the user rather than for a project."""
    out = {(p.parent.name, "skill") for p in (CONFIG_DIR / "skills").glob("*/SKILL.md")}
    out |= {(p.stem, "command") for p in (CONFIG_DIR / "commands").rglob("*.md")}
    out |= {(frontmatter(p).get("name") or p.stem, "agent") for p in (CONFIG_DIR / "agents").rglob("*.md")}
    out |= {(p.name, "hook") for p in (CONFIG_DIR / "hooks").glob("*") if p.is_file()}
    out |= {(e["id"].rpartition("@")[0], "plugin") for e in installed_plugins() if e["scope"] == "user"}
    return sorted((n, k) for n, k in out if n)


def names_part(name: str, kind: str) -> re.Pattern:
    """Where a text names a personal part: a hook by its file name, a plugin as `plugin:skill`, the others as
    `/name`, in backticks, or next to the word for what it is ("the name skill"). A bare word is no mention."""
    n = re.escape(name)
    if kind == "hook":
        return re.compile(rf"(?<![\w.-]){n}(?![\w-])", re.I)
    if kind == "plugin":
        return re.compile(rf"(?<![\w.-]){n}:(?=[a-z])", re.I)
    word = "(?:skill|command|sub-?agent|agent)"
    return re.compile(rf"(?<![\w./~-])/{n}(?![\w/:.-]*[\w/])|`{n}`|\b{word}\s+[\"']?{n}(?![\w-])"
                      rf"|(?<![\w-]){n}[\"']?\s+{word}\b", re.I)


def personal_path() -> re.Pattern:
    """A path in this user's home folder written out in full, or one under ~/.claude. Not ~ alone: ~/.ssh is a folder
    everyone has. Nor the memory folder and the login file, which each person has too."""
    sep = r"[\\/]+"
    parts = [re.escape(x) for x in re.split(r"[\\/]+", str(HOME))]
    if re.fullmatch(r"[A-Za-z]:", parts[0]):
        parts[0] = f"(?:{parts[0]}|/{parts[0][0]})"  # Git Bash writes C: as /c
    tilde_home = r"(?:~|\$HOME|\$\{HOME\}|%USERPROFILE%|\$env:USERPROFILE)"
    tail = r"[\w.*<>\\/-]+"
    return re.compile(sep.join(parts) + sep + tail
                      + "|" + tilde_home + sep + r"\.claude" + sep + r"(?!projects\b|\.credentials)" + tail, re.I)


def only_here(root: Path, files: list[Path]) -> dict[str, list[str]]:
    """norm(path) -> the things a shared file names that only this user has, with their first line. `files` are the
    project's committed harness files: a part the project holds but hasn't committed is still missing for the others,
    and says so. A hint to read by: names and paths only, never the line's text."""
    base = root / ".claude"
    here = {p: p.parent.name for p in (base / "skills").glob("*/SKILL.md")}
    here |= {p: p.stem for sub in ("commands", "agents") for p in (base / sub).rglob("*.md")}
    here |= {p: p.name for p in (base / "hooks").glob("*") if p.is_file()}
    committed = {norm(f) for f in files}
    own = {name.lower() for p, name in here.items() if norm(p) in committed}
    enabled = (load_json(base / "settings.json") or {}).get("enabledPlugins")
    if isinstance(enabled, dict) and norm(base / "settings.json") in committed:
        own |= {k.rpartition("@")[0].lower() for k, v in enabled.items() if v}
    waiting = {name.lower() for name in here.values()} - own
    parts = [(n, k, names_part(n, k)) for n, k in personal_parts() if n.lower() not in own]
    path = personal_path()
    out: dict[str, list[str]] = {}
    for f in files:
        found: dict[str, int] = {}
        for i, line in enumerate(read_text(f).splitlines(), 1):
            for m in path.finditer(line):
                p = m.group(0).rstrip(".")
                # A path to one of the parts counts as its name, so that a part has one name in the list.
                if not any(re.search(rf"/{k}s/{re.escape(n)}(?![\w-])", p.replace("\\", "/"), re.I)
                           for n, k, _ in parts):
                    found.setdefault(shorten(mask(p), 200), i)
            for name, kind, rx in parts:
                if rx.search(line) or re.search(rf"\.claude[\\/]+{kind}s[\\/]+{re.escape(name)}(?![\w-])", line, re.I):
                    found.setdefault(f"{kind} {name}", i)
        if found:
            hits = []
            for what, i in found.items():
                late = ", in the project but not committed" if what.partition(" ")[2].lower() in waiting else ""
                hits.append(f"{what} (line {i}{late})")
            out[norm(f)] = hits[:ONLY_HERE_MAX] + ([f"and {len(hits) - ONLY_HERE_MAX} more"]
                                                   if len(hits) > ONLY_HERE_MAX else [])
    return out


def memory_summary(proj_dir: Path, detail: bool) -> list[str]:
    mem = proj_dir / "memory"
    if not mem.is_dir():
        return [f"auto-memory: none ({tilde(proj_dir)} holds transcripts only)"]
    files = sorted(p for p in mem.glob("*.md") if p.name != "MEMORY.md")
    types: Counter[str] = Counter()
    rows, changes = [], []
    for p in files:
        fm = frontmatter(p)
        t = fm.get("type") or fm.get("metadata.type") or "?"
        types[t] += 1
        m = track(p)
        if m:
            changes.append(p.name + m)
        rows.append(f"    [{t}] {p.name}{m}: {shorten(fm.get('description', ''), 110)}")
    newest = max((p.stat().st_mtime for p in files), default=None)
    head = f"auto-memory: {tilde(mem)}: {len(files)} files"
    if types:
        head += " (" + ", ".join(f"{k} {v}" for k, v in types.most_common()) + ")"
    if newest:
        head += f", newest {datetime.fromtimestamp(newest):%Y-%m-%d}"
    index = mem / "MEMORY.md"
    out = [head]
    if index.is_file():
        linked = set(re.findall(r"\]\(([^)]+?\.md)\)", read_text(index)))
        names = {p.name for p in files}
        missing = sorted(names - linked)
        broken = sorted(x for x in linked if not (mem / x).is_file())
        out.append(f"MEMORY.md: {file_info(index)}"
                   + (f"; NOT indexed: {', '.join(missing)}" if missing else "")
                   + (f"; BROKEN pointers: {', '.join(broken)}" if broken else ""))
    elif files:
        out.append("MEMORY.md: MISSING")
    if changes:
        out.append("memory changes: " + ", ".join(changes))
    if detail:
        out += rows
    return out


def print_level(title: str, root: Path, base: Path, is_user: bool, mem_dir: Path | None, detail: bool,
                hints: bool = True) -> bool:
    global LEVEL
    LEVEL = "user" if is_user else show(root)
    entries, notes = collect(root, base, is_user)
    gdesc, tracked = git_info(base if is_user else root)
    if tracked is not None:
        tracked = tracked_set(base if is_user else root, [p for p, _ in entries])
    shared = tracked if hints and not is_user and tracked and ", remotes: " in gdesc else set()
    personal = only_here(root, [p for p, _ in entries if norm(p) in shared]) if shared else {}
    mem_lines = memory_summary(mem_dir, detail) if mem_dir else []
    if not entries and not notes and not (mem_dir and (mem_dir / "memory").is_dir()):
        return False
    is_new = (OLD_LEVELS is not None and not is_user
              and level_key(LEVEL) not in {level_key(k) for k in OLD_LEVELS})
    new = " (NEW since the last snapshot)" if is_new else ""
    print(f"\n## {title}: {show(root)}{new}")
    print(f"{gdesc}")
    for line in mem_lines:
        print(line)
    for p, details in entries:
        rel = tilde(p) if is_user else show(os.path.relpath(p, root))
        track = "" if tracked is None else (", tracked" if norm(p) in tracked else ", NOT tracked")
        print(f"- {rel}: {file_info(p)}{track}")
        for d in details:
            print(f"    {d}")
        if norm(p) in personal:
            print(f"    only on this computer, colleagues don't have it: {', '.join(personal[norm(p)])}")
    for n in notes:
        print(f"- {n}")
    return True


# ---------- Claude Desktop ----------

def desktop_config() -> Path | None:
    if sys.platform == "win32":
        roaming = Path(os.environ.get("APPDATA") or HOME / "AppData" / "Roaming")
        candidates = [roaming / "Claude" / "claude_desktop_config.json"]
        local = Path(os.environ.get("LOCALAPPDATA") or HOME / "AppData" / "Local")
        candidates += sorted(local.glob("Packages/*Claude*/LocalCache/Roaming/Claude/claude_desktop_config.json"))
    elif sys.platform == "darwin":
        candidates = [HOME / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"]
    else:
        candidates = [Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "Claude" /
                      "claude_desktop_config.json"]
    return next((c for c in candidates if c.is_file()), None)


def print_desktop() -> None:
    global LEVEL
    LEVEL = "desktop"
    p = desktop_config()
    print("\n## Claude Desktop")
    if not p:
        print("- no claude_desktop_config.json found")
    else:
        d = load_json(p) or {}
        print(f"- {show(p)}: {file_info(p)}")
        if "__error__" in d:
            print(f"    UNPARSEABLE ({d['__error__']})")
        else:
            print("    mcpServers (names only): " + (", ".join(sorted(d.get("mcpServers") or {})) or "-"))
            for k, v in d.items():
                if k != "mcpServers":
                    sub = f" (keys: {', '.join(sorted(v))})" if isinstance(v, dict) else ""
                    print(f"    {k}{sub}")
    print("- claude.ai account settings (profile preferences, memory, project instructions) are not readable "
          "from here; ask the user to paste them if they matter")


# ---------- project discovery ----------

def load_config() -> dict:
    cfg = load_json(CONFIG_FILE)
    if cfg is None:
        return {}
    if "__error__" in cfg:
        print(f"WARNING: {show(CONFIG_FILE)} is not valid JSON ({cfg['__error__']}); using defaults", file=sys.stderr)
        return {}
    return cfg


def level_key(k: str) -> str:
    return k if k in ("user", "desktop") else norm(k)


def load_state() -> dict | None:
    """state.json as a dict: {} when missing, None when unreadable (never overwrite it then)."""
    st = load_json(STATE_FILE)
    if st is None:
        return {}
    if not isinstance(st, dict) or "__error__" in st:
        return None
    return st


def write_state(st: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, STATE_FILE)


# ---------- installed plugins (the security check reads these; --record saves the versions it checks) ----------

def installed_plugins() -> list[dict]:
    """Every installed plugin entry in ~/.claude/plugins/installed_plugins.json: id (name@marketplace),
    marketplace, version, scope, project (its path, for a project or local install) and folder."""
    data = load_json(CONFIG_DIR / "plugins" / "installed_plugins.json")
    plugins = data.get("plugins") if isinstance(data, dict) else None
    out = []
    for pid, entries in plugins.items() if isinstance(plugins, dict) else []:
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, dict) and e.get("installPath"):
                out.append({"id": pid, "marketplace": pid.rpartition("@")[2],
                            "version": str(e.get("version") or e.get("gitCommitSha") or "?"),
                            "scope": str(e.get("scope") or "user"), "project": e.get("projectPath") or None,
                            "folder": Path(e["installPath"])})
    return out


def plugins_on(roots: list[Path]) -> tuple[list[dict], list[dict]]:
    """The installed plugins that load at the user level or in one of `roots`, split into those turned on in at
    least one of these places and those turned off in all of them. In each place later settings files win (user,
    then project, then local), as Claude Code merges `enabledPlugins`; a plugin no file names is on."""
    def settings(p: Path) -> dict:
        d = load_json(p)
        return d if isinstance(d, dict) and "__error__" not in d else {}

    user = settings(CONFIG_DIR / "settings.json")
    places = [(None, [user])] + [(r, [user, settings(r / ".claude" / "settings.json"),
                                      settings(r / ".claude" / "settings.local.json")]) for r in roots]
    on, off = [], []
    for e in installed_plugins():
        everywhere = e["scope"] in ("user", "managed")
        states = []
        for root, chain in places:
            if not everywhere and (root is None or norm(e["project"] or "") != norm(root)):
                continue
            state = True
            for d in chain:
                ep = d.get("enabledPlugins")
                if isinstance(ep, dict) and e["id"] in ep:
                    state = bool(ep[e["id"]])
            states.append(state)
        if states:
            (on if any(states) else off).append(dict(e, place="user" if everywhere else show(e["project"])))
    return on, off


def skipped_catalogs() -> tuple[set[str], set[str]]:
    """The marketplaces whose plugins the security check skips (the user's decision, 2026-12-18): the company's
    own (`team_marketplaces` in config.json) and Anthropic's (a source repository under anthropics/)."""
    team = {str(m) for m in load_config().get("team_marketplaces") or [] if m}
    km = load_json(CONFIG_DIR / "plugins" / "known_marketplaces.json")
    anthropic = set()
    for name, m in km.items() if isinstance(km, dict) and "__error__" not in km else []:
        src = m.get("source") if isinstance(m, dict) else None
        where = str(src.get("repo") or src.get("url") or "") if isinstance(src, dict) else ""
        if where.lower().startswith("anthropics/"):
            anthropic.add(name)
    return team, anthropic - team


def plugins_to_check(roots: list[Path]) -> tuple[list[dict], dict[str, list[str]]]:
    """The plugins the security check looks at (on, and from neither the company's nor Anthropic's catalogs) and
    the ids of the others by reason: company, anthropic, off."""
    on, off = plugins_on(roots)
    team, anthropic = skipped_catalogs()
    check, skipped = [], {"company": [], "anthropic": [], "off": sorted({e["id"] for e in off})}
    for e in on:
        if e["marketplace"] in team:
            skipped["company"].append(e["id"])
        elif e["marketplace"] in anthropic:
            skipped["anthropic"].append(e["id"])
        else:
            check.append(e)
    skipped["company"], skipped["anthropic"] = sorted(set(skipped["company"])), sorted(set(skipped["anthropic"]))
    return check, skipped


def user_changes(old: dict[str, str], new: dict[str, str]) -> dict[str, str]:
    """What changed at the user level between two fingerprints: {file under ~/.claude: new, changed or deleted}.
    A skill counts as one entry, its folder."""
    def grouped(files: dict[str, str]) -> dict[str, dict[str, str]]:
        out: dict[str, dict[str, str]] = {}
        for p, digest in files.items():
            rel = show(os.path.relpath(p, CONFIG_DIR))
            parts = rel.split("/")
            out.setdefault("/".join(parts[:2]) + "/" if parts[0] == "skills" and len(parts) > 2 else rel,
                           {})[norm(p)] = digest
        return out

    a, b = grouped(old), grouped(new)
    return {k: "new" if k not in a else "deleted" if k not in b else "changed"
            for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)}


def merge_changes(steps: list[dict[str, str]]) -> dict[str, str]:
    """Several user_changes() in a row as one: a file that came new and then changed is still new."""
    out: dict[str, str] = {}
    for step in steps:
        for k, v in step.items():
            out[k] = "new" if v == "changed" and out.get(k) == "new" else v
    return dict(sorted(out.items()))


def scan_log(snap) -> tuple[int, dict[str, dict], list[dict]]:
    """From a snapshot: its run number (0 when it was saved before runs were counted), {level_key(project): {run,
    on} of its last scan}, and the user-level changes per run, oldest first: [{run, on, files}]."""
    snap = snap if isinstance(snap, dict) else {}
    run = snap.get("run") if isinstance(snap.get("run"), int) else 0
    scans = snap.get("scans") if isinstance(snap.get("scans"), dict) else {}
    log = snap.get("user_changes") if isinstance(snap.get("user_changes"), list) else []
    return (run, {level_key(k): v for k, v in scans.items() if isinstance(v, dict) and isinstance(v.get("run"), int)},
            [c for c in log if isinstance(c, dict) and isinstance(c.get("run"), int)
             and isinstance(c.get("files"), dict)])


def save_snapshot(scanned: set[str], picked: set[str] | None = None) -> int:
    st = load_state()
    if st is None:
        print(f"ERROR: {show(STATE_FILE)} is not valid JSON; fix or remove it, then run --record again")
        return 1
    # Every scanned level goes in, also one without harness files (a project known only by its memory folder),
    # so that the next --since last doesn't report it as a new project again.
    levels = {k: dict(sorted(SEEN.get(k, {}).items())) for k in sorted(set(SEEN) | scanned)}
    kept = 0
    snap = st.get("snapshot")
    old = snap.get("levels") if isinstance(snap, dict) else None
    old = old if isinstance(old, dict) else {}
    if picked is not None:
        # Projects the user didn't pick were not read: keep their earlier fingerprints, so the next run that
        # picks one compares it with the last time it was scanned. A picked project that is gone drops out.
        now = {level_key(k) for k in levels}
        for k, v in old.items():
            lk = level_key(k)
            if k not in ("user", "desktop") and lk not in now and lk not in picked and isinstance(v, dict):
                levels[k] = v
                kept += 1
        levels = dict(sorted(levels.items()))
    # A personal change reaches every project, also those this run didn't read: note what changed at the user level
    # since the last snapshot and the run each project was scanned in, so the next run that picks one of them can
    # name the changes it was never compared with. Changes every project has been compared with drop out.
    last, scans, log = scan_log(snap)
    run, on = last + 1, f"{datetime.now():%Y-%m-%d}"
    fresh = {level_key(k) for k in scanned}
    scans = {k: {"run": run, "on": on} if level_key(k) in fresh else scans[level_key(k)]
             for k in levels if k not in ("user", "desktop") and (level_key(k) in fresh or level_key(k) in scans)}
    if isinstance(old.get("user"), dict):
        changed = user_changes(old["user"], levels.get("user", {}))
        log += [{"run": run, "on": on, "files": changed}] if changed else []
    oldest = min((s["run"] for s in scans.values()), default=run)
    st["snapshot"] = {"recorded": datetime.now().isoformat(timespec="minutes"), "run": run, "scans": scans,
                      "user_changes": [c for c in log if c["run"] > oldest], "levels": levels}
    # The plugin versions the security check looked at in this run: the next run checks only new plugins and new
    # versions. Plugins of projects not scanned keep their earlier entries.
    checked, _ = plugins_to_check([Path(k) for k in scanned if k not in ("user", "desktop")])
    seen = st.get("plugins_checked") if isinstance(st.get("plugins_checked"), dict) else {}
    seen.update({e["id"]: e["version"] for e in checked})
    st["plugins_checked"] = dict(sorted(seen.items()))
    write_state(st)
    files = sum(len(v) for v in levels.values())
    projects = sum(1 for k in levels if k not in ("user", "desktop")) - kept
    extra = f"; {kept} projects not picked keep their earlier fingerprints" if picked is not None else ""
    print(f"Recorded a snapshot of {files} harness files (user level, Claude Desktop, {projects} projects{extra}) "
          f"and the versions of {len(checked)} plugins the security check looked at in {show(STATE_FILE)}")
    return 0


# ---------- changes applied without the part they need: remembered until settled ----------

def load_halves(st: dict) -> list[dict]:
    items = st.get("half_applied")
    return [h for h in items if isinstance(h, dict) and isinstance(h.get("n"), int)] if isinstance(items, list) else []


def add_half(applied: str, left_out: str, at: list[str], why: str) -> int:
    st = load_state()
    if st is None:
        print(f"ERROR: {show(STATE_FILE)} is not valid JSON; fix or remove it, then try again")
        return 1
    places = []
    for t in at:
        t = t.strip()
        if t.lower() not in ("user", "desktop") and not os.path.isdir(os.path.expanduser(t)):
            print(f"ERROR: a target is user, desktop or an existing project folder, not {t!r}. Nothing saved")
            return 2
        places.append(t.lower() if t.lower() in ("user", "desktop")
                      else show(os.path.abspath(os.path.expanduser(t))))
    texts = [" ".join(t.split()) for t in (applied, left_out)]
    if not all(texts):
        print("ERROR: name both the change applied and the one left out. Nothing saved")
        return 2
    halves = load_halves(st)
    new = {"applied": texts[0], "applied_at": places[0], "left_out": texts[1], "left_out_at": places[1]}

    def key(h: dict) -> tuple:
        return tuple(level_key(str(h.get(k))) if k.endswith("_at") else str(h.get(k)).lower() for k in new)

    same = next((h for h in halves if key(h) == key(new)), None)
    n = same["n"] if same else max((h["n"] for h in halves), default=0) + 1
    entry = {"n": n, "on": f"{datetime.now():%Y-%m-%d}", **new, "why": " ".join(why.split())}
    st["half_applied"] = sorted([h for h in halves if h is not same] + [entry], key=lambda h: h["n"])
    write_state(st)
    print(f"Saved in {show(STATE_FILE)}: {half_line(entry)}")
    return 0


def settle_halves(numbers: list[int], keep: bool) -> int:
    """Take pairs off the reminder list: `keep` marks them as left out on purpose, else they are forgotten."""
    st = load_state()
    if st is None:
        print(f"ERROR: {show(STATE_FILE)} is not valid JSON; fix or remove it, then try again")
        return 1
    halves = load_halves(st)
    unknown = sorted(set(numbers) - {h["n"] for h in halves})
    if unknown:
        print("ERROR: no such number: " + ", ".join(map(str, unknown)) + ". Nothing changed")
        return 2
    if keep:
        st["half_applied"] = [{**h, "kept": f"{datetime.now():%Y-%m-%d}"} if h["n"] in numbers else h for h in halves]
    else:
        st["half_applied"] = [h for h in halves if h["n"] not in numbers]
    write_state(st)
    left = sum(1 for h in st["half_applied"] if not h.get("kept"))
    print(f"{'Left out on purpose' if keep else 'Forgotten'}: {len(set(numbers))}; still open: {left}")
    return 0


def half_line(h: dict) -> str:
    why = f"; what can go wrong: {h['why']}" if h.get("why") else ""
    return mask(f"{h['n']}. since {h.get('on', '?')}, applied: {h.get('applied')} [{h.get('applied_at')}]; "
                f"left out: {h.get('left_out')} [{h.get('left_out_at')}]{why}")


def print_halves(scanned: set[str]) -> None:
    """The changes applied without the part they need, where this inventory covers both places. The others are
    only counted: their projects were not picked."""
    halves = load_halves(load_state() or {})
    if not halves:
        return
    here = {level_key(lv) for lv in scanned}
    now = [h for h in halves if {level_key(str(h.get("applied_at"))), level_key(str(h.get("left_out_at")))} <= here]
    print("\n## Applied without the part they need")
    for h in now:
        if not h.get("kept"):
            print(f"- {half_line(h)}")
    for h in now:
        if h.get("kept"):
            print(f"- left out on purpose ({h['kept']}), don't propose it again: {half_line(h)}")
    if len(halves) > len(now):
        print(f"- in projects not scanned now: {len(halves) - len(now)}, not shown")


# ---------- the projects to scan: listed first, picked by the user, saved ----------

def discover(cfg: dict, extra: str | None = None) -> tuple[dict[str, str], dict[str, str], int]:
    """Project candidates: norm(path) -> display path, norm(path) -> where it was found, and the number of
    project entries in ~/.claude.json. Reads paths only."""
    candidates: dict[str, str] = {}
    origin: dict[str, str] = {}

    def add(p: str, src: str) -> None:
        k = norm(p)
        if k not in candidates:
            candidates[k] = show(os.path.abspath(os.path.expanduser(p)))
            origin[k] = src

    cj = load_json(CLAUDE_JSON)
    cj_count = 0
    if isinstance(cj, dict) and "__error__" not in cj:
        for p in (cj.get("projects") or {}):
            cj_count += 1
            add(p, "claude.json")
    for p in cfg.get("extra_projects", []):
        add(p, "config extra_projects")
    for parent in cfg.get("scan_parents", []):
        pp = Path(parent).expanduser()
        if pp.is_dir():
            for child in sorted(pp.iterdir()):
                if child.is_dir() and any((child / m).exists() for m in MARKERS):
                    add(str(child), f"config scan_parents {show(pp)}")
    if extra:
        add(extra, "--project")
    return candidates, origin, cj_count


def memory_dirs() -> dict[str, Path]:
    proj_root = CONFIG_DIR / "projects"
    return {d.name.lower(): d for d in proj_root.iterdir() if d.is_dir()} if proj_root.is_dir() else {}


def has_harness(root: Path, mem_dir: Path | None) -> bool:
    """Whether the inventory would list anything for this folder. Looks at names only; reads no file."""
    if any((root / f).exists() for f in ROOT_FILES + [".claude", ".mcp.json"]):
        return True
    if any((root / d).is_dir() for d, _ in MIRRORS):
        return True
    if mem_dir is not None and (mem_dir / "memory").is_dir():
        return True
    return bool(nested_instruction_files(root))


def offered_projects(cfg: dict) -> tuple[list[str], list[str], list[str], list[str]]:
    """The projects the user can pick, in the inventory's order, and the excluded, vanished and empty ones."""
    candidates, _, _ = discover(cfg)
    excludes = [e.lower().replace("\\", "/") for e in cfg.get("exclude", DEFAULT_EXCLUDE)]
    mem = memory_dirs()
    user_keys = {norm(HOME), norm(CONFIG_DIR)}
    offered, excluded, gone, empty = [], [], [], []
    for k in sorted(candidates, key=lambda x: candidates[x].lower()):
        disp = candidates[k]
        if k in user_keys:
            continue
        rule = next((e for e in excludes if fnmatch.fnmatch(disp.lower(), e)), None)
        if rule:
            excluded.append(f"{disp} (matches {rule})")
        elif not os.path.isdir(disp):
            gone.append(disp)
        elif has_harness(Path(disp), mem.get(encode_project(disp))):
            offered.append(disp)
        else:
            empty.append(disp)
    return offered, excluded, gone, empty


def load_selection() -> dict | None:
    """The projects picked at the start of the last scan-and-repair run, {"recorded", "projects"}, or None."""
    sel = (load_state() or {}).get("selection")
    if isinstance(sel, dict) and isinstance(sel.get("projects"), list):
        return sel
    return None


def no_pick_error() -> str:
    """What --selected says when load_selection() finds no pick: none saved yet, or state.json can't be read."""
    if load_state() is None:
        return (f"ERROR: {show(STATE_FILE)} is not valid JSON, so the saved pick can't be read; fix or remove it, "
                "then pick again")
    return "ERROR: no saved pick. Run inventory.py --list, ask the user which projects to scan, then --select"


def picked_keys() -> set[str]:
    sel = load_selection()
    return {norm(p) for p in sel["projects"]} if sel else set()


def labels(paths: list[str]) -> dict[str, str]:
    """A short name per project: the folder name, with its parent folder where two share a name."""
    base = {p: Path(p).name or p for p in paths}
    counts = Counter(v.lower() for v in base.values())
    return {p: f"{Path(p).parent.name}/{base[p]}" if counts[base[p].lower()] > 1 else base[p] for p in paths}


def list_projects(as_json: bool) -> int:
    st = load_state()
    if st is None:
        print(f"WARNING: {show(STATE_FILE)} is not valid JSON; the last pick can't be shown", file=sys.stderr)
        st = {}
    offered, excluded, gone, empty = offered_projects(load_config())
    sel = load_selection()
    picked = {norm(p) for p in sel["projects"]} if sel else set()
    snap = st.get("snapshot")
    old = snap.get("levels") if isinstance(snap, dict) else None
    known = {level_key(k) for k in old} if isinstance(old, dict) else None
    names = labels(offered)
    lost = [p for p in (sel["projects"] if sel else []) if norm(p) not in {norm(o) for o in offered}]
    rows = [{"n": i, "label": names[p], "path": p, "picked": norm(p) in picked,
             "never_scanned": known is not None and level_key(p) not in known}
            for i, p in enumerate(offered, 1)]
    if as_json:
        print(json.dumps({"picked_before": sel.get("recorded") if sel else None, "projects": rows,
                          "not_offered": {"excluded": excluded, "folder_gone": gone, "no_harness": empty,
                                          "picked_before_not_found": lost}}, indent=1, ensure_ascii=False))
        return 0
    print("# Projects scan-and-repair can scan (folder names only; no harness file has been read)")
    if sel:
        print(f"Picked last time ({sel.get('recorded', '?')}): {len(picked)} project(s), marked [x]")
    else:
        print("No earlier pick saved: nothing is marked")
    for r in rows:
        note = " (never scanned)" if r["never_scanned"] else ""
        print(f"{r['n']:>3}. [{'x' if r['picked'] else ' '}] {r['label']} | {r['path']}{note}")
    print("\nNot offered:")
    print("- excluded: " + ("; ".join(excluded) or "-"))
    print("- folder gone: " + ("; ".join(gone) or "-"))
    print("- no harness and no memory: " + ("; ".join(empty) or "-"))
    if lost:
        print("- picked last time, not found now: " + "; ".join(lost))
    return 0


def select_projects(tokens: list[str]) -> int:
    st = load_state()
    if st is None:
        print(f"ERROR: {show(STATE_FILE)} is not valid JSON; fix or remove it, then pick again")
        return 1
    offered, *_ = offered_projects(load_config())
    by_key = {norm(p): p for p in offered}
    parts: list[str] = []
    for t in tokens:  # "1,3,5" and "1 3 5" are numbers; anything else is one path (it may hold spaces)
        parts += [x for x in re.split(r"[,\s]+", t.strip()) if x] if re.fullmatch(r"[\d,\s]+", t) else [t.strip()]
    words = [x.lower() for x in parts]
    if any(w in ("all", "none", "same") for w in words):
        if len(parts) != 1:
            print("ERROR: all, none and same stand alone; nothing saved")
            return 2
        if words[0] == "all":
            chosen = list(offered)
        elif words[0] == "none":
            chosen = []
        else:
            sel = load_selection()
            if not sel:
                print("ERROR: there is no earlier pick to repeat; nothing saved")
                return 2
            chosen = [by_key[norm(p)] for p in sel["projects"] if norm(p) in by_key]
    else:
        chosen, bad = [], []
        for x in parts:
            if x.isdigit():
                p = offered[int(x) - 1] if 1 <= int(x) <= len(offered) else None
            else:
                p = by_key.get(norm(x))
            if p is None:
                bad.append(x)
            elif p not in chosen:
                chosen.append(p)
        if bad:
            print("ERROR: not among the projects --list offers: " + "; ".join(bad) + ". Nothing saved")
            return 2
    chosen.sort(key=offered.index)
    st["selection"] = {"recorded": datetime.now().isoformat(timespec="minutes"), "projects": chosen}
    write_state(st)
    print(f"Saved the pick in {show(STATE_FILE)}: {len(chosen)} of {len(offered)} projects")
    for p in chosen:
        print(f"- {p}")
    return 0


def show_selection() -> int:
    st = load_state()
    if st is None:
        print(f"ERROR: {show(STATE_FILE)} is not valid JSON")
        return 1
    sel = load_selection()
    if not sel and not st.get("last_run") and not st.get("snapshot"):
        print("scan-and-repair has not run on this machine yet")
        return 0
    print(f"scan-and-repair last finished a run: {st.get('last_run') or 'not yet'}")
    if not sel:
        print("No projects picked yet: runs before the pick existed scanned every project")
        return 0
    print(f"Projects picked {sel.get('recorded', '?')}: {len(sel['projects'])}")
    for p in sel["projects"]:
        print(f"- {p}")
    return 0


def print_unchecked(scanned: set[str]) -> None:
    """For each scanned project already in the snapshot: what changed at the user level since its last scan. A
    project can be unchanged itself and still contradict a personal change made while it wasn't picked. Printed by
    every inventory, not only with --since: --record counts the project as scanned after any run."""
    snap = (load_state() or {}).get("snapshot")
    levels = snap.get("levels") if isinstance(snap, dict) else None
    old = {level_key(k): v for k, v in (levels if isinstance(levels, dict) else {}).items() if isinstance(v, dict)}
    _, scans, log = scan_log(snap)
    now = user_changes(old["user"], SEEN.get("user", {})) if "user" in old else {}
    groups: dict[tuple[str, str], list[str]] = {}
    unknown = []
    for lv in sorted(scanned):
        if lv in ("user", "desktop") or level_key(lv) not in old:
            continue
        s = scans.get(level_key(lv))
        if s is None:
            unknown.append(lv)
            continue
        files = merge_changes([c["files"] for c in log if c["run"] > s["run"]] + [now])
        if files:
            groups.setdefault((str(s.get("on", "?")), ", ".join(f"{k} {v}" for k, v in files.items())), []).append(lv)
    if groups or unknown:
        print("\n## Personal settings changed since these projects were last scanned")
        print("Compare the changes with each project, also where its own files are unchanged.")
    for (on, files), projects in sorted(groups.items()):
        print(f"- {'; '.join(projects)} (last scan {on}): {files}")
    if unknown:
        print("- last scanned before the last scan was recorded per project, compare all personal settings with them "
              "once: " + "; ".join(unknown))


def print_changes(when: str, scanned: set[str], full: bool, picked: set[str] | None = None) -> None:
    old = {level_key(k): v for k, v in (OLD_LEVELS or {}).items() if isinstance(v, dict)}
    deleted = []
    for lv in sorted(scanned):
        before = old.get(level_key(lv))
        if before is None:
            continue
        now = {norm(p) for p in SEEN.get(lv, {})}
        deleted += [(lv, p) for p in sorted(before) if norm(p) not in now]
    new_projects = sorted(lv for lv in scanned if lv not in ("user", "desktop") and level_key(lv) not in old)
    print(f"\n## Changes since the snapshot of {when}")
    print(f"- files: {NEW_COUNT} new, {CHANGED_COUNT} changed, {len(deleted)} deleted "
          f"(NEW and CHANGED are marked above)")
    print("- new projects, review them in full: " + ("; ".join(new_projects) or "-"))
    if deleted:
        print("- deleted files (re-check decisions recorded as applied for these targets):")
        for lv, p in deleted:
            print(f"    {lv}: {p}")
    if full:
        now_keys = {level_key(lv) for lv in scanned}
        dropped = sorted(k for k, v in (OLD_LEVELS or {}).items()
                         if k not in ("user", "desktop") and level_key(k) not in now_keys
                         and (picked is None or level_key(k) in picked))
        print("- in the snapshot but not scanned now (excluded, folder gone or harness removed): "
              + ("; ".join(dropped) or "-"))
        if picked is not None:
            print("- projects not picked for this run were not read, so they are not compared")
    else:
        print("- other projects were not scanned (--project), so they are not compared")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="inventory only this project (plus the user level)")
    ap.add_argument("--memories", action="store_true", help="list every memory's type, name and description")
    ap.add_argument("--since", help="'last' to compare with the last scan-and-repair snapshot, or YYYY-MM-DD to mark "
                                    "files modified on or after that date")
    ap.add_argument("--record", action="store_true", help="scan quietly and save the snapshot to state.json (end of "
                                                          "a scan-and-repair run); add --selected to scan the pick only")
    ap.add_argument("--list", action="store_true", help="list the projects that can be scanned, numbered, with the "
                                                        "last pick marked; reads folder names only")
    ap.add_argument("--json", action="store_true", help="with --list: print it as JSON")
    ap.add_argument("--select", nargs="+", metavar="PICK", help="save the projects to scan: numbers from --list, "
                                                                "paths, or one of all, none, same")
    ap.add_argument("--selected", action="store_true", help="scan only the projects saved with --select")
    ap.add_argument("--show-selection", action="store_true", help="print the saved pick, and whether scan-and-repair "
                                                                  "has run on this machine")
    ap.add_argument("--not-picked", action="store_true", help="list only the projects not picked, for one question "
                                                              "the user said yes to; nothing is compared or saved")
    ap.add_argument("--half", nargs=2, metavar=("APPLIED", "LEFT_OUT"), help="remember a change applied without the "
                                                                             "part it needs; takes --at and --why")
    ap.add_argument("--at", nargs=2, metavar="TARGET", help="with --half: where the applied and the left-out part "
                                                            "belong (user, desktop or a project path)")
    ap.add_argument("--why", help="with --half: what can go wrong without the part left out")
    ap.add_argument("--half-done", nargs="+", type=int, metavar="N", help="forget these --half entries: complete "
                                                                          "now, or the change is gone")
    ap.add_argument("--half-keep", nargs="+", type=int, metavar="N", help="mark these --half entries as left out on "
                                                                          "purpose")
    args = ap.parse_args()

    standalone = [n for n, v in (("--list", args.list), ("--select", args.select),
                                 ("--show-selection", args.show_selection), ("--not-picked", args.not_picked),
                                 ("--half", args.half), ("--half-done", args.half_done),
                                 ("--half-keep", args.half_keep)) if v]
    if (args.at or args.why) and not args.half:
        ap.error("--at and --why go with --half")
    if standalone:
        others = args.project or args.since or args.memories or args.record or args.selected
        if len(standalone) > 1 or others:
            ap.error(f"{standalone[0]} takes no other option")
        if args.json and not args.list:
            ap.error("--json goes with --list")
        if args.list:
            return list_projects(args.json)
        if args.select:
            return select_projects(args.select)
        if args.half:
            if not args.at:
                ap.error("--half needs --at: where the applied and the left-out part belong")
            return add_half(*args.half, args.at, args.why or "")
        if args.half_done or args.half_keep:
            return settle_halves(args.half_done or args.half_keep, keep=bool(args.half_keep))
        if args.show_selection:
            return show_selection()
    if args.json:
        ap.error("--json goes with --list")
    if args.selected or args.not_picked:
        if args.project:
            ap.error("--selected and --project don't go together")
        if not load_selection():
            print(no_pick_error())
            return 2
    if args.not_picked:
        scan_not_picked()
        return 0

    if args.record:
        if args.project or args.since or args.memories:
            ap.error("--record takes no other option but --selected")
        with contextlib.redirect_stdout(io.StringIO()):
            scanned = scan(args)
        return save_snapshot(scanned, picked_keys() if args.selected else None)

    global SINCE, OLD_LEVELS, OLD_FILES
    when = "?"
    if args.since == "last":
        st = load_state()
        if st is None:
            print(f"WARNING: {show(STATE_FILE)} is not valid JSON; nothing is marked (full review)", file=sys.stderr)
            st = {}
        snap = st.get("snapshot")
        if isinstance(snap, dict) and isinstance(snap.get("levels"), dict):
            OLD_LEVELS = snap["levels"]
            OLD_FILES = {norm(p): h for lv in OLD_LEVELS.values() if isinstance(lv, dict) for p, h in lv.items()}
            when = str(snap.get("recorded", "?"))
        elif st.get("last_run"):
            SINCE = str(st["last_run"])
            print(f"NOTE: no file snapshot in state.json yet; marking files modified on or after the last run "
                  f"({SINCE}). Deleted files and new projects can't be detected this time.")
        else:
            print("NOTE: no earlier run recorded in state.json, so nothing is marked (full review)")
    elif args.since:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
            ap.error("--since expects YYYY-MM-DD or 'last'")
        SINCE = args.since

    scanned = scan(args)
    print_unchecked(scanned)
    print_halves(scanned)
    if OLD_LEVELS is not None:
        print_changes(when, scanned, full=not args.project, picked=picked_keys() if args.selected else None)
    elif SINCE:
        print(f"\n{CHANGED_COUNT} listed files changed on or after {SINCE} (marked CHANGED)")
    return 0


def scan_not_picked() -> None:
    """The harness files of the projects --list offers that are not in the pick, for one question the user said yes
    to: does a personal change contradict them? Nothing is compared, and nothing is saved."""
    offered, *_ = offered_projects(load_config())
    picked = picked_keys()
    rest = [p for p in offered if norm(p) not in picked]
    print("# Projects not picked for this run: read only for the question the user said yes to")
    if not rest:
        print("Every project that can be scanned was picked.")
    empty = [p for p in rest
             if not print_level("Project", Path(p), Path(p) / ".claude", False, None, False, hints=False)]
    if empty:
        print("\n- no Claude files of their own (only auto-memory): " + "; ".join(empty))


def scan(args: argparse.Namespace) -> set[str]:
    """Print the inventory; return the levels scanned ("user", "desktop" and each project shown)."""
    scanned = {"user", "desktop"}
    cfg = load_config()
    excludes = [e.lower().replace("\\", "/") for e in cfg.get("exclude", DEFAULT_EXCLUDE)]
    candidates, origin, cj_count = discover(cfg, args.project)
    picked = picked_keys() if args.selected else None

    proj_root = CONFIG_DIR / "projects"
    mem_dirs = memory_dirs()
    used_mem: set[str] = set()

    print(f"# Claude Code harness inventory ({datetime.now():%Y-%m-%d %H:%M})")
    print(f"Sources: {show(CLAUDE_JSON)} ({cj_count} project entries, "
          f"{len(candidates)} distinct paths with config), config {'present' if CONFIG_FILE.is_file() else 'absent'} "
          f"({show(CONFIG_FILE)}), {len(mem_dirs)} folders under {tilde(proj_root)}")

    print_level("User level", CONFIG_DIR, CONFIG_DIR, True, None, args.memories)
    print_desktop()

    user_keys = {norm(HOME), norm(CONFIG_DIR)}
    excluded, gone, empty, not_picked = [], [], [], []
    only = norm(args.project) if args.project else None
    for k in sorted(candidates, key=lambda x: candidates[x].lower()):
        disp = candidates[k]
        enc = encode_project(disp)
        if enc in mem_dirs:
            used_mem.add(enc)
        if only and k != only:
            continue
        if k in user_keys:
            continue
        rule = next((e for e in excludes if fnmatch.fnmatch(disp.lower(), e)), None)
        if rule:
            excluded.append(f"{disp} (matches {rule})")
            continue
        if not os.path.isdir(disp):
            gone.append(disp)
            continue
        if picked is not None and k not in picked:  # not read: folder names only, as --list does
            (not_picked if has_harness(Path(disp), mem_dirs.get(enc)) else empty).append(disp)
            continue
        shown = print_level("Project", Path(disp), Path(disp) / ".claude", False, mem_dirs.get(enc), args.memories)
        if shown:
            scanned.add(disp)
            print(f"(found via {origin[k]})")
        else:
            empty.append(disp)

    if only:
        return scanned
    print("\n## Not scanned")
    if picked is not None:
        print("- not picked for this run (not read): " + ("; ".join(not_picked) or "-"))
        missing = [p for p in load_selection()["projects"] if norm(p) not in candidates]
        if missing:
            print("- picked, but no longer found: " + "; ".join(missing))
    print("- excluded: " + ("; ".join(excluded) or "-"))
    print("- folder gone: " + ("; ".join(gone) or "-"))
    print("- no harness and no memory: " + ("; ".join(empty) or "-"))
    orphans = []
    for name, d in sorted(mem_dirs.items()):
        if name in used_mem:
            continue
        mem = d / "memory"
        n = len([p for p in mem.glob("*.md") if p.name != "MEMORY.md"]) if mem.is_dir() else 0
        orphans.append(f"{d.name} ({n} memory files)")
    print("- folders under ~/.claude/projects with no known project path: " + ("; ".join(orphans) or "-"))
    if orphans:
        print("  (add the real path to extra_projects in config.json to scan it)")
    return scanned


if __name__ == "__main__":
    sys.exit(main())
