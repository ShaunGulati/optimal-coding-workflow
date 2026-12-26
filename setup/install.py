#!/usr/bin/env python3
"""Install the workflow on this Mac or Linux machine.

    python3 setup/install.py check   show what would change (exit 1 if anything)
    python3 setup/install.py apply   write it

One command for every agent's instruction file (built from setup/instructions/),
the routing table and orchestrator playbooks a lead loads on demand, agent-usage, agent-playbook,
the launchd job that copies usage figures where every sandbox can read them,
Grok CLI's compat switches, the sandbox (sandbox.py) and Claude's token settings (tune.py).
A tool that is not installed is skipped, and so is the sandbox anywhere but macOS.

In an instruction file only the block between the workflow markers is managed;
your own text around it stays. Each file is backed up once as <name>.bak-install.
Grok's rules/context7.md, the routing table, orchestrator playbooks, agent-usage and agent-playbook
are replaced whole. Nothing is written if sandbox.py finds a conflict.
"""
import difflib
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tomllib

from sandbox import Conflict, managed_span, path_of, platform, read, write
from sandbox import plan as sandbox_plan

HERE = os.path.dirname(os.path.abspath(__file__))
BEGIN = "<!-- workflow: managed by setup/install.py -->"
END = "<!-- /workflow -->"
BACKUP = ".bak-install"
TITLE = "# Coding workflow (shared by Claude Code, Codex, Antigravity and Grok)\n"
FRONTMATTER = "---\ndescription: Shared coding workflow\nalwaysApply: true\n---\n\n"

# (tool folder, instruction file, parts from instructions/)
TARGETS = [
    (".claude", "CLAUDE.md", ["shared", "claude", "routing-pointer"]),
    (".codex", "AGENTS.md", ["shared", "routing-pointer", "codex"]),
    (".gemini", "GEMINI.md", ["shared", "routing-pointer", "antigravity"]),
    (".grok", "rules/workflow.md", ["shared", "routing-pointer", "grok-cli"]),
    (".cursor", "rules/workflow.mdc", ["shared", "routing-pointer"]),  # Grok Build
]

# Antigravity's terminal cannot open T3's caches, so this job copies the figures out.
JOB = "local.agent-usage"

# A section runs to the next heading or marker, so the owner's own subsections survive.
BOUNDARY = re.compile(r"(#{1,6} |<!--)")
# Except these comments in the pstack model lists, as earlier installs wrote them.
COMMENT = re.compile(r"# (Replaces |defaults: |budget: |gemini-4-neon|rejected, )")
# Headings an earlier installer wrote that the block no longer uses.
RETIRED = {"## Shared with the other agents"}


def source(name):
    return read(os.path.join(HERE, "instructions", name))


def block(tool, parts):
    body = "\n".join(source(f"{part}.md").strip() + "\n" for part in parts)
    # CLAUDE.md has the owner's own title.
    return f"{BEGIN}\n{'' if tool == '.claude' else TITLE + chr(10)}{body}{END}\n"


def without_sections(text, headings):
    """Drop the sections a pre-marker install wrote. Returns (text, where the first one was)."""
    kept, where, dropping, pstack = [], None, False, False
    for line in text.splitlines(keepends=True):
        if BOUNDARY.match(line) and not (pstack and COMMENT.match(line)):
            pstack = line.startswith("## pstack model configuration")
            dropping = line.rstrip() in headings
            if dropping and where is None:
                where = sum(map(len, kept))
        if not dropping:
            kept.append(line)
    return "".join(kept), where


def joined(before, new, after):
    before, after = before.rstrip("\n"), after.strip("\n")
    return (before + "\n\n" if before else "") + new + ("\n" + after + "\n" if after else "")


def render(path, text, tool, parts):
    new = block(tool, parts)
    span = managed_span(path, text, BEGIN, END)
    if span:
        return text[: span[0]] + new + text[span[1] :]
    headings = {line.rstrip() for line in new.splitlines() if BOUNDARY.match(line) and line not in (BEGIN, END)}
    text, where = without_sections(text, headings | RETIRED)
    # Compact Instructions has to stay last, or the block would join the compaction prompt.
    marker = re.search(r"^# Compact Instructions[ \t\r]*$", text, re.M)
    last = marker.start() if marker else len(text)
    where = last if where is None else min(where, last)
    out = joined(text[:where], new, text[where:])
    return FRONTMATTER + out if path.endswith(".mdc") and not out.startswith("---") and not text.strip() else out


def plan():
    """{path: new text} for every file that would change."""
    out = {}
    for tool, name, parts in TARGETS:
        if os.path.isdir(path_of(tool)):
            path = path_of(tool, name)
            out[path] = render(path, read(path), tool, parts)
    if os.path.isdir(path_of(".grok")):
        out[path_of(".grok", "rules", "context7.md")] = source("context7.md")
        config = path_of(".grok", "config.toml")
        text = read(config)
        tables = read(os.path.join(HERE, "grok-compat.toml")).strip().split("\n\n")
        try:
            present = tomllib.loads(text).get("compat", {})
        except tomllib.TOMLDecodeError as error:
            raise Conflict(f"{config} is not valid TOML: {error}") from error
        missing = [table for table in tables if table.splitlines()[0].strip("[]").split(".")[1] not in present]
        if missing:
            out[config] = text + "".join(f"\n{table}\n" for table in missing)
    # Kept out of the instruction files so that delegated children do not load them.
    share = path_of(".local", "share", "agent-workflow")
    for name in ("routing.md", "playbook-ultracode.md", "playbook-persistent.md"):
        out[os.path.join(share, name)] = source(name)
    out[path_of(".local", "bin", "agent-usage")] = read(os.path.join(HERE, "..", "scripts", "usage.py"))
    out[path_of(".local", "bin", "agent-playbook")] = read(os.path.join(HERE, "..", "scripts", "playbook.py"))
    if platform() == "darwin" and os.path.isdir(path_of(".gemini")):
        out[job_path()] = job()
    executables = {path_of(".local", "bin", "agent-usage"), path_of(".local", "bin", "agent-playbook")}
    return {
        path: text
        for path, text in out.items()
        if text != read(path) or (path in executables and os.path.exists(path) and not os.access(path, os.X_OK))
    }


def job_path():
    return path_of("Library", "LaunchAgents", f"{JOB}.plist")


def job():
    return plistlib.dumps({
        "Label": JOB,
        "ProgramArguments": ["/usr/bin/python3", path_of(".local", "bin", "agent-usage"), "--export"],
        "RunAtLoad": True,
        "StartInterval": 60,
    }).decode()


def load_job(changed):
    """Start the job, or restart it when its definition changed. Not under a test home."""
    if os.environ.get("TARGET_HOME") or not os.path.exists(job_path()):
        return 0
    domain = f"gui/{os.getuid()}"
    loaded = subprocess.run(["launchctl", "print", f"{domain}/{JOB}"], capture_output=True).returncode == 0
    if loaded and not changed:
        return 0
    if loaded:
        subprocess.run(["launchctl", "bootout", f"{domain}/{JOB}"])
    return int(subprocess.run(["launchctl", "bootstrap", domain, job_path()]).returncode != 0)


def dropped(old, new):
    """Lines of the installed file that the new one no longer has."""
    kept = set(new.splitlines())
    return [line for line in old.splitlines() if line.strip() and line not in kept]


def main(argv):
    if argv not in (["apply"], ["check"]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        sandbox_plan()  # its conflicts have to stop everything, not only its own step
        changes = plan()
    except Conflict as error:
        print(f"nothing changed: {error}")
        return 1
    for path, text in changes.items():
        if argv == ["check"]:
            print(f"differs: {path}")
            if path.endswith((".md", ".mdc")):
                sys.stdout.writelines(difflib.unified_diff(
                    read(path).splitlines(True), text.splitlines(True), "installed", "repo"))
            continue
        if os.path.exists(path) and not os.path.exists(path + BACKUP):
            shutil.copy2(path, path + BACKUP)
        if path.endswith((".md", ".mdc")):
            for line in dropped(read(path), text):
                print(f"removed from {path} (kept in the backup): {line}")
        write(path, text)
        if path.endswith(("agent-usage", "agent-playbook")):
            os.chmod(path, 0o755)
        print(f"updated: {path}")
    failed = 1 if changes and argv == ["check"] else 0
    if argv == ["apply"] and platform() == "darwin":
        failed |= load_job(job_path() in changes)
    sys.stdout.flush()
    for script in ("sandbox.py", "tune.py"):
        failed |= subprocess.run([sys.executable, os.path.join(HERE, script), *argv]).returncode
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
