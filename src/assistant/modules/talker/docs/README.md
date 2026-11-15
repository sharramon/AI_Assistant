# talker: the agents' Talkers, one per agent tab

## Purpose

Fast `claude` sessions that talk with you and hand work to the Agent Hub, **one per agent tab**: each tab is a pair, its Talker and its agent (its partner), with its own chat. Tags in its replies become Hub menu calls, page opens, card answers and resets. On by default. Design: [agents](../../../../../docs/architecture/agents.md), [the Talker on its own](../../../../../docs/agents/runtime.md#the-talker-on-its-own).

## Wrapper

| Field | Value |
|-------|-------|
| id | `talker` |
| provides / requires / optional | provides and requires nothing; optional `IModuleDoor` (the module door, from the core); uses `IAgentNames` (the core's Callers, for `talker.reset`) and `IPageOpener` |
| menu | `talker.reset(session)`, only for you ([Tools](tools.md)) |
| permissions | none declared |
| needs | none ([`Manifest.needs`](../../../../../docs/api/modules.md#manifest), from its `module.toml`): a core module, it needs no other module by id |
| packages | none |

## Config

Defaults in `module.toml` in this module's folder, with their comments; your `config/talker.toml` (top-level keys, gitignored; `[modules.talker]` in `config/local.toml` still works, last) only overrides them, key by key ([how a module's config is built](../../../../../docs/api/core.md#app)). `config/default.toml` has no section for it.

| Key | Default | Meaning |
|-----|---------|---------|
| `model` | `"sonnet"` | Every tab's model |
| `turn_timeout` | `120.0` | Seconds before a Talker turn is interrupted |
| `context_exchanges` | `6` | Recent exchanges kept per tab and passed with a task |
| `context_warning` | `150000` | Tokens; it tells you once when its own or its partner's context passes this (0 = off) |
| `transcript` | `"talker.jsonl"` | The main tab's name; a helper's gets `-<agent>` |
| `restart_note` | `".claude/state/reset-instructions.md"` | Reset instructions kept across a restart, used once; unset: restarts carry no note |
| `restart_timeout` | `120.0` | Seconds to wait for the worker's reset instructions before restarting anyway |
| `door` | `true` (in code) | `false` turns the module door off for it |
| `worker` | `"main_assistant"` (in code) | The main tab's partner, the coordinator |
| `cwd`, `program` | unset, `["claude"]` (in code) | Its working directory (it has no tools) and the program it runs |

## Code and tests

- `src/assistant/modules/talker/module.py` (`TalkerModule`, the router), `session.py` (`TalkerSession`, `Item`, `split_tags`, `access_card_text`), `prompt.py` (`talker_prompt`), `restart.py` (`RestartFlow`: the restart after your Allow on its confirm card, sent as the `ShutdownRequested` command), `module.toml` (defaults, `needs`, `packages`)
- In this folder's `tests/` (on the [test kit](../../../../../docs/api/testkit.md)): `test_talker.py` (tags, the session theme, the context warnings, a reset, spoken input, its defaults under `module.toml`), `test_talker_snips.py` (snips, a pasted image, the viewer's open tabs), `test_talker_parts.py`, `test_talker_prompt.py`
- Centrally, with the Hub and a worker or temp_ui: `tests/test_agents.py`, `test_agent_tags.py`, `test_restart.py`, `test_talker_agents.py`, `test_mcp_door.py`, `test_permission_mode.py`, `test_usage.py` (its `[Usage]` line)
- `docs/`: this overview, [Architecture](architecture.md), [Tools](tools.md) (generated from its menu), and `docs.toml` (its docs tab and group)
