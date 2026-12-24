"""Tests for .claude/hooks/repo_check.py, the repository's own check of the rules in .claude/CLAUDE.md.

Each test builds a small copy of the repository in the sandbox (the check script, library.py, a skill, the panel's
hooks file, the docs, a one-entry library and the plugin manifest), commits it on `develop`, plants one change
and runs the check by hand or as the Stop hook.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from support import REPO, Sandbox, SandboxCase

CHECK = REPO / ".claude" / "hooks" / "repo_check.py"
LIBRARY_PY = REPO / "skills" / "scan-and-repair" / "library.py"

ENTRY = """---
id: sample-practice
title: A sample practice
category: hooks
level: project
mechanism: Stop hook
applies-when: the project has a harness
sources:
  - https://code.claude.com/docs/en/hooks
verified-against: 2.1.350
verified-on: 2026-12-18
updated: 2026-12-18
status: current
---

## Practice
Run a check at the end of each turn.

## Why
Drift is caught in the turn that causes it.

## How
A Stop hook that runs the check.
"""

MANIFEST = {"name": "sample", "version": "1.0.0", "description": "A sample plugin.",
            "author": {"name": "Sample Author"}}


def build_repo(box: Sandbox, repo: Path) -> None:
    """The small repository copy, committed on develop."""
    files = {
        "skills/scan-and-repair/SKILL.md": "# A skill\n\nSteps in plain words.\n",
        "skills/scan-and-repair/library-source.json":
            '{"url": "https://dev.azure.com/org/project/_git/repo", "branch": "main"}\n',
        "hooks/hooks.json": '{"modules": ["./panel.tsx"]}\n',
        "docs/CURRENT_SKILL.md": "# Current skill\n",
        "library/sample-practice.md": ENTRY,
        ".claude-plugin/plugin.json": json.dumps(MANIFEST, indent=2) + "\n",
        "README.md": "# Sample\n",
    }
    for rel, text in files.items():
        box.write(repo / rel, text)
    (repo / ".claude" / "hooks").mkdir(parents=True)
    shutil.copy(CHECK, repo / ".claude" / "hooks" / "repo_check.py")
    shutil.copy(LIBRARY_PY, repo / "skills" / "scan-and-repair" / "library.py")
    r = box.run(repo / "skills" / "scan-and-repair" / "library.py", "--library", repo / "library", "index")
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    box.git(repo, "init", "-q")
    box.git(repo, "checkout", "-q", "-b", "develop")
    box.git(repo, "add", "-A")
    box.git(repo, "commit", "-q", "-m", "start")


class RepoCase(SandboxCase):
    """Builds the repository copy once per class; each test works on a fresh copy of it."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.template_box = Sandbox()
        cls.template = cls.template_box.root / "repo"
        build_repo(cls.template_box, cls.template)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.template_box.cleanup()
        super().tearDownClass()

    def setUp(self) -> None:
        super().setUp()
        self.repo = self.sb.root / "repo"
        shutil.copytree(self.template, self.repo)

    # ---------- helpers ----------

    def index(self) -> None:
        r = self.sb.run(self.repo / "skills" / "scan-and-repair" / "library.py", "--library", self.repo / "library",
                        "index")
        self.assertEqual(r.returncode, 0, r.stderr)

    def commit(self, message: str) -> None:
        self.sb.git(self.repo, "add", "-A")
        self.sb.git(self.repo, "commit", "-q", "-m", message)

    def write(self, rel: str, text: str) -> None:
        self.sb.write(self.repo / rel, text)

    def check(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-X", "utf8", str(self.repo / ".claude" / "hooks" / "repo_check.py"),
                               *args], cwd=str(self.repo), env=self.sb.env, input=stdin, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=180)

    def findings(self, *args: str) -> str:
        r = self.check(*args)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return r.stdout


class ByHand(RepoCase):
    def test_clean_tree_reports_nothing(self):
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing to report", r.stdout)

    def test_skill_change_without_docs_is_reported(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/CURRENT_SKILL.md did not", r.stdout)
        self.assertIn("skills/scan-and-repair/SKILL.md", r.stdout)
        self.assertIn("no docs change needed", r.stdout)

    def test_skill_change_with_docs_is_quiet(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.write("docs/CURRENT_SKILL.md", "# Current skill\n\nNew steps described.\n")
        self.assertEqual(self.check().returncode, 0)

    def test_panel_change_counts_as_skill_change(self):
        self.write("hooks/hooks.json", '{"modules": ["./panel2.tsx"]}\n')
        self.assertIn("docs/CURRENT_SKILL.md did not", self.findings())

    def test_new_untracked_skill_file_counts(self):
        self.write("skills/scan-and-repair/extra.py", "print('x')\n")
        self.assertIn("skills/scan-and-repair/extra.py", self.findings())

    def test_skill_text_with_private_term_path_or_email(self):
        self.sb.config(private_terms=["acmecorp"])
        self.write("skills/scan-and-repair/SKILL.md",
                   "# A skill\n\nAsk acmecorp.\nSee C:/Users/someone/notes.txt\nMail a@b.example\n")
        out = self.findings()
        self.assertIn("Skill text must stay generic", out)
        self.assertIn("private term 'acmecorp'", out)
        self.assertIn("absolute path", out)
        self.assertIn("email address", out)

    def test_user_name_from_home_folder_counts_as_private(self):
        # The sandbox home folder is called "tester": library.py treats it as the user's own name.
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nWritten by tester.\n")
        self.assertIn("private term 'tester'", self.findings())

    def test_config_json_may_name_the_private_host(self):
        self.write("skills/scan-and-repair/library-source.json",
                   '{"url": "https://dev.azure.com/org/project/_git/other", "branch": "main"}\n')
        self.assertNotIn("must stay generic", self.findings())

    def test_library_problem_is_reported(self):
        self.write("library/sample-practice.md", ENTRY.replace("title: A sample practice\n", ""))
        self.index()
        out = self.findings()
        self.assertIn("library.py check reports problems", out)
        self.assertIn("missing frontmatter field 'title'", out)

    def test_stale_index_is_reported(self):
        self.write("library/second-practice.md", ENTRY.replace("sample-practice", "second-practice"))
        out = self.findings()
        self.assertIn("INDEX.md is not what `library.py index` writes", out)
        self.assertNotIn("library.py check reports problems", out)

    def test_index_after_change_is_quiet(self):
        self.write("library/second-practice.md", ENTRY.replace("sample-practice", "second-practice"))
        self.index()
        out = self.findings()
        self.assertNotIn("INDEX.md", out)
        self.assertNotIn("library.py check", out)

    def test_hand_edited_index_is_reported(self):
        index = self.repo / "library" / "INDEX.md"
        self.write("library/INDEX.md", index.read_text(encoding="utf-8") + "\nA line added by hand.\n")
        self.assertIn("INDEX.md is not what", self.findings())

    def test_personal_data_is_reported(self):
        self.write("state.json", "{}\n")
        self.write("reports/2026-12-18.md", "# Report\n")
        out = self.findings()
        self.assertIn("Personal harness-sync data", out)
        self.assertIn("state.json", out)
        self.assertIn("reports/2026-12-18.md", out)

    def test_personal_names_under_tests_are_allowed(self):
        self.write("tests/fixtures/config.json", "{}\n")
        self.assertNotIn("Personal harness-sync data", self.findings())

    def test_crlf_bom_and_non_utf8_are_reported(self):
        (self.repo / "docs" / "crlf.md").write_bytes(b"line one\r\nline two\r\n")
        (self.repo / "docs" / "bom.md").write_bytes(b"\xef\xbb\xbfwith a byte-order mark\n")
        (self.repo / "docs" / "latin1.md").write_bytes("caf\u00e9\n".encode("latin-1"))
        out = self.findings()
        self.assertIn("docs/crlf.md (CR line endings)", out)
        self.assertIn("docs/bom.md (a byte-order mark)", out)
        self.assertIn("docs/latin1.md (text that isn't UTF-8)", out)

    def test_binary_files_are_skipped(self):
        (self.repo / "docs" / "picture.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0")
        self.assertNotIn("UTF-8 with LF", self.findings())

    def test_version_change_is_reported(self):
        self.write(".claude-plugin/plugin.json", json.dumps({**MANIFEST, "version": "1.0.1"}, indent=2) + "\n")
        out = self.findings()
        self.assertIn("version in .claude-plugin/plugin.json changed (1.0.0 -> 1.0.1)", out)
        self.assertIn("Only the user releases", out)
        self.assertNotIn("dev catalog", out)

    def test_description_change_asks_for_the_catalog_entry(self):
        self.write(".claude-plugin/plugin.json",
                   json.dumps({**MANIFEST, "description": "Another text."}, indent=2) + "\n")
        out = self.findings()
        self.assertIn("plugin's description changed", out)
        self.assertIn("claude plugin validate . --strict", out)
        self.assertNotIn("Only the user releases", out)

    def test_branch_other_than_develop_is_reported(self):
        self.sb.git(self.repo, "checkout", "-q", "-b", "feature")
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.assertIn("on branch 'feature': work on develop", self.findings())

    def test_docs_only_change_on_another_branch_is_quiet(self):
        self.sb.git(self.repo, "checkout", "-q", "-b", "feature")
        self.write("docs/CURRENT_SKILL.md", "# Current skill\n\nMore.\n")
        self.assertEqual(self.check().returncode, 0)

    def test_all_reads_committed_files_too(self):
        self.sb.config(private_terms=["acmecorp"])
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nAsk acmecorp.\n")
        self.write("docs/CURRENT_SKILL.md", "# Current skill\n\nUpdated.\n")
        self.commit("committed with a private term")
        self.assertEqual(self.check().returncode, 0)
        self.assertIn("private term 'acmecorp'", self.findings("--all"))


class StopHook(RepoCase):
    def hook(self, payload: dict | None = None, raw: str | None = None) -> subprocess.CompletedProcess:
        stdin = raw if raw is not None else json.dumps(payload or {"stop_hook_active": False})
        r = self.check("--hook", "stop", stdin=stdin)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def test_quiet_when_nothing_found(self):
        self.assertEqual(self.hook().stdout.strip(), "")

    def test_hands_back_once_then_stays_quiet(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        first = json.loads(self.hook().stdout)
        self.assertEqual(first["decision"], "block")
        self.assertIn("docs/CURRENT_SKILL.md did not", first["reason"])
        self.assertIn("won't be reported again", first["reason"])
        self.assertEqual(self.hook().stdout.strip(), "")

    def test_never_hands_back_while_stop_hook_active(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.assertEqual(self.hook({"stop_hook_active": True}).stdout.strip(), "")
        # ... and the finding is still reported at the next ordinary end of a turn.
        self.assertEqual(json.loads(self.hook().stdout)["decision"], "block")

    def test_a_new_finding_is_reported(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.hook()
        self.write("state.json", "{}\n")
        reason = json.loads(self.hook().stdout)["reason"]
        self.assertIn("Personal harness-sync data", reason)

    def test_fixed_then_repeated_finding_is_reported_again(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.hook()
        self.commit("skill and docs settled")
        self.assertEqual(self.hook().stdout.strip(), "")
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\nAnd more.\n")
        self.assertEqual(json.loads(self.hook().stdout)["decision"], "block")

    def test_unreadable_input_is_tolerated(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.assertEqual(json.loads(self.hook(raw="not json").stdout)["decision"], "block")

    def test_memory_lives_in_the_git_folder(self):
        self.write("skills/scan-and-repair/SKILL.md", "# A skill\n\nNew steps.\n")
        self.hook()
        self.assertTrue((self.repo / ".git" / "harness-repo-check.json").is_file())
        r = self.sb.git(self.repo, "status", "--porcelain")
        self.assertNotIn("harness-repo-check", r.stdout)


class RepositorySettings(unittest.TestCase):
    """The repository's own .claude/settings.json wires the check, and the plugin never ships it."""

    def test_stop_hook_runs_the_check(self):
        settings = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))
        commands = [h for group in settings["hooks"]["Stop"] for h in group["hooks"]]
        self.assertTrue(any(h.get("command") == "python"
                            and "${CLAUDE_PROJECT_DIR}/.claude/hooks/repo_check.py" in h.get("args", [])
                            and h.get("args", [])[-2:] == ["--hook", "stop"] for h in commands))

    def test_version_edits_ask_first(self):
        settings = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("Edit(/.claude-plugin/plugin.json)", settings["permissions"]["ask"])

    def test_plugin_hooks_do_not_name_the_check(self):
        self.assertNotIn("repo_check", (REPO / "hooks" / "hooks.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
