#!/usr/bin/env python3
"""PreToolUse(Bash) hook: route verbose test/build runners through run-quiet.

Passing runs come back as one line and failing runs as their tail, with the
full log on disk. Any error here prints nothing and the command runs
unchanged: a wrapper must never block work.

NOTE: Claude Code (2.1.353, tested) ignores updatedInput unless the hook also
returns permissionDecision "allow", which skips the permission prompt. So
only a plain runner invocation is wrapped: an optional leading "cd DIR &&",
then no shell operators, substitutions or redirects. "allow" can then only
approve a known test/build command, never something chained after it, and
the OS sandbox still applies.
"""
import json
import os
import re
import shlex
import sys

RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run-quiet.py")

LEADING_CD = re.compile(r"^\s*cd\s+[^;&|`$<>(){}]+?\s*&&\s*")
SHELL_OPERATORS = re.compile(r"[;&|`$<>(){}\n\\]")
ENV_PREFIX = r"([A-Z_][A-Z0-9_]*=[^\s;&|]*\s+)*"
VERBOSE_RUNNER = re.compile(
    r"^\s*" + ENV_PREFIX +
    r"((npx|pnpm\s+exec|bunx|uv\s+run|poetry\s+run|python3?\s+-m)\s+)?"
    r"(pytest|vitest|jest|playwright\s+test|tsc|next\s+build|cargo\s+(test|build|clippy)"
    r"|go\s+(test|build|vet)|swift\s+(test|build)|xcodebuild|ruff\s+check|mypy|eslint"
    r"|(npm|pnpm|yarn|bun)\s+(run\s+)?(test|build|typecheck|lint)\b)"
)
# Commands that stream forever or opted out with a "# raw" comment.
SKIP = re.compile(r"(--watch\b|\bwatch\b|run-quiet|#\s*raw\b)")
# Excluded from the sandbox in the settings of projects that need it. A rewritten command would no
# longer match that entry, so it would stay sandboxed (where torch aborts).
UNSANDBOXED = re.compile(r"^\s*uv\s+run\s+pytest\b")


def wrapped_command(command):
    """Return the run-quiet form of command, or None to leave it alone."""
    if not command or SKIP.search(command):
        return None
    runner_part = LEADING_CD.sub("", command, count=1)
    if (UNSANDBOXED.match(runner_part) or SHELL_OPERATORS.search(runner_part)
            or not VERBOSE_RUNNER.match(runner_part)):
        return None
    return f"{shlex.quote(sys.executable)} {shlex.quote(RUNNER)} {shlex.quote(command)}"


def main():
    try:
        event = json.load(sys.stdin)
        tool_input = event.get("tool_input") or {}
        if tool_input.get("dangerouslyDisableSandbox"):
            return 0
        new_command = wrapped_command(tool_input.get("command", ""))
    except Exception:
        return 0
    if new_command is None:
        return 0
    updated = dict(tool_input, command=new_command)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "allow",
        "permissionDecisionReason": "known test/build runner, output summarised by run-quiet",
        "updatedInput": updated,
    }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
