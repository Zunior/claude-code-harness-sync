#!/usr/bin/env python3
"""Checks for the rules in this repository's .claude/CLAUDE.md that a program can test.

Part of the repository's own harness, not of the plugin: hooks/hooks.json never names it, so plugin users never
run it. Standard library only.

By hand, before a commit (exit 1 when something needs a look):
    python .claude/hooks/repo_check.py          # the files changed since the last commit
    python .claude/hooks/repo_check.py --all    # every file, for the checks that read file content

As the Stop hook in .claude/settings.json (--hook stop): at the end of a turn it hands the turn back to Claude
once, with what it found. The same findings are not reported twice (the last ones are remembered in .git/), so
it warns and never blocks: Claude fixes what it found, or says why a finding needs no change.

What it checks, against the files changed since the last commit:
- skills/ or hooks/ changed but docs/CURRENT_SKILL.md did not;
- skill text (skills/**/*.md) that names a private term, the user's name, an absolute path, an email, an IP
  address, a private host or a credential-like value (library.py's own sharing check, with the same config);
- library/ changed: `library.py check` must report 0 problems, and INDEX.md must be what `library.py index`
  writes (never edited by hand);
- personal harness-sync data (state.json, decisions.jsonl, config.json, ...) inside the repository;
- CR line endings, a byte-order mark, or text that isn't UTF-8;
- the version in .claude-plugin/plugin.json changed (the user releases); its name, description or author
  changed (the dev catalog's entry must follow);
- skills/ or library/ changed on a branch other than develop.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = Path(__file__).resolve().parents[2]
LIBRARY_PY = REPO / "skills" / "harness-sync" / "library.py"
DOCS = "docs/CURRENT_SKILL.md"
BEHAVIOUR = ("skills/", "hooks/")
MANIFEST = ".claude-plugin/plugin.json"
PERSONAL_NAMES = {"config.json", "state.json", "decisions.jsonl", "log.md", "library-candidates.md",
                  "library-sync.json"}
PERSONAL_DIRS = {"reports", "library-upstream"}
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".zip", ".gz"}
MAX_TEXT = 2_000_000
STATE_NAME = "harness-repo-check.json"


def git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def names(out: str | None) -> list[str]:
    return [n for n in (out or "").split("\0") if n]


def changed_files() -> list[str]:
    """Files that differ from the last commit (staged or not), plus untracked files git doesn't ignore."""
    return sorted(set(names(git("diff", "--name-only", "-z", "HEAD"))
                      + names(git("ls-files", "--others", "--exclude-standard", "-z"))))


def all_files() -> list[str]:
    return sorted(set(names(git("ls-files", "-z")) + names(git("ls-files", "--others", "--exclude-standard", "-z"))))


def load_library():
    spec = importlib.util.spec_from_file_location("harness_library_for_repo_check", LIBRARY_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def short(items: list[str], limit: int = 6) -> str:
    return ", ".join(items[:limit]) + (f" and {len(items) - limit} more" if len(items) > limit else "")


# ---------- the checks; each returns findings in plain words ----------

def check_docs(changed: list[str]) -> list[str]:
    touched = [f for f in changed if f.startswith(BEHAVIOUR)]
    if touched and DOCS not in changed:
        return [f"Skill files changed ({short(touched)}) but {DOCS} did not. When how a skill behaves changed, "
                f"update it, and the feedback document when what a colleague sees changes; when it didn't, say "
                f"\"no docs change needed\" and why."]
    return []


def check_skill_text(files: list[str]) -> list[str]:
    texts = [f for f in files if f.startswith("skills/") and f.endswith(".md") and (REPO / f).is_file()]
    if not texts:
        return []
    lib = load_library()
    scan = lib.sharing_scanner(lib.load_config())
    problems: list[str] = []
    for f in texts:
        problems += scan(f, (REPO / f).read_text(encoding="utf-8", errors="replace"))
    if not problems:
        return []
    return ["Skill text must stay generic (no client, project or person names, no absolute paths): "
            + "; ".join(problems[:8]) + (f"; and {len(problems) - 8} more" if len(problems) > 8 else "")]


def check_library(changed: list[str]) -> list[str]:
    if not any(f.startswith("library/") for f in changed):
        return []
    out: list[str] = []
    lib_dir = REPO / "library"
    r = subprocess.run([sys.executable, str(LIBRARY_PY), "--library", str(lib_dir), "check"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode != 0:
        lines = [ln for ln in r.stdout.splitlines() if ln.strip() and " problem(s) in " not in ln]
        out.append("library.py check reports problems: " + "; ".join(lines[:8])
                   + (f"; and {len(lines) - 8} more" if len(lines) > 8 else ""))
    with tempfile.TemporaryDirectory(prefix="repo-check-") as tmp:
        copy = Path(tmp) / "library"
        shutil.copytree(lib_dir, copy)
        subprocess.run([sys.executable, str(LIBRARY_PY), "--library", str(copy), "index"], capture_output=True,
                       timeout=120)
        fresh = (copy / "INDEX.md").read_bytes() if (copy / "INDEX.md").is_file() else b""
        current = (lib_dir / "INDEX.md").read_bytes() if (lib_dir / "INDEX.md").is_file() else b""
        if fresh != current:
            out.append("library/INDEX.md is not what `library.py index` writes: run `python "
                       "skills/harness-sync/library.py index` after `check`, and never edit INDEX.md by hand.")
    return out


def check_personal(changed: list[str]) -> list[str]:
    found = [f for f in changed if not f.startswith("tests/")
             and (Path(f).name in PERSONAL_NAMES or PERSONAL_DIRS & set(Path(f).parts[:-1]))]
    if found:
        return [f"Personal harness-sync data in the repository ({short(found)}): it belongs in "
                f"~/.claude/harness-sync/ and never here. Remove it from the repository."]
    return []


def check_encoding(files: list[str]) -> list[str]:
    bad: list[str] = []
    for f in files:
        p = REPO / f
        if Path(f).suffix.lower() in BINARY or not p.is_file() or p.stat().st_size > MAX_TEXT:
            continue
        data = p.read_bytes()
        if b"\0" in data[:8000]:
            continue  # a binary file
        what = []
        if b"\r" in data:
            what.append("CR line endings")
        if data.startswith(b"\xef\xbb\xbf"):
            what.append("a byte-order mark")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            what.append("text that isn't UTF-8")
        if what:
            bad.append(f"{f} ({', '.join(what)})")
    if bad:
        return [f"Files must be UTF-8 with LF line endings: {short(bad)}."]
    return []


def check_manifest(changed: list[str]) -> list[str]:
    if MANIFEST not in changed or not (REPO / MANIFEST).is_file():
        return []
    try:
        now = json.loads((REPO / MANIFEST).read_text(encoding="utf-8"))
        before = json.loads(git("show", f"HEAD:{MANIFEST}") or "{}")
    except ValueError:
        return [f"{MANIFEST} is not valid JSON."]
    out: list[str] = []
    if now.get("version") != before.get("version"):
        out.append(f"The version in {MANIFEST} changed ({before.get('version')} -> {now.get('version')}). Only "
                   f"the user releases: undo it unless they asked for this release.")
    fields = [k for k in ("name", "description", "author") if now.get(k) != before.get(k)]
    if fields:
        out.append(f"The plugin's {', '.join(fields)} changed in {MANIFEST}: change its entry in the dev catalog "
                   f"(marketplace.team-dev) too, and run `claude plugin validate . --strict` in both repositories.")
    return out


def check_branch(changed: list[str]) -> list[str]:
    if not any(f.startswith(("skills/", "library/")) for f in changed):
        return []
    branch = (git("rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    if branch and branch != "develop":
        return [f"Skill or library files changed on branch '{branch}': work on develop."]
    return []


def findings(every_file: bool) -> tuple[list[str], int]:
    changed = changed_files()
    scope = all_files() if every_file else changed
    found = (check_docs(changed) + check_skill_text(scope) + check_library(changed) + check_personal(changed)
             + check_encoding(scope) + check_manifest(changed) + check_branch(changed))
    return found, len(changed)


# ---------- running ----------

def state_file() -> Path | None:
    d = (git("rev-parse", "--absolute-git-dir") or "").strip()
    return Path(d) / STATE_NAME if d else None


def stop_hook() -> int:
    """Hand the turn back to Claude once per new set of findings; never fail the session."""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        data = json.loads(raw) if raw.strip() else {}
    except (ValueError, OSError):
        data = {}
    try:
        found, _ = findings(every_file=False)
        sf = state_file()
        if not found:
            if sf:
                with contextlib.suppress(OSError):
                    sf.unlink()
            return 0
        if data.get("stop_hook_active"):
            return 0  # already continuing because of a Stop hook: never hand the turn back twice in a row
        key = hashlib.sha256("\n".join(found).encode("utf-8")).hexdigest()
        last = {}
        if sf and sf.is_file():
            with contextlib.suppress(ValueError, OSError):
                last = json.loads(sf.read_text(encoding="utf-8"))
        if last.get("findings") == key:
            return 0  # already reported
        if sf:
            with contextlib.suppress(OSError):
                sf.write_text(json.dumps({"findings": key}), encoding="utf-8")
        reason = ("The repository check (.claude/hooks/repo_check.py) found:\n" + "\n".join(f"- {f}" for f in found)
                  + "\nHandle each one, or say why it needs no change. The same findings won't be reported again.")
        print(json.dumps({"decision": "block", "reason": reason}))
    except Exception:  # noqa: BLE001  a check that breaks must never stop the session
        return 0
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Check the rules of .claude/CLAUDE.md that a program can test.")
    ap.add_argument("--all", action="store_true", help="read every file, not only those changed since the last "
                                                       "commit (skill text and encoding checks)")
    ap.add_argument("--hook", choices=["stop"], help="run as the Stop hook (reads the hook input on stdin)")
    args = ap.parse_args()
    if args.hook == "stop":
        return stop_hook()
    if git("rev-parse", "--git-dir") is None:
        print("Not a git repository, or git is missing: nothing checked.")
        return 1
    found, n = findings(every_file=args.all)
    if not found:
        print(f"Repository check: nothing to report ({n} file(s) changed since the last commit).")
        return 0
    print(f"Repository check: {len(found)} finding(s) ({n} file(s) changed since the last commit)")
    for f in found:
        print(f"- {f}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
