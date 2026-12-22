#!/bin/sh
# Installs the shared coding workflow and per-tool pstack model rules.
# Every file it replaces is backed up next to itself as <name>.bak-workflow.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
backup() { [ -e "$1" ] && cp "$1" "$1.bak-workflow" && echo "backed up $1"; return 0; }

# Codex: ~/.codex/AGENTS.md is Codex's global instruction file.
backup ~/.codex/AGENTS.md
cp "$SRC/codex-AGENTS.md" ~/.codex/AGENTS.md

# Antigravity: keep the Context7 block already in GEMINI.md, add the workflow after it.
backup ~/.gemini/GEMINI.md
grep -q '^# Coding workflow' ~/.gemini/GEMINI.md || { printf '\n' >> ~/.gemini/GEMINI.md; cat "$SRC/gemini-workflow.md" >> ~/.gemini/GEMINI.md; }

# Grok CLI: own rules, and stop it loading Claude/Cursor rules, CLAUDE.md and Claude hooks.
mkdir -p ~/.grok/rules
cp "$SRC/grok-workflow.md" ~/.grok/rules/workflow.md
cp "$SRC/grok-context7.md" ~/.grok/rules/context7.md
backup ~/.grok/config.toml
grep -q '^\[compat.claude\]' ~/.grok/config.toml || cat "$SRC/grok-config-additions.toml" >> ~/.grok/config.toml

# Cursor / Grok Build: workflow rule next to its existing context7 and pstack-models rules.
cp "$SRC/cursor-workflow.mdc" ~/.cursor/rules/workflow.mdc

# Claude Code: add the shared-agent section to the CLAUDE.md you already installed.
backup ~/.claude/CLAUDE.md
grep -q '^## Shared with the other agents' ~/.claude/CLAUDE.md || cat "$SRC/claude-additions.md" >> ~/.claude/CLAUDE.md

# ~/AGENTS.md held the old rules and Claude Code loads it in every repo under your home folder.
[ -e ~/AGENTS.md ] && mv ~/AGENTS.md ~/AGENTS.md.old-rules && echo "moved ~/AGENTS.md to ~/AGENTS.md.old-rules"
python3 -I "$SRC/add_routing.py"
echo "done"
