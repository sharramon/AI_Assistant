# Measuring the agents

How to tell whether a change to a prompt made the agents better or worse, with numbers. Three sources: a line per finished task, a set of cases to replay, and the core's counters and trace for what happens between modules. Back to [Agents](README.md).

## A line per task

The [`task_records`](../../src/assistant/modules/task_records/docs/README.md) module (on at launch) appends one JSON line to `tasks.jsonl` in the launch's log folder when a task ends: `task_id`, `agent_id`, `parent_task_id`, `ended` (done, failed or cancelled), `started`, `finished`, `seconds`, `tokens`, `questions`, `cards`, `milestones`, and `handoffs` (null for now). `tokens` is what the agent used while it held the task, its sub-agents included; [its architecture page](../../src/assistant/modules/task_records/docs/architecture.md) says what is left out. An agent can ask how the last tasks went with `task_records.recent`.

For a table over one launch or all of them:

    .\.venv\Scripts\python scripts\task_report.py            # every launch under logs/
    .\.venv\Scripts\python scripts\task_report.py logs\<launch>

It prints, for all tasks and per agent: tasks, the share that ended done, median seconds, median tokens, and questions per task. A path to one `tasks.jsonl` file works too.

## Replaying a set of cases

`evals/` holds cases. Each is a folder with `task.md` (the task's text), an optional `workspace/` (its starting files) and `check.toml`:

| Key | Meaning |
|-----|---------|
| `files` | Files that must exist afterwards |
| `result_contains` | Text the agent's final reply must contain |
| `[[file_contains]]` with `file`, `text` | Text a file must contain |
| `run` | A command that must exit 0 in the working folder (`python` means the app's Python) |
| `max_questions` | A ceiling on questions asked (default 0) |
| `max_tokens` | A ceiling on tokens |

`scripts/replay_tasks.py` copies each case's workspace to a temp folder and starts a fresh helper session there, built from the app's own parts with the helper kind's shipped config and today's prompt, plus a shell that may run the app's Python. It waits for the end, applies the checks, and prints pass or fail with seconds, tokens and questions. It exits non-zero if a case fails.

    .\.venv\Scripts\python scripts\replay_tasks.py                  # every case
    .\.venv\Scripts\python scripts\replay_tasks.py --case fix-bug --keep

There is no app around the session: no Hub, no module door, nobody to answer. A question ends the case, and a tool outside its rules is denied and counted. It runs the real `claude` and spends tokens, so it is run by hand, before and after a prompt change, and never in the test suite (the tests point `--program` at the fake). `--keep` keeps each run's folder, with its files and transcript. `--timeout` sets the seconds one case may take (900 by default).

The three starter cases need no network: write a function with its test (`slugify`), fix a planted bug a failing test shows (`fix-bug`), and summarise a short text under required headings (`summarise`). Add real tasks of your own as cases, picked from `tasks.jsonl`.

## Between modules: counters and the trace

The core counts, always: commands by result status, events published and dropped (a subscriber's queue was full), event handler timeouts and errors, and permission cards shown, allowed, denied and timed out. `modules.stats` on the core's menu returns them, and `generated/stats.json` holds them (written when a module's state changes and at shutdown).

To follow one call, set `[core] trace = true` and restart: the core then writes one line per command delivered and event published to `trace.jsonl` in the launch's log folder, with types, senders and ids only, never arguments or texts. Filter by `correlation_id` ([communication](../architecture/communication.md)).
