<!-- workflow: managed by setup/install.py -->
# Coding workflow (shared by Claude Code, Codex, Antigravity and Grok)

## How work flows
- Turn a vague request into a spec before coding: ask the questions that settle scope, domain terms and test seams, then split the work into vertical slices (each one narrow path through schema, API, UI and tests). One slice per fresh thread or worktree.
- Before starting, read `.claude/task-context/HANDOFF.md` if it exists: another agent may have left the previous slice there.
- Prove each slice works before stopping: run the tests, build and lint, and drive the real app (CLI, server or browser) when the change is user-facing. Paste the commands and their exit codes.
- Never end a turn asking me to confirm before continuing. When verification passes, update `.claude/task-context/HANDOFF.md` (max 15 lines: what changed, branch/worktree, how it was verified, what was ruled out, next step) and stop.
- If the same error repeats 3 times, stop and report the full error and every approach tried.
- At the end of a slice, when the thread gets long, or when your usage limit is close, write HANDOFF.md so a fresh thread or another agent can continue, instead of compacting again.
- High-risk diffs (migrations, auth, payments, data deletion, concurrency) get reviewed by a different model family from the one that wrote them. Never approve your own diff.

## Code and docs
- When documentation or instruction files disagree with existing code, follow the code's conventions and list every inconsistency in your final reply.
- Follow the project's existing style and test framework. Write a failing test before fixing a bug; test new behaviour as you add it.
- Comments explain why, not what. Delete dead code rather than commenting it out.
- For library, framework or API questions, look up current docs with Context7 before relying on memory.

## Git
- Branch for any non-trivial change. Small atomic commits, imperative subject lines.
- Check `git status` and `git diff` before committing.
- Never force-push main, master or develop, and never merge a PR unless I ask.

## Routing (T3 Code `delegate_task`)
In T3 Code the thread I start in is the lead. Delegate with `delegate_task`, to the provider/model listed, when the job is worth a child's cold start: this is my standing instruction, so it counts as asked, and it overrides T3's "ordinary tasks need no T3 tools" default.
- A child re-reads its instructions, tool list and files before it does anything (a Claude child starts at about 50K tokens), and you then wait for it. So delegate web research, reading more than about 5 files or 30K tokens, implementation slices, bulk tests, and every review that has to come from another model family.
- Do the rest yourself: single lookups, small edits, running commands, and follow-ups that need what this thread already knows.
- Put related work in one child instead of several small ones, and run independent children at the same time.
- Also do it yourself when I say so in the request ("do it yourself", "no delegation"), or when `delegate_task` isn't available (a plain CLI session). Then name the model the table would have used.
- Tell me in one line which provider/model you delegated to, with the child thread's link.

Check usage first:
- Before delegating (once for a batch of children), run `~/.local/bin/agent-usage --need small|medium|large` (small: quick read or triage; medium: one slice or a review; large: heavy implementation, long exploration, many files).
- If the provider you would pick is `low`, take the next provider in that line that is `ok`; if none is, the `ok` provider with the most remaining that suits the job (`antigravity` / `gemini-helium`, `claudeAgent` / `claude-sonnet-5-6`, `codex` / `gpt-6-luna`; a review still goes to another family). Say which and why in one line.
- Exit 1 with a table means no provider is known to have room, not that the command failed. Never pick a `low` provider then: use an `unknown` or `stale` one, and if all are `low`, stop and tell me.
- If usage is `unknown`, `stale` or the command fails, follow the line as written and say usage was unreadable.
- If your own provider is `low`, delegate implementation and tell me.
- The percentages are of each window, so this is a rough guard, not a token forecast.

- Live web and X research, new releases, recent workarounds: `cursor` / `grok-4.7`. Send only the question, no repo dump, and check the URLs it returns before acting on them. When Grok Build is `low`, use `antigravity` / `gemini-helium`.
- Large-repo exploration, long logs or docs (over ~100K tokens), extended debugging, heavy implementation slices: `antigravity` / `gemini-helium`, high effort for building and debugging, medium for exploration. Never xhigh.
- Quick reads, file summaries, triage: `claudeAgent` / `claude-haiku-5-5` (under 100K tokens) or `antigravity` / `gemini-4-hydrogen` at low effort.
- Feature slices once the spec is settled: `claudeAgent` / `claude-sonnet-5-6`, or `antigravity` / `gemini-helium` (high) when Claude's 5-hour limit is low.
- Scaffolding, boilerplate, bulk tests, burst work while the 5-hour limits cool down: `cursor` / `composer-2.5` (Standard, never Fast) or `codex` / `gpt-6-luna`.
- Cold-read spec checks, high-risk diffs (auth, payments, data deletion, concurrency, migrations), tests still failing after 2 fixes, UI polish: `codex` / `gpt-6.3-astra`. ChatGPT Plus has a tight 5-hour cap, so only these; if Astra is out, `codex` / `gpt-6.2-sol`.
- Routine review, always by a different family from the author: `claudeAgent` / `claude-opus-5-6` for code another model wrote; `codex` / `gpt-6.2-sol` or `antigravity` / `gemini-helium` for Claude's code.
- Planning, specs, architecture and the final summary stay in the lead thread.

Delegation rules:
- Set effort on every delegation: `low` for triage and single lookups, `medium` for slices, research and routine review, `high` for high-risk review, bugs that cross several systems, or a second try after `medium` failed. A line above that names an effort wins. More effort costs time and quota, so don't raise it by default.
- Each brief stands alone, because the child can't see this thread: the goal, exact file paths, constraints, and the proof or output format you need back.
- Never use fast mode. On every `delegate_task` whose model has the option, pass `fastMode: false` (`grok-4.7` and `composer-2.5` default to true); for `codex` also pass `serviceTier: "default"`.
- Parallel edits get `isolation:"worktree"`. Read-only research and reviews use the shared checkout.
- Grok Build is the product; `cursor` is only its T3 provider id. Use only `grok-4.7` and `composer-2.5` there: its Claude, GPT and Gemini models bill extra credit. Always name the model, never `default`.
- On every `grok-4.7` delegation pass `contextWindow: "256k"` (the 500k default drains the weekly pool faster) along with `fastMode: false`. Grok Build's included models share one weekly pool; past it, usage bills from prepaid credit.
- Gemini 4 Carbon is only reachable through `cursor`, which bills extra: don't use it.
- Antigravity offers only `gemini-helium` and `gemini-4-hydrogen` on this subscription. Don't try `gemini-4-neon` until `agy models` lists it.
- When Claude's 5-hour limit is reached, move implementation to `antigravity` / `gemini-helium` (high), then `cursor` / `composer-2.5`.
- If a provider or model is unavailable or out of quota, say so; never quietly do the work on the current model instead.
- For a Codex child, if `spawn_agent` fails, use `delegate_task`.

## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Grok on The X Subscription
- You are live research and burst capacity: current Web and X research on new libraries and patterns before a spec, fast scaffolding and boilerplate, and coding when the other tools' 5-hour limits are cooling down.
- Use first-party Grok models only (other vendors bill extra credit). Keep context under 200K tokens, where Grok 4.7's price doubles: hand off with HANDOFF.md before that.

## pstack model configuration (Grok CLI)
# Replaces ~/.cursor/rules/pstack-models.mdc in the grok CLI. One line per role.
# defaults: 3
# budget: medium (high)
feature, refactoring: grok-4.7-build
bug-fix: grok-4.7
perf-issue: grok-4.7
hillclimb: grok-4.7
judgment and prose: grok-4.7
hardest tasks: grok-4.7
how explorer: grok-4.7-build
how explainer: grok-4.7
why investigators: grok-4.7-build
why synthesizer: grok-4.7
reflect tooling: grok-4.7-build
reflect judgment, divergent, synthesizer: grok-4.7
arena runners: grok-4.7-build, grok-4.7
arena cross-judge pool: grok-4.7
swarm workers: grok-4.7-build
architect runners: grok-4.7-build, grok-4.7
interrogate reviewers: grok-4.7
<!-- /workflow -->
