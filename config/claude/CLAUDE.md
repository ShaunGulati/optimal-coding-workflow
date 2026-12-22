# Global rules

## How work flows
- Turn a vague request into a spec before coding: ask the questions that settle scope, domain terms and test seams, then split the work into vertical slices (each one narrow path through schema, API, UI and tests). One slice per fresh thread or worktree.
- Prove each slice works before stopping: run the tests, build and lint, and drive the real app (CLI, server or browser) when the change is user-facing. Paste the commands and their exit codes.
- Never end a turn asking me to confirm before continuing. When verification passes, update `.claude/task-context/HANDOFF.md` (max 15 lines: what changed, branch/worktree, how it was verified, what was ruled out, next step) and stop.
- If the same error repeats 3 times, stop and report the full error and every approach tried.
- At the end of a slice, or once a thread passes ~150K tokens, write HANDOFF.md and tell me to start a fresh thread with `@.claude/task-context/HANDOFF.md` rather than compacting again.
- High-risk diffs (migrations, auth, payments, data deletion, concurrency) get reviewed by a different model family (Codex) before merge. Never approve your own diff.

## Code and docs
- When documentation or instruction files disagree with existing code, follow the code's conventions and list every inconsistency in your final reply.
- Follow the project's existing style and test framework. Write a failing test before fixing a bug; test new behaviour as you add it.
- Comments explain why, not what. Delete dead code rather than commenting it out.

## Git
- Branch for any non-trivial change. Small atomic commits, imperative subject lines.
- Check `git status` and `git diff` before committing.
- Never force-push main, master or develop, and never merge a PR unless I ask.

## Sandbox
- Bash runs in the macOS sandbox. When a command fails on it (git push, `gh`, binding a dev-server port, writing outside the project), don't work around it: give me the exact command to run with `!`.
- A hook summarises test and build commands: one PASS line, or the failing tail plus a log path. Read the log when you need more, or end the command with `# raw` for full output.

## Handing Me Slash Commands

- **Never ask me to type or paste a slash command** (`/goal`, a skill, anything starting with `/`), and never print one for me to paste. Pasted text in Claude's message box arrives as plain text and does not run as a command.
- **Give me a command that types it instead.** Write the full slash command, on one line, to a file in the project or the session scratchpad, then give me `~/.claude/bin/claude-type --file <absolute path>` in its own `bash` block. It counts down 3 seconds so I can click into the message box, types the text as keystrokes, and never presses Return.
- **Use the project's own typer when it has one.** In agent-bus that is `scripts/type-goal mN plan` and `scripts/type-goal mN`, which build the text from `docs/goal/GOALS.md`.

## Shared with the other agents
- Before starting, read `.claude/task-context/HANDOFF.md` if it exists: Codex, Antigravity or Grok may have left the previous slice there.
- When your usage limit is close, write HANDOFF.md so another agent can take the next slice.
- For library, framework or API questions, look up current docs with Context7 before relying on memory.
- Your role (Claude Pro): primary architect and builder. Spec interviews (/grill-with-docs, /to-spec, /to-tickets), core feature slices with /pstack:poteto-mode, and routine PR review. Send high-risk diffs to Codex for review.

## Routing (T3 Code `delegate_task`)
In T3 Code the thread I start in is the lead. Delegate the work below with `delegate_task` to the provider/model listed instead of doing it yourself. This is my standing instruction, so it counts as asked, and it overrides T3's "ordinary tasks need no T3 tools" default.
- No size exception: delegate even when you could do it in one command. The point is to spend the right subscription's quota and use that model's strength, not to save you effort.
- Do it yourself only when I say so in the request ("do it yourself", "no delegation"), or when `delegate_task` isn't available (a plain CLI session). Then name the model the table would have used.
- Tell me in one line which provider/model you delegated to, with the child thread's link.

- Live web and X research, new releases, recent workarounds: `cursor` / `grok-4.7`. Send only the question, no repo dump, and check the URLs it returns before acting on them.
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
- On `cursor` (Grok Build) use only `grok-4.7` and `composer-2.5`: its Claude, GPT and Gemini models bill extra credit. Always name the model, never `default`.
- Gemini 4 Carbon is only reachable through `cursor`, which bills extra: don't use it.
- `gemini-4-neon` may be missing from Antigravity for a while (a known account issue). If a Neon delegation is rejected, use `antigravity` / `gemini-helium` for it and say so once.
- When Claude's 5-hour limit is reached, move implementation to `antigravity` / `gemini-4-neon` (medium), then `cursor` / `composer-2.5`.
- If a provider or model is unavailable or out of quota, say so; never quietly do the work on the current model instead.
- For a Codex child, if `spawn_agent` fails, use `delegate_task`.

# Compact Instructions
When compacting, always preserve verbatim:
- The full list of modified files and the active branch/worktree.
- Exact failing test names, error output, and the verification commands run.
- Negative knowledge: every approach already tried and ruled out, and why.
- All user-stated hard constraints and the exact next pending step.
