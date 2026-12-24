"""Tests for skills/scan-and-repair/library.py: check, index, list, decide, matrix, deps and bundle.

Each test builds a small library inside its own sandbox (support.py) and runs the script with --library and
--decisions pointing there, so nothing outside the sandbox is read or written. The one exception reads the
repository's own library/ (never writes it), so a broken entry fails the tests too.

Most tests run the script's main() inside the test process with the sandbox environment (run_main below): a new
Python process costs about half a second on Windows. CliTest and the tests that need a working folder run it as a
real command (Sandbox.run).

Run from the repository root:

    python -m unittest discover -s tests/python -p "test_library.py"
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from support import HARNESS_SYNC, REPO, Sandbox, SandboxCase

SCRIPT = HARNESS_SYNC / "library.py"


def run_main(sb: Sandbox, script: Path, *args) -> subprocess.CompletedProcess:
    """What Sandbox.run returns (exit code, stdout, stderr), from the script's main() run inside this process with
    the sandbox environment (Sandbox.import_script). The working folder stays the test runner's, so a test of
    relative paths needs Sandbox.run. No bytecode is written next to the script."""
    argv = [script.name, *map(str, args)]
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
            mock.patch.object(sys, "dont_write_bytecode", True), mock.patch.object(sys, "argv", argv), \
            sb.import_script(script) as module:
        try:
            code = module.main()
        except SystemExit as e:
            code = e.code
    if code is None:
        code = 0
    elif not isinstance(code, int):  # sys.exit("message"): Python prints the message to stderr and exits 1
        err.write(f"{code}\n")
        code = 1
    return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())

PRACTICE_BODY = """
## Practice
Keep one short line for it in CLAUDE.md.

## Why
It prevents a repeated mistake.

## How
Add the line under a heading the project already has.
"""

BUNDLE_BODY = """
## Purpose
The parts work better together than alone.
"""

CARD_BODY = """
## Purpose
Review a setup and suggest changes.

## What it adds
It checks each point against the docs.

## Get it
Install the plugin the get line names.
"""


def render(fields: dict, body: str) -> str:
    """Frontmatter from fields, then the body. A list becomes '  - item' lines; None or an empty list leaves the
    field out."""
    lines = ["---"]
    for key, value in fields.items():
        if value is None or (isinstance(value, (list, tuple)) and not value):
            continue
        if isinstance(value, (list, tuple)):
            lines.append(f"{key}:")
            lines += [f"  - {v}" for v in value]
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines) + "\n" + body


def merged(defaults: dict, overrides: dict) -> dict:
    """defaults updated with overrides; an override's '_' stands for '-' (applies_when -> applies-when)."""
    out = dict(defaults)
    for key, value in overrides.items():
        out[key.replace("_", "-")] = value
    return out


def with_pitfall(line: str) -> str:
    """The default practice body plus a Pitfalls section holding `line`."""
    return PRACTICE_BODY + f"\n## Pitfalls\n{line}\n"


def line_no(path: Path, needle: str) -> int:
    """1-based number of the first line of path that contains needle."""
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if needle in line:
            return n
    raise AssertionError(f"{needle!r} not in {path.name}")


def norm(p: Path | str) -> str:
    """A project target as decisions.jsonl stores it: absolute, '/' separators, upper-case drive letter."""
    s = os.path.abspath(str(p)).replace("\\", "/")
    return s[0].upper() + s[1:] if len(s) > 1 and s[1] == ":" else s


class LibraryCase(SandboxCase):
    """Helpers: a library folder and a decisions file inside the sandbox, and builders for its files."""

    def setUp(self) -> None:
        super().setUp()
        self.use(self.sb)

    def use(self, sb: Sandbox) -> None:
        self.sb = sb
        self.lib = sb.root / "library"
        self.dec = sb.root / "decisions.jsonl"
        self.lib.mkdir(exist_ok=True)

    def use_user(self, user: str) -> None:
        """Switch to a fresh sandbox whose home folder is named `user`."""
        sb = Sandbox(user=user)
        self.addCleanup(sb.cleanup)
        self.use(sb)

    def run_lib(self, *args):
        """library.py with this test's library and decisions file, in this process."""
        return run_main(self.sb, SCRIPT, "--library", self.lib, "--decisions", self.dec, *args)

    def run_cli(self, *args, **kw):
        """The same as a real command (Sandbox.run): a new Python process."""
        return self.sb.run(SCRIPT, "--library", self.lib, "--decisions", self.dec, *args, **kw)

    # ---------- library files ----------

    def practice(self, pid: str, body: str = PRACTICE_BODY, file: str | None = None, **fields) -> Path:
        defaults = {"id": pid, "title": pid.replace("-", " ").capitalize(), "category": "workflow",
                    "level": "project", "mechanism": "CLAUDE.md line",
                    "applies-when": "the project has a CLAUDE.md",
                    "sources": ["https://docs.example.invalid/claude-code/memory"],
                    "verified-against": "2.1.300", "verified-on": "2026-11-01", "updated": "2026-11-01",
                    "status": "current"}
        return self.sb.write(self.lib / f"{file or pid}.md", render(merged(defaults, fields), body))

    def bundle(self, bid: str, practices: list[str], body: str = BUNDLE_BODY, **fields) -> Path:
        defaults = {"id": bid, "title": bid.replace("-", " ").capitalize(),
                    "applies-when": "the user works on one kind of project", "practices": practices,
                    "verified-against": "2.1.300", "verified-on": "2026-11-01", "updated": "2026-11-01",
                    "status": "current"}
        return self.sb.write(self.lib / "bundles" / f"{bid}.md", render(merged(defaults, fields), body))

    def card(self, cid: str, body: str = CARD_BODY, **fields) -> Path:
        defaults = {"id": cid, "title": cid.replace("-", " ").capitalize(),
                    "purpose": "review a setup and suggest changes",
                    "does": ["checks each point against the docs"],
                    "get": "plugin: helper-kit@team-catalog skill: review-setup",
                    "updated": "2026-11-01", "status": "current"}
        return self.sb.write(self.lib / "skill-cards" / f"{cid}.md", render(merged(defaults, fields), body))

    def clean_library(self) -> None:
        """Three practices in a requires chain (verify-step -> guard-hook -> shell-traps-note), a bundle of all
        three listed in reverse, and one skill card."""
        self.practice("shell-traps-note", category="claude-md", level="global")
        self.practice("guard-hook", category="hooks", level="project", mechanism="PreToolUse hook",
                      requires=["shell-traps-note"])
        self.practice("verify-step", category="workflow", level="either", mechanism="Stop hook",
                      requires=["guard-hook"])
        self.bundle("starter-set", ["verify-step", "guard-hook", "shell-traps-note"])
        self.card("review-helper")

    # ---------- decisions ----------

    def decisions(self, *rows) -> None:
        """Append decisions.jsonl lines: (practice, target, status, date[, reason])."""
        with self.dec.open("a", encoding="utf-8", newline="\n") as f:
            for pid, target, status, day, *reason in rows:
                rec = {"date": day, "practice": pid, "target": target, "status": status}
                if reason:
                    rec["reason"] = reason[0]
                f.write(json.dumps(rec) + "\n")

    def decision_lines(self) -> list[dict]:
        return [json.loads(x) for x in self.dec.read_text(encoding="utf-8").splitlines() if x.strip()]

    # ---------- assertions ----------

    def assertOk(self, r) -> None:
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def assertLines(self, out: str, *expected: str) -> None:
        """Each expected text is a whole line of out."""
        lines = out.splitlines()
        for e in expected:
            self.assertIn(e, lines, out)

    def assertCheckPasses(self, r) -> None:
        self.assertOk(r)
        self.assertRegex(r.stdout, r"(?m)^0 problem\(s\) in ")

    def assertCheckFails(self, r, *problems: str, count: int | None = 1) -> None:
        """check exits 1 and prints each problem as a line starting with that text; with count, exactly that many
        problems in all."""
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        lines = r.stdout.splitlines()
        for p in problems:
            self.assertTrue(any(line.startswith(p) for line in lines), f"no line starts with {p!r}:\n{r.stdout}")
        if count is not None:
            self.assertRegex(r.stdout, rf"(?m)^{count} problem\(s\) in ", r.stdout)


# =====================================================================================================
# check: a clean library, and what it allows
# =====================================================================================================

class CheckCleanTest(LibraryCase):

    def test_clean_library_passes(self):
        self.clean_library()
        r = self.run_lib("check")
        self.assertCheckPasses(r)
        self.assertIn("0 problem(s) in 3 entries, 1 bundles and 1 skill cards", r.stdout)

    def test_requirement_listed_as_optional_completes_a_bundle(self):
        """A bundle is complete under requires when the required practice is an optional member."""
        self.clean_library()
        self.bundle("starter-set", ["verify-step", "guard-hook"], optional=["shell-traps-note"])
        self.assertCheckPasses(self.run_lib("check"))

    def test_superseded_card_may_name_the_same_skill_as_a_current_one(self):
        self.clean_library()
        self.card("older-helper", status="superseded", superseded_by="review-helper")
        self.assertCheckPasses(self.run_lib("check"))

    def test_superseded_by_a_native_feature_is_accepted(self):
        self.clean_library()
        self.practice("old-tip", status="superseded", superseded_by="native: built-in checkpoints")
        self.assertCheckPasses(self.run_lib("check"))

    def test_placeholder_after_a_secret_keyword_is_allowed(self):
        self.clean_library()
        self.practice("extra-tip", body=with_pitfall("Set password = <secret-name> in the local env file."))
        self.assertCheckPasses(self.run_lib("check"))

    def test_private_term_on_a_card_get_line_is_allowed(self):
        self.sb.config(private_terms=["acmecorp"])
        self.clean_library()
        self.card("review-helper", get="plugin: acmecorp-kit@team-catalog skill: review-setup")
        self.assertCheckPasses(self.run_lib("check"))


# =====================================================================================================
# check: format faults, one per test
# =====================================================================================================

class CheckFormatTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()

    def test_missing_required_field(self):
        self.practice("extra-tip", mechanism=None)
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: missing frontmatter field 'mechanism'")

    def test_bad_category(self):
        self.practice("extra-tip", category="tooling")
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: category 'tooling' not in [")

    def test_bad_level(self):
        self.practice("extra-tip", level="team")
        self.assertCheckFails(self.run_lib("check"),
                              "extra-tip.md: level 'team' not in ['either', 'global', 'project']")

    def test_bad_status(self):
        self.practice("extra-tip", status="draft")
        self.assertCheckFails(self.run_lib("check"),
                              "extra-tip.md: status 'draft' not in ['current', 'retired', 'superseded']")

    def test_bad_version_and_dates(self):
        cases = [({"verified_against": "latest"}, "extra-tip.md: verified-against 'latest' is not a version"),
                 ({"verified_on": "2026/11/01"}, "extra-tip.md: verified-on '2026/11/01' is not YYYY-MM-DD"),
                 ({"updated": "01-11-2026"}, "extra-tip.md: updated '01-11-2026' is not YYYY-MM-DD")]
        for fields, problem in cases:
            with self.subTest(fields=fields):
                self.practice("extra-tip", **fields)
                self.assertCheckFails(self.run_lib("check"), problem)

    def test_id_not_kebab_case(self):
        self.practice("Extra_Tip")
        self.assertCheckFails(self.run_lib("check"),
                              "Extra_Tip.md: id 'Extra_Tip' must be kebab-case and equal the file name")

    def test_file_name_differs_from_id(self):
        self.practice("extra-tip", file="extra-tips")
        self.assertCheckFails(self.run_lib("check"),
                              "extra-tips.md: id 'extra-tip' must be kebab-case and equal the file name")

    def test_current_entry_missing_a_section(self):
        self.practice("extra-tip", body=PRACTICE_BODY.replace("## Why\n", ""))
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: missing section '## Why'")

    def test_superseded_entry_without_superseded_by(self):
        self.practice("extra-tip", status="superseded")
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: superseded entries need superseded-by")

    def test_crlf_line_endings(self):
        text = self.practice("extra-tip").read_text(encoding="utf-8")
        (self.lib / "extra-tip.md").write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: CRLF line endings (library files are LF)")


# =====================================================================================================
# check: requires and bundles
# =====================================================================================================

class CheckRequiresTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()

    def test_requires_cycle(self):
        self.practice("shell-traps-note", category="claude-md", level="global", requires=["verify-step"])
        self.assertCheckFails(self.run_lib("check"),
                              "requires cycle: guard-hook -> shell-traps-note -> verify-step -> guard-hook")

    def test_requires_unknown_entry(self):
        self.practice("extra-tip", requires=["ghost-tip"])
        self.assertCheckFails(self.run_lib("check"), "extra-tip.md: requires 'ghost-tip' is not an entry id")

    def test_requires_superseded_entry(self):
        self.practice("old-tip", status="superseded", superseded_by="shell-traps-note")
        self.practice("extra-tip", requires=["old-tip"])
        self.assertCheckFails(self.run_lib("check"),
                              "extra-tip.md: requires 'old-tip', which is superseded; "
                              "point to its replacement (shell-traps-note)")

    def test_bundle_not_complete_under_requires(self):
        self.bundle("starter-set", ["guard-hook"])
        self.assertCheckFails(self.run_lib("check"),
                              "bundles/starter-set.md: 'guard-hook' requires shell-traps-note, "
                              "which the bundle does not include")


# =====================================================================================================
# check: skill cards
# =====================================================================================================

class CheckCardTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()

    def test_bad_get_line(self):
        self.card("review-helper", get="plugin: helper-kit")
        self.assertCheckFails(self.run_lib("check"),
                              "skill-cards/review-helper.md: get 'plugin: helper-kit' must be "
                              "'plugin: <plugin>@<marketplace>'")

    def test_one_skill_on_two_current_cards(self):
        self.card("other-helper")
        self.assertCheckFails(self.run_lib("check"),
                              "skill-cards/review-helper.md: helper-kit@team-catalog skill review-setup is also "
                              "on current card 'other-helper'; one card per job")


# =====================================================================================================
# check: sharing safety
# =====================================================================================================

class CheckSharingSafetyTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()

    def plant(self, line: str) -> tuple[Path, int]:
        """A fourth practice with `line` in its Pitfalls; returns the file and that line's number."""
        path = self.practice("extra-tip", body=with_pitfall(line))
        return path, line_no(path, line)

    def test_private_term_from_config(self):
        self.sb.config(private_terms=["acmecorp"])
        _, n = self.plant("Ask the Acmecorp team first.")
        self.assertCheckFails(self.run_lib("check"),
                              f"extra-tip.md:{n}: private term 'acmecorp' (client, project, person or host name)")

    def test_users_own_name_from_home_folder(self):
        """A part of the home folder's name ('first.last' style) counts as a private term, in any case."""
        self.use_user("jorin.vakkel")
        self.clean_library()
        _, n = self.plant("Ask Vakkel before changing it.")
        self.assertCheckFails(self.run_lib("check"),
                              f"extra-tip.md:{n}: private term 'vakkel' (client, project, person or host name)")

    def test_generic_account_name_is_not_a_private_term(self):
        """A home folder named like a container or shared account ('root', 'ec2-user') is not the user's name."""
        for user in ("root", "ec2-user"):
            with self.subTest(user=user):
                self.use_user(user)
                self.clean_library()
                self.plant("Run it as the root user, from the repository root.")
                self.assertCheckPasses(self.run_lib("check"))

    def test_private_term_elsewhere_on_a_card_is_reported(self):
        """The get line is exempt, the same term in the card's body is not."""
        self.sb.config(private_terms=["acmecorp"])
        path = self.card("review-helper", get="plugin: acmecorp-kit@team-catalog skill: review-setup",
                         body=CARD_BODY + "Ask the acmecorp-kit owners for access.\n")
        n = line_no(path, "Ask the acmecorp-kit owners")
        self.assertCheckFails(self.run_lib("check"),
                              f"skill-cards/review-helper.md:{n}: private term 'acmecorp'")

    def test_absolute_path(self):
        for planted in ("/opt/sample-tool/bin/run", "D:\\work\\notes.txt"):
            with self.subTest(planted=planted):
                _, n = self.plant(f"Keep it in {planted} for now.")
                self.assertCheckFails(self.run_lib("check"),
                                      f"extra-tip.md:{n}: absolute path '{planted}' - use a placeholder")

    def test_email_address(self):
        _, n = self.plant("Write to someone@example.invalid for access.")
        self.assertCheckFails(self.run_lib("check"),
                              f"extra-tip.md:{n}: email address 'someone@example.invalid' - use a placeholder")

    def test_ipv4_address(self):
        _, n = self.plant("The build server answers on 192.0.2.10 only.")
        self.assertCheckFails(self.run_lib("check"),
                              f"extra-tip.md:{n}: IP address '192.0.2.10' - use a placeholder")

    def test_url_on_private_host(self):
        self.sb.config(private_hosts=["intra.example.invalid"])
        cases = [("https://dev.azure.com/some-org/_git/some-repo", "dev.azure.com"),
                 ("http://localhost:8080/health", "localhost:8080"),
                 ("https://build.internal/status", "build.internal"),
                 ("https://wiki.intra.example.invalid/page", "wiki.intra.example.invalid")]
        for url, host in cases:
            with self.subTest(url=url):
                _, n = self.plant(f"See {url} for details.")
                self.assertCheckFails(self.run_lib("check"), f"extra-tip.md:{n}: private/internal URL host '{host}'")

    def test_url_on_private_host_with_port(self):
        self.sb.config(private_hosts=["intra.example.invalid"])
        cases = [("https://build.internal:8443/status", "build.internal:8443"),
                 ("https://wiki.intra.example.invalid:8080/page", "wiki.intra.example.invalid:8080")]
        for url, host in cases:
            with self.subTest(url=url):
                _, n = self.plant(f"See {url} for details.")
                self.assertCheckFails(self.run_lib("check"), f"extra-tip.md:{n}: private/internal URL host '{host}'")

    def test_url_host_is_named_without_its_user_part(self):
        _, n = self.plant("Clone https://reader@dev.azure.com/org/repo for details.")
        self.assertCheckFails(self.run_lib("check"), f"extra-tip.md:{n}: private/internal URL host 'dev.azure.com'",
                              count=None)

    def test_secret_looking_assignment(self):
        _, n = self.plant("Set password = notreal123 in the env file.")
        self.assertCheckFails(self.run_lib("check"),
                              f"extra-tip.md:{n}: credential-like value 'password = notreal123' - use a placeholder")


# =====================================================================================================
# tier: baseline (the default) or advanced
# =====================================================================================================

class TierTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()  # three baseline practices: no tier field

    def test_check_accepts_both_tiers_and_none(self):
        self.practice("deep-tip", tier="advanced")
        self.practice("plain-tip", tier="baseline")
        self.assertOk(self.run_lib("check"))

    def test_check_rejects_an_unknown_tier(self):
        self.practice("deep-tip", tier="expert")
        self.assertCheckFails(self.run_lib("check"), "deep-tip.md: tier 'expert' not in ['advanced', 'baseline']")

    def test_a_baseline_practice_cannot_require_an_advanced_one(self):
        self.practice("deep-tip", tier="advanced", requires=["guard-hook"])  # advanced needing baseline: fine
        self.practice("plain-tip", requires=["deep-tip"])
        self.assertCheckFails(self.run_lib("check"), "plain-tip.md: a baseline practice requires advanced deep-tip")

    def test_index_list_matrix_deps_and_bundle_mark_advanced_practices_only(self):
        self.practice("deep-tip", tier="advanced", requires=["guard-hook"])
        self.practice("report-step", tier="advanced", requires=["deep-tip"])
        self.bundle("deep-set", ["deep-tip", "guard-hook"])
        self.assertOk(self.run_lib("index"))
        self.assertLines((self.lib / "INDEX.md").read_text(encoding="utf-8"),
                         "5 practices: 5 current, 0 retired, 0 superseded; "
                         "2 advanced (proposed only in an advanced run)",
                         "- [Deep tip](deep-tip.md) (advanced) - project, CLAUDE.md line; applies when: the project "
                         "has a CLAUDE.md; requires: guard-hook",
                         "- [Guard hook](guard-hook.md) - project, PreToolUse hook; applies when: the project has a "
                         "CLAUDE.md; requires: shell-traps-note")
        self.assertLines(self.run_lib("list").stdout,
                         "- deep-tip [workflow, project, current, advanced] verified 2.1.300 on 2026-11-01, "
                         "updated 2026-11-01: Deep tip",
                         "- guard-hook [hooks, project, current] verified 2.1.300 on 2026-11-01, updated 2026-11-01: "
                         "Guard hook")
        self.assertLines(self.run_lib("matrix").stdout, "deep-tip [current, project, advanced, updated 2026-11-01]",
                         "guard-hook [current, project, updated 2026-11-01]")
        self.assertLines(self.run_lib("deps", "report-step", "--target", "user").stdout,
                         "    - deep-tip [project, current, advanced]: MISSING",
                         "        - guard-hook [project, current]: MISSING")
        self.assertLines(self.run_lib("bundle", "deep-set", "--target", "user").stdout,
                         "2. deep-tip [project, advanced]: MISSING -> belongs in each project")


# =====================================================================================================
# check: the repository's own library
# =====================================================================================================

class RealLibraryTest(LibraryCase):

    def test_repository_library_passes_check(self):
        """library/ of this repository passes check (read only; no config.json in the sandbox)."""
        r = self.sb.run(SCRIPT, "--library", REPO / "library", "--decisions", self.dec, "check")
        self.assertCheckPasses(r)


# =====================================================================================================
# the script as a real command: exit codes and stderr
# =====================================================================================================

class CliTest(LibraryCase):

    def test_check_exit_codes(self):
        self.clean_library()
        r = self.run_cli("check")
        self.assertCheckPasses(r)
        self.practice("extra-tip", level="team")
        self.assertCheckFails(self.run_cli("check"), "extra-tip.md: level 'team' not in")

    def test_refusal_goes_to_stderr_with_exit_1(self):
        self.clean_library()
        r = self.run_cli("decide", "ghost-tip", "user", "applied")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")
        self.assertIn("No library entry or skill card with id 'ghost-tip'", r.stderr)
        self.assertFalse(self.dec.exists())


# =====================================================================================================
# index
# =====================================================================================================

class IndexTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()

    def test_index_lists_practices_bundles_and_cards(self):
        r = self.run_lib("index")
        self.assertOk(r)
        self.assertIn("(3 entries, 1 bundles, 1 skill cards)", r.stdout)
        text = (self.lib / "INDEX.md").read_text(encoding="utf-8")
        self.assertLines(
            text,
            "# Harness practice library",
            "3 practices: 3 current, 0 retired, 0 superseded",
            "- [Starter set](bundles/starter-set.md) - 3 practices; applies when: the user works on one kind of "
            "project",
            "- [Review helper](skill-cards/review-helper.md) - for: review a setup and suggest changes; "
            "get it: `plugin: helper-kit@team-catalog skill: review-setup`",
            "- [Shell traps note](shell-traps-note.md) - global, CLAUDE.md line; applies when: the project has a "
            "CLAUDE.md",
            "- [Guard hook](guard-hook.md) - project, PreToolUse hook; applies when: the project has a CLAUDE.md; "
            "requires: shell-traps-note",
            "- [Verify step](verify-step.md) - either, Stop hook; applies when: the project has a CLAUDE.md; "
            "requires: guard-hook")
        lines = text.splitlines()
        headings = ["## Bundles", "## Skill cards", "## claude-md", "## hooks", "## workflow"]
        self.assertEqual([lines.index(h) for h in headings], sorted(lines.index(h) for h in headings))

    def test_index_marks_non_current_entries_and_optional_members(self):
        self.practice("old-tip", category="claude-md", status="superseded", superseded_by="shell-traps-note")
        self.bundle("starter-set", ["verify-step", "guard-hook"], optional=["shell-traps-note"])
        self.assertOk(self.run_lib("index"))
        text = (self.lib / "INDEX.md").read_text(encoding="utf-8")
        self.assertLines(
            text,
            "4 practices: 3 current, 0 retired, 1 superseded",
            "- [Old tip](old-tip.md) **superseded** - project, CLAUDE.md line; applies when: the project has a "
            "CLAUDE.md",
            "- [Starter set](bundles/starter-set.md) - 2 practices + 1 optional; applies when: the user works on "
            "one kind of project")

    def test_second_run_is_byte_identical(self):
        """A second run gives the same bytes (INDEX.md itself is not read as an entry), LF only."""
        self.assertOk(self.run_lib("index"))
        first = (self.lib / "INDEX.md").read_bytes()
        r = self.run_lib("index")
        self.assertOk(r)
        self.assertIn("(3 entries, 1 bundles, 1 skill cards)", r.stdout)
        self.assertEqual((self.lib / "INDEX.md").read_bytes(), first)
        self.assertNotIn(b"\r", first)


# =====================================================================================================
# list
# =====================================================================================================

class ListTest(LibraryCase):

    def test_list_shows_entries_bundles_and_cards(self):
        self.clean_library()
        r = self.run_lib("list")
        self.assertOk(r)
        self.assertLines(
            r.stdout,
            "- guard-hook [hooks, project, current] verified 2.1.300 on 2026-11-01, updated 2026-11-01: Guard hook",
            "- shell-traps-note [claude-md, global, current] verified 2.1.300 on 2026-11-01, updated 2026-11-01: "
            "Shell traps note",
            "Bundles:",
            "- starter-set [current] 3 practices, verified 2.1.300: Starter set",
            "Skill cards:",
            "- review-helper [current] updated 2026-11-01: Review helper "
            "(plugin: helper-kit@team-catalog skill: review-setup)")
        self.assertIn("\n3 of 3 entries shown, 1 bundles, 1 skill cards; oldest verified-against: 2.1.300; "
                      "library: ", r.stdout)

    def test_older_than_compares_versions_as_numbers(self):
        """--older-than keeps entries verified strictly before the version; 2.1.99 is older than 2.1.100."""
        self.clean_library()
        self.practice("shell-traps-note", category="claude-md", level="global", verified_against="2.1.99")
        self.practice("guard-hook", category="hooks", requires=["shell-traps-note"], verified_against="2.1.100")
        r = self.run_lib("list", "--older-than", "2.1.100")
        self.assertOk(r)
        self.assertIn("- shell-traps-note [", r.stdout)
        self.assertNotIn("- guard-hook [", r.stdout)
        self.assertNotIn("- verify-step [", r.stdout)
        self.assertIn("\n1 of 3 entries shown, 1 bundles, 1 skill cards; oldest verified-against: 2.1.99;",
                      r.stdout)

    def test_empty_library(self):
        r = self.run_lib("list")
        self.assertOk(r)
        self.assertTrue(r.stdout.strip().startswith("Library "), r.stdout)
        self.assertTrue(r.stdout.strip().endswith(" is empty."), r.stdout)


# =====================================================================================================
# decide
# =====================================================================================================

class DecideTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()
        self.proj = self.sb.project("demo", register=False)

    def decide(self, *args, cwd: Path | None = None):
        """decide in this process, or as a real command run in `cwd`."""
        before = date.today().isoformat()
        r = self.run_cli("decide", *args, cwd=cwd) if cwd else self.run_lib("decide", *args)
        self.days = {before, date.today().isoformat()}
        return r

    def test_user_target_appends_one_line_with_the_documented_fields(self):
        r = self.decide("guard-hook", "user", "applied")
        self.assertOk(r)
        self.assertIn("Recorded: guard-hook -> user: applied", r.stdout)
        [rec] = self.decision_lines()
        self.assertEqual(set(rec), {"date", "practice", "target", "status"})
        self.assertEqual((rec["practice"], rec["target"], rec["status"]), ("guard-hook", "user", "applied"))
        self.assertIn(rec["date"], self.days)

    def test_reason_is_kept_as_text(self):
        reason = "already in place \u2014 via the user level"
        self.assertOk(self.decide("shell-traps-note", "user", "applied", "--reason", reason))
        [rec] = self.decision_lines()
        self.assertEqual(rec["reason"], reason)
        self.assertIn("\u2014", self.dec.read_text(encoding="utf-8"))

    def test_second_decision_is_appended(self):
        self.assertOk(self.decide("guard-hook", "user", "proposed"))
        self.assertOk(self.decide("guard-hook", "user", "declined", "--reason", "not needed"))
        self.assertEqual([d["status"] for d in self.decision_lines()], ["proposed", "declined"])

    def test_desktop_target(self):
        self.assertOk(self.decide("shell-traps-note", "desktop", "not-applicable"))
        [rec] = self.decision_lines()
        self.assertEqual(rec["target"], "desktop")

    def test_project_path_target_is_stored_absolute_with_forward_slashes(self):
        self.assertOk(self.decide("guard-hook", self.proj, "applied"))
        [rec] = self.decision_lines()
        self.assertEqual(rec["target"], norm(self.proj))
        self.assertNotIn("\\", rec["target"])

    def test_relative_project_path_is_resolved_from_the_working_folder(self):
        self.assertOk(self.decide("guard-hook", "demo", "applied", cwd=self.sb.projects))
        [rec] = self.decision_lines()
        self.assertTrue(os.path.isabs(rec["target"]), rec["target"])
        self.assertNotIn("\\", rec["target"])
        self.assertTrue(os.path.samefile(rec["target"], self.proj))

    @unittest.skipUnless(os.name == "nt", "drive letters are Windows only")
    def test_drive_letter_is_upper_case(self):
        given = str(self.proj)
        self.assertOk(self.decide("guard-hook", given[0].lower() + given[1:], "applied"))
        [rec] = self.decision_lines()
        self.assertEqual(rec["target"], norm(self.proj))
        self.assertTrue(rec["target"][0].isupper(), rec["target"])

    def test_skill_card_id_is_accepted(self):
        self.assertOk(self.decide("review-helper", "user", "declined", "--reason", "kept own"))
        [rec] = self.decision_lines()
        self.assertEqual((rec["practice"], rec["status"], rec["reason"]), ("review-helper", "declined", "kept own"))

    def test_refuses_unknown_id_and_bundle_id(self):
        """Only practices and skill cards take decisions; a bundle is decided member by member."""
        for pid in ("ghost-tip", "starter-set"):
            with self.subTest(pid=pid):
                r = self.decide(pid, "user", "applied")
                self.assertEqual(r.returncode, 1)
                self.assertIn(f"No library entry or skill card with id '{pid}'", r.stderr)
                self.assertFalse(self.dec.exists())

    def test_refuses_bad_status(self):
        r = self.decide("guard-hook", "user", "done")
        self.assertEqual(r.returncode, 1)
        self.assertIn("STATUS must be one of ['applied', 'declined', 'not-applicable', 'proposed']", r.stderr)
        self.assertFalse(self.dec.exists())

    def test_refuses_missing_project_folder(self):
        r = self.decide("guard-hook", self.sb.projects / "missing", "applied")
        self.assertEqual(r.returncode, 1)
        self.assertIn("TARGET must be 'user', 'desktop' or an existing project folder", r.stderr)
        self.assertFalse(self.dec.exists())

    def test_item_is_kept_with_its_spacing_tidied_and_named_in_the_message(self):
        """--item decides one use of a practice: the instruction a proposed check is for."""
        r = self.decide("guard-hook", "user", "declined", "--item", "  Never  commit .env ", "--reason", "no git")
        self.assertOk(r)
        self.assertIn("Recorded: guard-hook [Never commit .env] -> user: declined (no git)", r.stdout)
        [rec] = self.decision_lines()
        self.assertEqual((rec["practice"], rec["item"], rec["status"]), ("guard-hook", "Never commit .env", "declined"))

    def test_refuses_an_empty_item(self):
        r = self.decide("guard-hook", "user", "declined", "--item", "  ")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ITEM must not be empty", r.stderr)
        self.assertFalse(self.dec.exists())


# =====================================================================================================
# matrix
# =====================================================================================================

class MatrixTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()  # every entry and the card: updated 2026-11-01
        self.proj = norm(self.sb.project("demo", register=False))

    def test_no_decisions_yet(self):
        r = self.run_lib("matrix")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            "guard-hook [current, project, updated 2026-11-01]", "    no decisions yet",
            "review-helper [current, skill card, updated 2026-11-01]", "    no decisions yet",
            "shell-traps-note [current, global, updated 2026-11-01]", "    no decisions yet",
            "verify-step [current, either, updated 2026-11-01]", "    no decisions yet"])

    def test_latest_decision_wins(self):
        self.decisions(("shell-traps-note", "user", "applied", "2026-11-02"),
                       ("shell-traps-note", "user", "declined", "2026-11-03", "not needed"))
        r = self.run_lib("matrix")
        self.assertOk(r)
        self.assertLines(r.stdout, "    user: declined 2026-11-03 (not needed)")
        self.assertNotIn("user: applied", r.stdout)

    def test_revised_when_entry_updated_after_applied_or_declined(self):
        """REVISED: the entry's `updated` is newer than an applied or declined decision; not for
        not-applicable or proposed, nor for a decision taken after the update."""
        self.decisions(("review-helper", "user", "applied", "2026-10-15"),
                       ("shell-traps-note", "user", "declined", "2026-10-15"),
                       ("shell-traps-note", "desktop", "applied", "2026-11-02"),
                       ("verify-step", "user", "not-applicable", "2026-10-15"),
                       ("guard-hook", "user", "proposed", "2026-10-15"))
        r = self.run_lib("matrix")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            "guard-hook [current, project, updated 2026-11-01]",
            "    user: proposed 2026-10-15",
            "review-helper [current, skill card, updated 2026-11-01]",
            "    user: applied 2026-10-15  REVISED since this decision",
            "shell-traps-note [current, global, updated 2026-11-01]",
            "    desktop: applied 2026-11-02",
            "    user: declined 2026-10-15  REVISED since this decision",
            "verify-step [current, either, updated 2026-11-01]",
            "    user: not-applicable 2026-10-15"])

    def test_revised_option_shows_only_revised_decisions(self):
        self.decisions(("review-helper", "user", "applied", "2026-10-15"),
                       ("shell-traps-note", "user", "declined", "2026-10-15"),
                       ("shell-traps-note", "desktop", "applied", "2026-11-02"),
                       ("guard-hook", "user", "proposed", "2026-10-15"))
        r = self.run_lib("matrix", "--revised")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            "review-helper [current, skill card, updated 2026-11-01]",
            "    user: applied 2026-10-15  REVISED since this decision",
            "shell-traps-note [current, global, updated 2026-11-01]",
            "    user: declined 2026-10-15  REVISED since this decision"])

    def test_revised_option_with_nothing_revised(self):
        self.decisions(("guard-hook", "user", "applied", "2026-11-02"))
        r = self.run_lib("matrix", "--revised")
        self.assertOk(r)
        self.assertEqual(r.stdout.strip(), "Nothing to show.")

    def test_target_option_shows_only_that_target(self):
        self.decisions(("shell-traps-note", "user", "applied", "2026-11-02"),
                       ("shell-traps-note", "desktop", "declined", "2026-11-02"),
                       ("guard-hook", self.proj, "applied", "2026-11-02"))
        r = self.run_lib("matrix", "--target", "desktop")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            "guard-hook [current, project, updated 2026-11-01]", "    no decisions yet",
            "review-helper [current, skill card, updated 2026-11-01]", "    no decisions yet",
            "shell-traps-note [current, global, updated 2026-11-01]", "    desktop: declined 2026-11-02",
            "verify-step [current, either, updated 2026-11-01]", "    no decisions yet"])

    def test_target_option_takes_a_project_path(self):
        self.decisions(("guard-hook", self.proj, "declined", "2026-11-02"),
                       ("guard-hook", "user", "applied", "2026-11-02"))
        r = self.run_lib("matrix", "--target", self.sb.projects / "demo")
        self.assertOk(r)
        self.assertLines(r.stdout, f"    {self.proj}: declined 2026-11-02")
        self.assertNotIn("user:", r.stdout)

    def test_requires_unmet_until_met_via_user_level(self):
        """An applied practice whose requirements (also indirect ones) the target lacks is flagged; a global
        requirement applied at user level counts as met."""
        self.decisions(("guard-hook", self.proj, "applied", "2026-11-05"),
                       ("verify-step", self.proj, "applied", "2026-11-05"))
        r = self.run_lib("matrix", "--target", self.proj)
        self.assertOk(r)
        unmet = f"    {self.proj}: applied 2026-11-05  REQUIRES UNMET: shell-traps-note"
        self.assertEqual(r.stdout.splitlines().count(unmet), 2, r.stdout)

        self.decisions(("shell-traps-note", "user", "applied", "2026-11-05"))
        r = self.run_lib("matrix", "--target", self.proj)
        self.assertOk(r)
        self.assertNotIn("REQUIRES UNMET", r.stdout)
        self.assertEqual(r.stdout.splitlines().count(f"    {self.proj}: applied 2026-11-05"), 2, r.stdout)

    def test_item_decisions_show_apart_and_never_decide_the_practice(self):
        """One decision per item (case and spacing ignored, the latest wins), flagged REVISED and REQUIRES UNMET like
        any other; none of them counts as a decision on the practice for that target."""
        with self.dec.open("a", encoding="utf-8", newline="\n") as f:
            for day, item, status in (("2026-10-15", "LF line endings", "declined"),
                                      ("2026-11-03", "Run the tests", "applied"),
                                      ("2026-11-04", "lf  LINE endings", "applied")):
                f.write(json.dumps({"date": day, "practice": "guard-hook", "target": "user", "status": status,
                                    "item": item}) + "\n")
            f.write(json.dumps({"date": "2026-10-15", "practice": "shell-traps-note", "target": "user",
                                "status": "declined", "item": "Detect newlines"}) + "\n")
        r = self.run_lib("matrix", "--target", "user")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            "guard-hook [current, project, updated 2026-11-01]",
            "    user [lf LINE endings]: applied 2026-11-04  REQUIRES UNMET: shell-traps-note",
            "    user [Run the tests]: applied 2026-11-03  REQUIRES UNMET: shell-traps-note",
            "review-helper [current, skill card, updated 2026-11-01]", "    no decisions yet",
            "shell-traps-note [current, global, updated 2026-11-01]",
            "    user [Detect newlines]: declined 2026-10-15  REVISED since this decision",
            "verify-step [current, either, updated 2026-11-01]", "    no decisions yet"])
        r = self.run_lib("deps", "guard-hook", "--target", "user")
        self.assertOk(r)
        self.assertIn("guard-hook for user: not applied", r.stdout)


# =====================================================================================================
# deps
# =====================================================================================================

class DepsTest(LibraryCase):
    VIA_USER = "(only for this user; teammates need their own)"

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()
        self.proj = norm(self.sb.project("demo", register=False))

    def test_met_directly_and_via_user_level_for_a_global_requirement(self):
        self.decisions(("guard-hook", self.proj, "applied", "2026-11-02"),
                       ("shell-traps-note", "user", "applied", "2026-11-03"))
        r = self.run_lib("deps", "verify-step", "--target", self.proj)
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            f"verify-step for {self.proj}: not applied",
            "    - guard-hook [project, current]: applied at target 2026-11-02",
            f"        - shell-traps-note [global, current]: via user level 2026-11-03 {self.VIA_USER}"])

    def test_met_via_user_level_for_an_either_requirement(self):
        self.practice("report-step", requires=["verify-step"])
        self.decisions(("verify-step", "user", "applied", "2026-11-02"))
        r = self.run_lib("deps", "report-step", "--target", self.proj)
        self.assertOk(r)
        self.assertLines(r.stdout, f"    - verify-step [either, current]: via user level 2026-11-02 {self.VIA_USER}")

    def test_project_requirement_is_not_met_via_user_level(self):
        self.decisions(("guard-hook", "user", "applied", "2026-11-02"))
        r = self.run_lib("deps", "verify-step", "--target", self.proj)
        self.assertOk(r)
        self.assertLines(r.stdout, "    - guard-hook [project, current]: MISSING",
                         "        - shell-traps-note [global, current]: MISSING")

    def test_missing_shows_the_latest_decision(self):
        self.decisions(("guard-hook", self.proj, "declined", "2026-11-04", "uses another guard"))
        r = self.run_lib("deps", "verify-step", "--target", self.proj)
        self.assertOk(r)
        self.assertLines(r.stdout,
                         "    - guard-hook [project, current]: MISSING (declined 2026-11-04: uses another guard)")

    def test_unknown_requirement(self):
        self.practice("extra-tip", requires=["ghost-tip"])
        r = self.run_lib("deps", "extra-tip", "--target", "user")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), ["extra-tip for user: not applied", "    - ghost-tip: UNKNOWN entry"])

    def test_entry_without_requires(self):
        self.decisions(("shell-traps-note", "user", "applied", "2026-11-02"))
        r = self.run_lib("deps", "shell-traps-note", "--target", "user")
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), ["shell-traps-note for user: applied at target 2026-11-02",
                                                 "    requires nothing"])

    def test_unknown_id(self):
        r = self.run_lib("deps", "ghost-tip", "--target", "user")
        self.assertEqual(r.returncode, 1)
        self.assertIn("No library entry with id 'ghost-tip'", r.stderr)


# =====================================================================================================
# bundle
# =====================================================================================================

class BundleTest(LibraryCase):

    def setUp(self) -> None:
        super().setUp()
        self.clean_library()  # starter-set lists verify-step, guard-hook, shell-traps-note
        self.proj = norm(self.sb.project("demo", register=False))

    def test_members_in_apply_order_with_where_missing_ones_belong(self):
        r = self.run_lib("bundle", "starter-set", "--target", self.proj)
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            f"starter-set for {self.proj}: 0 of 3 in place [current]: Starter set",
            "1. shell-traps-note [global]: MISSING -> belongs at user level",
            "2. guard-hook [project]: MISSING",
            "3. verify-step [either]: MISSING"])

    def test_counts_members_in_place_directly_or_via_user_level(self):
        self.decisions(("shell-traps-note", "user", "applied", "2026-11-02"),
                       ("guard-hook", self.proj, "applied", "2026-11-02"),
                       ("verify-step", self.proj, "declined", "2026-11-03", "later"))
        r = self.run_lib("bundle", "starter-set", "--target", self.proj)
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines(), [
            f"starter-set for {self.proj}: 2 of 3 in place [current]: Starter set",
            "1. shell-traps-note [global]: via user level 2026-11-02 (only for this user; teammates need their own)",
            "2. guard-hook [project]: applied at target 2026-11-02",
            "3. verify-step [either]: MISSING (declined 2026-11-03: later)"])

    def test_user_target_points_project_members_to_each_project(self):
        r = self.run_lib("bundle", "starter-set", "--target", "user")
        self.assertOk(r)
        self.assertLines(r.stdout, "1. shell-traps-note [global]: MISSING",
                         "2. guard-hook [project]: MISSING -> belongs in each project")

    def test_optional_members_are_marked_and_ordered_too(self):
        self.bundle("starter-set", ["guard-hook", "shell-traps-note"], optional=["verify-step"])
        r = self.run_lib("bundle", "starter-set", "--target", self.proj)
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines()[1:], [
            "1. shell-traps-note [global]: MISSING -> belongs at user level",
            "2. guard-hook [project]: MISSING",
            "3. verify-step [either, optional]: MISSING"])

    def test_members_without_requires_keep_their_listed_order(self):
        self.practice("zeta-tip")
        self.practice("alpha-tip")
        self.bundle("loose-set", ["zeta-tip", "alpha-tip"])
        r = self.run_lib("bundle", "loose-set", "--target", self.proj)
        self.assertOk(r)
        self.assertEqual(r.stdout.splitlines()[1:], ["1. zeta-tip [project]: MISSING",
                                                     "2. alpha-tip [project]: MISSING"])

    def test_unknown_bundle(self):
        r = self.run_lib("bundle", "ghost-set", "--target", "user")
        self.assertEqual(r.returncode, 1)
        self.assertIn("No bundle with id 'ghost-set'", r.stderr)


# =====================================================================================================
# parsing helpers, imported in the sandbox
# =====================================================================================================

class ParsingTest(LibraryCase):

    def test_as_list_reads_the_three_list_forms(self):
        with self.sb.import_script(SCRIPT) as lib:
            self.assertEqual(lib.as_list("[a, 'b', \"c\"]"), ["a", "b", "c"])
            self.assertEqual(lib.as_list("single-id"), ["single-id"])
            self.assertEqual(lib.as_list("- a\n- b"), ["a", "b"])
            self.assertEqual(lib.as_list(""), [])
            self.assertEqual(lib.as_list(None), [])

    def test_frontmatter_strips_quotes_joins_lists_and_accepts_crlf(self):
        text = "---\r\nid: some-id\r\ntitle: \"A quoted title\"\r\nrequires:\r\n  - a\r\n  - b\r\n---\r\nbody\r\n"
        with self.sb.import_script(SCRIPT) as lib:
            fm, _ = lib.frontmatter(text)
            self.assertEqual(fm["id"], "some-id")
            self.assertEqual(fm["title"], "A quoted title")
            self.assertEqual(lib.as_list(fm["requires"]), ["a", "b"])
            self.assertEqual(lib.frontmatter("no frontmatter here\n"), ({}, 0))


if __name__ == "__main__":
    unittest.main()
