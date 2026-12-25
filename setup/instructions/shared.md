## If you are a delegated child or subagent
You are one if another agent wrote your task. Your brief then limits what these rules ask of you, and this section wins over the sections below and the routing rules:
- Do the task yourself. Don't delegate, spawn agents or run workflows unless the brief says to.
- Don't read or write `.claude/task-context/HANDOFF.md`, and don't branch, commit or push, unless the brief says to. The lead owns those and the checkout may be shared.
- Stay inside the brief and report back in the format it asks for. Report anything else you notice instead of acting on it.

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
