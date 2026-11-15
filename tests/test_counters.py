"""The core's counters, always on: commands by result status, events published and dropped, handler
timeouts and errors, permission cards shown, allowed, denied and timed out; `generated/stats.json`
and the core menu's `modules.stats`."""

import asyncio
import json

from assistant.contracts import AnswerPermissionRequest, Command, Event, InvokeTool, PermissionRequested, Result
from assistant.core import App
from assistant.core.bus import EventBus
from assistant.core.counters import Counters
from assistant.core.permissions.handler import PermissionsHandler
from assistant.core.router import CommandRouter
from assistant.testkit import Calculator, make_config, wait_until


class Ping(Command):
    pass


class Pinged(Event):
    n: int = 0


def test_counters_start_at_zero_once_declared_and_add_up():
    counters = Counters()
    counters.zero("a.one", "a.two")
    counters.add("a.two")
    counters.add("a.two", 2)
    counters.zero("a.two")  # declared again: it keeps counting
    counters.add("b.new")
    report = counters.report()
    assert report["counters"] == {"a.one": 0, "a.two": 3, "b.new": 1} and report["since"]
    assert counters.get("a.two") == 3 and counters.get("never") == 0


async def test_the_router_counts_every_command_by_its_result_status():
    counters = Counters()
    router = CommandRouter(counters=counters)
    assert counters.report()["counters"] == {f"commands.{s}": 0 for s in
                                             ("cancelled", "failed", "invalid_arguments", "not_available", "ok", "timed_out")}  # fmt: skip
    assert not (await router.send(Ping())).is_ok  # no handler

    async def slow(command: Ping) -> Result:
        await asyncio.sleep(10)
        return Result.ok()

    router.register(Ping, slow)
    assert not (await router.send(Ping(), timeout=0.02)).is_ok  # a timeout
    router.unregister(Ping, slow)

    async def quick(command: Ping) -> Result:
        return Result.ok()

    router.register(Ping, quick)
    assert (await router.send(Ping())).is_ok and (await router.send(Ping())).is_ok
    found = counters.report()["counters"]
    assert (found["commands.not_available"], found["commands.timed_out"], found["commands.ok"]) == (1, 1, 2)
    assert found["commands.failed"] == 0


async def test_the_bus_counts_published_and_dropped_events_and_handler_timeouts_and_errors():
    counters = Counters()
    bus = EventBus(queue_size=1, handler_timeout=0.05, counters=counters)
    seen: list[int] = []

    async def handler(event: Pinged) -> None:
        seen.append(event.n)
        if event.n == 1:
            raise RuntimeError("boom")
        if event.n == 2:
            await asyncio.sleep(10)

    bus.subscribe(Pinged, handler)
    for n in range(3):  # published without yielding: only the first fits the queue, two are dropped
        bus.publish(Pinged(n=n))
    await wait_until(lambda: seen == [0])
    bus.publish(Pinged(n=1))  # its handler raises
    await wait_until(lambda: counters.get("events.handler_errors") == 1)
    bus.publish(Pinged(n=2))  # its handler is cancelled after the timeout
    await wait_until(lambda: counters.get("events.handler_timeouts") == 1)
    assert counters.report()["counters"] == {"events.published": 5, "events.dropped": 2, "events.handler_errors": 1,
                                             "events.handler_timeouts": 1}  # fmt: skip
    await bus.close()


async def test_the_permissions_handler_counts_cards_shown_allowed_denied_and_timed_out(tmp_path):
    counters, published = Counters(), []

    async def send(command):
        return Result.ok([])

    handler = PermissionsHandler(send, published.append, lambda contract: None, tmp_path / "permissions.toml",
                                 answer_timeout=0.2, counters=counters)  # fmt: skip
    assert counters.report()["counters"] == {"cards.allowed": 0, "cards.denied": 0, "cards.shown": 0, "cards.timed_out": 0}

    async def step() -> Result:
        return Result.ok("ran")

    async def card(answer: bool | None) -> Result:
        """One confirm card from an agent, answered Allow, Deny, or not at all."""
        shown = len(published)
        asking = asyncio.create_task(handler.confirm("core", "an_agent", "do it", step, wait=True))
        await wait_until(lambda: len(published) > shown and isinstance(published[-1], PermissionRequested))
        if answer is not None:
            assert (await handler.answer(AnswerPermissionRequest(request_id=published[-1].request_id, allow=answer))).is_ok
        return await asyncio.wait_for(asking, 3)

    assert (await card(True)).value == "ran"
    assert not (await card(False)).is_ok
    assert "no answer in time" in (await card(None)).error
    assert (await card(True)).is_ok
    assert counters.report()["counters"] == {"cards.shown": 4, "cards.allowed": 2, "cards.denied": 1, "cards.timed_out": 1}
    await handler.close()


async def test_the_app_writes_stats_json_and_answers_modules_stats(tmp_path):
    folder = tmp_path / "generated"
    app = App([Calculator], make_config("calculator", generated_dir=str(folder)))
    await app.start()

    def stats() -> dict:
        return json.loads((folder / "stats.json").read_text(encoding="utf-8"))

    written = stats()  # at start, with the other generated files: every counter listed
    assert "_generated" in written and written["since"] == app.counters.since
    assert {"commands.ok", "commands.timed_out", "events.published", "events.dropped", "events.handler_timeouts",
            "events.handler_errors", "cards.shown", "cards.allowed", "cards.denied", "cards.timed_out"} <= set(written["counters"])  # fmt: skip

    assert (await app.router.send(InvokeTool(name="add", args={"a": 1, "b": 2}))).is_ok
    assert not (await app.router.send(InvokeTool(name="add", args={}))).is_ok
    answer = await app.router.send(InvokeTool(name="modules.stats", caller="any_agent"))  # no card, any caller
    assert answer.is_ok and answer.value["since"] == app.counters.since
    assert answer.value["counters"]["commands.ok"] >= 1 and answer.value["counters"]["commands.invalid_arguments"] == 1
    assert answer.value["counters"]["events.published"] >= 1  # the calculator's ModuleStateChanged
    assert stats()["counters"]["commands.invalid_arguments"] == 0  # not rewritten on every count

    await app.stop()
    assert stats()["counters"]["commands.invalid_arguments"] == 1  # the last counts, written at shutdown
    assert stats()["counters"]["commands.ok"] >= 2 and not list(folder.glob("*.tmp"))
