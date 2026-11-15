# temp_ui: architecture

## Interface

| | |
|---|---|
| Tools | none |
| Handles | nothing |
| Uses | [`IPageOpener`](../../../../../docs/api/modules.md#ipageopener) (the Open in viewer button, looked up at each click: whichever add-on opens pages; none on: `No page viewer is on`); optional [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames) (which module holds an agent, for the tabs' ×) |
| Calls | [`ListModules`](../../../../../docs/api/control.md#listmodules), [`ListAgents`](../../../../../docs/api/agents.md#listagents), [`SetFocus`](../../../../../docs/api/agents.md#setfocus), [`StartListening`](../../../../../docs/api/messaging.md#startlistening), [`StopListening`](../../../../../docs/api/messaging.md#stoplistening), [`AnswerPermission`](../../../../../docs/api/agents.md#answerpermission), [`AnswerPermissionRequest`](../../../../../docs/api/messaging.md#answerpermissionrequest), [`SetPermissionMode`](../../../../../docs/api/agents.md#setpermissionmode) (the core handles it; Auto only from you), [`GetTaskStatus`](../../../../../docs/api/agents.md#gettaskstatus), [`CancelTask`](../../../../../docs/api/agents.md#canceltask), [`ResetRequested`](../../../../../docs/api/agents.md#resetrequested) (a worker's reset, a command the Hub handles), [`StartProvider`](../../../../../docs/api/control.md#startprovider) (through [`open_page`](../../../../../docs/api/infra.md#show_page)), [`InvokeTool`](../../../../../docs/api/tools.md#invoketool) `permissions.grants`, `permissions.revoke`, `agents.kinds`, `agents.launch`, `agents.close`, `modules.on`, `modules.off`, `talker.reset`, `usage.total`, `usage.agents` (as `temp_ui`, which is you) |
| Publishes | [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived); its own named events ([`ModuleEvent`](../../../../../docs/api/messaging.md#moduleevent)): `temp_ui.clip` (a pasted image: `id`, `image_path`, `file="(pasted)"`, `heading` null, the same data as `html_viewer.clip`) and `temp_ui.clip_dropped` (`id`: the × on a thumbnail) |
| Listens to | [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived), [`ResponseReady`](../../../../../docs/api/messaging.md#responseready), [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated), [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), by name `html_viewer.clip` ([html_viewer's events](../../html_viewer/docs/architecture.md#events), no import of it) and its own `temp_ui.clip`, [`VoiceState`](../../../../../docs/api/messaging.md#voicestate), [`VoiceTranscript`](../../../../../docs/api/messaging.md#voicetranscript), [`ModuleStateChanged`](../../../../../docs/api/control.md#modulestatechanged), [`FocusChanged`](../../../../../docs/api/agents.md#focuschanged), [`PermissionRequested`](../../../../../docs/api/messaging.md#permissionrequested), [`PermissionChanged`](../../../../../docs/api/messaging.md#permissionchanged) |

## Owns and launches

- **A page server** on `127.0.0.1:8765` (standard library, `asyncio.start_server`). Its routes are in the table under [Inner workings](#inner-workings). A request from another host or another origin ([`local_request`](../../../../../docs/api/app_kit.md#local_guard)) is refused, so only a page on this machine drives it. The server answers 403. What the page does with the routes is on [Behaviour](behaviour.md).
- **An Edge app window** for the page (`window = "app"`: Edge's app mode, `msedge --app=URL`; `"browser"` opens a tab, `"none"` nothing; without Edge it falls back to a tab). It runs on its own Edge profile (`window_profile("temp_ui")`; the `window_profile` setting, by default `%LOCALAPPDATA%\AI_Assistant\temp_ui_window`), so the app can close it: at start any window left from a previous launch is closed (any Edge process on that profile), and the window is closed when the module stops. The window code is [`app_kit.window`](../../../../../docs/api/app_kit.md#window), shared with the HTML viewer.
- **One window across a relaunch:** `/events` starts with a `hello` item carrying the launch's id. On reconnect, the same id means a network drop (the page clears and the history replays); a new id means the app was relaunched, and the old page tries `window.close()`. If the browser refuses (a normal tab), it says the session ended instead.
- **Code and config:** `src/assistant/modules/temp_ui/` (`module.py`, `agent_tabs.py`, `page.html`, `static/`). The defaults (`port`, `window`) are in its `module.toml`; `[modules.temp_ui]` in your config only overrides them.
- **Its taskbar button flashes** (`flash_window` from [`app_kit.window`](../../../../../docs/api/app_kit.md#window)) when something needs you while the window isn't in front: any agent's task is done or failed (helpers included, and a task the Hub failed), an agent asks you something (`TaskUpdated` kind `need` or `permission`, held behind a **!** too), or a permissions card arrives (`PermissionRequested`). It keeps flashing until you bring the window forward. Progress, milestones, replies and a cancelled task don't flash. The flash runs in a background thread (`_notice`), so the panes' items keep their order; `_flash` is swappable for tests.
- **The Reset buttons** reset the pair of the tab you're in: `POST /reset` `{"agent": "worker" | "talker", "tab"}` picks the target with `reset_target`. A worker gets the `ResetRequested` command (its agent id; the Hub handles it). A Talker (`talker`, or `talker:<agent>` in a helper's tab) is reset by the Talker's own `talker.reset` item, which only you may call. With no `tab`, the main pair.

## Inner workings

```mermaid
classDiagram
    direction LR
    class TempUIModule {
        <<module>>
        in module.py
        +start() page server, the window
        +stop()
        -_serve(reader, writer) the routes
        -_stream(writer) SSE replay, then live
        -_push(pane, kind, text) a pane item
        -_push_state(item) a state item
        -_mic(on, clear, agent)
        -_refresh_agents()
        -_refresh_tally()
        -_paste_image(data)
        -_notice(why) taskbar flash
        -_history: worker lines, last 500
        -_chats: per tab, last 300
        -_snips, _sent_snips
        -_voice, _modes, _usage, _tally
    }
    class AgentTabs {
        in agent_tabs.py
        +handle(body) dict
        +close(agent_id) Result
        +to_focus: the helper you opened
    }
    class reset_target {
        <<function>>
        in module.py
        button, tab, coordinator → session
    }
    class page {
        in page.html, static/grants.js, static/agent_tabs.js
        two panes · tabs · mic · cards
    }
    TempUIModule --> AgentTabs : POST /agent-tabs
    TempUIModule ..> reset_target : POST /reset
    page --> TempUIModule : POST routes
    TempUIModule --> page : SSE /events
```

```mermaid
flowchart LR
    Page["two-pane page<br/>worker · Talker, for the selected tab"]
    Srv["page server :8765<br/>SSE + POST routes"]
    Core["core: events and commands"]
    Chats["a chat per tab<br/>items carry their agent ·<br/>last 300 per tab replayed"]

    Page -- "POST say (its tab) · mic · permission ·<br/>mode · reset · snips" --> Srv
    Srv -- "InputReceived(agent_id) · commands" --> Core
    Core -- "events it listens to" --> Srv
    Srv --> Chats
    Srv -- "SSE items" --> Page
```

**The routes** (`_serve`; every POST body is JSON, except `/paste-image`, which is the PNG's bytes):

| Route | Does |
|-------|------|
| `GET /` | the page (`page.html`) |
| `GET /events` | Server-Sent Events: a `hello` item with this launch's id, the replay, then live items |
| `GET /grants.js`, `GET /agent-tabs.js` | the two scripts in `static/` |
| `GET /snip/<id>` | a waiting or sent snip's image |
| `POST /say` `{"text", "agent"}` | publishes `InputReceived` (`source="temp_ui"`, `agent_id` the tab, else the focus); with a snip waiting and no text, the text is `(snip)` |
| `POST /permission` `{"task_id", "allow"}` | `AnswerPermission` |
| `POST /access-answer` `{"request_id", "allow", "keep", "remember"}` | `AnswerPermissionRequest` |
| `POST /grants` `{"action": "list" \| "revoke", ...}` | `permissions.grants` / `permissions.revoke` |
| `POST /agent-tabs` `{"action": "kinds" \| "turn_on" \| "open" \| "close", ...}` | `AgentTabs.handle` |
| `POST /permission-mode` `{"mode", "agent"}` | `SetPermissionMode` for that agent (the worker when none is given) |
| `POST /focus` `{"agent"}` | `SetFocus` |
| `POST /reset` `{"agent", "tab"}` | `ResetRequested`, or `talker.reset` |
| `POST /mic` `{"on", "agent"}` or `{"clear": true}` | `StartListening` / `StopListening` |
| `POST /paste-image` | saves the PNG, publishes `temp_ui.clip` |
| `POST /drop-snip` `{"id"}` | publishes `temp_ui.clip_dropped` |
| `POST /open-in-viewer` `{"path"}` | `open_page(..., front=True)` through `IPageOpener` |
| `POST /open-logs` | opens the launch's log folder in Explorer (`ctx.logs.folder()`: `logs/` before your first message) |

**The SSE items.** Pane items carry `pane` (`worker` or `talker`), `kind`, `text`, `t` and their `agent`. State items are replaced, not appended, and replayed on connect: `snips`, `usage` (one per agent), `tally`, `mode` (one per agent), `voice`, `agents`. On connect the order is: `hello`, the worker lines (the last 500, `HISTORY`), each tab's chat, then the state items.

**A chat per tab:** every chat item carries its agent (`ResponseReady.agent_id`, the cards' agent, else the focus), and the Talker pane shows only the selected tab's chat, as the worker pane does, under a "Talker · <agent>" header in the tab's colour. The chat box sends with the tab you're in (`/say` takes `{"text", "agent"}` → `InputReceived.agent_id`). Each tab keeps its last 300 chat items (`CHAT_HISTORY`), replayed on connect after the worker lines; nothing is saved across a relaunch. Voice and terminal 1 go to the focused tab.

**Big agents:** every worker-pane item carries its `agent`. An `agents` item (the focus, the coordinator, and per agent its `id`, its `state`, `active` or `idle`, and its `held` count) is rebuilt from `ListAgents` at start, at each page connect, and on module, agent, task and focus changes. The header's state pill says "working" while the tab's agent is active and "idle" otherwise (from `AgentStateChanged.state`); an agent that asked you something and ended its turn is idle. With two or more big agents the page shows one tab each above the worker feed: a state dot, a **!** while a question is held, the focused tab filled, the Main Assistant's in the accent colour. A click posts `/focus` (`SetFocus`) and shows only that agent's lines. Each tab remembers, per pane, whether you were at the bottom and where you were: back in a tab you're at the bottom, unless you'd scrolled up there, then the block (message or activity row) nearest the middle of the view is put back in the same place, even if lines came in or the pane's height changed. The bottom is set again after the lines are laid out and when late images load; a closed tab's place is forgotten. A held permission card isn't pushed until `FocusChanged.released` brings it; cards say "{agent} asks permission". **The header's usage follows the selected tab** (what it shows: [Behaviour](behaviour.md)): each agent's own `SessionUsage` is kept by its id (sub-agents and tools left out); the tab's worker is `<id>` and its Talker `talker` for the Main Assistant's tab, `talker:<id>` for a helper's. **Used** comes from the `usage` module's rows (`usage.total` and `usage.agents`, asked again 0.2 s after each `SessionUsage`, the `tally` item; with `usage` off the total says so). It redraws on a tab change, on new usage and on each new tally.

**The tabs' + and ×** (the page part in `static/agent_tabs.js`, the server part in `agent_tabs.py`, both through `POST /agent-tabs`):
- **+**, always shown after the tabs, opens a small panel: kind (from `agents.kinds`, with its description), name (filled with the kind's free name), optional first task, Open / Cancel. Open calls `agents.launch` as you: no launch card, and the kind's access card shows in the Talker pane unless its grant is saved. A refused name shows the reason and fills in the free name the refusal suggests. When the new agent appears in `ListAgents`, the page's worker pane says "… opened" and `SetFocus` moves you to it. With `task_agents` off, the panel says so and offers to turn it on (`modules.on`).
- **×**, on every tab but the Main Assistant's, asks first: "Close this agent?", naming it and saying any running task will be cancelled, with Close / Cancel. Close cancels its open task (`GetTaskStatus`, `CancelTask`), then closes it by its owner (from `IAgentNames.taken()`): a launched helper with `agents.close` (after it goes idle, waited for up to 10 s), a module's agent by `modules.off` of its module (the job agent: `job_search`), and an autostarted helper not at all (it says to turn `task_agents` off). Closing the focused agent focuses the Main Assistant.

**Access cards:** a `PermissionRequested` becomes an `access` item in the Talker pane of the tab you're in: who asks, the items with a tick box each (not the working folder), the warnings, "not reviewed" when the review didn't run, and the fixed rules. Allow sends the ticked items (`POST /access-answer` → `AnswerPermissionRequest` with `keep`); Deny sends `allow=false`. The `PermissionChanged` with that `request_id` closes the card (an `access_closed` item). A **message card** (`action` `message`) heads "X wants to message Y" and has three buttons: **Allow once** (`remember=false`), **Always allow** (`remember=true`) and **Deny**, all through `/access-answer`. A **confirm card** (`action` `confirm`: a risky step such as `modules.reload` or the Talker's restart) heads "<caller> asks to <what>" with no items, Allow / Deny. It shows in Auto too; Allow runs the step.

**Task cards:** a `TaskUpdated` of kind `permission` shows as a `permission` item in the Talker pane with Allow / Deny (`POST /permission`), and a `need` whose question kind is risky as an amber `risky` card with Go ahead / Don't, which send that answer through `/say`. A held one waits behind its agent's **!** until `FocusChanged.released` brings it. Progress updates aren't shown again (they are already in the pane as activity); the other updates are one short line in the worker pane.

**Grants screen (rough, throwaway):** all of it in `static/grants.js`, with its own header button and panel and one marked `<script>` tag in the page. It lists the saved grants and takes back a whole grant or single items through `POST /grants` (`list` → `permissions.grants`, `revoke` → `permissions.revoke`). It holds no logic and goes away with the temp UI.

**Snips:** a snip (`html_viewer.clip`, or this module's own `temp_ui.clip`) shows as a thumbnail above the input (up to 3, `MAX_SNIPS`; × posts `/drop-snip` → `temp_ui.clip_dropped`). Send works with nothing typed while a snip is waiting: `/say` publishes the text `(snip)`. When a message goes out, typed or spoken, the waiting snips move into its "you" bubble at the same thumbnail size, as confirmation; the last 30 sent (`SENT_SNIPS`) stay served by `GET /snip/<id>`. The Talker attaches the images from its own list. Each step (shown, dropped by × or the limit, moved into a sent message) is logged at info level.

**The typing box's height:** a drag handle on the input area's top edge (`#grip`) sets the box's height, from 40 px up to 60 % of the window while the chat keeps at least 120 px. One size for every tab, kept in the page's `localStorage` across sends and refreshes; double-click the handle for one line again.

**Pasted images:** Ctrl+V of an image in the chat box (a clipboard holding only an image; text pastes stay text) makes it a snip. The page converts it to PNG and posts it to `/paste-image`; the server refuses anything over 10 MB (`MAX_PASTE`) or not a PNG (logged, and the box's placeholder says why for a few seconds), saves it as `<launch log folder>/snips/paste-<id>.png` (`ctx.logs.folder()`), and publishes `temp_ui.clip` with `file="(pasted)"`. From there it is the snip path above. It goes to the Talker of the tab your next message is in, not to its agent.

**The mic** follows only sessions the page started (by the `StartListening` id, `_voice_mine`), like [voice_notes](../../voice_notes/docs/README.md), and of those the latest that sent `starting`. `POST /mic {"on": true}` sends `StartListening`; a stop names the tab it was pressed in (`{"on": false, "agent"}` → `StopListening(agent_id)`), so the final text goes to that tab. The ✕ (`{"clear": true}`) sends `StopListening(discard=True)` and then `StartListening`, so the mic carries on. A stop or clear with nothing of the page's own on sends nothing. The `voice` item holds the button's `state` and `detail`, the live `text` with its `settled` length, for a dropped mic the countdown's end (`until`, read from the state's detail), and `available`, `why`, `retry`: the mic is crossed out while `voice_in` is off, starting, reloading or failed (from `ModuleStateChanged`, no click), and after a `failed` state with `service_unavailable` or `service_stopped` (the voice app isn't running; `retry` keeps it clickable). When another part of the app takes the mic (`idle`, `taken_over`), the line clears and the button says cancelled. Spoken input arrives as `InputReceived(source="voice")`. What you see at each state: [Behaviour](behaviour.md).

**The Manual | Auto toggle** sets and shows the agent of the tab you're in (`POST /permission-mode {mode, agent}` → `SetPermissionMode(agent_id=that agent)`, the Main Assistant when no agent is given; one `mode` state item per agent, `{"kind": "mode", "agent", "mode", "applies"}`, from `PermissionModeChanged`, Manual until one arrives, so a reconnect shows it like the usage meters).

## Planned

Replaced by the UI handler and the chat window ([decisions](../../../../../docs/architecture/decisions.md#open-decisions)); not designed yet.
