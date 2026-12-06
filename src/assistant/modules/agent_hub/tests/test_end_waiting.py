"""A turn that ends while child tasks run, or on an open card, frees its agent; nothing is queued.

A turn end with child tasks still running marks the task `waited` and ends it done: a child's
end then reaches the agent as a message (a new task). A turn end on an open card leaves the task
idle on it and the agent drops it; the answer ends it, and the action's outcome comes back as a
new task. A question (NEED) ends its task."""

import asyncio
import logging

import pytest

from assistant.contracts import (
    TURN_WAIT,
    AnswerPermission,
    QuestionKind,
    ReportKind,
    ReportTask,
    Result,
    StartTask,
    Task,
    TaskState,
)
from assistant.infra import SessionTaskAgent
from assistant.modules.agent_hub.delivery import Delivery
from assistant.modules.agent_hub.tasks import TaskBoard
from assistant.testkit import StubContext, StubSession

COORDINATOR = "main_assistant"


class Rig:
    """A real TaskBoard and Delivery with `SessionTaskAgent`s on stub sessions."""

    def __init__(self) -> None:
        self.agents: dict[str, SessionTaskAgent] = {}
        self.sessions: dict[str, StubSession] = {}
        self.feed: list[str] = []
        self.ran: list[object] = []
        self.board = TaskBoard(publish=lambda event: None, log=logging.getLogger("test"),
                               agents=lambda: list(self.agents.values()), agent=self.agents.get,
                               focused=lambda: "", feed=self.feed.append, coordinator=COORDINATOR,
                               max_extra=3, tell_parent=lambda agent_id, text: self.delivery.tell(agent_id, text))  # fmt: skip
        self.delivery = Delivery(self.board, self.agents.get, logging.getLogger("test"))

    def add(self, agent_id: str) -> SessionTaskAgent:
        session, ctx = StubSession(), StubContext()

        async def send(command):
            if isinstance(command, ReportTask):
                return await self.board.report(command)
            self.ran.append(command)
            return Result.ok()

        ctx.send = send
        self.sessions[agent_id] = session
        self.agents[agent_id] = SessionTaskAgent(session, ctx, agent_id, f"the {agent_id}")
        return self.agents[agent_id]

    async def start(self, agent_id: str, parent: str | None = None, tell_parent: bool = True,
                    text: str = "") -> str:  # fmt: skip
        result = await self.board.start(StartTask(text=text or f"work for {agent_id}", agent_id=agent_id,
                                                  parent_task_id=parent, tell_parent=tell_parent))  # fmt: skip
        assert result.is_ok, result.error
        return result.value

    async def end_turn(self, agent_id: str, text: str = "Done for now.") -> None:
        session = self.sessions[agent_id]
        session.working = False
        session.on_event({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})
        session.on_event({"type": "result", "is_error": False, "result": text})
        await self.settle()

    async def settle(self) -> None:
        for _ in range(3):
            await asyncio.sleep(0.03)
            await self.delivery.drain()

    async def close(self) -> None:
        for agent in self.agents.values():
            await agent.close()


async def test_a_turn_end_with_nothing_to_wait_on_is_done():
    rig = Rig()
    agent = rig.add("worker")
    task = await rig.start("worker")
    await rig.end_turn("worker")
    record = rig.board.get(task)
    assert record.state is TaskState.DONE and not record.waited and not agent.has_task
    await rig.close()


async def test_a_child_started_without_tell_parent_does_not_count():
    rig = Rig()
    rig.add("parent")
    rig.add("helper")
    parent = await rig.start("parent")
    await rig.start("helper", parent=parent, tell_parent=False)
    await rig.end_turn("parent")
    assert not rig.board.get(parent).waited
    await rig.close()


@pytest.mark.parametrize("parent_agent", ["parent", COORDINATOR])
async def test_a_parent_whose_turn_ended_on_its_child_gets_the_childs_end_as_a_new_task(parent_agent):
    rig = Rig()
    agent = rig.add(parent_agent)
    rig.add("helper")
    parent = await rig.start(parent_agent)
    child = await rig.start("helper", parent=parent)
    await rig.end_turn(parent_agent, "Started a helper; waiting for it.")
    record = rig.board.get(parent)
    assert record.waited and record.state is TaskState.DONE and not agent.has_task  # free, nothing parked
    await rig.end_turn("helper", "The helper's result.")
    assert rig.board.get(child).state is TaskState.DONE
    new = rig.board.open_task_of(parent_agent)
    assert new is not None and new.id != parent
    text = rig.sessions[parent_agent].sent[-1]
    assert f"Your child task {child} on helper ended done" in text and "The helper's result." in text
    await rig.close()


async def test_a_child_end_goes_into_the_parents_running_task_not_a_second_one():
    rig = Rig()
    rig.add("parent")
    rig.add("helper")
    parent = await rig.start("parent")
    await rig.start("helper", parent=parent)
    await rig.end_turn("parent", "Waiting.")
    other = await rig.start("parent", text="other work")  # it took new work meanwhile
    await rig.end_turn("helper", "Result.")
    assert rig.board.open_task_of("parent").id == other  # the result went into it
    assert "Result." in rig.sessions["parent"].sent[-1]
    await rig.close()


async def test_a_card_open_at_the_turn_end_frees_the_agent_and_its_outcome_starts_a_new_task():
    rig = Rig()
    agent = rig.add("worker")  # Manual: an approval (a helper launch) asks on a card
    task = await rig.start("worker")

    async def launch():
        rig.ran.append("launched")
        return Result.ok()

    assert (await agent.request_approval("Launch the ghost helper", launch)).is_ok
    await rig.end_turn("worker", "Asked to launch a helper.")
    record = rig.board.get(task)
    assert record.card_dropped and record.question_kind is QuestionKind.PERMISSION
    assert not agent.has_task and not agent.info().active
    assert rig.board.open_task_of("worker") is None
    assert (await rig.board.answer(AnswerPermission(task_id=task, allow=True))).is_ok
    await rig.settle()
    assert rig.ran[-1] == "launched"
    record = rig.board.get(task)
    assert record.state is TaskState.DONE and record.result == "permission allowed" and not record.outcome_due
    new = rig.board.open_task_of("worker")  # the outcome came back as a new task
    assert new is not None and new.id != task and agent.info().active
    assert "[App] Launch the ghost helper" in rig.sessions["worker"].sent[-1]
    await rig.close()


async def test_a_need_ends_its_task_and_keeps_the_question():
    rig = Rig()
    agent = rig.add("worker")
    task = await rig.start("worker")
    await rig.end_turn("worker", "Which one?\nNEED: Pick A or B?")
    record = rig.board.get(task)
    assert record.state is TaskState.DONE and record.question == "Pick A or B?"
    assert record.question_kind is QuestionKind.NEED and not agent.has_task
    await rig.close()


async def test_an_agent_told_to_wait_drops_the_task_keeps_its_card_and_takes_new_work_in_the_live_session():
    session, ctx = StubSession(), StubContext()
    closes = []
    real_close = session.close

    async def close():
        closes.append(1)
        await real_close()

    async def send(command):
        if isinstance(command, ReportTask) and command.kind is ReportKind.TURN_END:
            return Result.ok(TURN_WAIT)
        return Result.ok()

    session.close, ctx.send = close, send
    agent = SessionTaskAgent(session, ctx, "worker", "a worker")
    assert (await agent.assign(Task(id="t1", text="build it"))).is_ok
    session.working = False
    assert (await agent.request_approval("Launch the ghost helper", lambda: asyncio.sleep(0, Result.ok()))).is_ok
    text = "Asked to launch a helper."
    session.on_event({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})
    session.on_event({"type": "result", "is_error": False, "result": text})
    await asyncio.sleep(0.05)
    assert not agent.has_task and not agent.info().active
    assert agent._gate.parked == "t1"  # its card stays open for it
    assert (await agent.assign(Task(id="t2", text="the outcome"))).is_ok
    assert "the outcome" in session.sent[-1]
    await agent.close()
