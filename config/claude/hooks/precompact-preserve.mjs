#!/usr/bin/env node
// PreCompact hook: give the compactor the facts a summary tends to lose,
// read from git and the task-context files rather than from the chat.
// stdout is capped below Claude Code's 10,000-character hook output limit.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const MAX_OUTPUT_CHARS = 9500;
const MAX_FILE_CHARS = 3000;

function readStdin() {
  try {
    return JSON.parse(readFileSync(0, "utf8"));
  } catch {
    return {};
  }
}

function git(cwd, ...args) {
  try {
    return execFileSync("git", args, { cwd, encoding: "utf8", timeout: 3000 }).trim();
  } catch {
    return "";
  }
}

function readCapped(path) {
  try {
    const text = readFileSync(path, "utf8").trim();
    return text.length > MAX_FILE_CHARS ? text.slice(-MAX_FILE_CHARS) : text;
  } catch {
    return "";
  }
}

const event = readStdin();
const cwd = event.cwd || process.env.CLAUDE_PROJECT_DIR || process.cwd();
const taskDir = join(cwd, ".claude", "task-context");
const sections = [
  "Preserve verbatim in the summary: the modified files and active branch/worktree; " +
    "exact failing test names, error output and verification commands run; every " +
    "approach already tried and ruled out, with why; all user-stated constraints; " +
    "and the exact next step.",
];
const root = git(cwd, "rev-parse", "--show-toplevel");
if (root) {
  const branch = git(cwd, "branch", "--show-current") || "(detached HEAD)";
  sections.push(`Branch: ${branch}  (worktree: ${root})`);
  sections.push(`git status --short:\n${git(cwd, "status", "--short") || "(clean)"}`);
  sections.push(`Recent commits:\n${git(cwd, "log", "--oneline", "-8") || "(none yet)"}`);
}
for (const name of ["progress.md", "HANDOFF.md"]) {
  const text = readCapped(join(taskDir, name));
  if (text) sections.push(`${name}:\n${text}`);
}
process.stdout.write(sections.join("\n\n").slice(0, MAX_OUTPUT_CHARS) + "\n");
