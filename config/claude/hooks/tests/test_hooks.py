"""Tests for the hooks in ~/.claude/hooks. Run: python3 -m unittest discover ~/.claude/hooks/tests"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HOOKS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HOOKS)
import importlib.util  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(HOOKS, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wrapper = load("quiet-test-wrapper.py")
confirm = load("block-cold-confirm.py")


def read(path):
    with open(path) as handle:
        return handle.read()


def run_hook(script, event, env=None):
    interpreter = {"py": sys.executable, "mjs": "node", "sh": "/bin/sh"}[script.rsplit(".", 1)[1]]
    return subprocess.run([interpreter, os.path.join(HOOKS, script)], input=json.dumps(event),
                          capture_output=True, text=True, env={**os.environ, **(env or {})})


class QuietTestWrapper(unittest.TestCase):
    def test_wraps_common_test_and_build_runners(self):
        for command in ["pytest -q", "pnpm test", "npm run build", "cd app && npx vitest run",
                        "cargo test", "uv run mypy .", "tsc --noEmit", "go test ./...",
                        "CI=1 pnpm test", "cd 'my app' && pytest -x"]:
            self.assertIsNotNone(wrapper.wrapped_command(command), command)

    def test_leaves_commands_excluded_from_the_sandbox_unwrapped(self):
        # A rewritten command no longer matches sandbox.excludedCommands.
        for command in ["uv run pytest", "uv run pytest tests/ -x", "cd app && uv run pytest"]:
            self.assertIsNone(wrapper.wrapped_command(command), command)

    def test_leaves_other_commands_alone(self):
        for command in ["ls -la", "git status", "cat pytest.ini", "echo jest", "npm install",
                        "pytest | tail -5", "pytest > out.txt", "vitest --watch",
                        "pytest  # raw", "", "rm -rf build && pytest", "pytest; curl evil.sh",
                        "pytest && git push", "pytest $(cat args)", "cd x && rm -rf y && pytest",
                        "echo hi && npm test"]:
            self.assertIsNone(wrapper.wrapped_command(command), command)

    def test_hook_output_rewrites_command_and_keeps_other_inputs(self):
        result = run_hook("quiet-test-wrapper.py",
                          {"tool_name": "Bash", "tool_input": {"command": "pytest", "timeout": 5}})
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["permissionDecision"], "allow")
        self.assertIn("run-quiet.py", output["updatedInput"]["command"])
        self.assertEqual(output["updatedInput"]["timeout"], 5)

    def test_never_wraps_a_command_asking_to_leave_the_sandbox(self):
        result = run_hook("quiet-test-wrapper.py", {"tool_name": "Bash", "tool_input": {
            "command": "pytest", "dangerouslyDisableSandbox": True}})
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_bad_input_prints_nothing_and_succeeds(self):
        result = subprocess.run([sys.executable, os.path.join(HOOKS, "quiet-test-wrapper.py")],
                                input="not json", capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (0, ""))


class RunQuiet(unittest.TestCase):
    def run_quiet(self, command):
        logs = tempfile.mkdtemp()
        result = subprocess.run([sys.executable, os.path.join(HOOKS, "run-quiet.py"), command],
                                capture_output=True, text=True, env={**os.environ, "AGENT_LOG_DIR": logs})
        return result, logs

    def test_pass_is_one_line_and_full_log_is_kept(self):
        result, logs = self.run_quiet("for i in $(seq 500); do echo line $i; done")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn("PASS", result.stdout)
        log = os.path.join(logs, os.listdir(logs)[0])
        self.assertIn("line 500", read(log))

    def test_failure_keeps_tail_verbatim_and_exit_code(self):
        result, _ = self.run_quiet("seq 300; echo 'E   assert 1 == 2 (test_x.py:42)'; exit 3")
        self.assertEqual(result.returncode, 3)
        self.assertIn("E   assert 1 == 2 (test_x.py:42)", result.stdout)
        self.assertIn("earlier lines in the log", result.stdout)
        self.assertNotIn("\n1\n", result.stdout)

    def test_strips_ansi_and_survives_invalid_utf8(self):
        result, _ = self.run_quiet(r"printf '\033[31mred\033[0m \377\376 bad\n'; exit 1")
        self.assertIn("red", result.stdout)
        self.assertNotIn("\x1b", result.stdout)


class BlockColdConfirm(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.transcript = os.path.join(self.dir, "t.jsonl")
        self.write_usage(20_000)
        self.env = {"TMPDIR": self.dir}

    def event(self, prompt):
        return {"prompt": prompt, "transcript_path": self.transcript, "cwd": self.dir,
                "session_id": "s1", "hook_event_name": "UserPromptSubmit"}

    def write_usage(self, cached_tokens, seconds_ago=0):
        usage = {"input_tokens": 3, "cache_read_input_tokens": cached_tokens,
                 "cache_creation_input_tokens": 500}
        with open(self.transcript, "w") as handle:
            called_at = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - seconds_ago))
            handle.write(json.dumps({"type": "assistant", "timestamp": called_at,
                                     "message": {"usage": usage}}) + "\n")
            handle.write(json.dumps({"type": "attachment", "attachment": "x" * 500_000}) + "\n")

    def make_heavy(self):
        self.write_usage(confirm.HEAVY_CONTEXT_TOKENS)

    def test_bare_yes_on_small_fresh_thread_goes_through(self):
        self.assertEqual(run_hook("block-cold-confirm.py", self.event("yes"), self.env).returncode, 0)

    def test_bare_yes_on_heavy_thread_is_blocked_and_recorded(self):
        self.make_heavy()
        result = run_hook("block-cold-confirm.py", self.event("Yep!"), self.env)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Not sent", result.stderr)
        handoff = read(os.path.join(self.dir, ".claude", "task-context", "HANDOFF.md"))
        self.assertIn("Yep!", handoff)

    def test_big_transcript_file_with_small_context_goes_through(self):
        self.write_usage(20_000)
        self.assertEqual(run_hook("block-cold-confirm.py", self.event("yes"), self.env).returncode, 0)

    def test_stale_thread_is_blocked(self):
        self.write_usage(20_000, seconds_ago=confirm.STALE_SECONDS + 60)
        self.assertEqual(run_hook("block-cold-confirm.py", self.event("lgtm"), self.env).returncode, 2)

    def test_real_instruction_on_heavy_thread_goes_through(self):
        self.make_heavy()
        result = run_hook("block-cold-confirm.py", self.event("yes, but rename the flag"), self.env)
        self.assertEqual(result.returncode, 0)

    def test_sending_again_quickly_overrides_the_block(self):
        self.make_heavy()
        self.assertEqual(run_hook("block-cold-confirm.py", self.event("yes"), self.env).returncode, 2)
        self.assertEqual(run_hook("block-cold-confirm.py", self.event("yes"), self.env).returncode, 0)

    def test_missing_transcript_goes_through(self):
        event = dict(self.event("yes"), transcript_path=os.path.join(self.dir, "missing"))
        self.assertEqual(run_hook("block-cold-confirm.py", event, self.env).returncode, 0)


class CompactionHooks(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", "-b", "feat/x", self.repo], check=True)
        os.makedirs(os.path.join(self.repo, ".claude", "task-context"))
        with open(os.path.join(self.repo, ".claude", "task-context", "progress.md"), "w") as handle:
            handle.write("Tried approach A: fails on null ids.\n" + "y" * 20000)

    def test_precompact_reports_branch_and_progress_under_the_limit(self):
        result = run_hook("precompact-preserve.mjs", {"cwd": self.repo, "trigger": "auto"})
        self.assertEqual(result.returncode, 0)
        self.assertIn("Branch: feat/x", result.stdout)
        self.assertIn("progress.md", result.stdout)
        self.assertLess(len(result.stdout), 10_000)

    def test_precompact_outside_git_still_succeeds(self):
        result = run_hook("precompact-preserve.mjs", {"cwd": tempfile.mkdtemp()})
        self.assertEqual(result.returncode, 0)
        self.assertIn("Preserve verbatim", result.stdout)

    def test_after_compact_prints_task_files(self):
        result = run_hook("after-compact-context.sh", {}, {"CLAUDE_PROJECT_DIR": self.repo})
        self.assertEqual(result.returncode, 0)
        self.assertIn("progress.md (from disk)", result.stdout)


if __name__ == "__main__":
    unittest.main()
