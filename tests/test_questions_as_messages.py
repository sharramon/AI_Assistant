"""Questions as messages: an agent that asks (`NEED:`) ends its task and is free; the question stays on
the finished task for the Talker's read-out. Nothing is routed by task id after that: an answer is a
new task (questions-just-context)."""

import json

from assistant.contracts import (
    GetTaskStatus,
    ListAgents,
    ReportKind,
    SendToTask,
    StartTask,
    TaskState,
)
from assistant.modules.cv.job_start import job_notes
from assistant.testkit import next_matching, report, start_hub


def _module(app, module_id):
    return app._lifecycle._active[module_id][0]


async def test_a_need_ends_its_task_and_the_agent_is_free(tmp_path):
    app, updates = await start_hub(tmp_path)
    try:
        asked = (await app.router.send(StartTask(text="ASKME then write"))).value
        need = await next_matching(updates, report(ReportKind.NEED))
        assert need.task_id == asked and need.state is TaskState.DONE
        agents = (await app.router.send(ListAgents())).value
        assert not agents[0].active
        assert _module(app, "agent_hub").busy() is None
        status = (await app.router.send(GetTaskStatus(task_id=asked))).value[0]
        assert status.state is TaskState.DONE and status.question == "Which style?"  # kept for the read-out

        other = await app.router.send(StartTask(text="write a poem"))
        assert other.is_ok and other.value != asked
        done = await next_matching(updates, report(ReportKind.DONE))
        assert done.task_id == other.value
    finally:
        await app.stop()


async def test_an_answer_is_not_routed_by_the_ended_tasks_id(tmp_path):
    app, updates = await start_hub(tmp_path)
    try:
        asked = (await app.router.send(StartTask(text="ASKME then write"))).value
        await next_matching(updates, report(ReportKind.NEED))
        late = await app.router.send(SendToTask(task_id=asked, text="modern"))
        assert not late.is_ok  # the task is done: the answer must start a new task instead
    finally:
        await app.stop()

def test_job_notes_read_the_jobs_record_and_its_handoff_note(tmp_path):
    folder = tmp_path / "2026-11-10_Acme_Engineer"
    folder.mkdir()
    (folder / "job_start.json").write_text(json.dumps({
        "request": {"company": "Acme", "role": "Engineer"},
        "job": {"base_cv_copy": str(folder / "cv.json"), "jd_file": str(folder / "jd.txt")},
        "replied": {"to": "job_search_agent", "how": "message 1234", "submitted_at": "t1"},
    }), encoding="utf-8")  # fmt: skip
    (folder / "cv_handoff.md").write_text("where I was", encoding="utf-8")
    notes = job_notes(str(folder))
    assert "Acme (Engineer)" in notes and str(folder) in notes
    assert "job_search_agent (message 1234)" in notes
    assert f"Read your handoff note first: {folder / 'cv_handoff.md'}" in notes
    assert job_notes("docs/next-steps/x.md") == ""
    assert job_notes("") == ""

