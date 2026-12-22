#!/usr/bin/env python3
"""Keep a versioned record of the coding workflow and get told when its tools change.

  snapshot  copy the live config files into config/ (secrets redacted, home path -> ~),
            record installed versions in state/installed.json, refresh the README table
  check     ask each tool's release feed for its latest version; with --github, open or
            update one issue per tool that moved; with --write, save state/upstream.json
  status    installed vs latest-seen table
  updates   print how to update each outdated tool (runs nothing)
  scan      fail if anything in the repo looks like a secret or your git email

Stdlib only, so it runs the same on the Mac and on a GitHub runner.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import functools
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_FILE = ROOT / "tools.json"
SNAPSHOT_FILE = ROOT / "snapshot.json"
UPSTREAM_FILE = ROOT / "state" / "upstream.json"
INSTALLED_FILE = ROOT / "state" / "installed.json"
README = ROOT / "README.md"
CELLAR = Path("/opt/homebrew/Cellar")
CONDA_META = Path("/opt/miniconda3/conda-meta")


def home() -> Path:
    return Path(os.environ.get("WORKFLOW_HOME") or Path.home())


# ---------------------------------------------------------------- redaction

SECRET_RE = re.compile(
    "|".join(
        f"(?:{p})"
        for p in [
            r"ctx7sk-[A-Za-z0-9-]{8,}",
            r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}",
            r"gh[pousr]_[A-Za-z0-9]{30,}",
            r"github_pat_[A-Za-z0-9_]{30,}",
            r"xai-[A-Za-z0-9]{20,}",
            r"AIza[0-9A-Za-z_-]{35}",
            r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
            r"(?i:bearer)\s+[A-Za-z0-9._~+/-]{16,}",
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        ]
    )
)

# Only applied to config formats: in code, names like HEAVY_CONTEXT_TOKENS are constants, not secrets.
KEYED_RE = re.compile(
    r"""(?ix)
    (["']?[\w.-]*(?:api[_-]?key|token|secret|password|passwd|authorization|credential|private[_-]?key|cookie)[\w.-]*["']?
     \s*[:=]\s*)
    ("[^"\n]*"|'[^'\n]*'|[^\s,}\]\#]+)
    """
)
CONFIG_SUFFIXES = {".json", ".toml", ".env", ".yaml", ".yml", ".ini", ".cfg", ".plist", ""}
REDACTED = "<redacted>"


def _looks_secret(value: str) -> bool:
    v = value.strip("\"'")
    if len(v) < 12 or REDACTED in v:
        return False
    if re.fullmatch(r"(?i)[\d_.]+|true|false|null|none", v):
        return False
    if v.startswith(("$", "env:", "~", "/", "./", "http://", "https://")):
        return False
    return True


def redact(text: str, suffix: str, home_dir: str | None = None, email: str | None = None) -> str:
    home_dir = home_dir or str(home())
    text = text.replace(home_dir, "~")
    if email:
        text = text.replace(email, "<email>")
    text = SECRET_RE.sub(REDACTED, text)
    if suffix.lower() in CONFIG_SUFFIXES:

        def sub(m: re.Match) -> str:
            value = m.group(2)
            if not _looks_secret(value):
                return m.group(0)
            q = value[0] if value[0] in "\"'" else ""
            return f"{m.group(1)}{q}{REDACTED}{q}"

        text = KEYED_RE.sub(sub, text)
    return text


def git_email() -> str | None:
    try:
        out = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True, timeout=5, cwd=ROOT)
        return out.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


# ---------------------------------------------------------------- versions

VERSION_RE = re.compile(r"\d+\.\d+(?:\.\d+)?(?:[-+][0-9A-Za-z.-]+)?")


PRERELEASE_RE = re.compile(r"[-.]?(?:alpha|beta|rc|preview|pre|nightly|canary|dev)(?![a-z])")


def version_key(v: str) -> tuple:
    def parts(s: str) -> list[tuple[int, object]]:
        return [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.\-+_]", s) if p]

    v = v.lstrip("v")
    pre = PRERELEASE_RE.search(v)
    # 1.2.3 ranks above 1.2.3-rc.1: the middle element says "this is a final release".
    return (parts(v[: pre.start()]), 0, parts(v[pre.start():])) if pre else (parts(v), 1, [])


# Commit- and build-stamped versions: a date, then a hash that has no order of its own.
DATED_RE = re.compile(r"(\d{4}\.\d\d\.\d\d)-[0-9a-f]{7,}")


def is_newer(new: str | None, old: str | None) -> bool:
    if not new:
        return False
    if not old:
        return True
    a, b = DATED_RE.fullmatch(new), DATED_RE.fullmatch(old)
    if a and b:
        return a[1] > b[1] or (a[1] == b[1] and new != old)
    if re.match(r"v?\d", new) and re.match(r"v?\d", old):
        return version_key(new) > version_key(old)
    return new != old  # non-numeric "versions" such as a model name: any change counts


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        return out.returncode, (out.stdout or "") + "\n" + (out.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def _day(timestamp: str | None) -> str | None:
    return timestamp[:10].replace("-", ".") if timestamp else None


def installed_version(spec: dict) -> str | None:
    # Commit-tracked plugins and skills have no comparable version, only the day they were installed.
    if "claude_plugin_date" in spec:
        data = load_json(home() / ".claude" / "plugins" / "installed_plugins.json", {})
        entries = data.get("plugins", {}).get(spec["claude_plugin_date"], [])
        return _day(entries[0].get("lastUpdated")) if entries else None
    if "skills_date" in spec:
        skills = load_json(home() / ".agents" / ".skill-lock.json", {}).get("skills", {}).values()
        days = [k.get("updatedAt") for k in skills if k.get("source") == spec["skills_date"]]
        return _day(max(filter(None, days), default=None))
    if "mtime" in spec:
        try:
            stamp = Path(spec["mtime"].replace("~", str(home()), 1)).stat().st_mtime
        except OSError:
            return None
        return dt.datetime.fromtimestamp(stamp, dt.timezone.utc).strftime("%Y.%m.%d")
    if "conda" in spec:
        record = re.compile(re.escape(spec["conda"]) + r"-(\d[^-]*)-[^-]+\.json")
        found = [m[1] for p in CONDA_META.glob("*.json") if (m := record.fullmatch(p.name))]
        return max(found, key=version_key, default=None)
    if "brew" in spec:
        # Directory names, not `brew list`: brew writes to its own prefix and fails in a sandbox.
        try:
            found = [re.sub(r"_\d+$", "", p.name) for p in (CELLAR / spec["brew"]).iterdir() if p.name[0].isdigit()]
        except OSError:
            return None
        return max(found, key=version_key, default=None)
    if "plist" in spec:
        roots = spec["plist"] if isinstance(spec["plist"], list) else [spec["plist"]]
        for root in roots:
            p = Path(root) / "Contents" / "Info.plist"
            try:
                return plistlib.loads(p.read_bytes()).get("CFBundleShortVersionString")
            except OSError:
                continue
        return None
    if "claude_plugin" in spec:
        p = home() / ".claude" / "plugins" / "installed_plugins.json"
        try:
            entries = json.loads(p.read_text()).get("plugins", {}).get(spec["claude_plugin"], [])
        except (OSError, ValueError):
            return None
        return entries[0].get("version") if entries else None
    if "cmd" in spec:
        code, out = _run(spec["cmd"])
        if code != 0:
            return None
        # Skip noise lines (codesign errors, warnings) that some CLIs print first.
        for line in out.splitlines():
            if re.search(r"(?i)error|warning", line):
                continue
            m = VERSION_RE.search(line)
            if m:
                return m.group(0)
    return None


# ---------------------------------------------------------------- upstream feeds


def http_text(url: str, accept: str = "*/*") -> str:
    headers = {"User-Agent": "optimal-coding-workflow-version-check", "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def http_json(url: str) -> object:
    return json.loads(http_text(url, "application/json"))


def dig(data: object, path: str) -> object:
    for part in path.split("."):
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


# Feeds are untrusted text that ends up in issue titles and bodies: no markdown, mentions or newlines.
VERSION_SAFE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,99}")
NAME_SAFE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._:/-]{0,99}")
SET_TYPES = {"models_dev", "regex_page"}  # these list names; every other type gives one version


def listed_names(src: dict, fetch, text) -> list[str]:
    if src["type"] == "models_dev":
        found = fetch("https://models.dev/api.json")[src["provider"]]["models"]
    else:
        found = [m.group(0) for m in re.finditer(src["pattern"], text(src["url"]))]
    names = sorted({n for n in found if NAME_SAFE_RE.fullmatch(n) and not _excluded(n, src.get("exclude", []))})
    if not names:
        raise ValueError("no model names found: the source changed shape")
    return names


def latest_version(src: dict, fetch=http_json, text=http_text) -> str | list[str]:
    if src["type"] in SET_TYPES:
        return listed_names(src, fetch, text)
    version = _feed_version(src, fetch, text)
    if not VERSION_SAFE_RE.fullmatch(version):
        raise ValueError(f"unexpected characters in version: {version[:60]!r}")
    return version


def _feed_version(src: dict, fetch, text) -> str:
    kind = src["type"]
    if kind == "text_url":
        return text(src["url"]).strip()
    if kind == "npm":
        return fetch(f"https://registry.npmjs.org/{src['package']}/{src.get('tag', 'latest')}")["version"]
    if kind == "pypi":
        return fetch(f"https://pypi.org/pypi/{src['package']}/json")["info"]["version"]
    if kind == "github_release":
        if src.get("prerelease"):
            releases = fetch(f"https://api.github.com/repos/{src['repo']}/releases?per_page=10")
            wanted = src.get("tag_contains", "")
            tag = next(r["tag_name"] for r in releases if not r.get("draft") and wanted in r["tag_name"])
        else:
            tag = fetch(f"https://api.github.com/repos/{src['repo']}/releases/latest")["tag_name"]
        prefix = src.get("tag_prefix", "")
        return tag[len(prefix):] if prefix and tag.startswith(prefix) else tag
    if kind == "github_file":
        url = f"https://raw.githubusercontent.com/{src['repo']}/{src.get('ref', 'HEAD')}/{src['path']}"
        return str(dig(fetch(url), src["field"]))
    if kind == "github_commit":
        path = urllib.parse.quote(src["path"], safe="")
        commit = fetch(f"https://api.github.com/repos/{src['repo']}/commits?path={path}&per_page=1")[0]
        date = commit["commit"]["committer"]["date"][:10].replace("-", ".")
        return f"{date}-{commit['sha'][:7]}"
    if kind == "json_url":
        return str(dig(fetch(src["url"]), src["field"]))
    if kind == "brew_formula":
        return str(fetch(f"https://formulae.brew.sh/api/formula/{src['formula']}.json")["versions"]["stable"])
    if kind == "brew_cask":
        version = str(fetch(f"https://formulae.brew.sh/api/cask/{src['cask']}.json")["version"]).split(",")[0]
        # Some casks append a build id the app itself does not report.
        return version.split(src["cut"])[0] if "cut" in src else version
    raise ValueError(f"unknown upstream type {kind}")


# ---------------------------------------------------------------- files


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def today() -> str:
    return dt.date.today().isoformat()


# ---------------------------------------------------------------- snapshot


def _excluded(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _copy_file(src: Path, dest: Path, email: str | None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    try:
        text = data.decode()
    except UnicodeDecodeError:
        dest.write_bytes(data)
    else:
        dest.write_text(redact(text, src.suffix, email=email))
    dest.chmod(0o755 if os.access(src, os.X_OK) else 0o644)


MODEL_LINE_RE = re.compile(
    r"^\s*(?:[*-]\s+)?(auto|[a-z][a-z0-9._]*(?:-[a-z0-9._]+)+)(?:\s+(?:-\s.*|\(.*\)))?\s*$", re.M
)


def model_ids(output: str) -> list[str]:
    return sorted(set(MODEL_LINE_RE.findall(output)))


def _listing(entry: dict) -> str | None:
    """Text to record, or None to keep the last good copy."""
    if "json" in entry:
        data = load_json(Path(entry["json"].replace("~", str(home()), 1)), {})
        ids = [str(m.get(entry["field"], "")) for m in data.get(entry["list"], [])]
        ids = [i for i in ids if NAME_SAFE_RE.fullmatch(i)]
        return "".join(f"{i}\n" for i in ids) or None
    try:
        out = subprocess.run(entry["cmd"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    if not entry.get("ids"):
        return out.stdout
    # grok exits 0 with a stale built-in list when logged out.
    if "not authenticated" in (out.stdout + out.stderr).lower():
        return None
    return "".join(f"{i}\n" for i in model_ids(out.stdout)) or None


def record_listing(entry: dict, email: str | None) -> None:
    source = entry.get("json") or " ".join(entry["cmd"])
    text = _listing(entry)
    if text is None:
        print(f"skip (failed, kept the old copy): {source}", file=sys.stderr)
        return
    dest = ROOT / entry["dest"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(redact(text, ".txt", email=email))
    print(f"recorded: {source} -> {entry['dest']}")


def record_installed() -> None:
    previous = load_json(INSTALLED_FILE, {}).get("tools", {})
    installed = {"recorded": today(), "tools": {}}
    for t in load_json(TOOLS_FILE, {}).get("tools", []):
        if "installed" in t:
            installed["tools"][t["id"]] = installed_version(t["installed"]) or previous.get(t["id"])
    save_json(INSTALLED_FILE, installed)
    print(f"recorded installed versions -> {INSTALLED_FILE.relative_to(ROOT)}")


def cmd_snapshot(args) -> int:
    spec = load_json(SNAPSHOT_FILE, {})
    excludes = spec.get("exclude", [])
    email = git_email()
    for entry in spec.get("files", []):
        src = Path(os.path.expanduser(entry["src"].replace("~", str(home()), 1)))
        dest = ROOT / entry["dest"]
        if not src.exists():
            print(f"skip (missing): {entry['src']}", file=sys.stderr)
            continue
        if src.is_dir():
            if dest.exists():
                shutil.rmtree(dest)  # so files deleted on the Mac disappear here too
            for f in sorted(src.rglob("*")):
                rel = f.relative_to(src)
                if f.is_file() and not any(_excluded(part, excludes) for part in rel.parts):
                    _copy_file(f, dest / rel, email)
        else:
            _copy_file(src, dest, email)
        print(f"copied: {entry['src']} -> {entry['dest']}")

    for entry in spec.get("commands", []):
        record_listing(entry, email)

    record_installed()
    render_readme()
    return cmd_scan(args)


# ---------------------------------------------------------------- check


def update_command(tool: dict, new: str | None) -> str:
    return tool.get("update", "# no update step configured in tools.json").replace("{version}", new or "")


def marker(item: str) -> str:
    """Hidden in what we post, so a run whose state never got pushed does not post it again."""
    return f"<!-- reported:{item} -->"


def issue_body(tool: dict, new: str | list[str], old: str | None, installed: str | None) -> str:
    if isinstance(new, list):
        changelog = tool.get("changelog", "")
        headline = [f"**{tool['name']}**: {len(new)} not seen before.", "", *[f"- `{n}`" for n in new]]
    else:
        changelog = tool.get("changelog", "").replace("{version}", new)
        headline = [
            # Code spans: a version such as www.example.com would otherwise become a link.
            f"**{tool['name']}** `{new}` is out (last recorded: `{old or 'none'}`; "
            f"on the Mac at last snapshot: `{installed or 'n/a'}`)."
        ]
    lines = [
        *headline,
        "",
        f"- Release notes: {changelog}" if changelog else "- Release notes: (no link configured in tools.json)",
        f"- Role in the workflow: {tool.get('role', '')}",
        "",
        "### How to update",
        "```",
        update_command(tool, None if isinstance(new, list) else new),
        "```",
        "",
        "### What to look for",
        tool.get("watch", "Anything that changes how the workflow uses this tool."),
        "",
        "### Files that may need changing",
        *[f"- `{p}`" for p in tool.get("affects", [])],
        "",
        "### Checklist",
        "- [ ] Read the release notes",
        "- [ ] Update it on the Mac (if it doesn't auto-update)",
        "- [ ] Change the workflow if needed, then run `python3 scripts/workflow.py snapshot` and commit",
        "- [ ] Close with one line: what changed, or \"no workflow change\"",
        "",
        "<!-- for agents: read the release notes above, compare against the files listed, and open a PR",
        "     that edits setup/ and config/ only when a change is required; otherwise comment why not. -->",
        *[marker(i) for i in (new if isinstance(new, list) else [new])],
    ]
    return "\n".join(lines)


class GitHub:
    def __init__(self, repo: str, token: str):
        self.repo, self.token = repo, token

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(
            f"https://api.github.com/repos/{self.repo}{path}",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "optimal-coding-workflow-version-check",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else None

    def ensure_label(self, name: str, color: str) -> None:
        try:
            self.call("POST", "/labels", {"name": name, "color": color})
        except urllib.error.HTTPError as e:
            if e.code != 422:  # 422 = already exists
                raise

    def _already_posted(self, issues: list[dict], items: list[str]) -> tuple[list[str], int | None]:
        """Returns the items no recent issue mentions yet, and an issue that mentions one that is."""
        fresh, where = list(items), None
        for issue in issues:
            n = issue["number"]
            comments = self.call("GET", f"/issues/{n}/comments?per_page=100") or []
            posted = "\n".join(str(c.get("body") or "") for c in [issue, *comments])
            seen = [i for i in fresh if marker(i) in posted]
            if seen:
                where = where or n
                fresh = [i for i in fresh if i not in seen]
        return fresh, where

    def report(self, tool: dict, new: str | list[str], old: str | None, installed: str | None) -> str:
        label = f"tool:{tool['id']}"
        self.ensure_label("tool-update", "1d76db")
        self.ensure_label(label, "c5def5")
        issues = self.call("GET", f"/issues?state=all&labels=tool-update,{label}&per_page=5") or []
        issues = [i for i in issues if "pull_request" not in i]
        fresh, where = self._already_posted(issues, new if isinstance(new, list) else [new])
        if not fresh:
            return f"already in #{where}"
        if isinstance(new, list):
            new = fresh
            title = f"{tool['name']}: new {', '.join(new)}"[:200]
            comment = f"Also new: {', '.join(f'`{n}`' for n in new)}"
        else:
            title = f"{tool['name']} {new}: review for workflow changes"
            changelog = tool.get("changelog", "").replace("{version}", new)
            comment = f"Now `{new}` (was `{old}`). {changelog}".strip()
        open_issues = [i for i in issues if i.get("state", "open") == "open"]
        if open_issues:
            n = open_issues[0]["number"]
            comment = "\n".join([comment, *[marker(i) for i in fresh]])
            self.call("POST", f"/issues/{n}/comments", {"body": comment})
            self.call("PATCH", f"/issues/{n}", {"title": title})
            return f"updated #{n}"
        body = {"title": title, "body": issue_body(tool, new, old, installed), "labels": ["tool-update", label]}
        owner = self.repo.split("/")[0]
        try:
            issue = self.call("POST", "/issues", {**body, "assignees": [owner]})
        except urllib.error.HTTPError as e:
            if e.code != 422:
                raise
            issue = self.call("POST", "/issues", body)
        return f"opened #{issue['number']}"


def run_check(tools: list[dict], upstream: dict, installed: dict, fetch=http_json, github: GitHub | None = None,
              text=http_text):
    """Returns (changes, errors, new_upstream). Pure apart from fetch/text/github, so it is testable."""
    upstream = json.loads(json.dumps(upstream))
    changes, errors = [], []
    fetch = functools.lru_cache(maxsize=None)(fetch)  # several entries read the same feed
    for tool in tools:
        tid = tool["id"]
        try:
            latest = latest_version(tool["upstream"], fetch, text)
        except Exception as e:  # one broken feed must not hide the others
            errors.append((tid, f"{type(e).__name__}: {e}"))
            continue
        entry = upstream.setdefault(tid, {})
        entry["checked"] = today()
        many = isinstance(latest, list)
        key = "ids" if many else "version"
        old = entry.get(key)
        if old is None:  # first sighting: a silent baseline, or adding a tool would open an issue
            entry[key], entry["seen"] = latest, today()
            continue
        new = [n for n in latest if n not in old] if many else latest
        if not (new if many else is_newer(new, old)):
            continue
        note = ""
        if github:
            try:
                note = github.report(tool, new, None if many else old, None if many else installed.get(tid))
            except Exception as e:  # leave it unrecorded so the next run retries
                errors.append((tid, f"issue not filed: {type(e).__name__}: {e}"))
                continue
            # Recording is what silences a release, so only a run that filed the issue may do it.
            # Names are kept even after a feed drops them, so one that comes back is not new again.
            entry[key], entry["seen"] = sorted({*old, *new}) if many else new, today()
        changes.append((tid, None if many else old, ", ".join(new) if many else new, note))
    return changes, errors, upstream


def cmd_check(args) -> int:
    tools = load_json(TOOLS_FILE, {}).get("tools", [])
    if args.only:
        tools = [t for t in tools if t["id"] in args.only]
    installed = load_json(INSTALLED_FILE, {}).get("tools", {})
    github = None
    if args.github:
        repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
        if not (repo and token):
            print("--github needs GITHUB_REPOSITORY and GITHUB_TOKEN", file=sys.stderr)
            return 2
        github = GitHub(repo, token)
    changes, errors, new_upstream = run_check(tools, load_json(UPSTREAM_FILE, {}), installed, github=github)

    out = ["| Tool | Was | Now | Issue |", "|---|---|---|---|"]
    out += [f"| {t} | {f'`{o}`' if o else '-'} | `{n}` | {note or '-'} |" for t, o, n, note in changes]
    report = "\n".join(out) if changes else "No tool has a new version."
    if errors:
        report += "\n\n**Failed** (a feed error means its source in tools.json needs fixing):\n" + "\n".join(f"- {t}: {e}" for t, e in errors)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(report + "\n")
    if args.write:
        save_json(UPSTREAM_FILE, new_upstream)
        render_readme()
    return 1 if errors else 0


# ---------------------------------------------------------------- status / readme


def flag(installed: str | None, latest: str | None) -> str:
    if not (installed and latest):
        return ""
    commit = DATED_RE.fullmatch(latest)
    if commit and re.fullmatch(r"\d{4}\.\d\d\.\d\d", installed):
        return "update available" if commit[1] > installed else ""
    if bool(DATED_RE.fullmatch(installed)) != bool(commit):
        return ""  # a release number and a commit date say nothing about each other
    if is_newer(latest, installed):
        return "update available"
    # A feed older than what is installed would never raise an alert.
    return "feed behind: check its source" if is_newer(installed, latest) else ""


def update_lines(tools: list[dict], installed: dict, upstream: dict) -> list[str]:
    lines = []
    for t in tools:
        i, u = installed.get(t["id"]), upstream.get(t["id"], {}).get("version")
        if flag(i, u) == "update available":
            lines += [f"# {t['name']} {i} -> {u}", update_command(t, u)]
    return lines


def cmd_updates(args) -> int:
    lines = update_lines(
        load_json(TOOLS_FILE, {}).get("tools", []),
        load_json(INSTALLED_FILE, {}).get("tools", {}),
        load_json(UPSTREAM_FILE, {}),
    )
    print("\n".join(lines) or "# Nothing is outdated.")
    return 0


def status_rows() -> list[tuple[str, str, str, str, str]]:
    tools = load_json(TOOLS_FILE, {}).get("tools", [])
    inst = load_json(INSTALLED_FILE, {}).get("tools", {})
    up = load_json(UPSTREAM_FILE, {})
    rows = []
    for t in tools:
        entry = up.get(t["id"], {})
        i, u = inst.get(t["id"]), entry.get("version")
        if "ids" in entry:
            u = f"{len(entry['ids'])} models"
        rows.append((t["name"], t.get("role", ""), i or "-", u or "-", flag(i, u)))
    return rows


def render_readme() -> None:
    if not README.exists():
        return
    text = README.read_text()
    start, end = "<!-- stack:start -->", "<!-- stack:end -->"
    if start not in text or end not in text:
        return
    inst = load_json(INSTALLED_FILE, {})
    lines = [
        start,
        "| Tool | Role | On the Mac | Latest seen | |",
        "|---|---|---|---|---|",
        *[f"| {n} | {r} | {i} | {u} | {f} |" for n, r, i, u, f in status_rows()],
        "",
        f"_Mac versions recorded {inst.get('recorded', 'never')}; latest versions checked daily by the "
        "`check-updates` workflow._",
        end,
    ]
    pre, rest = text.split(start, 1)
    post = rest.split(end, 1)[1]
    README.write_text(pre + "\n".join(lines) + post)


def cmd_status(args) -> int:
    for n, _r, i, u, f in status_rows():
        print(f"{n:28} {i:34} {u:34} {f}")
    return 0


# ---------------------------------------------------------------- scan


def repo_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True
        )
        return [ROOT / p for p in out.stdout.splitlines() if p]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def cmd_scan(args) -> int:
    email = git_email()
    hits = []
    for path in repo_files():
        if not path.is_file() or path.resolve() == Path(__file__).resolve():
            continue  # this file holds the patterns themselves
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if SECRET_RE.search(line) or (email and email in line):
                hits.append(f"{path.relative_to(ROOT)}:{n}")
            elif str(home()) in line and str(home()) != "/":
                hits.append(f"{path.relative_to(ROOT)}:{n} (home path)")
    if hits:
        print("Possible secrets or personal details (not committed until fixed):", file=sys.stderr)
        print("\n".join(f"  {h}" for h in hits), file=sys.stderr)
        return 1
    print("scan: clean")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("snapshot").set_defaults(fn=cmd_snapshot)
    c = sub.add_parser("check")
    c.add_argument("--write", action="store_true", help="update state/upstream.json (new releases only with --github)")
    c.add_argument("--github", action="store_true", help="open/update an issue per changed tool")
    c.add_argument("--only", nargs="*", help="tool ids to check")
    c.set_defaults(fn=cmd_check)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("updates").set_defaults(fn=cmd_updates)
    sub.add_parser("scan").set_defaults(fn=cmd_scan)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
