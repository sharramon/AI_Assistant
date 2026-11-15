"""The Hub's state survives an app restart (`ctx.store`): the focus, the waiting messages and the
task records are saved after every change; a start brings them back and ends each task that was
open as failed, published like any task end; a reload still uses the handover."""

import asyncio
import json
import logging

from assistant.contracts import (
    AgentActivity,
    DeliverMessage,
    GetTaskStatus,
    ReloadModule,
    ReportKind,
    ReportTask,
    SetFocus,
    StartTask,
    TaskState,
    TaskUpdated,
)
from assistant.core import App
from assistant.core.store import StateStore
from assistant.modules.agent_hub import AgentHubModule
from assistant.modules.agent_hub.tasks import APP_STOPPED, TaskBoard
from assistant.testkit import agent_module, make_config, status, wait_until

from .test_delivery import Agent


def build(folder, *agent_ids: str):
    """An App (not started) with the Hub and one fake agent per id, saving its state in `folder`;
    the agents by id; and the list its `TaskUpdated` events land in."""
    classes, agents = [AgentHubModule], {}
    for agent_id in agent_ids:
        cls, agents[agent_id] = agent_module(agent_id, ())
        classes.append(cls)
    app = App(classes, make_config("agent_hub", *agent_ids, state_dir=str(folder)))
    updates: list[TaskUpdated] = []

    async def keep(event: TaskUpdated) -> None:
        updates.append(event)

    app.bus.subscribe(TaskUpdated, keep)
    return app, agents, updates


def saved(folder) -> dict:
    return json.loads((folder / "agent_hub.json").read_text(encoding="utf-8"))["state"]


def hub(app: App):
    return app._lifecycle._active["agent_hub"][0]


def assigned(agent) -> list[str]:
    return [call[2] for call in agent.calls if call[0] == "assign"]


async def test_the_state_is_saved_on_every_change_and_a_start_brings_it_back(tmp_path):
    app, _, _ = build(tmp_path, "job")
    await app.start()
    try:
        task = (await app.router.send(StartTask(text="apply to Acme", agent_id="job"))).value
        assert [(t["id"], t["state"], t["text"]) for t in saved(tmp_path)["tasks"]] == [(task, "active", "apply to Acme")]
        assert (await app.router.send(ReportTask(task_id=task, kind=ReportKind.DONE, text="applied"))).is_ok
        record = saved(tmp_path)["tasks"][0]
        assert (record["state"], record["result"], record["held"]) == ("done", "applied", True)  # out of focus
        assert (await app.router.send(SetFocus(agent_id="job"))).is_ok
        state = saved(tmp_path)
        assert state["focus"] == "job" and state["tasks"][0]["held"] is False and state["waiting"] == []
    finally:
        await app.stop()

    again, _, updates = build(tmp_path, "job")
    await again.start()
    try:
        info = await status(again, task)
        assert info.state is TaskState.DONE and info.result == "applied" and info.agent_id == "job"
        assert [t.id for t in (await again.router.send(GetTaskStatus())).value] == [task]  # "what ran earlier?"
        assert hub(again).export_state()["focus"] == "job"
        await asyncio.sleep(0.05)
        assert not updates  # nothing was open, so nothing ended
    finally:
        await again.stop()


async def test_a_task_that_was_open_ends_as_failed_and_is_published_and_its_parent_is_told(tmp_path):
    app, _, _ = build(tmp_path, "job", "tailor")
    await app.start()
    try:
        parent = (await app.router.send(StartTask(text="apply to Acme", agent_id="job"))).value
        child = (await app.router.send(StartTask(text="tailor the CV", agent_id="tailor", parent_task_id=parent))).value
        assert (await app.router.send(ReportTask(task_id=child, kind=ReportKind.NEED, text="Which style?"))).is_ok
    finally:
        await app.stop()  # both still open: one in a turn, one holding a question
    assert {t["id"]: t["state"] for t in saved(tmp_path)["tasks"]} == {parent: "active", child: "idle"}

    again, agents, updates = build(tmp_path, "job", "tailor")
    await again.start()
    try:
        await wait_until(lambda: len(updates) >= 2 and assigned(agents["job"]))
        ends = {e.task_id: e for e in updates if e.state is TaskState.FAILED}
        assert set(ends) == {parent, child}
        assert all(e.kind is ReportKind.FAILED and e.text.startswith(APP_STOPPED) for e in ends.values())
        assert ends[parent].text == APP_STOPPED and ends[parent].agent_id == "job"
        assert ends[child].text == f"{APP_STOPPED}; it was waiting on: Which style?"  # its open question
        assert ends[child].parent_task_id == parent and ends[child].question_kind is ends[parent].question_kind
        for task_id in (parent, child):
            info = await status(again, task_id)
            assert info.state is TaskState.FAILED and info.result.startswith(APP_STOPPED) and info.question is None
        # The parent's agent hears the child's end as a message (a new task: its own task ended too).
        assert assigned(agents["job"]) == [f"[Message from agent_hub] Your child task {child} on tailor ended failed: "
                                           f"{APP_STOPPED}; it was waiting on: Which style?"]  # fmt: skip
        assert not assigned(agents["tailor"])
        states = {t["id"]: t["state"] for t in saved(tmp_path)["tasks"]}
        assert states[parent] == states[child] == "failed"  # saved: the next start ends nothing twice
    finally:
        await again.stop()


async def test_a_waiting_message_is_delivered_after_a_restart(tmp_path):
    app, _, _ = build(tmp_path)  # no agent "job" is running
    await app.start()
    try:
        sent = await app.router.send(DeliverMessage(agent_id="job", text="the CV is ready", sender="cv"))
        assert sent.value == "pending"
        assert saved(tmp_path)["waiting"] == [
            {"agent_id": "job", "text": "[Message from cv] the CV is ready", "sender": "cv", "task_id": ""}]
    finally:
        await app.stop()

    again, agents, _ = build(tmp_path, "job")
    await again.start()
    try:
        await wait_until(lambda: assigned(agents["job"]))
        assert assigned(agents["job"]) == ["[Message from cv] the CV is ready"]
        assert saved(tmp_path)["waiting"] == [] and len(saved(tmp_path)["tasks"]) == 1
    finally:
        await again.stop()


async def test_a_reload_still_uses_the_handover_and_ends_nothing(tmp_path):
    app, _, updates = build(tmp_path, "job")
    await app.start()
    try:
        task = (await app.router.send(StartTask(text="apply to Acme", agent_id="job"))).value
        assert (await app.router.send(ReportTask(task_id=task, kind=ReportKind.NEED, text="Which style?"))).is_ok
        assert (await app.router.send(SetFocus(agent_id="job"))).is_ok
        (tmp_path / "agent_hub.json").unlink()  # a reload never reads the file
        assert (await app.router.send(ReloadModule(module_id="agent_hub"))).is_ok
        await asyncio.sleep(0.05)
        info = await status(app, task)
        assert info.state is TaskState.IDLE and info.question == "Which style?"  # still open, from the handover
        assert hub(app).export_state()["focus"] == "job"
        assert not [e for e in updates if e.state.is_final]
        assert not (tmp_path / "agent_hub.json").exists()  # and nothing changed, so nothing was saved
    finally:
        await app.stop()


async def test_a_saved_state_the_hub_cant_take_back_starts_it_empty(tmp_path, caplog):
    StateStore(tmp_path).save("agent_hub", {"focus": "job", "tasks": [{"not": "a record"}], "waiting": [{"x": 1}]})
    app, _, updates = build(tmp_path, "job")
    with caplog.at_level(logging.ERROR):
        await app.start()
    try:
        assert "Couldn't take back the Hub's saved state" in caplog.text
        assert (await app.router.send(GetTaskStatus())).value == []
        assert (await app.router.send(StartTask(text="apply to Acme", agent_id="job"))).is_ok  # it works
        assert not [e for e in updates if e.state.is_final]
    finally:
        await app.stop()


async def test_an_activity_line_saves_nothing_and_a_failed_save_never_breaks_the_board():
    running = {"job": Agent()}
    saves: list[int] = []
    board = TaskBoard(publish=lambda event: None, log=logging.getLogger("test"), agents=lambda: list(running.values()),
                      agent=running.get, focused=lambda: "", feed=lambda line: None,
                      coordinator="main_assistant", max_extra=3, changed=lambda: saves.append(1))  # fmt: skip
    task = (await board.start(StartTask(text="apply to Acme", agent_id="job"))).value
    assert len(saves) == 1
    await board.on_activity(AgentActivity(agent_id="job", task_id=task, text="reading the posting"))
    assert len(saves) == 1 and list(board.get(task).activity) == ["reading the posting"]
    await board.report(ReportTask(task_id=task, kind=ReportKind.PROGRESS, text="half way"))
    assert len(saves) == 2
    exported = board.export_records()
    assert exported[0]["state"] == "active" and "activity" not in exported[0]  # a view, not state

    again = TaskBoard(publish=lambda event: None, log=logging.getLogger("test"), agents=lambda: [],
                      agent=lambda agent_id: None, focused=lambda: "", feed=lambda line: None,
                      coordinator="main_assistant", max_extra=3)  # fmt: skip
    again.restore(json.loads(json.dumps(exported)))  # plain JSON all the way
    assert again.get(task).state is TaskState.ACTIVE and list(again.get(task).recent) == ["progress: half way"]
    assert again.end_stopped() == [task] and again.end_stopped() == []
    assert again.get(task).state is TaskState.FAILED and again.get(task).result == APP_STOPPED


async def test_a_store_that_fails_is_logged_and_the_hub_goes_on(tmp_path, caplog):
    app, _, _ = build(tmp_path, "job")
    await app.start()
    try:
        def broken(state):
            raise RuntimeError("the disk is gone")

        hub(app)._ctx.store.save = broken
        with caplog.at_level(logging.ERROR):
            started = await app.router.send(StartTask(text="apply to Acme", agent_id="job"))
        assert started.is_ok and "Couldn't save the Hub's state" in caplog.text
    finally:
        await app.stop()
