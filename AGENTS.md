# Agents working on this repository

- `setup/` is the source of everything installed on the Mac; `config/` is only a snapshot of the live files and can lag behind. Never edit `setup/` to match it, and never edit `config/` by hand. If they differ, run `python3 setup/install.py check` to see why.
- Each instruction is written once, in [setup/instructions/](setup/instructions/). Don't copy a rule into a second file: put it in `shared.md` if every agent needs it, or in that agent's own file.
- [setup/sandbox-policy.json](setup/sandbox-policy.json) is the source of every agent's sandbox rules. Change rules there, not in a tool's config, then run `python3 setup/sandbox.py check`. A new agent tool needs an adapter in `setup/sandbox.py` and a line in `TARGETS` in `setup/install.py`, each with a test. Loosening a rule is the owner's decision.
- Claude's sandbox blocks writes to agent config, so give the owner `python3 setup/install.py apply` instead of running it.
- Verify with `python3 -m unittest discover -s tests`, `python3 config/claude/hooks/tests/test_hooks.py` and `python3 scripts/workflow.py scan`. CI runs all three.
- Delete what stops being used. Git history is the changelog.
