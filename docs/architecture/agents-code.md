# Agents: code layout

How the agent code is laid out: which classes live in which package, and which method calls which. Back to [Agents](agents.md); the ideas behind it are in [Big agents and their modules](agents.md#big-agents-and-their-modules). How the core passes a call along (door, router, gate, bus) is in [core](core.md).

Five topics run through it: **focus and switching**, **agents reporting to the Main Assistant**, **the module door**, **a turn there and back**, and **the permission gate's two roads**. Each has a picture below.

## The layers

Four packages, and every link points up, toward the core and the contracts:

| Package | Holds | Imports |
|---------|-------|---------|
| `contracts` | Interfaces and plain message types: `ITaskAgent`, `IAgentNames`, `IModuleDoor`, `Menu`, `ReportTask`, `TaskUpdated`, `SetFocus`, `FocusChanged`, `FocusSuggested`, `InvokeTool`, `AgentNotice`, `ResetRequested` | nothing of ours |
| `core` | The ports every module plugs into; knows no agent logic. `ScopedContext` (stamps every command's `sent_by`), `CommandRouter`, `EventBus`, `Container`, `CoreMenu` (`core/directory.py`), `CoreDoor` / `ModuleDoor` (`core/door.py`), `Callers` (`core/callers.py`, the agent names and modes), `MenuTable`, `MenuTools` and `dispatch_tool` (`core/tools.py`, the one gate), the permissions handler, `StorePort` (`core/store.py`, each module's `ctx.store`) | contracts, infra |
| `infra` | Shared helpers: `ClaudeSession` and `claude_command`, `SessionTaskAgent`, `ProfileAgent`, `AgentProfile`, `AgentKit`, `MilestoneFeed`, `agent_tags` (`find_tags`, `last_line`, `status_lines`, `LastLineTags`), `PermissionGate`, `HandoffKeeper`, `ContextWatch`, `UsageMeter`, `show_page`, `DoorServer` and the stdio relay (`mcp_door.py`), `git_push` (the one check for a push) | contracts only |
| `modules` | `agent_hub`, `talker`, `main_assistant`, `task_agents`, `temp_ui` (core modules), `cv`, `job_search` (add-ons) | contracts and infra, never another module |

- **No line joins two modules.** Each module reaches the others through the core: a command, an event, a tool call or a contract. `tests/test_boundaries.py` checks the imports.
- **Coordination in the Hub, the checks in the core.** Focus, tasks and reports go through `AgentHubModule` and a few contract types. The door, the agent names and the modes are the core's. The core carries the caller (`ScopedContext.send` stamps `sent_by` and sets `InvokeTool.caller` to the sender; the door sets the caller its token proved; `dispatch_tool` and `MenuTools.invoke_as` pass it on) and checks it at one gate. Why: the checks then work with the Hub off, and a Hub reload can't drop them ([decisions](decisions.md)).
- **Every big agent is a `ProfileAgent`** (`infra/profile_agent.py`): its `AgentProfile`, its `ClaudeSession` and the `SessionTaskAgent` on it, plus the door under its own name (`ProfileAgent.door`, read at each session start). `main_assistant` has one, `job_search` and `cv` each bundle one (`job_search_agent`, `cv_agent`), and `task_agents` builds one per helper. Every agent module builds its agents through `AgentKit` and declares `AGENT_USES` / `AGENT_SENDS` / `AGENT_PUBLISHES` / `AGENT_LISTENS` in its manifest.
- **When the `claude` process starts.** `ProfileAgent.start` claims the id and makes the workspace. Only the Main Assistant passes `start_session=True`, so its process starts with the module. Every other agent's process starts on its first task (`SessionTaskAgent.assign` → `_fresh_session`).
- **Which CLAUDE.md a session loads is set in `AgentProfile.command`.** With `repo_claude_md = false` (a module's own agent: cv's, the job agent) it passes `--settings {"claudeMdExcludes": [the repo's CLAUDE.md files]}` (`repo_claude_md_files`; `claude_command` turns `settings` into `--settings <json>`) and appends the short developer rules (`infra/developer_rules.md`, through `developer_rules(module_folder)`) to the prompt, with its module's folder and docs page named. Otherwise no `--settings` is passed, and the session loads whatever CLAUDE.md Claude Code finds from its working folder ([which CLAUDE.md each agent loads](agents.md#which-claudemd-each-agent-loads)). `tests/test_module_layout.py` checks both commands.
- **The Hub's parts.** `AgentHubModule` (`agent_hub/module.py`) is a small coordinator. It wires the commands, events and its menu to five parts:
  - `TaskBoard` (`tasks.py`): every `TaskRecord` and the task state machine, the cap, the folder check.
  - `Focus` (`focus.py`): the focused agent, its fallback to the coordinator, releasing what a tab held.
  - `Delivery` (`delivery.py`): the `DeliverMessage` handler. Never into a turn; it waits per agent and tries again (`flush`) after every `ReportTask` and on every `AgentStateChanged` / `ModuleStateChanged`; `later` holds an answer whose agent is in a turn; `tell` is the board's way in (a child's end, what a waiting task waited for).
  - `MessageGate` (`gate.py`): an agent's `hub.send` to an agent that isn't its child. It asks `ctx.permissions.ask` with the item `message:<receiver>`, holds the messages behind one card per pair, then hands them to `Delivery.deliver`.
  - `Reviewer` (`review.py`): the `ReviewAccessList` handler. It runs the access-list review as a short task on the board and answers `AddCardNotes`.

  The Hub `uses` `IAgentNames` from the core. It handles `ListAgents`, `StartTask`, `GetTaskStatus`, `SendToTask`, `CancelTask`, `ReportTask`, `AnswerPermission`, `SetFocus`, `DeliverMessage`, `AgentNotice` (`_on_notice` → `ITaskAgent.note`), `ResetRequested` (`_on_reset` → `ITaskAgent.reset()`) and `ReviewAccessList` as commands, and listens to `PermissionModeChanged` (`TaskBoard.on_mode_changed` closes the card a switch to Auto answered). It keeps only the running-agent lookup (`_agents`, `_agent`) and the coordinator's feed (`_feed`), which it hands to the parts. A held question is `TaskRecord.held` next to its `question`; `Focus.set` releases it through `TaskBoard.release`.
- **A question is its task record.** On a `need`, `TaskBoard.report` makes the record `idle` with its question and `question_key` and drops its holder (`TaskRecord.asked`); the agent is free. `TaskBoard.send` into an asked record calls `_answer`, which assigns the same task id again ("Answer to your question …"); if the agent is active, `AgentHubModule._send` hands the answer to `Delivery.later`. `export_questions` / `restore` carry the asked records over a Hub reload.
- **The Hub's state survives a restart.** `TaskBoard`, `Focus` and `Delivery` each take a `changed` callback and call it after every change (a task record, never an activity line; a focus move or release; a message starting or stopping waiting). It is `AgentHubModule._save`, which writes `{"focus", "waiting", "tasks"}` through `ctx.store` (`TaskBoard.export_records`: the open records and the finished ones kept). At a start with no handover, `init` reads it back (`ctx.store.load`, `TaskBoard.restore`), and `start` ends every task that was open as failed (`TaskBoard.end_stopped`), then flushes the waiting messages. A reload uses the handover, not the file.
- **The Talker steers through the Hub's menu.** Every tag that touches a task is a `hub.*` item sent as `InvokeTool` (`TalkerModule.hub`): `hub.start`, `hub.status`, `hub.send`, `hub.cancel`, `hub.agents`, and `hub.focus`, `hub.answer`, `hub.mode` (Manual only), which are `callers=("talker",)`. Two plain commands go to the Hub too: `ListAgents` (a read, to know which tabs' agents still run) and `ResetRequested` (the RESET tag for its tab's agent). The UI sends `SetPermissionMode` and `AnswerPermission` as commands (your own clicks). The core handles `SetPermissionMode` (Auto only from you); the Hub's `hub.mode` sends it on. A Talker session's reset is the Talker's own menu item, `talker.reset`, for you only.
- **SHOW tags go through one helper.** `SessionTaskAgent._show` and the Talker's `_tag_show` both call [`show_page`](../api/infra.md#show_page) (`infra/show_pages.py`), which opens the page through the page-opener slot ([`IPageOpener`](../api/modules.md#ipageopener), filled by an add-on; started on use with `StartProvider`); each words its own message from the outcome. temp_ui's Open in viewer button uses the same helper's `open_page`.
- **The worker's parts.** `SessionTaskAgent` keeps the agent's state machine (`_Mode`) and composes a `PermissionGate` (the one open question, the Auto policy, the `git push` block), a `HandoffKeeper` (handoff count, reminder and reset texts), a `MilestoneFeed`, a `ContextWatch` and a `LastLineTags` table (`_finish_turn` calls `_last_line.dispatch` for `NEED` / `HANDOFF`; loading code is a menu call, not a tag); the session's `UsageMeter` counts tokens. A `NEED` goes through `_ask_user`: it reports the question with its key and drops the task; the agent is `idle` once the Hub has it (`_send_reports`). The owning module sets the key and the notes with `set_context(key, notes)` (default `default_context`: the handoff note); `assign` of an answer carries on in the live session or adds the notes to a fresh one (`_first_text`).
- **The Talker's parts.** `TalkerModule` routes and holds `hub(name, **args)`, the one call to the Hub's menu (`InvokeTool`); `RestartFlow` (`talker/restart.py`) is the main tab's restart; each `TalkerSession` runs its tags from a table (`_tags`, one `_tag_*` handler each) and uses the module only through its methods for the sessions (`task_started`, `task_of`, `usage_of`, `hub`, `notes_for`, `send_theme`, `check_size`, `restart`, ...).
- **The feed lives in each agent.** The Hub passes milestones, task ends and focus moves to the coordinator with `ITaskAgent.note`; the agent's `MilestoneFeed` keeps them and `_with_feed` adds them to its next message, its own `CONTINUE` turns included. Nothing wakes the coordinator: an interrupt would cost it a full step at its whole context.

## 1. Focus and switching

Each big box is a class with the file it lives in; the small boxes are its methods. **Solid** arrows are direct calls; **dashed** ones go through the core (`ctx.send` → `CommandRouter` → handler, or `ctx.publish` → `EventBus` → listener, or the door's hop), with the message on the edge.

```mermaid
flowchart LR
  subgraph UI["TempUIModule · modules/temp_ui/module.py"]
    ui_serve["_serve<br/>POST /focus: tab click"]
    ui_focus["_on_focus<br/>marks the tab, clears !"]
    ui_task["_on_task<br/>! when a question is held"]
  end

  subgraph TK["TalkerModule · modules/talker/module.py (the router)"]
    tk_input["_on_input<br/>by InputReceived.agent_id, else the focus"]
    tk_fc["_on_focus<br/>the released items, in their tab's session"]
    tk_sug["_on_suggestion<br/>asks you yes or no"]
    tk_tu["_on_task_updated<br/>to its agent's session"]
    tk_hub["hub(name, args)<br/>InvokeTool hub.*"]
  end

  subgraph TS["TalkerSession ×N · modules/talker/session.py (one per tab)"]
    tk_put["put → _run<br/>the inbox loop"]
    tk_handle["_handle"]
    tk_turn["_take_turn"]
    tk_tag["_run_tag<br/>_tags: tags act on its partner"]
  end

  subgraph MCL["Main Assistant's claude session"]
    mcl_use["use_item<br/>hub.suggest_focus"]
  end

  subgraph HUB["AgentHubModule · agent_hub/module.py, with Focus (focus.py), TaskBoard (tasks.py), MessageGate (gate.py)"]
    h_send_item["send_item · hub.send<br/>agent_id: its child straight in, else the gate<br/>neither (the Talker): the focused agent"]
    h_gate["MessageGate.send<br/>a card, then Delivery.deliver"]
    h_focus_item["focus_item · hub.focus<br/>callers: talker"]
    h_suggest["suggest_focus_item<br/>the coordinator only"]
    h_setfocus["Focus.set<br/>SetFocus handler, releases held"]
    h_focused["Focus.focused"]
    h_report["TaskBoard.report<br/>NEED · PERMISSION · REPLY ·<br/>DONE · FAILED: held unless focused"]
    h_send["_send<br/>SendToTask handler"]
    h_sendtask["TaskBoard.send"]
    h_start["TaskBoard.start"]
    h_updated["TaskBoard._updated"]
    h_feed["_feed<br/>note to the coordinator"]
  end

  ui_serve -. "SetFocus" .-> h_setfocus
  tk_input --> tk_put
  tk_fc --> tk_put
  tk_sug --> tk_put
  tk_tu --> tk_put
  tk_put --> tk_handle
  tk_handle --> tk_turn
  tk_handle -- "reply's tags" --> tk_tag
  tk_tag --> tk_hub
  tk_hub -. "InvokeTool hub.send<br/>router → gate" .-> h_send_item
  tk_hub -. "InvokeTool hub.focus<br/>after you say yes" .-> h_focus_item
  mcl_use -. "door → router → gate" .-> h_suggest

  h_send_item --> h_focused
  h_send_item -- "task open" --> h_send
  h_send --> h_sendtask
  h_send_item -- "no task" --> h_start
  h_send_item -- "not its child" --> h_gate
  h_focus_item --> h_setfocus
  h_setfocus -- "TaskBoard.release" --> h_feed
  h_report --> h_focused
  h_report --> h_updated

  h_suggest -. "FocusSuggested" .-> tk_sug
  h_setfocus -. "FocusChanged(agent_id, released)" .-> tk_fc
  h_setfocus -. "FocusChanged" .-> ui_focus
  h_updated -. "TaskUpdated" .-> tk_tu
  h_updated -. "TaskUpdated" .-> ui_task
```

**How it reads:** a tab click sends `SetFocus`. The four `_on_*` methods on `TalkerModule` pick the session and `put` an item in its inbox: your words go to their tab's `TalkerSession`, whose `PASS` tag sends them on through `TalkerModule.hub` with `hub.send(agent_id=its partner)`, so they reach that agent's task, or start one. The Main Assistant can only suggest: `hub.suggest_focus` publishes `FocusSuggested`, the tab's Talker asks you, and the focus moves only when you say yes (`FOCUS` → `hub.focus`, an item only the Talkers may use). A question, reply or end from an agent out of focus is held on its task record; `Focus.set` releases it (`TaskBoard.release`) in `FocusChanged`, and that tab's Talker says it then.

## 2. Agents reporting to the Main Assistant

```mermaid
flowchart LR
  subgraph MODS["The agent modules"]
    m_new["MainAssistantModule.init · TaskAgentsModule._build:<br/>ProfileAgent(ctx, id, config, prompt), then AgentKit.add<br/>JobSearchModule.start · CvModule: AgentKit.open<br/>(request_access, ProfileAgent, add, start)"]
  end

  subgraph KIT["AgentKit · infra/agent_kit.py"]
    k_add["add<br/>ctx.provide(ITaskAgent, agent.agent)"]
  end

  subgraph PA["ProfileAgent · infra/profile_agent.py"]
    pa_init["__init__<br/>profile · session · agent"]
    pa_cmd["the session's command<br/>(read at each session start)"]
    pa_door["door()<br/>mcp_config under its own id"]
  end

  subgraph PROF["AgentProfile · infra/agent_profile.py"]
    p_from["from_config"]
    p_cmd["command(prompt, mode, door, snips)<br/>repo_claude_md = false:<br/>--settings claudeMdExcludes + developer rules"]
  end

  subgraph STA["SessionTaskAgent · infra/session_agent.py"]
    s_assign["assign(task)"]
    s_message["message(task_id, text)"]
    s_note["note(text)"]
    s_with["_with_feed"]
    s_send["_send<br/>CONTINUE turns too"]
    s_block["_on_block<br/>text: progress · STATUS lines"]
    s_result["_on_result"]
    s_finish["_finish_turn<br/>_last_line.dispatch: NEED · HANDOFF<br/>an error: FAILED"]
    s_settle["_settle<br/>no tag, or its card open: TURN_END"]
    s_after["_after_settle<br/>wait: drop the task · done: DONE"]
    s_report["_report(kind, text)"]
    s_sendrep["_send_reports<br/>queue, then ctx.send"]
  end

  subgraph FEED["MilestoneFeed · infra/milestone_feed.py"]
    f_add["add(line)"]
    f_take["take(max_lines)"]
  end

  subgraph TAGS["agent_tags · infra/agent_tags.py"]
    t_status["status_lines"]
    t_last["LastLineTags.dispatch"]
  end

  subgraph HUB["AgentHubModule · agent_hub/module.py, with TaskBoard (tasks.py)"]
    h_rep["_report<br/>ReportTask handler, then Delivery.flush"]
    h_report["TaskBoard.report"]
    h_settle["TaskBoard._settle<br/>answers wait or done"]
    h_finish["TaskBoard._finish"]
    h_parent["TaskBoard._to_parent<br/>Delivery.tell to the parent's agent"]
    h_updated["TaskBoard._updated"]
    h_feed["_feed<br/>coordinator.note(line)"]
  end

  subgraph TK["TalkerModule"]
    tk_tu["_on_task_updated<br/>skips milestones and held items,<br/>the rest to its agent's session"]
  end

  subgraph UI["TempUIModule"]
    ui_task["_on_task<br/>line in the agent's tab"]
  end

  m_new --> pa_init
  m_new --> k_add
  pa_init --> p_from
  pa_cmd --> p_cmd
  pa_cmd --> pa_door

  s_assign --> s_with
  s_message --> s_with
  s_send --> s_with
  s_with --> f_take
  s_note --> f_add
  s_block --> t_status
  s_block -- "PROGRESS · MILESTONE" --> s_report
  s_result --> s_finish
  s_finish --> t_last
  s_finish -- "NEED · FAILED" --> s_report
  s_finish --> s_settle
  s_settle -- "TURN_END" --> s_report
  s_report --> s_sendrep
  s_sendrep -. "ReportTask" .-> h_rep
  s_sendrep -- "the Hub's answer to TURN_END" --> s_after
  s_after -- "DONE" --> s_report

  h_rep --> h_report
  h_report -- "TURN_END" --> h_settle
  h_report -- "MILESTONE, not the coordinator's" --> h_feed
  h_report -- "DONE · FAILED" --> h_finish
  h_report --> h_updated
  h_finish --> h_updated
  h_finish -- "a helper's task ended" --> h_feed
  h_finish --> h_parent
  h_feed -- "via ITaskAgent" --> s_note

  h_updated -. "TaskUpdated" .-> tk_tu
  h_updated -. "TaskUpdated" .-> ui_task
```

**How it reads:** a helper writes `STATUS: …`. `_on_block` picks it out with `status_lines`, and it reaches the Hub as a `ReportTask` of kind `milestone`. The Hub hands it to the coordinator's agent with `note`, which files it in that agent's `MilestoneFeed`. The Main Assistant sees the feed as one block at the end of its next message, task or `CONTINUE` turn (`_with_feed`). A turn that ends with no last-line tag reports `turn_end`; the Hub answers wait or done (`TaskBoard._settle`), and only then does the agent report `done` (`_after_settle`). The loop Hub → agent → `ReportTask` → Hub is safe: reports go through the `_send_reports` queue and the router, never back into the same call.

## 3. The module door

```mermaid
flowchart LR
  subgraph AG["ProfileAgent.door · TalkerSession.command"]
    a_door["ctx.get_one(IModuleDoor)<br/>.mcp_config(own id)"]
  end
  subgraph HDOOR["ModuleDoor · core/door.py (bound to the asking module)"]
    door_cfg["mcp_config(caller)<br/>CoreDoor.may_ask: only its own id<br/>or an agent id it claimed"]
  end

  subgraph CS["claude -p · the agent's process"]
    cs_tool["mcp__modules__use_item<br/>name, args"]
  end

  subgraph RELAY["relay · infra/mcp_door.py · own process"]
    r_relay["relay()<br/>JSON-RPC on stdin"]
    r_answer["answer(message, url, token, caller)"]
    r_post["_post"]
  end

  subgraph DS["DoorServer · infra/mcp_door.py (held by CoreDoor, opened by App.start before the modules)"]
    d_cfg["mcp_config(caller)<br/>token_for(caller)"]
    d_serve["_serve<br/>checks token → caller"]
    d_call["call(tool, arguments, caller)<br/>ListModules · GetMenu · InvokeTool"]
  end

  subgraph RT["CommandRouter · core/router.py"]
    rt_send["send(command)<br/>the core's own send, the caller its token proved"]
  end
  subgraph TOOLS["core/tools.py"]
    dt["dispatch_tool · the one gate<br/>start on use first, then for an ask item:<br/>args · callers · confirm card (answers at once)"]
    prov["_providers(name)<br/>MenuTable, then IToolProvider modules"]
    mt_inv["MenuTools.invoke_as(name, args, caller)"]
  end
  subgraph APP["App · core/app.py"]
    app_sou["_start_for_tool<br/>module off, start_on_use, item on its menu"]
  end
  subgraph MENU["Menu · contracts/menu.py"]
    m_call["call(module, name, args, caller)"]
    m_allowed["allowed(name, caller)"]
    m_check["check(name, args)"]
  end

  subgraph JOB["JobSearchModule · modules/job_search/module.py"]
    j_search["search(days, caller) · job.search<br/>answers at once (the runner is a stub)"]
    j_stub["_search<br/>sends the notice"]
  end

  subgraph HUB["AgentHubModule · modules/agent_hub/module.py"]
    h_notice["_on_notice"]
  end
  subgraph JA["SessionTaskAgent · the caller's agent"]
    ja_note["note(text)"]
  end

  a_door --> door_cfg
  door_cfg --> d_cfg

  cs_tool -- "stdio" --> r_relay
  r_relay --> r_answer
  r_answer --> r_post
  r_post -. "HTTP POST /tool + token" .-> d_serve
  d_serve --> d_call
  d_call -- "InvokeTool(name, args, caller)" --> rt_send
  rt_send --> dt
  dt --> prov
  dt -- "nobody offers it" --> app_sou
  dt --> mt_inv
  mt_inv --> m_call
  m_call --> m_allowed
  m_call --> m_check
  m_call -- "runs the item" --> j_search
  j_search --> j_stub

  j_stub -. "command AgentNotice(agent_id = caller)" .-> h_notice
  h_notice -- "via ITaskAgent" --> ja_note
```

**How it reads:** each session's door config carries a token for its own id, so `DoorServer` knows the caller and the agent can't fake it. A module gets a config only for itself or an agent id it claimed in Callers (`ModuleDoor`). Every Talker session asks as `talker`, the module's own id. Every module's own `InvokeTool` gets its own id stamped by `ScopedContext.send`; only the core's door passes on the one its token proved (`DoorServer` was built with the router's `send`). The caller rides on `InvokeTool` through the router and the gate down to the menu item: `Menu.call` checks the item's `callers` and its arguments; for an item marked `ask`, `dispatch_tool` checks them first and opens a `confirm` card. `job.search` returns at once; `_search` sends the `AgentNotice` command for the caller, and the Hub passes it to that agent with `note`, labelled `[job_search]` (the stamped sender), for its next message. The search runner isn't built, so the note says nothing ran.

Two spots that work in a way you might not expect:

- **Start on use comes first.** `dispatch_tool` turns on an off `start_on_use` module (its `start_on_use` argument, `App._start_for_tool`) before it checks the item's `callers`, so a caller who may not use the item can still switch that module on.
- **The gate doesn't wait for the card.** For an `ask` item it answers "asked on a card" at once; after your Allow the permissions handler runs the step itself ([permissions](permissions.md)).

## 4. A turn, there and back

You ask for work in the main tab; the Main Assistant does it; the Talker tells you. Solid arrows are calls and commands, dashed ones events or answers.

```mermaid
sequenceDiagram
    participant UI as temp_ui / console_io
    participant TM as TalkerModule
    participant TS as TalkerSession
    participant G as router → dispatch_tool
    participant H as AgentHubModule
    participant B as TaskBoard
    participant A as SessionTaskAgent
    participant C as ClaudeSession

    UI-->>TM: InputReceived (event)
    TM->>TS: _on_input → put(Item)
    TS->>TS: _run → _handle → _take_turn (its own claude)
    TS-->>UI: ResponseReady "On it" (event)
    TS->>TM: _tag_work → hub("hub.start", text, agent_id, context)
    TM->>G: ctx.send(InvokeTool hub.start), caller talker
    G->>H: start_item (MenuTools.invoke_as → Menu.call)
    H->>B: start(StartTask): cap, folder check, new TaskRecord
    B->>A: assign(Task)
    A->>C: _fresh_session, then send("New task: …" + the feed)
    B-->>TM: TaskUpdated "started" (event)
    G-->>TS: Result ok(task id) → task_started
    C-->>A: _on_event: assistant blocks → _on_block
    A->>H: ReportTask progress / milestone (_send_reports)
    C-->>A: result → _on_result → _finish_turn → _settle
    A->>H: ReportTask turn_end
    H->>B: report → _settle
    B-->>A: Result ok("done")
    A->>H: ReportTask done (_after_settle)
    H->>B: report → _finish
    B-->>TM: TaskUpdated done (event)
    TM->>TS: _on_task_updated → put("[Task update: done] …")
    TS-->>UI: ResponseReady "Done" (event)
```

**How it reads:** the Talker never names the worker's module: `hub.start` goes through the router and the gate to the Hub's menu, and the Hub calls the agent through `ITaskAgent`. `assign` returns once the message is written. Reports come back as `ReportTask` commands, one at a time from the agent's queue. The Talker hears only `TaskUpdated`, and takes a turn for `done`, `need`, `reply`, `failed` and `permission` (`SPOKEN_UPDATES`), unless the item is held behind its tab's **!**.

## 5. The permission gate's two roads

`PermissionGate` (`infra/permission_gate.py`) holds an agent's one open question to you. Two things reach it, and both show the same card.

```mermaid
flowchart TB
  subgraph R1["Road 1: a tool request (mid-turn)"]
    t_ev["claude: control_request can_use_tool"] --> t_on["SessionTaskAgent._on_event<br/>→ PermissionGate.on_tool_request(event, accepting)"]
    t_on -- "no task takes questions" --> t_no["answer_permission(deny, NO_TASK)"]
    t_on -- "an approval is open" --> t_pend["answer_permission(deny, APPROVAL_PENDING)"]
    t_on -- "Auto" --> t_auto["auto_answer<br/>allow, except is_git_push: deny"]
    t_on -- "Manual" --> t_open["_open(event) + timer<br/>_report(PERMISSION)"]
  end

  subgraph R2["Road 2: an approval (an app action)"]
    a_src["request_approval(action, run): agents.launch"] --> a_ask["PermissionGate.ask(action, run)"]
    a_ask -- "Auto" --> a_now["run_now → _run_approved"]
    a_ask -- "Manual" --> a_open["_open({run, action}) + timer<br/>waiting = True · _report(PERMISSION)"]
    a_open -- "the turn ends, card open" --> a_park["SessionTaskAgent._settle → TURN_END<br/>Hub answers wait → _drop_waiting → park(task_id)"]
  end

  t_open -. "ReportTask permission" .-> hub["TaskBoard.report<br/>the card, held unless focused"]
  a_open -. "ReportTask permission" .-> hub
  hub -. "TaskUpdated" .-> you(["You: Allow / Deny<br/>temp_ui: AnswerPermission · Talker: hub.answer"])
  you -. "AnswerPermission" .-> ans["TaskBoard.answer<br/>→ SessionTaskAgent.answer_permission"]
  ans -- "its current task" --> g_ans["PermissionGate.answer(allow)"]
  ans -- "the task ended waiting on it" --> g_park["PermissionGate.answer_parked(task_id, allow)"]
  g_ans -- "a tool request" --> t_done["ClaudeSession.answer_permission<br/>the tool runs (or not) in the same turn"]
  g_ans -- "an approval" --> appr["_approval_answered<br/>Allow: _run_approved · Deny: the outcome says no"]
  g_park --> appr
  a_now --> out
  appr --> out["_outcome(task_id, text)"]
  out -- "its current task" --> deliver["deliver: the next message now,<br/>or after the running turn (take_after_turn)"]
  out -- "a parked task" --> parked["SessionTaskAgent._on_parked<br/>ReportTask progress → the Hub gives the task back"]
```

**How it reads:** a tool request lives inside a turn and holds it: the agent stays active until you answer, and the tool runs or not in the same turn. An approval outlives the turn: when the turn ends with the card still open, the task ends waiting and the agent is free; the approval is parked in the gate for that task. Your answer finds it there, the action runs, and its outcome goes to the Hub as the task's `progress`, which gives the task back to the agent with the outcome as its message. Unanswered, either kind is denied after `permission_timeout` (`_expiry`). A switch to Auto answers an open tool request at once (`answer_open_in_auto`); an open approval stays.

A reload or an add of code is on neither road. It is a menu call (`modules.reload`, `modules.add`) through the door, carded by the core's gate in Manual and Auto alike ([the module door](#3-the-module-door), [core](core.md#reloading-a-modules-code)). The Talker's ALLOW / DENY for either road's card counts only on your turn (`TalkerSession._tag_answer`: `open_card`, `card_clock`).

## Known limits

- **A name in config:** the Hub knows the coordinator by id (`coordinator` in `[modules.agent_hub]`, default `main_assistant`). A replacement Main Assistant must keep that id, or change the setting. The Talker's `worker` setting names the same id.
- **Most items ask for themselves:** only the core's `modules.add / remove / reload / off` carry an `ask` mark that `dispatch_tool` checks. Other items that ask (`agents.launch`, `permissions.grant / revoke`) ask in their own code (`request_approval`, a card), so a new risky item must be marked `ask="always"` or `"risky"`, or it won't ask.
- **A bundled agent reloads with its module:** reloading `job_search` restarts its agent, so the reload waits while that agent is busy (`busy()`).
- **The core still names agents in two spots.** `RESERVED_AGENT_IDS` in `core/callers.py` reserves the ids `hub` and `talker`; `TALKER_PREFIX` in `core/permissions/handler.py` maps a `talker:` prefix to its worker's mode (`PermissionsHandler._in_auto`). Each could come from config, like `relays`. The third spot is closed: the `CONTROL` table in `core/context.py` (`ScopedContext._may_send`) no longer names a role, so no module may send `ReloadModule` / `AddModule`, and an agent asks through the core's menu.
- **The CLAUDE.md exclude list covers only the repo's files** (`repo_claude_md_files` in `infra/agent_profile.py`). A module agent working under an add-ons folder outside the repo would load any CLAUDE.md it finds in a parent folder there, and the developer rules point at repo paths it may not be able to read.
