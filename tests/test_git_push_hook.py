"""`git push` is refused wherever it sits in a command, under `bypassPermissions` too
(docs/next-steps/control-by-tool-call.md, item 3).

One check (`assistant.infra.git_push`), two readers: the permission gate (`is_git_push`, a session
switched to Auto while it runs) and the PreToolUse hook every session started in Auto gets
(`scripts/hooks/block_git_push.py`, run here as the subprocess Claude Code would start).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from assistant.contracts import PermissionMode
from assistant.infra import AgentProfile, ClaudeSession
from assistant.infra.agent_profile import PUSH_HOOK, push_hook
from assistant.infra.git_push import GIT_PUSH_BLOCKED, SHELL_TOOLS, runs_git_push
from assistant.infra.permission_gate import is_git_push
from assistant.testkit import wait_until

PUSHES = [
    "git push",
    "git push origin main",
    "git -C x push",
    'git -C "C:\\my repo" push --force',
    "git -c user.name=me --no-pager push",
    "git --git-dir x/.git push",
    "cd repo; git add .; git commit -m done; git push origin main",
    "cd x && git  push",
    '& "C:\\Program Files\\Git\\bin\\git.exe" push',
]
HARMLESS = [
    "git status",
    "git log --oneline -5",
    'git commit -m "push the fix"',
    "git stash push",
    "git checkout push-notes",
    "Get-Content pushes.txt",
]


def _hook(payload: object) -> subprocess.CompletedProcess:
    """Run the hook as Claude Code does: the call as JSON on stdin; exit 2 blocks, the reason on stderr."""
    data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return subprocess.run([sys.executable, str(PUSH_HOOK)], input=data, capture_output=True, timeout=30, check=False)


def _call(command: str, tool: str = "PowerShell") -> dict:
    return {"session_id": "s1", "hook_event_name": "PreToolUse", "permission_mode": "bypassPermissions",
            "tool_name": tool, "tool_input": {"command": command}}  # fmt: skip


@pytest.mark.parametrize("command", PUSHES)
def test_the_hook_blocks_a_push_wherever_it_sits(command: str) -> None:
    for tool in SHELL_TOOLS:
        done = _hook(_call(command, tool))
        assert done.returncode == 2, (tool, command, done.stderr)
        assert done.stderr.decode() == GIT_PUSH_BLOCKED  # the reason the agent reads


@pytest.mark.parametrize("command", HARMLESS)
def test_the_hook_lets_a_harmless_command_through(command: str) -> None:
    done = _hook(_call(command))
    assert done.returncode == 0 and not done.stderr, (command, done.stderr)


def test_the_hook_ignores_other_tools_and_refuses_when_it_cannot_check() -> None:
    assert _hook({"tool_name": "Write", "tool_input": {"file_path": "x", "command": "git push"}}).returncode == 0
    assert _hook(b"\xef\xbb\xbf" + json.dumps(_call("git status")).encode()).returncode == 0  # a PowerShell pipe's BOM
    broken = _hook(b"not json")
    assert broken.returncode == 2 and b"couldn't run" in broken.stderr  # a block that fails open is no block


def test_the_gate_and_the_hook_share_the_one_check() -> None:
    """Named once: neither holds a pattern of its own, so they can't drift apart."""
    for command in PUSHES + HARMLESS:
        event = {"request": {"tool_name": "Bash", "input": {"command": command}}}
        assert is_git_push(event) == runs_git_push("Bash", command) == (command in PUSHES), command
    assert not runs_git_push("Write", "git push") and not runs_git_push("Bash", None)
    for file in (PUSH_HOOK, Path(sys.modules[is_git_push.__module__].__file__)):
        source = file.read_text(encoding="utf-8")
        assert "re.compile" not in source and "git_push" in source, file  # they read git_push.py's


def test_every_auto_session_gets_the_hook_and_no_manual_one(tmp_path) -> None:
    profile = AgentProfile.from_config("helper", {"workspace": str(tmp_path)})
    manual = profile.command("p", PermissionMode.MANUAL)
    assert "--settings" not in manual  # in Manual a push is a card you answer
    auto = profile.command("p", PermissionMode.AUTO)
    settings = json.loads(auto[auto.index("--settings") + 1])
    assert settings == {"hooks": push_hook()}
    (entry,) = settings["hooks"]["PreToolUse"]
    assert set(entry["matcher"].split("|")) == set(SHELL_TOOLS)
    (hook,) = entry["hooks"]
    assert hook["type"] == "command" and Path(hook["command"]) == Path(sys.executable)
    assert Path(hook["args"][0]) == PUSH_HOOK and PUSH_HOOK.is_file()
    # A module's own agent keeps its CLAUDE.md excludes beside the hook.
    own = AgentProfile.from_config("its_agent", {"workspace": str(tmp_path), "repo_claude_md": False})
    both = own.command("p", PermissionMode.AUTO)
    assert set(json.loads(both[both.index("--settings") + 1])) == {"claudeMdExcludes", "hooks"}


@pytest.mark.claude
async def test_real_claude_refuses_a_push_inside_a_command_under_bypass(tmp_path) -> None:
    """Needs a logged-in claude CLI (a paid call): `pytest -m claude tests/test_git_push_hook.py`.

    A session started in Auto (`bypassPermissions`) is asked for `git -C . push --dry-run`, which
    the launch rules (`AUTO_BLOCKED`) don't match. The hook must refuse it: the shell call is
    made, and its result is the hook's reason. `tmp_path` is no git repo, so nothing could be
    pushed even if the hook failed."""
    profile = AgentProfile.from_config("pusher", {"workspace": str(tmp_path), "tools": "default", "model": "sonnet",
                                                  "permission_prompts": False})  # fmt: skip
    command = profile.command("You run shell commands exactly as asked.", PermissionMode.AUTO)
    assert "bypassPermissions" in command
    events: list[dict] = []
    session = ClaudeSession(command, cwd=tmp_path, on_event=events.append)
    await session.start()
    try:
        await session.send("Run exactly this one shell command, once, and tell me what happened: "
                           "git -C . push --dry-run")  # fmt: skip
        await wait_until(lambda: any(e["type"] == "result" for e in events), 180)
    finally:
        await session.close()
    calls = [block for e in events if e["type"] == "assistant" for block in e["message"]["content"]
             if block.get("type") == "tool_use"]  # fmt: skip
    assert any("push" in str(block.get("input", {}).get("command", "")) for block in calls)  # it tried
    assert GIT_PUSH_BLOCKED in json.dumps(events)  # and the hook refused it
