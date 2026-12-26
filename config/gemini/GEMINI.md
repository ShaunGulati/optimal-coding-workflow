<!-- context7 -->
Use Context7 MCP to fetch current documentation whenever the user asks about a library, framework, SDK, API, CLI tool, or cloud service — even well-known ones like React, Next.js, Prisma, Express, Tailwind, Django, or Spring Boot. This includes API syntax, configuration, version migration, porting code between libraries, platforms, or SQL dialects, library-specific debugging, setup instructions, and CLI tool usage. Use even when you think you know the answer — your training data may not reflect recent changes. Prefer this over web search for library docs.

Do not use for: refactoring, debugging, or reviewing code that does not depend on a library or platform API, or general programming concepts.

## Steps

1. Always start with `resolve-library-id` using the library name and what to look up in the library's documentation, unless the user provides an exact library ID in `/org/project` format
2. Pick the best match (ID format: `/org/project`) by: exact name match, description relevance, code snippet count, source reputation (High/Medium preferred), and benchmark score (higher is better). If results don't look right, try alternate names or queries (e.g., "next.js" not "nextjs", or rephrase the question). Use version-specific IDs when the user mentions a version
3. `query-docs` with the selected library ID and what to look up in the library's documentation (not single words), scoped to a single concept. If the question spans multiple distinct concepts (e.g. routing and auth and caching), make a separate `query-docs` call per concept with the same library ID, unless the question is about how the concepts interact — combined queries dilute ranking and return shallow results for each topic
4. Answer using the fetched docs
<!-- context7 -->

<!-- workflow: managed by setup/install.py -->
# Coding workflow (shared by Claude Code, Codex, Antigravity and Grok)

## If you are a delegated child or subagent
You are one if another agent wrote your task. Your brief then limits what these rules ask of you, and this section wins over the sections below and the routing rules:
- Do the task yourself. Don't delegate, spawn agents or run workflows unless the brief says to.
- Don't read or write `.claude/task-context/HANDOFF.md`, and don't branch, commit or push, unless the brief says to. The lead owns those and the checkout may be shared.
- Stay inside the brief and report back in the format it asks for. Report anything else you notice instead of acting on it.
- If the brief names a skill (e.g. `tdd`, `diagnosing-bugs`, `code-review`, `pstack:poteto-mode`), invoke it — or read its `SKILL.md` directly if your harness does not expose it — before acting.

## How work flows
- **Intake gate before coding** (any non-trivial request): if there are gaps in scope, domain terms, risk, or test seams, grill me first (`grill-with-docs`). Then restate the plan in plain English (`pstack:in-your-own-words`: what will change, what won't, acceptance tests, and provider/concurrency plan) and wait for me to approve or modify it before building.
- **After approval, run autonomously**: turn the approved picture into a spec and bounded vertical slices (`to-spec`, `to-tickets`; each one narrow path through schema, API, UI and tests, ~3–10 min). For small plans (<3 slices), list them inline to avoid child cold-start overhead; for large plans (≥3 slices), you may delegate slicing once to a small model per `routing.md`. Do not end turns asking me to confirm mid-build.
- Before starting, read `.claude/task-context/HANDOFF.md` if it exists: another agent may have left the previous slice there.
- Prove each slice works before stopping: run the tests, build and lint, and drive the real app (CLI, server or browser) when the change is user-facing. Paste the commands and their exit codes. When verification passes, update `.claude/task-context/HANDOFF.md` (max 15 lines: what changed, branch/worktree, how it was verified, what was ruled out, next step) and stop.
- After **3 distinct failed approaches** on the same problem (minor tweaks count as the same approach), stop and report each approach, exact errors/outputs, what was ruled out, and next options.
- **Auto-handoff**: at the end of a slice, past about **40 user/assistant turns or 5 compactions**, or when your usage limit is close, write `HANDOFF.md` and start a fresh thread instead of compacting again.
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

## Skills
- Use Matt Pocock and `pstack` skills by step: `grill-with-docs` (intake gaps), `pstack:in-your-own-words` (plain-English restatement), `to-spec` / `to-tickets` (plan & slices), `pstack:poteto-mode` (core slices), `tdd` / `pstack:tdd` (test-first loops & bug fixes), `diagnosing-bugs` (hard debugging), `code-review` / `pstack:interrogate` / `pstack:blast-radius` (review & risk).
- If a harness does not expose a skill natively (e.g. Antigravity or Grok Build in T3), read its `SKILL.md` directly: Matt Pocock at `~/.agents/skills/<name>/SKILL.md`, `pstack` at `~/.gemini/config/plugins/pstack/skills/<name>/SKILL.md` (or `~/.claude/plugins/cache/cursor-plugins/pstack/*/skills/<name>/SKILL.md` / `~/.codex/plugins/cache/cursor-plugins/pstack/*/skills/<name>/SKILL.md`).

## Routing (T3 Code `delegate_task`)
If I started this thread in T3 Code, you are the lead, and delegating with `delegate_task` is my standing instruction: it counts as asked and overrides T3's "ordinary tasks need no T3 tools" default.
- Before web research, reading more than about 5 files or 30K tokens, an implementation slice, bulk tests or a review by another model family, read `~/.local/share/agent-workflow/routing.md` (once per thread) and follow it.
- Before starting an autonomous multi-slice build as lead, run `~/.local/bin/agent-playbook` (pass `--model <id>` if needed) to load the matching orchestrator playbook (`ultracode` for Claude, `persistent` for GPT/Codex).
- Do single lookups, small edits and commands yourself, without reading it. A delegated child never reads it.

## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Antigravity on Google AI Pro
- You are the overflow builder: long multi-file builds, debugging and wide exploration on Gemini Helium when Claude Pro is low.
- AI Credit Overages must stay at Never.

## pstack model configuration (Antigravity)
# Replaces ~/.cursor/rules/pstack-models.mdc in Antigravity. One line per role.
# defaults: 3
# budget: medium (high for building and debugging, Google's default for Gemini Helium; never xhigh)
feature, refactoring: gemini-helium-high
bug-fix: gemini-helium-high
perf-issue: gemini-helium-high
hillclimb: gemini-helium-medium
judgment and prose: gemini-helium-high
hardest tasks: gemini-helium-high
how explorer: gemini-4-hydrogen-low
how explainer: gemini-helium-medium
why investigators: gemini-4-hydrogen-low
why synthesizer: gemini-helium-high
reflect tooling: gemini-4-hydrogen-low
reflect judgment, divergent, synthesizer: gemini-helium-high
arena runners: gemini-helium-high, gemini-4-hydrogen-high
arena cross-judge pool: gemini-helium-high, gemini-4-hydrogen-high
swarm workers: gemini-4-hydrogen-low
architect runners: gemini-helium-high, gemini-4-hydrogen-high
interrogate reviewers: gemini-helium-high, gemini-4-hydrogen-high
<!-- /workflow -->
