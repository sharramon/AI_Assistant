# agent_hub: architecture

## Interface

| | |
|---|---|
| Tools | [the Hub's menu](../../../../../docs/api/agents.md#the-hubs-menu): `hub.agents`, `hub.status`, `hub.start`, `hub.send`, `hub.cancel` (any caller; each item checks what its caller may do), `hub.focus`, `hub.answer`, `hub.mode` (the Talker only, `callers=("talker",)`; `hub.mode` is Manual only and sends `SetPermissionMode` to the core), `hub.suggest_focus` (the coordinator only) |
| Handles | [`ListAgents`](../../../../../docs/api/agents.md#listagents), [`StartTask`](../../../../../docs/api/agents.md#starttask), [`GetTaskStatus`](../../../../../docs/api/agents.md#gettaskstatus), [`SendToTask`](../../../../../docs/api/agents.md#sendtotask), [`CancelTask`](../../../../../docs/api/agents.md#canceltask), [`ReportTask`](../../../../../docs/api/agents.md#reporttask), [`AnswerPermission`](../../../../../docs/api/agents.md#answerpermission), [`SetFocus`](../../../../../docs/api/agents.md#setfocus), [`DeliverMessage`](../../../../../docs/api/agents.md#delivermessage), [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) (passed to that agent's `note`), [`ResetRequested`](../../../../../docs/api/agents.md#resetrequested) (the agent's own `reset`), `ReviewAccessList` (the access-list review) |
| Sends | [`SetPermissionMode`](../../../../../docs/api/agents.md#setpermissionmode) (from `hub.mode`, Manual only; the core handles it), `AddCardNotes` (the review's notes, to the core) |
| Calls | the agents' `ITaskAgent` methods (`info`, `assign`, `message`, `cancel`, `answer_permission`, `note`: words for the agent's next turn, `reset`); `ctx.permissions.granted` / `ask` (the message gate's cards) |
| Uses | [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames), the core's Callers (`taken`, in `hub.send`); optional `ITaskAgent` (every running agent) |
| Publishes | [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated), [`FocusChanged`](../../../../../docs/api/agents.md#focuschanged), [`FocusSuggested`](../../../../../docs/api/agents.md#focussuggested) |
| Listens to | [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity) (kept per task as a view, not state), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged) and [`ModuleStateChanged`](../../../../../docs/api/control.md#modulestatechanged) (the focus check, then waiting messages try again), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged) (a switch to Auto that answered an agent's open card: its task is active again and the card closes) |

## Not the Hub's

The Hub does agent coordination only. These are the core's:

- **The module door**: the core hosts it (`core/door.py`, settings in `[core.door]`), opened before any module starts, so a Hub reload never touches it. See [`IModuleDoor`](../../../../../docs/api/tools.md#imoduledoor).
- **The agent names**: the core's Callers (`core/callers.py`) provides [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames). Claims outlive a Hub reload, so `export_state` has no claims. The Hub uses it to look agents up.
- **The permission mode**: the core handles `SetPermissionMode` (Auto only from you). The Hub only sends it from `hub.mode` (Manual) and listens to `PermissionModeChanged` to close the agent's open card (`TaskBoard.on_mode_changed`).

## Owns and launches

- **Task records** (`TaskRecord` in `tasks.py`): id, agent, text, parent task, [`TaskState`](../../../../../docs/api/agents.md#taskstate) (`active` or `idle`, then the ends `done`, `failed`, `cancelled`), the held flag, the open question with its kind (`QuestionKind`: `need`, `risky`, `permission`, `wait`) and context key, a held reply, `tell_parent`, recent reports and activity. State changes only from commands, so dropped events can't corrupt it. An ended record lets go of its agent object (`holder`), and only the last 20 finished records stay (`KEEP_FINISHED`); a held one and an open task's parent always stay. They are saved for the next app start ([saved state](#owns-and-launches), below).
- **Questions**: a `need` makes its task `idle` with the question and its key (`TaskRecord.asked`); the agent dropped it and is free. Your answer re-assigns the same task id (`TaskBoard._answer`: "Answer to your question in task <id> …"); while the agent is in a turn on other work, the answer waits (`Delivery.later`, and `hub.send` says "delivered: when its agent is free"). Cancelling a question needs no agent. The open questions are handed over on a Hub reload (`export_state` `"questions"`, `TaskBoard.export_questions` / `restore`) and don't hold the reload up. Design: [questions are messages](../../../../../docs/architecture/agents.md#questions-are-messages).
- **A task that ends waiting**: an agent's turn that ends with no tag, or with its card still open, reports `turn_end`. `TaskBoard._settle` answers `"wait"` when the task waits on its card or on child tasks that will message it (those started with `tell_parent`): the task goes `idle`, its agent drops it and is free, and the record is its note (question kind `wait`, or the card). The card's outcome (a `progress` report), a child's end or a message gives the same task back to the agent. With nothing to wait on it answers `"done"` and the agent ends the task itself.
- **Delivery** (`delivery.py`, `Delivery` and `Waiting`): the [`DeliverMessage`](../../../../../docs/api/agents.md#delivermessage) handler. A message never goes into a turn: into the agent's open task, or a new task if it has none; it waits while the agent is in a turn or not running (the answer is `ok "pending"`), and goes when an `AgentStateChanged`, a `ModuleStateChanged` or a `ReportTask` lets it (`flush`). Messages to one agent keep their order. What waits is handed over on a reload (`"waiting"`). Used by `job_search` (cv's events and `job.tailor_cv`'s outcome, to its own agent), `cv` (the Rezi click, to its own worker), the gate, and the board (`Delivery.tell`).
- **The message gate** (`gate.py`, `MessageGate`): `hub.send` with `agent_id` from an agent other than the Talker goes straight into the receiver's open task when that's the caller's child (it interrupts); otherwise through the gate. If the sender's kind has no `message:<receiver>` grant, a card asks you ("X wants to message Y": Allow once · Always allow · Deny), and the message and later ones from X to Y wait behind it ("waiting on the user's card"). Allow: delivered through `Delivery.deliver`. Deny or no answer: a `[messages]` note to the sender. "Always" is saved under `agent_hub` for the sender's kind, one per direction. A reload waits while messages are on a card; `stop` drops them. Design: [messages between agents](../../../../../docs/architecture/permissions.md#messages-between-agents).
- **Notices and resets** (commands): `AgentNotice` puts one line in the agent's next turn through its `note` (`AgentHubModule._on_notice`). The label is the module that sent it (`[job_search]`, `[cv]`); only the core's own notices keep their `source` (`[permissions]`). `ResetRequested` calls the agent's own `reset` (at once when idle, a handoff with a task). Both answer `not_available` when the agent isn't running. The Talker's own sessions are reset by the Talker (`talker.reset`), not here.
- **The access-list review** (`review.py`, `Reviewer`): before an access card shows, the core's permissions handler sends `ReviewAccessList` (the reviewer's id, who asks, why, the list and its warnings). The `Reviewer` starts a normal task on that reviewer (the Main Assistant by default, `[core.permissions] reviewer`) with `REVIEW_PROMPT`, and sees its end through the board's `TaskUpdated` (`_publish_task` shows it to the reviewer first). It always answers the core with `AddCardNotes`: the reply lines (`review_lines`: bullets stripped, "No further warnings." dropped, each cut at 300 characters) when the task is done, `reviewed=False` otherwise. A busy reviewer answers `not_available` at once; a review past its `timeout` is cancelled. With no Hub the router answers `not_available` at once and the card says "not reviewed". `stop` closes open reviews.
- **The focus** (`focus.py`, `Focus`): the coordinator at launch, kept across a Hub reload (`export_state` `"focus"`), back to the coordinator when the focused agent stops. The Hub checks on every `AgentStateChanged` and `ModuleStateChanged` (`Focus.check`), and says the move with `FocusChanged` (`previous` is the gone agent), so the page leaves the dead tab at once. A `need` or `permission` from an agent out of focus is **held** (stored once, on its task) until you focus that agent; `SetFocus` releases it in `FocusChanged.released` (`TaskBoard.release`).
- **The cap and the folder check** (`TaskBoard.start`): besides the coordinator (not counted), at most `max_extra_agents` agents (3 by default) have an active task at once; a task is refused when its agent's `write_folders` clash with those of an agent with an active task (`folders_clash` in `tasks.py`). **The rule**: the same folder always clashes; one folder inside the other clashes too, unless the inner one is in a module's own folder (`src/assistant/modules/<id>`, found with [`module_folder_of`](../../../../../docs/api/infra.md#agent_access)) and the outer one is above that module folder. So a module's agent editing its own module (its default grant, [every module can edit itself](../../../../../docs/architecture/permissions.md#access-lists-built)) runs beside the Main Assistant's whole-repo grant, while two agents inside one module folder, or a non-module folder in the repo beside the whole repo, are still refused. The refusal names both folders and whose grant holds the other: "b would write …\modules\cv, but a's open task 1a2b3c4d writes …\modules\cv (in a's write grant): the same folder". A task holding a question counts for neither. An active agent is refused (`not_available`); an idle one stopped on a task drops it (done, "stopped: a new task replaced it"). A free pick (`StartTask` with no `agent_id`) skips an agent whose `AgentInfo.named_only` is set or that is in the Hub's `named_only` / `start_only_by` config.
- **The coordinator's feed** (`AgentHubModule._feed`): every other agent's `milestone`, `done`, `failed` and cancel, and each focus move, go to the coordinator's `note`, read at the end of its next message. Never an interrupt, never a wake.
- **A child's end to its parent** (`TaskBoard._to_parent`): when a child task ends by its agent's own `done` or `failed` (not a cancel), the board sends the parent task's agent `[Message from agent_hub] Your child task <id> on <agent> ended <state>: <result>` (cut at 4000 characters), unless the task was started with `StartTask.tell_parent=False` (kept on the `TaskRecord` and in its export; `cv.task` sets it, since cv reports the end as `cv.job_finished`), or the parent's agent is the child's own agent. It goes through `Delivery.tell`, like any `DeliverMessage`: into its open task, a new task if it has none, or after its turn. Never into a turn, never through the gate (it's the parent's own child). The coordinator as parent gets only its feed line, unless its task ended waiting on that child: then the message goes into that task and starts it again. So a job agent that hands work over (`hub.start`) ends its turn and is woken by the result, without waiting.
- **A reloaded agent's old task**: a record keeps the agent object that took it (`holder`). When a reload provides a new agent under that id, the board closes the old record as failed ("was reloaded", `TaskBoard._close_replaced`), so it never counts as open, never blocks the Hub's reload, and never catches the tab's messages. An agent's tab messages go to its newest open task (`open_task_of`); a send or cancel the agent refuses as "not my task" closes the record too.
- **Duplicate ids, the safety net** (`AgentHubModule._agents`): two agents with one id (one skipped the claim) are seen once, the first one, in `hub.agents`, `ListAgents` and routing, and the clash is logged once. The claims themselves are the core's. Design: [agent names](../../../../../docs/architecture/agents.md#agent-names).
- **A reload** waits while agents hold tasks or messages are on a card (`busy`); it hands over the focus, the waiting messages and the open questions (`export_state`). A reload uses the handover, not the saved file.
- **Saved state, across an app restart** (the core's store port, `ctx.store`; one file, `data/state/agent_hub.json` with the shipped config):
  - **What is saved:** `{"focus", "waiting", "tasks"}`: the focus, the messages still waiting, and every task record the board keeps (the open tasks plus the finished ones kept), each as `TaskRecord.export` gives it. Activity lines and agent objects stay behind.
  - **When:** after every task record change (never an activity line), every focus move or release, and every message that starts or stops waiting. `TaskBoard`, `Focus` and `Delivery` each take a `changed` callback (`TaskBoard(changed=)`, `Focus(changed=)`, `Delivery(..., changed=)`), which is `AgentHubModule._save`. A save that fails is logged, never raised.
  - **At a start with no handover** (`init`): the focus, the finished records and the waiting messages come back (`ctx.store.load`, `TaskBoard.restore`). A saved state that can't be taken back is logged and the Hub starts empty.
  - **Then, in `start`:** each task that was open when the app stopped ends as failed (`TaskBoard.end_stopped`), report kind `failed`, with the text `the app stopped while this was open`, plus `; it was waiting on: <question>` if it held one. `TaskUpdated` is published like any task end, and the parent's agent is messaged (the coordinator gets its feed line only). After that the waiting messages flush. No task is resumed.

## Inner workings

The classes, each with its file:

```mermaid
classDiagram
    direction LR
    class AgentHubModule {
        module.py
        +menu: hub.* items
        +export_state() focus, waiting, questions
        +start() ends the tasks open at the last stop
        +busy() str
        -_build(kept) from the handover or the saved state
        -_save() focus, waiting, tasks to ctx.store
        -_send(SendToTask)
        -_report(ReportTask)
        -_on_state(event)
        -_on_notice(AgentNotice)
        -_on_reset(ResetRequested)
        -_list_agents(ListAgents)
        -_publish_task(TaskUpdated)
        -_agents() list
        -_agent(agent_id)
        -_feed(line)
        -_note(agent_id, line)
    }
    class TaskBoard {
        tasks.py
        +start(StartTask) Result
        +status(GetTaskStatus) Result
        +send(SendToTask) Result
        +cancel(CancelTask) Result
        +report(ReportTask) Result
        +answer(AnswerPermission) Result
        +on_activity(AgentActivity)
        +on_mode_changed(PermissionModeChanged)
        +open_task_of(agent_id) TaskRecord
        +held_records() list
        +may_steer(task_id, caller, anyone)
        +holds(agent_id) bool
        +release(agent_id) list
        +export_questions() list
        +export_records() list
        +restore(records)
        +end_stopped() list
        changed() after every record change
        -_settle(record, key)
        -_answer(record, text)
        -_finish(record, state, kind, text, hold)
        -_to_parent(record, state, text)
        -_close_replaced()
        -_folder_clash(agent_id, folders, open_records)
        -_prune()
    }
    class TaskRecord {
        tasks.py
        id, agent_id, text
        state: TaskState
        question, question_kind, question_key
        held, reply, result
        parent_task_id, tell_parent, holder
        +asked: bool
        +paused: bool
        +info() TaskInfo
        +export() dict
    }
    class folders_clash {
        <<function>>
        in tasks.py
    }
    class Focus {
        focus.py
        +stored
        changed() after a move or a release
        +focused() str
        +check(event)
        +set(SetFocus) Result
    }
    class Delivery {
        delivery.py
        +deliver(DeliverMessage, task_id) Result
        +tell(agent_id, text, task_id, sender)
        +later(agent_id, task_id, text) Result
        +flush()
        +export() list
        +waiting(agent_id) list
        +drain()
        changed() when a message starts or stops waiting
    }
    class Waiting {
        delivery.py
        agent_id, text, sender, task_id
    }
    class MessageGate {
        gate.py
        +send(sender, receiver, text) Result
        +held() int
        +close()
    }
    class Reviewer {
        review.py
        +review(ReviewAccessList) Result
        +on_task_updated(TaskUpdated)
        +close()
    }
    AgentHubModule *-- TaskBoard
    AgentHubModule *-- Focus
    AgentHubModule *-- Delivery
    AgentHubModule *-- MessageGate
    AgentHubModule *-- Reviewer
    TaskBoard *-- TaskRecord
    TaskBoard ..> folders_clash
    TaskBoard ..> Delivery : tell_parent (Delivery.tell)
    Delivery --> TaskBoard : send, start, open_task_of
    Delivery *-- Waiting
    MessageGate ..> Delivery : deliver
    Focus ..> TaskBoard : release
    Reviewer ..> TaskBoard : start, cancel
    TaskBoard ..> AgentHubModule : changed calls _save
    Focus ..> AgentHubModule : changed calls _save
    Delivery ..> AgentHubModule : changed calls _save
```

The task states (`TaskState`), as `TaskBoard` moves them:

```mermaid
stateDiagram-v2
    [*] --> active: StartTask, the agent took assign
    active --> idle: report need (the agent dropped it, a question)
    active --> idle: report turn_end while it waits (its card, a child task)
    active --> idle: SendToTask with resume false (paused, the agent holds it)
    idle --> active: SendToTask (an answer re-assigns it, or a resume)
    idle --> active: the card's outcome or a child's end, through Delivery
    active --> active: report permission (a card holds the agent), AnswerPermission, Auto
    active --> done: report done
    active --> failed: report failed, its agent gone or reloaded, or the app stopped
    idle --> done: paused, and its agent took a new task
    idle --> failed: its agent reloaded, or the app stopped
    active --> cancelled: CancelTask
    idle --> cancelled: CancelTask
    done --> [*]
    failed --> [*]
    cancelled --> [*]
```

What is saved, and what comes back at a start:

```mermaid
flowchart LR
    H["Agent Hub<br/>TaskBoard, Focus, Delivery"] -- "ctx.store.save(state)" --> P["StorePort<br/>bound to agent_hub"]
    P --> S["StateStore<br/>core/store.py"]
    S -- "versioned.save, then write_atomic" --> F[("data/state/agent_hub.json")]
    F -- "at start: load()" --> H
    H -- "open tasks end as failed:<br/>the app stopped" --> B["TaskUpdated on the bus"]
```

Who talks to the Hub:

```mermaid
flowchart LR
    Talker["<b>the main tab's Talker</b>"]
    Hub["<b>Agent Hub</b><br/>tasks · focus · held"]
    Coord["<b>coordinator</b><br/>main_assistant"]
    Agent["<b>other task agent</b><br/>ITaskAgent"]
    UI["temp UI"]
    HTalker["<b>a helper tab's Talker</b><br/>one per tab"]
    Core["<b>core</b><br/>door · Callers · permissions"]
    Mod["<b>a module</b><br/>job_search · cv · task_agents"]

    Talker -- "hub.* via InvokeTool<br/>(caller: talker)" --> Hub
    Coord -- "hub.* via the core's door<br/>(caller: main_assistant)" --> Hub
    UI -- "AnswerPermission · SetFocus ·<br/>GetTaskStatus · CancelTask · ResetRequested" --> Hub
    UI -- "SetPermissionMode" --> Core
    Core -- "ReviewAccessList" --> Hub
    Hub -- "AddCardNotes ·<br/>SetPermissionMode (Manual)" --> Core
    Mod -- "StartTask · DeliverMessage ·<br/>AgentNotice · GetTaskStatus" --> Hub
    Hub -- "assign · message · cancel ·<br/>answer_permission · note · reset" --> Agent
    Agent -- "ReportTask<br/>(milestone · need · done…)" --> Hub
    Hub -- "note: milestones ·<br/>ends · focus" --> Coord
    Hub -- "TaskUpdated ·<br/>FocusChanged · FocusSuggested" --> Talker
    HTalker -- "hub.send(agent_id)<br/>its own agent" --> Hub
    Hub -- "its agent's TaskUpdated ·<br/>held items released" --> HTalker
```

**Agent talkers**: each tab has its own Talker; the Hub keeps the focus and every **!**. While you're in another tab, an agent's questions, replies (`TaskInfo.reply`) and ends (`done`, `failed`) are held (`TaskUpdated.held`) and released in `FocusChanged.released` when you open its tab, finished tasks included. `hub.send` takes an `agent_id`, so a helper tab's Talker sends to its own agent; other agents use it to message any agent, through the gate.

Flows: [task assignment](../../../../../docs/architecture/agents.md#task-assignment), [progress request](../../../../../docs/architecture/agents.md#progress-request), [clarification](../../../../../docs/architecture/agents.md#clarification), [working together](../../../../../docs/architecture/agents.md#working-together).

## Planned

Nothing is planned for this module. What this section once listed is built in other modules: the Talker's open tasks (`talker`), the Main Assistant's delegating (`hub.start`), the UI's agent tabs with the **!** (`temp_ui`) and the job agent (`job_search`).
