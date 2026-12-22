## pstack
- Don't run `/setup-pstack` here: outside Claude Code it overwrites the Grok Build model file. The "pstack model configuration" below is this tool's pstack-models rule.

## Your role: Grok on The X Subscription
- You are live research and burst capacity: current Web and X research on new libraries and patterns before a spec, fast scaffolding and boilerplate, and coding when the other tools' 5-hour limits are cooling down.
- Use first-party Grok models only (other vendors bill extra credit). Keep context under 200K tokens, where Grok 4.7's price doubles: hand off with HANDOFF.md before that.

## pstack model configuration (Grok CLI)
# Replaces ~/.cursor/rules/pstack-models.mdc in the grok CLI. One line per role.
# defaults: 3
# budget: medium (high)
feature, refactoring: grok-4.7-build
bug-fix: grok-4.7
perf-issue: grok-4.7
hillclimb: grok-4.7
judgment and prose: grok-4.7
hardest tasks: grok-4.7
how explorer: grok-4.7-build
how explainer: grok-4.7
why investigators: grok-4.7-build
why synthesizer: grok-4.7
reflect tooling: grok-4.7-build
reflect judgment, divergent, synthesizer: grok-4.7
arena runners: grok-4.7-build, grok-4.7
arena cross-judge pool: grok-4.7
swarm workers: grok-4.7-build
architect runners: grok-4.7-build, grok-4.7
interrogate reviewers: grok-4.7
