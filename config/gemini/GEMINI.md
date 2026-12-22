<!-- context7 -->
Use Context7 MCP to fetch current documentation whenever the user asks about a library, framework, SDK, API, CLI tool, or cloud service — even well-known ones like React, Next.js, Prisma, Express, Tailwind, Django, or Spring Boot. This includes API syntax, configuration, version migration, porting code between libraries, platforms, or SQL dialects, library-specific debugging, setup instructions, and CLI tool usage. Use even when you think you know the answer — your training data may not reflect recent changes. Prefer this over web search for library docs.

Do not use for: refactoring, debugging, or reviewing code that does not depend on a library or platform API, or general programming concepts.

## Steps

1. Always start with `resolve-library-id` using the library name and what to look up in the library's documentation, unless the user provides an exact library ID in `/org/project` format
2. Pick the best match (ID format: `/org/project`) by: exact name match, description relevance, code snippet count, source reputation (High/Medium preferred), and benchmark score (higher is better). If results don't look right, try alternate names or queries (e.g., "next.js" not "nextjs", or rephrase the question). Use version-specific IDs when the user mentions a version
3. `query-docs` with the selected library ID and what to look up in the library's documentation (not single words), scoped to a single concept. If the question spans multiple distinct concepts (e.g. routing and auth and caching), make a separate `query-docs` call per concept with the same library ID, unless the question is about how the concepts interact — combined queries dilute ranking and return shallow results for each topic
4. Answer using the fetched docs
<!-- context7 -->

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
In T3 Code the thread I start in is the lead. Delegate the work below with `delegate_task` to the provider/model listed instead of doing it yourself. This is my standing instruction, so it counts as asked, and it overrides T3's "ordinary tasks need no T3 tools" default.
- No size exception: delegate even when you could do it in one command. The point is to spend the right subscription's quota and use that model's strength, not to save you effort.
- Do it yourself only when I say so in the request ("do it yourself", "no delegation"), or when `delegate_task` isn't available (a plain CLI session). Then name the model the table would have used.
- Tell me in one line which provider/model you delegated to, with the child thread's link.

Check usage first:
- Before starting a task and before each `delegate_task`, run `~/.local/bin/agent-usage --need small|medium|large` (small: quick read or triage; medium: one slice or a review; large: heavy implementation, long exploration, many files).
- If the provider you would pick is `low`, take the next provider in that line that is `ok`; if none is, the `ok` provider with the most remaining that suits the job (`antigravity` / `gemini-helium`, `claudeAgent` / `claude-sonnet-5-6`, `codex` / `gpt-6-luna`; a review still goes to another family). Say which and why in one line.
- Exit 1 with a table means no provider is known to have room, not that the command failed. Never pick a `low` provider then: use an `unknown` or `stale` one, and if all are `low`, stop and tell me.
- If usage is `unknown`, `stale` or the command fails, follow the line as written and say usage was unreadable.
- If your own provider is `low`, delegate implementation and tell me.
- The percentages are of each window, so this is a rough guard, not a token forecast.

- Live web and X research, new releases, recent workarounds: `cursor` / `grok-4.7`. Send only the question, no repo dump, and check the URLs it returns before acting on them. When Grok Build is `low`, use `antigravity` / `gemini-helium`.
- Large-repo exploration, long logs or docs (over ~100K tokens), extended debugging, heavy implementation slices: `antigravity` / `gemini-4-neon`, medium effort, high if stuck. Never xhigh.
- Quick reads, file summaries, triage: `claudeAgent` / `claude-haiku-5-5` (under 100K tokens) or `antigravity` / `gemini-4-hydrogen` at low effort.
- Feature slices once the spec is settled: `claudeAgent` / `claude-sonnet-5-6`, or `antigravity` / `gemini-4-neon` (medium) when Claude's 5-hour limit is low.
- Scaffolding, boilerplate, bulk tests, burst work while the 5-hour limits cool down: `cursor` / `composer-2.5` (Standard, never Fast) or `codex` / `gpt-6-luna`.
- Cold-read spec checks, high-risk diffs (auth, payments, data deletion, concurrency, migrations), tests still failing after 2 fixes, UI polish: `codex` / `gpt-6.3-astra`. ChatGPT Plus has a tight 5-hour cap, so only these; if Astra is out, `codex` / `gpt-6.2-sol`.
- Routine review, always by a different family from the author: `claudeAgent` / `claude-opus-5-6` for code another model wrote; `codex` / `gpt-6.2-sol` or `antigravity` / `gemini-4-neon` for Claude's code.
- Planning, specs, architecture and the final summary stay in the lead thread.

Delegation rules:
- Each brief stands alone, because the child can't see this thread: the goal, exact file paths, constraints, and the proof or output format you need back.
- Never use fast mode. On every `delegate_task` whose model has the option, pass `fastMode: false` (`grok-4.7` and `composer-2.5` default to true); for `codex` also pass `serviceTier: "default"`.
- Parallel edits get `isolation:"worktree"`. Read-only research and reviews use the shared checkout.
- Grok Build is the product; `cursor` is only its T3 provider id. Use only `grok-4.7` and `composer-2.5` there: its Claude, GPT and Gemini models bill extra credit. Always name the model, never `default`.
- On every `grok-4.7` delegation pass `contextWindow: "256k"` (the 500k default drains the weekly pool faster) along with `fastMode: false`. Grok Build's included models share one weekly pool; past it, usage bills from prepaid credit.
- Gemini 4 Carbon is only reachable through `cursor`, which bills extra: don't use it.
- `gemini-4-neon` may be missing from Antigravity for a while (a known account issue). If a Neon delegation is rejected, use `antigravity` / `gemini-helium` for it and say so once.
- When Claude's 5-hour limit is reached, move implementation to `antigravity` / `gemini-4-neon` (medium), then `cursor` / `composer-2.5`.
- If a provider or model is unavailable or out of quota, say so; never quietly do the work on the current model instead.
- For a Codex child, if `spawn_agent` fails, use `delegate_task`.

## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Antigravity on Google AI Pro
- You are the heavy workhorse and overflow: long multi-file builds, debugging and wide exploration on Gemini 4 Neon (Gemini Helium until Neon appears), including when Claude Pro's 5-hour limit is reached.
- AI Credit Overages must stay at Never.

## pstack model configuration (Antigravity)
# Replaces ~/.cursor/rules/pstack-models.mdc in Antigravity. One line per role.
# gemini-4-neon-* may be missing from `agy models` (known account issue). If a Neon slug is
# rejected, run that role with inherit-parent instead, and say so once per session.
# defaults: 3
# budget: medium (medium; high for hard work, never xhigh)
feature, refactoring: gemini-4-neon-medium
bug-fix: gemini-4-neon-high
perf-issue: gemini-4-neon-high
hillclimb: gemini-4-neon-medium
judgment and prose: gemini-4-neon-high
hardest tasks: gemini-4-neon-high
how explorer: gemini-4-hydrogen-low
how explainer: gemini-4-neon-medium
why investigators: gemini-4-hydrogen-low
why synthesizer: gemini-4-neon-high
reflect tooling: gemini-4-hydrogen-low
reflect judgment, divergent, synthesizer: gemini-4-neon-high
arena runners: gemini-4-neon-high, gemini-helium-high
arena cross-judge pool: gemini-4-neon-high, gemini-helium-high
swarm workers: gemini-4-hydrogen-low
architect runners: gemini-4-neon-high, gemini-helium-high
interrogate reviewers: gemini-4-neon-high, gemini-helium-high
