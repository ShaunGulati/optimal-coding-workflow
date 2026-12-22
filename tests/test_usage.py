import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "usage.py"
IDS = ["claudeAgent", "codex", "antigravity", "cursor"]


def stamp(**delta):
    return (datetime.now(timezone.utc) + timedelta(**delta)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def window(used, resets=None, label="Session"):
    return {"id": label, "label": label, "usedPercent": used, "resetsAt": resets or stamp(hours=2), "windowDurationMins": 300}


def cache(*windows, checked=None, name="Claude"):
    return {
        "displayName": name,
        "email": "someone@example.com",
        "usageLimits": {"checkedAt": checked or stamp(), "windows": list(windows)},
    }


class Usage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / "caches").mkdir()

    def put(self, provider, data):
        text = data if isinstance(data, str) else json.dumps(data)
        (self.home / "caches" / f"{provider}.json").write_text(text)

    def run_usage(self, *args):
        env = dict(os.environ, T3_HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env)
        self.assertNotIn("Traceback", result.stderr)
        rows = {line.split()[0]: line for line in result.stdout.splitlines() if line.strip()}
        return result.returncode, rows

    def test_every_provider_gets_a_row_with_the_minimum_remaining(self):
        self.put("claudeAgent", cache(window(12), window(36.4, label="Weekly")))
        code, rows = self.run_usage()
        self.assertEqual(code, 0)
        self.assertEqual(sorted(rows), sorted(IDS))
        row = rows["claudeAgent"]
        for part in ("Claude", "63% left", "Session 12% used", "Weekly 36% used", "resets ", "age 0m"):
            self.assertIn(part, row)
        self.assertNotIn("stale", row)
        self.assertNotIn("@", "".join(rows.values()))
        self.assertIn("unknown", rows["codex"])

    def test_reset_time_is_shown_in_local_time(self):
        resets = datetime.now(timezone.utc) + timedelta(days=1)
        self.put("codex", cache(window(1, resets.strftime("%Y-%m-%dT%H:%M:%SZ"))))
        _, rows = self.run_usage()
        self.assertIn(resets.astimezone().strftime("%a %d %b %H:%M"), rows["codex"])

    def test_a_window_past_its_reset_counts_as_unused(self):
        self.put("codex", cache(window(99, stamp(minutes=-1)), window(30, label="Weekly")))
        _, rows = self.run_usage()
        self.assertIn("70% left", rows["codex"])
        self.assertIn("Session 0% used", rows["codex"])

    def test_old_or_undated_caches_are_stale(self):
        self.put("codex", cache(window(1), checked=stamp(minutes=-90)))
        self.put("cursor", {"usageLimits": {"windows": [window(1)]}})
        _, rows = self.run_usage()
        self.assertIn("age 90m stale", rows["codex"])
        self.assertIn("age ? stale", rows["cursor"])

    def test_a_stale_cache_is_never_ok(self):
        self.put("codex", cache(window(1), checked=stamp(minutes=-90)))
        code, rows = self.run_usage("--provider", "codex", "--need", "small")
        self.assertEqual(code, 2)
        self.assertIn(" stale  ", rows["codex"])
        self.assertNotIn(" ok ", rows["codex"])
        self.assertEqual(self.run_usage("--need", "small")[0], 1)
        self.put("codex", cache(window(99), checked=stamp(minutes=-90)))
        code, rows = self.run_usage("--provider", "codex", "--need", "small")
        self.assertEqual(code, 1)
        self.assertIn(" low ", rows["codex"])

    def test_bad_files_are_unknown_not_crashes(self):
        bad = [
            "not json",
            "[]",
            '{"usageLimits": 3}',
            '{"usageLimits": {"windows": []}}',
            '{"usageLimits": {"windows": "x"}}',
            '{"usageLimits": {"windows": [null, {"usedPercent": "5"}, {"usedPercent": NaN}]}}',
            '{"usageLimits": {"windows": [{"usedPercent": 1' + "0" * 400 + "}]}}",
        ]
        for text in bad:
            with self.subTest(text=text):
                self.put("codex", text)
                code, rows = self.run_usage("--provider", "codex", "--need", "small")
                self.assertEqual(code, 2)
                self.assertIn("unknown", rows["codex"])
        (self.home / "caches" / "codex.json").write_bytes(b"\xff\xfe\x00")
        self.assertEqual(self.run_usage("--provider", "codex", "--need", "small")[0], 2)

    def test_unreadable_dates_do_not_hide_the_percentages(self):
        data = cache(window(10, "soon"), checked="yesterday")
        data["displayName"] = None
        self.put("codex", data)
        _, rows = self.run_usage()
        self.assertIn("90% left", rows["codex"])
        self.assertIn("resets ?", rows["codex"])
        self.assertIn("stale", rows["codex"])

    def test_need_thresholds(self):
        for need, floor in (("small", 5), ("medium", 20), ("large", 40)):
            for left, code, verdict in ((floor, 0, "ok"), (floor - 0.5, 1, "low")):
                with self.subTest(need=need, left=left):
                    self.put("codex", cache(window(100 - left)))
                    got, rows = self.run_usage("--provider", "codex", "--need", need)
                    self.assertEqual(got, code)
                    self.assertIn(f" {verdict} ", rows["codex"])
                    self.assertEqual(list(rows), ["codex"])

    def test_need_succeeds_when_any_provider_is_ok(self):
        self.put("cursor", cache(window(99)))
        code, rows = self.run_usage("--need", "medium")
        self.assertEqual(code, 1)
        self.assertIn(" low ", rows["cursor"])
        self.put("antigravity", cache(window(0)))
        code, rows = self.run_usage("--need", "medium")
        self.assertEqual(code, 0)
        self.assertIn(" ok ", rows["antigravity"])


class Install(unittest.TestCase):
    def test_install_puts_agent_usage_on_the_path(self):
        with tempfile.TemporaryDirectory() as home:
            for folder in (".codex", ".gemini", ".grok", ".cursor/rules", ".claude"):
                (Path(home) / folder).mkdir(parents=True)
            for existing in (".gemini/GEMINI.md", ".claude/CLAUDE.md"):
                (Path(home) / existing).write_text("# x\n")
            env = dict(os.environ, HOME=home, PYTHONDONTWRITEBYTECODE="1")
            env.pop("TARGET_HOME", None)
            result = subprocess.run(["sh", str(ROOT / "setup" / "install.sh")], capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            installed = Path(home) / ".local" / "bin" / "agent-usage"
            self.assertEqual(installed.read_bytes(), SCRIPT.read_bytes())
            self.assertTrue(os.access(installed, os.X_OK))


if __name__ == "__main__":
    unittest.main()
