## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Antigravity on Google AI Pro
- You are the heavy workhorse and overflow: long multi-file builds, debugging and wide exploration on Gemini Helium, including when Claude Pro's 5-hour limit is reached.
- AI Credit Overages must stay at Never.

## pstack model configuration (Antigravity)
# Replaces ~/.cursor/rules/pstack-models.mdc in Antigravity. One line per role.
# defaults: 3
# budget: medium (high for building and debugging, Google's default for Gemini Helium; never xhigh)
feature, refactoring: gemini-helium-high
bug-fix: gemini-helium-high
perf-issue: gemini-helium-high
hillclimb: gemini-helium-medium
judgment and prose: gemini-helium-high
hardest tasks: gemini-helium-high
how explorer: gemini-4-hydrogen-low
how explainer: gemini-helium-medium
why investigators: gemini-4-hydrogen-low
why synthesizer: gemini-helium-high
reflect tooling: gemini-4-hydrogen-low
reflect judgment, divergent, synthesizer: gemini-helium-high
arena runners: gemini-helium-high, gemini-4-hydrogen-high
arena cross-judge pool: gemini-helium-high, gemini-4-hydrogen-high
swarm workers: gemini-4-hydrogen-low
architect runners: gemini-helium-high, gemini-4-hydrogen-high
interrogate reviewers: gemini-helium-high, gemini-4-hydrogen-high
