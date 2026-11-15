# voice_in: architecture

## Interface

| | |
|---|---|
| Tools | none (it has no menu) |
| Provides | [`IVoice`](../../../../../docs/api/messaging.md#ivoice) (`_Voice`): `listen(session_id, destination)` and `finish(session_id, discard)`, the same sessions as the commands, each ended only by its id |
| Handles | [`StartListening`](../../../../../docs/api/messaging.md#startlistening) (`send_as_input`), [`StopListening`](../../../../../docs/api/messaging.md#stoplistening) (`discard`, `agent_id`); the result has the final text |
| Calls | nothing |
| Publishes | [`VoiceState`](../../../../../docs/api/messaging.md#voicestate), [`VoiceTranscript`](../../../../../docs/api/messaging.md#voicetranscript) (live and final, with `settled_chars`), [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived) (`source="voice"`, only with `send_as_input`) |
| Listens to | nothing |
| To the service | the [`/ws/listen` protocol](voice-service.md#the-protocol), from `voice_service.protocol` (the only import from the service) |

## Owns and launches

- **Launches the voice service** on the first mic click, through [`CompanionApp`](../../../../../docs/api/app_kit.md#companionapp) (`python -m voice_service`, port 8767, ping `/health`, quit `/quit`), and quits it when the module stops. A service you started yourself is left running. **On a reload** the running service is handed to the new copy (no model reload; `CompanionHandover`), unless the service's own code changed: then it's quit, and the next mic click launches the new code.
- **One mic session at a time**, one WebSocket each. The second press wins: a new `StartListening` (or `IVoice.listen`) ends the open one with `VoiceState(idle, reason="taken_over")` and an empty final.
- **The service owns** the mic (`MicSource`, or `FileSource` / `FakeSource`), the engines (Zipformer for live text, whisper for the sent text, or two passes cleaned piece by piece: `PieceCutter` cuts, the `voice-clean` thread cleans), and mic-drop recovery. Its defaults are `app/voice_service/voice_service.toml`, beside its code.

## Inner workings

```mermaid
classDiagram
    direction LR
    class VoiceInModule {
        <<module>>
        in module.py
        +init(ctx) handles, provides IVoice
        +stop() aborts the session, stops the companion
        +export_state() the running service
        -_begin(session_id, send_as_input) Result
        -_finish_session(session_id, discard, agent_id) Result
        -_discard(session, reason, detail) Result
        -_open(session) Result
        -_ensure_service() model error or None
        -_send_start(session)
        -_read(session) the reader task
        -_publish_line(session)
        -_finish(session, final)
        -_fail(session, reason, detail, result)
        -_end(session, state, reason, detail, result)
        -_lock, _session, _cleared_at
    }
    class Voice {
        <<IVoice>>
        in module.py
        +listen(session_id, destination) Result
        +finish(session_id, discard) Result
    }
    class Session {
        <<dataclass>>
        in module.py
        id, send_as_input, agent_id
        ws, reader, ended
        partials, clean_pieces
        line: LiveLine
        result: Future
    }
    class LiveLine {
        in line.py
        +set_live(text)
        +settle(start, end, text, fallback)
        +segments() list~Segment~
    }
    class Segment {
        in line.py
        text, settled
    }
    class render {
        <<function>>
        in line.py
        segments, terms → text, settled_chars
    }
    class clean_text {
        <<function>>
        in cleanup.py
        raw, terms, final, capitalize → text
    }
    class CompanionHandover {
        in app_kit
        +app: CompanionApp
        +export()
        +stop()
    }
    class protocol {
        in voice_service.protocol
        Start, Stop
        Started, Partial, Cleaned, Refining
        MicDropped, MicBack, Final, Error
        +dump(message)
        +parse_service_message(raw)
    }
    Voice --> VoiceInModule : _begin · _finish_session
    VoiceInModule --> Session : one at a time
    Session --> LiveLine
    LiveLine --> Segment
    VoiceInModule ..> render : each line and the final
    render ..> clean_text : per segment
    VoiceInModule --> CompanionHandover : launch · reload
    VoiceInModule ..> protocol : every frame
```

In the diagram, `Voice` is the code's `_Voice` and `Session` is the code's `_Session`: the leading underscore is left out of a class's name there.

```mermaid
flowchart LR
    Btn["<b>Mic button</b><br/>temp UI"]
    Rec["<b>Record button</b><br/>voice_notes"]
    subgraph VI["voice_in (thin module)"]
        Cmd["StartListening / StopListening<br/>IVoice.listen / finish"]
        Line["LiveLine<br/>settled + live text"]
        Clean["render · clean_text<br/>case, terms, end mark"]
    end
    subgraph VS["voice service (own app, port 8767)"]
        Ws["WebSocket<br/>ws/listen"]
        Mic["MicSource"]
        Eng["engines<br/>Zipformer · whisper<br/>PieceCutter (two passes)"]
    end
    Talker["<b>Talker</b>"]
    Subs["temp UI · voice_notes"]

    Btn -- "StartListening · StopListening" --> Cmd
    Rec -- "IVoice.listen(id, CALLER)<br/>IVoice.finish(id)" --> Cmd
    Cmd -- "launch (CompanionApp)<br/>start · stop" --> Ws
    Mic --> Eng --> Ws
    Ws -- "partial · cleaned · refining · final" --> Line --> Clean
    Clean -- "VoiceState · VoiceTranscript" --> Subs
    Clean -- "InputReceived<br/>(send_as_input)" --> Talker
```

A session: `StartListening` (or `IVoice.listen`) goes to `_begin`, which ends any open session, asks for the `microphone` permission, launches the service if needed and opens a socket (`_open`). The reader task (`_read`) maps the service's frames: live text goes into `LiveLine`, which keeps a settled (cleaned) start and a live rest, and each change is published as a `VoiceTranscript`. `StopListening` (or `IVoice.finish`) goes to `_finish_session`, which sends `stop` and waits for the session's `result`; the final is cleaned and published (`_finish`), and sent to the Talker only if the session asked for it. Every session ends once, in `_end`. Details: [the voice_in module](voice-service.md#the-voice_in-module), [how errors reach the button](voice-service.md#the-voice_in-module-how-errors-reach-the-button), [threads and audio flow](voice-service.md#the-voice-service-threads-and-audio-flow).

## Planned

Later: the service taking several listeners at once, so two sessions could run together.
