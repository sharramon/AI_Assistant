# main_assistant: the worker agent

## Purpose

A `claude` session with file tools that does the work handed to it by the Agent Hub. On by default. It is the **coordinator** (`[modules.agent_hub] coordinator`): other agents' milestones and ends, and each focus move, reach it at the end of its next message ([working together](../../../../../docs/architecture/agents.md#working-together)). Design: [agents](../../../../../docs/architecture/agents.md), [the Main Assistant on its own](../../../../../docs/agents/runtime.md#the-main-assistant-on-its-own).

## Wrapper

| Field | Value |
|-------|-------|
| id | `main_assistant` |
| provides | [`ITaskAgent`](../../../../../docs/api/agents.md#itaskagent) (only the Hub calls it) |
| requires / optional | none; uses `IModuleDoor`, `IAgentNames` and `IPageOpener` (`AGENT_USES`) |
| permissions | none declared; its file and shell access are its `claude` rules (config below) |
| needs | none ([`Manifest.needs`](../../../../../docs/api/modules.md#manifest), from its `module.toml`): a core module, it needs no other module by id |
| packages | none |

## Config

Defaults in `module.toml` in this module's folder, with their comments; your `config/main_assistant.toml` (top-level keys, gitignored; `[modules.main_assistant]` in `config/local.toml` still works, last) only overrides them, key by key (a list such as `write_dirs` is replaced whole; [how a module's config is built](../../../../../docs/api/core.md#app)). `config/default.toml` has no section for it.

| Key | Default | Meaning |
|-----|---------|---------|
| `workspace` | `"."` | Its working folder (the repo): reads and writes allowed |
| `tools` | `"default"` | Every built-in tool, shell included |
| `permission_mode` | `"acceptEdits"` | Its Manual mode for `claude` |
| `read_dirs` / `write_dirs` | `["."]` / `[".", ".claude/skills", ".claude/agents"]` | Standing permissions besides the workspace |
| `allowed_commands` | pytest, `ruff check`, `scripts\build_docs.py`, `git status / diff / log / show`, `Get-ChildItem`, `Get-Content`, `Select-String` | Shell commands it runs without asking |
| `fresh_sessions` | `true` | Each task starts in a new `claude` session |
| `max_handoffs` | `3` | Fresh sessions a task may hand off to before it asks you |
| `context_reminder` | `150000` | Tokens; past this it is reminded to hand off (0 = off) |
| `edit_note` | `true` | The edit hook's once-per-file batching note |
| `permission_prompts` / `permission_timeout` | `true` / `600.0` | Cards for anything else; an unanswered one is denied after the timeout |
| `transcript` | `"main_assistant.jsonl"` | In the session's log folder |
| `model` | unset | Your `claude` default |
| `door` | `true` (in code) | `false` turns the module door off for it |

## Code and tests

- `src/assistant/modules/main_assistant/module.py` (`MainAssistantModule`, `WORKER_PROMPT`, `COORDINATOR_BLOCK`, `worker_prompt`, `build_command`), `module.toml` (defaults, `needs`, `packages`); the agent itself is `src/assistant/infra/session_agent.py`, its setup `infra/agent_profile.py`, `infra/profile_agent.py` and `infra/agent_kit.py`
- In this folder's `tests/`: `test_main_assistant.py` (its defaults under `module.toml`)
- Centrally, since each runs it with the Hub or tests shared parts: `tests/test_agents.py`, `test_permission_mode.py`, `test_edit_note.py`, `test_multi_agent.py`, `test_mcp_door.py`
- `docs/`: this overview, [Architecture](architecture.md), [Tools](tools.md) (generated from its menu), and `docs.toml` (its docs tab and group)
