# voice_in: voice input and the voice service

## Purpose

Speech to text for the whole app. `voice_in` is the thin module; the **voice service** (`app/voice_service` in this folder) is its own app that owns the mic and the speech engines. On by default. Full design: [voice](voice-service.md).

## Wrapper

| Field | Value |
|-------|-------|
| id | `voice_in` |
| provides | [`IVoice`](../../../../../docs/api/messaging.md#ivoice), the voice contract (a `_Voice` part using the same sessions as the commands) |
| requires / optional | none |
| handles | `StartListening`, `StopListening` |
| publishes | `VoiceState`, `VoiceTranscript`, `InputReceived` |
| permissions | optional: `microphone` |
| needs | none (`needs = []` in its `module.toml`) |
| packages | `fastapi`, `uvicorn`, `sherpa-onnx`, `faster-whisper`, `sounddevice` (the voice service's) and `websockets` (this module's client). `scripts/install_module_packages.py` installs every module's `packages`; without `websockets` the module fails to start and the rest of the app runs |

## Config

Defaults in `module.toml`, overridden key by key by your `config/voice_in.toml` (or `[modules.voice_in]` in `config/local.toml`):

| Key | Default | Meaning |
|-----|---------|---------|
| `host` | `"127.0.0.1"` | where the voice service listens |
| `port` | `8767` | its port |
| `start_timeout` | `20.0` | seconds for the service to answer `/health` after launching it |
| `service_config` | `""` | optional path passed to the service as `--config` |
| `reply_timeout` | `10.0` | seconds to wait for `started` after start, and for the final after stop |
| `live_text` | `true` | false: the text appears when you stop, even with a live engine |
| `final_timeout_on_send` | `90.0` | seconds to wait for the final when the text comes on send, or with two passes |
| `cleanup` | `true` | sentence case and one end mark per final; false: the raw text |
| `terms` | `["Isaac Sim", "USD", "glTF", "Unity", "Unitree", "Zipformer"]` | words the cleanup writes back as given |

The service: `app/voice_service/voice_service.toml` (engine choice, mic-drop wait, pieces), overridden by `voice_service.local.toml` beside it (not committed); every key is in [the voice service: config](voice-service.md#the-voice-service-config). Command timeouts: `[core.command_timeouts]` `StartListening` (30 s), `StopListening` (120 s).

## Code and tests

- Module: `src/assistant/modules/voice_in/` (`module.py`: `VoiceInModule`, `_Voice`, `_Session`; `line.py`: `LiveLine`, `Segment`, `render`; `cleanup.py`: `clean_text`)
- Service: `app/voice_service/` (the core puts `app/` on the import path; run it alone with `python -m voice_service` and that folder on `PYTHONPATH`). Its files and classes: [the voice service: files and classes](voice-service.md#the-voice-service-files-and-classes)
- Tests: `tests/` in this folder: `test_voice_in.py`, `test_voice_line.py`, `test_voice_text_cleanup.py`, `test_voice_service.py`, `test_voice_pieces.py`, `test_voice_contracts.py`, and `voice_client.py` (a local test client); on the [test kit](../../../../../docs/api/testkit.md)
- `docs/`: this overview, [Architecture](architecture.md), [Tools](tools.md) (generated from its menu), [the voice service](voice-service.md), and `docs.toml` (its docs tab and group)
