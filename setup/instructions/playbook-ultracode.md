## Orchestrator Playbook: Claude (`ultracode`)
Load this only as the lead thread running an autonomous multi-slice build on Claude (`claude-opus-5-6` / `claude-sonnet-5-6`).

### Before fanning out
- Default effort to `medium` (use `high` only after a failure or for cross-system debugging). Never run `effort: max` unless explicitly requested, and never run `claude-sonnet-5-6` at `xhigh`/`max`.
- Run `~/.local/bin/agent-usage --need medium` before each batch. If Claude's 5h headroom is low, pause or move slices to an `ok` fallback rather than bursting into a limit cascade.
- On this MacBook Pro (M3 Pro, 18 GB unified memory): **max 4 concurrent subagents total**, **max 2 running heavy builds/tests/compiles at once** (`tsc`, `pytest`, `cargo`, bundlers), and **max 2 per provider** when its headroom is below 40% (`--need large`).

### Preventing subagent drift
- Every editing child gets `isolation: "worktree"` on its **own unique branch** (never share one branch across parallel edit subagents).
- Read-only research, probes, and reviews stay on the **shared checkout** (do not spin up worktrees for them).
- Target **bounded 3–10 min vertical slices** (one test seam each). Do not spawn `<30s` micro-probes; batch small reads or run them inline.
- Never route coding slices to `cursor` / `grok-4.7` (web/X questions only).
- Every child brief must include: (1) single clear goal, (2) applicable skill name + `SKILL.md` path (e.g. `pstack:poteto-mode`, `tdd`, `diagnosing-bugs`, `code-review`, `pstack:interrogate`, `pstack:blast-radius`), (3) exact allowed file paths and forbidden files, (4) exact test/verification command, (5) required return format, and (6) "do not spawn subagents, commit, push, or touch HANDOFF.md".
- Use `pstack:poteto-mode` as the default implementation style for slices, and `code-review` + `pstack:interrogate` (or `pstack:blast-radius` for wide refactors) when checking finished worktrees.

### Stopping rules
- Verify and integrate one finished worktree before launching the next wave.
- After **3 distinct failed approaches** on the same problem, stop and report the approaches tried, evidence, and next options.
- If a 5h limit hits, stop immediately — do not retry in a storm or switch providers on a long thread to burst-spawn new children. Write `.claude/task-context/HANDOFF.md` (max 15 lines) and stop.
