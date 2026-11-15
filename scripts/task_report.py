"""A small table of how the agents' tasks went, from the `tasks.jsonl` files the task_records
module writes (one JSON line per finished task, in each launch's log folder).

    python scripts/task_report.py                      every launch under logs/
    python scripts/task_report.py logs/<launch>        one launch's folder
    python scripts/task_report.py path/to/tasks.jsonl  one file

One row for all tasks and one per agent: how many tasks, the share that ended done, the median
seconds and tokens, and the questions asked per task. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TASKS_FILE = "tasks.jsonl"
ALL = "(all)"
COLUMNS = ("agent", "tasks", "done", "median s", "median tokens", "questions/task")


def find(path: Path) -> list[Path]:
    """The task files at `path`: the file itself, or every `tasks.jsonl` under the folder."""
    return [path] if path.is_file() else sorted(path.rglob(TASKS_FILE))


def load(files: list[Path]) -> list[dict[str, Any]]:
    """Every task line in `files`; a line that isn't a JSON object is skipped."""
    rows = []
    for file in files:
        for text in file.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def summary(agent: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """One table row: `rows`' count, share ended done, median seconds and tokens, questions per task."""
    def numbers(key: str) -> list[float]:
        return [row[key] for row in rows if isinstance(row.get(key), (int, float))]

    def median(key: str) -> float | None:
        found = numbers(key)
        return statistics.median(found) if found else None

    return {"agent": agent, "tasks": len(rows), "done": sum(row.get("ended") == "done" for row in rows) / len(rows),
            "seconds": median("seconds"), "tokens": median("tokens"), "questions": sum(numbers("questions")) / len(rows)}  # fmt: skip


def summarise(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The table: all tasks first, then each agent by name. [] for no tasks."""
    if not rows:
        return []
    agents = sorted({str(row.get("agent_id", "")) for row in rows})
    return [summary(ALL, rows)] + [summary(a, [r for r in rows if str(r.get("agent_id", "")) == a]) for a in agents]


def table(rows: list[dict[str, Any]]) -> str:
    """`summarise`'s rows as aligned text."""
    def number(value: float | None, digits: int = 0) -> str:
        return "-" if value is None else f"{value:,.{digits}f}"

    cells = [COLUMNS] + [(r["agent"], str(r["tasks"]), f"{r['done']:.0%}", number(r["seconds"], 1), number(r["tokens"]),
                          number(r["questions"], 2)) for r in rows]  # fmt: skip
    widths = [max(len(row[i]) for row in cells) for i in range(len(COLUMNS))]
    return "\n".join("  ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i]) for i, cell in enumerate(row))
                     for row in cells)  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="How the agents' tasks went, from tasks.jsonl")
    parser.add_argument("path", nargs="?", default=str(ROOT / "logs"),
                        help="a tasks.jsonl, a launch's log folder, or a folder of them (default: logs/)")
    args = parser.parse_args(argv)
    files = find(Path(args.path))
    rows = load(files)
    if not rows:
        print(f"No finished tasks found in {args.path}")
        return 0
    print(f"{len(rows)} tasks in {len(files)} file{'s' if len(files) != 1 else ''}\n")
    print(table(summarise(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
