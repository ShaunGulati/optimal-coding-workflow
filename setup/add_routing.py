"""Insert or replace the routing section in each agent's instruction file.

The section goes before a marker heading that must stay last (pstack config,
Claude's Compact Instructions), or at the end. Re-running replaces it.
Each file changed is backed up as <name>.bak-routing.
"""
import os
import re
import shutil
import sys

HOME = os.environ.get("TARGET_HOME") or os.path.expanduser("~")
SRC = os.path.dirname(os.path.abspath(__file__))
HEADING = "## Routing (T3 Code `delegate_task`)"
# install.sh once appended this after "# Compact Instructions", which made it
# part of the compaction prompt; it is moved back above the marker.
MISPLACED = "## Shared with the other agents"
TARGETS = [
    (".claude/CLAUDE.md", "# Compact Instructions"),
    (".codex/AGENTS.md", "## pstack"),
    (".gemini/GEMINI.md", "## pstack"),
    (".grok/rules/workflow.md", "## pstack"),
    (".cursor/rules/workflow.mdc", None),
]


def split_section(lines, heading):
    """Return (lines without the section, the section's lines)."""
    kept, section, inside = [], [], False
    for line in lines:
        if line.rstrip("\n") == heading:
            inside = True
        elif inside and re.match(r"#{1,2} ", line):
            inside = False
        (section if inside else kept).append(line)
    while section and not section[-1].strip():
        section.pop()
    while kept and not kept[-1].strip():
        kept.pop()
    if kept:
        kept[-1] = kept[-1].rstrip("\n") + "\n"
    return kept, [line if line.endswith("\n") else line + "\n" for line in section]


def insert(lines, section, marker):
    index = next((i for i, line in enumerate(lines) if marker and line.rstrip("\n") == marker), None)
    if index is None:
        tail = "" if not lines or lines[-1].endswith("\n") else "\n"
        return lines + [tail + "\n"] + section + ["\n"]
    return lines[:index] + section + ["\n"] + lines[index:]


def main():
    with open(os.path.join(SRC, "routing.md")) as handle:
        section = handle.readlines()
    for relative, marker in TARGETS:
        path = os.path.join(HOME, relative)
        if not os.path.exists(path):
            print(f"skipped (missing): {path}")
            continue
        with open(path) as handle:
            lines = handle.readlines()
        shutil.copy(path, path + ".bak-routing")
        lines, _ = split_section(lines, HEADING)
        lines, misplaced = split_section(lines, MISPLACED)
        block = (misplaced + ["\n"] if misplaced else []) + section
        new_lines = insert(lines, block, marker)
        with open(path, "w") as handle:
            handle.writelines(new_lines)
        print(f"updated: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
