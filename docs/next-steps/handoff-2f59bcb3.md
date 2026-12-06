# Handoff: building questions-just-context

> **Status: in progress (2026-12-08).** This hands off the build of [questions-just-context](questions-just-context.md), which the user approved, including both open decisions: a result that arrives for a waiting task starts a new task, and we build despite the hand-check cap. **No code or docs have been changed yet.** Session 1 read the code and settled the design below. The next session builds it.

## The task as given (Auto; don't reload or restart)

- Set questions-just-context.md's status to **approved**. Mark [talker-question-not-busy](talker-question-not-busy.md) and [no-hang-and-talker-replies](no-hang-and-talker-replies.md) **superseded** by it. Update the Pending table in `docs/next-steps/README.md`.
- Build mechanisms A to F as written. A question ends its task. There is **no queue anywhere**: no parked answers, and no saved copy across restarts. A message goes straight into the running task, or starts a new task with the conversation as context. Drop the `ANSWER` wrapper, the asked fallback in `open_task_of`, and the oldest-first `task_of`. Permission cards stay as they are.
- Rewrite the tests built on answer-by-task-id, then run the full suite and ruff, and report any failures plainly. Update the docs and rebuild them (docs-html skill). Run the architecture-check skill before the report.
- At the end, ask with a NEED before any reload or restart. A restart is needed because contracts and infra change.
- The report states who the change reaches: main assistant, job search, cv, helpers, and the Talker per tab. It also says what wasn't done or wasn't verified.

## Design, file by file

### `contracts/agents.py` (restart needed)
- `Task`: remove `question_key`. `ITaskAgent.assign` docstring: drop the question_key sentence.
- `TaskInfo`: remove `question_key`, and fix the docstring. A finished task may keep `question` (the NEED it ended with) for the Talker's read-out on focus.
- `QuestionKind`: remove `WAIT`.
- `ReportTask` (around lines 345-365): remove `key`. Keep `card_open`.
- `TaskState` and `ReportKind.TURN_END` comments: idle now means paused, or left on an open card. `TURN_WAIT` remains for the card case only.
- `contracts/__init__.py` keeps exporting `TURN_WAIT`.

### `agent_hub/tasks.py`
- `TaskRecord`:
  - Remove `question_key`.
  - Add `waited: bool` (its turn ended while child tasks ran, so their end starts a new task for its agent) and `outcome_due: bool` (a dropped card was answered, and the action's outcome arrives later).
  - Replace `asked` with `card_dropped`: `IDLE and question_kind is PERMISSION and holder is None`.
  - `paused` becomes `IDLE and not card_dropped`.
  - Update `export`/`restore`. `restore` must tolerate an old `"wait"` kind (map an unknown kind to NONE).
- Remove `ANSWER` and `_answer`.
- `open_task_of`: the newest open record its agent holds that isn't `card_dropped`, else None.
- `held_records`: open records that aren't `card_dropped`.
- `export_questions` becomes `export_cards`.
- `end_stopped`: finish each open record FAILED with `APP_STOPPED` and `hold=False` (no "waiting on" text, no ! and no parent message). Also clear `held` and `reply` on every record, so nothing carries over a restart.
- `send`: a `card_dropped` record returns `not_available` ("not running; send to the agent for a new task").
- `report`:
  - **NEED**: `record.ask(...)` then `_finish(DONE, ReportKind.NEED, text, hold=True)`. `_finish` keeps the question when kind is NEED, and its `held` is the unread !.
  - **PROGRESS** on a `card_dropped` record, or on a final record with `outcome_due`: clear the flag, finish the record if it's open, and `tell_parent(agent_id, text)` (a running task or a new task). Check this before `_open_task` rejects the final record.
- `answer` on a dropped card: once ok, `_finish(DONE, None, "permission allowed|denied")` with `outcome_due=True`. The text must start with "permission " because the Talker relies on it.
- `_settle`:
  - Card open: as today (IDLE, holder None, `TURN_WAIT`).
  - Child tasks running: set `record.waited = True` and return `TURN_DONE`, so the agent's own done report ends the task.
  - Otherwise: `TURN_DONE`.
- `_to_parent`: `waiting = parent.waited`. The coordinator that wasn't waiting gets its feed line only. Otherwise `tell_parent(parent.agent_id, text)` with **no task id**. Change the callable's signature to `(agent_id, text)`.
- In `CHILD_ENDED`, say "asked the user: …" when the child ended with a NEED.

### `agent_hub/delivery.py` (rewrite, no queue)
- Drop `Waiting` (keep `message_text`), `later`, `flush`, `export`, `waiting`, and the `changed` and saved state. Keep `tell` (signature `(agent_id, text, sender)`), `drain` and the lock.
- `deliver`:
  - Agent not running: `not_available`, dropped and logged.
  - Its `open_task_of` record exists: `board.send`. If that returns `not_available` (for example "just ended"), fall through.
  - Otherwise `board.start(StartTask(text, agent_id))`. If start is refused, return `not_available`, dropped and logged. Never park it.

### `agent_hub/module.py`
- No `waiting` in the export or the save. Handover is `{"focus", "cards": export_cards()}`, and the restore reads `tasks` or `cards`.
- `start()`: `end_stopped` only, no flush.
- `_report` becomes plain `tasks.report`. `_on_state` becomes `focus.check` only. Remove `_send` and use `tasks.send`.
- `Delivery(board, agent, log)`.
- `hub.send`:
  - Add a `context` input, used only when it starts a new task.
  - The Talker's branch with no task_id: `open_task_of(target)`, else `start(..., context=context)`.
  - Drop "delivered when its agent is free". Update the item text: "straight into its running task, else a new task".
- `hub.agents` text: "something unread (!)".

### `infra/session_agent.py` (restart needed)
- Remove `CONTEXT_AGAIN`, `NOTE_HINT`, `default_context`, `set_context`, `_question_key`, `_context_notes`, the `live` path and `_first_text`. A task's first text is now always `_task_text(NEW_TASK, task)`, in a fresh session when `fresh_sessions` is on. Check `assistant/infra/__init__.py` for exports, and cv's `job_start` imports `default_context`.
- Keep `_asked` only as `_asking`, the guard in `message()` while a NEED is on its way.
- `_ask_user(question)`: no `live` and no key.
- `_settle`/`_report`: no key.
- `_drop_waiting`: now only for a card. Its activity line: "ended on its open card; the outcome comes back as a new task". Don't set `_asked`.
- Update the class docstring paragraph on questions.

### Prompts
- `infra/agent_profile.py` `HELPER_BLOCK`, the questions bullet: "A NEED ends your task. The user may answer or move on; if they move on, the question is gone. Make it make sense on its own, and don't re-ask it unless a new task truly needs it. Your next task carries the conversation as context: if it answers your question, carry on from there. A message that arrives while you work is extra context to take in, not a restart."
- `main_assistant/module.py`:
  - Line 44: the NEED rule gets the same idea ("the answer, if any, comes as a new task with the conversation as context").
  - Line 72: interrupted messages are context, not a restart.
  - COORDINATOR_BLOCK line 89: drop "may wait", say "make each one make sense on its own".
  - Line 93: "which have something unread (!)".
  - Add: "questions about earlier work: read this launch's logs (logs/<launch>/*.jsonl, assistant.log)".
- `cv/worker.py`:
  - Lines 39-41: with no CV_REQUEST, find the job in the task's context or the `[App] Your latest cv job` block (its folder's job_start.json and drafts), and ask only if none is found.
  - The set-up and review NEEDs end the task, and the yes comes as a new task: pick the job up from its folder.
  - Line 102: "their answer comes as a new task".
- `talker/prompt.py`:
  - ASK: into the running task, else a new task with this conversation as context. PAUSE: running task only.
  - `_TAGS_RESTART`: nothing carries over a restart, and questions aren't asked again.
  - `_RESTART_NOTE`: drop the questions.
  - `_UPDATES` need line: "it ended {agent}'s task: ask it once; if the next message answers it, pass it on with ASK; if the user moves on, it's dropped: never bring it up again".
  - `_MAIN_AGENTS`: ! means unread.
  - `_RULES` last bullet: one-at-a-time only for a task truly running (add to it with ASK, wait, or cancel). With nothing running, WORK at once. Old work: answer from the chat, else WORK to read this launch's logs. Never re-ask.

### Talker code
- `module.task_of`: newest first, `reversed(self.open_tasks.items())`.
- `_on_focus`: a released final task with a `question` reads out as `[Task update: need]`.
- `session._tag_send` (ASK/PAUSE): `hub.send(text, agent_id=partner, pause, context=history)` with no task_id. `_tag_pass`: add context.
- `describe_tasks`: "Asked the user:" for a final task, "Open request:" for an open one.
- `describe_agents`: "has something unread (!)".
- `restart.py`:
  - `ask()`: try `hub.send` to `task_of(worker)`, and if that's None or not ok, `hub.start`. Drop `ASKED` and the QuestionKind import.
  - `app_state`: drop the question lines.
  - Fix the docstrings.

### cv
- `job_start.py`:
  - `question_key` becomes `job_folder`. Remove the `task.question_key` branch.
  - Keep `self._last` (the latest job folder). With no CV_REQUEST and a `_last`, append `"[App] Your latest cv job:\n" + job_notes(_last)` and map the task to that folder.
  - `job_notes`: "" instead of `default_context`.
- `module.py`: remove the `set_context` line (316) and the `job_notes` import. Line 478 uses `gate.job_folder`.

### Still to check
- Grep `task_records` for question counts (the note's "What breaks").
- Grep tests for `question_key`, `ANSWER`, `.asked`, `waiting(`, `export_questions`, `tell_parent` with a task id, `key=`, `QuestionKind.WAIT`, and `Answer to your question`.
- Tests to rewrite: `agent_hub/tests/test_end_waiting.py`, `test_saved_state.py`, `test_stale_task.py`, `test_delivery.py`, `test_child_result.py`, `test_end_report_race.py`, `cv/tests/test_job_start.py` (line 213), the talker restart tests, and `test_talker_prompt.py`.

### Docs to update afterwards
- `agent_hub/docs/architecture.md` (class chart, the restart section, delivery), `talker/docs/architecture.md`, `cv/docs/architecture.md` (`question_key` → `job_folder`), and `docs/architecture/agents.md`. Also check `docs/api/` for the contracts.
- Then `.\.venv\Scripts\python scripts\build_docs.py`.

## Session 2 findings (2026-12-08; still no code or docs changed)

Session 2 read every file above, then hit the context limit before its first edit. Start editing at once; these points settle the open details:

- **Status edits are still to do.** questions-just-context.md still says "proposed". The two superseded notes and the Pending table haven't been touched.
- **`_finish`** keeps `question`/`question_kind` when `kind is ReportKind.NEED` and clears them otherwise. `report` NEED becomes `record.ask(kind, text)`, then `_finish(record, DONE, ReportKind.NEED, text, hold=True)`. `held` then marks the unread !.
- **`_settle(record)`** (no key):
  - Compute the open child tasks with `tell_parent` and set `record.waited = bool(children)`.
  - Card open: IDLE, holder None, a recent line, `_updated(TURN_END, line)`, return `TURN_WAIT`.
  - Otherwise: return `TURN_DONE`.
- **PROGRESS for a dropped card or an outcome due.** Handle it in `report` *before* `_open_task`: `record = self._tasks.get(id)`. If `record.card_dropped` or (`record.state.is_final` and `record.outcome_due`): set `outcome_due=False`, `_finish` it DONE if it's still open, `self._tell_parent(record.agent_id, text)`, and return ok.
- **`answer` on a dropped card.** Set `record.outcome_due = True` before `_finish(record, DONE, None, "permission allowed"/"permission denied")`.
- **`export_cards`**: records that are `card_dropped or outcome_due`. Add `waited` and `outcome_due` to `export`/`restore`. In restore, an unknown `question_kind` (old `"wait"`) becomes NONE.
- **`cancel`** on a `card_dropped` record finishes it CANCELLED (as `asked` does today).
- **`delivery.deliver`** runs under the lock:
  - Agent not running: return `not_available` and log it as dropped.
  - Otherwise, if `open_task_of` finds a task, `board.send` the message into it. Ok: return `"message <id>"`. Any status other than not_available: return failed.
  - Otherwise, `board.start(StartTask(text, agent_id))`. Ok: return `"task <id>"`. Else log it as dropped and return the refusal.
  - `gate.py` keeps its card logic. Only fix its module docstring line 7 ("never into a running turn").
- **`task_records/records.py`** needs only its `held()` docstring changed. NEED now arrives as `TaskUpdated(state=DONE, kind=NEED)`, so it is still counted under "questions". The test at `test_task_records.py:132-139` (ASKME, then cancel) must expect ended `done`, questions 1, and no cancel.
- **Talker `_on_task_updated`** already pops final tasks and speaks NEED. `_on_focus`: for a final task with `task.question`, say `[Task update: need] {question}` instead of done.
- **Talker `_tag_send`.** ASK becomes `hub.send(text=argument, agent_id=partner, context="\n".join(self.history))` with no `task_id`. PAUSE keeps the `task_of` check and passes `task_id`. `_tag_pass` adds the same `context`.
- **cv `job_start.py`:**
  - There is **no `_last` yet**. Add `self._last` (set whenever `_set_up` returns a folder) and `self._continued: set[str]`.
  - In `assign`, when there's no CV_REQUEST and `_last` is set: append `"\n\n[App] Your latest cv job:\n" + job_notes(_last)`, map the task to `_last`, and add its id to `_continued`.
  - Expose `job_folder(task_id)` and `continued(task_id)`.
  - In `cv/module.py` `_on_task`, skip publishing when `gate.continued(id)` and `data["cv_result"] is None`. That way a plain chat task that ends never sends a bogus `cv.job_finished`.
  - Also fix the `_tell_worker_rezi` docstring (module.py ~498) and the imports at line 80, and remove the `set_context` lines 315-316.
  - **cv/module.py has other uncommitted changes**: use Edit, never Write.
- **The session agent's `assign`** drops `live`. It always calls `_fresh_session(restart=self._fresh_sessions)` and resets the handoffs, edits, note and Chrome state, then sends `_task_text(NEW_TASK, task)`. Keep `self._gate.unpark(task.id)` (harmless). `_asked` becomes `_asking`, set only in `_ask_user`. `_drop_waiting` must not set it.
- **Prompts.** Add to `main_assistant/module.py` WORKER_PROMPT, after the line-72 bullet: "A message that arrives while you work (from the user or a module) is extra context: fold it in and carry on, not a restart."
- **Tests:** 21 test files match the old names. Plan: make the code edits, run the full suite once, then hand the failing tests (with this design) to the `debugger` subagent to rewrite. Add new tests:
  - a NEED ends the task;
  - a message to an idle agent starts a new task with context;
  - a busy agent's message goes straight in;
  - nothing is queued while an agent is not running;
  - a child's end for a waited parent starts a new task;
  - a dropped card's outcome starts a new task.
- **Order for the next session:**
  1. contracts, tasks.py, delivery.py, hub module.py, gate.py docstring;
  2. session_agent.py and the prompts;
  3. Talker (module.py, session.py, restart.py, prompt.py) and cv;
  4. the status edits on the three notes and the Pending table;
  5. tests, ruff, then the docs and their rebuild, and the architecture-check;
  6. the NEED for the restart.

## Session 3 progress (2026-12-08)

- **Done:** status edits (questions-just-context approved and in Building; the two old notes superseded; Pending table). Talker code (module.py, session.py, restart.py, prompt.py) edited per design, ruff clean.
- **Edited by helpers that were stopped midway (check the diff, then finish):** contracts/agents.py, agent_hub/delivery.py, gate.py, task_records/records.py, infra/session_agent.py, agent_profile.py, main_assistant/module.py, cv/job_start.py, cv/module.py, cv/worker.py.
- **Done (session 3, by hand):** agent_hub/tasks.py and agent_hub/module.py per design; contracts and delivery.py checked, they match.
- **Done (session 3):** session_agent.py finished; infra, main_assistant and cv diffs checked against the design; ruff on src clean. All code chunks are written.
- **Not started:** tests, docs, rebuild, architecture check.

## Session 4 progress (2026-12-08)

- Full suite after the code chunks: 41 failed, 1 collection error (all on the old answer-by-task-id flow, plus test_contract_surface, test_docs_true_now and cv test_pdf_read to check). Test rewrites handed to two debugger subagents (agent_hub tests; the rest).
- Docs update in progress.

## Session 5 (2026-12-08): build finished

- The session 4 helpers were gone with their session. The test rewrites (agent_hub; the other tests) and the docs were redone by three debugger subagents.
- Contracts went to `VERSION` 2; `tests/contract_surface.json` was re-recorded with `--breaking`, with a line in `docs/architecture/decisions.md`. `build_docs.permanent_pages()` now skips every `next-steps` folder, including the ones inside modules.
- The feed line for a NEED now reads "task asked the user: …" (`tasks.py` `_finish`).
- Full suite: 1100 passed, ruff clean, docs rebuilt. Waiting on the user's yes for a restart, then the hand check.
- Open edge case, not fixed: a message sent mid-turn is dropped, with only a log warning, if the turn ends on its own before the interrupt lands (`infra/session_agent.py` ~543). The Hub has already answered "message <id>" to the sender.

## Chrome
No tabs open.
