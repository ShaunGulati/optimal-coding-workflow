## pstack model configuration (Antigravity)
# Replaces ~/.cursor/rules/pstack-models.mdc in Antigravity. One line per role.
# gemini-4-neon-* may be missing from `agy models` (known account issue). If a Neon slug is
# rejected, run that role with inherit-parent instead, and say so once per session.
# defaults: 3
# budget: medium (medium; high for hard work, never xhigh)
feature, refactoring: gemini-4-neon-medium
bug-fix: gemini-4-neon-high
perf-issue: gemini-4-neon-high
hillclimb: gemini-4-neon-medium
judgment and prose: gemini-4-neon-high
hardest tasks: gemini-4-neon-high
how explorer: gemini-4-hydrogen-low
how explainer: gemini-4-neon-medium
why investigators: gemini-4-hydrogen-low
why synthesizer: gemini-4-neon-high
reflect tooling: gemini-4-hydrogen-low
reflect judgment, divergent, synthesizer: gemini-4-neon-high
arena runners: gemini-4-neon-high, gemini-helium-high
arena cross-judge pool: gemini-4-neon-high, gemini-helium-high
swarm workers: gemini-4-hydrogen-low
architect runners: gemini-4-neon-high, gemini-helium-high
interrogate reviewers: gemini-4-neon-high, gemini-helium-high
