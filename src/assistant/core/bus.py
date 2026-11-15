"""In-process publish/subscribe with isolated, bounded delivery per subscriber."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from assistant.contracts import Event
from assistant.core.counters import Counters
from assistant.core.trace import Trace

log = logging.getLogger(__name__)

EventHandler = Callable[[Event], Awaitable[None]]

# The bus's counters.
PUBLISHED = "events.published"
DROPPED = "events.dropped"  # an event a subscription couldn't take: its queue was full
HANDLER_TIMEOUTS = "events.handler_timeouts"
HANDLER_ERRORS = "events.handler_errors"


class Subscription:
    """Delivers matching events to one handler, in order, from a bounded queue.

    Each subscription has exactly one worker task, so a slow or failing handler
    only delays its own events, and the number of tasks never grows with traffic.
    """

    def __init__(
        self,
        event_type: type[Event],
        handler: EventHandler,
        owner: str,
        queue_size: int,
        handler_timeout: float | None,
        counters: Counters | None = None,
    ):
        self.event_type = event_type
        self.owner = owner
        self._handler = handler
        self._handler_timeout = handler_timeout
        self._counters = counters if counters is not None else Counters()
        self._queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=queue_size)
        self.task = asyncio.create_task(self._deliver(), name=f"events:{owner}:{event_type.__name__}")

    def offer(self, event: Event) -> bool:
        try:
            self._queue.put_nowait(event)
        except asyncio.QueueFull:
            return False
        return True

    async def _deliver(self) -> None:
        while True:
            event = await self._queue.get()
            try:
                async with asyncio.timeout(self._handler_timeout):
                    await self._handler(event)
            except TimeoutError:
                self._counters.add(HANDLER_TIMEOUTS)
                log.warning(
                    "%s: handler for %s exceeded %ss and was cancelled",
                    self.owner, type(event).__name__, self._handler_timeout,
                )
            except Exception:
                self._counters.add(HANDLER_ERRORS)
                log.exception("%s: handler for %s raised", self.owner, type(event).__name__)


class EventBus:
    def __init__(self, queue_size: int = 100, handler_timeout: float | None = 10.0,
                 counters: Counters | None = None, trace: Trace | None = None):  # fmt: skip
        """`counters`: where published and dropped events, and handler timeouts and errors, are
        counted (its own if none is given). `trace`: with one, every published event is written
        as a line; None costs nothing."""
        self._queue_size = queue_size
        self._handler_timeout = handler_timeout
        self._subs: list[Subscription] = []
        self._counters = counters if counters is not None else Counters()
        self._counters.zero(PUBLISHED, DROPPED, HANDLER_TIMEOUTS, HANDLER_ERRORS)
        self._trace = trace

    def subscribe(self, event_type: type[Event], handler: EventHandler, owner: str = "core") -> Subscription:
        """Receive every event that is an instance of `event_type` (so `Event` receives all)."""
        sub = Subscription(event_type, handler, owner, self._queue_size, self._handler_timeout, self._counters)
        self._subs.append(sub)
        return sub

    def unsubscribe(self, sub: Subscription) -> None:
        """Stop delivery. Events still queued for this subscription are dropped."""
        if sub in self._subs:
            self._subs.remove(sub)
        sub.task.cancel()

    def publish(self, event: Event, publisher: str = "core") -> None:
        """Queue the event for each matching subscriber and return immediately. `publisher`: the
        module it comes from (its context passes its id); anything else is the core's own."""
        offered = dropped = 0
        for sub in self._subs:
            if isinstance(event, sub.event_type):
                offered += 1
                if not sub.offer(event):
                    dropped += 1
                    log.warning("Dropped %s for %s: queue full", type(event).__name__, sub.owner)
        self._counters.add(PUBLISHED)
        if dropped:
            self._counters.add(DROPPED, dropped)
        if self._trace is not None:
            self._trace.event(event, publisher, offered, dropped)

    async def close(self) -> None:
        subs, self._subs = self._subs, []
        for sub in subs:
            sub.task.cancel()
        await asyncio.gather(*(sub.task for sub in subs), return_exceptions=True)
