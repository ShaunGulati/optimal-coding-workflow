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

## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Cursor (Grok Build) model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Antigravity on Google AI Pro
- You are the heavy workhorse and overflow: long multi-file builds and debugging on Gemini 4 Neon, wide exploration (/swarm) on Gemini 4 Carbon, and Claude Sonnet/Opus 5.5 from this plan's separate meter when Claude Pro's 5-hour limit is reached.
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
