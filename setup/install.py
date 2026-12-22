#!/usr/bin/env python3
"""Install the workflow on this Mac.

    python3 setup/install.py check   show what would change (exit 1 if anything)
    python3 setup/install.py apply   write it

One command for every agent's instruction file (built from setup/instructions/),
agent-usage, Grok CLI's compat switches, the sandbox (sandbox.py) and Claude's
token settings (tune.py). A tool that is not installed is skipped.

In an instruction file only the block between the workflow markers is managed;
your own text around it stays. Each file is backed up once as <name>.bak-install.
"""
import difflib
import os
import re
import shutil
import subprocess
import sys

from sandbox import Conflict, managed_span, path_of, read, write

HERE = os.path.dirname(os.path.abspath(__file__))
BEGIN = "<!-- workflow: managed by setup/install.py -->"
END = "<!-- /workflow -->"
BACKUP = ".bak-install"
TITLE = "# Coding workflow (shared by Claude Code, Codex, Antigravity and Grok)\n"
FRONTMATTER = "---\ndescription: Shared coding workflow\nalwaysApply: true\n---\n\n"

# (tool folder, instruction file, parts from instructions/)
TARGETS = [
    (".claude", "CLAUDE.md", ["shared", "claude", "routing"]),
    (".codex", "AGENTS.md", ["shared", "routing", "codex"]),
    (".gemini", "GEMINI.md", ["shared", "routing", "antigravity"]),
    (".grok", "rules/workflow.md", ["shared", "routing", "grok-cli"]),
    (".cursor", "rules/workflow.mdc", ["shared", "routing"]),  # Grok Build
]

# A section runs to the next of these. Lower-case "# ..." lines are comments inside one.
BOUNDARY = re.compile(r"(## |# [A-Z]|<!--)")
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
    kept, where, dropping = [], None, False
    for line in text.splitlines(keepends=True):
        if BOUNDARY.match(line):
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
    if where is None:
        # Compact Instructions has to stay last, or the block would join the compaction prompt.
        marker = re.search(r"^# Compact Instructions$", text, re.M)
        where = marker.start() if marker else len(text)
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
        if not re.search(r"(?m)^\[compat\.claude\]", text):
            out[config] = text + read(os.path.join(HERE, "grok-compat.toml"))
    out[path_of(".local", "bin", "agent-usage")] = read(os.path.join(HERE, "..", "scripts", "usage.py"))
    return {path: text for path, text in out.items() if text != read(path)}


def main(argv):
    if argv not in (["apply"], ["check"]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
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
        write(path, text)
        if path.endswith("agent-usage"):
            os.chmod(path, 0o755)
        print(f"updated: {path}")
    failed = 1 if changes and argv == ["check"] else 0
    sys.stdout.flush()
    for script in ("sandbox.py", "tune.py"):
        failed |= subprocess.run([sys.executable, os.path.join(HERE, script), *argv]).returncode
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
