#!/usr/bin/env python3
"""Deterministically load the orchestrator playbook for the active model/provider.

  agent-playbook                        auto-detect from environment
  agent-playbook --model claude-opus-5-6
  agent-playbook --provider codex
  agent-playbook --which --model gpt-6.3-astra   print only 'ultracode' or 'persistent'

Maps Claude orchestrators to playbook-ultracode.md and GPT/Codex orchestrators
to playbook-persistent.md. Exits 2 when the model/provider does not match either.
"""
import argparse
import os
import re
import sys
from pathlib import Path

PLAYBOOKS = {
    "ultracode": "playbook-ultracode.md",
    "persistent": "playbook-persistent.md",
}

CLAUDE_PROVIDERS = {"claude", "claudeagent", "anthropic"}
CODEX_PROVIDERS = {"codex", "openai"}
CLAUDE_RE = re.compile(r"(?:^|[-_/.])(claude|opus|sonnet|haiku)(?:$|[-_/.0-9])")
CODEX_RE = re.compile(r"(?:^|[-_/.])(gpt|codex|astra|sol|luna|terra)(?:$|[-_/.0-9])")


def classify(model=None, provider=None, env=None):
    """Return 'ultracode', 'persistent', or None using deterministic matching."""
    env = os.environ if env is None else env
    model_val = (model if model is not None else env.get("T3_MODEL") or env.get("ANTHROPIC_MODEL") or "").strip().lower()
    provider_val = (provider if provider is not None else env.get("T3_PROVIDER") or "").strip().lower()

    # Explicit model takes precedence over provider and harness markers.
    if model_val:
        if CLAUDE_RE.search(model_val):
            return "ultracode"
        if CODEX_RE.search(model_val):
            return "persistent"
        return None

    if provider_val:
        if provider_val in CLAUDE_PROVIDERS:
            return "ultracode"
        if provider_val in CODEX_PROVIDERS:
            return "persistent"
        return None

    if env.get("CLAUDECODE"):
        return "ultracode"
    if env.get("CODEX_THREAD_ID") or env.get("CODEX_SANDBOX"):
        return "persistent"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="orchestrator model id (e.g. claude-opus-5-6, gpt-6.3-astra)")
    parser.add_argument("--provider", help="orchestrator provider id (e.g. claudeAgent, codex)")
    parser.add_argument("--which", action="store_true", help="print only the playbook name (ultracode or persistent)")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(os.environ.get("AGENT_WORKFLOW_DIR") or "~/.local/share/agent-workflow").expanduser(),
        help="directory containing playbook-*.md files",
    )
    args = parser.parse_args(argv)

    kind = classify(model=args.model, provider=args.provider)
    if not kind:
        print(
            "No matching orchestrator playbook (supported: Claude -> ultracode, GPT/Codex -> persistent). "
            "Pass --model or --provider explicitly.",
            file=sys.stderr,
        )
        return 2
    if args.which:
        print(kind)
        return 0
    path = args.dir / PLAYBOOKS[kind]
    try:
        sys.stdout.write(path.read_text(encoding="utf-8"))
    except OSError as error:
        print(f"Cannot read playbook {path}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
