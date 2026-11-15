"""PreToolUse hook for an Auto agent's shell calls: `git push` is refused wherever it sits in the command.

The app gives this hook to each agent session it starts in Auto (`AgentProfile.command` passes it
with `--settings`), so it holds under `bypassPermissions`, where no permission rule is asked. It
is not in `.claude/settings.json`: your own Claude Code sessions never run it.

Reads the hook JSON from stdin (`tool_name`, `tool_input.command`). Exit 2 blocks the call and
Claude Code gives the agent the reason written to stderr; exit 0 lets it through.

What counts as a push is the app's own check, one copy: `src/assistant/infra/git_push.py`,
loaded by its path (no import of the app, so the hook starts fast).

If the check itself can't run (unreadable input, the check file gone), the shell call is refused
too: a block that fails open is no block. Standard library only.
"""

import importlib.util
import json
import sys
from pathlib import Path

CHECK_FILE = Path(__file__).resolve().parents[2] / "src" / "assistant" / "infra" / "git_push.py"
BLOCKED = 2


def load_check():
    """The app's `git_push` module, run from its file."""
    spec = importlib.util.spec_from_file_location("assistant_git_push", CHECK_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    try:
        check = load_check()
        # utf-8-sig: PowerShell pipes add a BOM that json.loads rejects.
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        pushes = check.runs_git_push(data.get("tool_name"), (data.get("tool_input") or {}).get("command"))
    except Exception as exc:
        sys.stderr.write(f"The git push check couldn't run ({exc}), so this shell call is refused. Tell the user.")
        return BLOCKED
    if pushes:
        sys.stderr.write(check.GIT_PUSH_BLOCKED)
        return BLOCKED
    return 0


if __name__ == "__main__":
    sys.exit(main())
