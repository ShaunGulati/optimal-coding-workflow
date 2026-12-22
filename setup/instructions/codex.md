## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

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
