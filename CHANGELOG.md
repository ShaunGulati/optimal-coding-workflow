# Workflow changelog

What changed in the workflow and why. Tool version bumps live in `state/` and in `tool-update` issues; this file is for the decisions.

## 2026-12-21: update alerts for everything

- **Every coding tool, app, plugin, skill source and packaged MCP server** is in `tools.json`; the "supporting" group is gone.
- **New-model alerts** for Anthropic, OpenAI, xAI, Google and Grok Build's included models.
- **A first sighting is a silent baseline**, so adding a tool opens no issue.
- **How to update** is in each issue and in `workflow.py updates`.
- **Routing** names Claude Sonnet 5.6 and Opus 5.6.
- **No fast mode.** Delegations pass `fastMode: false` (and `serviceTier: "default"` for Codex), and the Grok CLI role models use `grok-4.7-build`, not `-fast`. Apply with `sh setup/apply-routing.sh`, and `sh setup/install.sh` for Grok.

## 2026-12-21: first version

- **T3 Code as the cockpit.** The lead thread delegates with `delegate_task`, using the table in `setup/routing.md`. There's no exception for small tasks, and the routing overrides T3's built-in "ordinary tasks need no T3 tools". The first test thread did the research itself because of that line and a stale memory.
- **Subscriptions:** Claude Pro, ChatGPT Plus (not Pro: no API credits, tight 5-hour Codex cap, so Codex only gets cold reads and high-risk review), Google AI Pro (Neon assumed while the account issue is fixed, Helium as the fallback, no Carbon), and X (on `cursor` only `grok-4.7` and `composer-2.5`; the other models bill extra).
- **Claude Code**
  - Sandbox on, with no unsandboxed fallback.
  - Reads of `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.config/gh` and `~/.netrc` are denied.
  - `promptCacheTtl: "1h"`.
- **Four hooks**
  - A quiet test/build wrapper: one PASS line, or the failing tail plus a log path.
  - A blocker for cold "yes/ok" replies: it blocks them when the context is over 150K tokens or idle for 45+ minutes.
  - PreCompact state preservation.
  - Re-injecting `progress.md`/`HANDOFF.md` after compaction.
- **Codex** gets the same PreCompact and SessionStart(compact) hooks via `~/.codex/hooks.json`.
- **srt** allows writes to the project and `~/.claude`, but not to Claude's settings, hooks, rules or skills.
- **Shared instructions:** `setup/core.md` plus a role and pstack section per agent, installed by `setup/install.sh`.
  - Claude: `~/.claude/CLAUDE.md`
  - Codex: `~/.codex/AGENTS.md`
  - Antigravity: `~/.gemini/GEMINI.md`
  - Grok CLI: `~/.grok/rules/`
  - Cursor: `~/.cursor/rules/workflow.mdc`
- **pstack** is only run through `/setup-pstack` in Claude Code. Elsewhere it would overwrite `~/.cursor/rules/pstack-models.mdc`. The other agents get their model lines from `setup/`.
- **Context7** is set up in Claude, Codex, Antigravity and Cursor. The Grok CLI picks it up from `~/.claude.json` through Claude compat.
- **T3 telemetry** is off (`~/.t3/service.env`). Per-repo `t3.json` starts worktree threads with `uv sync`.
