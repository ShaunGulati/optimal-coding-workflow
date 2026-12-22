#!/usr/bin/env python3
"""Apply the token settings in claude-tuning.json to ~/.claude/settings.json.

    python3 setup/tune.py apply   write them (backup: settings.json.bak-tuning)
    python3 setup/tune.py check   exit 1 and list the settings that differ

Only the keys in claude-tuning.json change. Entries you added yourself to an
object such as skillOverrides are kept.
"""
import json
import os
import shutil
import sys

from sandbox import dump_json, path_of, read, write

HERE = os.path.dirname(os.path.abspath(__file__))


def merged(settings, wanted):
    out = dict(settings)
    for key, value in wanted.items():
        out[key] = {**out.get(key, {}), **value} if isinstance(value, dict) else value
    return out


def main(argv):
    if argv not in (["apply"], ["check"]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if not os.path.isdir(path_of(".claude")):
        return 0
    path = path_of(".claude", "settings.json")
    text = read(path)
    settings = json.loads(text or "{}")
    new = merged(settings, json.loads(read(os.path.join(HERE, "claude-tuning.json"))))
    changed = [key for key in new if new[key] != settings.get(key)]
    if argv == ["check"]:
        for key in changed:
            print(f"differs: {key}")
        return 1 if changed else 0
    if changed:
        if os.path.exists(path):
            shutil.copy2(path, path + ".bak-tuning")
        write(path, dump_json(text, new))
    print(f"updated: {', '.join(changed)}" if changed else "nothing to change")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
