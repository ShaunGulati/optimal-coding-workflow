#!/usr/bin/env python3
"""How much of each agent subscription is left, from T3 Code's provider caches.

  usage.py                              one row per provider
  usage.py --need medium                add ok/low; exit 1 if no provider is ok
  usage.py --provider codex --need large   exit 0 ok, 1 low, 2 no trustworthy figure

The figures are T3's last snapshot, shown as % left per window. A row says
`blocked` when this agent's sandbox hides the cache, `unconfirmed` when a window
has reset since the snapshot.

  usage.py --export                     copy the figures, and nothing else, to
                                        ~/.cache/agent-usage (run every minute by
                                        launchd, for sandboxes that hide the cache)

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


def load(path):
    """Return (cache contents, why they could not be read)."""
    try:
        # A sandbox may hide the folder rather than refuse it, which looks like absence.
        os.listdir(path.parent)
    except OSError:
        return {}, f"blocked: {path.parent} is not visible (sandbox, or T3 Code never ran)"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, "unknown: no cache file"
    except OSError as error:
        return {}, f"blocked: cannot read {path} ({error.strerror})"
    except (ValueError, RecursionError):
        return {}, "unknown: cache is not valid JSON"
    return (data if isinstance(data, dict) else {}), None


def snapshot_dir():
    return Path(os.environ.get("AGENT_USAGE_SNAPSHOT") or "~/.cache/agent-usage").expanduser()


def export(home):
    """Copy only the fields this script reads, so no account data leaves the cache."""
    target = snapshot_dir()
    target.mkdir(parents=True, exist_ok=True)
    for provider in PROVIDERS:
        data, problem = load(home / "caches" / f"{provider}.json")
        if problem:
            continue  # the old copy ages into `stale`
        kept = {key: data.get(key) for key in ("displayName", "usageLimits")}
        temporary = target / f".{provider}.tmp"
        temporary.write_text(json.dumps(kept), encoding="utf-8")
        temporary.replace(target / f"{provider}.json")
    return 0


def window_name(window):
    """Name a window by its length: T3's own tags call Grok's week a month."""
    minutes = window.get("windowDurationMins")
    length = {300: "5h", 10080: "Weekly"}.get(minutes if isinstance(minutes, int) else None)
    label = str(window.get("label") or window.get("id") or "window")
    if not length:
        return label
    return length if label in ("Session", "Weekly") else f"{length} {label}"


def read_provider(path, now):
    """Return (display name, windows as (name, left, reset), checked at, problem, source).

    `left` is None when the window reset after the snapshot was taken.
    """
    data, problem = load(path)
    source = ""
    if problem and problem.startswith("blocked"):
        copy, copy_problem = load(snapshot_dir() / path.name)
        if not copy_problem:
            data, problem, source = copy, None, ", copy"
    limits = data.get("usageLimits")
    limits = limits if isinstance(limits, dict) else {}
    checked = parse_time(limits.get("checkedAt"))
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
        passed = reset and reset <= now and not (checked and checked >= reset)
        windows.append((window_name(window), None if passed else 100 - min(max(used, 0), 100), reset))
    if not windows and not problem:
        problem = "unknown: no usage figures in the cache"
    return str(data.get("displayName") or "-"), windows, checked, problem, source


def age_of(checked, now):
    """Return (text for the row, whether the figures are too old to trust)."""
    if not checked:
        return "age ? stale", True
    minutes = max(0, int((now - checked).total_seconds() // 60))
    stale = minutes > STALE_MINUTES
    return f"age {minutes}m" + (" stale" if stale else ""), stale


def report(provider, home, need, now):
    """Return (row, exit status): 0 ok, 1 low, 2 no trustworthy figure."""
    name, windows, checked, problem, source = read_provider(home / "caches" / f"{provider}.json", now)
    head = f"{provider:<12} {name:<12}"
    if problem:
        return f"{head} {problem}", 2
    known = [(left, window) for window, left, _ in windows if left is not None]
    unconfirmed = len(known) < len(windows)
    left, limiting = min(known) if known else (None, None)
    age, stale = age_of(checked, now)
    status, word = 0, "ok"
    if need:
        # Old or partial figures can prove a provider is low, but not that it has room.
        if known and left < NEEDS[need]:
            status, word = 1, "low"
        elif unconfirmed:
            status, word = 2, "unconfirmed"
        elif stale:
            status, word = 2, "stale"
    verdict = f" {word:<5}" if need else ""
    # Rounded down so that a low row never prints as meeting the threshold.
    if known and (not unconfirmed or status == 1):
        headline = f"{math.floor(left):>3}% left ({limiting})"
    else:
        headline = "unconfirmed"
    details = "; ".join(
        f"{window} {'unconfirmed, reset' if room is None else f'{math.floor(room)}% left, resets'} "
        f"{reset.strftime('%a %d %b %H:%M') if reset else '?'}"
        for window, room, reset in windows
    )
    return f"{head} {headline}{verdict}  {details}  [{age}{source}]", status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--need", choices=NEEDS, help="size of the job about to start")
    parser.add_argument("--provider", choices=PROVIDERS, help="report one T3 provider id")
    parser.add_argument("--export", action="store_true", help="write the sanitized copy and exit")
    args = parser.parse_args(argv)
    home = Path(os.environ.get("T3_HOME") or "~/.t3").expanduser()
    if args.export:
        return export(home)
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
