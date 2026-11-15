# echo_orchestrator: architecture

## Interface

| | |
|---|---|
| Menu | `echo.say(text)`: `ok("Echo: <text>")`, the smallest example of a menu ([Tools](tools.md)) |
| Handles | nothing |
| Calls | [`ListModules`](../../../../../docs/api/control.md#listmodules) and [`GetMenu`](../../../../../docs/api/control.md#getmenu) for `/tools`: every active module's menu and the core's (`core`), plus any module that provides `IToolProvider` itself (`get_all`). Menus aren't in the container, so the directory is the way to list them |
| Publishes | [`ResponseReady`](../../../../../docs/api/messaging.md#responseready) |
| Listens to | [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived) |

## Owns and launches

Nothing.

## Inner workings

Everything is in `module.py`.

```mermaid
classDiagram
    class EchoOrchestrator {
        <<module>>
        in module.py
        +menu: one item, echo.say
        +say(text) Result
        -_on_input(InputReceived)
        -_tool_names() list
    }
```

```mermaid
flowchart LR
    In["InputReceived"] --> On["EchoOrchestrator._on_input"]
    On -- "any text: Echo: text" --> Out["ResponseReady"]
    On -- "/tools" --> Names["_tool_names"]
    Names -- "ListModules · GetMenu (each active module, then core)" --> Core["core"]
    Names --> Out
```

- **The reply** carries the input's `conversation_id` and its id as `correlation_id`.
- **`/tools`** answers `Tools: a, b, ...` or `No tools available.`. The names come first from every `IToolProvider` in the container, then from the menu of each module `ListModules` reports as active, then from the core's menu.

## Planned

Nothing specific.
