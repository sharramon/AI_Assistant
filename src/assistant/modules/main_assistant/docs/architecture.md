# main_assistant: architecture

## Interface

| | |
|---|---|
| Tools | none (no menu) |
| Handles | nothing: it is called through `ITaskAgent` (`assign`, `message`, `cancel`, `answer_permission`, `set_permission_mode`, `request_approval`, `note`, `reset`). The Hub calls `note` for an [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) and `reset` for a [`ResetRequested`](../../../../../docs/api/agents.md#resetrequested), both commands it handles; the core calls `set_permission_mode` for a `SetPermissionMode` (Auto only from you) |
| Uses | `AGENT_USES`: [`IModuleDoor`](../../../../../docs/api/tools.md#imoduledoor) (the core's door), [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames) (the core's Callers), [`IPageOpener`](../../../../../docs/api/modules.md#ipageopener) (its SHOW lines) |
| Calls | `AGENT_SENDS`: [`ReportTask`](../../../../../docs/api/agents.md#reporttask) (`progress`, `milestone` from its `STATUS:` lines, `reply`, `need`, `permission`, `done`, `failed`, `turn_end`), [`StartProvider`](../../../../../docs/api/control.md#startprovider) (a SHOW line with no page opener on). It sends no `ReloadModule` or `AddModule`: loading new code is a menu call (`modules.reload`, `modules.add` on the core's menu), not a last line. The [Hub's menu](../../../../../docs/api/agents.md#the-hubs-menu) and every other menu through the core's door. As the reviewer (`[core.permissions] reviewer`), it gets the access-list review as a normal task from the Hub |
| Publishes | `AGENT_PUBLISHES`: [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged) |
| Listens to | `AGENT_LISTENS`: [`ModuleStateChanged`](../../../../../docs/api/control.md#modulestatechanged) |

## Owns and launches

- **A `claude -p` process** per task (`fresh_sessions`), through the shared [`SessionTaskAgent`](../../../../../docs/api/infra.md#sessiontaskagent) and [`ClaudeSession`](../../../../../docs/api/infra.md#claudesession). The first one starts with the module (`ProfileAgent(..., start_session=True)`) and the last stops with it.
- **Its transcript** in the launch's log folder (`transcript`, `main_assistant.jsonl`).
- **Its setup** through the shared [`ProfileAgent`](../../../../../docs/api/infra.md#profileagent) (like every big agent) and its [`AgentProfile`](../../../../../docs/api/infra.md#agentprofile): folders (`write_folders`, for the Hub's folder check), rules, command line, and the prompt. The prompt is `worker_prompt()` (`WORKER_PROMPT` with the module folders named from `module_roots`) plus `COORDINATOR_BLOCK`, the coordinator's half of the shared block, passed as `role_block`. Its id `main_assistant` is claimed in the core's Callers (`IAgentNames`) on start ([agent names](../../../../../docs/architecture/agents.md#agent-names)); as its module's own id, it's allowed.
- **Launching helpers:** `COORDINATOR_BLOCK` tells it to use `agents.kinds` / `agents.launch` / `agents.close` on `task_agents`' menu, only when you asked for a helper, naming it from the task. `agents.launch` puts the question to you as the permission card on its task (`request_approval`); it ends its turn and gets the outcome as its next message ([launching a helper](../../../../../docs/architecture/agents.md#launching-a-helper)).
- **The module door** in each new session: `IModuleDoor.mcp_config("main_assistant")`, read at each session start (`ProfileAgent.door`), becomes `--mcp-config`. Its tools `list_modules` and `show_menu` are allowed; `use_item` asks with the card in Manual. The prompt tells it to use them. `door = false` in its config turns it off. The door is the core's, opened before any module starts, so its first session has it too.
- **A reload** waits while it has a task (`busy`: "working on a task"). It hands nothing over: the new copy starts clean.

## Inner workings

```mermaid
classDiagram
    direction LR
    class MainAssistantModule {
        module.py
        +manifest: provides ITaskAgent
        +init(ctx)
        +start()
        +stop()
        +busy() str
    }
    class AgentKit {
        infra/agent_kit.py
        +add(agent) ProfileAgent
        +stop()
    }
    class ProfileAgent {
        infra/profile_agent.py
        +session: ClaudeSession
        +agent: SessionTaskAgent
        +door() dict
        +start()
        +stop()
    }
    class AgentProfile {
        infra/agent_profile.py
        +from_config(agent_id, config, role_block)
        +command(prompt, mode, door)
        +write_folders
    }
    class SessionTaskAgent {
        infra/session_agent.py
        implements ITaskAgent
        +has_task
    }
    class ClaudeSession {
        one claude -p process
    }
    class worker_prompt {
        <<function>>
        WORKER_PROMPT + module folders
    }
    class COORDINATOR_BLOCK {
        <<text>>
        hub.* and agents.* items
    }
    MainAssistantModule *-- AgentKit
    AgentKit o-- ProfileAgent : the one worker
    MainAssistantModule ..> worker_prompt
    MainAssistantModule ..> COORDINATOR_BLOCK : role_block
    ProfileAgent *-- AgentProfile
    ProfileAgent *-- SessionTaskAgent
    ProfileAgent *-- ClaudeSession
    SessionTaskAgent --> ClaudeSession
```

```mermaid
flowchart LR
    Hub["<b>Agent Hub</b>"]
    STA["SessionTaskAgent<br/>task · handoffs · mode"]
    Claude["claude -p<br/>built for Manual or Auto"]
    Door["the core's door<br/>list_modules · show_menu · use_item"]
    Out["AgentActivity · SessionUsage ·<br/>AgentStateChanged · PermissionModeChanged"]

    Hub -- "ITaskAgent.assign / message / note / reset" --> STA
    STA --> Claude
    Claude -- "stream events" --> STA
    Claude -- "MCP" --> Door
    STA -- ReportTask --> Hub
    STA --> Out
```

Each session's command line and prompt are built for the permission mode at that moment (`build_command`, through `AgentProfile.command`): Manual at every launch, Auto only from the UI button. A `HANDOFF:` line starts a fresh session from a note ([fresh sessions and handoffs](../../../../../docs/agents/runtime.md#fresh-sessions-and-handoffs)). After changing a module's code it calls `modules.reload` or `modules.add` through the door as its last step: you are asked on a confirm card, in Auto too, and the outcome reaches it as a note with a later message ([loading new code](../../../../../docs/agents/runtime.md#loading-new-code)). `WORKER_PROMPT` says so. A `<<SHOW: …>>` line opens the page through the page-opener slot (`show_page`, `IPageOpener`).

## Planned

Nothing is planned for this module. What this section once listed is built: it reaches module tools through the directory and menu (the core's door), and module control is on the core's menu (`modules.*`), where the risky items ask you first.
