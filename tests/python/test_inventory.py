"""Tests for skills/scan-and-repair/inventory.py, run as a script in the sandbox (support.py).

The sandbox's temporary folder can sit under AppData (it does on Windows), which the inventory's default `exclude`
patterns skip, so every test writes a config.json with an `exclude` of its own. git is left off PATH: no test here
checks the git details, and the inventory runs git once or more per level it scans, which made the file slow.

    python -m unittest discover -s tests/python -p "test_inventory.py"
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unittest
from pathlib import Path

from support import HARNESS_SYNC, SandboxCase, rmtree

INVENTORY = HARNESS_SYNC / "inventory.py"
EXCLUDE = "*/excluded-*"
PLANTED = "PLANTED-SECRET-VALUE"


def shown(p: str | Path) -> str:
    """A path the way the inventory prints it: absolute, forward slashes, upper-case drive letter."""
    s = os.path.abspath(str(p)).replace("\\", "/")
    return s[0].upper() + s[1:] if len(s) > 1 and s[1] == ":" else s


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def section(out: str, start: str) -> str:
    """The part of the output from the line starting with `start` to the next "## " heading."""
    i = out.find("\n" + start)
    if i == -1:
        raise AssertionError(f"no section {start!r} in:\n{out}")
    end = out.find("\n## ", i + 1)
    return out[i + 1:] if end == -1 else out[i + 1:end]


def mark(text: str, rel: str) -> str:
    """NEW, CHANGED or '' on the line of file `rel` in one section of the inventory."""
    for line in text.splitlines():
        if line.startswith(f"- {rel}: "):
            m = re.search(r"\d{4}-\d\d-\d\d( NEW| CHANGED)?", line)
            return (m.group(1) or "").strip() if m else ""
    raise AssertionError(f"no line for {rel!r} in:\n{text}")


def desktop_config(home: Path) -> Path:
    """Where the inventory looks for Claude Desktop's config under a home folder."""
    if sys.platform == "win32":
        return home / "AppData" / "Roaming" / "Claude" / "claude_desktop_config.json"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    return home / ".config" / "Claude" / "claude_desktop_config.json"


class InventoryCase(SandboxCase):
    def setUp(self) -> None:
        super().setUp()
        self.sb.config(exclude=[EXCLUDE])
        self.state_file = self.sb.data / "state.json"
        self.path_without_git = self.sb.path_without("git")

    def inv(self, *args, code: int = 0) -> str:
        """Run inventory.py; check the exit code and return stdout."""
        r = self.sb.run(INVENTORY, *args, extra_env={"PATH": self.path_without_git})
        self.assertEqual(r.returncode, code, f"inventory.py {' '.join(map(str, args))}\n"
                                             f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}")
        return r.stdout

    def listing(self) -> dict:
        return json.loads(self.inv("--list", "--json"))

    def state(self) -> dict:
        return self.sb.read_json(self.state_file)

    def register(self, *spellings: str) -> None:
        """Add project paths to the sandbox ~/.claude.json exactly as given."""
        data = self.sb.read_json(self.sb.claude_json) if self.sb.claude_json.is_file() else {}
        for s in spellings:
            data.setdefault("projects", {})[s] = {}
        self.sb.write_json(self.sb.claude_json, data)

    def unregister(self, project: Path) -> None:
        data = self.sb.read_json(self.sb.claude_json)
        data["projects"] = {k: v for k, v in data["projects"].items() if shown(k) != shown(project)}
        self.sb.write_json(self.sb.claude_json, data)

    def memory(self, project: Path) -> Path:
        """An auto-memory file for a project, in the folder Claude Code names after its path."""
        folder = self.sb.claude / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(str(project)))
        return self.sb.write(folder / "memory" / "note.md",
                             "---\nname: note\ndescription: a note\ntype: project\n---\nA note.\n")


class ListTests(InventoryCase):
    def test_list_offers_projects_with_a_harness_numbered_in_path_order(self):
        zeta = self.sb.project("zeta", {"CLAUDE.md": "# Zeta\n"})
        plain = self.sb.project("plain", {"README.md": "No harness here.\n"})
        mid = self.sb.project("mid", {"README.md": "Only a memory.\n"})
        self.memory(mid)
        alpha = self.sb.project("Alpha", {".claude/settings.json": "{}\n"})
        first = self.inv("--list", "--json")
        data = json.loads(first)
        self.assertEqual([(r["n"], r["label"], r["path"]) for r in data["projects"]],
                         [(1, "Alpha", shown(alpha)), (2, "mid", shown(mid)), (3, "zeta", shown(zeta))])
        self.assertEqual(data["not_offered"]["no_harness"], [shown(plain)])
        self.assertIsNone(data["picked_before"])
        self.assertEqual(self.inv("--list", "--json"), first)

    def test_list_text_shows_number_tick_label_and_path(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        beta = self.sb.project("beta", {"AGENTS.md": "# Beta\n"})
        out = self.inv("--list")
        self.assertIn("No earlier pick saved: nothing is marked", out)
        self.assertIn(f"  1. [ ] alpha | {shown(alpha)}\n  2. [ ] beta | {shown(beta)}\n", out)
        self.inv("--select", "2")
        out = self.inv("--list")
        self.assertRegex(out, r"Picked last time \(\d{4}-\d\d-\d\dT\d\d:\d\d\): 1 project\(s\), marked \[x\]")
        self.assertIn(f"  1. [ ] alpha | {shown(alpha)}\n  2. [x] beta | {shown(beta)}\n", out)

    def test_list_sets_apart_excluded_vanished_and_harness_less_folders(self):
        kept = self.sb.project("kept", {"CLAUDE.md": "# Kept\n"})
        excluded = self.sb.project("excluded-one", {"CLAUDE.md": "# Excluded\n"})
        gone = self.sb.project("gone", {"CLAUDE.md": "# Gone\n"})
        rmtree(gone)
        empty = self.sb.project("empty", {"notes.txt": "Nothing for Claude.\n"})
        data = self.listing()
        self.assertEqual([r["path"] for r in data["projects"]], [shown(kept)])
        self.assertEqual(data["not_offered"], {"excluded": [f"{shown(excluded)} (matches {EXCLUDE})"],
                                               "folder_gone": [shown(gone)], "no_harness": [shown(empty)],
                                               "picked_before_not_found": []})

    def test_list_merges_spellings_of_one_path_into_one_entry(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        spellings = [str(alpha) + os.sep, str(alpha / "sub" / "..")]
        if os.name == "nt":  # Windows paths ignore case and take either slash
            spellings += [str(alpha).upper(), str(alpha).replace("\\", "/").lower()]
        self.register(*spellings)
        rows = self.listing()["projects"]
        self.assertEqual([(r["n"], r["label"], r["path"]) for r in rows], [(1, "alpha", shown(alpha))])

    def test_list_labels_folders_that_share_a_name_with_their_parent(self):
        one = self.sb.project("one/app", {"CLAUDE.md": "# App\n"})
        two = self.sb.project("two/app", {"CLAUDE.md": "# App\n"})
        solo = self.sb.project("solo", {"CLAUDE.md": "# Solo\n"})
        labels = {r["path"]: r["label"] for r in self.listing()["projects"]}
        self.assertEqual(labels, {shown(one): "one/app", shown(two): "two/app", shown(solo): "solo"})

    def test_list_leaves_out_the_home_and_config_folders(self):
        self.sb.write(self.sb.claude / "CLAUDE.md", "# User level\n")
        self.register(str(self.sb.home), str(self.sb.claude))
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.assertEqual([r["path"] for r in self.listing()["projects"]], [shown(alpha)])


class SelectTests(InventoryCase):
    def setUp(self) -> None:
        super().setUp()
        self.alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})
        self.gamma = self.sb.project("gamma", {"CLAUDE.md": "# Gamma\n"})

    def picked(self) -> list[str]:
        return self.state()["selection"]["projects"]

    def test_select_numbers_saves_the_paths_in_list_order(self):
        for tokens in (["3,1"], ["3", "1"]):
            with self.subTest(tokens=tokens):
                out = self.inv("--select", *tokens)
                self.assertIn("2 of 3 projects", out)
                self.assertEqual(self.picked(), [shown(self.alpha), shown(self.gamma)])
        self.assertRegex(self.state()["selection"]["recorded"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")

    def test_select_accepts_paths_in_any_spelling(self):
        self.inv("--select", str(self.gamma), self.beta.as_posix() + "/")
        self.assertEqual(self.picked(), [shown(self.beta), shown(self.gamma)])

    def test_select_takes_a_path_with_spaces_as_one_token(self):
        spaced = self.sb.project("with space", {"CLAUDE.md": "# Spaced\n"})
        self.inv("--select", str(spaced))
        self.assertEqual(self.picked(), [shown(spaced)])

    def test_select_all_and_none(self):
        self.inv("--select", "all")
        self.assertEqual(self.picked(), [shown(self.alpha), shown(self.beta), shown(self.gamma)])
        self.inv("--select", "NONE")
        self.assertEqual(self.picked(), [])

    def test_select_same_repeats_the_last_pick_without_projects_no_longer_offered(self):
        self.inv("--select", "2", "3")
        rmtree(self.gamma)
        out = self.inv("--select", "same")
        self.assertIn("1 of 2 projects", out)
        self.assertEqual(self.picked(), [shown(self.beta)])

    def test_select_same_without_an_earlier_pick_saves_nothing(self):
        out = self.inv("--select", "same", code=2)
        self.assertIn("no earlier pick to repeat", out)
        self.assertFalse(self.state_file.exists())

    def test_select_with_a_bad_token_saves_nothing(self):
        excluded = self.sb.project("excluded-one", {"CLAUDE.md": "# Excluded\n"})
        self.sb.write_json(self.state_file, {"selection": {"recorded": "2026-01-01T09:00",
                                                           "projects": [shown(self.alpha)]},
                                             "last_run": "2026-01-01"})
        before = self.state_file.read_bytes()
        cases = [(["9"], "not among the projects --list offers: 9."),
                 (["1", str(self.sb.projects / "nowhere")], "not among the projects --list offers"),
                 ([str(excluded)], "not among the projects --list offers"),
                 (["all", "1"], "all, none and same stand alone")]
        for tokens, message in cases:
            with self.subTest(tokens=tokens):
                out = self.inv("--select", *tokens, code=2)
                self.assertIn(message, out)
                self.assertRegex(out, r"(?i)nothing saved")
                self.assertEqual(self.state_file.read_bytes(), before)

    def test_select_keeps_the_other_keys_of_state_json(self):
        others = {"last_run": "2026-01-01", "last_changelog_version": "2.1.1",
                  "snapshot": {"recorded": "2026-01-01T09:00", "levels": {"user": {}, "desktop": {}}}}
        self.sb.write_json(self.state_file, others)
        self.inv("--select", "1")
        state = self.state()
        self.assertEqual({k: state[k] for k in others}, others)
        self.assertEqual(state["selection"]["projects"], [shown(self.alpha)])

    def test_show_selection_before_any_pick(self):
        self.assertEqual(self.inv("--show-selection").strip(), "scan-and-repair has not run on this machine yet")
        self.sb.write_json(self.state_file, {})
        self.assertEqual(self.inv("--show-selection").strip(), "scan-and-repair has not run on this machine yet")

    def test_show_selection_after_a_run_without_a_pick(self):
        self.sb.write_json(self.state_file, {"last_run": "2026-01-01"})
        out = self.inv("--show-selection")
        self.assertIn("scan-and-repair last finished a run: 2026-01-01", out)
        self.assertIn("No projects picked yet", out)

    def test_show_selection_after_a_pick(self):
        self.inv("--select", "1", "3")
        out = self.inv("--show-selection")
        self.assertIn("scan-and-repair last finished a run: not yet", out)
        self.assertRegex(out, r"Projects picked \d{4}-\d\d-\d\dT\d\d:\d\d: 2\n")
        self.assertIn(f"- {shown(self.alpha)}\n- {shown(self.gamma)}\n", out)

    def test_list_names_a_picked_project_that_is_no_longer_offered(self):
        self.inv("--select", "2", "3")
        rmtree(self.gamma)
        data = self.listing()
        self.assertEqual([(r["path"], r["picked"]) for r in data["projects"]],
                         [(shown(self.alpha), False), (shown(self.beta), True)])
        self.assertEqual(data["not_offered"]["folder_gone"], [shown(self.gamma)])
        self.assertEqual(data["not_offered"]["picked_before_not_found"], [shown(self.gamma)])


class SelectedScanTests(InventoryCase):
    def test_selected_reads_only_the_picked_projects(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha heading\n"})
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta heading that must not be read\n",
                                        ".claude/settings.json": json.dumps({"model": "beta-model-marker"})})
        empty = self.sb.project("empty", {"notes.txt": "Nothing for Claude.\n"})
        self.inv("--select", "1")
        out = self.inv("--selected")
        self.assertIn("headings: # Alpha heading", section(out, f"## Project: {shown(alpha)}"))
        self.assertNotIn(f"## Project: {shown(beta)}", out)
        self.assertNotIn("Beta heading", out)
        self.assertNotIn("beta-model-marker", out)
        not_scanned = section(out, "## Not scanned")
        self.assertIn(f"- not picked for this run (not read): {shown(beta)}\n", not_scanned)
        self.assertIn(f"- no harness and no memory: {shown(empty)}\n", not_scanned)
        self.inv("--record", "--selected")
        self.assertEqual(set(self.state()["snapshot"]["levels"]), {"user", "desktop", shown(alpha)})

    def test_selected_without_a_saved_pick_stops(self):
        self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.assertIn("ERROR: no saved pick", self.inv("--selected", code=2))

    def test_selected_names_a_picked_project_that_is_no_longer_registered(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})
        self.inv("--select", "all")
        self.unregister(beta)
        out = self.inv("--selected")
        self.assertIn(f"## Project: {shown(alpha)}", out)
        self.assertIn(f"- picked, but no longer found: {shown(beta)}\n", section(out, "## Not scanned"))


class ChangeTrackingTests(InventoryCase):
    def test_since_last_marks_changed_and_new_files_and_lists_deleted_files_and_new_projects(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n", ".claude/rules/old.md": "# Old rule\n"})
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})
        gamma = self.sb.project("gamma", {"CLAUDE.md": "# Gamma\n"})
        self.inv("--select", str(alpha), str(beta))
        self.assertIn("Recorded a snapshot of 3 harness files", self.inv("--record", "--selected"))

        self.sb.write(alpha / "CLAUDE.md", "# Alpha\n\nOne more line.\n")
        self.sb.write(alpha / ".claude" / "rules" / "new.md", "# New rule\n")
        (alpha / ".claude" / "rules" / "old.md").unlink()
        delta = self.sb.project("delta", {"CLAUDE.md": "# Delta\n"})
        self.inv("--select", str(alpha), str(beta), str(delta))
        out = self.inv("--since", "last", "--selected")

        a = section(out, f"## Project: {shown(alpha)}")
        self.assertEqual(mark(a, "CLAUDE.md"), "CHANGED")
        self.assertEqual(mark(a, ".claude/rules/new.md"), "NEW")
        self.assertNotIn("- .claude/rules/old.md:", a)
        self.assertEqual(mark(section(out, f"## Project: {shown(beta)}"), "CLAUDE.md"), "")
        d = section(out, f"## Project: {shown(delta)} (NEW since the last snapshot)")
        self.assertEqual(mark(d, "CLAUDE.md"), "NEW")
        self.assertNotIn(f"## Project: {shown(gamma)}", out)

        changes = section(out, "## Changes since the snapshot of")
        self.assertIn("- files: 2 new, 1 changed, 1 deleted", changes)
        self.assertIn(f"- new projects, review them in full: {shown(delta)}\n", changes)
        self.assertIn(f"    {shown(alpha)}: {shown(alpha)}/.claude/rules/old.md\n", changes)
        self.assertIn("- projects not picked for this run were not read, so they are not compared", changes)

    def test_record_selected_keeps_the_fingerprints_of_projects_not_picked(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})
        gamma = self.sb.project("gamma", {"CLAUDE.md": "# Gamma\n"})
        self.inv("--select", "all")
        self.inv("--record", "--selected")
        before = self.state()["snapshot"]["levels"]
        self.assertEqual(set(before), {"user", "desktop", shown(alpha), shown(beta), shown(gamma)})
        self.assertEqual(before[shown(gamma)], {f"{shown(gamma)}/CLAUDE.md": sha256("# Gamma\n")})

        self.sb.write(alpha / "CLAUDE.md", "# Alpha, second version\n")
        self.sb.write(gamma / "CLAUDE.md", "# Gamma, second version\n")
        self.inv("--select", "1")
        out = self.inv("--record", "--selected")
        self.assertIn("2 projects not picked keep their earlier fingerprints", out)
        after = self.state()["snapshot"]["levels"]
        self.assertEqual(after[shown(gamma)], before[shown(gamma)])
        self.assertEqual(after[shown(beta)], before[shown(beta)])
        self.assertEqual(after[shown(alpha)], {f"{shown(alpha)}/CLAUDE.md": sha256("# Alpha, second version\n")})

        # Picked again later, gamma is compared with the scan it was last fingerprinted in.
        self.inv("--select", str(gamma))
        out = self.inv("--since", "last", "--selected")
        self.assertEqual(mark(section(out, f"## Project: {shown(gamma)}"), "CLAUDE.md"), "CHANGED")
        self.assertIn("- files: 0 new, 1 changed, 0 deleted", out)

    def test_list_marks_projects_never_scanned_once_a_snapshot_exists(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.assertFalse(self.listing()["projects"][0]["never_scanned"])
        self.inv("--select", "all")
        self.inv("--record", "--selected")
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})
        rows = {r["path"]: r["never_scanned"] for r in self.listing()["projects"]}
        self.assertEqual(rows, {shown(alpha): False, shown(beta): True})
        self.assertIn(f"beta | {shown(beta)} (never scanned)\n", self.inv("--list"))

    def test_since_last_without_a_snapshot_marks_files_changed_since_the_last_run(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.sb.write_json(self.state_file, {"last_run": "2000-01-01"})
        out = self.inv("--since", "last")
        self.assertIn("NOTE: no file snapshot in state.json yet; marking files modified on or after the last run "
                      "(2000-01-01)", out)
        self.assertEqual(mark(section(out, f"## Project: {shown(alpha)}"), "CLAUDE.md"), "CHANGED")
        self.assertIn("\n1 listed files changed on or after 2000-01-01", out)

    def test_since_last_without_any_earlier_run_marks_nothing(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        out = self.inv("--since", "last")
        self.assertIn("NOTE: no earlier run recorded in state.json, so nothing is marked (full review)", out)
        self.assertEqual(mark(section(out, f"## Project: {shown(alpha)}"), "CLAUDE.md"), "")


class PersonalChangesTests(InventoryCase):
    """The inventory names what changed at the user level since a project was last scanned, also when the project's own
    files are unchanged and it wasn't picked in the run that made the change."""

    HEAD = "## Personal settings changed since these projects were last scanned"

    def setUp(self) -> None:
        super().setUp()
        self.sb.write(self.sb.claude / "CLAUDE.md", "# Mine\n")
        self.alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})

    def run_over(self, *projects: Path) -> None:
        self.inv("--select", *(map(str, projects)))
        self.inv("--record", "--selected")

    def unchecked(self, *projects: Path) -> str:
        """The section on personal changes in the inventory of a run over `projects`, '' when there is none. It is the
        same in a suggestion run, which doesn't pass --since last."""
        self.inv("--select", *(map(str, projects)))
        found = []
        for args in (("--selected",), ("--since", "last", "--selected")):
            out = self.inv(*args)
            found.append(section(out, self.HEAD).strip() + "\n" if self.HEAD in out else "")
        self.assertEqual(*found)
        return found[0]

    def test_a_project_left_out_when_a_personal_change_was_made_is_named_when_it_is_picked_again(self):
        self.run_over(self.alpha, self.beta)
        self.sb.write(self.sb.claude / "CLAUDE.md", "# Mine\n\nNever amend a commit.\n")
        self.sb.write(self.sb.claude / "skills" / "tidy" / "SKILL.md", "---\nname: tidy\n---\nTidy.\n")
        self.sb.write(self.sb.claude / "skills" / "tidy" / "notes.md", "Notes.\n")
        self.run_over(self.alpha)  # beta wasn't picked: never compared with the two changes

        self.assertEqual(self.unchecked(self.alpha), "")
        out = self.unchecked(self.alpha, self.beta)
        self.assertRegex(out, rf"\n- {re.escape(shown(self.beta))} \(last scan \d{{4}}-\d\d-\d\d\): "
                              r"CLAUDE\.md changed, skills/tidy/ new\n")
        self.assertNotIn(shown(self.alpha), out)

        self.run_over(self.alpha, self.beta)
        self.assertEqual(self.unchecked(self.beta), "")
        self.assertEqual(self.state()["snapshot"]["user_changes"], [])  # every project was compared: nothing is kept

    def test_changes_of_several_runs_and_since_the_last_one_add_up(self):
        self.sb.write(self.sb.claude / "hooks" / "guard.py", "print(1)\n")
        self.run_over(self.alpha, self.beta)
        self.sb.write(self.sb.claude / "rules" / "style.md", "# Style\n")
        self.run_over(self.alpha)
        self.sb.write(self.sb.claude / "rules" / "style.md", "# Style, second version\n")
        self.run_over(self.alpha)
        (self.sb.claude / "hooks" / "guard.py").unlink()  # by hand, after the last run
        out = self.unchecked(self.alpha, self.beta)
        self.assertRegex(out, rf"{re.escape(shown(self.alpha))} \(last scan [\d-]+\): hooks/guard\.py deleted\n")
        self.assertRegex(out, rf"{re.escape(shown(self.beta))} \(last scan [\d-]+\): "
                              r"hooks/guard\.py deleted, rules/style\.md new\n")

    def test_a_snapshot_from_before_scans_were_recorded_asks_for_one_full_comparison(self):
        self.run_over(self.alpha, self.beta)
        st = self.state()
        for key in ("run", "scans", "user_changes"):
            del st["snapshot"][key]
        self.sb.write_json(self.state_file, st)
        self.assertIn("compare all personal settings with them once: " + "; ".join(map(shown, (self.alpha, self.beta))),
                      self.unchecked(self.alpha, self.beta))
        self.run_over(self.alpha)
        out = self.unchecked(self.alpha, self.beta)
        self.assertIn(f"with them once: {shown(self.beta)}\n", out)
        self.assertNotIn(shown(self.alpha), out)

    def test_a_new_project_is_reviewed_in_full_and_not_listed_here(self):
        self.run_over(self.alpha)
        self.sb.write(self.sb.claude / "CLAUDE.md", "# Mine, second version\n")
        out = self.unchecked(self.alpha, self.beta)
        self.assertIn(shown(self.alpha), out)
        self.assertNotIn(shown(self.beta), out)


class HalfAppliedTests(InventoryCase):
    """--half remembers a change applied without the part it needs, until --half-done."""

    HEAD = "## Applied without the part they need"

    def setUp(self) -> None:
        super().setUp()
        self.alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.beta = self.sb.project("beta", {"CLAUDE.md": "# Beta\n"})

    def test_a_half_applied_change_is_listed_when_both_places_are_scanned(self):
        self.inv("--half", "Never amend a commit", "Switch it off here", "--at", "user", str(self.beta),
                 "--why", "two contradicting rules")
        self.inv("--half", "Use the review skill", "Add the review skill", "--at", str(self.alpha), "User")
        self.inv("--select", str(self.alpha))
        out = section(self.inv("--selected"), self.HEAD)
        self.assertRegex(out, rf"\n- 2\. since [\d-]+, applied: Use the review skill \[{re.escape(shown(self.alpha))}\]; "
                              r"left out: Add the review skill \[user\]\n")
        self.assertNotIn("amend", out)
        self.assertIn("- in projects not scanned now: 1, not shown", out)
        self.inv("--select", "all")
        out = section(self.inv("--since", "last", "--selected"), self.HEAD)
        self.assertIn(f"left out: Switch it off here [{shown(self.beta)}]; what can go wrong: two contradicting rules",
                      out)
        self.assertNotIn("not shown", out)

    def test_the_same_pair_is_kept_once_and_settling_it_ends_the_reminder(self):
        for why in ("first reason", "second reason"):
            self.inv("--half", "A", "B", "--at", "user", str(self.beta), "--why", why)
        self.inv("--half", "C", "D", "--at", "user", "desktop")
        self.assertEqual([(h["n"], h["why"]) for h in self.state()["half_applied"]], [(1, "second reason"), (2, "")])
        self.assertIn("no such number: 7. Nothing changed", self.inv("--half-done", "1", "7", code=2))
        self.assertEqual(len(self.state()["half_applied"]), 2)
        self.assertIn("Forgotten: 2; still open: 0", self.inv("--half-done", "1", "2"))
        self.assertNotIn(self.HEAD, self.inv())

    def test_a_part_left_out_on_purpose_stays_listed_as_such_until_the_pair_comes_up_anew(self):
        pair = ("--half", "A", "B", "--at", "user", str(self.beta))
        self.inv(*pair)
        self.inv("--half", "C", "D", "--at", "user", "desktop")
        self.assertIn("Left out on purpose: 1; still open: 1", self.inv("--half-keep", "1"))
        out = section(self.inv(), self.HEAD)
        self.assertRegex(out, r"\n- 2\. since [^\n]*applied: C[^\n]*\n- left out on purpose \([\d-]+\), don't propose it "
                              r"again: 1\. since [^\n]*applied: A")
        self.inv(*pair)
        self.assertNotIn("on purpose", self.inv())

    def test_a_target_that_is_no_place_saves_nothing(self):
        self.assertIn("Nothing saved", self.inv("--half", "A", "B", "--at", "user", "no-such-folder", code=2))
        self.assertIn("Nothing saved", self.inv("--half", "A", " ", "--at", "user", "user", code=2))
        self.assertFalse(self.state_file.exists())
        self.inv("--half", "A", "B", code=2)
        self.inv("--why", "a reason alone", code=2)

    def test_the_record_of_a_run_keeps_them(self):
        self.inv("--half", "A", "B", "--at", "user", "user")
        self.inv("--select", "all")
        self.inv("--record", "--selected")
        self.assertEqual(len(self.state()["half_applied"]), 1)


class NotPickedTests(InventoryCase):
    def test_not_picked_reads_the_other_projects_alone_and_saves_nothing(self):
        alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha heading\n"})
        beta = self.sb.project("beta", {"CLAUDE.md": "# Beta heading\n"})
        gamma = self.sb.project("gamma", {"notes.txt": "Nothing for Claude.\n"})
        self.memory(gamma)
        self.sb.project("excluded-one", {"CLAUDE.md": "# Excluded heading\n"})
        self.sb.write(self.sb.claude / "CLAUDE.md", "# Mine heading\n")
        self.inv("--select", str(alpha))
        before = self.state_file.read_bytes()
        out = self.inv("--not-picked")
        self.assertIn("headings: # Beta heading", section(out, f"## Project: {shown(beta)}"))
        self.assertIn(f"- no Claude files of their own (only auto-memory): {shown(gamma)}\n", out)
        for absent in ("Alpha heading", "Mine heading", "Excluded heading", "## Claude Desktop", "NEW"):
            self.assertNotIn(absent, out)
        self.assertEqual(self.state_file.read_bytes(), before)
        self.inv("--select", "all")
        self.assertIn("Every project that can be scanned was picked.", self.inv("--not-picked"))

    def test_not_picked_without_a_saved_pick_or_with_another_option_stops(self):
        self.assertIn("ERROR: no saved pick", self.inv("--not-picked", code=2))
        self.inv("--not-picked", "--record", code=2)


class SharedProjectTests(InventoryCase):
    """A committed file of a project whose repository has a remote gets a line naming what only this user has."""

    LINE = "only on this computer, colleagues don't have it: "
    TEXT = ("# Shared\n"
            "Run /tidy-notes before a commit, or ask the `judge` agent.\n"
            "The guard is ~/.claude/hooks/no-push.py; see also /tidy-notes/readme and a judge of character.\n"
            "Use /own-skill. Logins are in ~/.ssh and ~/.claude/.credentials.json.\n"
            "Call acme-tools:lint, never team-tools:lint.\n")

    def setUp(self) -> None:
        super().setUp()
        for name in ("tidy-notes", "own-skill", "unused"):
            self.sb.write(self.sb.claude / "skills" / name / "SKILL.md", f"---\nname: {name}\n---\nText.\n")
        self.sb.write(self.sb.claude / "agents" / "judge.md", "---\nname: judge\n---\nText.\n")
        self.sb.write(self.sb.claude / "hooks" / "no-push.py", "print(1)\n")
        self.sb.write_json(self.sb.claude / "plugins" / "installed_plugins.json", {"plugins": {
            f"{n}@acme": [{"scope": "user", "version": "1.0.0", "installPath": str(self.sb.home / n)}]
            for n in ("acme-tools", "team-tools")}})
        self.root = self.sb.project("shared", {
            "CLAUDE.md": self.TEXT, "CLAUDE.local.md": "My own /tidy-notes.\n",
            ".claude/skills/own-skill/SKILL.md": "---\nname: own-skill\n---\nText.\n",
            ".claude/settings.json": json.dumps({"enabledPlugins": {"team-tools@acme": True}})})
        self.sb.git(self.root, "init", "-q")
        self.sb.git(self.root, "add", "CLAUDE.md", ".claude")

    def shared(self, *args) -> str:
        r = self.sb.run(INVENTORY, *args)  # with git, unlike the other tests
        self.assertEqual(r.returncode, 0, r.stderr)
        return section(r.stdout, f"## Project: {shown(self.root)}")

    def test_what_only_this_user_has_is_named_once_a_remote_exists(self):
        self.assertNotIn(self.LINE, self.shared("--project", str(self.root)))  # no remote: nobody else has it
        self.sb.git(self.root, "remote", "add", "origin", "https://example.invalid/shared.git")
        out = self.shared("--project", str(self.root))
        self.assertEqual(out.count(self.LINE), 1, out)  # CLAUDE.local.md isn't committed
        line = next(x for x in out.splitlines() if self.LINE in x)
        self.assertEqual(sorted(line.split(self.LINE)[1].split(", ")), sorted([
            "skill tidy-notes (line 2)", "agent judge (line 2)", "hook no-push.py (line 3)",
            "plugin acme-tools (line 5)"]))

    def test_a_part_the_project_holds_counts_once_it_is_committed(self):
        self.sb.git(self.root, "remote", "add", "origin", "https://example.invalid/shared.git")
        copy = ".claude/skills/tidy-notes/SKILL.md"
        self.sb.write(self.root / copy, "---\nname: tidy-notes\n---\nText.\n")
        self.assertIn("skill tidy-notes (line 2, in the project but not committed)",
                      self.shared("--project", str(self.root)))
        self.sb.git(self.root, "add", copy)
        self.assertNotIn("tidy-notes (line", self.shared("--project", str(self.root)))

    def test_a_path_in_the_home_folder_is_named_in_any_spelling(self):
        self.sb.git(self.root, "remote", "add", "origin", "https://example.invalid/shared.git")
        home = self.sb.home.as_posix()
        spellings = [home + "/tools/run.py"]
        if os.name == "nt":
            spellings += [(home + "/tools/run.py").replace("/", "\\"), f"/{home[0].lower()}{home[2:]}/tools/run.py"]
        for s in spellings:
            self.sb.write(self.root / "CLAUDE.md", f"Run {s} first.\n")
            self.assertIn(f"{self.LINE}{s} (line 1)\n", self.shared("--project", str(self.root)))


class InvalidStateTests(InventoryCase):
    BROKEN = b'{"selection": {"projects": [\n'

    def setUp(self) -> None:
        super().setUp()
        self.alpha = self.sb.project("alpha", {"CLAUDE.md": "# Alpha\n"})
        self.state_file.write_bytes(self.BROKEN)

    def test_select_refuses_a_state_json_that_is_not_valid_json(self):
        out = self.inv("--select", "1", code=1)
        self.assertIn("is not valid JSON; fix or remove it", out)
        self.assertEqual(self.state_file.read_bytes(), self.BROKEN)

    def test_record_refuses_a_state_json_that_is_not_valid_json(self):
        out = self.inv("--record", code=1)
        self.assertIn("is not valid JSON; fix or remove it, then run --record again", out)
        self.assertEqual(self.state_file.read_bytes(), self.BROKEN)
        out = self.inv("--record", "--selected", code=2)  # the pick can't be read either
        self.assertIn("ERROR:", out)
        self.assertEqual(self.state_file.read_bytes(), self.BROKEN)

    def test_selected_names_the_broken_state_json_in_every_script(self):
        for name in ("inventory.py", "checks.py", "security.py"):
            with self.subTest(script=name):
                r = self.sb.run(HARNESS_SYNC / name, "--selected", extra_env={"PATH": self.path_without_git})
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("state.json is not valid JSON, so the saved pick can't be read", r.stdout)
                self.assertNotIn("no saved pick", r.stdout)

    def test_list_warns_and_still_lists_the_projects(self):
        r = self.sb.run(INVENTORY, "--list", extra_env={"PATH": self.path_without_git})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("is not valid JSON; the last pick can't be shown", r.stderr)
        self.assertIn(f"  1. [ ] alpha | {shown(self.alpha)}\n", r.stdout)
        self.assertEqual(self.state_file.read_bytes(), self.BROKEN)

    def test_list_json_stays_valid_json_when_state_json_is_broken(self):
        self.assertEqual(self.listing()["projects"][0]["path"], shown(self.alpha))

    def test_list_json_stays_valid_json_when_config_json_is_broken(self):
        self.sb.write(self.sb.data / "config.json", "{not json")
        r = self.sb.run(INVENTORY, "--list", "--json", extra_env={"PATH": self.path_without_git})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("is not valid JSON", r.stderr)
        json.loads(r.stdout)


class SecretValueTests(InventoryCase):
    def test_settings_values_that_can_hold_credentials_are_not_printed(self):
        settings = {
            "model": "opus",
            "env": {"SERVICE_API_TOKEN": f"{PLANTED}-1"},
            "apiKeyHelper": f"print-key --value {PLANTED}-2",
            "statusLine": {"type": "command", "command": f"status --token {PLANTED}-3"},
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": f"notify --token={PLANTED}-4"},
                {"type": "command", "command": "audit", "args": [f"--api-key={PLANTED}-5"]}]}]},
            "mcpServers": {"inline": {"env": {"KEY": f"{PLANTED}-6"}}},
        }
        mcp = {"mcpServers": {"service": {"command": "srv", "env": {"SERVICE_KEY": f"{PLANTED}-7"},
                                          "headers": {"X-Api-Key": f"{PLANTED}-8"}}}}
        self.sb.project("alpha", {".claude/settings.json": json.dumps(settings),
                                  ".claude/settings.local.json": json.dumps({"env": {"LOCAL_PASSWORD": f"{PLANTED}-9"}}),
                                  ".mcp.json": json.dumps(mcp)})
        self.sb.write_json(self.sb.claude / "settings.json", {"env": {"USER_LEVEL_TOKEN": f"{PLANTED}-10"}})
        self.sb.write_json(desktop_config(self.sb.home), {
            "mcpServers": {"desktop-server": {"env": {"DESKTOP_TOKEN": f"{PLANTED}-11"}}},
            "preferences": {"secretSetting": f"{PLANTED}-12"}})
        out = self.inv()
        self.assertNotIn(PLANTED, out)
        for expected in ("env (names only): SERVICE_API_TOKEN", "env (names only): LOCAL_PASSWORD",
                         "env (names only): USER_LEVEL_TOKEN", "values: model=opus",
                         "other keys: apiKeyHelper, statusLine", "hook PreToolUse[Bash]: notify --token=***",
                         "hook PreToolUse[Bash]: audit --api-key=***", "mcpServers (names only): inline",
                         "mcpServers (names only): service", "mcpServers (names only): desktop-server",
                         "preferences (keys: secretSetting)"):
            self.assertIn(expected, out)

    def test_a_bearer_token_in_a_hook_command_is_not_printed(self):
        settings = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": f'curl -H "Authorization: Bearer {PLANTED}" https://example.invalid'}]}]}}
        self.sb.project("alpha", {".claude/settings.json": json.dumps(settings)})
        self.assertNotIn(PLANTED, self.inv())

    def test_a_login_in_an_address_a_spaced_flag_and_other_secret_names_are_not_printed(self):
        settings = {"hooks": {"PostToolUse": [{"hooks": [
            {"type": "http", "url": f"http://{PLANTED}-1@hooks.example.invalid/notify"},
            {"type": "command", "command": f"deploy --password {PLANTED}-2 --verbose"},
            {"type": "command", "command": f"curl -H 'X-Access-Key: {PLANTED}-3' https://example.invalid"},
            {"type": "command", "command": f"publish --azure-pat {PLANTED}-4"}]}]}}
        self.sb.project("alpha", {".claude/settings.json": json.dumps(settings)})
        out = self.inv()
        self.assertNotIn(PLANTED, out)
        for expected in ("hook PostToolUse[*]: http://***@hooks.example.invalid/notify",
                         "hook PostToolUse[*]: deploy --password *** --verbose",
                         "hook PostToolUse[*]: curl -H 'X-Access-Key: *** https://example.invalid",
                         "hook PostToolUse[*]: publish --azure-pat ***"):
            self.assertIn(expected, out)

    def test_mask_leaves_ordinary_commands_readable(self):
        with self.sb.import_script(INVENTORY) as inv:
            for text in ("python tools/check.py --fast --path=src", "cd $(pwd) && npm run build",
                         "lint --compat-mode strict --pattern '*.md'", "git clone git@example.invalid:org/repo.git",
                         "fetch https://docs.example.invalid/page", "--no-token-cache --verbose"):
                self.assertEqual(inv.mask(text), text)


if __name__ == "__main__":
    unittest.main()
