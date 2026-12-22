# Workflow changelog

What changed in the workflow and why. Tool version bumps live in `state/` and in `tool-update` issues; this file is for the decisions.

## 2026-12-21: one sandbox policy for every agent

- **Claude's sandbox stays on, with looser rules.** Git, `gh` and ordinary commands run without asking; recursive deletes, force pushes, merges, publishing and installs ask first. This replaces `setup/unlock-claude.py`, which turned the sandbox off for part of the day.
- **`setup/sandbox-policy.json`** holds the rules once and `setup/sandbox.py` writes them for Claude Code, Codex, Grok Build CLI, Antigravity and `srt`. See [Sandbox](README.md#sandbox) for what each tool can and cannot enforce.
- **Grok Build CLI** moved to the unified 2.0.25 installer. It needs one `grok login`.
- **Gemini 4 Neon** is still missing from `agy models` on a paid Google AI Pro (5 TB) plan. It is a known server-side issue and a support ticket is open. Gemini Helium covers until then. Neon is not used through Grok Build, which bills it as extra; Grok Build runs only `grok-4.7` and `composer-2.5`.
- **T3 Code and Grok 4.7:** T3 has no setting for per-model default options that we found. The picker remembers the last choice per model, so pick 256k with Fast off once.

## 2026-12-21: check usage before routing

- **`agent-usage`** (`scripts/usage.py`) reads T3 Code's provider caches and says which subscriptions have room. `setup/routing.md` now runs it before each task and delegation, and moves work off a provider that is low.
- **Grok Build:** `grok-4.7` delegations pass `contextWindow: "256k"`, because the 500k default drains the shared weekly pool faster. Web research falls back to Antigravity when the pool is low.
- **Cursor is gone:** `cursor-agent` is no longer tracked, and the Grok CLI is listed as Grok Build CLI. Ids such as the T3 provider `cursor` and paths such as `~/.cursor` are unchanged.

## 2026-12-21: Grok Build rename, root AGENTS.md, leaner stack

- **Root [AGENTS.md](AGENTS.md)** and [CLAUDE.md](CLAUDE.md) (`@AGENTS.md`) replace `setup/core.md`, which no installer read. AGENTS.md is a note telling agents to keep the copies in `setup/` in step; `setup/` is the source and `config/` only a snapshot.
- **Grok Build:** Cursor the product is now Grok Build ([announcement](https://grok.com/news/cursor-is-now-grok-build), [what's new](https://docs.grok.com/build/whats-new)). Display names and prose use that name; tool ids (`grok-build`, T3 `cursor`), paths like `~/.cursor`, and past changelog lines are unchanged. The app is `/Applications/Grok Build.app` on fresh installs or `/Applications/Cursor.app` otherwise. Included-model alerts read [docs.grok.com/build/agents-window/models-and-pricing](https://docs.grok.com/build/agents-window/models-and-pricing.md).
- **Legacy `cursor-agent`:** Labelled a legacy channel; update path is the unified Grok CLI installer (`curl -fsSL https://x.ai/cli/unified/install.sh | bash`).
- **Dropped from tracking:** .NET SDK, OpenJDK, and Azure Functions Core Tools (owner does not use Java/.NET). Azure CLI, Maven, and conda stay.
- **Codex PreCompact hook:** Removed from `~/.codex/hooks.json` because Codex ignores its plain-text output (owner runs that edit; `config/codex` snapshot unchanged here).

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
- **Shared instructions:** Shared workflow sections plus a role and pstack section per agent, installed by `setup/install.sh`.
  - Claude: `~/.claude/CLAUDE.md`
  - Codex: `~/.codex/AGENTS.md`
  - Antigravity: `~/.gemini/GEMINI.md`
  - Grok CLI: `~/.grok/rules/`
  - Cursor: `~/.cursor/rules/workflow.mdc`
- **pstack** is only run through `/setup-pstack` in Claude Code. Elsewhere it would overwrite `~/.cursor/rules/pstack-models.mdc`. The other agents get their model lines from `setup/`.
- **Context7** is set up in Claude, Codex, Antigravity and Cursor. The Grok CLI picks it up from `~/.claude.json` through Claude compat.
- **T3 telemetry** is off (`~/.t3/service.env`). Per-repo `t3.json` starts worktree threads with `uv sync`.
