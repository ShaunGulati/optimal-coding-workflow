import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        self.assertEqual([c[0] for c in changes], ["a"])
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


class FirstSighting(unittest.TestCase):
    def test_a_new_entry_is_a_silent_baseline_even_with_github(self):
        gh = FakeGitHub()
        changes, _errors, new = w.run_check(Check.tools[:2], {}, {}, fetch=Check().fetch, github=gh)
        self.assertEqual((changes, gh.reports), ([], []))
        self.assertEqual(new["a"]["version"], "2.0.0")


def feed(*ids):
    return {"anthropic": {"models": {i: {} for i in ids}}, "openai": {"models": {"gpt-9": {}, "gpt-9-healthcare": {}}}}


ANTHROPIC = {"id": "m", "name": "Anthropic models", "upstream": {"type": "models_dev", "provider": "anthropic"}}
OPENAI = {"id": "o", "name": "OpenAI models",
          "upstream": {"type": "models_dev", "provider": "openai", "exclude": ["*-healthcare"]}}


class NewModels(unittest.TestCase):
    def test_only_unseen_ids_are_reported_and_a_dropped_id_never_realerts(self):
        gh = FakeGitHub()
        state = {"m": {"ids": ["a-1", "a-2"]}}
        _c, _e, state = w.run_check([ANTHROPIC], state, {}, fetch=lambda u: feed("a-2", "a-3"), github=gh)
        self.assertEqual(gh.reports, [("m", ["a-3"], None, None)])
        self.assertEqual(state["m"]["ids"], ["a-1", "a-2", "a-3"])
        changes, _e, state = w.run_check([ANTHROPIC], state, {}, fetch=lambda u: feed("a-1", "a-3"), github=gh)
        self.assertEqual(changes, [])

    def test_baseline_excludes_and_one_fetch_per_url(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return feed("a-1")

        changes, errors, state = w.run_check([ANTHROPIC, OPENAI], {}, {}, fetch=fetch, github=FakeGitHub())
        self.assertEqual((changes, errors), ([], []))
        self.assertEqual(state["o"]["ids"], ["gpt-9"])
        self.assertEqual(calls, ["https://models.dev/api.json"])

    def test_without_github_new_ids_stay_pending(self):
        changes, _e, state = w.run_check([ANTHROPIC], {"m": {"ids": ["a-1"]}}, {}, fetch=lambda u: feed("a-1", "a-2"))
        self.assertEqual([c[0] for c in changes], ["m"])
        self.assertEqual(state["m"]["ids"], ["a-1"])

    def test_unsafe_ids_never_reach_an_issue(self):
        ids = w.latest_version(ANTHROPIC["upstream"], lambda u: feed("ok-1", "@someone", "a`b", "x\n# y", "[l](u)"))
        self.assertEqual(ids, ["ok-1"])

    def test_an_empty_model_list_is_an_error(self):
        with self.assertRaises(ValueError):
            w.latest_version(ANTHROPIC["upstream"], lambda u: feed())

    def test_names_are_read_from_a_page_and_no_match_is_an_error(self):
        src = {"type": "regex_page", "url": "https://x", "pattern": r"\b(?:Composer|Grok) \d+(?:\.\d+)*\b"}
        page = "pool covers Grok 4.7 and Composer 2.5. Grok 4.7 (Fast)"
        self.assertEqual(w.latest_version(src, text=lambda u: page), ["Composer 2.5", "Grok 4.7"])
        with self.assertRaises(ValueError):
            w.latest_version(src, text=lambda u: "<html>redesigned</html>")

    def test_the_issue_lists_only_the_new_ids(self):
        body = w.issue_body(ANTHROPIC, ["a-3"], None, None)
        self.assertIn("- `a-3`", body)
        self.assertNotIn("a-1", body)


class MoreFeeds(unittest.TestCase):
    def test_pypi_brew_formula_and_latest_commit_on_a_path(self):
        def fetch(url):
            if "pypi.org" in url:
                return {"info": {"version": "1.2.3"}}
            if "formula/git.json" in url:
                return {"versions": {"stable": "2.98.0"}}
            self.assertEqual(url, "https://api.github.com/repos/o/r/commits?path=plugins%2Fx&per_page=1")
            return [{"sha": "0390402abcdef", "commit": {"committer": {"date": "2026-09-30T05:47:37Z"}}}]

        self.assertEqual(w.latest_version({"type": "pypi", "package": "p"}, fetch), "1.2.3")
        self.assertEqual(w.latest_version({"type": "brew_formula", "formula": "git"}, fetch), "2.98.0")
        src = {"type": "github_commit", "repo": "o/r", "path": "plugins/x"}
        self.assertEqual(w.latest_version(src, fetch), "2026.09.30-0390402")

    def test_a_cask_build_suffix_can_be_cut(self):
        src = {"type": "brew_cask", "cask": "github", "cut": "-"}
        self.assertEqual(w.latest_version(src, lambda u: {"version": "4.0.1-53be01da"}), "4.0.1")

    def test_a_version_that_could_inject_markdown_is_rejected(self):
        with self.assertRaises(ValueError):
            w.latest_version({"type": "npm", "package": "p"}, lambda u: {"version": "1.0 @everyone"})

    def test_a_new_hash_counts_as_newer_on_the_same_date_and_never_on_an_older_one(self):
        self.assertTrue(w.is_newer("2026.10.14-0aaaaaa", "2026.10.14-fbbbbbb"))
        self.assertFalse(w.is_newer("2026.10.13-fbbbbbb", "2026.10.14-0aaaaaa"))
        self.assertFalse(w.is_newer("2026.10.14-0aaaaaa", "2026.10.14-0aaaaaa"))

    def test_a_commit_date_is_not_compared_with_a_release_number(self):
        self.assertEqual(w.flag("1.0.0", "2026.11.06-cb421c8"), "")


class Updates(unittest.TestCase):
    tools = [
        {"id": "a", "name": "A", "update": "brew upgrade a"},
        {"id": "b", "name": "B", "update": "brew upgrade b"},
    ]

    def test_prints_commands_for_outdated_tools_only(self):
        out = w.update_lines(self.tools, {"a": "1.0.0", "b": "2.0.0"}, {"a": {"version": "1.1.0"}, "b": {"version": "2.0.0"}})
        self.assertEqual(out, ["# A 1.0.0 -> 1.1.0", "brew upgrade a"])

    def test_the_issue_shows_how_to_update(self):
        self.assertIn("brew upgrade a", w.issue_body(self.tools[0], "1.1.0", "1.0.0", "1.0.0"))


class Installed(unittest.TestCase):
    def test_brew_versions_come_from_cellar_directory_names(self):
        with tempfile.TemporaryDirectory() as d:
            for v in ("2.9.0", "2.47.1_2", ".keep"):
                (Path(d) / "git" / v).mkdir(parents=True)
            with mock.patch.object(w, "CELLAR", Path(d)):
                self.assertEqual(w.installed_version({"brew": "git"}), "2.47.1")
                self.assertIsNone(w.installed_version({"brew": "absent"}))


class ModelLists(unittest.TestCase):
    def test_only_ids_are_kept_from_a_cli_listing(self):
        out = "Default model: grok-4.6\n\nAvailable models:\n  * grok-4.6 (default)\n  - grok-4.5\nauto - Auto\ncomposer-2.5 - Composer 2.5 (current)\nTip: use --model\n"
        self.assertEqual(w.model_ids(out), ["auto", "composer-2.5", "grok-4.5", "grok-4.6"])

    def test_snapshot_records_ids_and_keeps_the_old_file_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cache = root / "cache.json"
            cache.write_text('{"identity": "me", "models": [{"slug": "gpt-9", "description": "long"}]}')
            entry = {"json": str(cache), "list": "models", "field": "slug", "dest": "codex.txt"}
            with mock.patch.object(w, "ROOT", root):
                w.record_listing(entry, None)
                self.assertEqual((root / "codex.txt").read_text(), "gpt-9\n")
                cache.write_text("broken")
                w.record_listing(entry, None)
                w.record_listing({"cmd": ["false"], "ids": True, "dest": "codex.txt"}, None)
                w.record_listing({"cmd": ["echo", "You are not authenticated.\n - grok-4.6"], "ids": True,
                                  "dest": "codex.txt"}, None)
                self.assertEqual((root / "codex.txt").read_text(), "gpt-9\n")


TOOLS = {t["id"]: t for t in json.loads((Path(__file__).resolve().parent.parent / "tools.json").read_text())["tools"]}


class Review(unittest.TestCase):
    def test_a_plain_text_version_feed(self):
        src = {"type": "text_url", "url": "https://x/latest"}
        self.assertEqual(w.latest_version(src, text=lambda u: "2.0.25\n"), "2.0.25")
        with self.assertRaises(ValueError):
            w.latest_version(src, text=lambda u: "<Error>NoSuchKey</Error>")

    def test_grok_cli_follows_the_unified_channel(self):
        self.assertEqual(TOOLS["grok-cli"]["upstream"]["url"], "https://x.ai/cli/unified/latest")

    def test_cursor_variants_are_their_own_models_but_fast_is_ignored(self):
        page = ("* Composer 2.5 Mini (SpaceXSI)\n* Composer 2.5 (Fast)\n* Grok 4.7 500k (Fast)\n"
                "* Grok 4.7 500k\n* Grok 4.7 Fast\n* Grok 4.8-mini\nGrok 4.7 uses the window. Composer 2.5. On")
        got = w.latest_version(TOOLS["models-cursor"]["upstream"], text=lambda u: page)
        self.assertEqual(got, ["Composer 2.5", "Composer 2.5 Mini", "Grok 4.7", "Grok 4.7 500k", "Grok 4.8-mini"])

    def test_a_final_release_is_newer_than_its_prereleases(self):
        self.assertTrue(w.is_newer("1.2.3", "1.2.3-rc.1"))
        self.assertFalse(w.is_newer("1.2.3-rc.1", "1.2.3"))
        self.assertTrue(w.is_newer("1.2.3-rc.2", "1.2.3-rc.1"))
        self.assertTrue(w.is_newer("1.2.4-beta.1", "1.2.3"))
        self.assertTrue(w.is_newer("0.1.18-nightly.20261223.1", "0.1.18-nightly.20261222.6600"))
        self.assertTrue(w.is_newer("4.0.1-53be01da", "4.0.0"))

    def test_update_commands_name_the_new_version(self):
        tool = {"id": "a", "name": "A", "update": "install a@{version}"}
        self.assertEqual(w.update_lines([tool], {"a": "1.0.0"}, {"a": {"version": "1.1.0"}})[1], "install a@1.1.0")
        self.assertIn("install a@1.1.0", w.issue_body(tool, "1.1.0", "1.0.0", "1.0.0"))

    def test_feed_versions_are_code_formatted_so_they_cannot_autolink(self):
        body = w.issue_body({"id": "a", "name": "A"}, "www.example.com", "1.0", None)
        self.assertIn("`www.example.com`", body)
        self.assertNotIn(" www.example.com", body)

    def test_a_commit_tracked_item_is_outdated_when_installed_before_the_commit(self):
        self.assertEqual(w.flag("2026.08.08", "2026.11.06-cb421c8"), "update available")
        self.assertEqual(w.flag("2026.12.20", "2026.09.30-0390402"), "")

    def test_every_commit_tracked_tool_has_a_dated_installed_reader(self):
        for t in TOOLS.values():
            if t["upstream"]["type"] == "github_commit":
                self.assertTrue(set(t.get("installed", {})) & {"claude_plugin_date", "skills_date", "mtime"}, t["id"])

    def test_dated_installed_readers_and_conda(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home / ".claude" / "plugins").mkdir(parents=True)
            (home / ".claude" / "plugins" / "installed_plugins.json").write_text(
                json.dumps({"plugins": {"p@m": [{"version": "1.0.0", "lastUpdated": "2026-08-08T07:00:00Z"}]}}))
            (home / ".agents").mkdir()
            (home / ".agents" / ".skill-lock.json").write_text(json.dumps({"skills": {
                "x": {"source": "o/r", "updatedAt": "2026-08-06T02:00:00Z"},
                "y": {"source": "o/r", "updatedAt": "2026-10-12T22:00:00Z"}}}))
            (home / "plugin.json").write_text("{}")
            os.utime(home / "plugin.json", (1_790_000_000, 1_790_000_000))
            meta = home / "conda-meta"
            meta.mkdir()
            for name in ("conda-25.11.1-py313_0", "conda-libmamba-solver-25.1.0-py_0", "python-3.13.11-h_0"):
                (meta / f"{name}.json").write_text("{}")
            with mock.patch.dict(os.environ, {"WORKFLOW_HOME": d}), mock.patch.object(w, "CONDA_META", meta):
                self.assertEqual(w.installed_version({"claude_plugin_date": "p@m"}), "2026.08.08")
                self.assertEqual(w.installed_version({"skills_date": "o/r"}), "2026.10.12")
                self.assertEqual(w.installed_version({"mtime": "~/plugin.json"}), "2026.09.21")
                self.assertEqual(w.installed_version({"conda": "conda"}), "25.11.1")
                self.assertIsNone(w.installed_version({"skills_date": "absent"}))


class IssueGitHub(w.GitHub):
    """Remembers what was posted, like the real thing between two runs whose state push failed."""

    def __init__(self):
        super().__init__("me/repo", "t")
        self.issues, self.comments = [], []

    def call(self, method, path, body=None):
        if method == "GET":
            return self.comments if "/comments" in path else self.issues
        if method == "POST" and path == "/issues":
            self.issues.append({"number": 7, "state": "open", "body": body["body"]})
            return self.issues[-1]
        if method == "POST" and path.endswith("/comments"):
            self.comments.append(body)
        return {}


class Idempotent(unittest.TestCase):
    tool = {"id": "a", "name": "A"}

    def test_the_same_version_is_posted_once(self):
        gh = IssueGitHub()
        gh.report(self.tool, "1.1.0", "1.0.0", None)
        self.assertEqual(gh.report(self.tool, "1.1.0", "1.0.0", None), "already in #7")
        gh.report(self.tool, "1.2.0", "1.0.0", None)
        gh.report(self.tool, "1.2.0", "1.0.0", None)
        self.assertEqual(len(gh.comments), 1)
        gh.issues[0]["state"] = "closed"
        self.assertEqual(gh.report(self.tool, "1.1.0", "1.0.0", None), "already in #7")

    def test_only_ids_not_yet_posted_are_added(self):
        gh = IssueGitHub()
        gh.report(self.tool, ["m-1"], None, None)
        gh.report(self.tool, ["m-1", "m-2"], None, None)
        self.assertNotIn("m-1", gh.comments[0]["body"])
        self.assertIn("`m-2`", gh.comments[0]["body"])
        self.assertEqual(gh.report(self.tool, ["m-2", "m-1"], None, None), "already in #7")


if __name__ == "__main__":
    unittest.main()
