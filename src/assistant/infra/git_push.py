"""The one `git push` check: what counts as a push, and what the agent is told when it's refused.

Two readers, one copy: the permission gate (`permission_gate.is_git_push`, for a session switched
to Auto while it runs) and the PreToolUse hook every session started in Auto gets
(`scripts/hooks/block_git_push.py`, which loads this file by its path). Standard library only, and
no import of the app, so the hook can run it alone and fast.
"""

from __future__ import annotations

import re

SHELL_TOOLS = ("PowerShell", "Bash")
GIT_PUSH_BLOCKED = "git push is blocked in Auto. If the task needs one, say so in your summary and the user pushes."

# `git`, then any of its global options (`-C <path>`, `-c <name=value>`, `--git-dir <path>`,
# `--no-pager`, ...), then `push`: anywhere in the command, so after `cd x;`, inside an `&&`
# chain, and as `git.exe` or a quoted full path too. A guard against a push by mistake, not a
# sandbox: a script or an alias that pushes isn't seen.
_VALUE = r"""(?:"[^"]*"|'[^']*'|\S+)"""
_OPTION = rf"(?:-[Cc]\s+{_VALUE}|--(?:git-dir|work-tree|namespace|exec-path|config-env|super-prefix)\s+{_VALUE}|-\S+)"
GIT_PUSH = re.compile(rf"""\bgit(?:\.exe)?["']?(?:\s+{_OPTION})*\s+push\b""", re.IGNORECASE)


def runs_git_push(tool_name: object, command: object) -> bool:
    """A shell tool call (`tool_name` one of `SHELL_TOOLS`) whose command runs `git push` anywhere in it."""
    return tool_name in SHELL_TOOLS and bool(GIT_PUSH.search(str(command or "")))
