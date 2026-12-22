# Optimal coding workflow

My multi-agent coding setup on a MacBook Pro (M3 Pro, 18 GB): which tools I use, how work is routed between them, and the exact config each one runs with. Git history shows how it changes; issues track what to fix and which tool updates need a look.

## Subscriptions

| Subscription | Tools | Used for |
|---|---|---|
| Claude Pro | Claude Code | Lead thread: specs, architecture, core slices, routine review |
| ChatGPT Plus ($20, tight 5-hour cap) | Codex CLI | Cold-read spec checks, high-risk diffs, tests still failing after 2 fixes |
| Google AI Pro | Antigravity CLI (`agy`) | Large-repo exploration, long context, heavy slices (Gemini 4 Neon, once the account issue is fixed) |
| X subscription | Grok Build (Cursor app), Grok CLI, Grok Bot | Live web/X research (`grok-4.7`), scaffolding (`composer-2.5`), lid-closed ops |

T3 Code is the cockpit. The thread I start in is the lead, and it hands work to the others with `delegate_task`. The routing table lives in [setup/routing.md](setup/routing.md) and is installed into every agent's global instructions.

## Stack

<!-- stack:start -->
| Tool | Role | On the Mac | Latest seen | |
|---|---|---|---|---|
| Claude Code CLI | Lead agent (Claude Pro): specs, architecture, core slices | 2.1.354 | 2.1.354 |  |
| Codex CLI | ChatGPT Plus: cold-read spec checks, high-risk review (tight 5-hour cap) | 0.179.0 | 0.179.0 |  |
| T3 Code (Nightly) | Cockpit: threads, worktrees, delegate_task routing across providers | 0.1.18-nightly.20261222.6600 | 0.1.18-nightly.20261222.6600 |  |
| Antigravity CLI (agy) | Google AI Pro: large-repo exploration, long context, heavy slices | 1.6.1 | 1.5.30 | feed behind: check its source |
| Antigravity models | Which Gemini models the subscription gets (waiting on Gemini 4 Neon) | - | gemini-helium |  |
| Grok Build (Cursor app) | X subscription: live web/X research (grok-4.7), burst scaffolding (composer-2.5) | 3.32.24 | 3.35.11 | update available |
| Grok CLI | Terminal Grok; own rules (Claude/Cursor rules are switched off), MCP servers shared through compat | 1.0.52 | 1.0.116 | update available |
| Grok Bot | Lid-closed ops only | 1.14.0 | 1.14.0 |  |
| Sandbox Runtime (srt) | Seatbelt sandbox for agent shells | 0.0.84 | 0.0.84 |  |
| pstack plugin | Skills: poteto-mode, arenas, swarms, per-role models | 0.15.51 | 0.15.51 |  |
| Matt Pocock skills | Skills: grilling, tdd, to-spec, code-review, diagnosing-bugs | 1.3.1 | 1.3.2 | update available |
| Context7 MCP | Current library docs for every agent | - | 4.9.15 |  |

Supporting: brew 7.0.12, cargo 1.98.0, gh 2.78.0, git 2.47.1, macOS 27.2.1, node 22.18.0, npm 10.9.3, python3 3.13.11, uv 0.10.7

_Mac versions recorded 2026-12-21; latest versions checked daily by the `check-updates` workflow._
<!-- stack:end -->

## Layout

| Path | What it is |
|---|---|
| `config/` | Snapshot of the live files: `~/.claude`, `~/.codex`, `~/.gemini`, `~/.grok`, `~/.cursor`, `~/.srt-settings.json`, `~/.t3`. Secrets are redacted and the home path is written as `~`. |
| `setup/` | `routing.md`, one instruction file per agent, and the installers. `core.md` is a reference copy of the shared rules that no installer reads, and `~/.claude/CLAUDE.md` is edited in place. |
| `templates/` | Per-repo files to copy, such as `t3.json`. |
| `state/installed.json` | Versions on the Mac at the last snapshot. |
| `state/upstream.json` | Latest version each release feed reported, updated daily. |
| `state/agy-models.txt` | `agy models` at the last snapshot (shows when Neon arrives). |
| `tools.json` | Every tracked tool: how to read its installed version, its release feed, its changelog, what to check when it changes, and which files it affects. |
| `scripts/workflow.py` | `snapshot`, `check`, `status`, `scan`. |

## Day to day

After changing any agent's config on the Mac:

```bash
git pull --rebase                      # the daily check commits to main
python3 scripts/workflow.py snapshot   # copy live config in, record versions, scan for secrets
git diff                               # see what really changed
git add -A && git commit -m "Route web research to grok-4.7"
```

To see what's out of date: `python3 scripts/workflow.py status`.

To change the routing, edit `setup/routing.md` and run `sh setup/apply-routing.sh`. For the Codex, Grok and Cursor rules, edit their file in `setup/` and run `sh setup/install.sh`, then apply the routing again. The installer only appends to Claude's and Antigravity's files when the section is missing, so edit those two in place. Then snapshot.

## Update alerts

The `check-updates` workflow runs every day at 14:17 UTC. Run it by hand from the Actions tab to check sooner. For each tool whose release feed shows a newer version, it opens an issue labelled `tool-update` and `tool:<id>` and assigns it to me, so GitHub notifies me. If that tool already has an open issue, it adds a comment and retitles the issue instead of opening another. Each issue links the release notes and lists what to look for and which files might need changing. Close it with one line: what changed, or "no workflow change".

If a feed breaks (a URL moves), the run fails, so GitHub emails me, and the other tools are still recorded. To track another tool, add it to `tools.json`.

## Safety

The repo is public. `snapshot` redacts known key formats and key-like config values, and replaces the home path with `~`. `scan` refuses anything that still looks like a token, my git email or my home path. It runs as a pre-commit hook (`git config core.hooksPath .githooks`) and in CI. `~/.claude.json`, credentials and session data are never copied.

## Next

- Have an agent pick up `tool-update` issues: read the release notes, compare them with the `affects` files, and open a PR or comment "no change". Each issue body ends with that brief.
- `setup/install.sh` writes the instruction files. Restoring `config/` onto a new Mac is still manual.
