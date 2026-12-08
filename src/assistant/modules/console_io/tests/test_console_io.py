"""console_io (terminal 1): a restart (off, then on) reusing its one input thread. Uses only the
shared test kit."""

import queue
import threading

from assistant.contracts import ActivateModule, DeactivateModule, InputReceived
from assistant.core import App
from assistant.modules.console_io import ConsoleIO
from assistant.modules.console_io import module as console_module
from assistant.testkit import make_config, wait_until


async def test_console_io_restart_reuses_one_input_thread(monkeypatch):
    lines: queue.Queue[str | None] = queue.Queue()

    def fake_input() -> str:
        line = lines.get()
        if line is None:
            raise EOFError
        return line

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(console_module, "_stdin", console_module._StdinReader())
    app = App([ConsoleIO], make_config("console_io"))
    inputs: list[str] = []

    async def record(event: InputReceived) -> None:
        inputs.append(event.text)

    app.bus.subscribe(InputReceived, record)
    await app.start()
    assert (await app.router.send(DeactivateModule(module_id="console_io"))).is_ok
    assert (await app.router.send(ActivateModule(module_id="console_io"))).is_ok
    lines.put("hello")
    await wait_until(lambda: inputs == ["hello"])
    assert sum(t.name == "console-input" for t in threading.enumerate()) == 1
    await app.stop()
    lines.put(None)  # end the reader thread
