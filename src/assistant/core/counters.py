"""The core's counters: how often something happened since the app started.

One object, owned by `App` and handed to the parts that count (the router, the bus, the
permissions handler). Kept in memory; `report()` is what `generated/stats.json` and the core
menu's `modules.stats` show. Counting is one dict update, so it is always on.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


class Counters:
    """Named counts. A part names its own counters (`commands.ok`, `events.dropped`,
    `cards.shown`) and declares them with `zero`, so a report lists them before the first one."""

    def __init__(self) -> None:
        self.since = datetime.now(UTC).isoformat(timespec="seconds")
        self._counts: dict[str, int] = {}

    def zero(self, *names: str) -> None:
        """Declare counters, at 0 unless they already count."""
        for name in names:
            self._counts.setdefault(name, 0)

    def add(self, name: str, by: int = 1) -> None:
        self._counts[name] = self._counts.get(name, 0) + by

    def get(self, name: str) -> int:
        return self._counts.get(name, 0)

    def report(self) -> dict[str, Any]:
        """`since` (when counting started, UTC) and every counter by name."""
        return {"since": self.since, "counters": dict(sorted(self._counts.items()))}
