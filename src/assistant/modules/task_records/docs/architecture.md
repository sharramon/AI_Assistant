# task_records: architecture

## Interface

| | |
|---|---|
| Tools | `task_records.recent(count?)`: the newest finished tasks of this launch, one row each (the same fields as a line), newest last; 10 unless `count` says otherwise |
| Handles | nothing |
| Calls | nothing |
| Publishes | nothing |
| Listens to | [`TaskUpdated`](../../../../../docs/api/agents.md#taskupdated) (every task's start, reports and end, from the Agent Hub); [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage) (every agent's running token totals) |
| Writes | `tasks.jsonl` in the launch's log folder, through `ctx.logs.sink("tasks.jsonl")`: one JSON line per finished task |

## A line

| Field | What it holds |
|-------|---------------|
| `task_id`, `agent_id`, `parent_task_id` | The task, the agent that had it, and the task that started it (null for none) |
| `ended` | `done`, `failed` or `cancelled`: the task's final state |
| `started`, `finished`, `seconds` | The times (UTC) of the first and the last update seen for the task, and the seconds between them. The time waiting on your answer is in it |
| `tokens` | What its agent used while it held the task (below) |
| `questions` | The questions it asked you (`need` reports; a `Risky:` stop and the "handed off too often" question are among them) |
| `cards` | The permission cards it opened (`permission` reports: a tool outside its rules, or an approval such as a helper launch) |
| `milestones` | Its `STATUS:` lines (`milestone` reports) |
| `handoffs` | Always null today: a handoff reaches `TaskUpdated` only as a progress report whose text says so, and this module reads typed fields only, never a text |

## What the token number is

`tokens` is the growth of the agent's running totals over the stretches in which it held the task: in a turn on it (a permission card holds it in the turn too) or stopped on it after a reply. It is the sum of every call's tokens, so cached context counts again on each call: a measure of work done, as in the `usage` module.

It includes:
- the agent's own calls,
- its sub-agents' calls and the wrapped tools reported under it (`SessionUsage` with `parent` set to the agent and `kind` `subagent` or `tool`).

It does not include:
- the time the task sat with a question it asked you, or ended waiting on a child task or a card: its agent dropped it then and may have worked on another task, whose line gets those tokens;
- child tasks on other agents: each has its own line, tied by `parent_task_id`;
- the Talker's tokens, also the Talker of the agent's own tab (it reports under the agent, with `kind` `claude`).

It is close, not exact. The two events come on two subscriptions, so the totals read at an update can be one call behind, and an event dropped on a full queue is not replayed. A total is never lost for good: the next `SessionUsage` carries it.

## Inner workings

```mermaid
classDiagram
    direction LR
    class TaskRecordsModule {
        <<module>>
        in module.py
        +recent(count) Result
        +export_state() open tasks, recent lines, ledger
        -_on_usage(SessionUsage)
        -_on_task(TaskUpdated)
        -_write(line)
        -_open: task id to its record
        -_recent: the newest lines
    }
    class records {
        <<functions>>
        in records.py
        +agent_tokens(ledger, agent_id) int
        +held(event) bool
        +opened(event, tokens) dict
        +apply(record, event, tokens)
        +line(record, event) dict
    }
    class UsageLedger {
        in assistant.infra, usage_ledger.py
        +add(usage)
        +mine(agent_id) dict
    }
    class write_line {
        <<function>>
        in assistant.infra, log.py
        appends one line to a log sink
    }
    TaskRecordsModule --> UsageLedger : one, kept across a reload
    TaskRecordsModule ..> records : every TaskUpdated
    records ..> UsageLedger : the agent's total
    TaskRecordsModule ..> write_line : a finished task's line
```

- **A record per open task.** The first `TaskUpdated` seen for a task opens its record (a plain dict): its ids, its start time, and the agent's token total at that moment. Every later update is applied to it, and a final state turns it into the line and closes it.
- **Counts come from the report's kind**, never from its text: `need` is a question, `permission` a card, `milestone` a milestone.
- **Tokens by stretch.** At each update the module reads the agent's total from its own `UsageLedger`. What was added since the last update counts if the agent held the task over that stretch (`held`: the task was active, or idle with no question open).
- **The ledger** is the same part the `usage` module uses, in a copy of its own: this module needs nothing from `usage` and works with it off.
- **A reload** hands the open records, the recent lines and the ledger to the new copy (`export_state`), so a task that started before the reload still gets its line. An update published while the module is being swapped is missed: a missed report makes a count one short, and a missed end leaves that task without a line.
- **A task first seen at its end** (the module was turned on mid-task, or the Hub ended the tasks left open by an app restart) gets a line with 0 seconds and 0 tokens.
- **The file** is the core's to place: `ctx.logs.sink` holds the lines in memory until the launch's log folder exists, so a launch without a chat leaves no file.

```mermaid
flowchart LR
    Hub["Agent Hub<br/>TaskUpdated"] --> Mod["TaskRecordsModule<br/>open records"]
    Agents["every agent<br/>SessionUsage"] --> Ledger["UsageLedger"]
    Ledger -- "the agent's total" --> Mod
    Mod -- "a final state" --> File[("logs/&lt;launch&gt;/tasks.jsonl")]
    File --> Report["scripts/task_report.py"]
    Ask["task_records.recent"] --> Mod
```

## Planned

`handoffs` is filled once a handoff is a typed field or report kind of `TaskUpdated`.
