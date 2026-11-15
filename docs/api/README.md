# API Reference

Every public class and function, grouped by area. Check here before writing something new. If it already exists, reuse or extend it.

Each group links to a page with full signatures, parameters, return values, errors and examples. For how the pieces fit together, see the [architecture overview](../architecture/README.md). For which module handles, sends, and listens to each type, see the [module library](../architecture/module-library.md).

Modules may use **Modules**, **Messaging**, **Tools**, **Module control**, **Agents**, **Infrastructure**, and **App kit**; their tests also use the **Test kit**. **Core host** is internal to `assistant.core`; it's listed so nothing gets duplicated.

**♻ Reusable** marks a part built once and shared ([principle 13](../architecture/principles.md)). Its entry starts with **Reusable · Used by: …**.

## ♻ Reusable parts

**Check the [reusable parts index](reusable.md) before writing a helper.** One line per part (name, kind, purpose, where, used by), sorted by where it lives:

- **Contracts** (`assistant.contracts`): `ModuleProtocol`, `Menu` (with `ask` / `ask_when`), `ModuleContext`, `ctx.logs`, `ctx.store` (`ModuleStore`), `ctx.permissions` (with `request_set`, `confirm`), `Manifest`, `Command.sent_by`, `AccessItem` and the access cards (`PermissionRequested` with its `confirm` card, `AnswerPermissionRequest`, `PermissionChanged`), `ReviewAccessList`, `AddCardNotes`, `ShutdownRequested`, `InputReceived`, `ResponseReady`, `IToolProvider`, `ITaskAgent` (with `request_approval`, `reset`), `AgentState`, `DeliverMessage`, `IAgentNames` (with `mode`, `is_you`), `ModuleContext.withdraw`, `AgentActivity`, `SessionUsage`, `PermissionMode`, `SetPermissionMode`, `PermissionModeChanged`, `SetFocus`, `FocusChanged`, `FocusSuggested`, `AgentNotice`, `ResetRequested`, `QuestionKind` (with `RISKY_PREFIX`), `MAX_SNIPS`, `PASTED_FILE`, the Hub's menu, `IPageOpener`, `IVoice`, `StartListening`, `StopListening`, `ListeningState`, `VoiceState`, `VoiceTranscript`
- **Voice service** (`voice_service`, inside `voice_in`'s folder): its `/ws/listen` messages and its own parts are on the voice module's page ([voice](../../src/assistant/modules/voice_in/docs/voice-service.md))
- **Main-app helpers** (`assistant.infra`): `load_config`, `setup_logging`, `LogSession`, `LogSink`, `write_line`, `theme_slug`, `write_atomic`, `versioned`, `ClaudeSession`, `claude_command`, `path_rule`, `SessionTaskAgent` (with `set_context`), `default_context`, `PermissionGate`, `git_push` (`runs_git_push`, with `push_hook`), `HandoffKeeper`, `LastLineTags`, `UsageMeter`, `AgentKit` (with `AGENT_USES` / `SENDS` / `PUBLISHES` / `LISTENS`), `AgentProfile`, `manual_claude_mode`, `access_items`, `granted_config`, `request_access`, `module_roots`, `module_folder`, `in_module_folder`, `data_folder`, `copy_data_once`, `repo_claude_md_files`, `developer_rules`, `MilestoneFeed`, `session_usage`, `ContextWatch`, `agent_tags`, `show_page` (with `open_page`), `mcp_door`, `check_agent_id`, `free_agent_id`
- **Shared with the independent apps** ([`app_kit`](app_kit.md)): `window` (with `window_profile`), `load_layered`, `local_path`, `merge`, `module_docs`, `CompanionApp`, `CompanionHandover`, `launch_env`, `local_guard`
- **For tests only** ([`assistant.testkit`](testkit.md)): `make_config`, `wait_until`, `pre_grant`, `pre_grant_kinds`, `module_config`, `stand_in`, `free_port`, `sample_card`, `ui_port`, `read_events`, `Speaker`, `Calculator`, the fake `claude` (`FAKE`), `FAKE_JOB_UI`, `start_hub`, `next_matching`, `report`, `StubSession`, `StubContext`, `FakeAgent`, `agent_module`, `status`, `request`, `post`, `next_item`, `FakeVoiceIn`, `clip_event`, `dropped_event`
- **Core host** (`assistant.core`, internal): `add_app_folders` (every module's `app/` folder on the import path), `add_module_folders`, `Callers`, `CoreDoor` / `ModuleDoor`, the store port (`StateStore` / `StorePort`, behind `ctx.store`), `MenuTable`, the ask-first gate (`dispatch_tool(confirm=)`), the strict `ScopedContext.send` / `publish` (`CONTROL`), `PermissionsHandler.confirm`, the Event Bus (`ctx.subscribe` / `ctx.publish`), the contracts' surface (`scripts/record_contracts.py`)

## Groups

### [Modules](modules.md)
Writing a module: lifecycle, manifest, and its context. `from assistant.contracts import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`ModuleProtocol`](modules.md#moduleprotocol) | protocol | ♻ The one interface every module implements: `manifest`, `menu`, `init`, `start`, `stop`, `busy`, `export_state` |
| [`Menu`](modules.md#menu) | part | ♻ A module's actions: `@menu.item(...)` on its methods; checked arguments; `ask` / `ask_when` (a confirm card first, through the core's gate); `get`; the core offers it through `InvokeTool` |
| [`Manifest`](modules.md#manifest) | data | ♻ Module id, one-line description, its contracts (`uses`: looked up at each call, no start order), the modules it `needs` (by id) and its pip `packages` (both from its `module.toml`; `scripts/install_module_packages.py` installs the packages), the commands it handles and sends (strict), the events it publishes (strict) and listens to, its named events, its permissions |
| [`ModuleContext`](modules.md#modulecontext) | interface | ♻ A module's only access to the app: events (typed and named), commands (`send` strict and stamped; control commands only from you), contracts (`provide`, `withdraw` one back), config, logging |
| [`ctx.logs`](modules.md#modulecontextlogs) | interface | ♻ This launch's log `folder()` and files (`sink(name)`), owned by the core (`ModuleLogs`) |
| [`ctx.store`](modules.md#modulecontextstore) | interface | ♻ A module's small state, kept across an app restart: `load`, `save`, `clear` (`ModuleStore`); the core keeps one file per module |
| [`IPageOpener`](modules.md#ipageopener) | contract | ♻ The page-opener slot: `open(path, quote, heading, front)`; a page-viewer module provides it, the Talker, temp_ui and the workers' SHOW tags use it, so no core module names the viewer |
| [`ctx.permissions`](modules.md#modulecontextpermissions) | interface | ♻ `has` / `request` a permission, `request_set` a whole access list, `own_agent`, `granted` / `ask` one item for an agent, `confirm` a risky step on a yes/no card (Auto never skips it) (`ModulePermissions`); forwards to the core's permissions handler |
| [`Contract`](modules.md#contract) | base class | Base for capability interfaces resolvable through DI |
| [Contract versions](modules.md#contract-versions) | section | `assistant.contracts.VERSION` (1) and a module's `contracts = N` line in its `module.toml`: a module asking for newer contracts than the app has is refused alone (`check_contracts`, `NeedsNewerContracts`) |

### [Messaging](messaging.md)
Commands, events, and results. `from assistant.contracts import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`Message`](messaging.md#message) | data | Base with `id`, `correlation_id`, `timestamp` |
| [`Command`](messaging.md#command) | data | Base for requests with exactly one handler; `sent_by` ♻, the sender the core stamps. Control is always a command, never an event |
| [`Event`](messaging.md#event) | data | Base for notifications with any number of subscribers |
| [`Result`](messaging.md#result) | data | Outcome of every command |
| [`Status`](messaging.md#status) | enum | `ok`, `invalid_arguments`, `not_available`, `failed`, `timed_out`, `cancelled` |
| [`InputReceived`](messaging.md#inputreceived) | event | ♻ User input from any source |
| [`ResponseReady`](messaging.md#responseready) | event | ♻ A reply to present, correlated to its input |
| [`ShutdownRequested`](messaging.md#shutdownrequested) | command | ♻ Asks the host to shut down or restart; a command the core handles, sent only by modules that declare it |
| [`SessionTheme`](messaging.md#sessiontheme) | event | A few words about the session, for its log folder name |
| [`ModuleEvent`](messaging.md#moduleevent) | event | ♻ A module-owned event matched by name (one add-on to another, `<id>.<what>`): `ctx.publish_named` / `subscribe_named` / `unsubscribe`, no restart for a new one; with `event_name_ok` and `SubscriptionHandle` |
| [`MAX_SNIPS`, `PASTED_FILE`](messaging.md#snip-constants) | constants | ♻ The snips sent with one message (3); a pasted image's `file`. The page viewer's tabs and snips are its own named events, on its module page |
| [`AccessKind`](messaging.md#accesskind), [`AccessItem`](messaging.md#accessitem), [`AccessNote`](messaging.md#accessnote) | data | ♻ One line of an access list (`workspace`, `read`, `write`, `python`, `command`, `chrome`, `message`) and a card's notes |
| [`AccessDenied`, `AccessPending`](messaging.md#accessdenied-accesspending) | exceptions | ♻ From `request_set`: you denied the list; the list waits on a card |
| [`PermissionRequested`](messaging.md#permissionrequested) | event | ♻ A card for you: an access list, an agent's grant or revoke, a message, or a `confirm` card for a risky step |
| [`AnswerPermissionRequest`](messaging.md#answerpermissionrequest) | command | ♻ Your answer to a card; `keep` is the ticked items, `remember=False` a message card's Allow once. A control command: only you or a relay (the Talker) may send it |
| [`PermissionChanged`](messaging.md#permissionchanged) | event | ♻ A grant was saved, denied or revoked; closes the card |
| [`ReviewAccessList`](messaging.md#reviewaccesslist) | command | ♻ The core asks for an access list's review before its card shows; the Hub handles it (the core never starts a task) |
| [`AddCardNotes`](messaging.md#addcardnotes) | command | ♻ A review's notes for the waiting card (`reviewed=False`: "not reviewed"); the core handles it |
| [`IVoice`](messaging.md#ivoice) | contract | ♻ The voice contract: `listen(session_id, destination)`, `finish(session_id)`, with `VoiceDestination`; `voice_in` provides it |
| [`StartListening`](messaging.md#startlistening) | command | ♻ Turn the mic on; `send_as_input` decides whether the Talker gets the text |
| [`StopListening`](messaging.md#stoplistening) | command | ♻ Turn the mic off; the result has the final text. `discard=True` throws it away (the clear button) |
| [`ListeningState`](messaging.md#listeningstate) | enum | ♻ `idle`, `starting`, `listening`, `dropped`, `finishing`, `failed` |
| [`VoiceState`](messaging.md#voicestate) | event | ♻ The mic's state changed, for the button |
| [`VoiceTranscript`](messaging.md#voicetranscript) | event | ♻ Live and final voice text, for any subscriber |
| [Voice service protocol](../../src/assistant/modules/voice_in/docs/voice-service.md#the-protocol) | pointer | Not in the contracts: the `/ws/listen` messages are the voice module's own, on its page |
| [Voice service parts](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-files-and-classes) | pointer | Not in the core: the service's engines, audio sources and server are on the voice module's page |

### [Tools](tools.md)
Capabilities invocable by name. `from assistant.contracts import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`IToolProvider`](tools.md#itoolprovider) | contract | ♻ A module that offers tools (any number of providers) |
| [`ToolSpec`](tools.md#toolspec) | data | Tool name, description, and JSON Schema for its arguments |
| [`InvokeTool`](tools.md#invoketool) | command | Run a tool by name; routed to its provider |
| [The ask-first gate](tools.md#the-ask-first-gate) | gate | ♻ Every menu call, in `dispatch_tool`: a tool on a module that is off starts it first (start on use); then, for an item marked `ask`, arguments and `callers` are checked and a `confirm` card shows (`always`: Auto too; `risky`: not in Auto); a `you` caller runs at once. Other items are checked in `Menu.call` |
| [`IModuleDoor`](tools.md#imoduledoor) | contract | ♻ The agents' one MCP door: `mcp_config(caller)` for a `claude` session, the caller proved by its token (list modules · show a menu · use an item); the core provides it, and a module asks only for itself or an agent it claimed |
| [Tools offered today](tools.md#tools-offered-today) | list | The core's items and a few core modules'; each module's tools are on its own tools page, built from its menu ([module library](../architecture/module-library.md)) |

### [Module control](control.md)
Turning modules on and off while the app runs. Handled by the core. `from assistant.contracts import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`ListModules`](control.md#listmodules) | command | The directory: every module, one line each (id, description, state) |
| [`GetMenu`](control.md#getmenu) | command | One module's menu (`ToolSpec`s), on or off; `core` for module control |
| [The core's menu](control.md#the-cores-menu) | menu | `modules.list / menu / docs / stats / on / off / reload / add / remove` (`stats`: the core's counters, no card), the risky ones (`add`, `remove`, `reload`, `off` with dependents) asking on a confirm card, Auto too; `permissions.grants / grant / request / revoke`, a card only for an agent in Manual |
| [`ActivateModule`](control.md#activatemodule) | command | Turn a module on, with the providers it requires and the modules it needs |
| [`StartProvider`](control.md#startprovider) | command | Start on use by contract: turn on the module that provides a contract and has `start_on_use` (no module named) |
| [`DeactivateModule`](control.md#deactivatemodule) | command | Turn a module off; never refused, the result names the modules left on that need it |
| [`ReloadModule`](control.md#reloadmodule) | command | Swap a module's code while the app runs; old code back if the new fails |
| [`AddModule`](control.md#addmodule) | command | Load a brand-new module while the app runs (a new contract still needs a restart) |
| [`RemoveModule`](control.md#removemodule) | command | Take a module out of this run (never refused; the modules that need it stay on); `purge` deletes only its `config/<id>.toml` and `.local.toml`; never its folder |
| [`ModuleInfo`](control.md#moduleinfo) | data | A module's id, state, description and contracts |
| [`ModuleState`](control.md#modulestate) | enum | `inactive`, `starting`, `active`, `stopping`, `reloading`, `failed` |
| [`ModuleStateChanged`](control.md#modulestatechanged) | event | A module moved to a new state |

### [Agents](agents.md)
Task agents and the Agent Hub. `from assistant.contracts import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`ITaskAgent`](agents.md#itaskagent) | contract | ♻ An agent that takes tasks: `info`, `assign`, `message`, `cancel`, `answer_permission`, `set_permission_mode`, `reset`, `note`, `request_approval` (ask you with the permission card) |
| [`IAgentNames`](agents.md#iagentnames) | contract | ♻ The agent ids in use (`check`, `claim`, `release`, `taken`), so no two agents share one, plus `mode` and `is_you`; the core provides it (its Callers port) |
| [`Task`](agents.md#task) | data | A unit of work: id, text, context, `question_key` (an answer to its question) |
| [`AgentState`](agents.md#agentstate) | enum | ♻ `active` (in a turn) or `idle` (takes work, whatever questions it has open) |
| [`AgentInfo`](agents.md#agentinfo) | data | An agent's id, description, capabilities, `state` (`AgentState`; `.active`), `permission_mode`, `write_folders`, `named_only` (a free pick skips it) |
| [`PermissionMode`](agents.md#permissionmode) | enum | ♻ `manual` (asks outside its rules; every launch) or `auto` (no tool prompts, `git push` blocked; confirm cards still show, so a reload or an add of code asks in Auto too) |
| [`TaskState`](agents.md#taskstate) | enum | `active`, `idle` (stopped, holding its agent's question, or ended waiting), `done`, `failed`, `cancelled` |
| [`TaskInfo`](agents.md#taskinfo) | data | A task as the Hub knows it, with its recent activity and its question's kind |
| [`QuestionKind`](agents.md#questionkind) | enum | ♻ What a task's open question is: `permission`, `risky`, `need`, `wait` (it ended waiting) or none; set by the Hub, so nobody parses the text |
| [`ListAgents`](agents.md#listagents) | command | Every agent and whether it's active or idle |
| [`StartTask`](agents.md#starttask) | command | Give work to a free agent |
| [`DeliverMessage`](agents.md#delivermessage) | command | ♻ A message for an agent, never into a turn: its open task, a new task, or `pending` until it's free; one that waits survives an app restart |
| [`GetTaskStatus`](agents.md#gettaskstatus) | command | Task status without disturbing the agent |
| [`SendToTask`](agents.md#sendtotask) | command | Question, instruction, or answer; interrupts, then continues unless paused. Into a task holding a question: the answer, the same task given back |
| [`CancelTask`](agents.md#canceltask) | command | Stop a task, like Esc |
| [`AnswerPermission`](agents.md#answerpermission) | command | Allow or deny a task's open permission request, once. A control command: only you or a relay (the Talker) may send it |
| [`SetPermissionMode`](agents.md#setpermissionmode) | command | ♻ Switch a task agent between Manual and Auto; the core handles it, Auto only from you (`sent_by`) |
| [`ReportTask`](agents.md#reporttask) | command | Agent → Hub: `progress`, `milestone`, `reply`, `need`, `permission`, `turn_end` (the Hub answers wait or done), `done`, `failed` |
| [`TaskUpdated`](agents.md#taskupdated) | event | A task's report or state changed (for the Talker); `held` when its question waits behind the **!** |
| [The focus](agents.md#the-focus) | section | The agent you talk to, kept by the Hub; what the others say is held until you focus them |
| [`SetFocus`](agents.md#setfocus) | command | ♻ Move the focus (the agent you talk to); releases its held questions |
| [`FocusChanged`](agents.md#focuschanged) | event | ♻ The focus moved, with the questions it released |
| [`FocusSuggested`](agents.md#focussuggested) | event | ♻ The coordinator suggests you talk to an agent directly |
| [`AgentNotice`](agents.md#agentnotice) | command | ♻ A module's callback for an agent, passed to its `note` by the Hub |
| [The Hub's menu](agents.md#the-hubs-menu) | menu | ♻ `hub.agents / status / start / send / cancel / focus / suggest_focus / answer / mode`, each knowing its caller |
| [`AgentStateChanged`](agents.md#agentstatechanged) | event | An agent's `state` (active or idle) changed (for UIs) |
| [`PermissionModeChanged`](agents.md#permissionmodechanged) | event | ♻ A task agent's mode was set: `now` or `next_task`; `answered` closes its card (for UIs, the Talker and the Hub) |
| [`AgentActivity`](agents.md#agentactivity) | event | ♻ An agent's raw activity (for terminal 2, the temp UI, the viewer) |
| [`SessionUsage`](agents.md#sessionusage) | event | ♻ One agent's usage, worker or Talker apart: context now, tokens since launch |
| [`ResetRequested`](agents.md#resetrequested) | command | ♻ Start a task agent's session fresh (handoff mid-task); the Hub calls `ITaskAgent.reset` (the Talker's own reset is `talker.reset`) |

### [Infrastructure](infra.md)
Shared services for the main app's modules. `from assistant.infra import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`load_config`](infra.md#load_config) | function | ♻ Load TOML config with local overrides |
| [`setup_logging`](infra.md#setup_logging) | function | ♻ Configure logging from the `[logging]` section |
| [`LogSession`](infra.md#logsession) | class | ♻ The log handler: one folder per app launch, created with its theme at the first message; no chat, no folder |
| [`LogSink`](infra.md#logsink) | class | ♻ One log file of a `LogSession`: held in memory until the folder exists |
| [`write_line`](infra.md#write_line) | function | ♻ Append one line to a launch log file (a `LogSink` or a path) |
| [`theme_slug`](infra.md#theme_slug) | function | ♻ Make a theme folder-safe: lowercase, hyphens, at most five words |
| [`write_atomic`](infra.md#write_atomic) | function | ♻ Write a file whole: into `<name>.tmp` beside it, then replace |
| [`versioned`](infra.md#versioned) | module | ♻ A saved JSON file with a top-level `version` key: `load`, `save`, `loads`, `dumps`, a migrate table up from older shapes, `NewerVersion` for a newer file |
| [`ClaudeSession`](infra.md#claudesession) | class | ♻ One `claude -p` stream-json process: start (command read each time), send, interrupt, set_permission_mode, events |
| [`claude_command`](infra.md#claude_command) | function | ♻ The command line for a stream-json `claude` session, with allowed and disallowed rules and per-session `settings` (`--settings`) |
| [`path_rule`](infra.md#path_rule) | function | ♻ A permission rule (`Read(//c/x/**)`) for a folder |
| [`SessionTaskAgent`](infra.md#sessiontaskagent) | class | ♻ An `ITaskAgent` backed by a `ClaudeSession`, a fresh one per task, with handoffs and the permission mode; reuse it for every task agent |
| [`AgentProfile`](infra.md#agentprofile) | class | ♻ One task agent's setup: folders, rules, command, prompt with the shared `STATUS:` / `NEED:` block; in Auto the `git push` launch rules and hook; `repo_claude_md = false` skips the repo's CLAUDE.md for the short developer rules |
| [`ProfileAgent`](infra.md#profileagent) | class | ♻ One big agent from its config: profile, session and `SessionTaskAgent`, the door under its own name |
| [`agent_access`](infra.md#agent_access) | functions | ♻ A task agent's access list from its config (`access_items`, with a write on its module's own folder by default), the config cut to the grant (`granted_config`), both in one call (`request_access`); `module_roots` / `module_folder` / `module_folder_of` (outside module folders too); an agent's data folder outside the repo (`data_folder`, copied in once: `copy_data_once`) |
| [`MilestoneFeed`](infra.md#milestonefeed) | class | ♻ Other agents' milestones, ends, focus moves and notices, merged for an agent's next turn |
| [`session_usage`](infra.md#session_usage) | function | ♻ A `ClaudeSession`'s usage so far as a `SessionUsage` event |
| [`UsageLedger`](infra.md#usageledger) | class | ♻ Every agent's usage since launch, sub-agents nested under their parent (the `usage` module's tally; `task_records`' tokens per task) |
| [`ContextWatch`](infra.md#contextwatch) | class | ♻ Says once when a context passes a size (the Talker's warning, the worker's reminder) |
| [`agent_tags`](infra.md#agent_tags) | functions | ♻ Read SHOW tags, `NEED:`, `HANDOFF:` and `STATUS:` lines the same way everywhere |
| [`show_page`](infra.md#show_page) | function | ♻ Open a page through `IPageOpener` (`open_page`; started on use, or "No page viewer is on"); `show_page` for a SHOW tag, for the worker, the Talker and temp_ui |
| [`agent_names`](infra.md#agent_names) | functions | ♻ The agent id rules: `check_agent_id` (the caller passes the ids it reserves), `free_agent_id` |
| [`PermissionGate`](infra.md#permissiongate) | class | ♻ A task agent's one open question: tool requests, approvals (a helper launch; run at once in Auto), the Auto policy, the `git push` block |
| [`git_push`](infra.md#git_push) | module | ♻ The one `git push` check (`runs_git_push`, `GIT_PUSH`, `GIT_PUSH_BLOCKED`), and the Auto sessions' hook setting (`push_hook`, `PUSH_HOOK`) |
| [`HandoffKeeper`](infra.md#handoffkeeper) | class | ♻ A task's handoffs, their count and texts |
| [`LastLineTags`](infra.md#lastlinetags) | class | ♻ A table of last-line tags to handlers (`NEED:`, `HANDOFF:`) |
| [`UsageMeter`](infra.md#usagemeter) | class | ♻ One session's token counting, with the one token-field map (`TOKEN_KINDS`) |
| [`AgentKit`](infra.md#agentkit) | class | ♻ What every agent module shares (provide, follow a grant, open, take back), and the `AGENT_*` manifest declarations |
| [`mcp_door`](infra.md#mcp_door) | module | ♻ The door's stdio relay (`python -m assistant.infra.mcp_door`) and its app-side `DoorServer` |

### [App kit](app_kit.md)
Shared by the main app and the independent apps; standard library only. `from app_kit import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`window`](app_kit.md#window) | functions | ♻ Edge app window: `open_app_window`, `close_app_windows`, `raise_window`, `flash_window`, `devtools_port` |
| [`load_layered`](app_kit.md#load_layered) | function | ♻ A TOML file plus its `.local` override, deep-merged |
| [`local_path`](app_kit.md#local_path) | function | ♻ A config file's `.local` override path |
| [`merge`](app_kit.md#merge) | function | ♻ Deep-merge one dict over another (a module's `module.toml` under its config section) |
| [`module_docs`](app_kit.md#module_docs) | functions | ♻ A module's own `docs/` folder: `docs_settings`, `doc_pages`, `page_title`, `tools_page` (its tools page from its menu) |
| [`CompanionApp`](app_kit.md#companionapp) | class | ♻ Launch a companion app if needed, call its API, read its event stream, quit it if we launched it; restart it on a reload when its code changed. `CompanionHandover`: one module copy's handover of it |
| [`local_guard`](app_kit.md#local_guard) | functions | ♻ Refuse other hosts and other origins: `require_loopback`, `local_request`, `LOOPBACK_HOSTS` |

### [Test kit](testkit.md)
The fakes and helpers every test may use, central or a module's own; for tests only. `from assistant.testkit import ...`

| Item | Kind | Summary |
|------|------|---------|
| [Helpers](testkit.md#helpers) | functions, fakes | ♻ `make_config`, `wait_until`, `pre_grant` / `pre_grant_kinds` (a saved grant, no card), `module_config` (a module's `module.toml` under its section), `stand_in` (a module another `needs`), `free_port`, `sample_card` (an access card), `Speaker`, `Calculator`; a page's `ui_port` and `read_events` |
| [Pages and a voice_in stand-in](testkit.md#pages-and-a-voice_in-stand-in) | functions, fake | ♻ `request`, `post`, `next_item` (a module's local page over raw HTTP), `FakeVoiceIn` (stands in for voice_in), `clip_event` / `dropped_event` (the snip events) |
| [The fake `claude` and agent fakes](testkit.md#the-fake-claude-and-agent-fakes) | fakes | ♻ `FAKE` (the fake `claude -p`, run by path), `FAKE_JOB_UI`, `start_hub`, `next_matching`, `report`, `StubSession`, `StubContext`, `FakeAgent`, `agent_module`, `status` |

### [Core host](core.md) (internal)
The stable host. Modules never use these directly. `from assistant.core import ...`

| Item | Kind | Summary |
|------|------|---------|
| [`App`](core.md#app) | class | Wires the core together and runs the enabled modules |
| [`Callers`](core.md#callers) | class | ♻ The Callers port: agent names, each agent's mode, who is you and who relays your answers; provided as `IAgentNames` |
| [`CoreDoor`, `ModuleDoor`](core.md#coredoor-moduledoor) | classes | ♻ The module door hosted by the core (`CORE_LINE` too); each module's `ModuleDoor` answers only for itself or the agents it claimed |
| [`StartupError`](core.md#startuperror) | exception | The configured modules can't start together |
| [`resolve_modules`](core.md#resolve_modules) | function | Select enabled modules (and the ones they need), validate dependencies, return start order; a module asking for newer contracts is left off alone |
| [`LifecycleManager`](core.md#lifecyclemanager) | class | Init, start, and stop modules in dependency order; activate, deactivate, reload, add and remove at runtime |
| [`loader`](core.md#loader) | functions | Find the modules by folder (`find_modules`), in the repo and in the outside folders `[core] module_folders` names (`add_module_folders`); every module's `app/` folder on the import path (`add_app_folders`); fresh import of a module's package; what may be reloaded; `LoadError`; the contracts check (`CONTRACTS_KEY`, `check_contracts`, `NeedsNewerContracts`) |
| [`ScopedContext`](core.md#scopedcontext) | class | The `ModuleContext` implementation: strict `send` (stamped, `CONTROL`) and `publish`; undoes registrations on close |
| [`SessionLogs`](core.md#sessionlogs) | class | The `ctx.logs` port, backed by the launch's `LogSession` |
| [`StateStore`](core.md#statestore) | class | ♻ The store port's files: one JSON file per module in `[core] state_dir`, versioned and written whole; a bad file is set aside |
| [`StorePort`](core.md#storeport) | class | Each module's `ctx.store`, bound to its id, forwarding to the `StateStore` |
| [`GeneratedFiles`](core.md#generatedfiles) | class | Writes `generated/` (module list, directory, dependencies, counters) at start and on every module state change; `stats.json` once more at shutdown (`write_stats`) |
| [`PermissionsHandler`](core.md#permissionshandler) | class | The permissions handler, part of the core and always on: access lists, saved grants, cards (`confirm` among them; Auto skips all but `confirm`), the review (asked with `ReviewAccessList`, answered by `AddCardNotes`), grant calls |
| [`PermissionsPort`](core.md#permissionsport) | class | Each module's `ctx.permissions`, bound to its id, forwarding to the handler |
| [`PermissionsMenu`](core.md#permissionsmenu) | class | The grant calls `permissions.grants / grant / request / revoke` on the core's menu |
| [`CommandRouter`](core.md#commandrouter) | class | One handler per command; timeouts, cancellation, `Result`s; counts every outcome, and writes a trace line when given a `Trace` |
| [`EventBus`](core.md#eventbus) | class | Non-blocking publish (`publish(event, publisher)`) with isolated, bounded subscribers; counts published and dropped events, handler timeouts and errors, and writes a trace line when given a `Trace` |
| [`Counters`](core.md#counters) | class | The core's counts since the app started: `zero`, `add`, `get`, `report`; shown by `modules.stats` and `generated/stats.json` |
| [`Trace`](core.md#trace) | class | The launch's trace, only with `[core] trace = true`: one line per command delivered and event published in `trace.jsonl` (`TRACE_FILE`); types, senders and ids only |
| [`Container`](core.md#container) | class | DI restricted to shared contracts |
| [`is_shared_contract`](core.md#is_shared_contract) | function | Whether a type is a contract from `assistant.contracts` |
| [`MenuTools`](core.md#menutools) | class | The core's adapter from a module's `Menu` to `IToolProvider` |
| [`MenuTable`](core.md#menutable) | class | ♻ The core-private table of linked menus: `InvokeTool` reaches them, the container never holds them |
| [`dispatch_tool`](core.md#dispatch_tool) | function | The `InvokeTool` handler, and the ask-first gate (`confirm=`) |
| [`CoreMenu`](core.md#coremenu) | class | The core's own menu (`modules.*`, `modules.stats` among them), id `core`; refuses an agent's `now` reload of its own module |
