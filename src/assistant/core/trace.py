"""The launch's trace: one line per command the router delivers and per event the bus publishes.

Off unless `[core] trace = true`: then `App` builds one `Trace` on the launch's `trace.jsonl`
(`ctx.logs`' sink, so it lands in the launch's log folder) and hands it to the router and the
bus; without one they do nothing but a None check. Shapes only: a message's type, who sent it,
its ids, how it went. Never its arguments or texts, so the file holds nothing private. Lines
that share a `correlation_id` belong to one call.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from assistant.contracts import Command, Event, ModuleEvent, Status
from assistant.infra.log import write_line

log = logging.getLogger(__name__)

TRACE_FILE = "trace.jsonl"


class Trace:
    """Writes the trace lines to `sink` (what `SessionLogs.sink` gives: a `LogSink` or a path)."""

    def __init__(self, sink: Any) -> None:
        self._sink = sink
        self._failed = False

    def command(self, command: Command, status: Status, ms: float) -> None:
        """One delivered command: its class, stamped sender, ids, result status and duration."""
        self._write({"kind": "command", "type": type(command).__name__, "sent_by": command.sent_by,
                     "id": command.id, "correlation_id": command.correlation_id, "status": str(status),
                     "ms": round(ms, 1)})  # fmt: skip

    def event(self, event: Event, publisher: str, offered: int, dropped: int) -> None:
        """One published event: its class (a named event: its name), who published it, how many
        subscriptions it was offered to and how many of those dropped it (queue full)."""
        name = event.name if isinstance(event, ModuleEvent) else type(event).__name__
        self._write({"kind": "event", "type": name, "publisher": publisher, "id": event.id,
                     "correlation_id": event.correlation_id, "offered": offered, "dropped": dropped})  # fmt: skip

    def _write(self, line: dict[str, Any]) -> None:
        """Never raises: a trace that can't be written says so once and the app carries on."""
        try:
            write_line(self._sink, json.dumps({"t": datetime.now().isoformat(timespec="milliseconds"), **line}))
        except OSError:
            if not self._failed:
                self._failed = True
                log.exception("Couldn't write the trace (%s); later lines are dropped silently", TRACE_FILE)
