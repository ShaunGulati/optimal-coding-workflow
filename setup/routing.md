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
