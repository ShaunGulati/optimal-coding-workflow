# Agents working on this repository

Keep the agent instructions from drifting. When you work on or review this repo, check these and sync them before you finish:

- The sections **How work flows**, **Code and docs** and **Git** are copied into [setup/codex-AGENTS.md](setup/codex-AGENTS.md), [setup/gemini-workflow.md](setup/gemini-workflow.md), [setup/grok-workflow.md](setup/grok-workflow.md) and [setup/cursor-workflow.mdc](setup/cursor-workflow.mdc). Change one, change all four.
- `config/claude/CLAUDE.md` is Claude's copy. Its wording may differ (the 150K-token and Codex-review lines) but it must not contradict the others.
- `setup/` is the source. `config/` is a snapshot of the live files and can lag behind, so never edit `setup/` to match it. If they differ, compare with the live files: apply `setup/` (see the README) or run `python3 scripts/workflow.py snapshot`.
- [setup/routing.md](setup/routing.md) is the source of the Routing section in every installed agent file.
- [setup/sandbox-policy.json](setup/sandbox-policy.json) is the source of every agent's sandbox rules. Change rules there, not in a tool's config, then run `python3 setup/sandbox.py apply` and `python3 setup/sandbox.py check`. Claude's sandbox blocks writes to its own config; if `apply` has to change it, give the owner the command. A new agent tool needs an adapter in `setup/sandbox.py` with a test. Loosening a rule is the owner's decision.
