#!/usr/bin/env python3
"""Turn Claude Code's Bash sandbox off so Claude can run git, gh and scripts itself.

Run it yourself: Claude cannot edit its own settings. The permission deny rules
(SSH, AWS, GnuPG, gh and netrc reads) stay. `--undo` puts both files back.
"""
import json
import os
import re
import shutil
import sys

HOME = os.environ.get("TARGET_HOME") or os.path.expanduser("~")
SETTINGS = os.path.join(HOME, ".claude", "settings.json")
MEMORY = os.path.join(HOME, ".claude", "CLAUDE.md")
BACKUP = ".bak-unlock"

SECTION = """## Commands and permissions
- The Bash sandbox is off: run commands yourself, including scripts, installers, git, `gh`, pushes and PRs. Only hand me a `!` command when it needs my password or a browser sign-in.
- Say what you are about to delete before deleting anything outside the project.
- A hook summarises test and build commands: one PASS line, or the failing tail plus a log path. Read the log when you need more, or end the command with `# raw` for full output.
"""


def replace_section(text):
    pattern = re.compile(r"^## (?:Sandbox|Commands and permissions)\n.*?(?=^#{1,2} |\Z)", re.M | re.S)
    if pattern.search(text):
        return pattern.sub(lambda _: SECTION + "\n", text, count=1)
    return text.rstrip("\n") + "\n\n" + SECTION


def undo():
    for path in (SETTINGS, MEMORY):
        if os.path.exists(path + BACKUP):
            shutil.copy(path + BACKUP, path)
            print(f"restored: {path}")
    return 0


def main(argv):
    if "--undo" in argv:
        return undo()
    with open(SETTINGS) as handle:
        settings = json.load(handle)
    for path in (SETTINGS, MEMORY):
        # Keep the first backup, so a second run cannot overwrite the original.
        if os.path.exists(path) and not os.path.exists(path + BACKUP):
            shutil.copy(path, path + BACKUP)
    settings.setdefault("sandbox", {})["enabled"] = False
    with open(SETTINGS, "w") as handle:
        json.dump(settings, handle, indent=2)
        handle.write("\n")
    print(f"sandbox off: {SETTINGS}")
    if os.path.exists(MEMORY):
        with open(MEMORY) as handle:
            text = handle.read()
        with open(MEMORY, "w") as handle:
            handle.write(replace_section(text))
        print(f"updated instructions: {MEMORY}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
