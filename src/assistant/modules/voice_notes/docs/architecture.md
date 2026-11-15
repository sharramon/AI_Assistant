# voice_notes: architecture

## Interface

| | |
|---|---|
| Tools | none |
| Handles | nothing |
| Calls | the voice contract [`IVoice`](../../../../../docs/api/messaging.md#ivoice): `listen(session_id, VoiceDestination.CALLER)` (the words go to this page only, not the Talker), `finish(session_id)` (`discard=True` when the module stops mid-recording); it sends no commands |
| Publishes | nothing |
| Listens to | [`VoiceState`](../../../../../docs/api/messaging.md#voicestate), [`VoiceTranscript`](../../../../../docs/api/messaging.md#voicetranscript): only sessions it started |
| Its page | `GET /` the page, `GET /events` (Server-Sent Events: a `voice` item with state, detail, live text and `settled`; a `final` item with each recording's text), `POST /record` `{"on": true \| false}` |

## Owns and launches

- **A page server** on `127.0.0.1:8770` (standard library, `asyncio.start_server`; cut down from the temp UI's). A request from another host or another origin ([`local_request`](../../../../../docs/api/app_kit.md#local_guard)) is refused, so only a page on this machine drives it. The server answers 403.
- **An Edge app window** for the page (`window = "app"`), on its own Edge profile; a window left from a previous launch is closed first, and the window is closed when the module stops.
- **The notes themselves** live in the page's local storage, not in the app.
- It launches nothing else; `voice_in` launches the voice service.

## Inner workings

Everything is in `module.py` and `page.html`.

```mermaid
classDiagram
    direction LR
    class VoiceNotesModule {
        <<module>>
        in module.py
        +start() page server, the window
        +stop() finish(discard) if recording
        -_record(on) dict
        -_on_voice_state(VoiceState)
        -_on_voice_text(VoiceTranscript)
        -_set_voice(changes)
        -_push(item)
        -_serve(reader, writer)
        -_stream(writer)
        -_mine: ids of its sessions
        -_session: the followed session
        -_open: starting or on
        -_voice: the voice item
    }
    class IVoice {
        <<contract>>
        provided by voice_in
        +listen(session_id, destination) Result
        +finish(session_id, discard) Result
    }
    class page {
        in page.html, Edge window
        Record / Stop · notes · Copy
        local storage
    }
    VoiceNotesModule --> IVoice : ctx.get_one at each call
    page --> VoiceNotesModule : POST /record
    VoiceNotesModule --> page : SSE /events (voice, final)
```

```mermaid
flowchart LR
    subgraph Page["Notes page (Edge window)"]
        Btn["Record / Stop"]
        Area["notes area<br/>settled text normal,<br/>live rest grey italic"]
        Store[("local storage")]
    end
    subgraph VN["voice_notes module"]
        Http["page server :8770<br/>/record · /events"]
        Mine["its sessions<br/>(ids it made, _mine)"]
        Follow["follow one session<br/>drop stale · taken_over"]
    end
    VI["<b>voice_in</b><br/>IVoice"]
    UI["temp UI mic"]

    Btn -- "POST /record" --> Http
    Http -- "IVoice.listen(id, CALLER)<br/>IVoice.finish(id)" --> VI
    Http -. remembers id .-> Mine
    VI -- "VoiceState · VoiceTranscript" --> Follow
    Mine --> Follow
    Follow -- "SSE: voice · final" --> Area
    Area --> Store
    UI -. "second press wins" .-> VI
```

```mermaid
sequenceDiagram
    participant P as Notes page
    participant N as voice_notes
    participant V as voice_in (IVoice)
    P->>N: POST /record (on)
    N->>N: session_id = uuid4().hex, kept in _mine
    N->>V: listen(session_id, VoiceDestination.CALLER)
    V-->>N: VoiceState starting, listening
    loop while you speak
        V-->>N: VoiceTranscript (live, settled_chars)
        N-->>P: voice item: text, settled
    end
    P->>N: POST /record (off)
    N->>V: finish(session_id)
    V-->>N: VoiceTranscript final
    N-->>P: final item: replaces the recorded stretch
```

- **Only its own sessions.** It makes each session's id itself and remembers it before calling `listen` (the first state arrives while the call is handled), and ignores every other session, such as the temp UI's mic. Of its own, it follows the latest one that sent `starting`; an older one's updates are dropped.
- **The second press wins.** If the temp UI's mic takes over, `voice_in` ends this session with `VoiceState(idle, reason="taken_over")`; the page says cancelled, drops those words, and sends no stop.
- **The live line.** `starting`, `idle` and `failed` clear the text; `finishing` keeps it until the final. The first `settled` characters of the text are cleaned; the page shows them as notes and the rest grey and italic.
- **The final replaces the stretch.** It is pushed even when empty (cancelled or cleared), which removes the stretch.
- **No provider** (voice input mid-reload, or turned off): Record fails with "voice input is off" and the `voice` item goes to `failed`.

## Planned

Later: the page server becomes a shared one.
