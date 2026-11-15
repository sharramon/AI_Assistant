"""The task_records module: a finished task's line (its counts, its tokens, its times), nothing for
an open task, the reload handover, its menu, and one run with the Agent Hub and the Main Assistant
on the fake `claude`. Uses only the shared test kit."""

import json

from assistant.contracts import (
    CancelTask,
    InvokeTool,
    QuestionKind,
    ReloadModule,
    ReportKind,
    SessionUsage,
    StartTask,
    TaskState,
    TaskUpdated,
)
from assistant.core import App
from assistant.modules.task_records import TaskRecordsModule
from assistant.modules.task_records.records import agent_tokens
from assistant.testkit import FAKE, module_config, wait_until

SUB = "helper/general-purpose #a1"


def records_app(tmp_path, *more, **modules) -> App:
    enabled = [*(m.manifest.id for m in more), "task_records"]
    config = {"modules": {"enabled": enabled, **modules}, "core": {}, "logging": {"dir": str(tmp_path / "logs")}}
    return App([*more, TaskRecordsModule], config)


def module_of(app: App):
    return app._lifecycle._active["task_records"][0]


def lines(tmp_path) -> list[dict]:
    file = tmp_path / "logs" / "tasks.jsonl"
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.is_file() else []


async def used(app: App, agent_id: str, tokens: int, total: int | None = None, **extra) -> None:
    """Publish `agent_id`'s running total and wait until the module has it (`total`: the helper's
    total after it, when the usage is filed under the helper)."""
    app.bus.publish(SessionUsage(agent_id=agent_id, context_tokens=0, input_tokens=tokens, **extra))
    owner = extra.get("parent") or agent_id
    await wait_until(lambda: agent_tokens(module_of(app)._ledger, owner) == (tokens if total is None else total))


async def update(app: App, task_id: str, state: TaskState, kind: ReportKind | None = None,
                 question: QuestionKind = QuestionKind.NONE, parent: str | None = None) -> None:  # fmt: skip
    """Publish one `TaskUpdated` for the helper's task and wait until the module has taken it."""
    module = module_of(app)
    before = (len(module._recent), json.dumps(module._open.get(task_id), sort_keys=True))
    app.bus.publish(TaskUpdated(task_id=task_id, state=state, kind=kind, text="private words", agent_id="helper",
                                parent_task_id=parent, question_kind=question))  # fmt: skip
    await wait_until(lambda: (len(module._recent), json.dumps(module._open.get(task_id), sort_keys=True)) != before)


def test_its_module_toml_has_no_defaults_and_needs_nothing():
    assert module_config("task_records") == {"needs": [], "packages": []}
    assert TaskRecordsModule.manifest.needs == () and TaskRecordsModule.manifest.sends == ()


async def test_a_finished_task_gets_one_line_with_its_counts_and_tokens(tmp_path):
    app = records_app(tmp_path)
    await app.start()
    try:
        await used(app, "helper", 1000)  # before the task: not its tokens
        await update(app, "t1", TaskState.ACTIVE, parent="p0")  # started
        await update(app, "t1", TaskState.ACTIVE, ReportKind.MILESTONE)
        await update(app, "t1", TaskState.ACTIVE, ReportKind.PERMISSION, QuestionKind.PERMISSION)  # a card, in its turn
        await used(app, "helper", 1500)
        await update(app, "t1", TaskState.IDLE, ReportKind.NEED, QuestionKind.NEED)  # asked: its agent drops it
        await used(app, "helper", 5000)  # the agent's other work while the question waits
        await update(app, "t1", TaskState.ACTIVE)  # answered: the agent has it again
        assert lines(tmp_path) == []  # nothing for a task still open
        await used(app, "helper", 5600)
        await used(app, SUB, 300, total=5900, parent="helper", kind="subagent")  # its sub-agent: counted
        await used(app, "talker:helper", 50, total=5900, parent="helper")  # its tab's Talker: not its work
        await update(app, "t2", TaskState.ACTIVE)  # another task, never ended
        await update(app, "t1", TaskState.DONE, ReportKind.DONE)

        [line] = lines(tmp_path)
        assert line["task_id"] == "t1" and line["agent_id"] == "helper" and line["parent_task_id"] == "p0"
        assert line["ended"] == "done" and line["seconds"] >= 0 and line["started"] <= line["finished"]
        assert line["tokens"] == (1500 - 1000) + (5900 - 5000)
        assert (line["questions"], line["cards"], line["milestones"], line["handoffs"]) == (1, 1, 1, None)
        assert "private words" not in json.dumps(line)  # no report text is kept
        assert list(module_of(app)._open) == ["t2"]

        recent = await app.router.send(InvokeTool(name="task_records.recent", args={"count": 1}))
        assert recent.value == [line]
        assert (await app.router.send(InvokeTool(name="task_records.recent"))).value == [line]
        assert not (await app.router.send(InvokeTool(name="task_records.recent", args={"count": 0}))).is_ok
    finally:
        await app.stop()


async def test_a_reload_hands_over_the_tasks_in_flight(tmp_path):
    app = records_app(tmp_path)
    await app.start()
    try:
        await used(app, "helper", 100)
        await update(app, "t1", TaskState.ACTIVE)
        await update(app, "t1", TaskState.IDLE, ReportKind.NEED, QuestionKind.RISKY)
        await update(app, "t0", TaskState.ACTIVE)
        await update(app, "t0", TaskState.CANCELLED)
        old = module_of(app)
        assert (await app.router.send(ReloadModule(module_id="task_records", now=True))).is_ok
        new = module_of(app)
        assert new is not old and type(new) is not type(old)  # new code, the old copy's state
        assert new._open["t1"]["questions"] == 1 and [r["task_id"] for r in new._recent] == ["t0"]
        await update(app, "t1", TaskState.ACTIVE)
        await used(app, "helper", 400)  # the ledger came over too: 300 more on the same total
        await update(app, "t1", TaskState.FAILED, ReportKind.FAILED)
        assert [(r["task_id"], r["ended"], r["tokens"], r["questions"]) for r in lines(tmp_path)] == [
            ("t0", "cancelled", 0, 0), ("t1", "failed", 300, 1)]
    finally:
        await app.stop()


async def test_with_the_hub_a_done_and_a_cancelled_task_each_get_a_line(tmp_path):
    from assistant.modules.agent_hub import AgentHubModule
    from assistant.modules.main_assistant import MainAssistantModule

    app = records_app(tmp_path, AgentHubModule, MainAssistantModule,
                      main_assistant={"program": FAKE, "workspace": str(tmp_path / "work")})  # fmt: skip
    await app.start()
    try:
        done = (await app.router.send(StartTask(text="say hello"))).value
        await wait_until(lambda: len(lines(tmp_path)) == 1, 10)
        asked = (await app.router.send(StartTask(text="ASKME which one"))).value
        await wait_until(lambda: module_of(app)._open.get(asked, {}).get("questions") == 1, 10)
        assert (await app.router.send(CancelTask(task_id=asked))).is_ok
        await wait_until(lambda: len(lines(tmp_path)) == 2, 10)
        first, second = lines(tmp_path)
        assert (first["task_id"], first["ended"], first["agent_id"]) == (done, "done", "main_assistant")
        assert first["tokens"] > 0 and first["questions"] == 0 and first["parent_task_id"] is None
        assert (second["task_id"], second["ended"], second["questions"]) == (asked, "cancelled", 1)
    finally:
        await app.stop()
