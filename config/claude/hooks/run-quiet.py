#!/usr/bin/env python3
"""Run a shell command, keep its full log on disk, and print a short result.

usage: run-quiet.py '<command>'

On exit 0 it prints one PASS line. On failure it prints the last
FAIL_TAIL_LINES lines verbatim (ANSI codes removed) and the log path. It
exits with the command's own exit code.
"""
import os
import re
import subprocess
import sys
import time

FAIL_TAIL_LINES = 100
# $TMPDIR, because Claude Code's sandbox allows writes there and not to /tmp.
LOG_DIR = os.environ.get("AGENT_LOG_DIR") or os.path.join(os.environ.get("TMPDIR", "/tmp"), "agent-logs")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r(?!\n)")


def clean(raw_bytes):
    """Decode to text that is always valid UTF-8 and free of ANSI codes."""
    text = raw_bytes.decode("utf-8", errors="replace")
    return ANSI.sub("", text)


def open_log(command):
    os.makedirs(LOG_DIR, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "-", command)[:40].strip("-") or "cmd"
    path = os.path.join(LOG_DIR, f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{slug}.log")
    return path, open(path, "wb")


def main(argv):
    if len(argv) != 2:
        print("usage: run-quiet.py '<command>'", file=sys.stderr)
        return 64
    command = argv[1]
    shell = os.environ.get("SHELL", "/bin/bash")
    proc = subprocess.run([shell, "-c", command], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    output = clean(proc.stdout)
    try:
        log_path, log = open_log(command)
        with log:
            log.write(output.encode("utf-8"))
    except OSError as error:
        # No writable log dir (for example a strict sandbox): don't hide output.
        sys.stdout.write(output)
        print(f"[run-quiet: log not written: {error}]")
        return proc.returncode
    lines = output.splitlines()
    if proc.returncode == 0:
        print(f"PASS: {command} (exit 0, {len(lines)} lines) | log: {log_path}")
        return 0
    tail = lines[-FAIL_TAIL_LINES:]
    if len(lines) > len(tail):
        print(f"[... {len(lines) - len(tail)} earlier lines in the log ...]")
    print("\n".join(tail))
    print(f"FAIL: {command} (exit {proc.returncode}, {len(lines)} lines) | log: {log_path}")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv))
