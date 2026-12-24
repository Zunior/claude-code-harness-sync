#!/usr/bin/env python3
"""Instructions and the checks behind them, for an advanced scan-and-repair run (read-only; never prints a value).

A harness steers Claude with instructions before it acts (CLAUDE.md, rules files) and catches its mistakes with
checks after it acts (hooks, permission rules, a reviewer subagent). For the user level and each picked project
this lists both sides, so that Claude can pair them (SKILL.md, step 5, "Instructions and checks"):

- checks: hooks of every event and type (managed, user, project and local settings, and the hooks of the plugins
  that are on for the place), each with what its event lets it do, whether a program or a model decides, and why
  it may not run; permission deny and ask rules; the sandbox; subagents whose name or description says they
  review or verify;
- the instruction files: CLAUDE.md files (with the files they import with @) and rules files, for Claude to read in
  full;
- the lines in them a program might check, found by keywords, with file:line and the kinds of check they suggest.
  They are a starting point only: keywords miss rules and find lines no program can check, so Claude decides;
- feedback memories, where a correction that keeps coming back shows.

It reads harness files only, never project code, and prints short masked text: names, never values. A project
also has the user level's checks.

Usage:
  python checks.py --selected        # the user level and the projects picked with inventory.py --select
  python checks.py --project PATH    # the user level and one project
  python checks.py                   # the user level and every project inventory.py finds
  python checks.py --json            # the same lists as JSON
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventory as inv  # noqa: E402  (project discovery, frontmatter, hook entries, masking)
import security as sec  # noqa: E402  (settings files, plugin hooks, matchers, redaction)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# What a hook's event lets it do (https://code.claude.com/docs/en/hooks, read at 2.1.346). Every other event only
# runs for its side effects or adds context: listed, and marked as not a check.
BLOCKS = {"PreToolUse": "can block the tool call", "PermissionRequest": "can deny the permission",
          "UserPromptSubmit": "can block the prompt", "UserPromptExpansion": "can block the expansion",
          "PreSkillShellCommand": "can block the command", "PostToolBatch": "can stop before the next model call",
          "TaskCreated": "can undo the task's creation"}
SENDS_BACK = {"Stop": "can send the turn back", "SubagentStop": "can send the subagent back",
              "TaskCompleted": "can keep the task open", "TeammateIdle": "can keep the teammate working"}
REPORTS = {"PostToolUse": "tells Claude after the tool ran",
           "PostToolUseFailure": "tells Claude after the tool failed"}
MODEL_TYPES = {"prompt", "agent"}
BASH_ONLY = "Bash only: on Windows Claude also runs commands through PowerShell"
REVIEWER = re.compile(r"(?i)review|verif|check|audit|inspect|critic|evaluat|validat|judge")

# Kinds of instruction a program might check, and the words that suggest each. A starting point for Claude, who
# reads the files in full: words that find every such rule find nearly every line (tried 2026-12-22).
KINDS = [
    ("commit or push", r"\b(?:commit(?:s|ted|ting)?|push(?:es|ed|ing)?|merge|rebase|amend|force[- ]push)\b|"
                       r"--no-verify"),
    ("command", r"\brm\s+-\w*r|\breset\s+--hard\b|\bgit\s+(?:clean|checkout|restore|stash|branch\s+-D)\b|\bsudo\b|"
                r"\b(?:deploy|publish)\b|\b(?:npm|pip|pnpm|yarn|uv)\s+(?:install|add)\b|\bdrop\s+table\b"),
    ("file or path", r"\.env\b|\bsecrets?\b|\bcredentials?\b|\.pem\b|\bgenerated\b|\block ?files?\b|\bmigrations?\b|"
                     r"\b(?:do not|don'?t|never)\s+(?:edit|touch|modify|open|read|change)\b"),
    ("file format", r"\b(?:CRLF|LF|line[- ]endings?|newlines?|UTF-?8|encoding|BOM|tabs|indent(?:ation)?|"
                    r"trailing whitespace|formatter|formatting|prettier|black|ruff|eslint|lint(?:er|ing)?|"
                    r"line length|\d+\s+(?:characters|chars|columns))\b"),
    ("before the turn ends", r"\brun(?:ning)?\s+(?:the\s+|all\s+)?(?:tests?|test suite|build|linter|type ?checks?|"
                             r"checks?)\b|\b(?:tests?|build|type ?check|lint)\s+(?:must|should)\s+pass\b|"
                             r"\bbefore\s+(?:saying|claiming|reporting|you say|declaring|marking|finishing|"
                             r"committing)\b"),
    ("companion change", r"\balso update\b|\bin (?:step|sync)\b|\btogether with\b|"
                         r"\b(?:whenever|when)\s+(?:you\s+)?(?:change|add|edit|rename|remove)\w*\b"),
]
KIND_RES = [(k, re.compile(rx, re.I)) for k, rx in KINDS]
IMPORT = re.compile(r"(?<![\w`@])@((?:~/|\.{1,2}/)?[\w.\-/]+\.md)\b")
IMPORT_DEPTH = 4


# ---------- instructions ----------

def instruction_files(root: Path | None) -> list[Path]:
    """The instruction files Claude Code loads for a place, before imports: CLAUDE.md files and rules files."""
    if root is None:
        files = [inv.CONFIG_DIR / "CLAUDE.md"]
        rules = inv.CONFIG_DIR / "rules"
    else:
        files = [root / "CLAUDE.md", root / "CLAUDE.local.md", root / ".claude" / "CLAUDE.md"]
        files += [p for p in inv.nested_instruction_files(root) if p.name in ("CLAUDE.md", "CLAUDE.local.md")]
        rules = root / ".claude" / "rules"
    if rules.is_dir():
        files += sorted(rules.rglob("*.md"))
    return [p for p in files if p.is_file()]


def text_lines(path: Path) -> list[tuple[int, str]]:
    """(line number, text) of the lines that hold prose: not frontmatter, code blocks, headings, comments or table
    rulers. A blank line comes back as (n, "") so that paragraphs stay apart."""
    out, fence, comment = [], None, False
    lines = inv.read_text(path).replace("\r\n", "\n").split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        start = end + 1 if end is not None else 0
    for n, line in enumerate(lines[start:], start + 1):
        s = line.strip()
        if fence:
            if s.startswith(fence):
                fence = None
            continue
        if s.startswith(("```", "~~~")):
            fence = s[:3]
            continue
        if comment:
            comment = "-->" not in s
            continue
        if s.startswith("<!--"):
            comment = "-->" not in s
            continue
        if not s:
            out.append((n, ""))
            continue
        if s.startswith("#") or re.fullmatch(r"[|:\-\s]+", s):
            continue
        out.append((n, line))
    return out


def prose_blocks(path: Path) -> list[tuple[int, str]]:
    """(first line, text) of each paragraph, list item and table row, its wrapped lines joined into one."""
    blocks: list[list] = []
    open_block = False
    for n, line in text_lines(path):
        s = line.strip()
        if not s:
            open_block = False
            continue
        starts = s.startswith("|") or re.match(r"(?:[-*+]|\d+[.)])\s", s)
        if open_block and not starts and not blocks[-1][1].lstrip().startswith("|"):
            blocks[-1][1] += " " + s
        else:
            blocks.append([n, s])
        open_block = True
    return [(n, text) for n, text in blocks]


def imports(path: Path, root: Path | None) -> list[Path]:
    """Files a CLAUDE.md or rules file imports with @path (Markdown only), as Claude Code loads them."""
    found = []
    for _n, line in prose_blocks(path):
        for ref in IMPORT.findall(re.sub(r"`[^`]*`", "", line)):
            p = inv.HOME / ref[2:] if ref.startswith("~/") else path.parent / ref
            if p.is_file():
                found.append(p.resolve())
    return found


def all_instruction_files(root: Path | None) -> list[tuple[Path, Path | None]]:
    """(file, the file that imports it or None), imports followed up to IMPORT_DEPTH hops, each file once."""
    out: list[tuple[Path, Path | None]] = []
    seen: set[str] = set()
    level = [(p, None) for p in instruction_files(root)]
    for _ in range(IMPORT_DEPTH + 1):
        nxt = []
        for p, via in level:
            key = inv.norm(p)
            if key in seen:
                continue
            seen.add(key)
            out.append((p, via))
            nxt += [(q, p) for q in imports(p, root)]
        level = nxt
    return out


def instruction_lines(files: list[tuple[Path, Path | None]]) -> list[dict]:
    out = []
    for path, via in files:
        for n, block in prose_blocks(path):
            kinds = [k for k, rx in KIND_RES if rx.search(block)]
            if not kinds:
                continue
            text = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", block)
            item = {"file": inv.tilde(path), "line": n, "kinds": kinds, "text": inv.shorten(sec.redact(text), 240)}
            if via is not None:
                item["imported_by"] = inv.tilde(via)
            out.append(item)
    return out


def file_entries(files: list[tuple[Path, Path | None]]) -> list[dict]:
    out = []
    for path, via in files:
        item = {"file": inv.tilde(path), "lines": len(inv.read_text(path).splitlines())}
        if via is not None:
            item["imported_by"] = inv.tilde(via)
        out.append(item)
    return out


def feedback_memories(mem: Path | None) -> list[dict]:
    if mem is None or not mem.is_dir():
        return []
    out = []
    for p in sorted(x for x in mem.glob("*.md") if x.name != "MEMORY.md"):
        fm = inv.frontmatter(p)
        if (fm.get("type") or fm.get("metadata.type") or "").lower() != "feedback":
            continue
        out.append({"file": inv.tilde(p), "name": inv.shorten(sec.redact(fm.get("name") or p.stem), 80),
                    "description": inv.shorten(sec.redact(fm.get("description", "")), 160)})
    return out


# ---------- checks ----------

def settings_files(root: Path | None) -> list[tuple[Path, str]]:
    if root is None:
        return [(p, "managed") for p in sec.managed_files()] + [(inv.CONFIG_DIR / "settings.json", "user")]
    return [(root / ".claude" / "settings.json", "project"), (root / ".claude" / "settings.local.json", "local")]


def sharing(rep: sec.Report, path: Path, scope: str) -> str:
    """'managed', 'plugin', 'personal' (user or local settings), or for project settings what git says: 'pushed'
    (tracked in a repository with a remote), 'committed' or 'local' (not tracked)."""
    if scope in ("managed", "plugin"):
        return scope
    if scope == "project":
        return rep.sharing(path)
    return "personal"


def hook_checks(d: dict, path: Path, scope: str, where: str, share: str, root: Path | None,
                plugin_root: Path | None = None) -> list[dict]:
    out = []
    for event, matcher, what, at in inv.hook_entries(d):
        h = d["hooks"][event][at[0]]["hooks"][at[2]]
        htype = str(h.get("type") or "command")
        if htype == "command":
            runs, script = sec.hook_script(what, root, plugin_root)
        else:  # a prompt, an address or an MCP tool: no script to look for
            runs, script = inv.shorten(sec.redact(what), 80), None
        acts = BLOCKS.get(event) or SENDS_BACK.get(event) or REPORTS.get(event) or f"runs at {event}: not a check"
        why_not = []
        if event in BLOCKS and htype not in MODEL_TYPES and h.get("onFailure") != "block":
            why_not.append("fails open: a crash or a timeout lets the action through")
        if script is not None and not script.is_file():
            why_not.append("its script is missing")
        gap = sec.program_gap(h, root, plugin_root)
        if gap:
            why_not.append(gap)
        if os.name == "nt" and (event in BLOCKS or event in REPORTS) and sec.matcher_covers(matcher, "Bash") \
                and not sec.matcher_covers(matcher, "PowerShell"):
            why_not.append(BASH_ONLY)
        out.append({"kind": "hook", "event": event, "matcher": inv.shorten(matcher, 60), "type": htype,
                    "runs": runs, "acts": acts, "decided_by": "Claude" if htype in MODEL_TYPES else "a program",
                    "may_not_run": why_not, "where": where, "sharing": share, "file": inv.tilde(path),
                    "line": sec.json_line(path, "hooks", event, *at)})
    return out


def rule_checks(d: dict, path: Path, where: str, share: str) -> list[dict]:
    out = []
    perms = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
    for key in ("deny", "ask"):
        rules = perms.get(key) if isinstance(perms.get(key), list) else []
        for i, rule in enumerate(rules):
            if isinstance(rule, str) and rule.strip():
                out.append({"kind": "rule", "list": key, "rule": inv.shorten(sec.redact(rule.strip()), 80),
                            "acts": "blocks" if key == "deny" else "asks the user first",
                            "decided_by": "a program", "may_not_run": [], "where": where, "sharing": share,
                            "file": inv.tilde(path), "line": sec.json_line(path, "permissions", key, i)})
    sb = d.get("sandbox") if isinstance(d.get("sandbox"), dict) else {}
    if sb.get("enabled") is True:
        out.append({"kind": "sandbox", "acts": "limits the files and network that shell commands reach",
                    "decided_by": "a program", "may_not_run": ["needs WSL2 on Windows"] if os.name == "nt" else [],
                    "where": where, "sharing": share, "file": inv.tilde(path), "line": sec.json_line(path, "sandbox")})
    return out


def agent_checks(base: Path) -> list[dict]:
    out = []
    folder = base / "agents"
    for p in sorted(folder.rglob("*.md")) if folder.is_dir() else []:
        fm = inv.frontmatter(p)
        name, desc = fm.get("name") or p.stem, fm.get("description", "")
        if REVIEWER.search(f"{name} {desc}"):
            out.append({"kind": "agent", "name": inv.shorten(sec.redact(name), 60),
                        "description": inv.shorten(sec.redact(desc), 140), "acts": "reviews when Claude asks it to",
                        "decided_by": "Claude", "may_not_run": [], "file": inv.tilde(p), "line": None})
    return out


def place_checks(rep: sec.Report, root: Path | None, user_settings: dict) -> tuple[list[dict], bool, list[str]]:
    """Checks of one place; whether a settings file there switches every hook off; settings files that couldn't
    be read."""
    checks: list[dict] = []
    hooks_off = False
    unreadable = []
    loaded = [user_settings] if root is not None else []
    for path, scope in settings_files(root):
        if not path.is_file():
            continue
        raw = inv.load_json(path)
        if isinstance(raw, dict) and "__error__" in raw:
            unreadable.append(inv.tilde(path))
        d = sec.load_settings(path)
        loaded.append(d)
        hooks_off = hooks_off or (scope != "managed" and d.get("disableAllHooks") is True)
        where, share = sec.SCOPE_TEXT.get(scope, scope), sharing(rep, path, scope)
        checks += hook_checks(d, path, scope, where, share, root) + rule_checks(d, path, where, share)
    for pid, _scope, hooks, folder in sec.plugin_hook_files(root):
        on = True
        for d in loaded:  # later files win: user, then project, then local
            ep = d.get("enabledPlugins")
            if isinstance(ep, dict) and pid in ep:
                on = bool(ep[pid])
        if on:
            checks += hook_checks(sec.load_settings(hooks), hooks, "plugin", f"plugin {pid.split('@')[0]}", "plugin",
                                  root, folder)
    # A Bash-only hook is no gap when the same script also runs for PowerShell at the same event.
    for c in checks:
        if c["kind"] == "hook" and BASH_ONLY in c["may_not_run"] and any(
                o is not c and o["kind"] == "hook" and o["event"] == c["event"] and o["runs"] == c["runs"]
                and sec.matcher_covers(o["matcher"], "PowerShell") for o in checks):
            c["may_not_run"].remove(BASH_ONLY)
    checks += agent_checks(inv.CONFIG_DIR if root is None else root / ".claude")
    return checks, hooks_off, unreadable


# ---------- output ----------

def describe(c: dict) -> str:
    if c["kind"] == "hook":
        head = f"hook {c['event']}[{c['matcher']}] {c['runs']}" + (f" ({c['type']})" if c["type"] != "command" else "")
    elif c["kind"] == "rule":
        head = f"{c['list']} rule {c['rule']}"
    elif c["kind"] == "sandbox":
        head = "sandbox"
    else:
        head = f"agent {c['name']}: {c['description']}"
    at = c["file"] + (f":{c['line']}" if c.get("line") else "")
    where = f"{c['where']}, {c['sharing']}, {at}" if c.get("where") else at
    tail = f"; may not run: {'; '.join(c['may_not_run'])}" if c["may_not_run"] else ""
    return f"- {head} ({where}): {c['decided_by']}; {c['acts']}{tail}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="list only this project (plus the user level)")
    ap.add_argument("--selected", action="store_true", help="list only the projects picked with inventory.py "
                                                            "--select (plus the user level)")
    ap.add_argument("--json", action="store_true", help="print the lists as JSON")
    args = ap.parse_args()
    if args.selected and args.project:
        ap.error("--selected and --project don't go together")
    if args.selected and not inv.load_selection():
        print(inv.no_pick_error())
        return 2

    rep = sec.Report()
    user_settings = sec.load_settings(inv.CONFIG_DIR / "settings.json")
    projects, mem = sec.project_paths(args.project, inv.picked_keys() if args.selected else None)
    places = []
    for root in [None, *projects]:
        checks, hooks_off, unreadable = place_checks(rep, root, user_settings)
        files = all_instruction_files(root)
        places.append({
            "place": "user" if root is None else inv.show(root),
            "label": "User level" if root is None else f"Project: {root.name}",
            "pushed": False if root is None else sec.repo_pushed(root),
            "hooks_off": hooks_off,
            "unreadable": unreadable,
            "checks": checks,
            "instruction_files": file_entries(files),
            "instructions": instruction_lines(files),
            "feedback": [] if root is None else feedback_memories(mem.get(inv.encode_project(str(root)))),
        })

    if args.json:
        print(json.dumps({"projects": len(projects), "places": places}, indent=2, ensure_ascii=False))
        return 0
    print(f"# Instructions and checks ({datetime.now():%Y-%m-%d %H:%M})")
    print(f"Places: the user level and {len(projects)} project(s). A project also has the user level's checks. "
          "Text is shortened and masked; values are never shown.")
    for p in places:
        flags = (" (pushed to a remote)" if p["pushed"] else "") + \
                (" (every hook here is switched off: disableAllHooks)" if p["hooks_off"] else "")
        print(f"\n## {p['label'] if p['place'] == 'user' else 'Project: ' + p['place']}{flags}")
        for f in p["unreadable"]:
            print(f"Not valid JSON, so not read: {f}")
        print("Checks:" if p["checks"] else "Checks: none")
        for c in p["checks"]:
            print(describe(c))
        print("Instruction files, to read in full: " + (", ".join(
            f"{f['file']} ({f['lines']} line{'' if f['lines'] == 1 else 's'}"
            + (f", imported by {f['imported_by']}" if f.get("imported_by") else "") + ")"
            for f in p["instruction_files"]) or "none"))
        print("Lines in them a program might check (keywords only, which miss some; Claude decides):"
              if p["instructions"] else "Lines in them a program might check: none found by keywords")
        for i in p["instructions"]:
            via = f" (imported by {i['imported_by']})" if i.get("imported_by") else ""
            print(f"- {i['file']}:{i['line']}{via} [{', '.join(i['kinds'])}] {i['text']}")
        if p["place"] != "user":
            print("Feedback memories:" if p["feedback"] else "Feedback memories: none")
            for m in p["feedback"]:
                print(f"- {m['file']}: {m['name']}: {m['description']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
