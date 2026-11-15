# Rules only a prompt enforces

These rules hold only because a prompt says so: no code stops an agent that breaks one. Each row names the prompt that states the rule and what would enforce it in code. Back to [Agents](README.md). What the code does enforce (the gate, the cards, the modes, the `git push` block) is on [permissions](../architecture/permissions.md).

| Rule | Where the prompt says it | What could enforce it in code |
|---|---|---|
| Make a load call (`modules.reload`, `modules.add`) your last step, and claim nothing that needs the new code | `DOOR_PROMPT` (`infra/agent_profile.py`) | Nothing simple; the outcome only arrives with the next message |
| Module agents never reload, add or restart | `infra/developer_rules.md` | A per-caller deny list at the gate |
| Never `git commit` or `git push` unless the user asks (Manual) | `infra/developer_rules.md` | The push hook in every mode, extended to commit |
| The risky-step pause in Auto (`NEED: Risky:`) | `AUTO_ACCESS` (`infra/agent_profile.py`) | Hook patterns for deletes, history rewrites, installs |
| Ask before turning a module on | `BASICS_BLOCK` (`infra/agent_profile.py`) | `ask` on `modules.on` |
| Never edit the core or another module's folder | `infra/developer_rules.md` | Write rules, or a hook on the path |
| Never submit or send anything | The job agent's and cv's own prompts (`job_search/module.py`, `cv/worker.py`); the access card shows it as a fixed rule (`FIXED_RULES` in `core/permissions/rules.py`) | A hook on the browser tools' submit actions |
| Close your Chrome tabs | `BASICS_BLOCK` (`infra/agent_profile.py`) | Partly enforced already: one more turn asks for it at the task's end (`CLOSE_TABS` in `infra/session_agent.py`) |
| A question never goes in STATUS | `HELPER_BLOCK` (`infra/agent_profile.py`) | Nothing |
| `agents.launch` only when the user asked | `COORDINATOR_BLOCK` (`main_assistant/module.py`) | The card already asks in Manual |
| The Talker: ALLOW only after a clear yes | The Talker's tags text (`talker/prompt.py`) | Partly in code now: the answer counts only in a turn your message started, for a card open before it. "A clear yes" stays with the prompt |
| The Talker: FOCUS, CANCEL, RESET, RESTART only when asked | `talker/prompt.py` | The same turn check |
| The Talker: never open HTML in the browser; never claim done before the update | `talker/prompt.py` | Nothing |
| The Main Assistant: never open HTML with Start-Process | `WORKER_PROMPT` (`main_assistant/module.py`) | A hook pattern |

**Good to know:**
- A rule here can fail silently: the model may skip it, and nothing logs that it did.
- When one of these gets code behind it, move its row out of this table and describe the check on [permissions](../architecture/permissions.md).
