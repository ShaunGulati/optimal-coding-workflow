# Tuning the agents

What each vendor recommends for its current models, and what this setup does about it. Last audited 2026-12-21. Git has the history, so edit this page in place.

## Rules for every instruction file

Anthropic and OpenAI say the same thing: state goals, constraints and project facts, and leave routine method to the model.

- Keep a line only if the agent could not work it out from the repo.
- Add a rule after a mistake repeats, not after the first one.
- Remove lines that are stale or contradict another line. Length alone is not a reason to cut.
- Don't paste one vendor's prompt advice into another vendor's file. Keep the shared rules plain and put model-specific lines in the "Your role" section.

## Where the tokens go

Measured from Claude Code's own logs, December 2026, 862 requests at list price: 38% re-reading context, 37% writing it to the cache, 25% output. 38% of requests carried more than 200K tokens.

- A Claude thread in T3 starts at 50-59K tokens. The Claude desktop app starts at about 100K.
- The skill list was the largest single part of one T3 thread's start (about 30K characters). Skills synced from claude.ai were 40% of it.
- Holding every request to 200K tokens would have saved about 5% on re-reads, and 150K about 10%. That ignores the cost of compacting.

So the levers are, in order: start a fresh thread per slice, delegate only work that repays a child's cold start, keep the starting context small, then lower effort.

## Claude (Opus 5.6, Sonnet 5.6, Haiku 5.5)

- Guides: [best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices), [Opus 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6), [Sonnet 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6), [Claude Code costs](https://code.claude.com/docs/en/costs).
- Audit: `/doctor prompt-audit` for instruction files, `/doctor` for setup, `/skill-doctor` for skill cost, `/usage` and `/context all` for tokens. `/claude-api prompt-audit` is for apps that call the API.
- Effort: start at `medium`. Anthropic says to work directly on simple tasks instead of delegating them.
- The Opus 5.6 prompt lines in Anthropic's guide are for API apps. Claude Code doesn't need them, so they are not in `CLAUDE.md`.
- Set by `setup/tune.py` (run by `setup/install.py`): compact at 200K instead of about 400K (T3 logs observed an effective `compactThr` of 167K on Claude 5.6); `medium` effort; no skills or plugins synced from claude.ai (they still work on claude.ai); the Google ADK skills listed by name only.

## Codex (GPT-6.3 Astra, GPT-6.2 Sol, GPT-6 Luna)

- Guides: [prompting GPT-6.2 in Codex](https://learn.chatgpt.com/guides/prompting-gpt-6-2-astra.md) (no 6.3 page found), [best practices](https://learn.chatgpt.com/guides/best-practices.md), [models](https://learn.chatgpt.com/docs/models.md).
- Audit: no prompt-audit command found. Check by hand against "Keep your AGENTS.md lean".
- Effort: Medium for a quick survey, High for one cause traced across systems, Extra High when several causes interact.
- Limits: `AGENTS.md` files are cut at 32 KiB combined. The skill list gets at most 2% of the context window.
- Fast and Ultrafast can use more of the plan's allowance, so they stay off.

## Antigravity (Gemini Helium, Gemini 4 Hydrogen)

- Guides: [Gemini Helium](https://ai.google.dev/gemini-api/docs/whats-new-gemini-helium), [Antigravity models](https://antigravity.google/docs/models/), [rules](https://antigravity.google/docs/rules/), [skills](https://antigravity.google/docs/skills/).
- Audit: no prompt-audit command found. `/learn` proposes rules from a session.
- Effort: Helium defaults to `high`, which Google recommends for coding and agent work. Use `low` or `medium` to save time and tokens, and `xhigh` only where `high` falls short.
- Limits: 24,000 bytes per rule file, 20,000 tokens for all always-on rules, and another 20,000 for skills, subagents and MCP tools.
- `gemini-4-neon` is documented for paid AI Pro, but `agy models` doesn't list it on this account, so nothing routes to it.

## Grok Build (Grok 4.7, Composer 2.5)

- Guides: [Grok 4.7](https://docs.grok.com/developers/grok-4-7), [prompting agents](https://docs.grok.com/build/agents-window/agent/prompting), [rules](https://docs.grok.com/build/agents-window/rules). The prompting page covers the app, not how to write prompts for the model.
- Audit: no prompt-audit command found. The context ring in the app shows what rules, skills and MCP servers cost.
- Effort: Grok 4.7 defaults to `high`. Fast costs 2x, so it stays off.

## T3 Code

Checked against its [settings source](https://github.com/pingdotgg/t3code/blob/main/packages/contracts/src/settings.ts) and [user docs](https://github.com/pingdotgg/t3code/tree/main/docs/user).

- **Compact idle threads** (`idleCompaction`): keep `onReturn`. `beforeCacheExpires` is a beta, and it spends tokens on threads you may never reopen. Both apply only above 200K tokens.
- **Auto-compact after**: leave empty, so Claude's own setting applies.
- `disabledSkills` hides skills by name from Claude, Codex and OpenCode only.
- `disabledAgentMcpServers` switches off MCP servers without editing each agent's config.
- **Permissions**: keep new threads on Auto. T3's own default is Full access, which turns off the Codex and Grok Build sandboxes.

## Auditing again

Do this when a route moves to a new model (the model alerts say so) or when an agent keeps ignoring a rule.

1. Open the vendor's guide above and look for a newer page.
2. Run the vendor's audit command if it has one.
3. Change one thing at a time in `setup/instructions/`, use it for a few real tasks, and compare quality and tokens before and after (T3's Usage page shows both cost and cache use).
4. Update this page and its audit date.
