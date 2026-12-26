## Routing (T3 Code `delegate_task`)
Delegate with `delegate_task`, to the provider/model listed, when the job is worth a child's cold start.
- A child re-reads its instructions, tool list and files before it does anything (a Claude child starts at about 50K tokens), and you then wait for it. So delegate web research, reading more than about 5 files or 30K tokens, implementation slices, bulk tests, and every review that has to come from another model family.
- Do the rest yourself: single lookups, small edits, running commands, and follow-ups that need what this thread already knows.
- Put related work in one child instead of several small ones, and run independent children at the same time.
- Also do it yourself when I say so in the request ("do it yourself", "no delegation"), or when `delegate_task` isn't available (a plain CLI session). Then name the model the table would have used.
- Tell me in one line which provider/model you delegated to, with the child thread's link.

Check usage first:
- Before delegating (once for a batch of children), run `~/.local/bin/agent-usage --need small|medium|large` (small: quick read or triage; medium: one slice or a review; large: heavy implementation, long exploration, many files).
- If the provider you would pick is `low`, take the next provider in that line that is `ok`; if none is, the `ok` provider with the most remaining that suits the job (`claudeAgent` / `claude-sonnet-5-6`, `antigravity` / `gemini-helium`, `codex` / `gpt-6-luna`; a review still goes to another family). Say which and why in one line.
- Exit 1 with a table means no provider is known to have room, not that the command failed. Never pick a `low` provider then: use an `unknown`, `stale` or `unconfirmed` one, and if all are `low`, stop and tell me.
- If a row says `blocked` or the command fails, don't delegate: usage can't be read from here, so tell me the row or error and stop.
- If a row is `unknown`, `stale` or `unconfirmed`, follow the line as written and say which it was.
- If your own provider is `low`, delegate implementation and tell me.
- The percentages are of each window, so this is a rough guard, not a token forecast.

Claude usually has the most room, so it takes the work it benchmarks well at; the others are overflow and second opinions.

- Live web and X research, new releases, recent workarounds: `cursor` / `grok-4.7` at `medium`, `contextWindow: "256k"`, `fastMode: false`. Send only the question, no repo dump, and check the URLs it returns before acting on them. **Never use `grok-4.7` for coding slices.** When Grok Build is `low`, or it ends without a report, use `claudeAgent` / `claude-sonnet-5-6`.
- Repo exploration, long logs and docs: `claudeAgent` / `claude-sonnet-5-6` at medium; `claude-opus-5-6` at low when the question is hard. Fallback: `antigravity` / `gemini-helium` at medium.
- Hard or ambiguous features, debugging that crosses several files or systems: `claudeAgent` / `claude-opus-5-6` at medium, high after a failure. Fallback: `antigravity` / `gemini-helium` at high.
- Quick reads, triage, narrow lookups (under 100K tokens), and post-approval slicing for large plans (≥3 slices): `claudeAgent` / `claude-haiku-5-5` at low, never medium or above. Fallback: `codex` / `gpt-6-luna` at low or `antigravity` / `gemini-4-hydrogen` at low.
- Feature slices once the spec is settled, frontend included: `claudeAgent` / `claude-sonnet-5-6` at high. Fallback: `antigravity` / `gemini-helium` at high or `codex` / `gpt-6.2-sol` at medium.
- Scaffolding, boilerplate, bulk tests: `claudeAgent` / `claude-sonnet-5-6` at low. Fallback: `cursor` / `composer-2.5` (Standard, never Fast) or `codex` / `gpt-6-luna`.
- Cold-read spec checks, high-risk diffs (auth, payments, data deletion, concurrency, migrations), tests still failing after 2 fixes, UI polish: `codex` / `gpt-6.3-astra`. ChatGPT Plus has a tight 5-hour cap, so only these; if Astra is out, `codex` / `gpt-6.2-sol`.
- Routine review, always by a different family from the author: `claudeAgent` / `claude-opus-5-6` for code another model wrote; `codex` / `gpt-6.2-sol` or `antigravity` / `gemini-helium` for Claude's code.
- Planning, specs, architecture and the final summary stay in the lead thread.

Delegation rules:
- Set effort on every delegation: `low` for triage and single lookups, `medium` for slices, research and routine review, `high` for high-risk review, bugs that cross several systems, or a second try after `medium` failed. A line above that names an effort wins. More effort costs time and quota, so don't raise it by default.
- Never run `claude-sonnet-5-6` at xhigh or max (`claude-opus-5-6` at low scores the same for no more), never raise `claude-haiku-5-5` above `low`, and never delegate to Fable (on Pro it bills usage credits).
- Each brief stands alone, because the child can't see this thread: the goal, applicable skill name + `SKILL.md` path (or its key checklist if the child's sandbox blocks `~`, e.g. Antigravity), exact allowed/forbidden file paths, constraints, verification command, and the proof or output format you need back.
- **Task sizing & concurrency (M3 Pro, 18 GB unified memory)**: target **3–10 min bounded vertical slices** (one test seam each). Do not split `<30s` micro-probes (a child cold start costs ~84K input tokens); batch small reads or run them inline. Run **at most 4 concurrent subagents total**, **at most 2 running heavy builds/tests/compiles at once**, and **at most 2 per provider** when its headroom is below 40% (`agent-usage --need large`).
- Never use fast/priority mode — on **top-level threads as well as `delegate_task`**. Whenever a model exposes `fastMode`, pass `fastMode: false` (`grok-4.7` and `composer-2.5` default to true); for `codex` always pass `serviceTier: "default"`.
- Parallel edits get `isolation:"worktree"` on a **unique branch per child** (never share one branch across parallel edit subagents). Read-only research, probes, and reviews use the shared checkout.
- If a 5h limit hits, stop immediately — do not retry in a storm, and never switch providers on a long thread just to burst-spawn new children. Write `HANDOFF.md` and stop.
- Grok Build is the product; `cursor` is only its T3 provider id. Use only `grok-4.7` and `composer-2.5` there: its Claude, GPT and Gemini models bill extra credit. Always name the model, never `default`.
- On every `grok-4.7` delegation pass `contextWindow: "256k"` (the 500k default drains the weekly pool faster) along with `fastMode: false`. Grok Build's included models share one weekly pool; past it, usage bills from prepaid credit.
- Gemini 4 Carbon is only reachable through `cursor`, which bills extra: don't use it.
- Antigravity offers only `gemini-helium` and `gemini-4-hydrogen` on this subscription. Don't try `gemini-4-neon` until `agy models` lists it.
- When Claude is `low`, move implementation to `antigravity` / `gemini-helium` (high), then `cursor` / `composer-2.5`.
- If a provider or model is unavailable or out of quota, say so; never quietly do the work on the current model instead.
- For a Codex child, if `spawn_agent` fails, use `delegate_task`.
