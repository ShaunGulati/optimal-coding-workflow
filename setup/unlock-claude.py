#!/usr/bin/env python3
"""Turn Claude Code's Bash sandbox off so Claude can run git, gh and scripts itself.

Run it yourself: Claude cannot edit its own settings. The permission deny rules
(SSH, AWS, GnuPG, gh and netrc reads) stay. `--undo` reverts only what this
script changed, so rules added afterwards survive.
"""
import json
import os
import re
import shutil
import sys
import tempfile

HOME = os.environ.get("TARGET_HOME") or os.path.expanduser("~")
SETTINGS = os.path.join(HOME, ".claude", "settings.json")
MEMORY = os.path.join(HOME, ".claude", "CLAUDE.md")
BACKUP = ".bak-unlock"
# The values unlock replaced. Backups are a safety copy only: restoring a whole
# file would drop whatever was added to it since.
STATE = os.path.join(HOME, ".claude", "unlock-state.json")

SECTION = """## Commands and permissions
- The Bash sandbox is off: run commands yourself, including scripts, installers, git, `gh`, pushes and PRs. Only hand me a `!` command when it needs my password or a browser sign-in.
- Say what you are about to delete before deleting anything outside the project.
- A hook summarises test and build commands: one PASS line, or the failing tail plus a log path. Read the log when you need more, or end the command with `# raw` for full output.
"""


OURS = re.compile(r"^## Commands and permissions\n.*?(?=^#{1,2} |\Z)", re.M | re.S)
THEIRS = re.compile(r"^## Sandbox\n.*?(?=^#{1,2} |\Z)", re.M | re.S)


def replace_section(text):
    """Return (new text, the section it replaced, or None if it was appended)."""
    match = THEIRS.search(text) or OURS.search(text)
    if not match:
        return text.rstrip("\n") + "\n\n" + SECTION, None
    gap = "\n" if match.end() < len(text) else ""
    return text[: match.start()] + SECTION + gap + text[match.end() :], match.group(0)


def restore_section(text, old):
    match = OURS.search(text)
    if not match:
        return text
    ours = SECTION.splitlines()
    # A rule the owner wrote into our section is theirs to keep.
    added = [line for line in match.group(0).splitlines() if line.strip() and line not in ours]
    before, after = text[: match.start()], text[match.end() :]
    if old is None and not added:
        return before + after if after else before.rstrip("\n") + "\n"
    if added:
        base = (old or "## Commands and permissions\n").rstrip("\n")
        old = "\n".join([base, *added]) + ("\n\n" if after else "\n")
    elif after:
        old = old.rstrip("\n") + "\n\n"
    return before + old + after


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    """Replace the file in one step, keeping its mode (and any symlink to it)."""
    path = os.path.realpath(path)
    mode = os.stat(path).st_mode & 0o7777 if os.path.exists(path) else 0o600
    descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def dump(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def unlock():
    state = json.loads(read(STATE)) if os.path.exists(STATE) else {}
    settings = json.loads(read(SETTINGS))
    sandbox = settings.setdefault("sandbox", {})
    if sandbox.get("enabled") is not False:
        state["enabled"] = {"present": "enabled" in sandbox, "value": sandbox.get("enabled")}
    sandbox["enabled"] = False
    changes = [(SETTINGS, dump(settings))]
    if os.path.exists(MEMORY):
        text = read(MEMORY)
        # A second run must not rewrite our section: the owner may have added to it.
        if "section" not in state or THEIRS.search(text) or not OURS.search(text):
            new, state["section"] = replace_section(text)
            changes.append((MEMORY, new))
    # Everything is computed; only now touch the disk, the undo record first.
    for path, _ in changes:
        # Keep the first backup, so a second run cannot overwrite the original.
        if not os.path.exists(path + BACKUP):
            shutil.copy(path, path + BACKUP)
    write(STATE, dump(state))
    for path, text in changes:
        write(path, text)
        print(f"updated: {path}")
    return 0


def undo():
    if not os.path.exists(STATE):
        print("nothing to undo")
        return 0
    state = json.loads(read(STATE))
    changes = []
    if "enabled" in state:
        settings = json.loads(read(SETTINGS))
        sandbox = settings.setdefault("sandbox", {})
        if state["enabled"]["present"]:
            sandbox["enabled"] = state["enabled"]["value"]
        else:
            sandbox.pop("enabled", None)
            if not sandbox:
                del settings["sandbox"]
        changes.append((SETTINGS, dump(settings)))
    if "section" in state and os.path.exists(MEMORY):
        changes.append((MEMORY, restore_section(read(MEMORY), state["section"])))
    for path, text in changes:
        write(path, text)
        print(f"reverted: {path}")
    os.remove(STATE)
    return 0


def main(argv):
    return undo() if "--undo" in argv else unlock()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
