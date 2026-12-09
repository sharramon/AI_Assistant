# Workers start on Opus 5.5 until further notice (temporary)

> **Status: built (waiting on you) (2026-12-09).** The user's check of 2026-12-09: the note is right as written, and a config `model` line may still override the constant. The hand-check cap that blocked it was removed for good the same day. Waits on an app restart (2026-12-09), then the hand checks below.

**Asked:** "Every worker hard-coded to start on Opus 5.5 (`claude-opus-5-5`) until further notice, not just set through a config line that can fall back to the Claude Code default." Talkers stay on Sonnet, the web-fetch helpers stay on Haiku.

**Why:** in the launch of 2026-12-08 22:36, about 95% of the tokens (34M of 36M) ran on Fable 5.2 (`claude-fable-5-2`), and the plan's 5-hour meter went from 0% to 23% in nine minutes. No worker sets a model, so each one starts on whatever the Claude Code default resolves to on this machine.

## Why it was Fable

| Agent | Where its model comes from today | Ran on (launch logs) |
|---|---|---|
| Main Assistant | Nothing set. `main_assistant/module.toml` line 42 is a comment: `# model = "opus"   # default: your claude default` | `claude-fable-5-2` |
| job_search_agent | Nothing set (`job_search/module.toml`, no `config/job_search.toml` line) | `claude-fable-5-2` |
| cv_agent | Nothing set (`cv/module.toml`) | `claude-fable-5-2` |
| task_agents helper kinds | Nothing set (none ran this launch) | would be the same default |
| Talkers (all three) | `model = "sonnet"` in `talker/module.toml`, and `"sonnet"` as the fallback in `talker/session.py` line 295 | `claude-sonnet-5-5` |
| web-fetch sub-agents | Claude Code's own choice | `claude-haiku-5-5` |
| `debugger` sub-agent | `model: sonnet` in `.claude/agents/debugger.md` | did not run |

With no model set, `AgentProfile.from_config` passes none (`model=config.get("model")`, `src/assistant/infra/agent_profile.py` line 218), `claude_command` then adds no `--model` (`src/assistant/infra/claude_session.py` line 73), and Claude Code picks its default. `~/.claude/settings.json` says `"model": "opus"`, yet every worker session's first line names `claude-fable-5-2`. So on this machine the alias `opus` resolved to Fable. Why it does is not something the logs show. The fix therefore uses the full model id, never the alias.

## The change

**Touches:** `src/assistant/infra/agent_profile.py` (one constant, one line), its test, `main_assistant/module.toml` (the comment), `docs/api/infra.md`, `docs/architecture/agents-code.md`, `docs/api/reusable.md` if the constant is listed there.

| Place | Old | New |
|---|---|---|
| `src/assistant/infra/agent_profile.py`, new constant near the top | none | `DEFAULT_WORKER_MODEL: str \| None = "claude-opus-5-5"`, with a comment: `TEMPORARY (2026-12-09): every worker starts on Opus 5.5 until further notice. Undo: set to None (back to the Claude Code default). Note: docs/next-steps/workers-on-opus.md` |
| `agent_profile.py` line 218, in `from_config` | `model=config.get("model"),` | `model=config.get("model") or DEFAULT_WORKER_MODEL,` |
| `main_assistant/module.toml` line 42 (comment only) | `# model = "opus"          # default: your claude default` | `# model = "claude-opus-5-5"   # default: DEFAULT_WORKER_MODEL in infra/agent_profile.py (use the full id; the alias "opus" resolved to Fable)` |
| Test for `from_config` | none for the model | one test: no `model` in the config gives `claude-opus-5-5`; a config `model` still wins |

- **One place.** Every worker builds its command through `AgentProfile.from_config`: the Main Assistant (`main_assistant/module.py` line 164) and every other worker and helper kind (`infra/profile_agent.py` line 104: job_search_agent, cv_agent, task_agents). So the one constant covers them all, and a new worker gets it without doing anything.
- **Talkers are untouched.** They don't use `AgentProfile`; they call `claude_command` directly with `"sonnet"`.
- **Sub-agents.** A worker's own sub-agents (the Agent tool) take the worker's model unless pinned, so they move to Opus with it. web-fetch stays on Haiku and `debugger` on Sonnet; nothing else is pinned or needs to be.
- **No config file changes.** `config/` is left alone.

**Undo:** set `DEFAULT_WORKER_MODEL = None` and restart. One line.

**Reload or restart:** an **app restart**. `agent_profile.py` is in `assistant.infra`, which a module reload doesn't swap. After the restart, each worker's next task starts on Opus. A task already running keeps its model until it ends.


**Hand checks:**

- [ ] After the restart, start one task on each of the Main Assistant, job_search_agent and cv_agent; the first line of each one's log in the launch folder (`"subtype": "init"`) names `claude-opus-5-5`.
- [ ] The Talkers' logs still name `claude-sonnet-5-5`.
- [ ] After ten minutes of normal work, the 5-hour meter has risen more slowly than on 2026-12-09 (0% to 23% in nine minutes).

**Open questions:**

1. **May a config `model` line still override the constant?** *Answered 2026-12-09: yes.* No config sets one today, so nothing falls back to Fable, and it keeps a way to try one agent on another model. If you want it strict, `from_config` ignores the config line while the constant is set.
2. **Does Opus 5.5 lower the meter enough?** Unknown until tried: the logs show the meter, not how the plan weighs each model. The larger saving is still the context resent on every call (see the usage report of 2026-12-09), which this change doesn't touch.
