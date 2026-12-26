## Orchestrator Playbook: GPT / Codex (`persistent`)
Load this only as the lead thread running an autonomous self-improving build loop on GPT / Codex (`gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6-luna`).

### Session setup
- Keep `serviceTier: "default"` on the **top-level thread and every child** — never use `priority` / fast mode.
- Run `~/.local/bin/agent-usage --need medium` before delegating or starting a long loop. ChatGPT Plus has a tight 5-hour cap; never burst-spawn children when headroom is below 40% (`--need large`).
- On this MacBook Pro (M3 Pro, 18 GB unified memory): **max 4 concurrent subagents total**, **max 2 running heavy builds/tests/compiles at once** (`tsc`, `pytest`, `cargo`, bundlers), and **max 2 per provider** when headroom is below 40%.

### Strict tests before looping
- Follow `tdd` (or `pstack:tdd`) before the first fix iteration: lock a **complete acceptance test matrix** covering happy paths, boundary/edge cases, error paths, and the real integration seam (CLI/API/UI).
- Write and confirm those tests fail for the right reason first. **Do not delete, skip, weaken, or relax those acceptance tests** during the loop to make them pass.
- Use `diagnosing-bugs` when a failure cause is unclear rather than guessing edits.
- Work in bounded 3–10 min steps. Never route coding slices to `cursor` / `grok-4.7` (web/X questions only).

### Anti-runoff stop rule
- Maintain a short approach log before each attempt: `#N: hypothesis -> change -> exact test output`.
- Minor parameter tweaks or retries of the same idea count as the **same** approach.
- After **3 distinct failed approaches** on the same problem, **stop the loop immediately** and report all 3 approaches, exact errors/outputs, what was ruled out, and the best next options.
- If a 5h limit hits, stop immediately — do not retry in a storm or switch providers mid-mega-thread to spawn a wave of children. Write `.claude/task-context/HANDOFF.md` (max 15 lines) and stop.
