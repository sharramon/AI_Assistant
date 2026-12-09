"""What makes one `claude` task agent: its folders, access, command line and shared prompt block.

Every task agent (the Main Assistant today, the `task_agents` profiles next) differs only in
config, so the folder and access code lives here once. `AgentProfile.command` builds the
session's command for a permission mode; `prompt_block` is the part of every agent's prompt
that explains the two kinds of message (`STATUS:` for the coordinator, `NEED:` for you).

A module's own agent (`repo_claude_md = false`: cv's, the job agent) skips the repo's CLAUDE.md
(`claudeMdExcludes`, passed with `--settings`) and gets the short developer rules in its prompt
instead (`developer_rules.md`, beside this file), with its module's folder and docs named.
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from assistant.contracts import PermissionMode
from assistant.infra.agent_access import REPO_FOLDER
from assistant.infra.claude_session import claude_command, path_rule
from assistant.infra.git_push import SHELL_TOOLS
from assistant.infra.mcp_door import READ_ONLY as DOOR_READ_TOOLS

# TEMPORARY (2026-12-09): every worker starts on Opus 5.5 until further notice. A config `model`
# line still wins. Undo: set to None (back to the Claude Code default). Use the full id: the alias
# "opus" resolved to Fable on this machine. Note: docs/next-steps/workers-on-opus.md
DEFAULT_WORKER_MODEL: str | None = "claude-opus-5-5"

# How code gets into the running app: the one road, for every agent with the door
# (docs/next-steps/control-by-tool-call.md). The Main Assistant's own prompt points here.
DOOR_PROMPT = """

The app's modules: your `modules` tools reach every module's menu through the app's core. \
Call `list_modules` (one line each), then `show_menu` for the module you need, then \
`use_item` with an item's name and inputs (for example `modules.docs` with a module's id). \
Module control (on, off, reload, add) is the `core` menu. The SHOW line still works as before.

Loading code into the running app is a menu call too, never a line in your reply: \
`modules.reload` with a `module_id` swaps that module's code, `modules.add` with a `package` \
loads a new module. Call it only after the module's tests pass. The call answers at once that \
the user was asked on a card: nothing is loaded yet, and the old code is still running. The \
outcome (allowed and done, allowed but failed with the old code kept, or denied) reaches you \
later as a `[permissions]` note at the end of a message, never inside the turn you called it \
in. So make the call your last step: don't run, test or claim anything that needs the new code \
before that note, don't call again, and say in your summary that the load waits on the user's \
card and what to check once it's in. A module that is busy (replying, or holding a task) makes \
the reload wait for it, a few minutes at most, and then fail; `now: true` cuts in, only when \
the user asked for that. You can't reload the module that runs you while you work: it is busy \
for as long as your task runs (so is the Agent Hub, while any task is open), so that reload \
happens only once your task has ended, and `now` on your own module would cut your session and \
lose the task: never pass it."""

# The Claude in Chrome tools' names, and the two that list and close the session's own tabs:
# allowed with no card for an agent with Chrome (docs/next-steps/chrome-tabs-close.md).
CHROME_TOOLS = "mcp__claude-in-chrome__"
CHROME_CLOSE_TAB = CHROME_TOOLS + "tabs_close_mcp"
CHROME_TAB_TOOLS = (CHROME_TOOLS + "tabs_context_mcp", CHROME_CLOSE_TAB)

# For an agent with an access list (a task-agent module's), when it has the door.
REQUEST_PROMPT = """
- More access: if a task needs a folder, a shell command, a Python or Chrome you don't have, \
ask with `permissions.request` on the `core` menu (`use_item`), with a short reason. The user \
answers on a card; the answer reaches you as a note, and what they allow applies from your \
next session (your next task or handoff). Don't ask to be restarted."""

# What every agent is told, whatever its job (once here, not in each module's prompt).
BASICS_BLOCK = """

- Your access is listed at the end of this prompt.
- Before each major step, write one short line saying what you're about to do.
- Chrome tabs belong to your session: a new one (a new task) can't see or reach them. A \
handoff keeps your session (its context is compacted) when you use Chrome, but if that fails \
you start fresh. So before a `HANDOFF:`, write each open tab's URL and state (filled or not, \
saved on the site or not) into the note, and save or finish unsaved form work first. In a \
fresh session, reopen the note's URLs in your own tab group; don't look for the old tabs.
- Close a Chrome tab (`tabs_close_mcp`) as soon as you're done with its page. Keep it while you \
still need it, while a question to the user is about it, and across a handoff. Before your \
final reply, close each tab of yours you don't need any more (`tabs_context_mcp` lists them), \
except one the user should act on (a filled form for them to submit): name that one in the reply.
- If a call answers that a module isn't on, tell the user which module and ask whether to turn \
it on (a NEED line). Never turn it on without their yes; on yes, turn it on yourself \
(`modules.on` with its id) and carry on.
- When you're finished, end with a short summary of what you did."""

# The two kinds of message (multi-agent, section 8), for a helper agent.
HELPER_BLOCK = """

Other agents work alongside you; the Main Assistant coordinates. You have two kinds of \
message, and they never mix:
- Status for the Main Assistant: when you reach a big milestone (a step finished, a result \
ready, a blocker), write a line on its own: `STATUS: <one short line>`. One line, no detail; \
the work itself stays in your own view. Not for routine progress.
- Questions for the user: end your turn with a last line `NEED: <question>`, or use a tool \
that asks for permission. A NEED ends your task. The user may answer or move on; if they \
move on, the question is gone. Make it make sense on its own, and don't re-ask it unless a new \
task truly needs it. Your next task carries the conversation as context: if it answers your \
question, carry on from there. A message that arrives while you work is extra context to take \
in, not a restart.
Never put a question in a STATUS line, and never a status in NEED."""

# The coordinator's half names other modules' menus, so it lives with the coordinator's module
# (`main_assistant.COORDINATOR_BLOCK`), passed in as its `role_block` (principle 21).

MANUAL_ACCESS = """\
- If a task needs more than this, just use the tool: the user is asked to allow or deny \
that one use. If it's denied, don't try another way around it; say what was denied and \
continue without it, or end with NEED.
- Anything else, including other shell commands: the user is asked each time."""

AUTO_ACCESS = """\
- Auto mode: you have full permissions for every tool, and nothing asks the user, \
except `git push`, which is blocked.

Before a very risky step, stop and ask first: end your turn with \
`NEED: Risky: <what you want to do and why>`. Continue once the user answers. Very risky means:
- deleting data or files beyond what the task needs
- rewriting git history (`reset --hard`, `rebase`, force anything, deleting branches)
- changing secrets, credentials, or settings (the app's config folder: `config/`, or the one \
`ASSISTANT_CONFIG_DIR` names; `.env`, `.claude/settings*`, system or account settings)
- installing, upgrading, or removing packages or programs
- spending money, or calling a paid service
- sending anything outside this machine (email, posts, uploads)
- anything else that's hard to undo

If you're unsure whether a step counts, ask. `git push` is blocked: if the task needs \
one, say so in your summary and the user pushes."""

# Auto's one hard block, held twice. These launch rules refuse a command that starts with
# `git push` (even under bypassPermissions, with no prompt: checked against the real claude,
# 2026-11-02; both shells, claude may offer either). They match only the start of a command, so
# the PreToolUse hook (`push_hook`) refuses a push anywhere in one (`git -C x push`, `cd x; git push`).
AUTO_BLOCKED = tuple(f"{tool}(git push{args})" for tool in SHELL_TOOLS for args in ("", " *"))
AUTO_CLAUDE_MODE = "bypassPermissions"
PUSH_HOOK = REPO_FOLDER / "scripts" / "hooks" / "block_git_push.py"
# The claude modes a session may start in from config: every session starts in Manual, so a
# config can't skip the prompts (agent-permissions, decision 8). Anything else falls back.
MANUAL_CLAUDE_MODES = ("default", "acceptEdits", "plan")
MANUAL_FALLBACK = "acceptEdits"

# The short developer rules a module's own agent gets instead of the repo's CLAUDE.md.
DEVELOPER_RULES = Path(__file__).with_name("developer_rules.md")

log = logging.getLogger(__name__)


def repo_claude_md_files(repo: Path = REPO_FOLDER) -> list[str]:
    """The repo's own CLAUDE.md files (absolute, forward slashes, the form checked live with claude
    2.1.325 on 2026-11-13), for `claudeMdExcludes`. A workspace's own CLAUDE.md (the job project's)
    is not among them, so it still loads."""
    return [(repo / name).as_posix() for name in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md")]


def developer_rules(module_folder: str | None) -> str:
    """The short developer rules (`developer_rules.md`) for a module's own agent, with its module's
    folder, its docs page, the reusable parts index and the repo's Python filled in."""
    folder = Path(module_folder) if module_folder else None
    return DEVELOPER_RULES.read_text(encoding="utf-8").format(
        module_folder=folder or "(none)",
        module_docs=folder / "docs" / "README.md" if folder else "(none)",
        reusable=REPO_FOLDER / "docs" / "api" / "reusable.md",
        python=REPO_FOLDER / ".venv" / "Scripts" / "python" if os.name == "nt" else REPO_FOLDER / ".venv" / "bin" / "python",
    )


def manual_claude_mode(value: Any) -> str:
    """The claude mode a session starts in from config's `permission_mode`: one of
    `MANUAL_CLAUDE_MODES`, else `acceptEdits` (with a warning), so no list starts it in Auto."""
    if value is None or value in MANUAL_CLAUDE_MODES:
        return value or MANUAL_FALLBACK
    log.warning("permission_mode %r isn't a Manual mode; the session starts in %s", value, MANUAL_FALLBACK)
    return MANUAL_FALLBACK


@dataclass(frozen=True)
class AgentProfile:
    """One task agent's settings: from its config section (`from_config`).

    `role_block`: its half of the shared prompt block, after the basics: a helper's
    (`HELPER_BLOCK`, the default), or the coordinator's, which its module passes in.
    """

    agent_id: str
    workspace: Path
    read_dirs: tuple[str, ...] = ()
    write_dirs: tuple[str, ...] = ()
    allowed_commands: tuple[str, ...] = ()
    tools: str = "Read,Write,Edit,Glob,Grep"
    model: str | None = None
    claude_mode: str = "acceptEdits"  # the claude permission mode in Manual
    permission_prompts: bool = True
    program: tuple[str, ...] = ("claude",)
    role_block: str = HELPER_BLOCK
    chrome: bool = False  # the Claude in Chrome tools (`--chrome`)
    python: str | None = None  # a Python it may run, with any arguments
    requests: bool = False  # it holds an access list and may ask for more (`permissions.request`)
    repo_claude_md: bool = True  # false: a module's own agent, which skips the repo's CLAUDE.md
    module_folder: str | None = None  # its module's own folder, named in its developer rules

    @classmethod
    def from_config(cls, agent_id: str, config: dict[str, Any], role_block: str = HELPER_BLOCK) -> AgentProfile:
        """From a config section: `workspace`, `read_dirs`, `write_dirs`, `allowed_commands`,
        `python`, `tools`, `model` (none: `DEFAULT_WORKER_MODEL`), `permission_mode` (a Manual claude mode only:
        `manual_claude_mode`), `permission_prompts`, `program`, `chrome`, `permission_requests`
        (its prompt says how to ask for more access), `repo_claude_md` (true or false; false: skip
        the repo's CLAUDE.md for the developer rules) and `module_folder`. A task-agent module
        passes the granted config (`agent_access.granted_config`). ValueError if `repo_claude_md`
        isn't true or false."""
        repo_claude_md = config.get("repo_claude_md", True)
        if not isinstance(repo_claude_md, bool):
            raise ValueError(f"{agent_id}: repo_claude_md must be true or false, not {repo_claude_md!r}")
        return cls(
            agent_id=agent_id,
            workspace=Path(config.get("workspace", "workspace")).resolve(),
            read_dirs=tuple(config.get("read_dirs", ())),
            write_dirs=tuple(config.get("write_dirs", ())),
            allowed_commands=tuple(config.get("allowed_commands", ())),
            python=str(config.get("python") or "").strip() or None,
            tools=config.get("tools", "Read,Write,Edit,Glob,Grep"),
            model=config.get("model") or DEFAULT_WORKER_MODEL,
            claude_mode=manual_claude_mode(config.get("permission_mode")),
            permission_prompts=config.get("permission_prompts", True),
            program=tuple(config.get("program", ("claude",))),
            role_block=role_block,
            chrome=bool(config.get("chrome", False)),
            requests=bool(config.get("permission_requests", False)),
            repo_claude_md=repo_claude_md,
            module_folder=str(config.get("module_folder") or "") or None,
        )

    def write_folders(self) -> tuple[str, ...]:
        """Every folder it may write, resolved: its workspace and its `write_dirs`
        (`AgentInfo.write_folders`, for the Hub's folder-clash check)."""
        return (str(self.workspace), *(str(Path(d).resolve()) for d in self.write_dirs))

    def command(self, prompt: str, mode: PermissionMode, door: dict | None = None, snips: str | None = None) -> list[str]:
        """The session's command line and prompt for `mode`: `prompt`, the shared block, the
        access section, and the door's note when `door` (an `IModuleDoor.mcp_config`) is given.
        `snips`: the launch's snips folder (`ctx.logs.folder()/snips`), read with no card and
        not on any access list, since it holds only what the user snipped or pasted.

        Both modes keep the standing rules and the permission prompts, so a switch to Manual
        mid-task (a live `set_permission_mode`) asks through the cards again. Auto adds
        `bypassPermissions`, the `git push` block (the launch rules `AUTO_BLOCKED`, and the
        PreToolUse hook `push_hook` in `--settings`, which sees a push anywhere in a command),
        and the risky-step rule in the prompt.
        With the door, its two read-only tools are allowed; `use_item` asks with a card in
        Manual, like any tool outside the rules.

        Without `repo_claude_md` (a module's own agent), `--settings` excludes the repo's CLAUDE.md
        files (`claudeMdExcludes`) and the prompt ends with the developer rules instead.
        """
        allowed = [path_rule("Read", d) for d in self.read_dirs] + [path_rule("Edit", d) for d in self.write_dirs]
        if snips:
            allowed.append(path_rule("Read", snips))
        allowed += [rule for c in self.allowed_commands for rule in command_rules(c)]
        if self.python:
            allowed += command_rules(self.python)
        if door:
            allowed += list(DOOR_READ_TOOLS)
        if self.chrome:
            allowed += list(CHROME_TAB_TOOLS)  # listing and closing its own tabs asks no card
        auto = mode is PermissionMode.AUTO
        settings: dict[str, Any] = {} if self.repo_claude_md else {"claudeMdExcludes": repo_claude_md_files()}
        if auto:
            settings["hooks"] = push_hook()
        return claude_command(
            model=self.model,
            tools=self.tools,
            permission_mode=AUTO_CLAUDE_MODE if auto else self.claude_mode,
            allowed=allowed,
            disallowed=AUTO_BLOCKED if auto else (),
            permission_prompts=self.permission_prompts,
            system_prompt=prompt + prompt_block(self.role_block) + self.access(mode, snips)
            + (REQUEST_PROMPT if self.requests and door else "") + (DOOR_PROMPT if door else "")
            + ("" if self.repo_claude_md else developer_rules(self.module_folder)),
            program=list(self.program),
            mcp_config=door or None,
            chrome=self.chrome,
            settings=settings or None,
        )

    def access(self, mode: PermissionMode, snips: str | None = None) -> str:
        """The access section of the prompt, so the agent knows its permissions without probing."""
        lines = [f"\n\nYour access:\n- Read and write: {self.workspace} (your working folder)"]
        lines += [f"- Read: {Path(d).resolve()}" for d in self.read_dirs]
        if snips:
            lines.append(f"- Read: {snips} (the user's snips and pasted images)")
        lines += [f"- Write: {Path(d).resolve()}" for d in self.write_dirs]
        if self.allowed_commands:
            lines.append("- These shell commands, with any arguments, written exactly so and run one per call: "
                         + "; ".join(f"`{c}`" for c in self.allowed_commands))  # fmt: skip
        if self.python:
            lines.append(f"- Python: `{self.python}`, with any arguments, written exactly so and run one per call")
        if self.chrome:
            lines.append("- Chrome: the Claude in Chrome tools")
        lines.append(AUTO_ACCESS if mode is PermissionMode.AUTO else MANUAL_ACCESS)
        return "\n".join(lines)


def prompt_block(role_block: str = HELPER_BLOCK) -> str:
    """The shared part of every agent's prompt: the basics every agent is told, then its role's
    half (`HELPER_BLOCK`, or the coordinator's from its module)."""
    return BASICS_BLOCK + role_block


def command_rules(command: str) -> list[str]:
    """Permission rules allowing a shell command with any arguments, e.g.
    `PowerShell(ruff check)` and `PowerShell(ruff check *)`."""
    tool = "PowerShell" if os.name == "nt" else "Bash"
    return [f"{tool}({command})", f"{tool}({command} *)"]


def push_hook() -> dict[str, Any]:
    """The Claude Code `hooks` setting for an Auto session: before every shell call, run
    `PUSH_HOOK` (scripts/hooks/block_git_push.py) with this app's Python; it refuses a command
    with `git push` anywhere in it. The same hook form as the edit tracker's in
    `.claude/settings.json`, but passed with `--settings`, so only the app's agents get it."""
    hook = {"type": "command", "command": Path(sys.executable).as_posix(), "args": [PUSH_HOOK.as_posix()],
            "timeout": 10}  # fmt: skip
    return {"PreToolUse": [{"matcher": "|".join(SHELL_TOOLS), "hooks": [hook]}]}


def hook_env(agent_id: str, task_file: Path, edit_note: bool) -> dict[str, str]:
    """What an agent's process tells the edit hook (scripts/hooks/edit_tracker.py): that
    it's this app's agent, where its current task id is, and whether the note is on."""
    return {
        "ASSISTANT_AGENT": agent_id,
        "ASSISTANT_TASK_FILE": str(task_file),
        "ASSISTANT_EDIT_NOTE": "1" if edit_note else "0",
    }
