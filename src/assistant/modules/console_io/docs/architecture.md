# console_io: architecture

## Interface

| | |
|---|---|
| Tools · Handles | none |
| Calls | [`ShutdownRequested`](../../../../../docs/api/messaging.md#shutdownrequested) (`reason="console exit"`): a command the core handles, sent on the exit words (`exit`, `quit`, or the end of stdin) |
| Publishes | [`InputReceived`](../../../../../docs/api/messaging.md#inputreceived) (`source="console_io"`) |
| Listens to | [`ResponseReady`](../../../../../docs/api/messaging.md#responseready): replies to its own inputs, and uncorrelated ones (the assistant speaking first) |

## Owns and launches

- **One stdin reader thread per process** (`_StdinReader`, a daemon thread named `console-input`). A blocking `input()` can't be cancelled, so the thread outlives a deactivated module and is reused when it's activated again; lines typed while it's off are dropped.

## Inner workings

Everything is in `module.py`.

```mermaid
classDiagram
    direction LR
    class ConsoleIO {
        <<module>>
        in module.py
        +init(ctx) reads prompt, subscribes ResponseReady
        +start() attaches to the reader, prints the prompt
        +stop() detaches
        -_submit(text)
        -_on_response(event)
        -_awaiting: ids of inputs with no reply yet
    }
    class StdinReader {
        <<one per process>>
        in module.py
        +attach(loop, callback)
        +detach(callback)
        -_run() the console-input thread
    }
    ConsoleIO --> StdinReader : attach · detach
    StdinReader ..> ConsoleIO : call_soon_threadsafe(_submit, line)
```

In the diagram, `StdinReader` is the code's `_StdinReader`: the leading underscore is left out of a class's name there.

```mermaid
flowchart LR
    You(["You type"]) --> Thread["console-input thread<br/>_StdinReader._run"]
    Thread -- "call_soon_threadsafe" --> Sub["ConsoleIO._submit"]
    Sub -- "a line: InputReceived" --> Core["core"]
    Sub -- "exit · quit: ShutdownRequested" --> Core
    Core -- ResponseReady --> Resp["ConsoleIO._on_response"] --> Print["printed, then the prompt"]
```

- **Which replies are printed:** a `ResponseReady` with a `correlation_id` is printed only if it answers an input this module published (the id is in `_awaiting`); one with no `correlation_id` is always printed. Replies to other clients' inputs are skipped.
- **An empty line** only prints the prompt again. **The end of stdin** counts as `exit` and ends the thread.

## Planned

Nothing specific. A core module: part of the main app.
