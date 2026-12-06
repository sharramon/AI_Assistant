# talker: architecture

## Interface

| | |
|---|---|
| Tools | its own menu ([Tools](tools.md)): `talker.reset(session)` starts a Talker session fresh (`talker`, or `talker:<agent>`); only for a `you` caller ([`IAgentNames.is_you`](../../../../../docs/api/agents.md#iagentnames), today temp_ui's Reset button), refused for anyone else |
| Handles | nothing |
| Uses | [`IPageOpener`](../../../../../docs/api/modules.md#ipageopener) (its SHOW tags, looked up at each tag: whichever add-on opens pages; none on: it says `No page viewer is on`); [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames) (the core's Callers: who is you, for `talker.reset`); optional [`IModuleDoor`](../../../../../docs/api/tools.md#imoduledoor) (the core's door) |
| Calls | [`InvokeTool`](../../../../../docs/api/tools.md#invoketool): the [Hub's menu](../../../../../docs/api/agents.md#the-hubs-menu) (`hub.start`, `hub.send`, `hub.status`, `hub.cancel`, `hub.agents`, `hub.focus`, `hub.answer` (a task's permission card), `hub.mode` (Manual only); the core fills in the caller `talker`), and `usage.mine` / `usage.total` for its `[Usage]` line; [`StartProvider`](../../../../../docs/api/control.md#startprovider) (a SHOW tag with no page opener on, through [`show_page`](../../../../../docs/api/infra.md#show_page)); [`AnswerPermissionRequest`](../../../../../docs/api/messaging.md#answerpermissionrequest) (an access card, whole), [`ListAgents`](../../../../../docs/api/agents.md#listagents) (which tabs still have their agent); [`ResetRequested`](../../../../../docs/api/agents.md#resetrequested) (a RESET of its partner, a command the Hub handles); [`ShutdownRequested`](../../../../../docs/api/messaging.md#shutdownrequested) (`restart=True`, a command the core handles, after your Allow on the restart's confirm card); `ctx.permissions.confirm` (the restart's card) |
| Publishes | [`ResponseReady`](../../../../../docs/api/messaging.md#responseready) (with its tab, `agent_id`), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), [`SessionTheme`](../../../../../docs/api/messaging.md#sessiontheme) |
| Listens to | [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived), [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged), [`FocusChanged`](../../../../../docs/api/agents.md#focuschanged), [`FocusSuggested`](../../../../../docs/api/agents.md#focussuggested), [`PermissionRequested`](../../../../../docs/api/messaging.md#permissionrequested), [`PermissionChanged`](../../../../../docs/api/messaging.md#permissionchanged), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged), [`ModuleStateChanged`](../../../../../docs/api/control.md#modulestatechanged); by name ([`ModuleEvent`](../../../../../docs/api/messaging.md#moduleevent), no import of their modules): `html_viewer.tabs_changed`, `html_viewer.clip` ([html_viewer's events](../../html_viewer/docs/architecture.md#events)), `temp_ui.clip` (a pasted image), `temp_ui.clip_dropped` |

## Owns and launches

- **One `claude -p` process per open tab** ([`ClaudeSession`](../../../../../docs/api/infra.md#claudesession)), each started fresh by the Talker's own `reset_session` (`talker` for the main tab, `talker:<agent>` for a helper's): from a `<<RESET: talker>>` tag in that tab, or `talker.reset` from you (the temp UI's Reset button). A reset runs in turn with the messages (an `Item` with `reset=True` in the inbox), never mid-turn. A `ResetRequested` is for task agents only; the Hub handles it. The main tab's starts with the module and is kept warm (`TalkerSession.warm`); a helper's session object is made when its tab is first used (`session_for`), its process starts on its first turn, and it closes when its agent leaves `ListAgents` (the tab's ×, `agents.close`, its module turned off; `_refresh_agents`). Its history is kept and comes back if the agent does. No idle timeout.
- **A transcript per tab** in the launch's log folder (`talker.jsonl`, `talker-<agent>.jsonl`), and the **restart note** (`restart_note`) kept across a `<<RESTART>>`.
- **The module door** (the core's): each session's command line is read at its start (`TalkerSession.command`), with `IModuleDoor.mcp_config("talker")` from the core as `--mcp-config` and all three door tools (`list_modules`, `show_menu`, `use_item`) allowed, since it has no permission cards. Its `use_item` goes door → `InvokeTool` → the core's one gate, like any caller's: items marked to ask (`modules.add / remove / reload`, `modules.off` with dependents, any `risky` item) open a confirm card for it. The Talker is never in Auto. Its prompt says to use them for quick things and to hand real work to its agent. SHOW tags stay a shorthand for opening a page, through the page-opener slot (`IPageOpener`), never a viewer's tools. `door = false` in its config turns it off.

## Inner workings

```mermaid
classDiagram
    direction LR
    class TalkerModule {
        module.py: the router
        +open_tasks: task id to agent
        +focus
        +main: TalkerSession
        +session_for(agent) TalkerSession
        +hub(name, args) Result
        +notes_for(session, item)
        +send_theme(tags, first_message)
        +check_size(key, tokens, session)
        +task_of(agent)
        +task_started(task_id, agent)
        +reset_item(session) talker.reset
        +reset_session(session_id)
        +export_state()
        +busy()
    }
    class TalkerSession {
        session.py: one tab
        +partner
        +main: bool
        +id: talker or talker:agent
        +history
        +cards: open permission cards
        +card_clock: cards opened so far
        +open_card(key, agent, text)
        +put(item)
        +status(text)
        +command() list
        +publish_usage()
        -_run() the turn loop
        -_handle(item)
        -_tags: one handler per tag
    }
    class Item {
        session.py
        text, input_id, source
        card_clock: the count when it arrived
        reset, restart_note
    }
    class RestartFlow {
        restart.py
        +ask()
        +on_worker_update(event, agent) bool
        +restart(note)
        +app_state() str
        +first_input() str
        +used()
        +close()
    }
    class talker_prompt {
        <<function>>
        in prompt.py
        partner, main, about, door
    }
    class split_tags {
        <<function>>
        in session.py
        reply to text and tags
    }
    class access_card_text {
        <<function>>
        in session.py
    }
    class ClaudeSession {
        <<infra>>
    }
    class ContextWatch {
        <<infra>>
    }
    TalkerModule *-- TalkerSession : one per agent tab
    TalkerModule *-- RestartFlow
    TalkerModule *-- ContextWatch
    TalkerSession *-- ClaudeSession
    TalkerSession --> TalkerModule : only its methods for the sessions
    TalkerSession ..> talker_prompt
    TalkerSession ..> split_tags
    TalkerSession ..> Item : its inbox
    TalkerModule ..> access_card_text
    RestartFlow --> TalkerModule : hub, main, focus
```

```mermaid
flowchart LR
    In["InputReceived (its tab) · TaskUpdated ·<br/>FocusChanged · FocusSuggested ·<br/>PermissionRequested · SessionUsage"]
    Router["TalkerModule: the router<br/>picks the session by agent_id or focus<br/>open tasks · focus · snips · viewer note"]
    subgraph Sessions["TalkerSession ×N · one per agent tab"]
        Inbox["its inbox (Item)<br/>one turn at a time"]
        Claude["its claude session<br/>prompt for its partner"]
        Tags["reply tags on its partner<br/>WORK · ASK · PAUSE · LOOK · CANCEL · AGENTS ·<br/>FOCUS · PASS · MODE · ALLOW · DENY · SHOW ·<br/>RESET · THEME · RESTART (main tab)"]
        Cards["its open cards"]
    end
    Hub["the Hub's menu<br/>InvokeTool hub.*, caller talker"]
    Perm["AnswerPermissionRequest<br/>(an access card, to the core)"]
    Page["show_page<br/>IPageOpener"]
    Reset["ResetRequested (partner)<br/>reset_session (its own)"]
    Restart["RestartFlow<br/>confirm card, then ShutdownRequested"]
    Out["ResponseReady(agent_id)"]
    Agents["ListAgents<br/>a gone agent closes its tab's Talker"]

    In --> Router --> Inbox --> Claude --> Tags
    Router --> Cards
    Tags -- "WORK · ASK · PAUSE · LOOK · CANCEL ·<br/>AGENTS · FOCUS · PASS · MODE" --> Hub
    Tags -- "ALLOW / DENY: a task's card (hub.answer)" --> Hub
    Tags -- "ALLOW / DENY: an access card" --> Perm
    Cards -. "which card" .-> Tags
    Tags -- SHOW --> Page
    Tags -- RESET --> Reset
    Tags -- RESTART --> Restart
    Claude -- "the reply's text" --> Out
    Router --> Agents
```

`TalkerModule` (`module.py`) is the router and keeps what the tabs share; each tab's conversation is a `TalkerSession` (`session.py`) with its prompt from `talker_prompt` (`prompt.py`). Everything that should make a tab's Talker speak goes into that session's inbox, so it never talks over itself and event handlers return at once.

- **One with its worker:** every tab's prompt has the shared `ONE_PAIR` block right after its head. Everything you say, "you" or a request like "look over the files", is aimed at the Talker and its worker together; only naming one side ("the talker", "the worker", "the agent", its name) targets that side. The Talker never answers "I can't, but the agent can": it hands the work over with WORK, LOOK or ASK.

- **Routing:** your input goes to the session of `InputReceived.agent_id` (the temp UI's chat box sets it), else the focused tab's (voice, terminal 1). A `TaskUpdated` goes to its agent's session, and its updates there carry no name (`[Task update: reply]`); only `done`, `need`, `reply`, `failed` and `permission` are spoken (`SPOKEN_UPDATES`), and never a held one. A `need` ends its task: the Talker asks you once; if your next message answers it, it passes it on with ASK (a new task, with the conversation as context), and if you move on the question is dropped and never brought up again. Opening a tab that holds a finished task with a `question` reads it out as `[Task update: need]`. Access cards, suggestions and snips go to the focused tab. Every reply carries its tab (`ResponseReady.agent_id`).
- **One road to the Hub:** its tags are a shorthand (like SHOW for opening a page); every Hub tag runs through the Hub's menu with `InvokeTool` (`TalkerModule.hub`), with no MCP round-trip. They act on the session's partner: WORK starts a task on it (`hub.start`, with the tab's history as context; the main tab's partner is the coordinator); ASK sends to its partner (`hub.send` with `agent_id`, no task id): into the running task, else a new task with the tab's history as `context`; PAUSE sends into its running task only (`hub.send` with `pause`); LOOK (`hub.status`) and CANCEL (`hub.cancel`) take an agent (its partner by default); AGENTS lists names and marks (`hub.agents`); FOCUS: agent moves the focus (`hub.focus`); PASS sends your own words to its partner word for word (`hub.send(agent_id=partner)`, with the history as `context` in case it starts a task); MODE sets its partner back to Manual (`hub.mode`; anything else is answered "only the user can switch to Auto").
- **RESET:** `<<RESET: talker>>` resets that tab's own Talker session (`reset_session`); any other RESET sends `ResetRequested` for the tab's partner, in any tab.
- **Only the main tab:** `<<RESTART>>`. A RESTART in a helper's tab is refused with "ask in the Main Assistant's tab". A RESTART never runs at once: it opens a `confirm` card (`ctx.permissions.confirm("restart the app", …)`), in Auto too, and the restart runs only after your Allow (Deny runs nothing). After the Allow, the restart (`RestartFlow`, `restart.py`) never refuses because questions are open: `ask` sends the worker `WRITE_RESET_NOTE` into the task it holds (`hub.send` with `pause`), or, when it has none or the send isn't ok, in a small task of its own (`hub.start`, with the main tab's history as context). The worker's reply ending `RESTART_READY` (seen in `on_worker_update`), its failure, or `restart_timeout` (then a note from the tab's history) leads to `restart`: the note is saved to `restart_note` with the app's state section under it (`app_state`), and `ShutdownRequested(restart=True)` is sent. The state section lists the tab you were in, each agent with its mode, and each open task (its state and text). Nothing carries over the restart: no task, no question, and a question isn't asked again. At the next launch the note is the main tab's first input (`first_input`), then it's deleted (`used`); any stop that isn't a restart deletes it too.
- **The session theme:** `send_theme` publishes `SessionTheme` once, after your first message in whichever tab takes it: the Talker's THEME tag, else the message itself, else "chat".
- **Open cards per tab:** ALLOW / DENY [agent] picks a card from the session's own cards (`_pick_card`), so a bare yes answers that tab's card; with more than one open there, it's refused with a question asking which. A task's card is answered with `hub.answer`.
- **A card answer needs your turn** (`_tag_answer`): ALLOW / DENY is passed on only in a turn your message started (the item has an `input_id`), and only for a card that was already open when that message arrived. Each card that opens raises the session's `card_clock` and is stamped with it (`open_card`); each input is stamped with the count on arrival (`Item.card_clock`, set in `put`); a card stamped later than the input came up after your message. Otherwise the answer is dropped (`_drop_answer`): not passed on, logged as a warning, and told to the Talker on a `[Status]` line before its next input (`NOT_YOUR_TURN`, `CARD_CAME_AFTER`), never as a turn of its own, so it can't loop. The card stays open.
- **Access cards:** a `PermissionRequested` from the core's permissions handler becomes an `[Access card from …]` in the focused tab's inbox, in words from `access_card_text(event)`: who asks and why, the items, the warnings, and "not reviewed" when the review didn't run. It's kept among that tab's open cards (key `access:<request_id>`), so `<<ALLOW>>` / `<<DENY>>` answer it whole with `AnswerPermissionRequest`; to untick single items you use the card in the app. A confirm card and a message card (one agent wants to message another) are said as such; `<<ALLOW>>` allows a message card once (`remember=False`), and Always allow is only the app's button. The matching `PermissionChanged` closes it.
- **Snips:** each snip (`html_viewer.clip`, or `temp_ui.clip` for an image pasted into the temp UI's chat box, `file="(pasted)"`) waits in the router's list (up to `MAX_SNIPS`, 3, oldest dropped beyond) until your next message in any tab, which takes them as images with a `[Viewer] snip` note each (`[Pasted] image` for a pasted one); `temp_ui.clip_dropped` (the × in the temp UI) removes one. Each step is logged at info level: received, dropped (by × or the limit), and per message how many were attached (0 included). The viewer note (`html_viewer.tabs_changed`) and mode notes (`PermissionModeChanged`) are told once per tab with your next message there (`notes_for`).
- **Who speaks:** the Hub holds an out-of-focus agent's questions, replies and ends behind its tab's **!**; milestones are never said. Opening a tab releases them (`FocusChanged.released`) into that tab's session as `[Focus] the user opened this tab.` plus the lines; nothing is said when nothing was released. A `FocusSuggested` becomes a yes / no question to you in the tab you're in.
- **Usage and context:** each session publishes its own `SessionUsage` (`talker`, or `talker:<agent>` with `parent=<agent>`, so the usage dropdown nests it under its agent). The `[Usage]` line before your message shows that tab's worker (from `usage.mine`, else the last `SessionUsage` seen), that tab's Talker, and every agent's total (`usage.total`). Each session is warned once when its own context or its partner's passes `context_warning` (`ContextWatch`, `check_size`).
- **Reload:** `export_state` hands every tab's history, the focus, the open tasks and whether the theme went out to the new copy, which reopens the tabs; a closed tab's history is kept and comes back if its agent does. A reload waits while a turn runs (`busy`: "replying to you").

## Planned

Nothing is planned for this module. What this section once listed is built: it finds modules through the directory and menu (the core's door) beside its tag shorthands, and asks the core to turn modules on and off through `modules.on` / `modules.off` on that door.
