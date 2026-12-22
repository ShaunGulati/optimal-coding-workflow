#!/usr/bin/env python3
"""UserPromptSubmit hook: stop a bare "yes"/"lgtm" from rereading a costly thread.

It acts when the prompt is only an affirmative and the thread's context is
large or the prompt cache has probably expired. Context size comes from the
last API usage record in the transcript: the file's byte size is useless,
since even a one-command session is ~400 KB of attachments. It records the approval in
.claude/task-context/HANDOFF.md, blocks the prompt (exit 2, so no model call
is made) and suggests a fresh thread. Sending the same reply again within
RESEND_WINDOW_SECONDS lets it through, for when the reread is worth it.
"""
import json
import os
import re
import sys
import time
from datetime import datetime

HEAVY_CONTEXT_TOKENS = 150_000
TRANSCRIPT_TAIL_BYTES = 1_000_000
STALE_SECONDS = 45 * 60
RESEND_WINDOW_SECONDS = 120
BLOCK = 2
AFFIRMATIVES = {
    "y", "yes", "yep", "yeah", "yup", "ok", "okay", "k", "sure", "lgtm",
    "next", "continue", "go", "go ahead", "proceed", "do it", "ship it",
    "it works", "works", "looks good", "looks good to me", "sounds good",
    "yes please", "perfect", "great", "thanks", "thank you", "done",
}
STATE_FILE = os.path.join(os.environ.get("TMPDIR", "/tmp"), "block-cold-confirm.json")


def normalise(prompt):
    return re.sub(r"[^a-z ]+", "", prompt.lower()).strip()


def last_api_call(transcript_path):
    """(context tokens, unix time) of the thread's last API call, or (0, None).

    The file's mtime can't stand in for the time: Claude Code appends to the
    transcript before this hook runs, so it always reads as "just now".
    """
    with open(transcript_path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        handle.seek(max(0, handle.tell() - TRANSCRIPT_TAIL_BYTES))
        lines = handle.read().splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
            usage = entry["message"]["usage"]
            called_at = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        tokens = sum(usage.get(key) or 0 for key in (
            "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        return tokens, called_at
    return 0, None


def costly_reason(transcript_path, now):
    """Why answering in this thread would be costly, or None."""
    try:
        tokens, called_at = last_api_call(transcript_path)
    except (OSError, TypeError):
        return None
    if tokens > HEAVY_CONTEXT_TOKENS:
        return f"the thread holds {tokens // 1000}K tokens of context"
    idle = now - called_at if called_at else 0
    if idle > STALE_SECONDS:
        return f"it has been idle {int(idle // 60)} min, so the prompt cache has likely expired"
    return None


def resent_recently(key, now):
    """True if this same reply was just blocked; otherwise remember it."""
    try:
        with open(STATE_FILE) as handle:
            last = json.load(handle)
    except (OSError, ValueError):
        last = {}
    if last.get("key") == key and now - last.get("at", 0) < RESEND_WINDOW_SECONDS:
        return True
    try:
        with open(STATE_FILE, "w") as handle:
            json.dump({"key": key, "at": now}, handle)
    except OSError:
        pass
    return False


def record_approval(cwd, prompt):
    path = os.path.join(cwd, ".claude", "task-context", "HANDOFF.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as handle:
        handle.write(f"- {time.strftime('%Y-%m-%d %H:%M')} user approved: \"{prompt.strip()}\"\n")
    return path


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    prompt = event.get("prompt", "")
    if normalise(prompt) not in AFFIRMATIVES:
        return 0
    now = time.time()
    reason = costly_reason(event.get("transcript_path"), now)
    if reason is None:
        return 0
    if resent_recently(f"{event.get('session_id')}:{normalise(prompt)}", now):
        return 0
    try:
        handoff = record_approval(event.get("cwd") or os.getcwd(), prompt)
    except OSError:
        handoff = ".claude/task-context/HANDOFF.md (not writable)"
    print(
        f"Not sent: {reason}, and \"{prompt.strip()}\" would make the model reread it all. "
        f"Your approval is recorded in {handoff}. Start a fresh thread (/clear) with "
        f"@.claude/task-context/HANDOFF.md, or send the same reply again within "
        f"{RESEND_WINDOW_SECONDS // 60} min to send it anyway.",
        file=sys.stderr,
    )
    return BLOCK


if __name__ == "__main__":
    sys.exit(main())
