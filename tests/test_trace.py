"""The core's trace (`[core] trace = true`): one line per delivered command and per published
event, tied by the correlation id, with no arguments or texts; nothing at all when it's off."""

import json
import logging

from assistant.contracts import Command, Event, InvokeTool, Manifest, ModuleEvent, Result, SessionTheme
from assistant.core import App
from assistant.core.bus import EventBus
from assistant.core.container import Container
from assistant.core.context import ScopedContext
from assistant.core.router import CommandRouter
from assistant.core.trace import Trace
from assistant.infra.log import LogSink
from assistant.testkit import Calculator, make_config, wait_until


class Ping(Command):
    secret: str = ""


class Pinged(Event):
    words: str = ""


def lines(text: str) -> list[dict]:
    return [json.loads(line) for line in text.splitlines()]


async def test_a_command_and_an_event_each_get_a_line_with_the_correlation_id_and_no_texts():
    sink = LogSink()  # held in memory until the launch's folder exists, like any log file
    trace = Trace(sink)
    router, bus = CommandRouter(trace=trace), EventBus(queue_size=1, trace=trace)
    seen: list[Event] = []

    async def on_ping(command: Ping) -> Result:
        bus.publish(Pinged(words="private words", correlation_id=command.correlation_id), "pinger")
        return Result.ok("a private answer")

    async def listener(event: Event) -> None:
        seen.append(event)

    router.register(Ping, on_ping)
    bus.subscribe(Pinged, listener, owner="one")
    bus.subscribe(Event, listener, owner="two")
    ping = Ping(secret="hunter2", correlation_id="call-7", sent_by="sender")
    assert (await router.send(ping)).is_ok
    await wait_until(lambda: len(seen) == 2)
    # Three more without yielding: each queue (size 1) takes the first and drops what follows.
    bus.publish(Pinged(words="again"))
    bus.publish(Pinged(words="again"))
    bus.publish(ModuleEvent(name="pinger.done", source="pinger", data={"note": "private data"}), "pinger")
    assert not (await router.send(InvokeTool(name="x", args={"word": "private"}))).is_ok  # no handler
    await wait_until(lambda: len(seen) == 4)

    text = sink.held()
    event, command, fits, dropped, named, no_handler = lines(text)
    assert event == {"t": event["t"], "kind": "event", "type": "Pinged", "publisher": "pinger", "id": event["id"],
                     "correlation_id": "call-7", "offered": 2, "dropped": 0}  # fmt: skip
    assert command == {"t": command["t"], "kind": "command", "type": "Ping", "sent_by": "sender", "id": ping.id,
                       "correlation_id": "call-7", "status": "ok", "ms": command["ms"]}  # fmt: skip
    assert command["ms"] >= 0 and command["t"] >= event["t"]
    assert (fits["publisher"], fits["offered"], fits["dropped"]) == ("core", 2, 0)
    assert (dropped["type"], dropped["offered"], dropped["dropped"]) == ("Pinged", 2, 2)
    assert (named["type"], named["publisher"], named["offered"], named["dropped"]) == ("pinger.done", "pinger", 1, 1)
    assert (no_handler["type"], no_handler["sent_by"], no_handler["status"]) == ("InvokeTool", "core", "not_available")
    for private in ("hunter2", "private", "again"):
        assert private not in text
    await bus.close()


async def test_a_modules_publish_names_it_as_the_publisher():
    sink = LogSink()
    bus = EventBus(trace=Trace(sink))
    ctx = ScopedContext(Manifest(id="pinger", publishes=(Pinged,), publishes_named=("pinger.done",)), CommandRouter(),
                        bus, Container(), {}, logging.getLogger("pinger"))  # fmt: skip
    ctx.publish(Pinged())
    ctx.publish_named("pinger.done", {"n": 1})
    found = [(line["type"], line["publisher"]) for line in lines(sink.held())]
    assert found == [("Pinged", "pinger"), ("pinger.done", "pinger")]
    await bus.close()


async def test_the_app_writes_trace_jsonl_only_when_core_trace_is_on(tmp_path):
    def app_in(folder, **core) -> App:
        return App([Calculator], {**make_config("calculator", **core), "logging": {"dir": str(folder)}})

    off = app_in(tmp_path / "off")
    assert off.trace is None and off.router._trace is None and off.bus._trace is None
    await off.start()
    assert (await off.router.send(InvokeTool(name="add", args={"a": 1, "b": 2}))).value == 3
    await off.stop()
    assert not (tmp_path / "off" / "trace.jsonl").exists()

    on = app_in(tmp_path / "on", trace=True)
    await on.start()
    assert (await on.router.send(InvokeTool(name="add", args={"a": 20, "b": 22}, correlation_id="sum-1"))).value == 42
    on.bus.publish(SessionTheme(text="a private theme", correlation_id="sum-1"))
    await on.stop()
    found = lines((tmp_path / "on" / "trace.jsonl").read_text(encoding="utf-8"))
    tied = [(line["kind"], line["type"]) for line in found if line["correlation_id"] == "sum-1"]
    assert tied == [("command", "InvokeTool"), ("event", "SessionTheme")]
    assert ("event", "ModuleStateChanged") in {(line["kind"], line["type"]) for line in found}  # the core's own
    assert "private" not in json.dumps(found)
    assert all(set(line) <= {"t", "kind", "type", "sent_by", "publisher", "id", "correlation_id", "status", "ms",
                             "offered", "dropped"} for line in found)  # fmt: skip
