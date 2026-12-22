#!/usr/bin/env python3
"""Keep a versioned record of the coding workflow and get told when its tools change.

  snapshot  copy the live config files into config/ (secrets redacted, home path -> ~),
            record installed versions in state/installed.json, refresh the README table
  check     ask each tool's release feed for its latest version; with --github, open or
            update one issue per tool that moved; with --write, save state/upstream.json
  status    installed vs latest-seen table
  scan      fail if anything in the repo looks like a secret or your git email

Stdlib only, so it runs the same on the Mac and on a GitHub runner.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_FILE = ROOT / "tools.json"
SNAPSHOT_FILE = ROOT / "snapshot.json"
UPSTREAM_FILE = ROOT / "state" / "upstream.json"
INSTALLED_FILE = ROOT / "state" / "installed.json"
README = ROOT / "README.md"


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


def version_key(v: str) -> list[tuple[int, object]]:
    return [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.\-+_]", v.lstrip("v")) if p]


def is_newer(new: str | None, old: str | None) -> bool:
    if not new:
        return False
    if not old:
        return True
    if re.match(r"v?\d", new) and re.match(r"v?\d", old):
        return version_key(new) > version_key(old)
    return new != old  # non-numeric "versions" such as a model name: any change counts


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        return out.returncode, (out.stdout or "") + "\n" + (out.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def installed_version(spec: dict) -> str | None:
    if "plist" in spec:
        p = Path(spec["plist"]) / "Contents" / "Info.plist"
        try:
            return plistlib.loads(p.read_bytes()).get("CFBundleShortVersionString")
        except OSError:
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


def http_json(url: str) -> object:
    headers = {"User-Agent": "optimal-coding-workflow-version-check", "Accept": "application/json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def dig(data: object, path: str) -> object:
    for part in path.split("."):
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


def latest_version(src: dict, fetch=http_json) -> str:
    kind = src["type"]
    if kind == "npm":
        return fetch(f"https://registry.npmjs.org/{src['package']}/{src.get('tag', 'latest')}")["version"]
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
    if kind == "json_url":
        return str(dig(fetch(src["url"]), src["field"]))
    if kind == "brew_cask":
        return str(fetch(f"https://formulae.brew.sh/api/cask/{src['cask']}.json")["version"]).split(",")[0]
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

    for extra in spec.get("commands", []):
        code, _ = _run(extra["cmd"])
        dest = ROOT / extra["dest"]
        if code != 0:  # keep the last good copy rather than recording an error
            print(f"skip (exit {code}): {' '.join(extra['cmd'])}", file=sys.stderr)
            continue
        out = subprocess.run(extra["cmd"], capture_output=True, text=True, timeout=60).stdout
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(redact(out, ".txt", email=email))
        print(f"recorded: {' '.join(extra['cmd'])} -> {extra['dest']}")

    tools = load_json(TOOLS_FILE, {})
    previous = load_json(INSTALLED_FILE, {})
    installed = {"recorded": today(), "tools": {}, "supporting": {}}
    for group, items in (("tools", tools.get("tools", [])), ("supporting", tools.get("supporting", []))):
        for t in items:
            if "installed" in t:
                v = installed_version(t["installed"]) or previous.get(group, {}).get(t["id"])
                installed[group][t["id"]] = v
    save_json(INSTALLED_FILE, installed)
    print(f"recorded installed versions -> {INSTALLED_FILE.relative_to(ROOT)}")
    render_readme()
    return cmd_scan(args)


# ---------------------------------------------------------------- check


def issue_body(tool: dict, new: str, old: str | None, installed: str | None) -> str:
    changelog = tool.get("changelog", "").replace("{version}", new)
    lines = [
        f"**{tool['name']} {new}** is out (last recorded: {old or 'none'}; on the Mac at last snapshot: {installed or 'n/a'}).",
        "",
        f"- Release notes: {changelog}" if changelog else "- Release notes: (no link configured in tools.json)",
        f"- Role in the workflow: {tool.get('role', '')}",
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

    def report(self, tool: dict, new: str, old: str | None, installed: str | None) -> str:
        label = f"tool:{tool['id']}"
        self.ensure_label("tool-update", "1d76db")
        self.ensure_label(label, "c5def5")
        title = f"{tool['name']} {new}: review for workflow changes"
        open_issues = self.call("GET", f"/issues?state=open&labels=tool-update,{label}&per_page=5") or []
        open_issues = [i for i in open_issues if "pull_request" not in i]
        if open_issues:
            n = open_issues[0]["number"]
            changelog = tool.get("changelog", "").replace("{version}", new)
            self.call("POST", f"/issues/{n}/comments", {"body": f"Now **{new}** (was {old}). {changelog}".strip()})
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


def run_check(tools: list[dict], upstream: dict, installed: dict, fetch=http_json, github: GitHub | None = None):
    """Returns (changes, errors, new_upstream). Pure apart from fetch/github, so it is testable."""
    upstream = json.loads(json.dumps(upstream))
    changes, errors = [], []
    for tool in tools:
        tid = tool["id"]
        try:
            latest = latest_version(tool["upstream"], fetch)
        except Exception as e:  # one broken feed must not hide the others
            errors.append((tid, f"{type(e).__name__}: {e}"))
            continue
        entry = upstream.setdefault(tid, {})
        old = entry.get("version")
        entry["checked"] = today()
        if is_newer(latest, old):
            note = ""
            if github:
                try:
                    note = github.report(tool, latest, old, installed.get(tid))
                except Exception as e:  # leave the version unrecorded so the next run retries
                    errors.append((tid, f"issue not filed: {type(e).__name__}: {e}"))
                    continue
            changes.append((tid, old, latest, note))
            # Recording is what silences a release, so only a run that filed the issue may do it.
            if github or not old:
                entry["version"], entry["seen"] = latest, today()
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
    out += [f"| {t} | {o or '-'} | {n} | {note or '-'} |" for t, o, n, note in changes]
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
    if is_newer(latest, installed):
        return "update available"
    # A feed older than what is installed would never raise an alert.
    return "feed behind: check its source" if is_newer(installed, latest) else ""


def status_rows() -> list[tuple[str, str, str, str, str]]:
    tools = load_json(TOOLS_FILE, {}).get("tools", [])
    inst = load_json(INSTALLED_FILE, {}).get("tools", {})
    up = load_json(UPSTREAM_FILE, {})
    rows = []
    for t in tools:
        i, u = inst.get(t["id"]), up.get(t["id"], {}).get("version")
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
        "Supporting: " + ", ".join(f"{k} {v or '-'}" for k, v in inst.get("supporting", {}).items()),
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
    sub.add_parser("scan").set_defaults(fn=cmd_scan)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
