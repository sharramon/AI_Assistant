"""One line per finished task, in the launch's log folder: `tasks.jsonl`.

Listens to `TaskUpdated` (the Agent Hub's) and `SessionUsage` (every agent's). When a task
reaches a final state it appends one JSON line: the task, its agent and parent, how it ended,
when it started and finished, the tokens its agent used while it held the task, and how many
questions, permission cards and milestones it had (`records.py`). A task still open has no
line. Its menu, `task_records.recent`, gives the newest lines of this launch.

A listener nobody depends on: turning it off loses only the lines. It needs no other module;
with no Hub running there are no tasks and nothing is written. A reload hands the open tasks,
the usage totals and the recent lines to the new copy.
"""

from __future__ import annotations

import json
from typing import Any

from assistant.contracts import Manifest, Menu, ModuleContext, ModuleProtocol, Result, SessionUsage, TaskUpdated
from assistant.infra import UsageLedger
from assistant.infra.log import write_line
from assistant.modules.task_records import records

TASKS_FILE = "tasks.jsonl"
KEEP_RECENT = 200  # the newest lines kept in memory for `task_records.recent`
DEFAULT_RECENT = 10

menu = Menu()


class TaskRecordsModule(ModuleProtocol):
    manifest = Manifest(
        id="task_records",
        description="One line per finished task in the launch's log folder: how it ended, seconds, tokens, questions",
        listens=(TaskUpdated, SessionUsage,),
    )  # fmt: skip
    menu = menu

    async def init(self, ctx: ModuleContext) -> None:
        self._ctx = ctx
        handed = ctx.handover if isinstance(ctx.handover, dict) else {}
        ledger = handed.get("ledger")
        self._ledger = ledger if isinstance(ledger, UsageLedger) else UsageLedger()
        self._open: dict[str, dict[str, Any]] = dict(handed.get("open") or {})  # task id -> its record
        self._recent: list[dict[str, Any]] = list(handed.get("recent") or ())
        self._sink = ctx.logs.sink(TASKS_FILE)
        ctx.subscribe(SessionUsage, self._on_usage)
        ctx.subscribe(TaskUpdated, self._on_task)

    def export_state(self) -> dict[str, Any]:
        """For a reload: the tasks in flight and the recent lines (plain data) and the usage
        ledger (an `assistant.infra` part, never reloaded)."""
        return {"ledger": self._ledger, "open": self._open, "recent": self._recent}

    async def _on_usage(self, event: SessionUsage) -> None:
        self._ledger.add(event)

    async def _on_task(self, event: TaskUpdated) -> None:
        tokens = records.agent_tokens(self._ledger, event.agent_id)
        record = self._open.get(event.task_id)
        if record is None:
            record = self._open[event.task_id] = records.opened(event, tokens)
        records.apply(record, event, tokens)
        if event.state.is_final:
            del self._open[event.task_id]
            self._write(records.line(record, event))

    def _write(self, line: dict[str, Any]) -> None:
        self._recent = [*self._recent, line][-KEEP_RECENT:]
        try:
            write_line(self._sink, json.dumps(line, ensure_ascii=False))
        except OSError as exc:
            self._ctx.log.warning("Couldn't write task %s's line to %s: %s", line["task_id"], TASKS_FILE, exc)

    @menu.item("task_records.recent", "How the last tasks went: the newest finished tasks of this launch, one row "
               "each (how it ended, seconds, tokens, questions, cards, milestones), newest last",
               {"count": {"type": "integer", "description": "How many rows (default 10)"}})  # fmt: skip
    async def recent(self, count: int = DEFAULT_RECENT) -> Result:
        if count < 1:
            return Result.invalid_arguments("count must be 1 or more")
        return Result.ok(self._recent[-count:])
