"""Shared sandbox for the script tests.

Every test runs the scripts against a temporary home folder, never the real one: CLAUDE_CONFIG_DIR, the home
folder, Claude Desktop's folders, the managed-settings folder and git's global config all point into it, and
network access is cut (a dead proxy, git limited to local repositories). Each test class also checks, when it ends,
that nothing in the real ~/.claude/harness-sync/ changed: only file names, sizes and times are compared there.

The sandbox lives in the temp folder, which on Windows is inside AppData: inventory.py's default exclude
`*/appdata/*` would hide every project there, so tests that list or scan projects write `exclude` in config.json.

Run every test from the repository root:

    python -m unittest discover -s tests/python

Standard library only, Python 3.10 or newer.
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
HARNESS_SYNC = REPO / "skills" / "scan-and-repair"
COMPANY_PLUGINS = REPO / "skills" / "show-company-plugins"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The real data folder, found before any test changes the environment.
_REAL_CONFIG = Path(os.environ["CLAUDE_CONFIG_DIR"]) if os.environ.get("CLAUDE_CONFIG_DIR") else \
    Path.home() / ".claude"
REAL_DATA = _REAL_CONFIG / "harness-sync"
DEAD_PROXY = "http://127.0.0.1:9"


def fingerprint(folder: Path) -> dict[str, tuple[int, int]]:
    """Name -> (size, modification time) of every file under folder. No content is read."""
    out: dict[str, tuple[int, int]] = {}
    if folder.is_dir():
        for root, _dirs, files in os.walk(folder):
            for name in files:
                p = Path(root) / name
                with contextlib.suppress(OSError):
                    st = p.stat()
                    out[str(p.relative_to(folder))] = (st.st_size, st.st_mtime_ns)
    return out


_BASELINE = fingerprint(REAL_DATA)


def real_data_changes() -> list[str]:
    now = fingerprint(REAL_DATA)
    return sorted({k for k in _BASELINE.keys() | now.keys() if _BASELINE.get(k) != now.get(k)})


def _force_remove(func, path, _exc) -> None:
    with contextlib.suppress(OSError):
        os.chmod(path, stat.S_IWRITE)
        func(path)


def rmtree(p: Path) -> None:
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=_force_remove)
    else:
        shutil.rmtree(p, onerror=_force_remove)


def _set(env: dict[str, str], key: str, value: str) -> None:
    """Set key, dropping other spellings of it first: Windows environment names ignore case."""
    for k in [k for k in env if k.upper() == key.upper()]:
        del env[k]
    env[key] = value


class Sandbox:
    """A temporary home folder for one test.

    `user` names the home folder; library.py treats the parts of that name as the user's own name.
    """

    def __init__(self, user: str = "tester") -> None:
        # resolve(): the temp folder can come as a Windows short name (8.3), which scripts compare with long ones.
        self.root = Path(tempfile.mkdtemp(prefix="harness-tests-")).resolve()
        self.home = self.root / user
        self.claude = self.home / ".claude"
        self.data = self.claude / "harness-sync"
        self.projects = self.root / "projects"
        for d in (self.data, self.projects, self.home / "AppData" / "Roaming", self.home / "AppData" / "Local",
                  self.home / ".config", self.root / "ProgramFiles", self.root / "tmp"):
            d.mkdir(parents=True, exist_ok=True)
        (self.home / ".gitconfig").write_text("", encoding="utf-8")
        self.env = self._env()

    def _env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("CLAUDE", "PYTHON", "GIT_", "NO_PROXY"))}
        for key, value in {
            "CLAUDE_CONFIG_DIR": str(self.claude),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "APPDATA": str(self.home / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(self.home / "AppData" / "Local"),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "ProgramFiles": str(self.root / "ProgramFiles"),
            "TEMP": str(self.root / "tmp"),
            "TMP": str(self.root / "tmp"),
            "TMPDIR": str(self.root / "tmp"),
            "GIT_CONFIG_GLOBAL": str(self.home / ".gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GCM_INTERACTIVE": "never",
            "GIT_ALLOW_PROTOCOL": "file",
            "HTTP_PROXY": DEAD_PROXY,
            "HTTPS_PROXY": DEAD_PROXY,
            "ALL_PROXY": DEAD_PROXY,
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }.items():
            _set(env, key, value)
        return env

    def cleanup(self) -> None:
        rmtree(self.root)

    # ---------- files ----------

    def path(self, p: str | Path) -> Path:
        """An absolute path as is; a relative one under the home folder."""
        p = Path(p)
        return p if p.is_absolute() else self.home / p

    def write(self, p: str | Path, text: str) -> Path:
        """Write text as UTF-8 with LF line endings, creating folders."""
        target = self.path(p)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
        return target

    def write_json(self, p: str | Path, data) -> Path:
        return self.write(p, json.dumps(data, indent=2) + "\n")

    def read_json(self, p: str | Path):
        return json.loads(self.path(p).read_text(encoding="utf-8"))

    @property
    def claude_json(self) -> Path:
        """~/.claude.json: inside CLAUDE_CONFIG_DIR when that is set, as it is here."""
        return self.claude / ".claude.json"

    def config(self, **values) -> Path:
        """Write ~/.claude/harness-sync/config.json."""
        return self.write_json(self.data / "config.json", values)

    def project(self, name: str, files: dict[str, str] | None = None, register: bool = True) -> Path:
        """A project folder under the sandbox with the given files (relative path -> text). `register` adds it to
        ~/.claude.json's projects, the way Claude Code lists the folders it was opened in."""
        root = self.projects / name
        root.mkdir(parents=True, exist_ok=True)
        for rel, text in (files or {}).items():
            self.write(root / rel, text)
        if register:
            data = self.read_json(self.claude_json) if self.claude_json.is_file() else {}
            data.setdefault("projects", {})[root.as_posix()] = {}
            self.write_json(self.claude_json, data)
        return root

    # ---------- running ----------

    def run(self, script: Path, *args, cwd: Path | None = None, extra_env: dict[str, str] | None = None,
            timeout: int = 180) -> subprocess.CompletedProcess:
        """Run a script with the sandbox environment; text output, UTF-8."""
        env = dict(self.env)
        for k, v in (extra_env or {}).items():
            _set(env, k, v)
        return subprocess.run([sys.executable, "-X", "utf8", str(script), *map(str, args)],
                              cwd=str(cwd or self.home), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)

    def git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        """git in the sandbox, with a fixed author; raises on failure."""
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false", *args],
                              cwd=str(cwd), env=self.env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=True, timeout=120)

    def path_without(self, program: str) -> str:
        """PATH without the folders that hold `program`, for tests of what a script does when it is missing."""
        dirs = self.env.get("PATH", "").split(os.pathsep)
        return os.pathsep.join(d for d in dirs if d and not shutil.which(program, path=d))

    @contextlib.contextmanager
    def import_script(self, script: Path):
        """Import a script as a module with the sandbox environment, for tests of its functions. Modules it
        imports from its own folder are dropped again afterwards, so the next import reads a fresh environment."""
        before = set(sys.modules)
        name = f"_under_test_{script.stem}_{uuid.uuid4().hex[:8]}"
        with mock.patch.dict(os.environ, self.env, clear=True), \
                mock.patch.object(sys, "path", [str(script.parent), *sys.path]), \
                mock.patch.object(sys, "dont_write_bytecode", True):
            spec = importlib.util.spec_from_file_location(name, script)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            try:
                spec.loader.exec_module(module)
                yield module
            finally:
                for added in set(sys.modules) - before:
                    sys.modules.pop(added, None)


class SandboxCase(unittest.TestCase):
    """Base class: a fresh sandbox per test (`self.sb`), and a check after each test class that the real
    ~/.claude/harness-sync/ was left as it was."""

    def setUp(self) -> None:
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def fake_program(self, folder: Path, name: str) -> Path:
        """An empty file that a PATH lookup takes for the program `name`. Nothing runs it."""
        p = self.sb.write(folder / (name + (".exe" if os.name == "nt" else "")), "")
        p.chmod(0o755)
        return p

    @classmethod
    def tearDownClass(cls) -> None:
        changed = real_data_changes()
        if changed:
            raise AssertionError("the real ~/.claude/harness-sync/ changed while the tests ran: "
                                 + ", ".join(changed[:10]) + ("" if len(changed) <= 10 else " ..."))
