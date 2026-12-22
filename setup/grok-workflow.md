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

## Your role: Grok on The X Subscription
- You are live research and burst capacity: current Web and X research on new libraries and patterns before a spec, fast scaffolding and boilerplate, and coding when the other tools' 5-hour limits are cooling down.
- Use first-party Grok models only (other vendors bill extra credit). Keep context under 200K tokens, where Grok 4.7's price doubles: hand off with HANDOFF.md before that.

## pstack model configuration (Grok CLI)
# Replaces ~/.cursor/rules/pstack-models.mdc in the grok CLI. One line per role.
# defaults: 3
# budget: medium (high)
feature, refactoring: grok-4.7-build-fast
bug-fix: grok-4.7
perf-issue: grok-4.7
hillclimb: grok-4.7
judgment and prose: grok-4.7
hardest tasks: grok-4.7
how explorer: grok-4.7-build-fast
how explainer: grok-4.7
why investigators: grok-4.7-build-fast
why synthesizer: grok-4.7
reflect tooling: grok-4.7-build-fast
reflect judgment, divergent, synthesizer: grok-4.7
arena runners: grok-4.7-build-fast, grok-4.7
arena cross-judge pool: grok-4.7
swarm workers: grok-4.7-build-fast
architect runners: grok-4.7-build-fast, grok-4.7
interrogate reviewers: grok-4.7
