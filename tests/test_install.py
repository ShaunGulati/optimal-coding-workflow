import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEGIN = "<!-- workflow: managed by setup/install.py -->"

# What an install from before the managed block left behind, with the owner's own text around it.
OLD_CLAUDE = """# Global rules

## How work flows
- old rule

## Git
- old git rule

## Handing Me Slash Commands
- mine

## Shared with the other agents
- old role

## Routing (T3 Code `delegate_task`)
- old routing

# Compact Instructions
keep this last
"""
OLD_GEMINI = """<!-- context7 -->
Use Context7.

## Steps
1. look
<!-- context7 -->

# Coding workflow (shared by Claude Code, Codex, Antigravity and Grok)

## How work flows
- old rule

## pstack model configuration (Antigravity)
# Replaces ~/.cursor/rules/pstack-models.mdc in Antigravity. One line per role.
# gemini-4-neon-* may be missing
bug-fix: gemini-4-neon-medium
"""


class Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for folder in (".claude", ".codex", ".gemini", ".grok", ".cursor"):
            (self.home / folder).mkdir()
        (self.home / ".claude" / "CLAUDE.md").write_text(OLD_CLAUDE)
        (self.home / ".gemini" / "GEMINI.md").write_text(OLD_GEMINI)

    def run_install(self, command):
        env = {**os.environ, "TARGET_HOME": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run([sys.executable, str(ROOT / "setup" / "install.py"), command],
                              env=env, capture_output=True, text=True)

    def text(self, path):
        return (self.home / path).read_text()

    def apply(self):
        result = self.run_install("apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_old_sections_become_one_block_and_the_owners_text_stays(self):
        self.apply()
        claude = self.text(".claude/CLAUDE.md")
        for gone in ("old rule", "old git rule", "old role", "old routing"):
            self.assertNotIn(gone, claude)
        self.assertNotIn("Shared with the other agents", claude)
        self.assertIn("## Handing Me Slash Commands\n- mine", claude)
        self.assertEqual(claude.count("## How work flows"), 1)
        self.assertLess(claude.index("# Global rules"), claude.index(BEGIN))
        self.assertTrue(claude.endswith("# Compact Instructions\nkeep this last\n"))
        gemini = self.text(".gemini/GEMINI.md")
        self.assertTrue(gemini.startswith("<!-- context7 -->\nUse Context7.\n\n## Steps\n1. look\n<!-- context7 -->\n"))
        self.assertNotIn("neon-medium", gemini)
        self.assertEqual(gemini.count("## pstack model configuration (Antigravity)"), 1)

    def test_every_agent_gets_the_same_shared_rules(self):
        self.apply()
        shared = (ROOT / "setup" / "instructions" / "shared.md").read_text().strip()
        for path in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md",
                     ".grok/rules/workflow.md", ".cursor/rules/workflow.mdc"):
            self.assertIn(shared, self.text(path), path)
        self.assertTrue(self.text(".cursor/rules/workflow.mdc").startswith("---\n"))
        self.assertIn("[compat.claude]", self.text(".grok/config.toml"))
        self.assertTrue(os.access(self.home / ".local/bin/agent-usage", os.X_OK))

    def test_a_second_apply_changes_nothing_and_text_outside_the_block_survives(self):
        self.apply()
        path = self.home / ".codex" / "AGENTS.md"
        path.write_text(path.read_text() + "\n## Git\n- my own extra\n")
        self.assertEqual(self.run_install("check").returncode, 0)
        self.apply()
        self.assertIn("- my own extra", self.text(".codex/AGENTS.md"))

    def test_check_shows_the_change_and_writes_nothing(self):
        result = self.run_install("check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("-- old rule", result.stdout)
        self.assertEqual(self.text(".claude/CLAUDE.md"), OLD_CLAUDE)

    def test_the_first_backup_is_kept(self):
        self.apply()
        self.assertEqual(self.text(".claude/CLAUDE.md.bak-install"), OLD_CLAUDE)


if __name__ == "__main__":
    unittest.main()
