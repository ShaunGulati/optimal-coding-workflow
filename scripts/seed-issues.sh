#!/bin/sh
# One-off: open the issues that were still open when this repo was created. Needs `gh auth login`.
set -eu
cd "$(dirname "$0")/.."

gh label create workflow --color 0e8a16 --description "Change to how the workflow runs" 2>/dev/null || true
gh label create decision --color fbca04 --description "Needs a decision from me" 2>/dev/null || true
gh label create tool-update --color 1d76db --description "A tool released a new version" 2>/dev/null || true

# The tool:<id> labels let check-updates comment on these instead of opening duplicates.
for t in grok-cli grok-build mattpocock-skills; do gh label create "tool:$t" --color c5def5 2>/dev/null || true; done

issue() { gh issue create --title "$1" --label "$2" --assignee @me --body "$3"; }

issue "Grok CLI is stuck on 1.0.52 (npm latest 1.0.116)" "tool-update,tool:grok-cli" \
"\`grok --version\` says 1.0.52 and ~/.grok/version.json was last checked 2026-10-14, so auto-update isn't running.
- [ ] Run \`grok update --check --json\` and then \`grok update\`
- [ ] Read ~/.grok/CHANGELOG.md for compat.claude / compat.cursor / rules changes
- [ ] Snapshot and commit"

issue "Grok Build app 3.32.24 → 3.35.11" "tool-update,tool:grok-build" \
"Grok Build is three minor versions behind the stable feed. Update it, then check that only grok-4.7 and composer-2.5 are first-party (the others bill extra) and that ~/.cursor/rules still loads. https://docs.grok.com/build/whats-new"

issue "Matt Pocock skills 1.3.1 → 1.3.2" "tool-update,tool:mattpocock-skills" \
"https://github.com/mattpocock/skills/blob/main/CHANGELOG.md. Check that /grill-with-docs, /to-spec and /to-tickets, which CLAUDE.md names, still exist. Update with \`claude plugin update mattpocock-skills@claude-plugins-official\`."

issue "Gemini 4 Neon missing from agy models" "workflow" \
"Waiting on Google support. The routing assumes \`antigravity\` / \`gemini-4-neon\` and falls back to \`gemini-helium\`.
When it's fixed:
- [ ] \`agy models | grep neon\`: confirm the exact slugs (assumed gemini-4-neon-{low,medium,high,xhigh})
- [ ] Fix setup/gemini-pstack-models.md and setup/routing.md if they differ, then run \`sh setup/apply-routing.sh\`
- [ ] Snapshot (state/agy-models.txt) and commit"

issue "Verify routing: a fresh T3 Claude thread delegates research to cursor/grok-4.7" "workflow" \
"Test prompt in a new thread: \"Research the latest pytest release notes, then summarise.\"
Pass: it calls delegate_task to \`cursor\` / \`grok-4.7\` and reports the child thread link. If it does the work itself, paste its reasoning here."

issue "Decide: allow local port binding in the Claude sandbox for dev servers" "decision" \
"Right now \`sandbox.network.allowLocalBinding\` is off, so dev servers and nested \`claude -p\` fail with EPERM inside Claude's Bash.
Options: turn it on, use \`/sandbox exclude <pattern>\` for specific commands, or keep running servers with \`!\`."

issue "Decide: how Claude should push and use gh while credentials are hidden" "decision" \
"The sandbox hides the gh credential helper, so \`git push\` and \`gh\` fail from Claude's Bash. CLAUDE.md says to hand me the \`!\` command.
Options: keep that, allow ~/.config/gh reads (removes a deny rule), or exclude \`gh\` / \`git push\` from the sandbox."

issue "srt leaves ~/.claude.json writable (it can hold MCP servers)" "decision" \
"~/.srt-settings.json allows writes to ~/.claude.json, which Claude Code needs for state, but an agent could add an MCP server there. Decide whether to accept that or watch the file (for example, diff its mcpServers in snapshot)."

issue "Restore config/ onto a new Mac" "workflow" \
"setup/install.sh writes the instruction files, but settings.json, hooks, hooks.json, srt and T3 files are still copied by hand. Add a restore command that reverses snapshot (~ back to the home path, and secrets taken from the keychain or prompted for)."

issue "Let an agent handle tool-update issues" "workflow" \
"Each tool-update issue ends with a brief for an agent. Next step: a scheduled agent (or a GitHub Action) that reads the release notes, checks the 'affects' files, and opens a PR or comments 'no workflow change'. Keep a person on merge."
