# Agent runtime

How the agents are spawned, how each behaves on its own, and how they talk to each other, down to the classes. Back to [Agents](README.md). The contracts are on the [architecture page](../architecture/agents.md#task-agents) and the [Agents API page](../api/agents.md); which method calls which is on [Agents: code layout](../architecture/agents-code.md).

> **Status: built.** Run it with `.\.venv\Scripts\python -m assistant`. Code: `src/assistant/modules/{talker,main_assistant,agent_hub,task_agents,temp_ui}/` and `src/assistant/infra/` (`claude_session.py`, `session_agent.py`, `profile_agent.py`, `agent_profile.py`, `agent_kit.py`, `permission_gate.py`). The [HTML viewer](../../src/assistant/modules/html_viewer/docs/viewer-app.md) is its own app (`src/assistant/modules/html_viewer/app/html_viewer`) that the app starts through the thin `html_viewer` module; see [HTML viewer](#html-viewer) below. Each agent's [permission mode](#permission-mode) (Manual or Auto) is switched from the temp UI.

> **Agent talkers:** every agent tab has its own Talker session beside its worker, with its own chat, transcript and usage row. Where the text below says "the Talker", it is the main tab's; a helper tab's works the same way for its own agent.

## What runs

At launch: the launcher, the app, two `claude` sessions (the main tab's Talker and the Main Assistant), each with its own door relay, and the temp UI's window. More start on use: a Talker session per helper tab, a `claude` session per helper or module agent, and the companion apps. The app is the only one that knows about the others; the `claude` processes never talk to each other directly.

```mermaid
flowchart LR
    You(["<b>You</b>"])
    L["<b>python -m assistant</b><br/>the launcher"]
    subgraph App["the app (a child process, terminal 1)"]
        direction TB
        Console["console_io"]
        UI["temp_ui"]
        Talker["talker"]
        Hub["agent_hub"]
        Main["main_assistant"]
        Voice["voice_in"]
        Door["the core's door<br/>(DoorServer, local HTTP)"]
    end
    TC["<b>claude -p</b><br/>the main tab's Talker session<br/>sonnet, no built-in tools"]
    MC["<b>claude -p</b><br/>Main Assistant session<br/>all tools, the repo"]
    R1["door relay<br/>python -m assistant.infra.mcp_door"]
    R2["door relay"]
    W["<b>Edge app window</b><br/>the temp UI page"]
    HTC["<b>claude -p</b>, on use<br/>a helper tab's Talker · a helper's<br/>or a module agent's session"]
    CA["<b>Companion apps</b>, on use<br/>voice service · HTML viewer ·<br/>job UI · CV Tool"]

    L -- "runs, restarts on exit code 75" --> App
    You -- types --> Console
    You -- "clicks, types, speaks" --> W
    W <-- "HTTP + Server-Sent Events" --> UI
    Talker <-- "stdin / stdout<br/>JSON lines" --> TC
    Main <-- "stdin / stdout<br/>JSON lines" --> MC
    TC -- stdio --> R1
    MC -- stdio --> R2
    R1 -- "HTTP POST /tool" --> Door
    R2 -- "HTTP POST /tool" --> Door
    App -. "stdin / stdout" .-> HTC
    App -. "launches, HTTP" .-> CA
```

- **A Talker session per helper tab:** the same command and model, started on its first turn and closed when its agent is gone (its tab closed, its module off); no idle timeout. Its transcript is `talker-<agent>.jsonl`.
- **A session per helper or module agent:** started on the agent's first task (`SessionTaskAgent.assign`), a fresh one per task, closed with its module.
- **A door relay per session:** `claude` starts it itself from its `--mcp-config`; it passes the three door tools to the app over local HTTP.

| Process | Started by | Command |
|---------|------------|---------|
| The launcher | You | `python -m assistant`: runs the app as a child process in the same console and starts it again whenever it exits with the restart code (`core.restart_exit_code`, 75) |
| The app | The launcher | `python -m assistant` with `ASSISTANT_APP_CHILD=1`; exits with 75 after `ShutdownRequested(restart=True)` |
| Talker session | `talker` module: the main tab's in `start` (`TalkerSession.warm`), a helper tab's on its first turn | `claude -p --input-format stream-json --output-format stream-json --verbose --strict-mcp-config --tools "" --mcp-config <the door> --model sonnet --allowedTools <the door's three tools> --append-system-prompt <talker prompt>`, built by `TalkerSession.command` at each session start |
| Main Assistant session | `main_assistant` module, in `start`; a fresh one for each task and each handoff ([below](#fresh-sessions-and-handoffs)) | **Manual** (the default): `claude -p … --strict-mcp-config --tools default --mcp-config <the door> --permission-mode acceptEdits --allowedTools <read/write rules, allowed commands, the door's two read-only tools> --permission-prompt-tool stdio --append-system-prompt <worker prompt + the shared block + its access>`, working directory the repo. **Auto:** the same, but `--permission-mode bypassPermissions`, plus `--disallowedTools "PowerShell(git push)" "PowerShell(git push *)" "Bash(git push)" "Bash(git push *)"` (separate arguments), `--settings` with the PreToolUse hook that refuses a push anywhere in a command (`scripts/hooks/block_git_push.py`), and the risky-step rule in the prompt ([Permission mode](#permission-mode)). Built by `AgentProfile.command(prompt, mode, door, snips)` and read again at every session start |
| A helper's or a module agent's session | Its module's `ProfileAgent`, on the agent's first task | The same builder, from its own config and granted access; `--chrome` for an agent with Chrome; `--settings {"claudeMdExcludes": […]}` for a module's own agent |
| Door relay | Each `claude`, from its `--mcp-config` | `python -m assistant.infra.mcp_door`, with the door's URL, the caller's name and its token in its environment |
| Temp UI window | `temp_ui` module, in `start` | Edge in app mode on its own profile ([Temp UI](#temp-ui)) |
| HTML viewer | `html_viewer` module (off at launch, turned on at the first page), on the first file shown. One you started yourself is used and left running | `python -m html_viewer --host 127.0.0.1 --port 8766 --window app --profile <its Edge profile> …`: the standalone viewer app, an HTTP server plus its own Edge app window (with a DevTools port on 127.0.0.1, for snip). Stopped (`POST /api/quit`, then killed) when the module stops, if it launched it |
| Voice service | `voice_in` module, on the first `StartListening`, not in `start`, through `CompanionApp`. One you started yourself is used (after a quick `/health` check) and left running | `python -m voice_service --host 127.0.0.1 --port 8767 [--config <file>]`, with no console: the mic and the speech engine, an HTTP and WebSocket server ([Voice](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice_in-module)). Stopped (`POST /quit`, wait 5 s, then killed) when the module stops, only if it launched it |
| Terminal 2 (the `assistant_view` module, off by default; the [temp UI](#temp-ui) replaces it) | `assistant_view` module, in `start` | `python -m assistant.modules.assistant_view.viewer` in a new console window, its stdin a pipe from the app. Windows only |

- **Rules in the Main Assistant's command.** Allowed: every file in the repo ([permissions](README.md#permissions)) and the `allowed_commands` (the tests, `ruff`, the docs build), as `PowerShell(<command>)` and `PowerShell(<command> *)` rules; any other shell command is asked of you.
- **Its `debugger` subagent** (`.claude/agents/debugger.md`, sonnet) runs inside the Main Assistant's process under the same rules: its permission requests reach you the same way.
- **Config.** Each command line is built by [`claude_command`](../api/infra.md#claude_command). The model, tools, permission mode and workspace come from each module's config: the defaults in its `module.toml`, with your `config/<id>.toml` and `[modules.<id>]` in `config/local.toml` (last) merged over them.
- **Transcripts.** Each session writes every line in and out: `talker.jsonl` and `main_assistant.jsonl` in the launch's log folder, `logs/<start time>_<theme>/`, next to `assistant.log` ([Logging](../architecture/core.md#logging)). The Talker supplies the theme from your first question (`<<THEME: ...>>` in its first reply, published as `SessionTheme`).

## Temp UI

The `temp_ui` module serves a local web page at `http://127.0.0.1:8765/` in its own Edge app window: one tab per agent, the worker's activity on the left and the Talker conversation on the right. It is a throwaway stand-in until a UI handler is designed ([open decisions](../architecture/decisions.md#open-decisions)).

What the page does (the cards, the Manual | Auto toggle, the mic button, snips, usage and Reset) is on the temp UI's own page, [temp_ui: behaviour](../../src/assistant/modules/temp_ui/docs/behaviour.md); its routes and classes are on its [architecture page](../../src/assistant/modules/temp_ui/docs/architecture.md).

## HTML viewer

HTML files opened through the chat open in the HTML viewer, its own app, never in your default browser. The `html_viewer` module starts it on the first page shown: your click on **Open in viewer**, or an agent's `<<SHOW: path>>` tag, both through [`IPageOpener`](../api/modules.md#ipageopener).

Who opens pages and how, and what the Talker hears back, is on the viewer's page: [Opened from the chat](../../src/assistant/modules/html_viewer/docs/viewer-app.md#opened-from-the-chat).

## Launched from the main app

Everything below runs in one Python process (the app, a child of the launcher), on one `asyncio` event loop (plus `console_io`'s stdin thread). The agents' `claude` processes are children of it.

```mermaid
flowchart TB
    Run(["python -m assistant"]) --> Launch["<b>__main__.launch()</b><br/>runs the app as a child process<br/>(ASSISTANT_APP_CHILD=1)"]
    Launch --> Main["<b>__main__.run_app()</b><br/>load_config · use_log_session · setup_logging"]
    Main --> AppNew["<b>App(find_modules(folders), config, load_config, logs)</b><br/>builds CommandRouter, EventBus, Container, Callers,<br/>MenuTable, PermissionsHandler, CoreDoor<br/>resolve_modules → start order · LifecycleManager"]
    AppNew --> AppRun["<b>asyncio.run(_run(app, logs))</b><br/>subscribes SessionTheme → LogSession.set_theme<br/>then <b>app.run()</b>"]
    AppRun --> AppStart["<b>App.start()</b><br/>registers the core's own handlers (InvokeTool, ListModules, …),<br/>links the core's menus, provides IAgentNames and IModuleDoor,<br/>opens the module door (DoorServer.start)"]
    AppStart --> LStart["<b>LifecycleManager.start()</b>"]
    LStart --> Ctx["for each module in start order:<br/><b>_init_one</b> → a ScopedContext,<br/><b>module.init(ctx)</b>, then its menu is linked"]
    Ctx --> Start["then for each: <b>module.start()</b>"]
    Start --> CS["main_assistant: <b>ProfileAgent.start()</b><br/>talker: <b>TalkerSession.warm()</b><br/>→ <b>ClaudeSession.start()</b>"]
    Start --> VS["temp_ui: its HTTP server<br/>and the Edge app window"]
    CS --> Spawn["<b>asyncio.create_subprocess_exec</b>('claude', '-p', …)<br/>stdin, stdout and stderr pipes<br/>+ a reader task on each output"]
    Start --> Wait["App waits for ShutdownRequested<br/>(you type exit, Ctrl+C, or ask for a restart)"]
    Wait --> Stop["<b>App.stop()</b>: cancel in-flight commands,<br/>close the permissions handler,<br/>module.stop() in reverse → ClaudeSession.close(),<br/>stop the door, close the bus"]
    Stop -- "restart: exit code 75" --> Launch

    classDef new fill:#efeaf7,stroke:#6b4fa0,color:#1d1d1b
    class CS,VS,Spawn new
```

Purple: where a module starts a process of its own. `__main__` names no module: the core finds them by folder (`find_modules`), and `modules.enabled` in `config/modules.toml` says which start. `console_io` also prints replies that answer no input of its own, so the Talker can speak first.

## Messaging to and from the main app

Modules never hold references to each other. Each gets a `ScopedContext`, and everything goes through the core's parts. Only the pipes and the door's local HTTP leave the process.

```mermaid
flowchart LR
    subgraph App["Main app process"]
        direction TB
        subgraph Core["Core"]
            Router["<b>CommandRouter</b><br/>one handler per command"]
            Gate["<b>dispatch_tool</b><br/>the InvokeTool handler, the one gate"]
            Bus["<b>EventBus</b><br/>a queue per subscriber"]
            Cont["<b>Container</b><br/>contract → providers"]
            Door["<b>DoorServer</b><br/>the agents' door"]
        end
        Console["console_io · temp_ui"]
        Talker["talker<br/>+ a ClaudeSession per tab"]
        Hub["agent_hub<br/>menu hub.* · TaskBoard"]
        Main["main_assistant<br/>ProfileAgent: SessionTaskAgent + ClaudeSession"]
    end
    TC["claude (Talker)"]
    MC["claude (Main Assistant)"]

    Talker -- "send: InvokeTool hub.*" --> Router
    Router -- "InvokeTool" --> Gate
    Gate -- "the Hub's menu item" --> Hub
    Main -- "send: ReportTask" --> Router
    Router -- "runs handler" --> Hub
    Console -- "publish: InputReceived" --> Bus
    Talker -- "publish: ResponseReady" --> Bus
    Hub -- "publish: TaskUpdated, FocusChanged" --> Bus
    Main -- "publish: AgentActivity, AgentStateChanged,<br/>SessionUsage" --> Bus
    Bus -- "deliver" --> Console
    Bus -- "deliver" --> Talker
    Main -- "provide ITaskAgent" --> Cont
    Hub -- "get_all(ITaskAgent),<br/>then calls it directly" --> Cont
    Talker <-- "JSON lines" --> TC
    Main <-- "JSON lines" --> MC
    MC -- "use_item, through its relay" --> Door
    TC -- "use_item, through its relay" --> Door
    Door -- "send: InvokeTool, the caller its token proved" --> Router
```

| Path | How it works | Waits? | Can be lost? | Used for |
|------|--------------|--------|--------------|----------|
| **Command** | `ctx.send(cmd)` → `CommandRouter.send` runs the one handler as its own task and returns its `Result`. Timeout from config (default 30 s) | The sender waits for the `Result` | No: always a `Result` (`ok`, `timed_out`, …) | Agent → Hub (`ReportTask`), UI → Hub (`SetFocus`, `AnswerPermission`), anyone → core |
| **Tool call** | A command too: `InvokeTool(name, args)` → router → `dispatch_tool` → the one module's menu item, with the caller stamped | The sender waits for the `Result` | No | Talker → Hub (`hub.*`), agent → any module, through the door |
| **Event** | `ctx.publish(ev)` → `EventBus` puts it on each subscriber's queue; each subscriber has a worker running its handler, in order, 10 s limit | No, returns at once | Yes, if a subscriber's queue (100) is full | You → Talker, Talker → you, Hub → Talker, agent → the UIs |
| **Contract call** | `ctx.get_all(ITaskAgent)` → `Container` → a plain Python method call on the provider (`SessionTaskAgent`) | The Hub awaits the method, which returns at once | No | Hub → agent |
| **Session pipe** | `ClaudeSession` writes one JSON line to the child's stdin; its reader task reads stdout lines and calls `on_event` for each | Writing doesn't wait for a reply | Only if the process dies | Module ↔ its `claude` |
| **Door** | The session's relay posts the tool call to `DoorServer` over local HTTP, with the session's token; `DoorServer.call` sends `ListModules`, `GetMenu` or `InvokeTool` to the router | The session waits for the answer | No | A `claude` session → any module's menu |

Since each command handler runs as its own task, the Hub can handle a `ReportTask` while it's still inside a `SendToTask`. That's why the agent may report while the Hub is calling it.

### A message there and back, through the core

You ask for work; the Main Assistant finishes; the Talker tells you. Every hop shown (from the console; the temp UI publishes the same `InputReceived`):

```mermaid
sequenceDiagram
    participant C as console_io
    participant B as EventBus
    participant T as talker
    participant TC as claude (Talker)
    participant R as CommandRouter
    participant G as dispatch_tool
    participant H as agent_hub
    participant K as Container
    participant A as SessionTaskAgent
    participant MC as claude (Main)

    C->>B: publish InputReceived
    B->>T: deliver → put in the tab's inbox, return
    T->>TC: stdin: user message
    TC-->>T: stdout: assistant text … result
    T->>B: publish ResponseReady ("On it")
    B->>C: deliver → print
    T->>R: send InvokeTool(hub.start), the WORK tag
    R->>G: run handler
    G->>H: the menu item start_item (caller: talker)
    H->>K: get_all(ITaskAgent)
    K-->>H: [SessionTaskAgent]
    H->>A: TaskBoard.start → assign(task)
    A->>MC: stdin: "New task: …"
    A-->>H: ok
    H-->>G: ok(task_id)
    G-->>R: ok(task_id)
    R-->>T: Result ok(task_id)
    Note over MC: works: tool calls, notes
    MC-->>A: stdout: … result
    A->>R: send ReportTask(turn_end)
    R->>H: run handler: nothing to wait on
    H-->>A: Result ok("done")
    A->>R: send ReportTask(done)
    R->>H: run handler: state → done
    H->>B: publish TaskUpdated(done)
    H-->>R: ok
    R-->>A: Result ok
    B->>T: deliver → put in the tab's inbox, return
    T->>TC: stdin: "[Task update: done] …"
    TC-->>T: stdout: … result
    T->>B: publish ResponseReady ("Done!")
    B->>C: deliver → print
```

## Spawning

The core's lifecycle manager runs `init` for every module in the start order, then `start` for every module in the same order. Nothing else launches anything: each module starts its own process and ends it in `stop`. The order below is what `resolve_modules` gives for `config/modules.toml` today.

```mermaid
sequenceDiagram
    participant L as Lifecycle (core)
    participant C as console_io
    participant M as main_assistant
    participant T as talker
    participant U as temp_ui
    participant V as voice_in, usage, task_records
    participant H as agent_hub

    Note over L: App.start: the core's handlers, then the module door
    Note over L: init, in the start order
    L->>C: init: subscribe ResponseReady
    L->>M: init: AgentKit.add(ProfileAgent): AgentProfile + ClaudeSession + SessionTaskAgent, provide ITaskAgent
    L->>T: init: the main tab's TalkerSession, RestartFlow, subscribe InputReceived, TaskUpdated, FocusChanged, FocusSuggested, SessionUsage, PermissionModeChanged, PermissionRequested, PermissionChanged, AgentStateChanged, ModuleStateChanged, and the viewer's and snips' named events
    L->>U: init: subscribe the events it shows
    L->>V: init
    L->>H: init: TaskBoard, Delivery, MessageGate, Focus, Reviewer, handle ListAgents, StartTask, GetTaskStatus, SendToTask, CancelTask, ReportTask, AnswerPermission, SetFocus, DeliverMessage, AgentNotice, ResetRequested, ReviewAccessList

    Note over L: start, same order
    L->>C: start: read terminal 1
    L->>M: start: claim its name, launch its claude in Manual
    L->>T: start: launch the main tab's claude (kept warm), start its inbox loop, send a waiting restart note first
    L->>U: start: serve the page, open the window
    L->>V: start
    L->>H: start: nothing to launch, after a restart the tasks that were open end as failed
```

- **Order:** `resolve_modules` adds, round by round, every module whose providers are already in the order. `agent_hub` lists `ITaskAgent` as optional and `main_assistant` provides it, so the Hub waits for the second round and comes last; the others depend on no module and keep their order from `modules.enabled`: `console_io, main_assistant, talker, temp_ui, voice_in, usage, task_records, agent_hub`. That is safe: every handler is registered in `init`, and all the `init`s run before the first `start`.
- **First reply:** a new `claude` process starts at once, but takes about 6 s until it can first reply (when measured for the spike).
- **Stop** runs in reverse, so the Hub stops first: reports an agent sends while shutting down are refused (logged as warnings, harmless). Each session closes its `claude` process: stdin closed, then killed if it hasn't exited within 3 s (`ClaudeSession.close`).
- **Runtime control:** deactivating `main_assistant` ends its process; the Hub sees no agents and `StartTask` returns `not_available`. Activating it again starts a fresh session (no memory of before), back in Manual.

## Classes

```mermaid
classDiagram
    direction LR
    class ClaudeSession {
        <<infra>>
        +start()
        +send(text, images)
        +interrupt()
        +set_permission_mode(mode)
        +answer_permission(request, allow, message)
        +close()
        +running bool
        +working bool
        +context_tokens int
        +on_event(dict)
    }
    class ITaskAgent {
        <<contract>>
        +info() AgentInfo
        +assign(task) Result
        +message(task_id, text, resume) Result
        +cancel(task_id) Result
        +answer_permission(task_id, allow) Result
        +set_permission_mode(mode) Result
        +reset() Result
        +note(text)
        +request_approval(action, run) Result
    }
    class SessionTaskAgent {
        <<infra>>
        _task, _mode, _permission_mode
        +set_context(key, notes)
        +restart_session() bool
    }
    class PermissionGate {
        <<infra>>
        +on_tool_request(event, accepting)
        +ask(action, run)
        +answer(allow)
        +park(task_id)
        +answer_parked(task_id, allow)
    }
    class HandoffKeeper { <<infra>> }
    class MilestoneFeed { <<infra>> }
    class AgentProfile {
        <<infra>>
        +from_config(agent_id, config, role_block)
        +command(prompt, mode, door, snips)
        +write_folders()
    }
    class ProfileAgent {
        <<infra>>
        profile, session, agent
        +start()
        +stop()
        +door() dict
        +set_access(config)
    }
    class AgentKit {
        <<infra>>
        +add(agent)
        +open(agent_id, config, prompt)
        +take_back(agent)
        +stop()
    }
    class MainAssistantModule { <<module>> }
    class TaskAgentsModule { <<module>> }
    class TalkerModule {
        <<module>>
        _sessions: agent → TalkerSession
        open_tasks, _focus
        +hub(name, args) Result
        +reset_session(session_id)
    }
    class RestartFlow { <<talker>> }
    class AgentHubModule {
        <<module>>
        menu hub.*
    }
    class TaskBoard {
        in agent_hub
        _tasks: id → TaskRecord
    }
    class Focus {
        in agent_hub
    }
    class Delivery {
        in agent_hub
    }
    class MessageGate {
        in agent_hub
    }
    class Reviewer {
        in agent_hub
    }
    class TalkerSession {
        <<talker>>
        partner: agent id
        _inbox, history, cards
        _tags: tag → handler
    }

    SessionTaskAgent --|> ITaskAgent
    SessionTaskAgent --> ClaudeSession : uses
    SessionTaskAgent *-- PermissionGate
    SessionTaskAgent *-- HandoffKeeper
    SessionTaskAgent *-- MilestoneFeed
    ProfileAgent *-- AgentProfile
    ProfileAgent *-- ClaudeSession : creates, closes
    ProfileAgent *-- SessionTaskAgent
    AgentKit --> ProfileAgent : provides its agent as ITaskAgent
    MainAssistantModule --> AgentKit : one ProfileAgent
    TaskAgentsModule --> AgentKit : one ProfileAgent per helper
    TalkerModule --> TalkerSession : one per tab
    TalkerModule --> RestartFlow
    TalkerSession --> ClaudeSession : creates, closes
    AgentHubModule *-- TaskBoard
    AgentHubModule *-- Focus
    AgentHubModule *-- Delivery
    AgentHubModule *-- MessageGate
    AgentHubModule *-- Reviewer
    AgentHubModule ..> ITaskAgent : get_all()
```

`TalkerSession` (`modules/talker/session.py`) holds one tab's inbox, history, cards and `ClaudeSession`; `TalkerModule` is the router that keeps one per agent tab. `cv` and `job_search` build their agents through `AgentKit` the same way as `task_agents`.

The core's lifecycle manager starts all of these modules, and none of them launches another. In the diagram, the arrow with a hollow head means "implements", a plain arrow means "holds and uses", a filled diamond means "is made of", and the dotted arrow means "looks up through the Container".

`ClaudeSession` runs one `claude` process. It knows nothing about tasks or the Talker: it writes messages and interrupts, calls `on_event` for every JSON line, and sets `working` from "message sent" until `result`. Its command can be a callable, read on every `start`, so each new session gets the current permission mode's flags. `SessionTaskAgent` and `ProfileAgent` live in `infra`, not in the `main_assistant` module, so every agent module reuses them without importing another module's internals ([principle 3](../architecture/principles.md)).

The Talker and the Main Assistant are both LLM agents. Each has its own `ClaudeSession`, so each runs its own `claude` process with its own model, prompt, and tools. What differs is their role, and the diagram shows it by which one implements `ITaskAgent`:

- `MainAssistantModule` is the worker. In `init` it builds a `ProfileAgent` (its `AgentProfile`, `ClaudeSession` and `SessionTaskAgent`) and hands it to its `AgentKit`, which registers the agent with the Container as an `ITaskAgent`. `SessionTaskAgent` turns the Hub's calls (`assign`, `message`, `cancel`, `set_permission_mode`) into messages for its session, and the session's results into reports.
- `TalkerModule` talks with you and takes no tasks, so it doesn't implement `ITaskAgent`. When something needs doing, it hands the task to the Hub through the Hub's menu (`hub.start`, `hub.send`, …, as `InvokeTool`) and hears back through `TaskUpdated` events. Commands and events travel through the core, so they aren't drawn here; they're in [Messaging to and from the main app](#messaging-to-and-from-the-main-app).
- `AgentHubModule` holds no reference to any agent module. It asks the Container for every `ITaskAgent` and calls the ones it gets back. A new agent is one more module that provides `ITaskAgent`, and the Hub finds it without any change.

## The Talker on its own

The Talker is a conversation loop with one **inbox**. Everything that should make it speak goes into the inbox (`TalkerSession.put`), and it handles one item at a time, one `claude` turn each (`_run` → `_handle` → `_take_turn`). So it never talks over itself, and the event handlers return at once (no 10 s handler timeout).

Each agent tab has one such loop, a `TalkerSession` with its own inbox and partner agent. A session's inbox gets your words for its tab, its partner's task updates only, and the held items released when you open its tab (`[Focus] the user opened this tab.`); a helper's updates never come into the main tab's inbox. The tables below describe the main tab's session; a helper tab's is the same for its own agent, without the restart and the session theme.

| Inbox item | Comes from | Sent to its session as |
|------------|------------|------------------------|
| You said something | `InputReceived` | your text, as is (`[Spoken] ` before it when it came from the mic), after the `[Usage]` line and any notes |
| Task update: `done`, `need`, `reply`, `failed`, `permission`, when not held | `TaskUpdated` | `[Task update: done] <text>` |
| What a tab held, when you open it | `FocusChanged.released` | `[Focus] the user opened this tab.` and the held updates |
| A suggestion to switch tabs | `FocusSuggested` | `[Suggestion] … suggests the user talks to <agent> directly …` |
| A core card (an access list, a confirm, a message between agents) | `PermissionRequested` | `[Access card from <who>] <the card in words>` |
| Command result worth telling | its own tags (e.g. `hub.start` refused, `hub.status`) | `[Status] <text>` |
| The last launch's reset instructions | the restart note, at `start` | `[Restart] The app was just restarted…` |

`html_viewer.tabs_changed` isn't an inbox item: the Talker keeps the latest and puts `[Viewer] open: <paths>` before your next message. `PermissionModeChanged` works the same way, per tab: `[Mode] <agent id>: auto (from the next task)` (the real agent, e.g. `main_assistant` or `job_search_agent`) goes before your next message in that agent's tab, once. Its prompt says the worker starts in Manual at every launch, so it knows the mode, can tell you, and mentions Auto when it hands over a task. A `need` starting with `Risky:` means the worker, in Auto, paused before a risky step: the Talker says so plainly and passes your answer on with `ASK`.

**Usage, always in view.** The Talker is the real interface (voice, glasses later), so it knows both sessions' usage without asking anyone. It reads the worker's from the `usage` module (`usage.mine`, else the latest [`SessionUsage`](../api/agents.md#sessionusage) it heard), reads its own from its session, and puts both, kept apart, before each of your messages:

    [Usage] worker: context 145k (last call), used 2.3M (incl. resent cache) · you: context 24k (last call), used 0.4M (incl. resent cache) · all agents: used 3.1M

- Tokens only: the `claude` tool's dollar estimate is at pay-as-you-go API prices, not what a subscription bills, so it isn't shown.
- "Context" is the latest call's size, about what each next call resends; "used" adds up every call's tokens, so cached context counts again on each call (work done, not new text).
- "How full are you?" or "how much has this used?" is answered from that line, about either session or both.
- When either context passes `context_warning` (150k), a `[Status]` tells it once (checked with the shared [`ContextWatch`](../api/infra.md#contextwatch)); it warns about that session again only after its context has come back under (a reset or a fresh session) and passed the threshold again.
- For its own context it tells you in a sentence and offers a reset. For the worker's, the `[Status]` says the worker has already been reminded to find a reset point and hands off by itself ([context reminder](#fresh-sessions-and-handoffs)), so it just tells you.

`progress` updates don't go to the inbox: they'd make it chatter. The Hub keeps them and they come back when you ask "how's it going?".

**Peek, don't interrupt.** Every message to the running task interrupts it and costs it a full step at its whole context, plus the automatic "continue". So questions about what it's doing ("what's going on?", "why is it editing that?") are a `LOOK`: the `[Status]` carries the task's last 15 activity lines (its text, and tool calls with their file or command, from [`TaskInfo.activity`](../api/agents.md#taskinfo)). `ASK` is only for answering its question or changing what it does, and never just to say "continue".

**One change per task.** A new request gets its own `WORK` once the running task is done; it isn't folded into the running task with `ASK`. That is what let one task grow to four features and 273k tokens of context (measured in the logs of 2026-10-27). If you ask for new work while a task runs, the Talker says what's running and what pausing or cancelling it would leave unfinished, and you choose: wait, pause it, or cancel it.

**Reset.** A Talker session's reset is the Talker's own (`TalkerModule.reset_session`): from `<<RESET: talker>>`, or the temp UI's Reset button through the `talker.reset` menu item, which only a `you` caller may use. It goes into the inbox, so it happens between turns: the session restarts, and the next message to it starts with `[Context] Your session was just reset…` and the last few exchanges.

**Restart.** The main tab's restart is its own class, `RestartFlow` (`talker/restart.py`):

- **Only the main tab.** `<<RESTART>>` in a helper's tab answers that restarting is the Main Assistant's.
- **A card first.** The tag opens a yes/no `confirm` card (`ctx.permissions.confirm`), in Auto too; the Talker passes your ALLOW on ([risky steps](../architecture/permissions.md#risky-steps-ask-even-in-auto)).
- **Reset instructions.** On your Allow, `RestartFlow.ask` asks the worker for them: what was being worked on, what is done, what is left, which notes to read, every change in the Pending changes table of `docs/next-steps/README.md` that waits on a restart (its note and the hand checks now due), and which helpers it started.
- **How it asks.** If the worker holds a task, the request goes into it with `hub.send` and `pause`. With no task, or when its task only holds a question for you, it goes as a small task of its own (`hub.start`); the question stays open and is listed in the note.
- **Open questions never stop a restart.**
- **The worker's reply.** It updates the task's change note, then replies with the instructions and a last line `RESTART_READY` (read with `agent_tags.last_line` in `RestartFlow.on_worker_update`).
- **The app's own state section.** Under the instructions the Talker adds one (`RestartFlow.app_state`): the tab you were in, every agent with its description and mode, each open task with its state and any question waiting on you (behind a **!** or not, with `(context: <key>)` when it has a context key), then what a restart does (everyone back in Manual, no task carried over, launched helpers gone, autostart ones back idle, usage from zero, the waiting changes loaded).
- **Then it restarts.** The Talker saves both to `restart_note` (`.claude/state/reset-instructions.md`) and sends the `ShutdownRequested(restart=True)` command (the core handles it).
- **Fallback.** If the worker can't be reached, its task fails, or it doesn't answer within `restart_timeout` (120 s), the Talker saves its own last few exchanges instead and restarts anyway.
- **The next start.** The note is the main tab's first input (`[Restart] The app was just restarted…`), and it is deleted once that turn has run. The Talker tells you where things stand and waits for your go.
- **Any stop that isn't a restart** also deletes a leftover note.
- This builds on the `HANDOFF:` lines and the worker reset (both stay within one launch). A restart carries the same kind of note across launches.

```mermaid
flowchart TB
    Wait["Wait for the next inbox item (_run)"] --> Send["Send it to the Talker session (_take_turn)"]
    Send --> Reply["Turn ends (result)"]
    Reply --> Split["Split the reply: text and tags (split_tags)"]
    Split --> Print["Publish the text as ResponseReady<br/>(correlated if it answers your input)"]
    Split --> Tags["Run each tag's handler (_tags):<br/>most call a hub.* item"]
    Tags -- "result to tell (LOOK, refused)" --> Queue["Put [Status] item in the inbox"]
    Print --> Wait
    Queue --> Wait
```

**Tags.** Each tab's tags act on its partner agent. Every task has an id; the Talker module remembers each agent's open task (`open_tasks`, kept from `TaskUpdated`), so the Talker itself never writes one. Every `hub.*` below is an item on the Hub's menu, sent as `InvokeTool` by `TalkerModule.hub` through the router and the gate:

| Tag | Runs |
|-----|------|
| `<<WORK: task>>` | `hub.start(text, agent_id=its partner, context)`, context = the last few exchanges; the Hub's item sends on `StartTask` |
| `<<LOOK>>`, `<<LOOK: agent>>` | `hub.status(task_id)` for its partner's task, or the named agent's; the result, with recent activity, comes back as a `[Status]` item |
| `<<ASK: text>>` | `hub.send(text, task_id)`: a question, extra instruction, or your answer to a NEED; the Hub's item sends on `SendToTask(resume=true)` |
| `<<PAUSE: text>>` | `hub.send(text, task_id, pause=true)`: `SendToTask(resume=false)` |
| `<<PASS>>` | `hub.send(text=your message as typed, agent_id=its partner)`: into the agent's open task, or a new task if it has none |
| `<<CANCEL>>`, `<<CANCEL: agent>>` | `hub.cancel(task_id)`: `CancelTask` |
| `<<AGENTS>>` | `hub.agents`; the list comes back as a `[Status]` item, only when you ask |
| `<<FOCUS: agent>>` | `hub.focus(agent_id)` (the Talker only), after you said so |
| `<<ALLOW>>` / `<<DENY>>` | An agent's card: `hub.answer(task_id, allow)` (the Talker only; the Hub passes it to the agent). A core card: the `AnswerPermissionRequest` command. Only after you've said yes or no. The app holds it to that: the tag counts only in a turn your message started, for a card that was already open when the message arrived (`open_card`, `card_clock`). In any other turn (a task update, a status, a card being read out) it is dropped, logged as a warning, and the Talker is told on a `[Status]` line before its next input; the card stays open |
| `<<MODE: manual>>` | `hub.mode(agent_id, manual)` (the Talker only; it sends on `SetPermissionMode`), when you ask to switch the agent back to Manual. Any other mode is refused with a `[Status]` saying only you switch to Auto, with the button |
| `<<RESET: talker \| worker>>` | Not a Hub item: resets its own session itself (`reset_session`), or sends the `ResetRequested` command for its partner (the Hub handles it), only when you ask |
| `<<RESTART>>` | A `confirm` card first (in Auto too); on your Allow, `hub.send` or `hub.start` asking for reset instructions, then the `ShutdownRequested(restart=True)` command ([Restart](#the-talker-on-its-own) above), only when you ask for a restart |
| `<<SHOW: path>>` | Not a Hub item: `show_page` → `IPageOpener` (the HTML viewer's `viewer.open`), opening an HTML file in the [HTML viewer](#html-viewer), only when you ask it to open one |
| `<<SHOW: path \| "quote" \| heading>>` | Not a Hub item: the same, with the quote and heading (the HTML viewer's `viewer.highlight`), opening the file and highlighting the quoted part, when it's talking about one part of a page. If the quote isn't on the page, a `[Status]` says so |
| `<<THEME: words>>` | Not a Hub item: in the reply to your first message, up to five words about it, published once as `SessionTheme` for the [log folder](../architecture/core.md#logging) name. Without it, the first words of your message are used |

**Talker prompt, in short** (`talker/prompt.py`, one design for every tab):

- You're the voice of a personal assistant; keep replies short and conversational.
- You can't do work yourself, so hand anything substantial over with `WORK`; never claim work is done until a `[Task update: done]` arrives.
- Infer from context whether the user means continue, pause, or cancel, and never ask them for keywords.
- You and the Main Assistant are one assistant to the user.
- The facts about the system: what the Main Assistant can read and write, the worker's permission mode (Manual at launch; only the user switches to Auto), that only the user allows or denies a permission request, and where the logs are. It must not state anything about the system beyond those facts.
- HTML files always open in the HTML viewer: it writes the path (the chat shows an Open in viewer button) and never offers or asks for the default browser.
- A `[Viewer] snip` line means an image of part of a page is attached; it answers about the image, and hands real work on it to the Main Assistant with the snip's path.
- With the door, a note says its `modules` tools reach every module's menu, for quick things.

## The Main Assistant on its own

`SessionTaskAgent` turns `ITaskAgent` calls into session messages and session events into reports. Every big agent runs on it; this section says "the Main Assistant" for the one you meet first. It keeps an internal **mode** (`_Mode`, ten values); outside it is only `active` or `idle` ([`AgentState`](../api/agents.md#agentstate): idle in `idle` and `paused`, active otherwise), and the Hub's `TaskState` is the task's view.

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> working: assign → send task (or an answer, the same task id)
    paused --> working: assign → drops the stopped task for the new one
    working --> settling: result, no tag (or its card open) → report turn_end
    settling --> idle: the Hub answers wait → drop the task (session and open approval kept for it)
    settling --> idle: the Hub answers done → report done
    settling --> closing_tabs: done, but it used Chrome and closed no tab → one more turn
    closing_tabs --> idle: result → report done
    settling --> working: an approval's outcome came meanwhile → send it
    settling --> replying: a message came meanwhile → send it
    working --> idle: result is an error we didn't cause, or the process exited → report failed
    working --> asking: result ends with NEED → report need, drop the task
    asking --> idle: the Hub has the report
    working --> interrupting: message()
    interrupting --> replying: interrupted result → send wrapped message
    replying --> working: result → report reply, then send continue (resume)
    replying --> paused: result → report reply (no resume)
    paused --> working: message(resume) → send it
    paused --> replying: message(no resume) → send it
    paused --> idle: cancel()
    working --> cancelling: cancel() → interrupt (also from replying, interrupting)
    cancelling --> idle: interrupted result, or the process closed after cancel_timeout
    working --> compacting: HANDOFF, an agent with Chrome → /compact
    compacting --> working: result → send the continued-after-compacting message
```

- **A question is a message:** after a `NEED` the agent holds no task and takes new work. The answer comes back as `assign` of the same task id with `question_key` set: in the live session if that still has the question (nothing ran since), otherwise in a fresh one, whose first message adds the module's notes for the key (`set_context`; by default the handoff note). Design: [questions are messages](../architecture/agents.md#questions-are-messages).
- **The Hub decides wait or done:** a turn with no tag, or with its card still open, puts the agent in `settling` (active, so nothing new is given to it; a message meanwhile is held) and sends `turn_end` with the task's key.
  - **`wait`:** the task ends waiting. It is dropped like a `need` (`_asked` set, so the live session takes it back), its open approval parked in the gate (`PermissionGate.park`), and what came while settling goes to the Hub as the task's `progress`; the agent is idle and free. An approval answered later reports its outcome the same way, and the Hub gives the task back with it.
  - **`done`:** the end-of-task Chrome check, then `done`; a message or outcome that came meanwhile carries the task on instead. If its card was answered meanwhile and the action is still running, it waits for the outcome.
  - Design: [a waiting task ends with a note](../architecture/agents.md#task-state).
- **Interrupt isn't failure:** in `interrupting` the agent knows it caused the `error_during_execution` result ([spike finding](spike.md#findings)) and doesn't report `failed`. A turn that finishes on its own before the interrupt lands drops the message and ends as a normal turn (logged).
- **`message` and `cancel` return as soon as the interrupt is sent**; the rest happens as events arrive. So the Hub never waits on the agent while the agent is reporting to the Hub.
- **Cancel fallback:** if no `result` arrives within `cancel_timeout` (5 s) of the interrupt, the process is closed; the next task starts a fresh session.
- **Reports and events while working:**
  - every `assistant` text or tool call → `AgentActivity` (the worker pane, terminal 2)
  - a text note mid-turn → `ReportTask(progress)`
  - a `STATUS:` line → `ReportTask(milestone)`
  - `state` changes (active / idle) → `AgentStateChanged`
  - every call (and each turn's result) → [`SessionUsage`](../api/agents.md#sessionusage), when the numbers changed

### Fresh sessions and handoffs

Every call resends the session's whole conversation, so the cost of a step grows with everything before it. Measured 2026-10-27: one task carried four features and grew from 39k to 273k tokens a call. Its code edits were also poorly batched: the same file edited again and again, each edit a full step at that size. So ([decision](../architecture/decisions.md#decided)):

- **A fresh session per task** (`fresh_sessions = true`): `assign` closes a used session and starts a new one, back at the fixed base of about 31k when measured (system prompt and tools). The task text and its change note in `docs/next-steps/` carry what it needs; decisions live in the docs, not in an old conversation.
- **Handoffs inside a task:** the prompt asks it to judge whether a task holds separate, big parts. If so, after each part it updates the docs, writes what's done and next into the change note, and ends with `HANDOFF: <note>`. The agent closes the session, starts a fresh one, and sends `Task, continued in a fresh session: <text> … read the handoff in <note> first`. Same task id, so the Hub and Talker see a `progress` report, not a new task. After `max_handoffs` (3) in one task it asks you (`need`) instead.
- **Chrome agents hand off in place:**
  - Chrome ties an agent's tab group to its `claude` session id, so a new process loses the tabs while `/compact` keeps them (tested on 2026-11-10: `/clear` gave a new id and lost the tab, `/compact` kept both).
  - An agent started with `--chrome` (the job agent) answers a `HANDOFF:` by compacting its running session (mode `compacting`), then sends "Task, continued after your context was compacted …" with the note; messages that arrive meanwhile go in after it.
  - If the compact fails, it starts a fresh session as above, and the note's URLs reopen the tabs.
  - Every agent's prompt says to put each tab's URL and state in the note and save form work before a `HANDOFF:`. A new task still starts fresh.
- **Chrome agents close their tabs:**
  - Every agent's prompt says to close a tab (`tabs_close_mcp`) once its page is done, and the rest before the final reply, except one the user should act on (a filled form for you to submit), named in the reply.
  - Tabs stay across a handoff, while a question is open, and when a task is cancelled or fails, so you can see where it stopped.
  - If a task used Chrome and its last turn closed no tab, the app sends one short turn (mode `closing_tabs`) asking it to close what it no longer needs before it reports the task done.
  - Listing and closing its own tabs asks no card.
- **Reset** ([`SessionTaskAgent.reset`](../api/infra.md#sessiontaskagent), from `ResetRequested`): idle, the session closes now; mid-task, it gets a message asking for a handoff note, and its `HANDOFF:` reply hands off as above.
- **Context reminder** (`context_reminder = 150000` in an agent's config, 0 = off):
  - The first time the worker's context passes it during a task, `SessionTaskAgent` sends a `[Context check]` message the same way as a mid-task message (it interrupts the current step, then carries on): find a safe point, write what's done and next into the change note, and end with `HANDOFF:`, which hands off as above.
  - Once per crossing (the shared [`ContextWatch`](../api/infra.md#contextwatch)); a fresh session re-arms it.
  - While the task waits on you (a permission request) it's held and sent once the task works again.
  - You hear about it through the Talker's own warning and the `progress` "Handed off…" report.
- **Batching**, with no interrupts and no extra steps: an interrupt costs a full step and balloons the context, which is what batching is meant to prevent.
  - **The prompt.** The worker's prompt always says to read each file once and make all its changes in one pass, and that this never means skipping the architecture-check, tests or ruff.
  - **The edit hook** (`scripts/hooks/edit_tracker.py`, `.claude/settings.json` matcher `Edit|Write|MultiEdit|NotebookEdit`) adds a note to the edit itself on the second edit to a file in a task, once per file.
  - **How the hook knows the task.** The agent's process carries `ASSISTANT_AGENT`, `ASSISTANT_TASK_FILE` and `ASSISTANT_EDIT_NOTE` (from `hook_env`); `SessionTaskAgent` writes the task id to that file at each `assign` (`.claude/state/<agent id>-task.txt` in its workspace), so the count survives handoffs.
  - **The log.** `SessionTaskAgent` logs the same moment (main log, and `batching note: a.md` in the worker's pane).
  - **Off switch:** `edit_note = false` in the agent's config (the prompt line stays).
  - **Your own Claude Code sessions** get the hook for `Edit` and `Write` only, with a note on every repeat.
- **Debugging and broad searches** go to the `debugger` subagent (Claude Code's own subagents, `.claude/agents/debugger.md`, sonnet): it loops in its own small context and returns only the cause, the fix, and the proof. It runs inside the Main Assistant's process, so the Hub doesn't see it as a task; stopping the Main Assistant stops it too.

```mermaid
stateDiagram-v2
    working --> working: result ends with HANDOFF (under max) → report progress, fresh session, send the continued message naming the note
    working --> compacting: the same for an agent with Chrome → /compact in this session
    compacting --> working: compacted → send the continued-after-compacting message (if it failed, a fresh session)
    replying --> working: reply ends with HANDOFF (asked to reset, or the context reminder) → hands off the same way
    working --> asking: HANDOFF after max handoffs → report need (the answer starts a fresh session on the note)
```

### Loading new code

After changing a main-app module and passing its tests, the Main Assistant loads it with a menu call, never a line in its reply: `modules.reload` with the module's id (and `now` to cut in on a busy module, only when you asked for that), or `modules.add` with the package of a brand-new one ([reloading](../architecture/core.md#reloading-a-modules-code)). Both are items on the core's menu, reached through the door like any tool. There is no `RELOAD:` or `ADD_MODULE:` line any more.

- **One road, Manual and Auto alike:** the call passes the core's one gate. The items are marked `ask="always"`, so the permissions handler shows you a confirm card, and on your Allow the core sends `ReloadModule` or `AddModule` itself. No module may send those commands.
- **The call answers at once** ("Asked the user on a card"): nothing is loaded yet, and the old code still runs. The task doesn't wait on the card.
- **Then:** the outcome (allowed and done, allowed but failed with the old code kept, or denied) reaches the agent later as a `[permissions]` note at the end of a message, never inside the turn that made the call.
- **So the call is its last step:** the shared door note in its prompt (`DOOR_PROMPT`) tells it to run, test and claim nothing that needs the new code before that note, not to call again, and to say in its summary that the load waits on your card and what to check once it's in. Only the prompt holds this ([rules only a prompt enforces](prompt-only-rules.md)).
- **Its own module:** `now` on the module that runs the caller is refused ("your own module"), since it would cut the session and lose the task. The check is in the menu item's own code, which runs after your Allow, so the card still shows and the refusal arrives as the outcome note. Without `now` the reload of its own module waits until its task has ended. Core, contracts, `infra` and `app_kit` changes still need a restart, which its prompt says.
- **Module agents never load code:** the developer rules tell them to say in their summary what needs loading.
- **Known wait:** a reload waits while the module to reload is busy (`busy()`), up to `core.reload_idle_timeout`, then fails, unless `now`. The Agent Hub is busy while any agent holds a task or a message waits on a card.

### Permission mode

Each agent runs in one of two [`PermissionMode`](../api/agents.md#permissionmode)s. The mode lives in memory in `SessionTaskAgent` and in the core's Callers port, and every launch starts in **Manual**: it isn't saved.

| Mode | What it does | `claude` flags |
|------|--------------|----------------|
| **Manual** (default) | Edits in the repo and the allowed commands run without asking; everything else shows an Allow / Deny card | `--permission-mode acceptEdits`, the `--allowedTools` standing rules, `--permission-prompt-tool stdio` |
| **Auto** | Full permissions, no cards, except `git push`, which is refused. It pauses on its own before very risky steps | `--permission-mode bypassPermissions`, `--disallowedTools` with `git push` and `git push *` for PowerShell and Bash, `--settings` with the push hook, the same standing rules and prompt tool, plus the risky-step rule in its prompt |

- **Who switches:** `SetPermissionMode(agent_id, mode)` goes to the core ([D2](../architecture/decisions.md)), handled by `App._set_mode`.
  - Its Callers port records the mode, then the core calls the agent's `set_permission_mode` (the old mode is put back if the agent refuses). The agent publishes `PermissionModeChanged(agent_id, mode, applies, answered)`.
  - Auto only when the stamped sender is you (the temp UI's toggle in that agent's tab) or the core.
  - The Talker can only switch back to Manual (`<<MODE: manual>>`, through `hub.mode`, which the Hub sends on), and the Main Assistant has no route to the command.
  - An agent's own switch to Auto is refused unless Callers already says Auto.
- **When it takes effect** (`applies`):
  - **idle:** `now`. The next session's command is built for the new mode, since `ClaudeSession` reads its command on every start.
  - **to Auto while a task runs:** `now`.
    - The process isn't switched to `bypassPermissions` live: the `git push` block (the launch rules and the hook) is set at launch and can't be added to a running process.
    - It keeps its Manual mode and the agent's `PermissionGate` answers its permission requests: every tool is allowed with no card, except a PowerShell or Bash command that runs `git push` anywhere in it (`is_git_push`, the same pattern as the hook), which is refused.
    - A card already open for a tool is answered the same way, and the Hub closes it (`permission allowed (Auto)`).
    - Mid-turn the session is interrupted with the Auto rules (the risky-step rule included), answers briefly, then carries on; while it waits on you, the rules go with your next message.
    - The next task or handoff starts a real Auto session.
  - **to Manual while a task runs:** `now`. A process started in Auto is switched with the `set_permission_mode` control request (`acceptEdits`); one started in Manual just stops being answered by the agent, so cards come back. The session gets the Manual rules with its next message (no interrupt). If the control request fails, it's `next_task`.
- **Risky steps in Auto:** the prompt tells it to end its turn with `NEED: Risky: <what and why>` before deleting data beyond the task, rewriting git history, changing secrets or settings, installing or removing packages, spending money or calling a paid service, sending anything outside the machine, or anything else hard to undo, and to ask when unsure. It reuses the normal `need` path; your answer gives the task back through `SendToTask`. This rests on the model's judgment, not a hard stop.
- **The one hard limit:** the `git push` block holds under `bypassPermissions` with no prompt (checked against the real `claude`, 2026-11-02). It is held three ways; the hook and the gate read one shared pattern (`infra/git_push.py`), the launch rules don't:
  - the launch rules (`AUTO_BLOCKED`, plain prefix rules) refuse a command that starts with `git push`;
  - the PreToolUse hook `scripts/hooks/block_git_push.py`, which `agent_profile.push_hook` passes in `--settings` to a session started in Auto, refuses a push anywhere in a command (`git -C x push`, `git -c a=b push`, `git --git-dir x push`, a quoted `git.exe`);
  - `is_git_push` in the `PermissionGate` refuses it for a session switched to Auto live.
  - It does not catch a push inside a script or behind an alias.
- **What Auto never skips:** the core's `ask="always"` menu items (a reload or an add of code among them), and the Talker's restart card.

**Worker prompt, in short** (`WORKER_PROMPT` and `COORDINATOR_BLOCK` in the `main_assistant` module, with the shared block from `AgentProfile`):

- You're the Main Assistant doing tasks handed to you; you and the Talker are one assistant to the user.
- Your exact access is listed (built from config: folders and the allowed commands, by mode: in Manual, if a task needs more, just use the tool and you're asked; in Auto, full permissions except `git push`, plus the risky-step rule above).
- Before each major step write one short progress line.
- If you need a decision from the user, stop and end your turn with a last line `NEED: <question>`; when finished, end with a short summary of what you did.
- Every step resends the whole conversation, so batch reads and edits (read each file once, all its changes in one pass; this never means skipping the architecture-check, tests or ruff), split separate big parts across handoffs (`HANDOFF: <note>`), and keep decisions in the docs.
- Hand debugging loops and broad searches to the `debugger` subagent.
- To show the user an HTML file, write `<<SHOW: full path>>` on its own line, never open it in the default browser.
- To load changed module code, call `modules.reload` or `modules.add` on the core's menu as the last step ([above](#loading-new-code)).
- As the coordinator: use the Hub's menu (`hub.agents`, `hub.start`, `hub.status`, `hub.send`, `hub.cancel`, `hub.suggest_focus`) and launch a helper (`agents.launch`) only when the user asked for one.

**Messages it sends to its session:**

| When | Text |
|------|------|
| New task (in a fresh session) | `New task: <text>` plus `Context: <context>` |
| Mid-task message | `[The user interrupted your task with a message. Answer it briefly; you'll be told when to continue.] <text>` |
| Continue | `Continue the task from where you left off.` |
| After a handoff (in a fresh session) | `Task, continued in a fresh session: <text>` … `wrote a handoff in <note>. Read it first…` plus `Context: <context>` |
| After a handoff kept in the session (an agent with Chrome) | `Task, continued after your context was compacted: <text>` … `You wrote a handoff in <note>. Read it first…` |
| Reset mid-task (as a mid-task message) | `The user asked to reset your session. … end with the line HANDOFF: <that note's path>.` |
| Context reminder (as a mid-task message) | `[Context check] Your context is at <n>k, past <limit>k: … Find a good reset point … end with HANDOFF: <that note's path>.` |
| Answer to a NEED (the same task, assigned again) | `Answer to your question in task <id> ("<question>"): <answer>`; in a fresh session plus `[App] This is a fresh session: …` and the module's notes for the question's key |
| An approval's outcome (a helper launch) | `[App] <action>: <outcome> Continue the task. …` |
| Before a Chrome task ends, if its last turn closed no tab | `[App] Before this task ends: you used Chrome in it. Close each of your Chrome tabs you don't need any more …` |
| After a live mode switch, at the end of its next message | `[App] The user switched you to <Manual or Auto> mode. From now on: …` |
| The Hub's feed, at the end of its next message | the waiting lines as one block (other agents' milestones and ends, focus moves, notices; the `[permissions]` note with a reload's or an add's outcome is one of them) |
| Resume from pause | the text as is |

## Talking to each other: a whole conversation

This, and [a message there and back](#a-message-there-and-back-through-the-core), hold for every tab's pair: they show the main tab's Talker; a helper's tab runs the same with its own Talker. The Talker's arrows to the Hub are `hub.*` items; the command each one becomes is in brackets.

```mermaid
sequenceDiagram
    actor You
    participant C as console_io / temp_ui
    participant T as talker
    participant H as agent_hub
    participant M as main_assistant
    participant V as the worker pane

    You->>C: "Write three poems about Seoul into poems.txt"
    C->>T: InputReceived
    Note over T: turn: reply + WORK tag
    T->>C: ResponseReady "On it, I'll have the assistant do that."
    T->>H: hub.start [StartTask]
    H->>M: assign(task)
    M-->>H: ok (returns at once)
    H-->>T: ok(task_id)
    M-->>V: AgentStateChanged(active)
    loop while it works
        M-->>V: AgentActivity (text, tool calls)
        M->>H: ReportTask(progress)
    end
    You->>C: "Tell me a joke meanwhile"
    C->>T: InputReceived
    T->>C: ResponseReady (joke)
    M->>H: ReportTask(need, "Modern or traditional style?")
    Note over M: drops the task: idle, free for other work
    H-->>T: TaskUpdated(need, idle)
    Note over T: inbox: [Task update: need] → turn
    T->>C: ResponseReady "Quick question: modern or traditional?"
    You->>C: "Modern"
    C->>T: InputReceived
    Note over T: turn: ASK tag "modern"
    T->>H: hub.send [SendToTask("modern", resume)]
    H->>M: assign(same task id, "Answer to your question …"): no interrupt
    M->>H: ReportTask(turn_end): the Hub answers done
    M->>H: ReportTask(done, "Wrote 3 poems to poems.txt")
    H-->>T: TaskUpdated(done)
    T->>C: ResponseReady "Done: three poems are in poems.txt."
    M-->>V: AgentStateChanged(idle)
```

The mid-task question flow (interrupt → reply → continue) is on the [architecture page](../architecture/agents.md#messages-and-cancel).

## Rules that keep it from locking up

- **Nobody waits on a `claude` turn inside a handler.** Event handlers queue; `assign`, `message` and `cancel` return once their message or interrupt is written.
- **The Hub is the only one that changes task state**, and from commands (`StartTask`, `SendToTask`, `CancelTask`, `ReportTask`, `AnswerPermission`), so dropped events never corrupt it. One event is read too: a `PermissionModeChanged` that answered an open card closes that card on the board.
- **One turn at a time per session.** The Talker's inbox and the agent's mode guarantee nothing is written to a session mid-turn except an interrupt.
- **The Talker waits on nobody:** while the Main Assistant works or is paused, the Talker keeps chatting.
- **Nobody waits on a question:** an agent that asked you something has ended its turn and takes other work; your answer goes back as a message whenever you give it.
- **Nobody waits on a card or a child:** a task whose turn ended with its approval card open, or with child tasks still running, ends waiting; its agent is free, and the outcome gives the task back.
- **A message never cuts into a turn** unless it's a parent's own `hub.send` to its child, or the Talker's: other agents' messages and modules' `DeliverMessage` wait for the turn's end.
