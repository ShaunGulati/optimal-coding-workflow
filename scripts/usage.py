#!/usr/bin/env python3
"""How much of each agent subscription is left, from T3 Code's provider caches.

  usage.py                              one row per provider
  usage.py --need medium                add ok/low; exit 1 if no provider is ok
  usage.py --provider codex --need large   exit 0 ok, 1 low, 2 unknown or stale

Only displayName and usageLimits are read; the caches also hold account data.
"""
import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PROVIDERS = ["claudeAgent", "codex", "antigravity", "cursor"]
NEEDS = {"small": 5, "medium": 20, "large": 40}  # minimum % remaining
STALE_MINUTES = 60


def parse_time(text):
    try:
        # Python before 3.11 does not accept a trailing Z.
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.astimezone()
    except (AttributeError, TypeError, ValueError, OverflowError, OSError):
        return None


def read_provider(path, now):
    """Return (display name, windows as (label, used, reset), checked at)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        data = None
    data = data if isinstance(data, dict) else {}
    limits = data.get("usageLimits")
    limits = limits if isinstance(limits, dict) else {}
    raw = limits.get("windows")
    windows = []
    for window in raw if isinstance(raw, list) else []:
        if not isinstance(window, dict):
            continue
        used = window.get("usedPercent")
        if isinstance(used, bool) or not isinstance(used, (int, float)):
            continue
        try:
            if not math.isfinite(used):
                continue
        except OverflowError:  # an integer too big for a float
            continue
        reset = parse_time(window.get("resetsAt"))
        if reset and reset <= now:
            used = 0
        label = window.get("label") or window.get("id") or "window"
        windows.append((str(label), min(max(used, 0), 100), reset))
    return str(data.get("displayName") or "-"), windows, parse_time(limits.get("checkedAt"))


def age_of(checked, now):
    """Return (text for the row, whether the figures are too old to trust)."""
    if not checked:
        return "age ? stale", True
    minutes = max(0, int((now - checked).total_seconds() // 60))
    stale = minutes > STALE_MINUTES
    return f"age {minutes}m" + (" stale" if stale else ""), stale


def report(provider, home, need, now):
    """Return (row, exit status): 0 ok, 1 low, 2 unknown or stale."""
    name, windows, checked = read_provider(home / "caches" / f"{provider}.json", now)
    head = f"{provider:<12} {name:<12}"
    if not windows:
        return f"{head} unknown", 2
    left = min(100 - used for _, used, _ in windows)
    age, stale = age_of(checked, now)
    status = 0
    if need:
        # Old figures can still prove a provider is low, but not that it has room.
        status = 1 if left < NEEDS[need] else 2 if stale else 0
    verdict = f" {('ok', 'low', 'stale')[status]:<5}" if need else ""
    details = "; ".join(
        f"{label} {round(used)}% used, resets {reset.strftime('%a %d %b %H:%M') if reset else '?'}"
        for label, used, reset in windows
    )
    # Rounded down so that a low row never prints as meeting the threshold.
    return f"{head} {math.floor(left):>3}% left{verdict}  {details}  [{age}]", status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--need", choices=NEEDS, help="size of the job about to start")
    parser.add_argument("--provider", choices=PROVIDERS, help="report one T3 provider id")
    args = parser.parse_args(argv)
    home = Path(os.environ.get("T3_HOME") or "~/.t3").expanduser()
    now = datetime.now(timezone.utc)
    statuses = []
    for provider in [args.provider] if args.provider else PROVIDERS:
        row, status = report(provider, home, args.need, now)
        print(row)
        statuses.append(status)
    if args.provider:
        return statuses[0]
    return 1 if args.need and 0 not in statuses else 0


if __name__ == "__main__":
    sys.exit(main())
