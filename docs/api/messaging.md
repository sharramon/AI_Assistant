# Messaging

Commands, events, and results. All items: `from assistant.contracts import ...`. Back to the [API index](README.md).

All messages are frozen pydantic models, so they're immutable and serialize to JSON (`model_dump_json()`), which lets them cross to remote clients later.

## `Message`

`class Message(BaseModel)`

Base for commands and events.

**Fields**
| Name | Type | Default | Description |
|------|------|---------|-------------|
| `id` | `str` | new uuid hex | Unique per message |
| `correlation_id` | `str \| None` | `None` | Links related messages: a reply to its request, progress to its job |
| `timestamp` | `datetime` | now (UTC) | When it was created |

**Defined in:** `src/assistant/contracts/messages.py`

## `Command`

`class Command(Message)`

Base for requests that exactly one handler carries out. Subclass it and add fields. Send with [`ModuleContext.send`](modules.md#modulecontextsend); handle with [`ModuleContext.handle`](modules.md#modulecontexthandle).

**Fields**
| Name | Type | Default | Description |
|------|------|---------|-------------|
| `sent_by` | `str` | `""` | Who sent it, stamped by the core: [`ModuleContext.send`](modules.md#modulecontextsend) always sets the sending module's id (whatever the module put there), and the router sets `"core"` when it's empty (the core's own sends, tests' `app.router.send`). Handlers may trust it. Not `sender`: [`DeliverMessage.sender`](agents.md#delivermessage) is the agent a message is from. The rule that every command carries its sender is decision D3 in [decisions](../architecture/decisions.md) |

**Commands, not events, for control** (decision D5 in [decisions](../architecture/decisions.md)): anything that makes a part act is a command, so it has one handler, a declared sender (`manifest.sends`) and a stamped `sent_by`, and with no handler the sender gets `not_available` at once. So [`ShutdownRequested`](#shutdownrequested) (the core handles it), [`AgentNotice`](agents.md#agentnotice) and [`ResetRequested`](agents.md#resetrequested) (the Agent Hub handles both) are commands. Who may send what: [communication](../architecture/communication.md#who-sent-it-and-what-may-control).

**Example**

    class OpenUrl(Command):
        url: str

**Defined in:** `src/assistant/contracts/messages.py`

## `Event`

`class Event(Message)`

Base for notifications that any number of modules may receive. Subclass it and add fields. Publish with [`ModuleContext.publish`](modules.md#modulecontextpublish).

**Defined in:** `src/assistant/contracts/messages.py`

## `Result`

`class Result(BaseModel)`

Outcome of a command. Every command returns exactly one. Build with the class methods below.

**Fields**
| Name | Type | Description |
|------|------|-------------|
| `status` | `Status` | Which outcome |
| `value` | `Any` | Payload when `ok` |
| `error` | `str \| None` | What went wrong otherwise |
| `retryable` | `bool` | Whether retrying might help |
| `is_ok` | `bool` (property) | `status is Status.OK` |

**Constructors**
| Method | Status | `retryable` | Use when |
|--------|--------|-------------|----------|
| `Result.ok(value=None)` | `ok` | `False` | It worked |
| `Result.invalid_arguments(error)` | `invalid_arguments` | `False` | Input was wrong; the caller can fix and retry |
| `Result.not_available(error)` | `not_available` | `False` | No handler, or the capability is off |
| `Result.failed(error, retryable=False)` | `failed` | as given | The handler ran and hit an error |
| `Result.timed_out(error)` | `timed_out` | `True` | Took too long (produced by the router) |
| `Result.cancelled(error="Cancelled")` | `cancelled` | `False` | Cancelled (produced by the router) |

Handlers normally return only `ok`, `invalid_arguments`, `not_available`, or `failed`. The router produces `timed_out` and `cancelled`, and turns handler exceptions into `failed`.

**Defined in:** `src/assistant/contracts/messages.py`

## `Status`

`class Status(StrEnum)`: `OK`, `INVALID_ARGUMENTS`, `NOT_AVAILABLE`, `FAILED`, `TIMED_OUT`, `CANCELLED`. Values are the lowercase names (`"ok"`, ...). Suggested agent reactions are in the [communication architecture](../architecture/communication.md#command-results).

**Defined in:** `src/assistant/contracts/messages.py`

## `InputReceived`

**Reusable** · Used by: `console_io`, `temp_ui`, `voice_in` (`source="voice"`) publish; `talker`, `echo_orchestrator` subscribe

`InputReceived(text: str, source: str, conversation_id: str | None = None, agent_id: str | None = None)` (event)

User input from any source.

**Fields**
| Name | Type | Description |
|------|------|-------------|
| `text` | `str` | What the user said or typed |
| `source` | `str` | Id of the module (or client) it came from. `"voice"` (from `voice_in`) reaches the Talker's session as `[Spoken] <text>`, so it reads the text as possibly misheard |
| `conversation_id` | `str \| None` | Groups inputs into a conversation, if the source tracks one |
| `agent_id` | `str \| None` | The agent tab it was typed in (the temp UI's chat box sets it). `None` (voice, terminal 1): the focused tab |

**Defined in:** `src/assistant/contracts/messages.py`

## `ResponseReady`

**Reusable** · Used by: `talker`, `echo_orchestrator` publish; `console_io`, `temp_ui` subscribe

`ResponseReady(text: str, conversation_id: str | None = None, agent_id: str | None = None, correlation_id=...)` (event)

A reply to present. Set `correlation_id` to the `id` of the `InputReceived` it answers, so the source can tell which replies are its own. Leave it `None` when the assistant speaks first (e.g. "the task is done"); `console_io` prints those too. `agent_id`: the agent tab whose chat it belongs in (the Talker sets it); `None` means the focused tab.

**Defined in:** `src/assistant/contracts/messages.py`

## `ShutdownRequested`

`ShutdownRequested(reason: str = "", restart: bool = False)` (command)

Asks the host to shut down cleanly. **A command the core handles** (`App._on_shutdown_requested`; control is never an event, decision D5 in [decisions](../architecture/decisions.md)): only a module that lists it in `manifest.sends` can send it; the handler logs the stamped `sent_by` and returns `ok` ("Shutting down", or "Shutting down to restart"). It isn't a [control command](modules.md#modulecontextsend): the strict `sends` check alone gates it, so the core names no add-on. With `restart`, `App.restart_requested` is set, the app exits with `core.restart_exit_code` (75), and the launcher (`python -m assistant`) starts it again. Senders: `console_io` (its exit words) and the Talker's `<<RESTART>>` ([Restart](../agents/runtime.md#the-talker-on-its-own)), with `restart`, after your Allow on its `confirm` card.

    await ctx.send(ShutdownRequested(reason="user asked", restart=True))   # needs ShutdownRequested in manifest.sends

**Defined in:** `src/assistant/contracts/messages.py`

## `SessionTheme`

`SessionTheme(text: str)` (event)

A few words about what this app session is about, from your first question. The Talker publishes it once; `__main__` passes it to [`LogSession.set_theme`](infra.md#logsession), which creates the session's log folder with it in the name. Until then nothing is written to disk. If the first turn fails, the Talker still publishes it, with the message itself.

**Defined in:** `src/assistant/contracts/messages.py`

## `ModuleEvent`

**Reusable** · Used by: cv (publishes `cv.job_finished`, `cv.job_submitted`), job_search (listens to both), html_viewer (publishes `html_viewer.tabs_changed`, `html_viewer.clip`), temp_ui (publishes `temp_ui.clip`, `temp_ui.clip_dropped`; listens to the clips), talker (listens to all four)

`ModuleEvent(name: str, source: str, data: dict[str, Any] = {})` (event)

A **module-owned** event, matched by its name rather than its class, so a new one needs no restart and either side reloads on its own. Never built by hand: published with [`ctx.publish_named`](modules.md#modulecontextpublish_named) (the core sets `source` and copies `data` through JSON) and heard with [`ctx.subscribe_named`](modules.md#modulecontextsubscribe_named). Declared in the manifest's `publishes_named` / `listens_named`; an undeclared one still works and is logged once.

| Field | Description |
|-------|-------------|
| `name` | `<module_id>.<what>`, e.g. `cv.job_finished`; only that module may publish it |
| `source` | The publishing module's id |
| `data` | Plain JSON values only |

**Named or typed:** shared events (the core's, the Hub's, ones several modules agree on: `TaskUpdated`, `VoiceTranscript`, …) stay typed classes here, with their fields checked. A named event that becomes widely used, or whose payload needs checking, gets a typed class at the next planned restart ([decisions](../architecture/decisions.md#decided)). Helpers: `event_name_ok(name, pattern=False)` (is it `<module>.<what>`, or with `pattern` also `<module>.*`) and `SubscriptionHandle` (from `subscribe` and `subscribe_named`, for `unsubscribe`), both in `assistant.contracts`.

**Named events** (modules talk to each other through named events; a tool is only for a call out, [decisions](../architecture/decisions.md#decided)):

| Name | Published by | When | Data | Heard by |
|------|--------------|------|------|----------|
| `cv.job_finished` | cv | cv_agent's job task ends (`done` or `failed`) | `reply_to`, `agent_id`, `task_id`, `parent_task_id`, `state`, `job_dir`, `company`, `role`, `cv_result` (the `CV_RESULT` as JSON, or null), `summary` | job_search: wakes its agent if `reply_to` is it |
| `cv.job_submitted` | cv | the user's Submit in the CV Tool, once per Submit | `reply_to`, `job_id`, `job_dir`, `company`, `role`, `submitted_at`, `pdf_path`, `final_score`, `target_score`, `result` (result.json), `summary` | job_search: wakes its agent if `reply_to` is it |
| `html_viewer.tabs_changed` | html_viewer | the viewer's open tabs or highlights changed | `tabs`, `active`, `highlights` (`[path, text]` pairs) | talker: a `[Viewer] open: ...` line with your next message |
| `html_viewer.clip` | html_viewer | you snipped part of a page | `id`, `image_path`, `file`, `heading` | talker (images with your next message), temp_ui (thumbnails) |
| `temp_ui.clip` | temp_ui | you pasted an image into the chat box | as `html_viewer.clip`, `file` = `PASTED_FILE`, `heading` null | talker (`[Pasted] image`), temp_ui |
| `temp_ui.clip_dropped` | temp_ui | the × on a snip's thumbnail | `id` | talker: forgets it |

The HTML viewer's two are documented on its module page ([html_viewer's events](../../src/assistant/modules/html_viewer/docs/architecture.md#events)).

**Defined in:** `src/assistant/contracts/messages.py` (`ModuleEvent`), `src/assistant/contracts/module.py` (`event_name_ok`, `SubscriptionHandle`)

## Snip constants

**Shared limits** (in `assistant.contracts`, one owner, principle 19): `MAX_SNIPS = 3`, the snips sent with one message (the Talker keeps, the temp UI shows at most this many); `PASTED_FILE = "(pasted)"`, a pasted image's `file` in a snip's data (`temp_ui.clip`; the Talker labels it `[Pasted] image`). Used by `talker`, `temp_ui`.

**Defined in:** `src/assistant/contracts/messages.py`

## Access and permissions

Access lists and the messages of the core's [permissions handler](../architecture/permissions.md#access-lists-built). A task-agent module asks for its whole list with [`ctx.permissions.request_set`](modules.md#modulecontextpermissions); the handler answers from a saved grant, or asks you on one card: `PermissionRequested` → `AnswerPermissionRequest` → `PermissionChanged`.

**Reusable** · Used by: `job_search`, `task_agents`, `cv` (lists, through [`request_access`](infra.md#agent_access)); the core's handler (sends the cards); `talker`, `temp_ui` (show and answer them)

### `AccessKind`

`class AccessKind(StrEnum)`: `workspace` (its working folder, read and write; always kept when the list is allowed), `read` (a folder), `write` (a folder), `python` (a Python, with any arguments), `command` (a shell command, with any arguments), `chrome` (the Claude in Chrome tools), `message` (messaging another agent; `target` is its id, label `message <id>`; saved under `agent_hub` per sender kind, asked by the Hub's message gate).

### `AccessItem`

`AccessItem(kind: AccessKind, target: str = "")` (frozen)

One line of an access list. `target`: the resolved folder, the Python's path or the command; empty for Chrome.

| Member | Does |
|--------|------|
| `key` | `kind:target` (or `chrome`): names the item in answers and saved grants |
| `from_key(key)` | The item a key names. `ValueError` for an unknown kind |
| `trimmable` | Whether the card gives it a tick box (not the workspace) |
| `label` | The line on the card: "read C:\Jobs", "run … (any arguments)", "use Chrome" |

### `AccessNote`

`AccessNote(text: str, items: tuple[str, ...] = (), source: "rule" | "review" | "refused" = "rule")` (frozen)

A line on the card about some items (their keys): a fixed rule warning, the review's note (`review`: one line of an [`AddCardNotes`](#addcardnotes)), or an item taken off the list.

### `AccessDenied`, `AccessPending`

Exceptions from `request_set`. `AccessDenied`: you denied the list, didn't answer in time, or the workspace was refused (raised by [`granted_config`](infra.md#agent_access)). `AccessPending`: the list waits on a card (`wait=False`); a module's `start` lets it through, so the start ends at once with this reason, and the handler turns the module on after your Allow.

### `PermissionRequested`

`PermissionRequested(request_id, module_id, subject="", action="access", reason="", items=(), notes=(), reviewed=None, rules=(), caller="")` (event)

A card for you. `action`: `access` (a module's list), `grant` / `revoke` (an agent's call, `caller`, waiting for your yes), `message` (agent `caller` wants to message the agent in its one `message:` item; answered Allow once, Always allow or Deny), or `confirm` (a risky step `caller` asks for: a reload, an add, a remove, `modules.off` with dependents, the Talker's restart; `reason` says what, e.g. `modules.add (package: x)`; no items; Allow or Deny; **Auto never skips it**, only a `you` caller runs at once; sent by [`ctx.permissions.confirm`](modules.md#modulecontextpermissions) and the core's [ask-first gate](tools.md#the-ask-first-gate)). `items`: the lines offered. `notes`: refused items, rule warnings, then the review's notes. `reviewed`: `True` or `False` for an access list (`False` shows "not reviewed"), `None` for no review step. `rules`: the fixed rules. Published by the handler; `temp_ui` shows it with tick boxes, the Talker says it.

An `access`, `grant`, `revoke` or `message` card is not shown when the asking agent is in Auto: the handler applies the step without one ([`PermissionsHandler`](core.md#permissionshandler)).

### `AnswerPermissionRequest`

`AnswerPermissionRequest(request_id: str, allow: bool, keep: tuple[str, ...] | None = None, remember: bool = True)` (command)

Your answer to a card. `keep`: the keys of the ticked items (`None`: all of them); ignored on Deny. `remember`: for a `message` card, `False` is Allow once (this message only, nothing saved) and `True` is Always allow; other cards ignore it. The temp UI's buttons set it; the Talker's ALLOW sends `False`. Handled by the core. A control command: only a `you` caller or a relay (`[core.permissions] relays`, the Talker) may send it; anyone else gets `failed`. **Result:** `ok` (`"allowed"` or `"denied"`); `invalid_arguments` if the card isn't open or a key isn't on it.

### `PermissionChanged`

`PermissionChanged(module_id, subject="", granted=(), request_id="", text="")` (event)

A grant was saved, denied, widened or revoked, or a card closed. `request_id`: the card it closes, if any (UIs drop it). `granted`: what the module or subject holds now. `text`: what happened, for you.

### `ReviewAccessList`

**Reusable** · Used by: the core's permissions handler sends; `agent_hub` handles (its `Reviewer`, `agent_hub/review.py`)

`ReviewAccessList(request_id: str, reviewer: str, who: str, reason: str = "", items: tuple[str, ...] = (), warnings: tuple[str, ...] = (), timeout: float = 90.0)` (command)

The core asks for a review of an access list before its card shows. The reviewer is a listener, and **the core never starts a task** (decision D6 in [decisions](../architecture/decisions.md)). `reviewer`: the agent that reviews (`[core.permissions] reviewer`, passed in the command); `who`: how the card names the list; `items`: the items' labels; `warnings`: the notes already on the card. **Result:** only whether a review started (`ok`, value the review task's id); `not_available` when nothing handles it (no Hub) or the reviewer is busy, and the card shows "not reviewed" at once. The notes come back as `AddCardNotes` within `timeout` seconds; the handler waits `timeout` + 5 s (`REVIEW_GRACE`), then shows the card "not reviewed". A command, not an event, so that with no Hub the router answers at once instead of a 90 s wait.

### `AddCardNotes`

**Reusable** · Used by: `agent_hub` sends; the core handles (`PermissionsHandler.add_notes`)

`AddCardNotes(request_id: str, notes: tuple[str, ...] = (), reviewed: bool = True)` (command)

A review's outcome for a card waiting on `ReviewAccessList`. `notes`: one line per risk; the core keeps at most 8 (`MAX_REVIEW_LINES`), each cut to 300 characters, as `AccessNote(source="review")`. `reviewed=False`: the review didn't finish (cancelled, failed, timed out), so the card says "not reviewed". `invalid_arguments` when no review waits for `request_id` (a late answer is refused).

    # the reviewer, once its task ends
    await ctx.send(AddCardNotes(request_id=cmd.request_id, notes=("writes outside its folder",), reviewed=True))

**Defined in:** `src/assistant/contracts/permissions.py` · **Tests:** `tests/test_permissions_handler.py`, `tests/test_access_cards.py`, `tests/test_review_listener.py`, `src/assistant/modules/agent_hub/tests/test_review.py`

## Voice

Voice input ([design](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice_in-module)). A module that needs the mic requires the voice contract [`IVoice`](#ivoice); a UI button may send the commands instead. `voice_in` provides the one and handles the other, with the same sessions, and publishes the events. `VoiceState` and `VoiceTranscript` carry `correlation_id` = the session id (the `StartListening` command's id, or the id given to `IVoice.listen`), so each caller follows only its own session.

### `IVoice`

**Reusable** · Used by: `voice_in` provides; `voice_notes` requires

`class IVoice(Contract)`, single provider, in `assistant.contracts`.

| Method | Does |
|--------|------|
| `async listen(session_id, destination=VoiceDestination.CALLER) -> Result` | Open a session under an id the caller made (`uuid4().hex`), so it can follow its events from the first one. Value `{"session_id"}`. The second `listen` wins, as with `StartListening` |
| `async finish(session_id, discard=False) -> Result` | End **that** session only; another caller's is never touched. Value `{"text"}`. A session that already ended (taken over, failed, a silence stop) gives `{"text": "", "ended": true}` |

`VoiceDestination` (enum): `talker` (the final text also goes to the Talker as `InputReceived(source="voice")`) or `caller` (only the events). One mic, one session at a time: "sessions" means each caller owns its own session id, not two at once. Look the provider up at each call (`ctx.get_one(IVoice)`), never keep it: a reload of `voice_in` swaps it. Requiring it makes the core turn `voice_in` on first. Turning `voice_in` off is never refused: you stay on, and the result names you, so cope with it being gone.

    voice = ctx.get_one(IVoice)
    session = uuid4().hex
    await voice.listen(session, VoiceDestination.CALLER)   # then follow VoiceTranscript with correlation_id == session
    text = (await voice.finish(session)).value["text"]

### `StartListening`

**Reusable** · Used by: `temp_ui` sends; `voice_in` handles (the command form of `IVoice.listen`, for UI buttons)

`StartListening(send_as_input: bool = True)` (command)

Turn the mic on. With `send_as_input=False` (dictating into a text box, say) the text goes only to `VoiceTranscript` subscribers, never to the Talker. **Result:** `ok` once the service says `started`, value `{"session_id"}`. **The second press wins:** a start while a session is open ends that session the way `discard=True` does, with `VoiceState(idle, reason="taken_over")` and an empty final for it, so its text never reaches the Talker; a `StopListening` it was waiting on gets `ok`, value `{"text": "", "taken_over": true}`. Each UI follows only the sessions it started (by this command's id). `not_available` (retryable) if the service couldn't start or the mic or engine failed; `failed` for `busy` or a denied `microphone` permission (the microphone request only logs and allows, so this one doesn't happen). A running service that `voice_in` reuses gets a quick `/health` check first, so a failed model fails at once with `engine_failed`.

### `StopListening`

**Reusable** · Used by: `temp_ui` and `voice_notes` send; `voice_in` handles

`StopListening(discard: bool = False, agent_id: str | None = None)` (command)

Turn the mic off. **`agent_id`:** the agent tab the stop was pressed in. `voice_in` keeps it on the session and publishes the final as `InputReceived(source="voice", agent_id=...)`, so the text reaches that tab's Talker even if you switch tabs while the text is still being cleaned. `None` (another UI, or a stop by a long silence): the tab in focus when the text arrives. **Result:** `ok` after the final arrives, value `{"text", "latency_ms"}`; nothing listening: `ok` with `None`. `failed` if the mic was lost (its text is dropped), the service stopped, or no final came in time (`reply_timeout`; `final_timeout_on_send` when the text comes only on send or is cleaned in pieces).

**`discard=True`** (a clear button): throw the session away instead. `voice_in` closes the socket (the service aborts and sends no final), publishes an empty final `VoiceTranscript` (clears the line) and `VoiceState(idle, reason="cleared")`, and sends nothing to the Talker; a final that still arrives is ignored. **Result:** `ok`, value `{"text": "", "discarded": true}`; nothing listening: `ok` with `None`. To carry on, the UI sends `StartListening` next; a `busy` answer within 2 s of a clear is retried once.

### `ListeningState`

**Reusable** · Used by: `VoiceState`

`StrEnum`: `idle` (mic off), `starting` (clicked; the service may be launching, the mic opening), `listening` (mic open, text coming), `dropped` (the mic went away mid-session; waiting for it to come back, then `listening` or `failed`), `finishing` (the mic is off and the last piece is being cleaned; the detail is "cleaning up…", then `idle`; for [two passes](../../src/assistant/modules/voice_in/docs/voice-service.md#two-passes-live-text-cleaned-piece-by-piece)), `failed` (went wrong; the event's `reason` and `detail` say what).

### `VoiceState`

**Reusable** · Used by: `voice_in` publishes; `temp_ui` subscribes

`VoiceState(state: ListeningState, reason: str | None = None, detail: str | None = None)` (event)

The mic's state changed. `reason` is the service's error code (`busy`, `mic_unavailable`, `mic_lost`, `engine_failed`), one of the app's own (`not_allowed`, `service_unavailable`, `service_stopped`, `timed_out`), `"mic_dropped"` on `dropped`, `"silence"` on an idle after a silence stop, `"cleared"` on an idle after `StopListening(discard=True)`, or `"taken_over"` on an idle when a second `StartListening` took the mic (the UI says cancelled); `detail` is a short sentence for the button (on `dropped`: *mic dropped, waiting 15 s for it to come back*).

### `VoiceTranscript`

**Reusable** · Used by: `voice_in` publishes; `temp_ui` and any module that wants voice text subscribe

`VoiceTranscript(session_id: str, text: str, final: bool = False, settled_chars: int = 0)` (event)

The live text: each partial (`final=False`), then once the final text (`final=True`; empty clears the line). `settled_chars`: how many characters from the start of `text` are settled (cleaned by the final engine, or given up on); the rest is rough live text, which a UI may dim. Always 0 with one engine. `voice_in` publishes it in sentence case, and the final with one end mark ([text cleanup](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice_in-module), `[modules.voice_in] cleanup`); the engine's raw text is only in the log. This is the public stream of voice text; `InputReceived(source="voice")` is only the Talker's way in.

**Defined in:** `src/assistant/contracts/voice.py`

### The voice service protocol

Not part of `assistant.contracts`. The `/ws/listen` messages are the voice module's own (`voice_service.protocol`, in `voice_in`'s `app/` folder), shared only by the voice service and `voice_in`. They are documented on the voice module's page: [the protocol](../../src/assistant/modules/voice_in/docs/voice-service.md#the-protocol).

### The voice service's parts

Not part of the core either. The service's engines, audio sources, piece cutter, server, config and model download live inside `voice_in/app/voice_service/` and are never imported by the assistant. They are documented on the voice module's page: [the voice service: files and classes](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-files-and-classes).
