# A record per task, a trace per launch, and a replay set

> **Status: built (waiting on you) (2026-11-14):** tests pass; an app restart and the hand checks are left. The first real replay run is done (measured 2026-11-14, on the real `claude`): 3 of 3 cases passed, fix-bug in 10.0 s with 52,642 tokens, slugify in 14.2 s with 40,223, summarise in 6.4 s with 39,111, no questions asked. The cases' token ceilings (600k, 600k, 300k) can come down to about 100k.

Cycle 5 of six ([the order](closing-open-work.md#the-six-cycles)). Approved 2026-11-14 ("All four; I run the replay once").

**Asked:** "Nothing evaluates agent quality, and there is no observability beyond logs." Fixes suggested and accepted: a regression set of 10 to 20 real tasks replayed on every prompt change; one line per task (outcome, tokens, turns, handoffs, questions asked); a per-task trace keyed by the existing correlation id; counters for dropped events, timeouts and cards.

**Why:** today the only way to know whether a prompt change made the agents better or worse is to use the app and have a feeling about it. And when something goes wrong between modules, the only evidence is the text log.

## What the code has today (checked 2026-11-14)

- `TaskUpdated` (a shared event) carries every task's state changes: task id, agent, parent, state, report kind, question kind.
- `SessionUsage` (a shared event) carries running token totals per agent and sub-agent; the `usage` module keeps a ledger of them.
- Every command has an id, a correlation id and a stamped sender (`sent_by`); the router turns every outcome into a `Result` with one of six statuses.
- The bus logs a warning when a subscriber's queue is full and an event is dropped; nothing counts it.
- Each launch has one log folder; a module writes its own file there through `ctx.logs.sink(name)`.
- Tests that run the real `claude` are marked `claude` and stay out of CI.

## Approach

**1. One line per task: `tasks.jsonl`, written by a new add-on, `task_records`.** It listens to `TaskUpdated` and `SessionUsage` and, when a task ends, appends one JSON line to the launch's log folder: task id, agent, parent, how it ended, seconds from start to end, the agent's tokens used during it, and counts of handoffs, questions asked, permission cards and milestones. No core change: it is a listener, and turning it off loses nothing else. A small script, `scripts/task_report.py`, prints a table over one launch or all of them (tasks, success rate, median tokens, questions per task).

**2. A trace per launch: `trace.jsonl`, written by the core** when `[core] trace = true` (off by default). One line per command the router delivers: time, type, `sent_by`, correlation id, status, milliseconds; and one per event published: type, publisher, listeners reached, dropped. Arguments and texts are not written, only shapes, so the file holds nothing private. A line's correlation id ties a tool call to the commands and events it caused.

**3. Counters, always on.** The router and the bus count: commands by status (timed out, failed, not available), events dropped, handler timeouts; the permissions handler counts cards shown, allowed, denied and timed out. They are written to `generated/stats.json` with the other generated files, and `modules.stats` on the core's menu returns them.

**4. A replay set: `evals/`.** Each case is a folder with the task text, a small starting workspace, and a check (files that must exist, text the result must contain, a ceiling on questions asked and on tokens). `scripts/replay_tasks.py` runs each case on a fresh helper session through the real app parts, with the current prompts, and prints pass or fail per case and the same numbers as the task record. It is run by hand before and after a prompt change (it uses the real `claude`, so it is outside CI). This cycle builds the harness and three starter cases that need no outside service; the other cases should be real tasks of yours, picked from `tasks.jsonl` once it has a week of data.

```mermaid
flowchart LR
    Hub["Agent Hub"] -- "TaskUpdated" --> Bus(("bus"))
    Agents["agents"] -- "SessionUsage" --> Bus
    Bus --> TR["task_records (add-on)"] --> TJ[("logs/&lt;launch&gt;/tasks.jsonl")]
    Router["router · bus (core)"] -- "if core.trace" --> TC[("logs/&lt;launch&gt;/trace.jsonl")]
    Router -- "counters" --> ST[("generated/stats.json")]
    TJ --> Rep["scripts/task_report.py"]
    Ev[("evals/ cases")] --> Run["scripts/replay_tasks.py"] --> Rep
```

**Touches:** `src/assistant/modules/task_records/` (new add-on: module, `module.toml`, tests, docs), `core/router.py`, `core/bus.py`, `core/app.py`, `core/generated.py`, `core/directory.py` (`modules.stats`), `core/permissions/handler.py` (four counters), `config/default.toml`, `scripts/task_report.py`, `scripts/replay_tasks.py`, `evals/`, tests, and the docs: `core.md` (logging, generated files, the diagram), `communication.md`, `api/core.md`, `api/control.md`, the module library, `docs/agents/` (a page on measuring the agents). **Needs an app restart** for the core part; `task_records` alone loads with `modules.add`.

**Hand checks:**
- Run two tasks, one that ends done and one you cancel: `tasks.jsonl` has a line for each, with tokens and the right ending.
- Set `[core] trace = true`, run one tool call across two modules: the lines share a correlation id.
- Call `modules.stats`: it lists the counters; fill a subscriber's queue in a test launch and see "dropped" go up.
- Run `scripts/replay_tasks.py` once: three cases, pass or fail each, with numbers.

## Open questions

1. **Is `task_records` an add-on, on by default?** Recommended: yes to both. It is a listener nobody depends on, which is what an add-on is.
2. **The trace off by default, shapes only?** Recommended: yes. Turn it on when chasing a problem.
3. **Build the replay harness now, with three starter cases?** Recommended: yes. Running it costs your subscription's tokens each time (three small tasks); I'd run it once to prove it works, on your yes.

## As built

All four parts are in. Where the build differs from the plan above:

- **`task_records` is in the core group, not an add-on.** A boundary test (`tests/test_boundaries.py`) refuses an add-on on the shipped on-list, and you chose both "add-on" and "on by default". On by default won: its `docs/docs.toml` says `group = "core"`, like `usage`, and `config/modules.toml` lists it. To make it an add-on instead, change that one word and take it off the list (it is then off until you turn it on).
- **A line's fields:** `task_id`, `agent_id`, `parent_task_id`, `ended`, `started`, `finished`, `seconds`, `tokens`, `handoffs`, `questions`, `cards`, `milestones`.
- **`handoffs` is always null.** A handoff reaches `TaskUpdated` only as a progress report whose text says so, and the module reads typed fields only. Counting it needs a typed field or report kind (a contract change, left out of this cycle).
- **`tokens` is what the agent used while it held the task**, not the plain difference between the first and the last update: the stretches in which the task sat with a question, and its agent was free for other tasks, are left out. Its sub-agents and wrapped tools count; the Talker and child tasks on other agents don't. The module's architecture page says the rest.
- **The trace's lines:** a command has `t`, `kind`, `type`, `sent_by`, `id`, `correlation_id`, `status`, `ms`; an event has `t`, `kind`, `type`, `publisher`, `id`, `correlation_id`, `offered`, `dropped`. To know the publisher, `EventBus.publish` takes it as a second argument (a module's context passes its id; anything else is `core`).
- **The counters:** `commands.<status>` (six), `events.published`, `events.dropped`, `events.handler_timeouts`, `events.handler_errors`, `cards.shown`, `cards.allowed`, `cards.denied`, `cards.timed_out`. `stats.json` is written with the other generated files and once more at shutdown.
- **The replay** builds one `ProfileAgent` per case from the `helper` kind's shipped config and prompt, with no app around it (no Hub, no door). Two additions to the plan: the helper also gets a shell that may run the app's Python, so it can run a case's tests; and `check.toml` takes `run`, a command that must exit 0 afterwards (the two code cases run pytest with it). A question ends the case, since nobody is there to answer; a tool outside its rules is denied at once and counted.
- **The token ceilings in the three cases are guesses** (600,000 for the two code cases, 300,000 for the summary). Set them from the first real run.
- One shared helper was added, `write_line` in `infra/log.py` (one line to a launch log file); the trace and `task_records` use it.

Left for you: restart the app, the four hand checks above, and the first real run of `scripts/replay_tasks.py`. The permanent docs pages and the docs build are not done in this build.
