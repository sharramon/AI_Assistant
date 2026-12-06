"""A task's record while it is open, and the line written when it ends. Plain dicts and functions
only, so the open records cross a reload as they are (`TaskRecordsModule.export_state`).

Everything is read from typed fields of `TaskUpdated` (its state, report kind and question kind)
and from `SessionUsage` totals. No report text is read, so what a text alone says (a handoff)
isn't counted: `handoffs` is None in every line until the event carries it.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from assistant.contracts import QuestionKind, ReportKind, TaskState, TaskUpdated
from assistant.infra import UsageLedger

# The report kinds counted on a task, and the line's field for each.
COUNTED = {ReportKind.NEED: "questions", ReportKind.PERMISSION: "cards", ReportKind.MILESTONE: "milestones"}
# The rows under an agent in the ledger that are its own work. Not `claude`: that is another
# session filed under it (its tab's Talker).
OWN_WORK = ("subagent", "tool")


def agent_tokens(ledger: UsageLedger, agent_id: str) -> int:
    """Every token `agent_id` has used since the app started: its own calls, its sub-agents' and
    the tools reported under it."""
    row = ledger.mine(agent_id)
    return row["used_tokens"] + sum(c["total"]["used_tokens"] for c in row["children"] if c["kind"] in OWN_WORK)


def held(event: TaskUpdated) -> bool:
    """Whether the task's agent holds it after this update: in a turn (a permission card holds it
    there too), or stopped on it after a reply. A task left on its open card was dropped: its
    agent is free and may work on another task. A `need` ends the task (state done), so it is
    never held."""
    return event.state is TaskState.ACTIVE or (
        event.state is TaskState.IDLE and event.question_kind is QuestionKind.NONE)  # fmt: skip


def opened(event: TaskUpdated, tokens: int) -> dict[str, Any]:
    """The record of a task first seen with `event`; `tokens`: its agent's total at that moment."""
    return {"task_id": event.task_id, "agent_id": event.agent_id, "parent_task_id": event.parent_task_id,
            "started": event.timestamp.isoformat(), "tokens": 0, "mark": tokens, "held": False,
            **dict.fromkeys(COUNTED.values(), 0)}  # fmt: skip


def apply(record: dict[str, Any], event: TaskUpdated, tokens: int) -> None:
    """Take one update: what the agent used since the last one counts if it held the task
    then, and a question, a card or a milestone is counted by the report's kind."""
    if record["held"]:
        record["tokens"] += max(0, tokens - record["mark"])
    record["mark"], record["held"] = tokens, held(event)
    if (name := COUNTED.get(event.kind)) is not None:
        record[name] += 1


def line(record: dict[str, Any], event: TaskUpdated) -> dict[str, Any]:
    """The finished task's line: `event` is its last update (a final state)."""
    seconds = (event.timestamp - datetime.fromisoformat(record["started"])).total_seconds()
    return {"task_id": record["task_id"], "agent_id": record["agent_id"], "parent_task_id": record["parent_task_id"],
            "ended": event.state.value, "started": record["started"], "finished": event.timestamp.isoformat(),
            "seconds": round(seconds, 1), "tokens": record["tokens"], "handoffs": None,
            **{name: record[name] for name in COUNTED.values()}}  # fmt: skip
