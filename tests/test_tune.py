import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Tune(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.settings = self.home / ".claude" / "settings.json"
        self.settings.parent.mkdir()
        self.settings.write_text(json.dumps({
            "effortLevel": "high", "sandbox": {"enabled": True}, "skillOverrides": {"mine": "off"},
        }))

    def run_tune(self, command):
        return subprocess.run([sys.executable, str(ROOT / "setup" / "tune.py"), command],
                              env={**os.environ, "TARGET_HOME": str(self.home)}, capture_output=True, text=True)

    def test_apply_changes_only_the_tuned_keys(self):
        self.assertEqual(self.run_tune("check").returncode, 1)
        self.assertEqual(self.run_tune("apply").returncode, 0)
        data = json.loads(self.settings.read_text())
        wanted = json.loads((ROOT / "setup" / "claude-tuning.json").read_text())
        self.assertEqual(data["autoCompactWindow"], wanted["autoCompactWindow"])
        self.assertEqual(data["sandbox"], {"enabled": True})
        self.assertEqual(data["skillOverrides"]["mine"], "off")
        self.assertEqual(self.run_tune("check").returncode, 0)

    def test_apply_keeps_a_backup(self):
        before = self.settings.read_text()
        self.run_tune("apply")
        self.assertEqual((self.home / ".claude" / "settings.json.bak-tuning").read_text(), before)


if __name__ == "__main__":
    unittest.main()
