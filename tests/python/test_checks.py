"""Tests for skills/scan-and-repair/checks.py: the instructions and the checks behind them, per place.

Like security.py, it must never print a value: every fake secret here is made at run time from random characters,
and no assertion message quotes one.

Run from the repository root:

    python -m unittest discover -s tests/python -p "test_checks.py"
"""
from __future__ import annotations

import json
import os
import re
import secrets
import string
import unittest
from pathlib import Path

import support

CHECKS = support.HARNESS_SYNC / "checks.py"
INVENTORY = support.HARNESS_SYNC / "inventory.py"
ON_WINDOWS = os.name == "nt"


def rand(n: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits
    while True:
        s = "".join(secrets.choice(alphabet) for _ in range(n))
        if any(c.isdigit() for c in s) and any(c.isalpha() for c in s):
            return s


def memory_dir(sb: support.Sandbox, root: Path) -> Path:
    """A project's auto-memory folder, named the way Claude Code (and inventory.encode_project) names it."""
    return sb.claude / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(str(root))) / "memory"


class ChecksCase(support.SandboxCase):

    def setUp(self) -> None:
        super().setUp()
        self.sb.config(exclude=[])  # the sandbox sits under AppData on Windows: see support.py
        self.secrets: list[str] = []
        # The hooks below start with `python`: found here, whatever the machine that runs the tests calls it.
        self.fake_program(self.sb.root / "bin", "python")
        self.sb.env["PATH"] = os.pathsep.join([str(self.sb.root / "bin"), self.sb.env.get("PATH", "")])

    def plant(self) -> str:
        value = rand()
        self.secrets.append(value)
        return value

    def run_script(self, script: Path, *args, code: int = 0):
        # Keep git from finding a repository above the sandbox, whatever machine runs the tests.
        ceiling = os.pathsep.join(dict.fromkeys([str(self.sb.root), str(self.sb.root.resolve())]))
        r = self.sb.run(script, *args, extra_env={"GIT_CEILING_DIRECTORIES": ceiling})
        self.assertEqual(r.returncode, code, self.scrub(f"{script.name} {' '.join(map(str, args))}:\n"
                                                        f"{r.stdout[-1500:]}\n{r.stderr[-1500:]}"))
        self.assertNoValue(r.stdout + r.stderr, f"{script.name} {' '.join(map(str, args))}")
        return r

    def scrub(self, text: str) -> str:
        for v in self.secrets:
            text = text.replace(v, "<planted>")
        return text

    def assertNoValue(self, out: str, what: str) -> None:
        for i, v in enumerate(self.secrets, 1):
            self.assertFalse(any(v[j:j + 8] in out for j in range(len(v) - 7)),
                             f"{what} printed (part of) planted value {i}")

    def data(self, *args) -> dict:
        return json.loads(self.run_script(CHECKS, "--json", *args).stdout)

    def place(self, data: dict, root: Path | None = None) -> dict:
        for p in data["places"]:
            if (root is None and p["place"] == "user") or (root is not None and p["place"] != "user"
                                                            and os.path.samefile(p["place"], root)):
                return p
        self.fail(f"no place {root or 'user'} in {[p['place'] for p in data['places']]}")

    def hooks(self, place: dict) -> dict[str, dict]:
        """The place's hooks by the script or text they run."""
        return {c["runs"]: c for c in place["checks"] if c["kind"] == "hook"}


class ChecksTest(ChecksCase):

    def test_every_kind_of_check_with_what_it_can_do_and_why_it_may_not_run(self):
        token, login = self.plant(), self.plant()
        self.sb.write(".claude/hooks/guard.py", "print('ok')\n")
        self.sb.write(".claude/hooks/crlf.py", "print('ok')\n")
        hook = lambda matcher, h: {"matcher": matcher, "hooks": [h]}  # noqa: E731
        self.sb.write_json(".claude/settings.json", {
            "permissions": {"allow": ["Bash(ls:*)"], "deny": ["Read(./.env)"], "ask": ["Bash(git push:*)"]},
            "sandbox": {"enabled": True},
            "hooks": {
                "PreToolUse": [
                    hook("Bash|PowerShell", {"type": "command", "command": "python ~/.claude/hooks/guard.py",
                                             "onFailure": "block"}),
                    hook("Bash", {"type": "command", "command": f"python ~/.claude/hooks/gone.py --token {token}"})],
                "PostToolUse": [hook("Edit|Write", {"type": "command", "command": "python ~/.claude/hooks/crlf.py"})],
                "Stop": [hook("", {"type": "prompt", "prompt": "Check that the tests ran after the last edit."})],
                "SessionStart": [hook("", {"type": "command", "command": "echo hello"})],
                "UserPromptSubmit": [hook("", {"type": "http",
                                               "url": f"https://hooks:{login}@hooks.example.invalid/prompt"})],
            }})
        self.sb.write(".claude/agents/reviewer.md", "---\nname: reviewer\ndescription: Reviews a finished diff "
                                                    "against the plan\n---\nBody.\n")
        self.sb.write(".claude/agents/writer.md", "---\nname: writer\ndescription: Writes release notes\n---\nBody.\n")

        user = self.place(self.data())
        hooks = self.hooks(user)

        guard = hooks["guard.py"]
        self.assertEqual((guard["event"], guard["acts"], guard["decided_by"], guard["may_not_run"]),
                         ("PreToolUse", "can block the tool call", "a program", []))
        self.assertEqual((guard["where"], guard["sharing"], guard["file"]),
                         ("your user settings", "personal", "~/.claude/settings.json"))
        self.assertIsInstance(guard["line"], int)

        gone = hooks["gone.py"]
        self.assertIn("fails open: a crash or a timeout lets the action through", gone["may_not_run"])
        self.assertIn("its script is missing", gone["may_not_run"])
        self.assertEqual(any(n.startswith("Bash only") for n in gone["may_not_run"]), ON_WINDOWS)

        self.assertEqual(hooks["crlf.py"]["acts"], "tells Claude after the tool ran")
        stop = next(c for c in hooks.values() if c["event"] == "Stop")
        self.assertEqual((stop["type"], stop["decided_by"], stop["acts"]),
                         ("prompt", "Claude", "can send the turn back"))
        self.assertEqual(hooks["echo hello"]["acts"], "runs at SessionStart: not a check")
        web = next(c for c in hooks.values() if c["event"] == "UserPromptSubmit")
        self.assertEqual((web["type"], web["decided_by"]), ("http", "a program"))
        self.assertNotIn("its script is missing", web["may_not_run"])

        rules = {c["rule"]: c for c in user["checks"] if c["kind"] == "rule"}
        self.assertEqual(set(rules), {"Read(./.env)", "Bash(git push:*)"})  # allow rules are no checks
        self.assertEqual((rules["Read(./.env)"]["list"], rules["Read(./.env)"]["acts"]), ("deny", "blocks"))
        self.assertEqual(rules["Bash(git push:*)"]["acts"], "asks the user first")
        [sandbox] = [c for c in user["checks"] if c["kind"] == "sandbox"]
        self.assertEqual(sandbox["may_not_run"], ["needs WSL2 on Windows"] if ON_WINDOWS else [])
        agents = [c["name"] for c in user["checks"] if c["kind"] == "agent"]
        self.assertEqual(agents, ["reviewer"])

        text = self.run_script(CHECKS).stdout
        self.assertIn("## User level", text)
        self.assertIn("- hook PreToolUse[Bash|PowerShell] guard.py (your user settings, personal, "
                      "~/.claude/settings.json:", text)
        self.assertIn("deny rule Read(./.env)", text)

    def test_a_hook_whose_program_is_not_on_this_computer_may_not_run(self):
        self.sb.write(".claude/hooks/lint.py", "print('ok')\n")
        self.sb.write(".claude/hooks/format.py", "print('ok')\n")
        self.sb.write_json(".claude/settings.json", {"hooks": {"PostToolUse": [{"matcher": "Edit|Write", "hooks": [
            {"type": "command", "command": "no-such-python-here ~/.claude/hooks/lint.py"},
            {"type": "command", "command": "python ~/.claude/hooks/format.py"}]}]}})
        hooks = self.hooks(self.place(self.data()))
        self.assertEqual(hooks["lint.py"]["may_not_run"],
                         ["its program `no-such-python-here` isn't found on this computer, so the hook can't start"])
        self.assertEqual(hooks["format.py"]["may_not_run"], [])
        self.assertIn("; may not run: its program `no-such-python-here` isn't found", self.run_script(CHECKS).stdout)

    @unittest.skipUnless(ON_WINDOWS, "the PowerShell tool is Windows only")
    def test_a_bash_only_hook_with_the_same_script_for_powershell_is_no_gap(self):
        self.sb.write(".claude/hooks/log.py", "print('ok')\n")
        self.sb.write(".claude/hooks/lone.py", "print('ok')\n")
        cmd = {"type": "command", "command": "python ~/.claude/hooks/log.py"}
        self.sb.write_json(".claude/settings.json", {"hooks": {"PostToolUse": [
            {"matcher": "Bash", "hooks": [cmd]}, {"matcher": "PowerShell", "hooks": [cmd]},
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "python ~/.claude/hooks/lone.py"}]}]}})
        checks = [c for c in self.place(self.data())["checks"] if c["kind"] == "hook"]
        notes = {(c["runs"], c["matcher"]): c["may_not_run"] for c in checks}
        self.assertEqual(notes[("log.py", "Bash")], [])
        self.assertEqual(notes[("lone.py", "Bash")],
                         ["Bash only: on Windows Claude also runs commands through PowerShell"])

    def test_instructions_are_whole_rules_with_the_kinds_of_check_they_suggest(self):
        key = self.plant()
        self.sb.write(".claude/CLAUDE.md", "\n".join([
            "# Rules",                                                   # 1
            "- Keep files UTF-8 with LF line",                           # 2
            "  endings.",                                                # 3
            "- Write clear names for things.",                           # 4
            f"- Never commit `.env` files; API_KEY={key} stays local.",  # 5
            "",                                                          # 6
            "Run the tests before saying",                               # 7
            "done.",                                                     # 8
            "",                                                          # 9
            "```bash",                                                   # 10
            "git push --force   # never in a session",                   # 11
            "```",                                                       # 12
            "<!-- never commit this comment -->",                        # 13
            "| Never push to main | ask first |",                        # 14
            "",                                                          # 15
            "@rules-extra.md",                                           # 16
            ""]))
        self.sb.write(".claude/rules-extra.md", "Update CURRENT_SKILL.md whenever you change a skill.\n")
        self.sb.write(".claude/rules/format.md", "---\npaths: \"**/*.py\"\n---\n\nUse the formatter before "
                                                 "committing.\n")
        found = self.place(self.data())["instructions"]
        got = {(i["file"], i["line"]): (i["kinds"], i["text"], i.get("imported_by")) for i in found}
        claude = "~/.claude/CLAUDE.md"
        self.assertEqual(got[(claude, 2)], (["file format"], "Keep files UTF-8 with LF line endings.", None))
        kinds, text, _ = got[(claude, 5)]
        self.assertEqual(kinds, ["commit or push", "file or path"])
        self.assertTrue(text.startswith("Never commit `.env` files; API_KEY="), text)
        self.assertEqual(got[(claude, 7)], (["before the turn ends"], "Run the tests before saying done.", None))
        self.assertEqual(got[(claude, 14)][0], ["commit or push"])
        self.assertEqual(got[("~/.claude/rules-extra.md", 1)],
                         (["companion change"], "Update CURRENT_SKILL.md whenever you change a skill.", claude))
        self.assertEqual(got[("~/.claude/rules/format.md", 5)][0],
                         ["commit or push", "file format", "before the turn ends"])
        self.assertEqual(set(got), {(claude, 2), (claude, 5), (claude, 7), (claude, 14),
                                    ("~/.claude/rules-extra.md", 1), ("~/.claude/rules/format.md", 5)},
                         "a rule that needs judgment, a code block or a comment was listed")

    def test_every_instruction_file_is_named_also_one_without_a_keyword(self):
        """Claude reads these files in full: the keywords miss rules."""
        self.sb.write(".claude/CLAUDE.md", "Never raise the version.\n\n@more.md\n")
        self.sb.write(".claude/more.md", "Write plain words.\n")
        self.sb.write(".claude/rules/style.md", "One\ntwo\n")
        user = self.place(self.data())
        self.assertEqual(user["instructions"], [])
        self.assertEqual([(f["file"], f["lines"], f.get("imported_by")) for f in user["instruction_files"]],
                         [("~/.claude/CLAUDE.md", 3, None), ("~/.claude/rules/style.md", 2, None),
                          ("~/.claude/more.md", 1, "~/.claude/CLAUDE.md")])
        self.assertIn("Instruction files, to read in full: ~/.claude/CLAUDE.md (3 lines), ~/.claude/rules/style.md "
                      "(2 lines), ~/.claude/more.md (1 line, imported by ~/.claude/CLAUDE.md)",
                      self.run_script(CHECKS).stdout)

    def test_project_place_has_its_checks_instructions_and_feedback_memories_only_when_picked(self):
        alpha = self.sb.project("alpha", {
            "CLAUDE.md": "Run the tests before saying done.\n",
            ".claude/settings.json": json.dumps({"hooks": {"Stop": [{"hooks": [
                {"type": "command", "command": "python .claude/hooks/verify.py"}]}]}}),
            ".claude/settings.local.json": json.dumps({"disableAllHooks": True})})
        self.sb.project("beta", {"CLAUDE.md": "Never push to main.\n"})
        mem = memory_dir(self.sb, alpha)
        self.sb.write(mem / "feedback_lf.md", "---\nname: lf endings\ndescription: Keep LF line endings in "
                                              "this repo\nmetadata:\n  type: feedback\n---\nBody.\n")
        self.sb.write(mem / "user_role.md", "---\nname: role\ndescription: The user is a developer\n"
                                            "type: user\n---\nBody.\n")
        self.sb.write(mem / "MEMORY.md", "- [lf](feedback_lf.md)\n")

        self.run_script(CHECKS, "--selected", code=2)  # no pick saved yet
        self.run_script(INVENTORY, "--select", str(alpha))
        data = self.data("--selected")
        self.assertEqual(data["projects"], 1)
        self.assertEqual(len(data["places"]), 2)
        place = self.place(data, alpha)
        self.assertTrue(place["hooks_off"])
        self.assertFalse(place["pushed"])
        verify = self.hooks(place)["verify.py"]
        self.assertEqual((verify["acts"], verify["may_not_run"], verify["sharing"]),
                         ("can send the turn back", ["its script is missing"], "local"))
        self.assertEqual([(i["line"], i["kinds"]) for i in place["instructions"]], [(1, ["before the turn ends"])])
        self.assertEqual([(m["name"], m["description"]) for m in place["feedback"]],
                         [("lf endings", "Keep LF line endings in this repo")])

        text = self.run_script(CHECKS, "--selected").stdout
        self.assertIn("(every hook here is switched off: disableAllHooks)", text)
        self.assertIn("Feedback memories:", text)
        self.assertNotIn("beta", text)

    def test_plugin_hooks_count_only_for_plugins_that_are_on(self):
        installed = {}
        for name in ("on-kit", "off-kit"):
            folder = self.sb.root / "plugins" / name
            self.sb.write(folder / "hooks" / "guard.py", "print('ok')\n")
            guard = {"type": "command", "command": "python ${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"}
            self.sb.write_json(folder / "hooks" / "hooks.json",
                               {"hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [guard]}]}})
            installed[f"{name}@team-catalog"] = [{"scope": "user", "installPath": str(folder)}]
        self.sb.write_json(".claude/plugins/installed_plugins.json", {"version": 2, "plugins": installed})
        self.sb.write_json(".claude/settings.json", {"enabledPlugins": {"off-kit@team-catalog": False}})
        [hook] = [c for c in self.place(self.data())["checks"] if c["kind"] == "hook"]
        self.assertEqual((hook["where"], hook["sharing"], hook["runs"]), ("plugin on-kit", "plugin", "guard.py"))
        self.assertEqual(hook["may_not_run"], ["fails open: a crash or a timeout lets the action through"])

    def test_a_settings_file_that_is_not_json_is_named_not_read(self):
        self.sb.write(".claude/settings.json", "{ not json")
        user = self.place(self.data())
        self.assertEqual(user["unreadable"], ["~/.claude/settings.json"])
        self.assertEqual(user["checks"], [])


if __name__ == "__main__":
    unittest.main()
