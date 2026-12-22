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

## Your role: Codex on ChatGPT Plus
- You are the verifier and specialist: cold-read spec checks, high-risk PR review, hard bugs and migrations, UI polish. Claude Code does most feature building; Antigravity takes overflow.
- Plus has a 5-hour cap shared with ChatGPT. Use GPT-6.3 Astra only for the work above; routine edits run on GPT-6.2 Sol or GPT-6 Luna.
- Cold-read check of a spec: reply with only (1) its purpose in your own words, (2) the files and behaviour each ticket implies, (3) any ticket that admits more than one reading. Don't audit it for flaws.
- On the reserve allowance (gpt-reserve / Luna Reserve), do only tests and cleanup: write HANDOFF.md and stop before any design work.

## pstack model configuration (Codex)
# Replaces ~/.cursor/rules/pstack-models.mdc in Codex. One line per role. inherit-parent = the thread's own model.
# defaults: 3
# budget: small (medium). Panels are 2 wide to save the 5-hour cap.
feature, refactoring: inherit-parent
bug-fix: gpt-6.3-astra
perf-issue: inherit-parent
hillclimb: inherit-parent
judgment and prose: gpt-6.3-astra
hardest tasks: gpt-6.3-astra
how explorer: gpt-6-luna
how explainer: gpt-6.2-sol
why investigators: gpt-6.2-sol
why synthesizer: gpt-6.3-astra
reflect tooling: gpt-6-luna
reflect judgment, divergent, synthesizer: gpt-6.3-astra
arena runners: gpt-6.2-sol, gpt-6.3-astra
arena cross-judge pool: gpt-6.3-astra
swarm workers: gpt-6-luna
architect runners: gpt-6.2-sol, gpt-6.3-astra
interrogate reviewers: gpt-6.2-sol, gpt-6.3-astra
