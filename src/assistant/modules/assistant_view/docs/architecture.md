# assistant_view: architecture

## Interface

| | |
|---|---|
| Tools · Handles · Calls · Publishes | none |
| Listens to | [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged), [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated) |

## Owns and launches

- **A new console window** running `viewer.py` (`python -m assistant.modules.assistant_view.viewer`, started with `CREATE_NEW_CONSOLE`), fed text lines on its stdin. Closing the window only stops the view; deactivating the module closes it (stdin closed, 2 s to exit, then killed). Windows only: `start` raises on another system.

## Inner workings

```mermaid
classDiagram
    direction LR
    class AssistantViewModule {
        <<module>>
        in module.py
        +start() opens the console window
        +stop() closes it
        -_on_activity(AgentActivity)
        -_on_state(AgentStateChanged)
        -_on_task(TaskUpdated)
        -_show(text) writes one line to the window
    }
    class viewer {
        <<own process>>
        in viewer.py
        +main() prints stdin to its own console
    }
    AssistantViewModule --> viewer : text lines on stdin
```

```mermaid
flowchart LR
    Core["core events"] --> Mod["AssistantViewModule"] -- "text lines (stdin)" --> Win["console window<br/>viewer.py"]
```

What each event becomes:

| Event | Line |
|-------|------|
| `AgentActivity` | `[<agent_id>] <text>` |
| `AgentStateChanged` | `--- <agent_id>: <state>` |
| `TaskUpdated` | `=== task <task_id> <kind or state>: <text>`, only when the update has a `kind`, its state is final, or its text is `started` |

`viewer.py` sets the window title, writes to its own console (`CONOUT$`, since its stdout is inherited from terminal 1) and ends when stdin closes. If the window was closed, the next write fails, the module logs "Terminal 2 was closed" and stops writing.

## Planned

Nothing specific. A core module: part of the main app.
