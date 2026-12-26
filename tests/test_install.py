import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "setup"))
import sandbox  # noqa: E402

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

    def run_install(self, command, platform="darwin"):
        env = {**os.environ, "TARGET_HOME": str(self.home), "TARGET_PLATFORM": platform,
               "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run([sys.executable, str(ROOT / "setup" / "install.py"), command],
                              env=env, capture_output=True, text=True)

    def text(self, path):
        return (self.home / path).read_text()

    def apply(self):
        result = self.run_install("apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_linux_installs_instructions_and_scripts_without_the_mac_sandbox(self):
        shutil.rmtree(self.home / ".cursor")
        check = self.run_install("check", platform="linux")
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn(f"differs: {self.home}/.codex/AGENTS.md", check.stdout)
        result = self.run_install("apply", platform="linux")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sandbox skipped on linux", result.stdout)
        shared = (ROOT / "setup" / "instructions" / "shared.md").read_text().strip()
        for path in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md", ".grok/rules/workflow.md"):
            self.assertIn(shared, self.text(path), path)
        for name in ("routing.md", "playbook-ultracode.md", "playbook-persistent.md"):
            self.assertTrue((self.home / ".local/share/agent-workflow" / name).is_file(), name)
        for name in ("agent-usage", "agent-playbook"):
            self.assertTrue(os.access(self.home / ".local/bin" / name, os.X_OK), name)
        self.assertNotIn("macOS sandbox", self.text(".claude/CLAUDE.md"))
        self.assertNotIn("sandbox", self.text(".claude/settings.json"))
        for path in (".codex/config.toml", ".codex/rules/shared.rules", ".grok/sandbox.toml", ".cursor"):
            self.assertFalse((self.home / path).exists(), path)
        again = self.run_install("check", platform="linux")
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)

    def test_linux_is_not_stopped_by_a_mac_sandbox_conflict(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.write_text("## Commands and permissions\n- my own\n")
        result = self.run_install("apply", platform="linux")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("## Commands and permissions\n- my own\n", path.read_text())
        self.assertTrue((self.home / ".codex" / "AGENTS.md").exists())

    def test_mac_still_gets_the_sandbox(self):
        self.apply()
        self.assertIn("Bash runs in the macOS sandbox", self.text(".claude/CLAUDE.md"))
        self.assertIn('default_permissions = "shared"', self.text(".codex/config.toml"))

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

    def test_only_a_lead_that_delegates_reads_the_routing_table(self):
        self.apply()
        table = ".local/share/agent-workflow/routing.md"
        routing = (ROOT / "setup" / "instructions" / "routing.md").read_text()
        self.assertEqual(self.text(table), routing)
        for name in ("playbook-ultracode.md", "playbook-persistent.md"):
            expected = (ROOT / "setup" / "instructions" / name).read_text()
            self.assertEqual(self.text(f".local/share/agent-workflow/{name}"), expected)
        launcher = self.home / ".local/bin/agent-playbook"
        self.assertTrue(os.access(launcher, os.X_OK))
        for path in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md",
                     ".grok/rules/workflow.md", ".cursor/rules/workflow.mdc"):
            self.assertIn(f"~/{table}", self.text(path), path)
            self.assertIn("~/.local/bin/agent-playbook", self.text(path), path)
            self.assertIn("pstack:in-your-own-words", self.text(path), path)
            self.assertIn("grill-with-docs", self.text(path), path)
            self.assertNotIn("Check usage first:", self.text(path), path)
            self.assertNotIn("Anti-runoff stop rule", self.text(path), path)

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

    def test_the_owners_subsections_survive_and_dropped_lines_are_reported(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.write_text("## Git\n- old git rule\n\n### Personal\n- keep me\n\n# my preferences\n- and me\n")
        result = self.run_install("apply")
        self.assertIn("- keep me", path.read_text())
        self.assertIn("- and me", path.read_text())
        self.assertIn("- old git rule", result.stdout)

    def test_a_grok_config_with_one_compat_table_stays_valid(self):
        path = self.home / ".grok" / "config.toml"
        path.write_text("[compat.cursor]\nrules = false\n")
        self.apply()
        parsed = tomllib.loads(path.read_text())
        self.assertFalse(parsed["compat"]["claude"]["rules"])

    def test_a_sandbox_conflict_leaves_every_file_alone(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.write_text("## Commands and permissions\n- my own\n")
        result = self.run_install("apply")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(path.read_text(), "## Commands and permissions\n- my own\n")
        self.assertFalse((self.home / ".codex" / "AGENTS.md").exists())

    def test_an_unmarked_sandbox_section_is_migrated(self):
        (self.home / ".claude" / "CLAUDE.md").write_text(sandbox.SECTION + "\n# Compact Instructions\nlast\n")
        self.apply()
        self.assertEqual(self.run_install("check").returncode, 0)

    def test_the_block_never_lands_in_the_compaction_prompt(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.write_text("# Compact Instructions\nlast\n\n## Shared with the other agents\n- old\n")
        self.apply()
        self.assertLess(path.read_text().index(BEGIN), path.read_text().index("# Compact Instructions"))

    def test_a_missing_claude_is_left_alone(self):
        shutil.rmtree(self.home / ".claude")
        self.apply()
        self.assertFalse((self.home / ".claude").exists())
        self.assertEqual(self.run_install("check").returncode, 0)

    def test_mac_gets_the_usage_copy_job_and_linux_does_not(self):
        job = self.home / "Library/LaunchAgents/local.agent-usage.plist"
        result = self.run_install("apply", platform="linux")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(job.exists())
        self.apply()
        data = plistlib.loads(job.read_bytes())
        self.assertEqual(data["ProgramArguments"][1:], [f"{self.home}/.local/bin/agent-usage", "--export"])
        self.assertEqual(data["StartInterval"], 60)

    def test_agent_usage_is_made_executable_again(self):
        self.apply()
        path = self.home / ".local/bin/agent-usage"
        path.chmod(0o644)
        self.apply()
        self.assertTrue(os.access(path, os.X_OK))

    def test_a_commented_compat_header_is_not_added_twice(self):
        path = self.home / ".grok" / "config.toml"
        path.write_text("[compat.cursor] # local\nrules = false\n")
        self.apply()
        self.assertIn("claude", tomllib.loads(path.read_text())["compat"])

    def test_the_owners_lowercase_heading_after_the_model_list_survives(self):
        path = self.home / ".codex" / "AGENTS.md"
        path.write_text("## pstack model configuration (Codex)\n# defaults: 3\nbug-fix: x\n\n# my preferences\n- keep me\n")
        self.apply()
        self.assertIn("# my preferences\n- keep me", path.read_text())
        self.assertNotIn("bug-fix: x", path.read_text())

    def test_trailing_spaces_do_not_hide_compact_instructions(self):
        path = self.home / ".claude" / "CLAUDE.md"
        path.write_text("# Compact Instructions  \nlast\n")
        self.apply()
        self.assertTrue(path.read_text().endswith("# Compact Instructions  \nlast\n"))


if __name__ == "__main__":
    unittest.main()
