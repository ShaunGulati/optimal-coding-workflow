import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "setup" / "sandbox.py"
sys.path.insert(0, str(ROOT / "setup"))
import sandbox  # noqa: E402
CLAUDE = {
    "permissions": {"deny": ["Bash(shutdown *)"], "allow": ["Bash(ls)"]},
    "model": "opus",
    "sandbox": {"enabled": False, "excludedCommands": ["bash *"], "filesystem": {"denyRead": ["~/.pgpass"]}},
}
MEMORY = "# Global rules\n\n## Git\n- Branch.\n\n# Compact Instructions\nKeep.\n"
CODEX = 'notify = ["x"]\n\n[projects."/a"]\ntrust_level = "trusted"\n'
GROK = '[ui]\nyolo = false\npermission_mode = "ask"\n'
AGY = {"model": "m", "permissions": {"allow": ["command(mine)"]}}


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.settings = self.seed(".claude/settings.json", json.dumps(CLAUDE))
        self.memory = self.seed(".claude/CLAUDE.md", MEMORY)
        self.codex = self.seed(".codex/config.toml", CODEX)
        self.grok = self.seed(".grok/config.toml", GROK)
        self.agy = self.seed(".gemini/antigravity-cli/settings.json", json.dumps(AGY))
        self.srt = self.seed(".srt-settings.json", '{"filesystem": {"denyRead": [], "allowWrite": ["."]}}')

    def seed(self, relative, text):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_script(self, *args, platform="darwin"):
        # Pinned so the rules are tested on CI's Linux runner too.
        env = dict(os.environ, TARGET_HOME=str(self.home), TARGET_PLATFORM=platform)
        return subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True)

    def apply(self):
        result = self.run_script("apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def snapshot(self):
        return {path: path.read_text() for path in self.home.rglob("*") if path.is_file()}

    def test_linux_skips_the_mac_sandbox_and_writes_nothing(self):
        # A conflict or Grok Build's sandbox file must not fail a run that writes nothing.
        self.codex.write_text('sandbox_mode = "danger-full-access"\n' + CODEX)
        self.seed(".cursor/sandbox.json", "{}")
        before = self.snapshot()
        for command in ("check", "apply"):
            result = self.run_script(command, platform="linux")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("sandbox skipped on linux", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_the_platform_is_the_real_one_unless_overridden(self):
        with mock.patch.dict(os.environ), mock.patch.object(sandbox, "HOME", str(self.home)):
            os.environ.pop("TARGET_PLATFORM", None)
            with mock.patch.object(sys, "platform", "linux"):
                self.assertEqual(sandbox.plan(), {})
            with mock.patch.object(sys, "platform", "darwin"):
                self.assertIn(str(self.settings), sandbox.plan())

    def test_claude_is_sandboxed_and_keeps_the_owners_own_rules(self):
        self.apply()
        after = json.loads(self.settings.read_text())
        box = after["sandbox"]
        self.assertTrue(box["enabled"])
        self.assertFalse(box["allowUnsandboxedCommands"])
        self.assertIn("git push *", box["excludedCommands"])
        self.assertNotIn("bash *", box["excludedCommands"])
        self.assertIn("~/.pgpass", box["filesystem"]["denyRead"])
        self.assertIn("~/.ssh", box["filesystem"]["denyRead"])
        self.assertIn("Bash(shutdown *)", after["permissions"]["deny"])
        self.assertIn("Read(~/.ssh/**)", after["permissions"]["deny"])
        self.assertIn("Read(~/.netrc)", after["permissions"]["deny"])
        self.assertIn("Bash(rm -rf *)", after["permissions"]["ask"])
        self.assertEqual(after["permissions"]["allow"], ["Bash(ls)"])
        self.assertEqual(after["model"], "opus")
        text = self.memory.read_text()
        self.assertIn("## Commands and permissions\n- Bash runs in the macOS sandbox", text)
        self.assertIn("## Git\n- Branch.\n\n<!-- sandbox-policy", text)
        self.assertTrue(text.endswith("<!-- /sandbox-policy -->\n\n# Compact Instructions\nKeep.\n"))

    def test_every_command_run_outside_the_sandbox_that_changes_the_machine_asks_first(self):
        policy = json.loads((ROOT / "setup" / "sandbox-policy.json").read_text())
        self.apply()
        ask = json.loads(self.settings.read_text())["permissions"]["ask"]
        for command in policy["outside_sandbox_ask_first"]:
            self.assertIn(f"Bash({command})", ask)

    def test_codex_gets_a_profile_and_prompt_rules(self):
        self.apply()
        config = tomllib.loads(self.codex.read_text())
        self.assertEqual(config["default_permissions"], "shared")
        self.assertEqual(config["notify"], ["x"])
        self.assertEqual(config["projects"]["/a"]["trust_level"], "trusted")
        profile = config["permissions"]["shared"]
        self.assertEqual(profile["filesystem"][f"{self.home}/.ssh"], "deny")
        self.assertFalse(profile["network"]["enabled"])
        rules = (self.home / ".codex/rules/shared.rules").read_text()
        self.assertIn('pattern = ["rm", "-rf"]', rules)
        self.assertNotIn("*", rules)

    def test_grok_can_still_read_its_own_login_and_use_gh(self):
        self.apply()
        config = tomllib.loads(self.grok.read_text())
        self.assertEqual(config["sandbox"]["profile"], "shared")
        self.assertEqual(config["ui"]["permission_mode"], "auto")
        self.assertIn("Bash(rm -rf *)", config["permission"]["ask"])
        deny = tomllib.loads((self.home / ".grok/sandbox.toml").read_text())["profiles"]["shared"]["deny"]
        self.assertIn(f"{self.home}/.ssh", deny)
        self.assertNotIn(f"{self.home}/.grok/auth.json", deny)
        self.assertNotIn(f"{self.home}/.config/gh", deny)

    def test_antigravity_keeps_the_owners_approvals(self):
        self.apply()
        after = json.loads(self.agy.read_text())
        self.assertTrue(after["enableTerminalSandbox"])
        self.assertEqual(after["model"], "m")
        self.assertIn("command(mine)", after["permissions"]["allow"])
        self.assertIn("command(git push)", after["permissions"]["allow"])
        self.assertIn("command(rm -rf)", after["permissions"]["ask"])
        self.assertIn(f"read_file({self.home}/.ssh)", after["permissions"]["deny"])

    def test_srt_hides_the_same_paths(self):
        self.apply()
        files = json.loads(self.srt.read_text())["filesystem"]
        self.assertIn("~/.ssh", files["denyRead"])
        self.assertEqual(files["allowWrite"], ["."])

    def test_check_reports_drift_and_a_second_apply_changes_nothing(self):
        self.assertEqual(self.run_script("check").returncode, 1)
        self.apply()
        before = {path: path.read_text() for path in self.home.rglob("*") if path.is_file()}
        self.assertEqual(self.run_script("check").returncode, 0)
        self.apply()
        self.assertEqual({path: path.read_text() for path in self.home.rglob("*") if path.is_file()}, before)
        settings = json.loads(self.settings.read_text())
        settings["sandbox"]["excludedCommands"].append("curl *")
        self.settings.write_text(json.dumps(settings))
        result = self.run_script("check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("settings.json", result.stdout)

    def test_a_setting_it_would_collide_with_stops_everything(self):
        self.codex.write_text('sandbox_mode = "danger-full-access"\n' + CODEX)
        before = self.settings.read_text()
        result = self.run_script("apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sandbox_mode", result.stdout + result.stderr)
        self.assertEqual(self.settings.read_text(), before)

    def assert_refused(self, *paths):
        before = {path: path.read_text() for path in paths}
        for command in ("check", "apply"):
            result = self.run_script(command)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("nothing changed", result.stdout)
        self.assertEqual({path: path.read_text() for path in paths}, before)

    def test_a_broken_marker_is_not_reported_as_in_force(self):
        self.codex.write_text("# >>> sandbox-policy profile >>>\n" + CODEX)
        self.assert_refused(self.codex, self.settings)
        self.codex.write_text(CODEX)
        self.grok.write_text(GROK + "\n# >>> sandbox-policy rules >>>\n")
        self.assert_refused(self.grok, self.settings)

    def test_keys_moved_under_a_table_are_not_reported_as_in_force(self):
        self.apply()
        text = self.codex.read_text()
        start = text.index("# >>> sandbox-policy keys >>>")
        end = text.index("# <<< sandbox-policy keys <<<\n") + len("# <<< sandbox-policy keys <<<\n")
        block = text[start:end]
        self.codex.write_text((text[:start] + text[end:]).replace("[projects.", "[other]\n" + block + "[projects."))
        self.assert_refused(self.codex)

    def test_a_legacy_sandbox_key_is_refused_even_when_the_profile_matches(self):
        self.apply()
        self.codex.write_text('sandbox_mode = "danger-full-access"\n' + self.codex.read_text())
        self.assert_refused(self.codex)

    def test_a_hand_written_codex_rules_file_is_kept(self):
        rules = self.seed(".codex/rules/shared.rules", 'prefix_rule(pattern = ["curl"], decision = "forbidden")\n')
        self.assert_refused(rules, self.settings)

    def test_restrictions_added_inside_a_managed_block_survive(self):
        self.apply()
        grok = self.grok.read_text().replace('ask = [', 'allow = ["Bash(ls)"]\ndeny = ["Bash(shutdown *)"]\nask = ["Bash(mine *)", ')
        self.grok.write_text(grok.replace(' "Bash(rm -rf *)",', ""))
        codex = self.codex.read_text().replace("[permissions.shared.filesystem]\n",
                                               '[permissions.shared.filesystem]\n"/mine" = "deny"\n')
        self.codex.write_text(codex.replace('approval_policy = "on-request"', 'approval_policy = "never"'))
        self.apply()
        permission = tomllib.loads(self.grok.read_text())["permission"]
        self.assertIn("Bash(mine *)", permission["ask"])
        self.assertIn("Bash(rm -rf *)", permission["ask"])
        self.assertEqual(permission["deny"], ["Bash(shutdown *)"])
        self.assertEqual(permission["allow"], ["Bash(ls)"])
        config = tomllib.loads(self.codex.read_text())
        self.assertEqual(config["permissions"]["shared"]["filesystem"]["/mine"], "deny")
        self.assertEqual(config["approval_policy"], "on-request")
        self.assertEqual(self.run_script("check").returncode, 0)

    def test_the_owners_own_section_in_claude_md_is_never_overwritten(self):
        self.memory.write_text("# Rules\n\n## Sandbox\n- My rule.\n\n### Detail\n- More.\n")
        self.assert_refused(self.memory, self.settings)

    def test_a_marker_quoted_in_a_sentence_is_not_a_marker(self):
        self.memory.write_text("Use `<!-- sandbox-policy: managed by setup/sandbox.py -->` to start.\n"
                               "## Sandbox\nKeep this.\nFinish with `<!-- /sandbox-policy -->`.\n")
        self.assert_refused(self.memory, self.settings)

    def test_only_the_marked_part_of_claude_md_is_managed(self):
        self.memory.write_text("# Rules\n\n## Git\n- Branch.\n\n# Compact Instructions\nKeep.\n")
        self.apply()
        text = self.memory.read_text().replace("- Bash runs", "- Stale wording.\n- Bash runs")
        self.memory.write_text(text.replace("<!-- /sandbox-policy -->\n", "<!-- /sandbox-policy -->\n- My rule.\n"))
        self.apply()
        after = self.memory.read_text()
        self.assertNotIn("Stale wording", after)
        self.assertIn("<!-- /sandbox-policy -->\n- My rule.\n", after)
        self.assertEqual(after.count("## Commands and permissions"), 1)
        self.assertTrue(after.endswith("# Compact Instructions\nKeep.\n"))

    def test_tools_that_are_not_installed_are_left_alone(self):
        for path in (self.grok, self.agy):
            path.unlink()
            path.parent.rmdir()
        self.apply()
        self.assertFalse(self.grok.parent.exists())
        self.assertFalse(self.agy.parent.exists())

    def test_writes_keep_the_file_mode_and_the_first_backup(self):
        self.settings.chmod(0o600)
        self.apply()
        self.apply()
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(Path(f"{self.settings}.bak-sandbox").read_text()), CLAUDE)


if __name__ == "__main__":
    unittest.main()
