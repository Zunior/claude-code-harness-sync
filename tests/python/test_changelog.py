"""Tests for skills/scan-and-repair/changelog.py, run in-process in the sandbox (support.py).

No test can reach the network: urllib.request.urlopen raises in every test, and the tests that run main() also
replace the module's fetch() (it returns the saved excerpt in fixtures/changelog/) and installed_version().

The excerpt follows the real changelog's format (newest version first, "## <version>" headings, "- " lines); its
lines are written for the filter's cases: harness changes, fixes, "Improved" lines and noise surfaces.

    python -m unittest discover -s tests/python -p "test_changelog.py"
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import unittest
import urllib.error
from datetime import date, datetime
from unittest import mock

from support import FIXTURES, HARNESS_SYNC, SandboxCase

CHANGELOG = HARNESS_SYNC / "changelog.py"
EXCERPT_TEXT = (FIXTURES / "changelog" / "CHANGELOG-excerpt.md").read_text(encoding="utf-8")
NEWEST_FIRST = [f"2.1.{n}" for n in range(12, 0, -1)]
INSTALLED = "2.1.12 (Claude Code)"

# The lines of 2.1.12 to 2.1.9 in the excerpt, by what the default filter does with them.
KEPT = [
    "- Added `paths` frontmatter to rules in `.claude/rules/`, so a rule loads only for matching files",
    "- Hooks: Added the `SessionEnd` hook event",
    "- [VSCode] Added skills to the slash command menu",
    "- New `/loop` command to run a prompt on an interval",
    "- Removed the deprecated `includeCoAuthoredBy` setting from settings.json; use `attribution` instead",
]
DROPPED = {
    "fix": "- Fixed hooks not firing after `/clear`",
    "improvement": "- Improved skill loading speed in large repositories",
    "self-hosted runners": "- Added support for self-hosted runners in plugin marketplaces",
    "not about the harness": "- Added a new color theme for the terminal",
    "OpenTelemetry": "- Added OpenTelemetry metrics for hook runs",
    "fix about settings": "- Fixed a crash when settings.json is empty",
    "Bedrock": "- Bedrock: Added a region option for MCP servers",
}


class FixedDate(date):
    """date with a fixed today(), for --mark."""

    @classmethod
    def today(cls):
        return cls(2026, 3, 4)


def headings(out: str) -> list[str]:
    return re.findall(r"^## (\S+)", out, re.M)


class ChangelogCase(SandboxCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch("urllib.request.urlopen",
                             side_effect=urllib.error.URLError("network access is cut in the tests"))
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)
        self.state_file = self.sb.data / "state.json"
        self.cache = self.sb.claude / "cache" / "changelog.md"

    @contextlib.contextmanager
    def changelog(self, text: str | None = EXCERPT_TEXT):
        """The module imported in the sandbox, installed_version() fixed and fetch() returning `text`
        (None keeps the real fetch, which meets the failing urlopen)."""
        with contextlib.ExitStack() as stack:
            mod = stack.enter_context(self.sb.import_script(CHANGELOG))
            stack.enter_context(mock.patch.object(mod, "installed_version", return_value=INSTALLED))
            if text is not None:
                stack.enter_context(mock.patch.object(mod, "fetch", return_value=(text, "saved excerpt")))
            yield mod

    def run_main(self, mod, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["changelog.py", *args]), contextlib.redirect_stdout(out):
            code = mod.main()
        return code, out.getvalue()

    def main_output(self, *args: str) -> str:
        with self.changelog() as mod:
            code, out = self.run_main(mod, *args)
        self.assertEqual(code, 0, out)
        return out


class ParseTests(ChangelogCase):
    def test_parse_reads_every_version_newest_first_with_its_lines(self):
        with self.changelog() as mod:
            versions = mod.parse(EXCERPT_TEXT)
        self.assertEqual([v for v, _ in versions], NEWEST_FIRST)
        self.assertEqual(dict(versions)["2.1.9"], [
            "- New `/loop` command to run a prompt on an interval",
            "- Removed the deprecated `includeCoAuthoredBy` setting from settings.json; use `attribution` instead",
            "- Bedrock: Added a region option for MCP servers",
        ])
        self.assertNotIn("# Changelog", [line for _, lines in versions for line in lines])

    def test_parse_accepts_a_v_prefix_and_skips_text_before_the_first_version_and_blank_lines(self):
        text = "Intro line\n- Added a skill before any version\n## v3.0.1 (2026-01-02)\n- Added x   \n\n" \
               "  - nested line\n## 3.0\n"
        with self.changelog() as mod:
            self.assertEqual(mod.parse(text), [("3.0.1", ["- Added x", "  - nested line"]), ("3.0", [])])

    def test_main_stops_when_the_text_has_no_version_headings(self):
        with self.changelog("# Changelog\n\nNothing here yet.\n") as mod, \
                self.assertRaises(SystemExit) as cm:
            self.run_main(mod, "--last", "3")
        self.assertIn("No '## <version>' headings found", str(cm.exception.code))


class FilterTests(ChangelogCase):
    def test_filter_keeps_harness_changes_and_drops_fixes_improvements_and_noise(self):
        out = self.main_output("--since", "2.1.8")
        self.assertIn("Showing versions after 2.1.8: 4 versions, 5 lines "
                      "(7 fixes/unrelated lines hidden; --all shows them)", out)
        for line in KEPT:
            self.assertIn(line + "\n", out)
        for why, line in DROPPED.items():
            with self.subTest(dropped=why):
                self.assertNotIn(line, out)
        self.assertIn("## 2.1.12  (2 other lines hidden)", out)
        self.assertIn("## 2.1.9  (1 other lines hidden)", out)

    def test_filter_leaves_out_a_version_with_nothing_to_show(self):
        out = self.main_output("--since", "2.1.3")  # 2.1.8, 2.1.6 and 2.1.4 hold only fixes or improvements
        self.assertEqual(headings(out), ["2.1.12", "2.1.11", "2.1.10", "2.1.9", "2.1.7", "2.1.5"])

    def test_all_prints_every_line_of_the_range(self):
        out = self.main_output("--since", "2.1.8", "--all")
        self.assertIn("Showing versions after 2.1.8: 4 versions, 12 lines\n", out)
        for line in KEPT + list(DROPPED.values()):
            self.assertIn(line + "\n", out)
        self.assertNotIn("hidden", out)

    def test_grep_keeps_only_matching_lines_of_the_filtered_ones(self):
        out = self.main_output("--since", "2.1.8", "--grep", "rules?")
        self.assertIn("4 versions, 1 lines (11 fixes/unrelated lines hidden", out)
        self.assertIn(KEPT[0], out)
        self.assertEqual(headings(out), ["2.1.12"])

    def test_grep_with_all_searches_every_line_ignoring_case(self):
        out = self.main_output("--since", "2.1.8", "--all", "--grep", "FIXED")
        self.assertIn("4 versions, 2 lines\n", out)
        self.assertIn(DROPPED["fix"], out)
        self.assertIn(DROPPED["fix about settings"], out)
        for line in KEPT:
            self.assertNotIn(line, out)

    def test_an_invalid_grep_stops_with_a_message(self):
        with self.changelog() as mod, self.assertRaises(SystemExit) as cm:
            self.run_main(mod, "--grep", "(")
        self.assertIn("--grep is not a valid regex", str(cm.exception.code))


class RangeTests(ChangelogCase):
    def write_state(self, **values) -> None:
        self.sb.write_json(self.state_file, values)

    def test_since_compares_versions_as_numbers(self):
        out = self.main_output("--since", "2.1.9", "--all")
        self.assertIn("Showing versions after 2.1.9: 3 versions", out)
        self.assertEqual(headings(out), ["2.1.12", "2.1.11", "2.1.10"])

    def test_default_range_starts_after_the_version_in_state_json(self):
        self.write_state(last_changelog_version="2.1.10", last_run="2026-11-30")
        out = self.main_output()
        self.assertIn(f"Newest in changelog: 2.1.12 | installed: {INSTALLED} | last run: 2026-11-30 at 2.1.10", out)
        self.assertIn("Showing versions after 2.1.10: 2 versions, 2 lines (4 fixes/unrelated lines hidden", out)
        self.assertEqual(headings(out), ["2.1.12", "2.1.11"])

    def test_since_option_wins_over_the_version_in_state_json(self):
        self.write_state(last_changelog_version="2.1.11", last_run="2026-11-30")
        out = self.main_output("--since", "2.1.10", "--all")
        self.assertEqual(headings(out), ["2.1.12", "2.1.11"])

    def test_last_takes_the_newest_versions_and_ignores_state_json(self):
        self.write_state(last_changelog_version="2.1.11", last_run="2026-11-30")
        out = self.main_output("--last", "3", "--all")
        self.assertIn("Showing newest 3 versions: 3 versions", out)
        self.assertEqual(headings(out), ["2.1.12", "2.1.11", "2.1.10"])

    def test_first_run_shows_the_newest_ten_versions(self):
        self.assertFalse(self.state_file.exists())
        out = self.main_output("--all")
        self.assertIn("| last run: never at -", out)
        self.assertIn("Showing newest 10 versions (no earlier run recorded): 10 versions", out)
        self.assertEqual(headings(out), NEWEST_FIRST[:10])

    def test_nothing_newer_than_the_recorded_version(self):
        self.write_state(last_changelog_version="2.1.12", last_run="2026-12-01")
        out = self.main_output()
        self.assertTrue(out.rstrip().endswith("Nothing newer than 2.1.12."), out)
        self.assertEqual(headings(out), [])


class MarkTests(ChangelogCase):
    @contextlib.contextmanager
    def marking(self):
        """The module with today() fixed; --mark must not download anything."""
        with self.changelog(None) as mod, mock.patch.object(mod, "date", FixedDate), \
                mock.patch.object(mod, "fetch", side_effect=AssertionError("--mark must not fetch")):
            yield mod

    def test_mark_records_the_version_and_today_and_keeps_the_other_keys(self):
        others = {"selection": {"recorded": "2026-02-01T09:00", "projects": ["projects/alpha"]},
                  "snapshot": {"recorded": "2026-02-01T09:30", "levels": {"user": {}, "desktop": {}}}}
        self.sb.write_json(self.state_file, {**others, "last_run": "2026-02-01", "last_changelog_version": "2.1.1"})
        with self.marking() as mod:
            code, out = self.run_main(mod, "--mark", "2.1.12")
        self.assertEqual(code, 0)
        self.assertIn("Recorded 2.1.12 (2026-03-04) in ", out)
        self.assertEqual(self.sb.read_json(self.state_file),
                         {**others, "last_run": "2026-03-04", "last_changelog_version": "2.1.12"})

    def test_mark_creates_state_json_when_there_is_none(self):
        with self.marking() as mod:
            code, _ = self.run_main(mod, "--mark", "2.1.5")
        self.assertEqual(code, 0)
        self.assertEqual(self.sb.read_json(self.state_file),
                         {"last_changelog_version": "2.1.5", "last_run": "2026-03-04"})

    def test_mark_writes_state_json_with_lf_line_endings(self):
        with self.marking() as mod:
            code, _ = self.run_main(mod, "--mark", "2.1.5")
        self.assertEqual(code, 0)
        self.assertNotIn(b"\r", self.state_file.read_bytes())

    def test_mark_refuses_a_state_json_that_is_not_valid_json(self):
        broken = b'{"snapshot": {"levels": \n'
        self.state_file.write_bytes(broken)
        with self.marking() as mod, self.assertRaises(SystemExit) as cm:
            self.run_main(mod, "--mark", "2.1.12")
        self.assertIn("is not valid JSON", str(cm.exception.code))
        self.assertEqual(self.state_file.read_bytes(), broken)

    def test_mark_refuses_a_malformed_version(self):
        with self.marking() as mod, self.assertRaises(SystemExit) as cm:
            self.run_main(mod, "--mark", "v2.1")
        self.assertIn("--mark expects a version like", str(cm.exception.code))
        self.assertFalse(self.state_file.exists())


class FetchTests(ChangelogCase):
    def write_cache(self, text: str, day: datetime) -> None:
        self.sb.write(self.cache, text)
        os.utime(self.cache, (day.timestamp(), day.timestamp()))

    def test_fetch_returns_the_download_when_it_works(self):
        self.write_cache("## 0.0.1\n- Added an old cached line\n", datetime(2026, 1, 15, 12, 0))
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = EXCERPT_TEXT.encode("utf-8")
        self.urlopen.side_effect = None
        self.urlopen.return_value = response
        with self.sb.import_script(CHANGELOG) as mod:
            self.assertEqual(mod.fetch(), (EXCERPT_TEXT, "GitHub (live)"))
            self.assertEqual(self.urlopen.call_args.args[0].full_url, mod.URL)

    def test_fetch_falls_back_to_the_cache_and_says_how_old_it_is(self):
        self.write_cache(EXCERPT_TEXT, datetime(2026, 1, 15, 12, 0))
        with self.sb.import_script(CHANGELOG) as mod:
            text, source = mod.fetch()
        self.urlopen.assert_called_once()
        self.assertEqual(text, EXCERPT_TEXT)
        self.assertTrue(source.startswith("LOCAL CACHE from 2026-01-15 - live fetch failed (URLError); "
                                          "newer releases are missing"), source)

    def test_fetch_without_a_cache_stops_naming_the_url_and_the_cache(self):
        with self.sb.import_script(CHANGELOG) as mod, self.assertRaises(SystemExit) as cm:
            mod.fetch()
        message = str(cm.exception.code)
        self.assertIn("Could not fetch https://raw.githubusercontent.com/", message)
        self.assertIn("there is no local cache at", message)
        self.assertIn("changelog.md", message)

    def test_main_names_the_cache_as_its_source(self):
        self.write_cache(EXCERPT_TEXT, datetime(2026, 1, 15, 12, 0))
        with self.changelog(None) as mod:
            code, out = self.run_main(mod, "--last", "1")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Source: LOCAL CACHE from 2026-01-15 - live fetch failed (URLError)"), out)
        self.assertEqual(headings(out), ["2.1.12"])


if __name__ == "__main__":
    unittest.main()
