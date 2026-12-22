#!/bin/sh
# Replaces the Antigravity pstack section (the last block of ~/.gemini/GEMINI.md).
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
G="${GEMINI_MD:-$HOME/.gemini/GEMINI.md}"
grep -q '^## pstack model configuration (Antigravity)' "$G" || { echo "section not found in $G" >&2; exit 1; }
cp "$G" "$G.bak-models"
sed '/^## pstack model configuration (Antigravity)/,$d' "$G.bak-models" > "$G"
cat "$SRC/gemini-pstack-models.md" >> "$G"
echo "updated $G (backup: $G.bak-models)"
