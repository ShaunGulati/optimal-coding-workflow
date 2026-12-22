import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import workflow as w  # noqa: E402

FAKE_KEY = "ctx7sk-" + "a1b2c3d4" * 4
FAKE_BEARER = "Bear" + "er abcdefghijklmnopqrstuv"


class Redaction(unittest.TestCase):
    def test_known_token_formats_are_removed_everywhere(self):
        text = f'args = ["--api-key", "{FAKE_KEY}"]\nheaders: {FAKE_BEARER}\n'
        out = w.redact(text, ".md", home_dir="/Users/x")
        self.assertNotIn(FAKE_KEY, out)
        self.assertNotIn("abcdefghijklmnopqrstuv", out)

    def test_key_like_config_values_are_redacted_but_keep_quotes(self):
        out = w.redact('"CONTEXT7_API_KEY": "plainlookingvalue123"', ".json", home_dir="/Users/x")
        self.assertEqual(out, '"CONTEXT7_API_KEY": "<redacted>"')
        out = w.redact('Authorization = "something-long-enough"', ".toml", home_dir="/Users/x")
        self.assertEqual(out, 'Authorization = "<redacted>"')

    def test_code_constants_and_env_references_survive(self):
        code = "HEAVY_CONTEXT_TOKENS = 150_000\n"
        self.assertEqual(w.redact(code, ".py", home_dir="/Users/x"), code)
        cfg = '{"maxTokens": 1000, "token": "${GITHUB_TOKEN}", "tokenFile": "~/.config/x"}'
        self.assertEqual(w.redact(cfg, ".json", home_dir="/Users/x"), cfg)

    def test_home_path_and_email_are_replaced(self):
        out = w.redact("/Users/x/.claude/hooks/a.py me@example.com", ".json", home_dir="/Users/x", email="me@example.com")
        self.assertEqual(out, "~/.claude/hooks/a.py <email>")


class Versions(unittest.TestCase):
    def test_numeric_versions_compare_numerically(self):
        self.assertTrue(w.is_newer("2.1.355", "2.1.354"))
        self.assertTrue(w.is_newer("0.10.0", "0.9.9"))
        self.assertFalse(w.is_newer("1.5.30", "1.6.1"))
        self.assertTrue(w.is_newer("0.1.18-nightly.20261222.6600", "0.1.18-nightly.20261221.6587"))
        self.assertFalse(w.is_newer("2.1.354", "2.1.354"))

    def test_names_count_any_change_and_first_sighting_is_new(self):
        self.assertTrue(w.is_newer("gemini-4-neon", "gemini-helium"))
        self.assertFalse(w.is_newer("gemini-helium", "gemini-helium"))
        self.assertTrue(w.is_newer("1.0.0", None))


class Feeds(unittest.TestCase):
    def test_each_feed_type_builds_the_right_url(self):
        seen = []

        def fetch(url):
            seen.append(url)
            if "releases?per_page" in url:
                return [{"tag_name": "v0.2.0-nightly.1", "draft": False}]
            if "releases/latest" in url:
                return {"tag_name": "rust-v0.180.0"}
            if "formulae.brew.sh" in url:
                return {"version": "1.2.3,abcdef"}
            return {"version": "9.9.9", "latest": {"cli": {"version": "1.7.0"}}}

        self.assertEqual(w.latest_version({"type": "npm", "package": "@a/b"}, fetch), "9.9.9")
        self.assertEqual(w.latest_version({"type": "github_release", "repo": "o/r", "tag_prefix": "rust-v"}, fetch), "0.180.0")
        self.assertEqual(
            w.latest_version({"type": "github_release", "repo": "o/r", "prerelease": True, "tag_prefix": "v"}, fetch),
            "0.2.0-nightly.1",
        )
        self.assertEqual(w.latest_version({"type": "brew_cask", "cask": "c"}, fetch), "1.2.3")
        self.assertEqual(w.latest_version({"type": "json_url", "url": "https://x", "field": "latest.cli.version"}, fetch), "1.7.0")
        self.assertIn("https://registry.npmjs.org/@a/b/latest", seen)


class FakeGitHub:
    def __init__(self):
        self.reports = []

    def report(self, tool, new, old, installed):
        self.reports.append((tool["id"], new, old, installed))
        return "opened #1"


class Check(unittest.TestCase):
    tools = [
        {"id": "a", "name": "A", "upstream": {"type": "npm", "package": "a"}},
        {"id": "b", "name": "B", "upstream": {"type": "npm", "package": "b"}},
        {"id": "broken", "name": "Broken", "upstream": {"type": "npm", "package": "broken"}},
    ]

    def fetch(self, url):
        if "broken" in url:
            raise OSError("feed moved")
        return {"version": "2.0.0" if "/a/" in url else "1.0.0"}

    def test_only_moved_tools_are_reported_and_a_broken_feed_does_not_stop_the_rest(self):
        gh = FakeGitHub()
        upstream = {"a": {"version": "1.0.0"}, "b": {"version": "1.0.0"}}
        changes, errors, new = w.run_check(self.tools, upstream, {"a": "1.0.0"}, fetch=self.fetch, github=gh)
        self.assertEqual([c[0] for c in changes], ["a"])
        self.assertEqual(gh.reports, [("a", "2.0.0", "1.0.0", "1.0.0")])
        self.assertEqual([e[0] for e in errors], ["broken"])
        self.assertEqual(new["a"]["version"], "2.0.0")
        self.assertEqual(new["b"]["version"], "1.0.0")
        self.assertEqual(upstream["a"]["version"], "1.0.0", "input state must not be mutated")

    def test_issue_body_links_the_versioned_changelog_and_lists_affected_files(self):
        tool = {"id": "codex", "name": "Codex", "changelog": "https://x/rust-v{version}", "affects": ["config/codex/"]}
        body = w.issue_body(tool, "0.180.0", "0.179.0", "0.179.0")
        self.assertIn("https://x/rust-v0.180.0", body)
        self.assertIn("`config/codex/`", body)


class FlakyGitHub(FakeGitHub):
    def report(self, tool, new, old, installed):
        if tool["id"] == "a":
            raise OSError("API down")
        return super().report(tool, new, old, installed)


class IssueFailure(unittest.TestCase):
    def test_a_failed_issue_is_retried_next_run_and_does_not_stop_the_rest(self):
        upstream = {"a": {"version": "1.0.0"}, "b": {"version": "0.9.0"}}
        changes, errors, new = w.run_check(Check.tools[:2], upstream, {}, fetch=Check().fetch, github=FlakyGitHub())
        self.assertEqual([c[0] for c in changes], ["b"])
        self.assertEqual([e[0] for e in errors], ["a"])
        self.assertEqual(new["a"]["version"], "1.0.0")


class UnannouncedReleases(unittest.TestCase):
    def test_a_check_without_github_does_not_use_up_an_alert(self):
        upstream = {"a": {"version": "1.0.0"}}
        changes, _errors, new = w.run_check(Check.tools[:2], upstream, {}, fetch=Check().fetch)
        self.assertEqual([c[0] for c in changes], ["a", "b"])
        self.assertEqual(new["a"]["version"], "1.0.0")
        self.assertEqual(new["b"]["version"], "1.0.0", "a first sighting is the baseline")

    def test_a_stable_release_does_not_hide_the_nightly_channel(self):
        releases = [{"tag_name": "v0.1.18"}, {"tag_name": "v0.1.18-nightly.2"}]
        src = {"type": "github_release", "repo": "o/r", "prerelease": True, "tag_prefix": "v", "tag_contains": "nightly"}
        self.assertEqual(w.latest_version(src, lambda url: releases), "0.1.18-nightly.2")


class Flags(unittest.TestCase):
    def test_flags_both_an_outdated_tool_and_a_lagging_feed(self):
        self.assertEqual(w.flag("1.0.0", "1.1.0"), "update available")
        self.assertEqual(w.flag("1.6.1", "1.5.30"), "feed behind: check its source")
        self.assertEqual(w.flag("1.0.0", "1.0.0"), "")
        self.assertEqual(w.flag(None, "1.0.0"), "")


class RecordingGitHub(w.GitHub):
    def __init__(self, open_issues):
        super().__init__("me/repo", "t")
        self.open_issues, self.calls = open_issues, []

    def call(self, method, path, body=None):
        self.calls.append((method, path))
        if method == "GET":
            return self.open_issues
        return {"number": 7}


class IssueFiling(unittest.TestCase):
    tool = {"id": "codex", "name": "Codex CLI", "changelog": "https://x/{version}"}

    def test_new_version_opens_an_issue_assigned_to_the_owner(self):
        gh = RecordingGitHub([])
        self.assertEqual(gh.report(self.tool, "0.180.0", "0.179.0", None), "opened #7")
        self.assertIn(("POST", "/issues"), gh.calls)

    def test_an_open_issue_for_the_tool_gets_a_comment_instead_of_a_duplicate(self):
        gh = RecordingGitHub([{"number": 3}])
        self.assertEqual(gh.report(self.tool, "0.181.0", "0.180.0", None), "updated #3")
        self.assertIn(("POST", "/issues/3/comments"), gh.calls)
        self.assertIn(("PATCH", "/issues/3"), gh.calls)
        self.assertNotIn(("POST", "/issues"), gh.calls)


if __name__ == "__main__":
    unittest.main()
