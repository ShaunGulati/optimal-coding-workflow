# Optimal coding workflow

My multi-agent coding setup on a MacBook Pro (M3 Pro, 18 GB): which tools I use, how work is routed between them, and the exact config each one runs with. Git history shows how it changes; issues track what to fix and which tool updates need a look.

## Subscriptions

| Subscription | Tools | Used for |
|---|---|---|
| Claude Pro | Claude Code | Lead thread: specs, architecture, core slices, routine review |
| ChatGPT Plus ($20, tight 5-hour cap) | Codex CLI | Cold-read spec checks, high-risk diffs, tests still failing after 2 fixes |
| Google AI Pro | Antigravity CLI (`agy`) | Large-repo exploration, long context, heavy slices (Gemini 4 Neon, once the account issue is fixed) |
| X subscription | Grok Build, Grok Build CLI, Grok Bot | Live web/X research (`grok-4.7`), scaffolding (`composer-2.5`), lid-closed ops |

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
| Grok Build | X subscription: live web/X research (grok-4.7), burst scaffolding (composer-2.5) | 3.35.11 | 3.35.11 |  |
| Grok Build CLI | Terminal Grok; own rules (Claude and ~/.cursor rules are switched off), MCP servers shared through compat | 2.0.25 | 1.0.116 | feed behind: check its source |
| Grok Bot | Lid-closed ops only | 1.14.0 | 1.14.0 |  |
| Sandbox Runtime (srt) | Seatbelt sandbox for agent shells | 0.0.84 | 0.0.84 |  |
| pstack plugin | Skills: poteto-mode, arenas, swarms, per-role models | 0.15.51 | 0.15.51 |  |
| Matt Pocock skills | Skills: grilling, tdd, to-spec, code-review, diagnosing-bugs | 1.3.1 | 1.3.2 | update available |
| Context7 MCP | Current library docs for every agent | - | 4.9.15 |  |
| Anthropic models | New-model alert | - | 18 models |  |
| OpenAI models | New-model alert | - | 34 models |  |
| xAI models | New-model alert | - | 11 models |  |
| Google models | New-model alert | - | 37 models |  |
| Grok Build included models | New-model alert | - | 5 models |  |
| Git | Version control | 2.47.1 | 2.98.0 | update available |
| Git LFS | Large files in git | 3.7.1 | 3.8.1 | update available |
| GitHub CLI | Issues and pull requests | 2.78.0 | 2.108.0 | update available |
| jq | JSON in scripts and hooks | 1.7.1 | 1.8.2 | update available |
| ripgrep | Code search | 14.1.1 | 16.0.0 | update available |
| fd | File search | 10.3.0 | 10.5.2 | update available |
| Neovim | Editor | 0.11.4 | 0.13.0 | update available |
| lazygit | Git TUI | 0.44.1 | 0.68.0 | update available |
| pnpm | JavaScript packages | 12.4.1 | 12.30.1 | update available |
| Yarn | JavaScript packages | 1.22.22 | 1.22.22 |  |
| uv | Python packages and uvx | 0.10.7 | 0.14.0 | update available |
| Python 3.13 (Homebrew) | Python | 3.13.7 | 3.13.18 | update available |
| pyenv | Python versions | 2.4.22 | 2.9.1 | update available |
| Maven | Java builds | 3.9.11 | 3.10.3 | update available |
| Graphviz | Diagrams | 12.2.1 | 16.1.2 | update available |
| Pandoc | Document conversion | 3.6 | 3.15 | update available |
| Azure CLI | Azure | 2.76.0 | 2.94.1 | update available |
| PowerShell | Shell | 7.4.6 | 7.7.1 | update available |
| Homebrew | Package manager | 7.0.12 | 7.0.22 | update available |
| Node.js 22 (nvm) | JavaScript runtime in use | 22.18.0 | 22.24.0 | update available |
| Node.js (Homebrew) | Current Node line | 23.4.0 | 26.15.1 | update available |
| npm | JavaScript packages | 10.9.3 | 12.2.3 | update available |
| Corepack | Package manager shims | 0.33.0 | 0.37.0 | update available |
| markdownlint-cli | Markdown lint | 0.48.0 | 0.50.1 | update available |
| ctx7 | Context7 CLI | 0.13.6 | 0.13.6 |  |
| OpenClaw | Agent | 2026.3.2 | 2026.12.17 | update available |
| Rust toolchain | rustc and cargo | 1.98.0 | 1.100.1 | update available |
| rustup | Rust toolchain manager | 1.29.0 | 1.29.4 | update available |
| cargo-deny | Dependency audit | 0.22.3 | 0.22.3 |  |
| cargo-tarpaulin | Rust coverage | 0.32.8 | 0.39.0 | update available |
| Rojo | Roblox sync | 7.7.0 | 7.8.1 | update available |
| Google Agents CLI | ADK agent projects | 1.3.1 | 1.18.1 | update available |
| macOS | Operating system | 27.2.1 | 27.3 | update available |
| Claude desktop | Desktop app | 19.39161.7 | 19.39161.7 |  |
| Docker Desktop | Containers | 4.57.0 | 4.103.0 | update available |
| kitty | Terminal | 0.37.0 | 0.51.1 | update available |
| GitHub Desktop | Git GUI | 3.5.2 | 4.0.1 | update available |
| Postman | API client | 11.59.3 | 12.42.1 | update available |
| Ollama | Local models | 0.40.23 | 0.40.25 | update available |
| Obsidian | Notes | 1.14.4 | 1.15.1 | update available |
| Google Chrome | Browser for agents and testing | 159.0.8154.113 | 159.0.8154.113 |  |
| origin-apps plugin | Claude Code plugin | 2026.12.20 | 2026.09.30-0390402 |  |
| lua-lsp plugin | Claude Code plugin | 2026.08.08 | 2026.11.06-cb421c8 | update available |
| swift-lsp plugin | Claude Code plugin | 2026.10.26 | 2026.11.06-cb421c8 | update available |
| typescript-lsp plugin | Claude Code plugin | 2026.11.17 | 2026.11.06-cb421c8 |  |
| find-skills skill | Skill from vercel-labs/skills | 2026.10.12 | 2026.12.21-e9ba77b | update available |
| Google Agents CLI skills | Skills from google/agents-cli | 2026.08.06 | 2026.12.18-e5b94d7 | update available |
| google-antigravity-sdk plugin | Gemini plugin | 2026.08.06 | 2026.11.12-313e097 | update available |
| mcp-remote | MCP bridge (Linear) | - | 0.19.0 |  |
| mcpdoc | MCP server for ADK docs | - | 0.0.10 |  |
| conda (Miniconda) | Default python3 environment | 25.11.1 | 26.11.0 | update available |
| Python 3.13 (conda base) | Default python3 | 3.13.11 | 3.13.18 | update available |

_Mac versions recorded 2026-12-21; latest versions checked daily by the `check-updates` workflow._
<!-- stack:end -->

## Layout

| Path | What it is |
|---|---|
| `config/` | Snapshot of the live files: `~/.claude`, `~/.codex`, `~/.gemini`, `~/.grok`, `~/.cursor`, `~/.srt-settings.json`, `~/.t3`. Secrets are redacted and the home path is written as `~`. |
| `setup/` | `routing.md`, one instruction file per agent, `sandbox-policy.json`, and the installers. Root [AGENTS.md](AGENTS.md) tells agents how those shared sections stay in sync; `~/.claude/CLAUDE.md` is edited in place. |
| `docs/agent-tuning.md` | Each vendor's prompting advice, what we changed because of it, and how to audit again. |
| `templates/` | Per-repo files to copy, such as `t3.json`. |
| `state/installed.json` | Versions on the Mac at the last snapshot. |
| `state/upstream.json` | Latest version each release feed reported, updated daily. |
| `state/agy-models.txt` | `agy models` at the last snapshot (shows when Neon arrives). |
| `state/*-models.txt` | Also the model ids `grok models` and Codex's model cache listed. A command that fails or isn't logged in keeps the old file. |
| `tools.json` | Every tracked tool: how to read its installed version, its release feed, its changelog, what to check when it changes, and which files it affects. |
| `scripts/workflow.py` | `snapshot`, `check`, `status`, `updates`, `scan`. |
| `scripts/usage.py` | Usage-aware routing helper, installed as `agent-usage`. |

## Day to day

After changing any agent's config on the Mac:

```bash
git pull --rebase                      # the daily check commits to main
python3 scripts/workflow.py snapshot   # copy live config in, record versions, scan for secrets
git diff                               # see what really changed
git add -A && git commit -m "Route web research to grok-4.7"
```

To see what's out of date: `python3 scripts/workflow.py status`. To get the commands that update it: `python3 scripts/workflow.py updates`. It only prints them; lines starting with `#` are manual steps.

To change the routing, edit `setup/routing.md` and run `sh setup/apply-routing.sh`. For the Codex, Grok and Grok Build rules, edit their file in `setup/` and run `sh setup/install.sh`, then apply the routing again. The installer only appends to Claude's and Antigravity's files when the section is missing, so edit those two in place. Then snapshot.

## Usage before routing

`agent-usage` (`scripts/usage.py`, installed to `~/.local/bin` by `setup/install.sh`) shows how much of each subscription is left, from T3 Code's provider caches in `${T3_HOME:-~/.t3}/caches`. The routing rules run it before each delegation.

```bash
agent-usage                                  # remaining % per provider, each window's reset time, cache age
agent-usage --need medium                    # adds ok/low; exit 1 if no provider is ok
agent-usage --provider cursor --need large   # exit 0 ok, 1 low, 2 unknown or stale
```

`small`, `medium` and `large` need at least 5, 20 and 40% left in every window. A cache over 60 minutes old is marked stale and never counts as `ok`.

## Token settings

[docs/agent-tuning.md](docs/agent-tuning.md) says why each agent is set up the way it is, with sources and measurements. Claude's token settings live in `setup/claude-tuning.json`: `python3 setup/tune.py check` lists the ones that differ from `~/.claude/settings.json`, and `python3 setup/tune.py apply` writes them. Claude's sandbox blocks that file, so run `apply` yourself.

## Sandbox

[setup/sandbox-policy.json](setup/sandbox-policy.json) is the one list of rules: paths to hide, paths commands may write, allowed domains, commands that run outside the sandbox, and commands that ask first. `python3 setup/sandbox.py apply` writes it into each tool's own config, and `check` lists the files `apply` would change. Restrictions you add yourself are kept and not reported, and so are extra allow rules in Antigravity and Grok. In `~/.claude/CLAUDE.md` only the marked block is rewritten. Claude's sandbox blocks writes to its own config, so run `apply` yourself when it has to change that. There is no single sandbox for all of them: T3 Code runs Grok Build inside its own process, so it cannot be wrapped separately, and each tool's built-in sandbox is used.

| Tool | Commands can write | Key files and personal folders | Network | Destructive commands |
|---|---|---|---|---|
| Claude Code | project, temp, package caches | hidden | allowed list; other hosts go to auto mode's review | ask you |
| Antigravity CLI and T3 | project, temp, build caches | hidden by default | allowed list only | ask rule |
| Codex CLI and T3 (`auto`) | project, temp | hidden | off; escalations go to auto review | rule sends them to auto review |
| Grok Build CLI | project, temp, caches, `~/.grok` | hidden, except `~/.config/gh` and its own login | **open**: Grok cannot block it on macOS | ask you |
| Grok Build in T3 (`auto`) | set by T3 (`cursorsandbox`) | not configurable | set by T3 | auto review |

Know the limits:

- Ask rules match command text. `/bin/rm -rf` or a script that deletes slips past them; the write and read limits are what actually hold.
- `gh` and `git push/pull/fetch` run outside Claude's sandbox, with your full access, and `git` runs the repo's hooks there. The same commands can send data out, as can any allowed domain that accepts uploads.
- For Codex to ask *you* rather than its reviewer, set that T3 thread's mode to auto-accept edits.
- Don't create `~/.cursor/sandbox.json`: T3 then refuses Grok Build text generation.

## Update alerts

The `check-updates` workflow runs every day at 14:17 UTC. Run it by hand from the Actions tab to check sooner. For each tool whose release feed shows a newer version, it opens an issue labelled `tool-update` and `tool:<id>` and assigns it to me, so GitHub notifies me. If that tool already has an open issue, it adds a comment and retitles the issue instead of opening another. Each issue says how to update, links the release notes, and lists what to look for and which files might need changing. Close it with one line: what changed, or "no workflow change".

New models raise the same kind of issue, listing only the new names: Anthropic, OpenAI, xAI and Google from [models.dev](https://models.dev), and Grok Build's included models from the [models and pricing](https://docs.grok.com/build/agents-window/models-and-pricing) page. A name is remembered after a feed drops it, so it never alerts twice. Grok Build Fast variants are ignored.

Each post carries a hidden marker, so if a run files an issue but cannot push its state, the next run does not post the same thing again.

The first check of a new entry records what is there and opens nothing. The status table still flags it if the Mac is behind.

If a feed breaks (a URL moves, or a page stops naming any model), the run fails, so GitHub emails me, and the other tools are still recorded.

### Adding a tool

1. Add an entry to `tools.json`: `id`, `name`, `role`, `upstream`, `update` (the exact command, or `# the manual step`), `changelog` (may contain `{version}`), `affects`, and optionally `watch` and `installed`.
2. Pick the `upstream` type:

   | `type` | Fields |
   |---|---|
   | `brew_formula`, `brew_cask` | `formula`; `cask`, and `cut` to drop a build suffix such as `-53be01da` |
   | `npm`, `pypi` | `package` |
   | `github_release` | `repo`, `tag_prefix`, `prerelease`, `tag_contains` |
   | `github_file` | `repo`, `path`, `field` |
   | `text_url` | `url` that answers with just a version |
   | `github_commit` | `repo`, `path`: for plugins and skills with no version |
   | `json_url` | `url`, `field` |
   | `models_dev` | `provider`, `exclude` (patterns) |
   | `regex_page` | `url`, `pattern` |

3. `installed` is one of `{"brew": "<formula>"}`, `{"cmd": [...]}`, `{"plist": "/Applications/X.app"}`, `{"claude_plugin": "name@marketplace"}` or `{"conda": "<package>"}`. For a `github_commit` entry, use the install day instead: `{"claude_plugin_date": "name@marketplace"}`, `{"skills_date": "owner/repo"}` or `{"mtime": "<file>"}`. `{version}` in `update` becomes the new version.
4. Run `python3 scripts/workflow.py check --only <id> --write` to record the baseline, then `snapshot`.

## Safety

The repo is public. `snapshot` redacts known key formats and key-like config values, and replaces the home path with `~`. `scan` refuses anything that still looks like a token, my git email or my home path. It runs as a pre-commit hook (`git config core.hooksPath .githooks`) and in CI. `~/.claude.json`, credentials and session data are never copied.

## Next

- Have an agent pick up `tool-update` issues: read the release notes, compare them with the `affects` files, and open a PR or comment "no change". Each issue body ends with that brief.
- `setup/install.sh` writes the instruction files. Restoring `config/` onto a new Mac is still manual.
