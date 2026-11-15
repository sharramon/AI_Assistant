"""scripts/task_report.py: the table over one tasks.jsonl, or every one under a folder."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def script():
    spec = importlib.util.spec_from_file_location("task_report", ROOT / "scripts" / "task_report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def task(agent: str, ended: str, seconds: float, tokens: int, questions: int = 0) -> dict:
    return {"task_id": "t", "agent_id": agent, "parent_task_id": None, "ended": ended, "seconds": seconds,
            "tokens": tokens, "handoffs": None, "questions": questions, "cards": 0, "milestones": 0}  # fmt: skip


def write(file: Path, rows: list[dict], junk: str = "") -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(row) + "\n" for row in rows) + junk, encoding="utf-8")


def test_the_table_over_a_sample_file(tmp_path, capsys):
    report = script()
    one = tmp_path / "logs" / "launch-1" / "tasks.jsonl"
    write(one, [task("main_assistant", "done", 10.0, 1000), task("main_assistant", "failed", 30.0, 3000, questions=2),
                task("helper", "done", 4.0, 500, questions=1)], junk="not json\n[1, 2]\n")  # fmt: skip
    write(tmp_path / "logs" / "launch-2" / "tasks.jsonl", [task("helper", "cancelled", 6.0, 700)])

    rows = report.summarise(report.load(report.find(one)))  # one launch's file; the two bad lines are skipped
    assert [r["agent"] for r in rows] == ["(all)", "helper", "main_assistant"]
    everything, helper, main = rows
    assert (everything["tasks"], everything["seconds"], everything["tokens"]) == (3, 10.0, 1000)
    assert round(everything["done"], 2) == 0.67 and everything["questions"] == 1.0
    assert (main["tasks"], main["done"], main["seconds"], main["tokens"], main["questions"]) == (2, 0.5, 20.0, 2000, 1.0)
    assert (helper["tasks"], helper["done"]) == (1, 1.0)

    assert report.main([str(tmp_path / "logs")]) == 0  # every launch under the folder
    out = capsys.readouterr().out
    assert "4 tasks in 2 files" in out and "median tokens" in out and "questions/task" in out
    helper_line = next(line for line in out.splitlines() if line.startswith("helper"))
    assert helper_line.split() == ["helper", "2", "50%", "5.0", "600", "0.50"]


def test_no_tasks_says_so(tmp_path, capsys):
    report = script()
    assert report.summarise([]) == []
    assert report.main([str(tmp_path)]) == 0
    assert "No finished tasks" in capsys.readouterr().out
