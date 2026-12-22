import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "setup" / "unlock-claude.py"
SETTINGS = {"permissions": {"deny": ["Read(~/.ssh/**)"]}, "sandbox": {"enabled": True, "filesystem": {}}}
MEMORY = "# Global rules\n\n## Sandbox\n- Give me `!` commands.\n\n## Git\n- Branch.\n"


class Unlock(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / ".claude").mkdir()
        self.settings = self.home / ".claude" / "settings.json"
        self.memory = self.home / ".claude" / "CLAUDE.md"
        self.settings.write_text(json.dumps(SETTINGS))
        self.memory.write_text(MEMORY)

    def run_script(self, *args):
        env = dict(os.environ, TARGET_HOME=str(self.home))
        subprocess.run([sys.executable, str(SCRIPT), *args], env=env, check=True, capture_output=True)

    def test_turns_the_sandbox_off_and_keeps_the_deny_rules(self):
        self.run_script()
        after = json.loads(self.settings.read_text())
        self.assertFalse(after["sandbox"]["enabled"])
        self.assertEqual(after["permissions"], SETTINGS["permissions"])
        text = self.memory.read_text()
        self.assertNotIn("Give me `!` commands", text)
        self.assertIn("## Commands and permissions", text)
        self.assertIn("## Git\n- Branch.", text)

    def test_undo_restores_both_files_even_after_two_runs(self):
        self.run_script()
        self.run_script()
        self.run_script("--undo")
        self.assertEqual(json.loads(self.settings.read_text()), SETTINGS)
        self.assertEqual(self.memory.read_text(), MEMORY)

    def test_undo_keeps_what_was_added_after_unlocking(self):
        self.run_script()
        settings = json.loads(self.settings.read_text())
        settings["permissions"]["deny"].append("Bash(git push*)")
        self.settings.write_text(json.dumps(settings))
        text = self.memory.read_text().replace("## Git", "- Never push to main.\n\n## Git")
        self.memory.write_text(text + "\n## New\n- Keep me.\n")
        self.run_script()
        self.run_script("--undo")
        after = json.loads(self.settings.read_text())
        self.assertTrue(after["sandbox"]["enabled"])
        self.assertEqual(after["permissions"]["deny"], ["Read(~/.ssh/**)", "Bash(git push*)"])
        text = self.memory.read_text()
        self.assertIn("## Sandbox\n- Give me `!` commands.\n- Never push to main.\n\n## Git", text)
        self.assertNotIn("Commands and permissions", text)
        self.assertIn("## New\n- Keep me.", text)

    def test_undo_removes_an_appended_section_and_an_added_key(self):
        self.settings.write_text("{}")
        self.memory.write_text("# Rules\n\n## Git\n- Branch.\n")
        self.run_script()
        self.run_script("--undo")
        self.assertEqual(json.loads(self.settings.read_text()), {})
        self.assertEqual(self.memory.read_text(), "# Rules\n\n## Git\n- Branch.\n")

    def test_undo_leaves_a_sandbox_that_was_already_off(self):
        self.settings.write_text('{"sandbox": {"enabled": false}}')
        self.run_script()
        self.settings.write_text('{"sandbox": {"enabled": true}}')
        self.run_script("--undo")
        self.assertTrue(json.loads(self.settings.read_text())["sandbox"]["enabled"])

    def test_an_unreadable_claude_md_changes_nothing(self):
        before = self.settings.read_text()
        self.memory.write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_script()
        self.assertEqual(self.settings.read_text(), before)

    def test_writes_keep_the_file_mode_and_leave_no_temp_files(self):
        self.settings.chmod(0o600)
        self.memory.chmod(0o640)
        self.run_script()
        self.run_script("--undo")
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.memory.stat().st_mode & 0o777, 0o640)
        names = sorted(p.name for p in (self.home / ".claude").iterdir())
        self.assertEqual(names, ["CLAUDE.md", "CLAUDE.md.bak-unlock", "settings.json", "settings.json.bak-unlock"])


if __name__ == "__main__":
    unittest.main()
