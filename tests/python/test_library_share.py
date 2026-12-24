"""Tests for skills/scan-and-repair/library.py: sync (the shared library into the local copy) and share (local entries
to the shared library, as a branch and the page that opens its pull request).

The shared repository is a bare git repository inside the sandbox. It is configured under a dev.azure.com address,
which the sandbox's git config sends to that folder, so nothing leaves the machine.

Run from the repository root:

    python -m unittest discover -s tests/python -p "test_library_share.py"
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from support import HARNESS_SYNC, Sandbox
from test_library import LibraryCase

URL = "https://dev.azure.com/example-org/example-project/_git/example-plugin"


class ShareCase(LibraryCase):
    """A shared repository holding the clean library, and a local copy synced from it. Built once per test class
    and copied into each test's sandbox: git is slow to start on Windows."""

    start: Sandbox | None = None
    PARTS = ("shared.git", "maintainer", "library", "tester/.claude/harness-sync")

    @classmethod
    def tearDownClass(cls) -> None:
        if cls.start:
            cls.start.cleanup()
            cls.start = None
        super().tearDownClass()

    def setUp(self) -> None:
        super().setUp()
        self.bare = self.sb.root / "shared.git"
        self.work = self.sb.root / "maintainer"
        self.sb.write(".gitconfig", f'[url "{self.bare.as_uri()}"]\n\tinsteadOf = {URL}\n'
                                    "[core]\n\tautocrlf = false\n")
        if type(self).start is None:
            self.build()
            type(self).start = Sandbox()
            for part in self.PARTS:
                shutil.copytree(self.sb.root / part, self.start.root / part, dirs_exist_ok=True)
        else:
            for part in self.PARTS:
                shutil.copytree(self.start.root / part, self.sb.root / part, dirs_exist_ok=True)

    def build(self) -> None:
        self.sb.git(self.sb.root, "init", "-q", "--template=", "--bare", str(self.bare))
        self.sb.git(self.sb.root, "init", "-q", "--template=", str(self.work))
        self.sb.git(self.work, "remote", "add", "origin", "../shared.git")  # relative: the same in every copy
        self.settings(pull_requests={"branches": "library"})
        local, self.lib = self.lib, self.work / "library"  # the builders write into self.lib
        self.lib.mkdir()
        self.clean_library()
        self.lib = local
        self.publish("first")
        self.assertOk(self.run_lib("sync"))

    def settings(self, **source) -> None:
        self.sb.config(library_source={"url": URL, "branch": "main", "path": "library", **source})

    def publish(self, message: str) -> None:
        """Commit the maintainer's copy to the shared main."""
        self.sb.git(self.work, "add", "-A")
        self.sb.git(self.work, "commit", "-q", "-m", message)
        self.sb.git(self.work, "push", "-q", "origin", "HEAD:refs/heads/main")

    def shared(self, rel: str) -> Path:
        return self.work / "library" / rel

    def edit(self, path: Path, old: str, new: str) -> None:
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_bytes(text.replace(old, new).encode("utf-8"))

    def recheck(self, path: Path) -> None:
        """What a refresh does to a practice that is still right."""
        self.edit(path, "verified-against: 2.1.300", "verified-against: 2.1.350")
        self.edit(path, "verified-on: 2026-11-01", "verified-on: 2026-12-20")

    def text(self, rel: str) -> str:
        return (self.lib / rel).read_text(encoding="utf-8")

    def state(self) -> dict:
        return self.sb.read_json(self.sb.data / "library-sync.json")

    def branches(self) -> list[str]:
        out = self.sb.git(self.bare, "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.split()
        return [b for b in out if b != "main"]

    def assertNothingSent(self, r, *expected: str) -> None:
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Nothing sent", r.stdout)
        for e in expected:
            self.assertIn(e, r.stdout)
        self.assertEqual(self.branches(), [])
        self.assertFalse(self.state().get("sent"))
        self.assertNoLeftovers()

    def assertNoLeftovers(self) -> None:
        self.assertEqual([p.name for p in (self.sb.root / "tmp").glob("library-share-*")], [])
        trees = self.sb.git(self.sb.data / "library-upstream", "worktree", "list").stdout.splitlines()
        self.assertEqual(len(trees), 1, trees)


class SyncTest(ShareCase):

    def test_own_edit_is_kept(self):
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.edit(self.shared("guard-hook.md"), "a repeated mistake", "a costly mistake")
        self.publish("change")
        r = self.run_lib("sync")
        self.assertIn("kept your edits: guard-hook.md", r.stdout)
        self.assertIn("two short lines", self.text("guard-hook.md"))

    def test_a_practice_a_refresh_only_rechecked_still_takes_the_next_change(self):
        self.recheck(self.lib / "guard-hook.md")
        r = self.run_lib("sync")
        self.assertIn("0 updated, 0 kept with local edits", r.stdout)
        self.assertIn("2.1.350", self.text("guard-hook.md"))  # nothing new to take: the re-check stays
        self.edit(self.shared("guard-hook.md"), "a repeated mistake", "a costly mistake")
        self.publish("change")
        r = self.run_lib("sync")
        self.assertIn("updated: guard-hook.md", r.stdout)
        self.assertIn("a costly mistake", self.text("guard-hook.md"))

    def test_the_same_with_a_sync_record_from_an_older_version(self):
        state = self.state()
        del state["content"], state["sent"]
        self.sb.write_json(self.sb.data / "library-sync.json", state)
        self.recheck(self.lib / "guard-hook.md")
        self.assertOk(self.run_lib("sync"))
        self.edit(self.shared("guard-hook.md"), "a repeated mistake", "a costly mistake")
        self.publish("change")
        self.assertIn("updated: guard-hook.md", self.run_lib("sync").stdout)

    def test_an_untouched_practice_takes_a_newer_recheck(self):
        self.recheck(self.shared("guard-hook.md"))
        self.publish("re-checked")
        self.assertIn("updated: guard-hook.md", self.run_lib("sync").stdout)
        self.assertIn("2.1.350", self.text("guard-hook.md"))


class ShareListTest(ShareCase):

    def test_lists_new_and_changed_and_leaves_out_the_rest(self):
        self.practice("fresh-idea")
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.recheck(self.lib / "verify-step.md")
        self.edit(self.shared("shell-traps-note.md"), "a repeated mistake", "a costly mistake")
        self.publish("change")  # the local copy of this one is only older
        r = self.run_lib("share")
        self.assertOk(r)
        self.assertRegex(r.stdout, r"(?m)^2 to offer to the shared library ")
        self.assertRegex(r.stdout, r"(?m)^  fresh-idea \[new\] Fresh idea ")
        self.assertRegex(r.stdout, r"(?m)^  guard-hook \[changed\] Guard hook ")
        self.assertIn("1 more were only re-checked", r.stdout)
        self.assertNotIn("shell-traps-note", r.stdout)
        self.assertEqual(self.branches(), [])

    def test_an_entry_changed_on_both_sides_is_not_offered(self):
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.edit(self.shared("guard-hook.md"), "a repeated mistake", "a costly mistake")
        self.publish("change")
        self.assertRegex(self.run_lib("share").stdout, r"(?m)^  not offered: guard-hook: the shared version changed")
        self.assertNothingSent(self.run_lib("share", "guard-hook"), "would undo that change")

    def test_a_shared_recheck_is_no_change_on_both_sides(self):
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.recheck(self.shared("guard-hook.md"))
        self.publish("re-checked")
        self.assertIn("guard-hook [changed]", self.run_lib("share").stdout)

    def test_off_for_a_working_copy_and_for_a_library_that_takes_no_requests(self):
        self.practice("fresh-idea")
        self.settings()
        cfg = self.sb.read_json(self.sb.data / "config.json")
        r = self.run_lib("share", "fresh-idea")
        self.assertEqual(r.returncode, 1)
        self.assertIn("takes no pull requests from here", r.stdout)
        self.sb.config(**cfg, library_sync=False)
        r = self.run_lib("share", "fresh-idea")
        self.assertEqual(r.returncode, 1)
        self.assertIn("commit there", r.stdout)
        self.assertEqual(self.branches(), [])

    def test_unreachable_shared_library(self):
        self.practice("fresh-idea")
        shutil.move(self.bare, self.sb.root / "gone.git")
        r = self.run_lib("share")
        self.assertEqual(r.returncode, 1)
        self.assertIn("couldn't be read", r.stdout)


class ShareSendTest(ShareCase):

    def test_sends_one_branch_and_gives_the_page_to_open_its_pull_request(self):
        self.practice("fresh-idea")
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.practice("not-ticked")
        r = self.run_lib("share", "fresh-idea", "guard-hook")
        self.assertOk(r)
        (branch,) = self.branches()
        self.assertRegex(branch, r"^library/\d{4}-\d\d-\d\d-fresh-idea-[0-9a-f]{4}$")
        changed = self.sb.git(self.bare, "diff", "--name-only", "main", branch).stdout.split()
        self.assertEqual(changed, ["library/fresh-idea.md", "library/guard-hook.md"])  # and no INDEX.md
        self.assertEqual(self.sb.git(self.bare, "rev-parse", "main").stdout,
                         self.sb.git(self.bare, "rev-parse", f"{branch}~1").stdout)
        self.assertEqual(self.sb.git(self.bare, "show", f"{branch}:library/fresh-idea.md").stdout,
                         self.text("fresh-idea.md"))

        page = f"{URL}/pullrequestcreate?sourceRef={branch.replace('/', '%2F')}&targetRef=main"
        self.assertIn(f"press Create: {page}\n", r.stdout)
        self.assertEqual(self.state()["sent"]["fresh-idea.md"]["link"], page)
        # the page takes the pull request's title and text from the commit
        message = self.sb.git(self.bare, "log", "-1", "--format=%B", branch).stdout
        self.assertEqual(message.splitlines()[0], "Library: 2 entries (1 new, 1 changed)")
        self.assertIn("- New: Fresh idea (`library/fresh-idea.md`)", message)
        self.assertNotIn(str(self.sb.root), message)
        self.assertNoLeftovers()

        r = self.run_lib("share")
        self.assertRegex(r.stdout, r"(?m)^1 to offer ")
        self.assertIn("not-ticked [new]", r.stdout)
        self.assertRegex(r.stdout, r"already sent on \S+: fresh-idea \(its pull request, if not opened yet: \S+/pullrequestcreate\?")
        self.assertEqual(self.run_lib("share", "fresh-idea").returncode, 1)
        self.assertEqual(len(self.branches()), 1)

    def test_private_text_is_never_pushed(self):
        self.sb.config(**self.sb.read_json(self.sb.data / "config.json"), private_terms=["Acme"])
        self.practice("fresh-idea", applies_when="the project is for Acme")
        self.assertNothingSent(self.run_lib("share", "fresh-idea"), "fresh-idea.md:", "private term 'Acme'")

    def test_a_requirement_only_the_local_copy_has_goes_along_or_nothing_goes(self):
        self.practice("fresh-base")
        self.practice("fresh-idea", requires=["fresh-base"])
        self.assertNothingSent(self.run_lib("share", "fresh-idea"), "fresh-base")
        self.assertOk(self.run_lib("share", "fresh-idea", "fresh-base"))
        self.assertEqual(len(self.branches()), 1)

    def test_a_problem_the_shared_library_already_has_does_not_block(self):
        self.edit(self.shared("shell-traps-note.md"), "a repeated mistake", "a repeated Acme mistake")
        self.publish("change")
        self.sb.config(**self.sb.read_json(self.sb.data / "config.json"), private_terms=["Acme"])
        self.practice("fresh-idea")
        self.assertOk(self.run_lib("share", "fresh-idea"))

    def test_unknown_id_sends_nothing(self):
        self.practice("fresh-idea")
        self.assertNothingSent(self.run_lib("share", "fresh-idea", "no-such-entry"), "no-such-entry: not in the list")

    def test_a_refused_push_sends_nothing(self):
        hook = self.sb.write(self.bare / "hooks" / "pre-receive", "#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.practice("fresh-idea")
        self.assertNothingSent(self.run_lib("share", "fresh-idea"), "git: ")

    def test_after_approval_the_sender_takes_the_shared_version(self):
        self.practice("fresh-idea")
        self.practice("second-idea")
        self.assertOk(self.run_lib("share", "fresh-idea", "second-idea"))
        for rel in ("fresh-idea.md", "second-idea.md"):
            self.shared(rel).write_bytes((self.lib / rel).read_bytes())
        self.edit(self.shared("second-idea.md"), "a repeated mistake", "a costly mistake")  # the maintainer's wording
        self.publish("approved")
        r = self.run_lib("sync")
        self.assertIn("1 updated, 0 kept with local edits, 0 only in the local copy", r.stdout)
        self.assertIn("a costly mistake", self.text("second-idea.md"))
        self.assertEqual(self.state()["sent"], {})
        self.assertRegex(self.run_lib("share").stdout, r"(?m)^0 to offer ")

    def test_a_waiting_entry_stays_as_it_is(self):
        self.edit(self.lib / "guard-hook.md", "Keep one short line", "Keep two short lines")
        self.assertOk(self.run_lib("share", "guard-hook"))
        self.assertIn("1 kept with local edits", self.run_lib("sync").stdout)
        self.assertIn("two short lines", self.text("guard-hook.md"))


class PluginSourceTest(LibraryCase):

    def test_the_plugins_own_source_names_the_branch_folder(self):
        src = json.loads((HARNESS_SYNC / "library-source.json").read_text(encoding="utf-8"))
        if "pull_requests" in src:  # a copy of the plugin can leave it out: no pull requests then
            self.assertTrue(src["pull_requests"]["branches"])


if __name__ == "__main__":
    unittest.main()
