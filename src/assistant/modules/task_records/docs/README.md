# task_records: one line per finished task

## Purpose

Keeps a record of how the agents' tasks went, so a change to a prompt can be judged by numbers and not by feeling. When a task ends (done, failed or cancelled) it appends one JSON line to `tasks.jsonl` in the launch's log folder: the task, its agent and parent task, how it ended, how long it took, the tokens its agent used on it, and how many questions, permission cards and milestones it had. A task still open has no line. It listens to [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated) and [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage) and nothing depends on it: turned off, only the lines are lost. On at launch.

`scripts/task_report.py` prints a small table from one launch's file or from every launch under `logs/`: tasks, the share that ended done, median seconds, median tokens and questions per task, for all agents and for each one.

## Wrapper

| Field | Value |
|-------|-------|
| id | `task_records` |
| provides | nothing |
| requires / optional | none |
| permissions | none |
| needs | none ([`Manifest.needs`](../../../../../docs/api/modules.md#manifest), from its `module.toml`): it needs no other module by id. With no Agent Hub running there are no tasks, and it writes nothing |
| packages | none |

## Config

None: its `module.toml` holds only `needs = []` and `packages = []`. The file's place is the core's: the launch's log folder, through [`ctx.logs`](../../../../../docs/api/modules.md#modulecontextlogs).

## Code and tests

- `src/assistant/modules/task_records/module.py` (the module: the two listeners, the menu, the reload handover), `records.py` (a task's record and its line, plain functions), `module.toml`
- In this folder's `tests/` (on the [test kit](../../../../../docs/api/testkit.md)): `test_task_records.py` (a line at a task's end with its counts and tokens, nothing for an open task, the reload, the menu, and one run with the Agent Hub and the Main Assistant on the fake `claude`)
- Centrally: `tests/test_task_report.py` (the report script on a sample file)
- `docs/`: this overview, [Architecture](architecture.md), [Tools](tools.md) (generated from its menu), and `docs.toml` (its docs tab and group)
