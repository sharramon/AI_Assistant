"""Typed question kinds: the kind of a report, and a task's question line."""

from __future__ import annotations

from assistant.contracts import RISKY_PREFIX, QuestionKind, ReportKind, TaskInfo, TaskState


def test_question_kind_of_a_report() -> None:
    assert QuestionKind.of(ReportKind.PERMISSION, "Bash rm x") is QuestionKind.PERMISSION
    assert QuestionKind.of(ReportKind.NEED, f"{RISKY_PREFIX} delete the logs") is QuestionKind.RISKY
    assert QuestionKind.of(ReportKind.NEED, "Which city?") is QuestionKind.NEED
    assert QuestionKind.of(ReportKind.PROGRESS, "Risky: no") is QuestionKind.NONE
    assert QuestionKind.of(None, "") is QuestionKind.NONE


def test_question_line_names_a_permission_request() -> None:
    waiting = dict(id="t", agent_id="a", text="x", state=TaskState.IDLE)
    assert TaskInfo(**waiting, question="Bash rm y", question_kind="permission").question_line == "Permission: Bash rm y"
    assert TaskInfo(**waiting, question="Which city?", question_kind="need").question_line == "Which city?"
    assert TaskInfo(**waiting).question_line == ""  # no question: no line
