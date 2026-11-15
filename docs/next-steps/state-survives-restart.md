# The Agent Hub's state survives a restart

> **Status: built (waiting on you) (2026-11-14): tests pass; an app restart and the hand checks are left.** Cycle 3 of six ([the order](closing-open-work.md#the-six-cycles)).

**Asked:** "Persistence is still a one-line open decision, and task state is lost on restart." Fix suggested and accepted: write the snapshot modules already produce for a reload to disk, behind one small core store port, starting with the Hub's task board and waiting messages.

**Why:** today a restart or a crash forgets every task. Nobody is told that a task was open, a message that was waiting for an agent is gone, and `hub.status` answers as if nothing had happened. A reload already keeps the Hub's focus, waiting messages and open questions (`export_state`, `ctx.handover`); a restart keeps nothing.

## What the code has today (checked 2026-11-14)

- `AgentHubModule.export_state()` returns `{"focus", "waiting", "questions"}`, all plain data (`Focus.stored`, `Delivery.export()`, `TaskBoard.export_questions()`). `init` takes it back from `ctx.handover`.
- `TaskRecord.export()` exists; finished records are kept in memory only (`KEEP_FINISHED = 20`).
- Three places write a file whole through a temp file, each with its own copy of the code: `core/generated.py` (`_write_atomic`), `core/permissions/store.py` (`GrantStore._save`) and `cv/mcp.py`.
- A module's ports are fields of `ModuleContext`, each bound to its id by the core: `ctx.permissions` (`PermissionsPort`), `ctx.logs` (`SessionLogs`).
- The agents' `claude` sessions end with the app. Keeping them alive across a restart is a separate proposal (restarts that keep the agents running), still waiting on your choice of design.

## Approach

**1. One reusable part: `write_atomic(path, text)`** in `assistant.infra`, used by the three places above and by the store (principle 13).

**2. An eighth port: the store.** `ctx.store`, a `ModuleStore` (contract in `assistant.contracts`, beside `ModuleLogs`):

```python
state = ctx.store.load()      # the dict this module saved last, or None
ctx.store.save(state)         # plain JSON values only; written whole, atomically
ctx.store.clear()
```

- The core's side is `core/store.py`: one file per module, `<state_dir>/<module_id>.json`, holding `{"version": 1, "module": id, "saved": time, "state": {...}}`. A module reaches only its own file; the core fills in the id, as it does for permissions.
- `core.state_dir`, default `data/state` (gitignored). An unreadable or newer-version file is logged, moved aside as `<id>.json.bad`, and read as nothing.
- No database. A JSON file per module is enough for one user and a few kilobytes; SQLite can replace the inside of `core/store.py` later without a module noticing.

**3. The Hub is the first user.**
- It saves after every change to the focus, the waiting messages, the open questions and the task records (open ones and the last 20 finished).
- On a normal start (no `ctx.handover`), it loads the file:
  - the focus and the finished records come back, so `hub.status` still answers;
  - a waiting message is kept and delivered when its agent is running again;
  - every task that was open is ended as **failed, "the app stopped while this was open"**, and that is published like any task end, so the Talker tells you and a parent agent hears it. A question that was waiting on you is listed in that line.
- A reload still uses the handover; the file is only for a start.

```mermaid
flowchart LR
    H["Agent Hub<br/>TaskBoard · Focus · Delivery"] -- "ctx.store.save(state)" --> P["StorePort<br/>(bound to agent_hub)"]
    P --> S["StateStore<br/>core/store.py"]
    S -- "write_atomic" --> F[("data/state/agent_hub.json")]
    F -- "at start: load()" --> H
    H -- "open tasks → failed:<br/>the app stopped" --> B["TaskUpdated on the bus"]
```

**4. Not in this cycle:** resuming a task after a restart (that is the kept-agents proposal), the Talker's tab histories (a second user, once this is tried), and cv's resume guard (it forgets on purpose).

**Touches:** `contracts/module.py` (`ModuleStore`, `ModuleContext.store`), `core/store.py` (new), `core/app.py` and `core/context.py` (the port), `infra` (`write_atomic`), `core/generated.py`, `core/permissions/store.py`, `cv/mcp.py` (use it), `agent_hub/module.py`, `tasks.py`, `delivery.py`, `config/default.toml`, `.gitignore`, the testkit's context, tests, and the docs: `core.md` (eight ports, the diagram), `api/modules.md`, `api/core.md`, `api/infra.md`, `reusable.md`, the Hub's page, `decisions.md` (persistence decided). **Needs an app restart** (core and contracts).

**Hand checks:**
- Start a task, close the app's window mid-task, start the app again: the Talker says the task was open when the app stopped.
- Send an agent a message while it is busy, restart before it is delivered: it arrives after the restart.
- After a restart, ask "what ran earlier?": the finished tasks from before are listed.

## Open questions

1. **A JSON file per module, behind the port?** Recommended: yes. It settles the open decision "persistence technology" for small state; SQLite stays possible behind the same port.
2. **Open tasks at a restart end as failed, with a clear line?** Recommended: yes. The other choice, keeping them "open" with no session behind them, would show tasks that can never move.
3. **Is the state folder protected from agents' writes?** Recommended: treat `data/state` like the core zone (an agent's write asks), not like the protected zone. It holds messages and task text, not permissions.

## As built (2026-11-14)

Built as written, all three open questions as recommended. What differs from the plan, or that the plan left open:

- **`write_atomic` lives in a new file, `infra/files.py`.** Its temp file is `<name>.tmp`; cv's token file used `.part` before.
- **Without a state folder the store keeps the state in memory** (`core.state_dir` empty or missing: tests, a bare context). So a Hub turned off and on inside one run loads it the same way as after a restart, and nothing is written.
- **A file is also set aside as `.bad` when it names another module or has no version**, not only when it is unreadable or newer.
- **The saved state is `{"focus", "waiting", "tasks"}`:** every task record the board keeps, so the open questions are in `tasks` and there is no separate `questions` key (the reload's handover keeps its own three keys). A record's activity lines are not saved.
- **The open tasks are ended in the Hub's `start`, not its `init`,** so every module has subscribed by then. They end the way an agent's own `failed` report does: an end out of focus waits behind its tab's `!`. The line with a question reads "the app stopped while this was open; it was waiting on: <question>".
- **A parent's agent is told as a new task,** because its own task was open too and has just ended. The coordinator as parent gets its feed line only, as for any child's end.
- **An answer that was waiting for a question's task arrives as a new task** after a restart, since that task has ended (the delivery's existing rule for an ended task).
- **A saved state the Hub can't take back** (a wrong shape) is logged and the Hub starts empty.
- **`.gitignore` and the permissions rules needed no change:** `data/` was ignored already, and `data/state` is in no protected path, so an agent's write there asks.
- **`RemoveModule` with purge does not delete a module's state file.** Not asked for; say if it should.
- **The docs pages are not updated here** (`core.md`, the API pages, `reusable.md`, the Hub's page, `decisions.md`): they were being rewritten at the same time, so the changes were handed over as a list.
