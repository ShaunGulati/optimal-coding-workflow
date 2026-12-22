#!/bin/sh
# SessionStart(compact) hook: put the on-disk task state back into context
# right after a compaction, since the summary may have dropped details.
dir="${CLAUDE_PROJECT_DIR:-$PWD}/.claude/task-context"
for name in progress.md HANDOFF.md; do
  if [ -s "$dir/$name" ]; then
    printf '%s (from disk):\n' "$name"
    tail -c 4000 "$dir/$name"
    printf '\n\n'
  fi
done
exit 0
