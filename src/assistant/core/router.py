"""Routes each command to its single handler, with timeouts and cooperative cancellation."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable, Iterator

from assistant.contracts import Command, Result, Status
from assistant.core.counters import Counters
from assistant.core.trace import Trace

log = logging.getLogger(__name__)

CommandHandler = Callable[[Command], Awaitable[Result]]

COMMANDS = "commands."  # its counters: `commands.<result status>`, one per `Status`


class CommandRouter:
    def __init__(self, default_timeout: float = 30.0, timeouts: dict[str, float] | None = None,
                 counters: Counters | None = None, trace: Trace | None = None):  # fmt: skip
        """`counters`: where every outcome is counted by its status (its own if none is given).
        `trace`: with one, every delivered command is written as a line; None costs nothing."""
        self._default_timeout = default_timeout
        self._timeouts = timeouts or {}
        self._handlers: dict[type[Command], CommandHandler] = {}
        self._inflight: dict[str, tuple[Command, asyncio.Task]] = {}
        self._holds = 0
        self._released = asyncio.Event()
        self._released.set()
        self._counters = counters if counters is not None else Counters()
        self._counters.zero(*(f"{COMMANDS}{status}" for status in Status))
        self._trace = trace

    @contextlib.contextmanager
    def hold(self) -> Iterator[None]:
        """While held (a module is being reloaded), a command with no handler waits for one,
        up to its timeout, instead of failing at once."""
        self._holds += 1
        self._released.clear()
        try:
            yield
        finally:
            self._holds -= 1
            if not self._holds:
                self._released.set()

    def register(self, command_type: type[Command], handler: CommandHandler) -> None:
        if command_type in self._handlers:
            raise ValueError(f"{command_type.__name__} already has a handler")
        self._handlers[command_type] = handler

    def unregister(self, command_type: type[Command], handler: CommandHandler) -> None:
        """Remove `handler`, but only if it is still the registered one."""
        if self._handlers.get(command_type) is handler:
            del self._handlers[command_type]

    async def send(self, command: Command, timeout: float | None = None) -> Result:
        """Run the command's handler and return its result. Never raises for handler problems.

        The timeout is, in order: `timeout`, the per-type value from config,
        then the default. On timeout the handler is cancelled. Every result is counted by its
        status (`commands.<status>`) and, with a trace, written as one line.
        """
        if not command.sent_by:  # a module's send is stamped by its context; anything else is the core's own
            command = command.model_copy(update={"sent_by": "core"})
        trace = self._trace
        started = time.perf_counter() if trace is not None else 0.0
        result = await self._deliver(command, timeout)
        self._counters.add(f"{COMMANDS}{result.status}")
        if trace is not None:
            trace.command(command, result.status, (time.perf_counter() - started) * 1000)
        return result

    async def _deliver(self, command: Command, timeout: float | None) -> Result:
        """`send`'s work: find the handler (waiting for one while held), run it, and turn every
        outcome into a `Result`."""
        name = type(command).__name__
        if timeout is None:
            timeout = self._timeouts.get(name, self._default_timeout)
        handler = self._handlers.get(type(command))
        if handler is None and self._holds:
            loop = asyncio.get_running_loop()
            started = loop.time()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._released.wait(), timeout)
            timeout = max(0.0, timeout - (loop.time() - started))
            handler = self._handlers.get(type(command))
        if handler is None:
            return Result.not_available(f"No handler for {name}")

        task = asyncio.create_task(handler(command), name=f"command:{name}:{command.id}")
        self._inflight[command.id] = (command, task)
        task.add_done_callback(lambda _: self._inflight.pop(command.id, None))
        try:
            done, _ = await asyncio.wait({task}, timeout=timeout)
        except asyncio.CancelledError:
            # The sender itself was cancelled; don't leave the handler running.
            task.cancel()
            raise

        if not done:
            task.cancel()
            return Result.timed_out(f"{name} timed out after {timeout}s")
        if task.cancelled():
            return Result.cancelled(f"{name} was cancelled")
        exc = task.exception()
        if exc is not None:
            log.error("Handler for %s raised", name, exc_info=exc)
            return Result.failed(f"{type(exc).__name__}: {exc}")
        result = task.result()
        if not isinstance(result, Result):
            return Result.failed(f"Handler for {name} returned {type(result).__name__}, not Result")
        return result

    def cancel(self, correlation_id: str) -> int:
        """Cancel in-flight commands whose id or correlation id matches. Returns how many."""
        matches = [
            task
            for command, task in self._inflight.values()
            if correlation_id in (command.id, command.correlation_id)
        ]
        for task in matches:
            task.cancel()
        return len(matches)

    def cancel_all(self) -> int:
        tasks = [task for _, task in self._inflight.values()]
        for task in tasks:
            task.cancel()
        return len(tasks)
