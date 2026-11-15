# task_agents: architecture

## Interface

| | |
|---|---|
| Tools | `agents.kinds` (the kinds of helper, each with a free name, and the helpers running), `agents.launch(name, task="", kind="helper")` (from an agent: propose a helper for one task, which needs the task; you get a card, and it starts only if you allow it. From you, the temp UI's **+**: opens it with no launch card, the task optional), `agents.close(agent_id)` (close a launched helper with no task, and free its name) |
| Handles | nothing: each helper is called through `ITaskAgent` |
| Calls | [`ctx.permissions.request_set`](../../../../../docs/api/modules.md#modulecontextpermissions) per kind (through [`request_access`](../../../../../docs/api/infra.md#agent_access)); [`ReportTask`](../../../../../docs/api/agents.md#reporttask) (`milestone` from `STATUS:` lines, `need`, `permission`, `done`, ...); [`StartTask`](../../../../../docs/api/agents.md#starttask) (a launched helper's task, as the caller's child) and [`GetTaskStatus`](../../../../../docs/api/agents.md#gettaskstatus) (the caller's open task); [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames), the core's Callers (`check` at launch, `taken` for free names, `is_you` for the caller, `claim` / `release` through `ProfileAgent`); [`request_approval`](../../../../../docs/api/agents.md#itaskagentrequest_approval) on the caller of `agents.launch`; the [Hub's menu](../../../../../docs/api/agents.md#the-hubs-menu) through the core's door, under each helper's own id |
| Publishes | [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged) (also with `change` `"opened"` or `"closed"` for a helper), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged) |
| Listens to | [`ModuleStateChanged`](../../../../../docs/api/control.md#modulestatechanged), [`PermissionChanged`](../../../../../docs/api/messaging.md#permissionchanged) (a kind's new grant). A helper's reset is the `ResetRequested` command, which the Hub handles by calling the helper's `ITaskAgent.reset` |

## Owns and launches

```mermaid
classDiagram
    direction LR
    class TaskAgentsModule {
        module.py
        +kinds_item() agents.kinds
        +launch_item(name, task, kind) agents.launch
        +close_item(agent_id) agents.close
        +busy() str
        -_agents: autostarted
        -_launched: name to kind and agent
        -_opening: your opens in the background
        -_open_for_you(name, kind, task)
        -_launch(name, kind, task, parent_task_id)
        -_build(agent_id, kind, config)
        -_on_grant(kind, granted)
    }
    class AgentKit {
        infra/agent_kit.py
        +add(agent)
        +take_back(agent)
        +stop()
    }
    class ProfileAgent {
        infra/profile_agent.py
        AgentProfile + ClaudeSession + SessionTaskAgent
        +start() claims its id
        +set_access(config)
        +busy()
    }
    class kind_configs {
        <<function>>
        each kind's full config
    }
    class instances {
        <<function>>
        kind, kind_2, ... at autostart
    }
    class launched_config {
        <<function>>
        workspace/name, own transcript
    }
    class request_access {
        <<infra function>>
        one card per kind
    }
    TaskAgentsModule *-- AgentKit
    AgentKit o-- ProfileAgent : every helper
    TaskAgentsModule ..> kind_configs : init
    TaskAgentsModule ..> instances : start, _on_grant
    TaskAgentsModule ..> launched_config : _launch, _on_grant
    TaskAgentsModule ..> request_access : start, _launch
```

```mermaid
sequenceDiagram
    participant A as asking agent (Main Assistant)
    participant T as TaskAgentsModule
    participant C as core (Callers, permissions)
    participant Y as You
    participant H as Agent Hub
    A->>T: agents.launch(name, task, kind) through the door
    T->>C: IAgentNames.check(name), is_you(caller)
    T->>H: GetTaskStatus (the caller's open task)
    T->>A: request_approval(action, run): the card on its task
    T-->>A: "Asked the user to allow name. End your turn now"
    Y->>A: Allow (the run starts)
    T->>C: request_access(subject = kind, wait = True)
    T->>T: _build, AgentKit.add, agent.start() claims the name
    T-->>H: AgentStateChanged(change = "opened")
    T->>H: StartTask(text, agent_id = name, parent_task_id)
    T-->>A: the outcome, as its next message
```

- **Kinds, not agents:** each `[agents.<kind>]` section of the module's `module.toml` (`helper`, `rezi`), or `[modules.task_agents.agents.<kind>]` in the app's config (which adds a kind, or changes keys of a shipped one), is a kind of helper (its prompt, access and workspace). `kind_configs` puts the module's top-level keys under each kind as defaults, without `agents`, `needs` and `packages`. A helper is a [`ProfileAgent`](../../../../../docs/api/infra.md#profileagent) (an `AgentProfile`, a `ClaudeSession` and a `SessionTaskAgent`). Its `claude` process starts on its first task, a fresh one per task. Its prompt is `HELPER_PROMPT` with the kind's `prompt` (its role) and the helper's half of the shared block (`STATUS:` for the coordinator, `NEED:` for you).
- **Launched by name:** `agents.launch(name, task, kind)` checks the kind, the name (`IAgentNames.check`, or [`check_agent_id`](../../../../../docs/api/infra.md#agent_names) in a bare context with no core) and that the caller is an agent with an open task. The Talker, or a caller with no task, is refused with "hand it to the Main Assistant". Then it asks the caller to put it to you ([`request_approval`](../../../../../docs/api/agents.md#itaskagentrequest_approval)): the permission card. On Allow it asks for the kind's access list inside that approved run (`request_access(subject=kind, wait=True)`; a saved grant answers at once, otherwise it waits for the card, and Deny fails the launch). Then it builds the helper in `<kind workspace>/<name>` (`launched_config`: it reads the kind's workspace, transcript `<name>.jsonl`), provides it, starts it (which claims its name), and sends `StartTask` with the caller's task as parent, so the Hub's cap and folder check apply. The outcome reaches the caller as its next message. Deny or no answer: nothing is built.
- **Opened by you** (the temp UI's **+**; caller `temp_ui`, which the core's Callers counts as you: `IAgentNames.is_you`, from `[core.permissions] you`; the module keeps no list of its own): no open task and no launch card are needed, and the task is optional. The kind and name are checked at once; the access card and the build run in the background (`_open_for_you`; `busy` says "opening …" meanwhile), so the call returns at once. A failure after that is logged. With no task the helper is idle until your first message to its tab; with one, the task is your own (no parent). Either way `AgentStateChanged` is published once it's provided, so UIs add its tab. `agents.kinds` gives each kind's `free_name` ([`free_agent_id`](../../../../../docs/api/infra.md#agent_names) over the taken names).
- **Closing:** `agents.close(agent_id)` stops a launched helper that has no task, frees its name and takes it back (`AgentKit.take_back`, which uses [`ctx.withdraw`](../../../../../docs/api/modules.md#modulecontextwithdraw)). Then it publishes `AgentStateChanged` for it, as a launch does, so the helper's tab's Talker closes at once and the usage tally marks its rows closed. A launch that fails after providing its helper is taken back the same way.
- **Autostart:** a kind with `autostart = true` starts at launch. `instances = N` gives `<kind>`, `<kind>_2`, ...; with more than one, each writes only `<workspace>/<its id>` and reads the rest, so the Hub's folder check lets them run together.
- **Access per kind:** a grant is saved per kind, so `helper_2` and every launched helper share `helper`'s. On start, every autostart kind's list is asked for at once. While any card waits, the start ends with one `AccessPending` naming them, and your Allow turns the module on. The helpers are then built from each kind's granted config (`instances(kind, config)`).
- **Grants live:** it listens to `PermissionChanged` for every kind ([`watch_grant`](../../../../../docs/api/infra.md#agent_access), handled by `_on_grant`). A kind's new grant reaches all its helpers through `set_access`: autostarted ones get `instances(kind, base)[id]`, launched ones `launched_config(name, base)`, the same function a launch uses (its own sub-folder, the kind's workspace read-only, its transcript). Each helper is built with `subject=kind`, so it may ask with `permissions.request`.
- **Names:** the core's rules ([agent names](../../../../../docs/architecture/agents.md#agent-names), [`check_agent_id`](../../../../../docs/api/infra.md#agent_names)); claims live in the core's Callers. A taken or reserved name is refused, and the refusal names a free one.

Launched helpers end with the module. A reload restarts every helper in it, so it waits while any of them has a task or one is opening. A big agent with code of its own (a menu, workers) is bundled with its own module instead, on the same `ProfileAgent`; `job_search` and `cv` do that.
