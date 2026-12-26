import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "playbook.py"


class Playbook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "playbook-ultracode.md").write_text("ULTRACODE\n", encoding="utf-8")
        (self.dir / "playbook-persistent.md").write_text("PERSISTENT\n", encoding="utf-8")

    def run_playbook(self, *args, env_extra=None, use_dir=True):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("T3_MODEL", "T3_PROVIDER", "ANTHROPIC_MODEL", "CLAUDECODE", "CODEX_THREAD_ID", "CODEX_SANDBOX")
        }
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if env_extra:
            env.update(env_extra)
        cmd = [sys.executable, str(SCRIPT), *args]
        if use_dir:
            cmd.extend(["--dir", str(self.dir)])
        return subprocess.run(cmd, capture_output=True, text=True, env=env)

    def test_claude_models_load_ultracode(self):
        for model in ("claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5", "Opus"):
            with self.subTest(model=model):
                res = self.run_playbook("--model", model)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(res.stdout, "ULTRACODE\n")

    def test_gpt_models_load_persistent(self):
        for model in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-luna", "codex/gpt-6.3-astra"):
            with self.subTest(model=model):
                res = self.run_playbook("--model", model)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(res.stdout, "PERSISTENT\n")

    def test_provider_matching_and_which_flag(self):
        res = self.run_playbook("--provider", "claudeAgent", "--which")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "ultracode")

        res = self.run_playbook("--provider", "codex", "--which")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "persistent")

    def test_env_detection_and_model_precedence(self):
        res = self.run_playbook("--which", env_extra={"CLAUDECODE": "1"})
        self.assertEqual((res.returncode, res.stdout.strip()), (0, "ultracode"))

        res = self.run_playbook("--which", env_extra={"CODEX_THREAD_ID": "abc"})
        self.assertEqual((res.returncode, res.stdout.strip()), (0, "persistent"))

        # Explicit --model wins over provider and environment markers.
        res = self.run_playbook(
            "--model",
            "gpt-6.3-astra",
            "--provider",
            "claudeAgent",
            "--which",
            env_extra={"CLAUDECODE": "1"},
        )
        self.assertEqual((res.returncode, res.stdout.strip()), (0, "persistent"))

    def test_unsupported_or_substring_collision_exits_two(self):
        for bad in ("gemini-helium", "grok-4.7", "console-model", "resolve-v2", ""):
            with self.subTest(model=bad):
                res = self.run_playbook("--model", bad)
                self.assertEqual(res.returncode, 2)
                self.assertIn("No matching orchestrator playbook", res.stderr)

        res = self.run_playbook()
        self.assertEqual(res.returncode, 2)

    def test_missing_playbook_file_exits_one(self):
        (self.dir / "playbook-ultracode.md").unlink()
        res = self.run_playbook("--model", "claude-opus-5-6")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Cannot read playbook", res.stderr)


if __name__ == "__main__":
    unittest.main()
