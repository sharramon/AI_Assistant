# Core host

The application core (`src/assistant/core/`): the host, its lifecycle, the six parts every call and card passes through, and how modules talk through it. For where it sits in the whole system, see the [overview](README.md). Commands, events and results in detail are on [communication](communication.md); cards and modes on [permissions](permissions.md); module folders, `needs` and the three core-line rules on [modules](modules.md). Signatures: the API pages for the [core host](../api/core.md), [modules](../api/modules.md), [messaging](../api/messaging.md) and [tools](../api/tools.md).

## Responsibility

The core controls communication and lifecycle: it checks which modules can run together, starts and stops them in dependency order, routes commands, delivers events, resolves contracts, and gates every tool call. It has eight ports: lifecycle, commands, events, contracts, the directory with the agents' door, permissions, [Callers](#callers), and the store (`ctx.store`): a module's small state across a restart.

Inside, six parts carry every call and every card (the D numbers are the [decisions](decisions.md) behind them):

| Part | What it does | Code |
|------|--------------|------|
| D1 [Module door](#the-module-door) | The agents' one MCP door: list modules, show a menu, use an item; proves the caller by its token | `door.py`, `infra/mcp_door.py` |
| D2 [Callers](#callers) | Agent names, each agent's permission mode, who is "you" | `callers.py` |
| D3 Router | One handler per command type; the sender stamped, `sends` strict, control commands only from you ([who may send what](communication.md#who-sent-it-and-what-may-control)) | `router.py`, `context.py` |
| D4 [One gate](#the-ask-first-gate) | `dispatch_tool`, the handler of every `InvokeTool`: finds the item, checks it, asks you first for an item marked `ask` | `tools.py` |
| D5 Bus | Events to every listener, each on its own queue; events only notify, never control | `bus.py` |
| D6 Permissions handler | Access lists, grants, confirm cards; always on | `permissions/` |

**The permissions handler is part of the core** (`core/permissions/`), so no module or agent can turn it off or reload it. It uses only the core's generic parts (the router's `send`, the bus's `publish`, the container's `get_one`, the Callers port's modes) and the shared contracts, and imports no module; which agent reviews and who is "you" come from config. Each module's `ctx.permissions` is a `PermissionsPort` bound to its id. Design: [permissions](permissions.md#part-of-the-core).

**The store port** (`core/store.py`, `App.state`): each module's `ctx.store` is a `StorePort` bound to its id, so a module reaches only its own state. `save(state)` takes a dict of plain JSON values, `load()` gives the last one back (or nothing), `clear()` forgets it. One `StateStore` serves the whole app: one file per module, `<module id>.json` in `[core] state_dir`, written whole through a temp file (`infra`'s `versioned.save`, which calls `write_atomic`). A file that can't be read, was written by a newer version or names another module is logged, moved to `<module id>.json.bad` and read as nothing. A failed write is logged, never raised. The code has no default folder: with no `state_dir` the state is kept in memory only, and `data/state` is what `config/default.toml` ships. Removing a module, with `purge` too, leaves its state file. The Agent Hub is the one user today.

**The Agent Hub does agent coordination only** (the task board, the focus, held questions, message delivery). The door, the agent names and the modes are the core's, so they work with the Hub off ([agents](agents.md)).

The core is **not** responsible for any capability: no input, output, AI or tool logic, and it never imports anything from `assistant.modules`. It never starts an agent's task either: the access-list review is asked of a listener ([the review](#the-access-list-review)). No code names a concrete module to start it: the composition root, `src/assistant/__main__.py`, finds the modules by folder (`find_modules`), and `modules.enabled` in config says which start.

## How modules talk through the core

[![How modules talk through the core: a tool call, a command and an event, each through the core](img/modules-talk.svg)](img/modules-talk.svg)

Three ways one module reaches another, each through the core. Teal T1 to T4: a tool call. Grey C1 to C3: a command. Blue E1, E2: an event. Dashed with a hollow head: the answer coming back. Red ✗: never. Boxes: grey is the core, a core module or an agent; dashed is an add-on.

- **T, a tool call** ("do this and tell me the result"). job_search runs `ctx.send(InvokeTool(name="cv.task", args=…))` (T1). An agent does the same through the door D1, which proves the caller by its token. The send is checked (`InvokeTool` is in job_search's `sends`), `job_search` is stamped as the caller, and the router hands it to the one handler for `InvokeTool`: the gate D4 (T2). The gate finds the one module offering `cv.task`, starts the module first if it's off and has `start_on_use`, checks the arguments and the item's callers, asks you on a card if the item asks, and calls cv's item (T3). The `Result` goes back the same way (T4).
- **C, a command** (one message to the one module that handles it). job_search runs `ctx.send(DeliverMessage(…))` (C1). The send is checked and stamped, and the router passes it to the one handler registered for its type (C2): the Agent Hub's, which it registered in `init` with `ctx.handle(DeliverMessage, …)` and lists in its manifest's `handles`. The `Result` goes back to the sender (C3).
- **E, an event** ("this happened", to whoever listens). voice_notes calls `ctx.subscribe(VoiceTranscript, …)` in its `init` and lists it in `listens`; job_search calls `ctx.subscribe_named("cv.job_finished", …)` and lists it in `listens_named`. voice_in calls `ctx.publish(VoiceTranscript(…))` (E1); cv calls `ctx.publish_named("cv.job_finished", data)`, whose name starts with cv's own id and whose data is plain JSON. The bus returns at once and gives every listener its own copy, on its own worker and queue (E2). The publisher gets nothing back; for a reply, the replying module publishes its own event with the same correlation id.

**Good to know:**
- The router box in the picture also holds the module's own checks: `sends`, the stamp and the control table run in the module's context (`ScopedContext.send`) before the router; the router delivers and stamps `core` on a send with no sender.
- The door sends `InvokeTool` through the router, not straight to the gate (`DoorServer.call` uses the router's `send`), so agents and module code share one path: router, then gate. The picture below draws it short, as door → gate.
- Listening is loose: a subscription or named event the manifest doesn't list still works and is logged once. `sends`, the typed `publishes`, `handles` and `provides` are strict ([communication](communication.md#who-sent-it-and-what-may-control)).

## Inside the core

[![Inside the core: who calls in, the core's six parts, and the modules](img/core-inside.svg)](img/core-inside.svg)

Who calls in (left), the six parts D1 to D6 (middle), and the modules (right). Every tool call goes door → gate → the module's item, and an item that asks shows you a card. Teal marks a part that checks; blue is you and where you see things (temp_ui). Arrows: tool call, command through the router, event on the bus; a permission question is solid with a filled head, an answer dashed with a hollow head.

| # | From → to | What travels | What is checked |
|---|-----------|--------------|-----------------|
| 1 | Every agent → door D1 → gate D4 | tool call (`use_item` becomes `InvokeTool`) | the caller is proved by its token; no module may name another; the item's `callers` and argument schema; an item that asks asks (7, 8). The agent's own Claude Code asks stay on its side |
| 2 | Gate → any module's item: the Hub's `hub.*`, an add-on's, or the core menu's | tool call | the same gate whether the call comes from an agent or a module's code |
| 3 | temp_ui, Talker → router | commands: your card answers, `SetPermissionMode` | sender stamped; control commands only from a "you" caller; `SetPermissionMode` is handled by the core with Callers |
| 4 | Helper → router → Hub | a STATUS line → `ReportTask` (a milestone) → the coordinator's next turn | sender stamped, so a report is only about the sender's own task |
| 5 | Router ⇄ modules | each command to the one handler registered for it; a module's own sends come in here | `handles` and `sends` strict. An add-on calling another add-on's tool: in at 5, router → gate, out at 2 |
| 6 | Bus ↔ modules | events (`TaskUpdated`, `AgentActivity`, `PermissionRequested` …) | typed `publishes` strict; events only notify. Reset, shutdown and agent notices are commands |
| 7 | Gate → permissions handler | question: "may it?" for an item that asks | asked once, from an agent or a module's code |
| 8 | Permissions handler → gate | answer: the step's result, or "asked on a card" | an `ask="risky"` item for a caller in Auto runs with no card; an `ask="always"` item cards in Auto too (≠1); the gate doesn't wait (≠2) |
| 9, 10 | Permissions handler ⇄ Callers | the caller's mode: Manual or Auto | read in the core, so it works with the Hub off; Auto is set only by "you" |
| 11 | Permissions handler → bus | `PermissionRequested`: the card | publishes strict |
| 12 | Router → permissions handler | your answer, `AnswerPermissionRequest`, sent along 3 | sender stamped; only from a "you" caller or a relay (≠4) |
| 13 | Bus → temp_ui and the Talker | the card reaches you; `PermissionChanged` closes it | temp_ui shows it with buttons; the Talker reads it to you |
| P7 | Module agent's start → permissions handler | its access card: its workspace and the write grant on its own module folder | shown and answered like any card (11, 13, 3, 12); the agent then calls the app through the same door and gate (1, 2) |

**Good to know:**
- **≠1** The core menu's risky items (`modules.add`, `remove`, `reload`, and `off` with dependents) are `ask="always"`: they card even for a caller in Auto. Only a `you` caller runs them at once.
- **≠2** The gate doesn't wait for your answer: it answers "Asked the user on a card" at once, and after your Allow the permissions handler runs the step itself. Why: the router's timeout would cut a waiting call.
- **≠3** The access-list review is a task the Agent Hub starts; its notes come back onto the card by `AddCardNotes` ([the review](#the-access-list-review)).
- **≠4** The Talker is a relay (`[core.permissions] relays`), so it may send card answers too. They count only on your turn: the Talker passes an ALLOW / DENY on only in a turn your message started, for a card that was already open when the message arrived ([permissions](permissions.md#two-card-roads)).
- **≠5** `modules.off` without `with_dependents` shows no card, and the core menu sends every control command as `core`, so an agent's `modules.off` isn't held to "control commands only from you".
- **≠6** The gate starts an off `start_on_use` module before it checks the item's `callers`, so a caller who may not use the item can still switch the module on.

## Structure

```mermaid
classDiagram
    direction LR
    class App {
        +router: CommandRouter
        +bus: EventBus
        +container: Container
        +menus: MenuTable
        +state: StateStore
        +counters: Counters
        +trace: Trace or None
        +callers: Callers
        +door: CoreDoor
        +permissions: PermissionsHandler
        +core_menu: CoreMenu
        +generated: GeneratedFiles
        +logs: SessionLogs
        +restart_requested: bool
        +PUBLISHES
        +run()
        +start()
        +stop()
        +request_shutdown()
        +core_specs() list~ToolSpec~
        +offers() dict
        -_handlers: command type to handler
        -_make_context(manifest, handover) ScopedContext
        -_config_of(module_id) dict
    }
    class LifecycleManager {
        +start()
        +stop()
        +modules() list~ModuleInfo~
        +module_class(module_id) type
        +menu(module_id) Menu
        +activate(module_id) Result
        +deactivate(module_id, with_dependents) Result
        +reload(module_id, now, idle_timeout) Result
        +add(package, activate) Result
        +remove(module_id) Result
    }
    class CommandRouter {
        +register(type, handler)
        +unregister(type, handler)
        +send(command, timeout) Result
        +cancel(correlation_id) int
        +cancel_all() int
        +hold()
    }
    class EventBus {
        +subscribe(type, handler, owner) Subscription
        +unsubscribe(sub)
        +publish(event, publisher)
        +close()
    }
    class Subscription {
        +event_type
        +owner
        +task (one worker)
        +offer(event) bool
        -_queue (bounded)
    }
    class Container {
        +provide(contract, impl, owner)
        +remove(contract, impl, owner)
        +remove_owner(owner)
        +get_all(contract) list
        +get_one(contract)
    }
    class Callers {
        <<implements IAgentNames>>
        +you: tuple
        +relays: tuple
        +claims: agent id to module
        +modes: agent id to mode
        +check(agent_id, owner) str
        +claim(agent_id, owner) Result
        +release(agent_id, owner)
        +taken() dict
        +mode(agent_id) PermissionMode
        +set_mode(agent_id, mode)
        +is_you(caller) bool
        +may_set_auto(sender) bool
    }
    class CoreDoor {
        <<implements IModuleDoor>>
        +server: DoorServer
        +mcp_config(caller) dict
        +may_ask(module_id, caller) bool
        +for_module(module_id) ModuleDoor
    }
    class ModuleDoor {
        <<implements IModuleDoor>>
        +module_id
        +mcp_config(caller) dict
    }
    class DoorServer {
        in infra.mcp_door
        +url
        +start()
        +stop()
        +mcp_config(caller) dict
        +call(tool, arguments, caller)
    }
    class MenuTable {
        +add(tools)
        +remove(tools)
        +all() list~MenuTools~
    }
    class MenuTools {
        <<implements IToolProvider>>
        +tools() list~ToolSpec~
        +invoke(name, args) Result
        +invoke_as(name, args, caller) Result
        +item(name) MenuItem
    }
    class CoreMenu {
        +menu: Menu (modules.*)
        +list_modules() / get_menu() / docs() / stats()
        +on() / off() / reload() / add() / remove()
        +reload(module_id, now, caller) refuses now on its own module
        -_owner_of(agent_id) the module that claimed the name
    }
    class ScopedContext {
        <<implements ModuleContext>>
        +module_id, config, log, logs, permissions, store, handover
        +subscribe() / subscribe_named() / unsubscribe()
        +publish() / publish_named()
        +handle(type, handler)
        +send(command, timeout) Result
        +cancel(correlation_id) int
        +provide() / withdraw()
        +get_one() / get_all()
        +link_menu(module)
        +close()
    }
    class PermissionsHandler {
        +confirm() / request_set() / ask()
        +answer() / add_notes()
        +close()
    }
    class PermissionsPort {
        <<implements ModulePermissions>>
        +module_id
    }
    class GeneratedFiles {
        +write()
        +write_stats()
        +stats() dict
        +contents() dict
    }
    class StateStore {
        in store.py
        +folder: Path or None
        +from_config(state_dir) StateStore
        +path(module_id) Path
        +load(module_id) dict
        +save(module_id, state)
        +clear(module_id)
    }
    class StorePort {
        in store.py
        +module_id
        +load() dict
        +save(state)
        +clear()
    }
    class ModuleStore {
        <<contract>>
        +load() dict
        +save(state)
        +clear()
    }
    class Counters {
        in counters.py
        +since
        +zero(names)
        +add(name, by)
        +get(name) int
        +report() dict
    }
    class Trace {
        in trace.py
        +command(command, status, ms)
        +event(event, publisher, offered, dropped)
    }
    class write_atomic {
        <<function>>
        in infra.files
    }
    class SessionLogs {
        <<implements ModuleLogs>>
        +folder() Path
        +sink(name)
    }
    class resolve_modules {
        <<function>>
        in registry.py
    }
    class dispatch_tool {
        <<function>>
        in tools.py
    }

    App --> resolve_modules : validates at construction
    App *-- LifecycleManager
    App *-- CommandRouter
    App *-- EventBus
    App *-- Container
    App *-- Callers
    App *-- CoreDoor
    App *-- MenuTable
    App *-- PermissionsHandler
    App *-- CoreMenu
    App *-- GeneratedFiles
    App *-- SessionLogs
    App --> StateStore : state
    App *-- Counters
    App o-- Trace : only with core.trace
    App ..> dispatch_tool : handles InvokeTool
    App ..> LifecycleManager : handles the control commands
    App ..> ScopedContext : _make_context builds it
    CoreDoor *-- DoorServer
    CoreDoor --> Callers : claims
    CoreDoor ..> ModuleDoor : for_module
    DoorServer --> CommandRouter : ListModules, GetMenu, InvokeTool
    dispatch_tool --> MenuTable : finds the item
    dispatch_tool --> Container : IToolProvider providers
    dispatch_tool ..> PermissionsHandler : confirm (items marked ask)
    MenuTable o-- MenuTools
    CoreMenu --> CommandRouter : sends the control commands
    CoreMenu --> Counters : report
    CoreMenu --> Callers : owner_of reads the claims
    CommandRouter --> Counters : commands by status
    CommandRouter ..> Trace : one line per command
    EventBus --> Counters : published, dropped, handler timeouts and errors
    EventBus ..> Trace : one line per event
    Trace --> SessionLogs : sink trace.jsonl
    PermissionsHandler --> Counters : cards
    PermissionsHandler --> CommandRouter : send
    PermissionsHandler --> EventBus : publish
    PermissionsHandler --> Callers : mode_of
    PermissionsPort --> PermissionsHandler : forwards with the module id
    LifecycleManager --> ScopedContext : one per module (make_context)
    ScopedContext --> CommandRouter
    ScopedContext --> EventBus
    ScopedContext --> Container
    ScopedContext --> MenuTable : links its menu
    ScopedContext *-- PermissionsPort
    ScopedContext --> StorePort : store
    StorePort --> StateStore : forwards with the module id
    StorePort ..|> ModuleStore
    StateStore ..> write_atomic : through infra.versioned
    ScopedContext ..> CoreDoor : get_one(IModuleDoor) gives a ModuleDoor
    GeneratedFiles --> LifecycleManager : reads modules and menus
    GeneratedFiles --> Counters : report
    EventBus *-- Subscription
```

| File | Contents |
|------|----------|
| `__init__.py` | Exports `App`, `StartupError`, `LoadError`, `find_modules`, `configured_module_folders`, `add_app_folders` |
| `app.py` | `App`: builds the parts, owns startup and shutdown order; handles `InvokeTool` (the gate), `ListModules`, `GetMenu`, `StartProvider`, the control commands, `ShutdownRequested`, `SetPermissionMode`, `AnswerPermissionRequest` and `AddCardNotes`; `offers()` says what the core handles, provides, has on its menu and publishes |
| `registry.py` | `resolve_modules`, `StartupError`: selection and dependency validation |
| `lifecycle.py` | `LifecycleManager`: init / start / stop at startup and shutdown, runtime activate / deactivate / reload / add / remove, module states, failure handling |
| `loader.py` | Finding modules by folder (`find_modules`, `find_module_class`, `check_folder`), the outside module folders (`configured_module_folders`, `add_module_folders`), the `app/` folders (`add_app_folders`), a module's folder and `module.toml` (`module_folder`, `module_defaults`, `apply_module_toml`), fresh import and rollback (`check_reloadable`, `drop`, `import_fresh`, `restore`), the contracts version a module asks for (`CONTRACTS_KEY`, `check_contracts`, `NeedsNewerContracts`), `LoadError` |
| `context.py` | `ScopedContext`: a module's handle on the core, tracks what it registered; stamps `sent_by`, checks `sends`, `publishes` and `handles`, and the `CONTROL` table |
| `router.py` | `CommandRouter`: commands, results, timeouts, cancellation, holding sends during a reload; counts every outcome; writes a trace line when given a `Trace` |
| `bus.py` | `EventBus`, `Subscription`: event delivery; counts every outcome; writes a trace line when given a `Trace` |
| `counters.py` | `Counters`: the core's counts since the app started |
| `trace.py` | `Trace`, `TRACE_FILE`: the launch's trace |
| `store.py` | `StateStore`, `StorePort`: the store port, each module's `ctx.store` |
| `container.py` | `Container`, `is_shared_contract`, `allows_another`: DI restricted to shared contracts, and the single-provider rule |
| `callers.py` | `Callers`: agent names and claims, permission modes, `you` and `relays`; `RESERVED_AGENT_IDS` |
| `door.py` | `CoreDoor`, `ModuleDoor`, `CORE_LINE`: the agents' module door |
| `tools.py` | `MenuTools` (a module's menu as a tool provider), `MenuTable` (the menus, core-private), `dispatch_tool` (the `InvokeTool` handler and the one gate), `module_off_text` |
| `directory.py` | `CoreMenu`: the core's own menu (`modules.*`, with `modules.stats`); `CORE_ID` (`"core"`) |
| `generated.py` | `GeneratedFiles`: the [generated files](#generated-files) |
| `logs.py` | `SessionLogs`: each module's `ctx.logs` |
| `permissions/` | The permissions handler: `PermissionsHandler`, `Card`, `CardAction` (`handler.py`: access lists, grant and revoke cards, confirm cards before risky steps, one-item `message` cards through `kind_of` / `granted` / `ask`, Allow once or Always, a review's notes through `add_notes`), `PermissionsPort` (`port.py`, each module's `ctx.permissions`), `PermissionsMenu` (`menu.py`, `permissions.*`), the saved grants (`store.py`: `Grant`, `GrantStore`) and the guardrails (`rules.py`: `PROTECTED`, `refusals`, `rule_warnings`). In the protected zone |

Modules only ever see the `ModuleContext` interface (defined in `assistant.contracts`), never `App` or these classes.

## Lifecycle

```mermaid
flowchart TD
    L["__main__.run_app(): load_config(), a LogSession, setup_logging()"] --> M
    M["add_module_folders()<br/>[core] module_folders on the modules package's path<br/>(none by default; an id in two folders: Startup failed)"] --> P
    P["add_app_folders()<br/>every module's app/ folder on the import path"] --> S
    S["find_modules()<br/>one module per folder in src/assistant/modules/<br/>and in each outside module folder"] --> A["App(modules, config, load_config, logs)"]
    A --> B["resolve_modules<br/>select modules.enabled and what they need, validate graph"]
    B -- invalid --> X["StartupError: Startup failed, exit code 1, nothing runs"]
    B --> C["App.start(): register the core's handlers<br/>(InvokeTool, ListModules, GetMenu, StartProvider,<br/>control, ShutdownRequested, SetPermissionMode,<br/>AnswerPermissionRequest, AddCardNotes);<br/>link the core's menus; provide IAgentNames and IModuleDoor"]
    C --> O["open the module door (DoorServer.start)"]
    O --> D["LifecycleManager.start(): init(ctx) each module,<br/>in dependency order, then link its menu"]
    D --> E["start() each module, same order"]
    E --> W["write generated/"]
    W --> F[Running]
    F -- "ShutdownRequested / request_shutdown() / Ctrl+C" --> G["App.stop(): cancel all in-flight commands,<br/>close the permissions handler (open cards: denied)"]
    G --> H["stop() each active module, reverse order,<br/>then ctx.close() removes its registrations"]
    H --> I["Close the door, unregister the handlers,<br/>take back the core's contracts and menus, close the bus,<br/>write stats.json once more"]
    I --> J["LogSession.finish()"]
    J -- "ShutdownRequested(restart=True)" --> R["exit code 75: the launcher<br/>starts a new app process"]
```

**Companion apps on the path.** A module's companion app lives in its folder as `app/<its package>/` (`cv/app/cv_tool/`); `app/` is no package, so the app keeps its own import name and never imports the module. Before importing any module, `find_modules` puts every module's `app/` folder on `sys.path` ([`add_app_folders`](../api/core.md#loader), found by folder, no names), and so do a reload and `AddModule` (`import_fresh`) and the test setup (the root `conftest.py`). `CompanionApp` launches the app with that folder first on `PYTHONPATH` ([`launch_env`](../api/app_kit.md#companionapp)). A new `app/` folder is found without a restart; an app already running keeps the path it started with.

**Module folders outside the repo.** `[core] module_folders` (absolute folders, `[]` by default) names more folders holding module folders. At startup `find_modules` appends them to the `assistant.modules` package's path, after the repo's ([`add_module_folders`](../api/core.md#loader)), so a module there keeps its import name and is found, started and reached the same way. A module id in two folders stops the startup, never shadowed. That check runs only at startup: a module loaded later with `AddModule` isn't checked for a twin. Changing the list needs a restart. How it works and its known gaps: [modules](modules.md).

**Shutdown is a command.** `ShutdownRequested` is a command the core handles, so it has one handler and a known sender ([decisions](decisions.md)). Only modules that list it in `sends` can send it: `console_io` (its `exit` line) and the Talker's restart. The core logs who sent it (`sent_by`).

**Restart.** `python -m assistant` is a small launcher (`__main__.launch`). It runs the app as a child process in the same console and starts it again whenever the app exits with `core.restart_exit_code` (75). The app exits with 75 after a `ShutdownRequested(restart=True)` (`App.restart_requested`). A new process loads all new code, the core's included. The Talker triggers a restart when you ask for one, with reset instructions for the next launch ([Restart](../agents/runtime.md#the-talker-on-its-own)); it asks you on a confirm card first, in Auto too, and sends the command on your Allow.

**Validation before anything runs** (`resolve_modules`). Startup fails for:
- an id in `modules.enabled` that isn't in the module list, or two modules with the same id
- a manifest listing a type that isn't a contract from `assistant.contracts`
- a `requires` contract that no enabled module provides
- a module id in a `needs` list that doesn't exist (the error names it); a bad `needs` or `packages` value in a `module.toml`
- a single-provider contract (`multiple = False`) provided by more than one module
- circular dependencies
- a `contracts` value in a `module.toml` that isn't a whole number of 1 or more

**A module written for newer contracts** (`contracts = N` in its `module.toml`, above `assistant.contracts.VERSION`; `check_contracts`) doesn't stop the startup. It is logged as an error and left off (listed as inactive), and everything else starts; a module that only `needs` it starts without it. At run time `ActivateModule` and `AddModule` refuse it with the same message (`<id> needs contracts N, this app has M: update the app`), and a reload to code that asks for more rolls back to the old code. A missing `contracts` line means 1 ([modules](modules.md#dependencies)).

A module a selected module `needs` ([`Manifest.needs`](../api/modules.md#manifest), read from its `module.toml`) is started too, even if `modules.enabled` doesn't list it. Order: a module comes after every provider of the contracts it `requires` or lists as `optional`, and after every module it `needs`. The order is built in rounds (`resolve_modules`): each round takes every module whose providers and needed modules are already placed, in the order of `modules.enabled` (modules added through `needs` come after the listed ones). So a module with a dependency doesn't keep its place in the list: it starts after every module that was ready a round earlier. The Agent Hub lists `ITaskAgent` as `optional`, so it starts after every agent module, and after every module with no dependencies, wherever `modules.enabled` puts it.

**Failures while starting** (`LifecycleManager.start`):
- If `init` or `start` raises, that module's registrations are removed, its state is `failed`, and it is skipped.
- A module that waits for its access card, or was denied one, is skipped the same way, with one info line instead of an error.
- A module whose needed module didn't come up still starts (a warning is logged): `needs` is start order only, and the module copes with the other being off.
- Startup is aborted with `StartupError` only if the failed module provides a contract that another module `requires` and no other healthy module provides.
- `stop()` is called for every module whose `init` succeeded, even if its `start` raised.

**Shutdown:**
- Each module gets `module_stop_timeout` seconds to stop. Errors and timeouts are logged and shutdown continues.
- Cleanup doesn't depend on modules behaving: `ScopedContext.close()` removes every subscription, command handler, provided contract and linked menu the module registered. After that, the context drops `publish`, refuses `send` with `not_available`, and raises on new registrations, so a leftover thread or callback can't keep talking to the app.
- Events still queued for a stopped module are dropped.

### Runtime module control

Turning modules on and off while the app runs. **The core owns the transitions; each module owns its resources.** Every module found is *available*; `modules.enabled` only says which are active at startup. The lifecycle manager tracks every available module's state (`ModuleState`: `inactive`, `starting`, `active`, `stopping`, `reloading`, `failed`):

```mermaid
stateDiagram-v2
    [*] --> Inactive: found by folder, or added
    Inactive --> Starting: activate
    Starting --> Active
    Starting --> Failed: init or start raised
    Active --> Stopping: deactivate, remove, shutdown
    Stopping --> Inactive
    Active --> Reloading: reload
    Reloading --> Starting: new code, or the old code back
    Inactive --> Reloading: reload while off
    Failed --> Reloading: reload while failed
    Reloading --> Inactive: it was off
    Failed --> Starting: retry
    Inactive --> [*]: remove
```

- **Control interface:** core commands, [`ListModules`, `ActivateModule`, `DeactivateModule`, `ReloadModule`, `AddModule`, `RemoveModule`](../api/control.md), plus a `ModuleStateChanged` event on every transition. The core stays generic: it doesn't know what any module does.
- **Who calls it:** you, through temp_ui, and the agents (the Talker when you say "turn the viewer on"), through the core's menu (`modules.*`). There is no separate control panel module. `DeactivateModule`, `RemoveModule`, `ReloadModule` and `AddModule` come only from the core and you ([who may send what](communication.md#who-sent-it-and-what-may-control)); an agent reaches them through the menu, where the risky ones ask you first ([the gate](#the-ask-first-gate)).
- **Activating** a module first activates the provider of each contract it `requires`, if exactly one module could provide it; if several could, it refuses and asks which. It refuses if the module would be a second provider of a single-provider contract. It then activates each module it `needs`, by id (`not_available` naming an id that doesn't exist); if a needed one fails, it's logged and the module turns on anyway.
- **Deactivating** is never refused: the modules that require something only this one provides, or need this one, stay on, and the result names them ("voice_in is off; voice_notes needs it and stays on"). With `with_dependents`, those are deactivated first. Taking a module's grant back turns off only that module.
- **A call to a module that's off:** `InvokeTool` for an item on the menu of a module that's off (and not started on use) answers `not_available` with "The X module isn't on, so 'tool' can't run. Ask the user whether to turn X on; on their yes, use modules.on …" (`module_off_text`). Every agent's prompt says to ask the user (a NEED line) and, on their yes, turn it on with `modules.on` and carry on. Nothing turns on by itself unless its config has `start_on_use`, or a module turns on the add-on it chains to when it needs it ([on-demand chaining](modules.md#dependencies)).
- **Fresh instance per activation.** Deactivating stops the module and removes everything it registered; activating creates a new instance and runs `init` and `start` again. So `stop` must release everything, and in-memory state doesn't survive (a module keeps what must survive in `ctx.store`, which also outlives an app restart).
- **Failures:** a module that fails to activate is marked `failed` and can be retried; nothing else is affected.
- **Transitions finish:** one at a time (the lifecycle's lock), and a transition finishes even if the command that asked for it times out (the handlers shield it). Shutdown waits for it, then stops everything.
- **Modules load expensive things lazily:** a `claude` process, a speech model, or a window starts when the module is activated or first used, not at app start.
- **Agents adapt automatically:** tools are looked up at call time, so a deactivated module's tools disappear from what the agents can use.
- **Reloading a module:** `ReloadModule` swaps its code and `AddModule` loads a module that wasn't loaded at launch, both while the app runs ([below](#reloading-a-modules-code)).
- **Removing a module:** `RemoveModule` (`modules.remove`, which asks first) turns it off and takes it out of the module list for this run; it never deletes its folder. Details: [modules](modules.md).
- **What needs a restart:** changes to the core, contracts, `infra`, `app_kit`, or `__main__`, and a new module that needs a new contract or port type (contracts are shared by every module). Enabling, disabling, reloading, and loading resources don't.
- **Not the Agent Hub's job:** the Hub coordinates agents through their contracts. It never starts or stops modules itself.

#### Reloading a module's code

- **`ReloadModule(module_id)`:** the module stops as in a deactivation, and so does any active module that needs it or requires something only it provides. Its package (the one its class lives in, e.g. `assistant.modules.voice_in`, with every submodule) is dropped from `sys.modules`, its `__pycache__` too, and imported fresh. The new class goes through the same checks as an activation, a fresh instance starts, and the modules stopped with it start again. States: `reloading`, then `starting`, `active`. A module that is off is reloaded too: its class is swapped and it stays off.
- **Rollback:** if the new code fails to import, `init`, or `start`, the old package and class are put back and started. The result says what failed and that the old code runs again.
- **Config:** `App`'s `config_loader` (given by `__main__`) re-reads the config before each reload, add or remove, so the module gets its current settings.
- **During the swap:** a command with no handler waits for one, up to its timeout (`CommandRouter.hold`), instead of failing. Events published meanwhile miss the module. Contracts are looked up at call time, so callers get the new instance; no module caches a provider. Agent names are claimed in the core, so a Hub reload keeps them.
- **`AddModule(package)`:** imports a package that wasn't loaded at launch, makes its module available, and activates it (unless `activate` is false). Its folder must be named with its id. A package that is already loaded, or an id that already exists, is refused. The next launch finds it by folder; to start it then, add it to `modules.enabled`. If its code needs a contract the running app doesn't have, it fails with "new contracts need a restart".
- **Not reloadable:** `assistant.core`, `assistant.contracts`, `assistant.infra`, `assistant.testkit`, `app_kit` (`loader.SHARED`), and a class that isn't in its own package. Why: every module holds their classes, so swapping them would break `isinstance` checks and contract identity.
- **Old code left running:** a thread the old copy didn't stop keeps running old code, muted by its closed context. `stop` must release everything.
- **Busy modules:** before stopping, the core asks the module's [`busy()`](../api/modules.md#moduleprotocolbusy). While it gives a reason, the reload waits (polling every 0.2 s, up to `core.reload_idle_timeout`, 300 s), then fails with that reason. `ReloadModule(now=True)` cuts in. An agent reloading its own module waits for its task to end, since its module is busy while it works; `now` on its own module is refused ("your own module"). The refusal is in the menu item's own code, which for an agent runs after your Allow on the confirm card, so the agent gets it as the outcome note, not before the card.
- **Handover:** just before stopping, the core calls [`export_state()`](../api/modules.md#moduleprotocolexport_state) and passes the result to the new instance as `ctx.handover`; on rollback it goes back to the old one. Only plain data and `infra` / `app_kit` objects, which are never reloaded. Who hands over: `voice_in` and `html_viewer` their `CompanionApp` (the voice app or the viewer keeps running; an open mic session still ends, and its words are dropped); the Talker its tabs' histories, focus and open tasks; the Agent Hub its focus, waiting messages and held questions; also `cv`, `job_search` and `usage`. The Main Assistant has none: a reload waits until its task ends and starts it clean.
- **Companion apps with new code:** if the companion app's own source changed since the module started using it (`CompanionApp.code_changed()`), `export_state` hands nothing over and `stop` quits the app, even one it found running. The new copy launches the new code on its next use. Turning the module off quits the app only if it launched it, so a viewer you started yourself stays open.
- **Who triggers it:** you, or an agent through `modules.reload` / `modules.add` on the core's menu, which ask you on a confirm card first, **in Auto too** ([the gate](#the-ask-first-gate)). That is the one road: there is no last-line tag for it, and no module may send `ReloadModule` or `AddModule` itself. The call answers at once ("asked the user on a card"); the outcome reaches the agent as a `[permissions]` note with its next message, so its prompt tells it to make the call its last step ([runtime](../agents/runtime.md#loading-new-code)). No file watcher: it would load half-written code.

## Callers

`core/callers.py`, `App.callers` ([decision D2](decisions.md)). The one list of who calls, as the core knows them.

- **Agent names.** One claim per agent id ([`IAgentNames`](../api/agents.md#iagentnames), provided by the core). The id rules are the shared `check_agent_id`; every module id and `core`, `hub`, `talker` (`RESERVED_AGENT_IDS`) are refused. A taken id gets a free one offered (`free_agent_id`). Claims live in the core, so a Hub reload keeps them.
- **Permission modes.** Each agent's mode; only non-Manual modes are kept, and a released id goes back to Manual (a restarted agent starts in Manual). The core handles [`SetPermissionMode`](../api/agents.md#setpermissionmode) (`App._set_mode`): Auto only when `sent_by` is `core` or a `you` caller (`may_set_auto`), Manual from anyone. Callers records the mode first and goes back if the agent refuses. An agent's own `set_permission_mode(AUTO)` refuses unless Callers already holds Auto, so no module can put its agent in Auto by itself. The permissions handler reads the modes here (`mode_of`).
- **You.** `[core.permissions] you` (`temp_ui` in `config/default.toml`): callers that are you clicking in a UI. `relays` (the Talker in `config/default.toml`): modules that pass on your answer to a card. A relay is never "you" for Auto, and never sets it.
- **Who asks.** `IAgentNames.mode(agent_id)` and `is_you(caller)` let a module check a caller without naming the core (task_agents' launch item, the Talker's `talker.reset`).
- **Known gap:** "you" is trusted by module id, not by the folder the code came from. A module in an outside module folder named like a core module (`temp_ui`, say) would get your rights; only `tests/test_boundaries.py` catches it, when pytest runs.

## The module door

`core/door.py`, `core/tools.py`, `App.door`, `App.menus` ([decisions D1 and D4](decisions.md)).

The agents' one MCP door (list modules · show a menu · use an item, [`IModuleDoor`](../api/tools.md#imoduledoor)) is hosted by the core. `App` opens it in `start()` before any module starts, so every agent's first session has the door; it closes after the modules stop. Its calls go to the router as the core's own sends (`ListModules`, `GetMenu`, `InvokeTool` with the caller its token proved), so a door call takes the same path as a module's own: router, then gate. Config: `[core.door]` (`enabled`, `host`, `port`). If its port is taken, the agents go without it and a warning is logged.

- **Configs only for your own.** A module never gets the core's door: `ctx.get_one(IModuleDoor)` gives a `ModuleDoor` bound to its id. Its `mcp_config(caller)` answers only for the module itself or an agent id it claimed in Callers; for anyone else it logs a warning and gives `{}`.
- **The caller is the sender.** A module's own `InvokeTool` always carries its id as `caller` (`ScopedContext.send` sets it); only the door passes on the caller its token proved.
- **Menus in the core.** Each module's [`Menu`](../api/modules.md#menu) is linked after its `init` into a core-private `MenuTable` (`App.menus`), as a [`MenuTools`](../api/core.md#menutools) adapter, and taken out when its context closes, so a reloaded module's menu runs its new code. Menus are never in the container. Why: nobody can reach a menu as a plain `IToolProvider` and pick their own caller. A module that provides `IToolProvider` itself still counts.

### The ask-first gate

Every menu call ends in one gate, `dispatch_tool`, whether it came through the door or a module's own `InvokeTool`:

0. A tool nobody offers, on the menu of a module that is off and has `start_on_use`, turns that module on first (≠6: before the `callers` check).
1. The item's arguments are checked, then its `callers` list, if it has one. For an item that asks, the gate does this before the card; for any other, `Menu.call` does it. A module that provides `IToolProvider` itself checks its own arguments.
2. An item marked `ask` ([`Menu.item(..., ask=, ask_when=)`](../api/modules.md#menu)) opens a **confirm card** through the permissions handler, with the call itself as the step. `ask_when` names a boolean argument: the item asks only when it's true.
3. On Allow the call runs and its outcome reaches the caller as a note; Deny runs nothing and the caller gets a note. The tool call itself answers at once ("Asked the user on a card"), so the router's timeout never cuts it.

**Who skips the card:** a `you` caller runs at once (you clicked it). `ask="always"` cards for everyone else, **Auto included**. `ask="risky"` runs at once for a caller Callers holds in Auto. The Talker is never in Auto, so a risky item cards for it too. Modes and cards: [permissions](permissions.md#risky-steps-ask-even-in-auto).

**Marked:** on the core's menu, `modules.add`, `modules.remove` and `modules.reload` (`ask="always"`), and `modules.off` (`ask="always"`, `ask_when="with_dependents"`). No item is marked `risky`: `rezi.write_resume` is already your yes (your Send to Rezi click), `hub.cancel` and `agents.close` are your word or can be undone, and `permissions.grant / revoke` card in their own code.

**Outside the menu:** only the Talker's restart, which opens a confirm card itself (`ctx.permissions.confirm`). An outside `scripts/restart_app.ps1` run has no card.

**Known gaps:**
- The microphone isn't asked: voice_in calls `ctx.permissions.request("microphone")` before each session, but a single-name request only logs and allows.
- The `modules.add` card shows the package, not the folder the code comes from.

### The access-list review

Before an access card shows, the reviewer (`[core.permissions] reviewer`, `main_assistant` in `config/default.toml`) may add notes to it. **The core never starts that task:** the permissions handler sends [`ReviewAccessList`](../api/messaging.md#reviewaccesslist), the Agent Hub starts the review task, and the notes come back by [`AddCardNotes`](../api/messaging.md#addcardnotes), which the core handles. With no Hub the card shows "not reviewed" at once. Flow and timeouts: [permissions](permissions.md).

The handler does send `GetTaskStatus` / `CancelTask` when a revoke turns a module off (`_stop_tasks`). That's on purpose: it cancels tasks, it never starts one.

## Communication internals

How commands and events are delivered, the results, timeouts, and who may send what: [communication](communication.md). Here only the core's side.

### Who may send what

Every command a module sends is checked in its context (`ScopedContext.send`, [decision D3](decisions.md)): its type must be in `manifest.sends`, its sender is stamped (`sent_by`), and a control command (the `CONTROL` table: `DeactivateModule`, `RemoveModule`, `ReloadModule`, `AddModule`, the card answers) comes only from the core, a `you` caller, or the others each one names. Anything that makes a part act is a command, never an event ([decision D5](decisions.md)). The table and the reasons for what's left out of it: [communication](communication.md#who-sent-it-and-what-may-control).

### Contracts

`Container`:
- Only `Contract` subclasses defined under `assistant.contracts` are accepted (`is_shared_contract`), so modules can't resolve each other's concrete types.
- A module can only `provide` contracts declared in its manifest's `provides`; `withdraw` takes one provider back without stopping the module.
- Single-provider contracts reject a second provider at runtime too, not just at startup (`allows_another`).
- The core provides `IAgentNames` (Callers) and `IModuleDoor` (the door) in its own name.

### Tools

`dispatch_tool`:
- Handles `InvokeTool` by looking in the `MenuTable` and at every module that provides `IToolProvider` itself, *at call time*, nothing cached, so tools can appear and disappear while running.
- Unknown name → `not_available`; a name offered by more than one provider → `failed`.
- It is the one gate ([above](#the-ask-first-gate)).
- **Start on use:** a tool nobody offers, but on the menu of a module that is off and has `start_on_use = true` in its config, turns that module on first (as `ActivateModule` does), then runs. A failed start returns its error; calls during the start wait for it. Only `html_viewer` uses it ([`dispatch_tool`](../api/core.md#dispatch_tool)). The same works by contract: [`StartProvider`](../api/control.md#startprovider)`(contract)` turns on the module that provides it, so a core module opening a page (through [`IPageOpener`](../api/modules.md#ipageopener)) never names the viewer ([needs arrows](modules.md#the-needs-arrows-point-one-way)).
- The [directory, then menu](modules.md#find-a-module-then-open-its-menu): `ListModules` gives one line per module, `GetMenu(id)` one module's `ToolSpec`s (read from its class, on or off). Calling stays `InvokeTool`.
- The core's own menu (`core/directory.py`, id `core`): `modules.list / menu / docs / stats / on / off / reload / add / remove`. The items that change a module send the matching command as the core. `modules.stats` returns the counters (`since`, `counters`); no card, any caller. `modules.reload` refuses `now` when the caller is an agent whose name was claimed by that module (`owner_of`, from Callers); the item's code runs after the card, so the refusal is the call's outcome. Linked in the `MenuTable` while the app runs. The grant calls `permissions.grants / grant / request / revoke` are on the same `core` menu ([permissions](permissions.md#managing-grants)).

## Configuration

"In code" is the value used when the key is missing; `config/default.toml` is the shipped file.

| Key | Default | Meaning |
|-----|---------|---------|
| `modules.enabled` | `[]` in code; the shipped `config/modules.toml` lists `console_io`, `agent_hub`, `main_assistant`, `talker`, `temp_ui`, `voice_in`, `usage`, `task_records` | Module ids to run, from the modules found by folder |
| `modules.<id>` | `{}` | That module's settings, passed as `ctx.config`; your choices in `config/<id>.toml` |
| `modules.<id>.start_on_use` | unset (off) | The core turns the module on when a tool of its menu, or a contract it provides, is used while it's off; in a module's `module.toml` (only `html_viewer` sets it) |
| `modules.<id>.transcript` | | A file name; the module writes it through `ctx.logs.sink(name)`, in the session folder |
| `core.module_folders` | `[]` | More folders holding module folders, outside the repo (absolute paths); see [modules](modules.md) |
| `core.command_timeout` | `30.0` | Default command timeout, seconds |
| `core.command_timeouts.<CommandClass>` | none in code; in `default.toml`: `StartListening = 30.0`, `StopListening = 120.0`, `ReloadModule = 330.0`, `AddModule = 60.0` | Per-type override |
| `core.module_stop_timeout` | `5.0` | Seconds each module gets to stop |
| `core.reload_idle_timeout` | `300.0` | Seconds a reload waits for a busy module |
| `core.restart_exit_code` | `75` (in code; not in `default.toml`) | The exit code that makes the launcher start the app again |
| `core.event_queue_size` | `100` | Per-subscriber queue size |
| `core.event_handler_timeout` | `10.0` | Seconds before a stuck event handler is cancelled |
| `core.door.enabled` / `host` / `port` | `true` / `"127.0.0.1"` / `0` | The agents' [module door](#the-module-door); port `0` takes any free one |
| `core.permissions.grants_file` | `"config/permissions.toml"` (in code; commented in `default.toml`) | The saved grants (relative to the repo; yours, gitignored, in the protected zone). At startup, if it's missing, an old `data/permissions.toml` is copied to it once; the old file stays |
| `core.permissions.reviewer` | `"main_assistant"` (in `default.toml`; `""` in code) | The agent that reviews an access list before its card shows, passed in `ReviewAccessList`; `""` for none |
| `core.permissions.review_timeout` / `answer_timeout` | `90.0` / `600.0` (in code; commented in `default.toml`) | Seconds for the review (then "not reviewed") and for your answer (then Deny) |
| `core.permissions.you` | `["temp_ui"]` (in `default.toml`; none in code) | Callers that are you clicking: they send control commands, set Auto, and skip confirm cards; an agent's grant or revoke shows you a card |
| `core.permissions.relays` | `["talker"]` (in `default.toml`; none in code) | Modules that pass on your answer to a card; never Auto |
| `core.generated_dir` | `"generated"` (in `default.toml`; none in code) | The core's [generated files](#generated-files), relative to the repo; `""` or missing writes none (tests pass a tmp folder) |
| `core.state_dir` | `"data/state"` (in `default.toml`; none in code) | What modules keep across a restart (`ctx.store`): one `<module id>.json` each. Relative to the repo, gitignored; `""` or missing keeps the state in memory only |
| `core.trace` | `false` | `true` writes `trace.jsonl` in the launch's log folder: one line per command delivered and event published; types, senders and ids only. See [Logging](#logging) |
| `logging.dir` | `"logs"` | Where the session folders go. See [Logging](#logging) |
| `logging.file` | `"assistant.log"` | The app log's file name inside the session folder |
| `logging.level` / `stderr` | `INFO` / `false` | See `setup_logging` |

`config/` holds your choices only. [`load_config`](../api/infra.md#load_config) reads it, each layer merged key by key over the one before:

1. `config/default.toml`: the core's settings (`[core]`, `[core.door]`, `[core.permissions]`, `[core.command_timeouts]`, `[logging]`); no on/off list and no module's defaults.
2. `config/modules.toml` (committed), then `config/modules.local.toml`: which modules are on (`enabled = [...]`).
3. `config/<id>.toml`, then `config/<id>.local.toml`: your choices for one module, its settings as top-level keys (no `[modules.<id>]` header). Gitignored: they may hold your paths; none is shipped. `default`, `local`, `modules`, `permissions` (the saved grants' name) and `voice_service` are never read as a module's file (`NOT_MODULE_FILES`).
4. `config/local.toml` last: its `[modules] enabled` and `[modules.<id>]` sections win.

A module's own defaults, its `module.toml`, go under all of these: the core merges its section over them (`App._config_of`). So for one module: `module.toml` → `config/<id>.toml` → `config/<id>.local.toml` → `[modules.<id>]` in `config/local.toml`. Every module folder has a `module.toml`; tripwires (`tests/test_module_folders.py`) keep `config/default.toml` free of module defaults and of `enabled`. `ASSISTANT_CONFIG_DIR` points elsewhere (e.g. on a server).

## Logging

**One owner for where logs go:** the log handler, [`LogSession`](../api/infra.md#logsession) in `src/assistant/infra/log.py`. It's shared infrastructure, not a module, because it must exist before any module starts. Modules decide *what* they write, through `ctx.log` or their own transcript; none picks its own path.

- **Session = one app launch.** At startup `__main__.use_log_session()` creates a `LogSession`. It creates nothing on disk yet.
- **Nothing on disk until the first message:** there's one [`LogSink`](../api/infra.md#logsink) per file. The app log gets its sink through `LogSession.handler` (added by `setup_logging`). `__main__` gives the session to `App`, and every module reaches it through its [`ctx.logs`](../api/modules.md#modulecontextlogs) port (`SessionLogs`): `sink(name)` for its transcript (the Talker, the Main Assistant), `folder()` for the folder once it exists, else `logs/` (the temp UI's Logs button, the viewer's snips). Nothing log-related goes into a module's config. Sinks hold what's written in memory until the folder exists.
- **Theme creates the folder:** the Talker publishes a [`SessionTheme`](../api/messaging.md#sessiontheme) after your first message (its THEME tag, else the message itself, also if its turn failed). `__main__` passes it to `LogSession.set_theme`, which makes it folder-safe (at most five words), creates `logs/<start time>_<theme>/` (`-2` added after the time if taken), and writes what was held. A session folder holds `assistant.log`, `talker.jsonl`, and `main_assistant.jsonl`. It may also hold `tasks.jsonl` (the `task_records` module) and, if tracing is on, `trace.jsonl`. The name is final from the start, so a crash or a force-kill (relaunch) leaves it named.
- **A launch without a chat leaves no folder.** At shutdown `LogSession.finish()` drops what was held, unless the app log has a warning or error (a module failed, `Startup failed`): then that log is appended to `logs/no-chat.log` under a `--- <start time>: no chat ---` line. If the app is killed before any message, nothing is kept.
- **Not in a session folder:** `logs/no-chat.log`, and `logs/relaunch.log`, written by `scripts/relaunch.ps1` outside the app. Old session folders are kept, with no automatic cleanup.
- **The trace**, off unless `[core] trace = true`: the core's `Trace` writes `trace.jsonl` through the same `SessionLogs.sink`, so it is held until the folder exists and a launch without a chat leaves none.
  - A command's line has `t`, `kind` (`command`), `type` (the class name), `sent_by`, `id`, `correlation_id`, `status` and `ms`. It is written when the command returns.
  - An event's line has `t`, `kind` (`event`), `type` (the class name, or a named event's name), `publisher` (the module id, `core` for the core's own), `id`, `correlation_id`, `offered` (the subscriptions it was offered to) and `dropped` (of those, the ones whose queue was full).
  - Never arguments or texts, so the file holds nothing private.
  - With tracing off the router and the bus do one None check. A failed write is logged once and never raised.
  - How to follow one call with it: [communication](communication.md#how-modules-reach-each-other).

```mermaid
sequenceDiagram
    participant M as __main__
    participant L as LogSession
    participant A as App and modules
    M->>L: LogSession("logs"), nothing on disk
    M->>A: App(..., logs): each module's ctx.logs
    A->>L: log and transcript lines, held in memory
    A-->>M: SessionTheme("session log folders")
    M->>L: set_theme(...) creates logs/<start time>_session-log-folders/, writes what was held
    A->>L: later lines go straight to the files
    Note over L: no theme by shutdown: finish() keeps only warnings, in logs/no-chat.log
```

## Generated files

`generated/` at the repo root (`[core] generated_dir`) is made for you to read, never hand-edited, gitignored and safe to delete. One small core part, [`GeneratedFiles`](../api/core.md#generatedfiles) in `core/generated.py`, writes it from the lifecycle's view:

| File | Holds |
|------|-------|
| `modules.json` | The live module list: each module's id, state and description |
| `directory.json` | The module directory: each module's line (as `ListModules`) with its menu's tool specs (as `GetMenu`), and the core's own menu |
| `dependencies.json` | Each module's `needs`, `requires` and `packages` |
| `stats.json` | The core's counters since the app started: `since` and `counters` |
| `module-library.md` | A copy of the [module library](module-library.md) page, written by `scripts/build_docs.py` (the docs keep theirs) |

`App` writes the four JSON files once after startup and again on every module state change (from its lifecycle callback, beside `ModuleStateChanged`) and after a `RemoveModule`. Each write replaces the whole file through a temp file, so a reader never sees half of one; a failed write is logged and never reaches the lifecycle. Deleted, the folder comes back on the next state change. Each file says it's generated (a `_generated` key in the JSON, a top comment in the Markdown). Nothing reads these files to decide anything.

**The counters** (`Counters`, always on, in memory; one dict update per count): `commands.ok / invalid_arguments / not_available / failed / timed_out / cancelled` (the router, one per result status), `events.published / dropped / handler_timeouts / handler_errors` (the bus) and `cards.shown / allowed / denied / timed_out` (the permissions handler). `stats.json` is written with the others and once more at shutdown (`write_stats`), never on every count; a card withdrawn or still open at shutdown counts as shown only. The same report answers `modules.stats` on the core's menu.

## Adding, replacing, or removing a module

A module is one folder with a manifest, `ModuleProtocol` for its lifecycle, and any small capability interfaces; it depends only on contracts and shared infrastructure, and owns its state, config and storage. How to add, replace or remove one: [modules](modules.md). To replace one (e.g. the orchestrator), enable the new id instead of the old one; no core changes (`test_orchestrator_is_replaceable_by_config_alone` in `tests/test_app.py`).

Contracts grow as needed: add a capability interface when a real module needs it, not in anticipation. Before writing a helper, check the [reusable parts index](../api/reusable.md) ([principle 13](principles.md)). A menu item that does something risky gets `ask="always"` or `ask="risky"` ([the gate](#the-ask-first-gate)).

## Running

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python scripts\install_module_packages.py   # each module's own packages (its module.toml)
.\.venv\Scripts\python -m assistant      # type a line; `exit` to quit
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python scripts\build_docs.py   # regenerate docs/html/ and docs/html-next-steps/ after editing docs
```
