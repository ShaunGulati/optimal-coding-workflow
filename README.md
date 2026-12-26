# Optimal coding workflow

My multi-agent coding setup on a MacBook Pro (M3 Pro, 18 GB): which tools I use, how work is routed between them, and the exact config each one runs with. Git history shows how it changes; issues track what to fix and which tool updates need a look.

## Subscriptions

| Subscription | Tools | Used for |
|---|---|---|
| Claude Pro | Claude Code | Lead thread: specs, architecture, core slices, routine review |
| ChatGPT Plus ($20, tight 5-hour cap) | Codex CLI | Cold-read spec checks, high-risk diffs, tests still failing after 2 fixes |
| Google AI Pro | Antigravity CLI (`agy`) | Large-repo exploration, long context, heavy slices (Gemini Helium) |
| X subscription | Grok Build, Grok Build CLI, Grok Bot | Live web/X research (`grok-4.7`), scaffolding (`composer-2.5`), lid-closed ops |

T3 Code is the cockpit. The thread I start in is the lead, and it hands work to the others with `delegate_task`. The routing table lives in [setup/instructions/routing.md](setup/instructions/routing.md) and is installed as its own file that only the lead reads, when it is about to delegate, so children don't load it.

## Layout

| Path | What it is |
|---|---|
| `setup/` | Everything written to the Mac: `install.py`, `sandbox-policy.json`, `claude-tuning.json`. |
| `setup/instructions/` | The one copy of each instruction: `shared.md` and `routing-pointer.md` (every agent), `routing.md`, `playbook-ultracode.md` and `playbook-persistent.md` (loaded by the lead on demand), `context7.md`, and one file of extras per agent. |
| `scripts/` | Tools you run: `workflow.py` (`snapshot`, `check`, `status`, `updates`, `scan`), `usage.py` (installed as `agent-usage`) and `playbook.py` (installed as `agent-playbook`). |
| `tools.json`, `snapshot.json` | What is tracked for updates, and which live files are recorded. |
| `config/` | Snapshot of the live files. Never edited by hand. Secrets are redacted and the home path is written as `~`. |
| `state/` | Installed versions, latest versions seen, and the model ids each CLI listed. |
| `docs/` | [stack.md](docs/stack.md) (every tool and its version, generated) and [agent-tuning.md](docs/agent-tuning.md) (why each agent is set up this way). |
| `templates/` | Per-repo files to copy, such as `t3.json`. |
| `tests/` | Unit tests. The Claude hook tests live next to the hooks. |

## Changing the setup

Edit the source under `setup/`, then run these from your own terminal:

```bash
python3 setup/install.py check   # what would change
python3 setup/install.py apply
python3 scripts/workflow.py snapshot
```

`install.py` covers instruction files, `agent-usage`, `agent-playbook`, the orchestrator playbooks, the sandbox and Claude's token settings. In an instruction file it only rewrites the block between `<!-- workflow: ... -->` and `<!-- /workflow -->`; your own text around it stays.

## Skills

Keep one copy of each skill per agent. Claude Code gets Matt Pocock's skills from its plugin. Every other agent reads `~/.agents/skills` (`npx skills add` and `npx skills update -g`), so don't install the same plugin in Codex, Antigravity or Grok Build CLI as well.

## Day to day

After changing any agent's config on the Mac:

```bash
git pull --rebase                      # the daily check commits to main
python3 scripts/workflow.py snapshot   # copy live config in, record versions, scan for secrets
git diff                               # see what really changed
git add -A && git commit -m "Route web research to grok-4.7"
```

To see what's out of date: `python3 scripts/workflow.py status`. To get the commands that update it: `python3 scripts/workflow.py updates`. It only prints them; lines starting with `#` are manual steps.

## Usage before routing

`agent-usage` (`scripts/usage.py`, installed to `~/.local/bin` by `setup/install.py`) shows how much of each subscription is left, from T3 Code's provider caches in `${T3_HOME:-~/.t3}/caches`. The routing rules run it before each delegation.

```bash
agent-usage                                  # % left per window, which one limits each provider, resets, cache age
agent-usage --need medium                    # adds ok/low; exit 1 if no provider is ok
agent-usage --provider cursor --need large   # exit 0 ok, 1 low, 2 no trustworthy figure
```

Antigravity's terminal cannot open T3's caches, so `install.py` also loads a launchd job (`local.agent-usage`) that copies the figures, without account data, to `~/.cache/agent-usage` every minute. A row read from there ends in `copy`.

`small`, `medium` and `large` need at least 5, 20 and 40% left in every window. A cache over 60 minutes old is marked stale and never counts as `ok`.

Grok Build's row may be inaccurate and still needs testing: it repeats what T3 reports, but has not been compared with Grok Build's own usage figures, and reading it from inside Grok Build's sandbox is untested.

## Orchestrator playbooks

`agent-playbook` (`scripts/playbook.py`, installed to `~/.local/bin` by `setup/install.py`) deterministically prints the matching orchestrator playbook for an autonomous multi-slice build: `playbook-ultracode.md` for Claude models/providers and `playbook-persistent.md` for GPT/Codex models/providers.

```bash
agent-playbook                              # auto-detect from environment
agent-playbook --model claude-opus-5-6      # prints ultracode playbook
agent-playbook --provider codex --which     # prints 'persistent'
```

Both cap concurrency for this M3 Pro (18 GB) at 4 subagents total (2 heavy builds/tests at once, 2 per provider when headroom is below 40%) and stop after 3 distinct failed approaches or a 5-hour limit hit.

## Token settings

[docs/agent-tuning.md](docs/agent-tuning.md) says why each agent is set up the way it is, with sources and measurements. Claude's token settings live in `setup/claude-tuning.json`: `python3 setup/tune.py check` lists the ones that differ from `~/.claude/settings.json`, and `python3 setup/tune.py apply` writes them. `install.py` runs both. Claude's sandbox blocks that file, so run `apply` yourself.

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
- A command that only one project needs outside the sandbox goes in that project's `.claude/settings.local.json` under `sandbox.excludedCommands`, not in the policy. torch 2.16 needs this for `uv run pytest`: the sandbox blocks system queries it makes on import.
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

3. `installed` is one of `{"brew": "<formula>"}`, `{"cmd": [...]}`, `{"plist": "/Applications/X.app"}` or `{"claude_plugin": "name@marketplace"}`. For a `github_commit` entry, use the install day instead: `{"claude_plugin_date": "name@marketplace"}`, `{"skills_date": "owner/repo"}` or `{"mtime": "<file>"}`. `{version}` in `update` becomes the new version.
4. Run `python3 scripts/workflow.py check --only <id> --write` to record the baseline, then `snapshot`.

## Safety

The repo is public. `snapshot` redacts known key formats and key-like config values, and replaces the home path with `~`. `scan` refuses anything that still looks like a token, my git email or my home path. It runs as a pre-commit hook (`git config core.hooksPath .githooks`) and in CI. `~/.claude.json`, credentials and session data are never copied.

## Next

- Have an agent pick up `tool-update` issues: read the release notes, compare them with the `affects` files, and open a PR or comment "no change". Each issue body ends with that brief.
- `setup/install.py` writes the instruction files. Restoring `config/` onto a new Mac is still manual.
