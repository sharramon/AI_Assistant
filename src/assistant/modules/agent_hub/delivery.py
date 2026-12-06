"""The Agent Hub's delivery: a message for an agent (`DeliverMessage`). Nothing is queued.

A running agent gets the message at once: straight into its running task if it has one (extra
context, even mid-turn), else as a new task. An agent that isn't running, or that refuses the
new task (busy, the cap, a folder clash), doesn't get it: the message is dropped and logged.
Nothing is parked, handed over on a reload or saved across a restart.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from assistant.contracts import DeliverMessage, ITaskAgent, Result, SendToTask, StartTask, Status

from .tasks import TaskBoard


def message_text(sender: str, text: str) -> str:
    """What the agent reads: `[Message from <sender>] <text>`."""
    return f"[Message from {sender or 'a module'}] {text}"


class Delivery:
    """Delivers `DeliverMessage`s through the task board: into the agent's running task, else a
    new task, else dropped. `agent(id)` finds a running agent. The lock keeps one agent's
    messages from racing each other into two new tasks."""

    def __init__(self, board: TaskBoard, agent: Callable[[str], ITaskAgent | None], log: logging.Logger) -> None:
        self._board, self._agent, self._log = board, agent, log
        self._lock = asyncio.Lock()
        self._sending: set[asyncio.Task] = set()  # `tell`s in flight (kept so they aren't collected)

    def tell(self, agent_id: str, text: str, sender: str = "agent_hub") -> None:
        """`deliver` from sync code (a finished child task for its parent's agent, or a card's
        outcome for its agent): sent in the background."""
        job = asyncio.get_running_loop().create_task(
            self.deliver(DeliverMessage(agent_id=agent_id, text=text, sender=sender)))  # fmt: skip
        self._sending.add(job)
        job.add_done_callback(self._sent)

    def _sent(self, job: asyncio.Task) -> None:
        self._sending.discard(job)
        if not job.cancelled() and (error := job.exception()) is not None:
            self._log.error("A Hub message failed: %s", error)
        elif not job.cancelled() and not job.result().is_ok:
            self._log.warning("A Hub message wasn't delivered: %s", job.result().error)

    async def drain(self) -> None:
        """Wait for every `tell` in flight (tests, and a Hub stop)."""
        while self._sending:
            await asyncio.gather(*list(self._sending), return_exceptions=True)

    async def deliver(self, command: DeliverMessage) -> Result:
        agent_id, text = command.agent_id, message_text(command.sender, command.text)
        async with self._lock:
            if self._agent(agent_id) is None:
                self._log.info("Dropped a message from %s for %s (not running)", command.sender, agent_id)
                return Result.not_available(f"{agent_id} isn't running; the message was dropped")
            record = self._board.open_task_of(agent_id)
            if record is not None:
                sent = await self._board.send(SendToTask(task_id=record.id, text=text))
                if sent.is_ok:
                    return Result.ok(f"message {record.id}")
                if sent.status is not Status.NOT_AVAILABLE:
                    return Result.failed(sent.error)
                # not available (it just ended, or the agent no longer held it): a new task below
            started = await self._board.start(StartTask(text=text, agent_id=agent_id))
            if started.is_ok:
                return Result.ok(f"task {started.value}")
            self._log.info("Dropped a message from %s for %s: %s", command.sender, agent_id, started.error)
            return started
