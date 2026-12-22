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
        before = self.settings.read_text()
        self.run_script()
        self.run_script()
        self.run_script("--undo")
        self.assertEqual(self.settings.read_text(), before)
        self.assertEqual(self.memory.read_text(), MEMORY)


if __name__ == "__main__":
    unittest.main()
