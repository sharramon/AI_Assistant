# A question is just context: nothing queued, nothing held open

> **Status: built (2026-12-08), waiting on a restart, then the hand check below.** Contracts went to version 2. The full suite passes (1100) and ruff is clean; nothing here is checked in the running app yet. You approved it with both open decisions: a result that arrives for a waiting task starts a new task, and it's built despite the cap on notes waiting for a hand check. It supersedes [talker-question-not-busy](talker-question-not-busy.md) and item 6 of [no-hang-and-talker-replies](no-hang-and-talker-replies.md).

**Asked (many times):** questions should behave like Claude Code. Nothing is queued, a question is just context, and you can move on to a new question without the old one coming back.

**The rule this note builds:** there is **no queue anywhere**: not for your answers, your questions, or a module's messages to its agent. Nothing is parked, nothing is saved across a restart. A question never stays open, is never held, and is never re-asked. Every new message goes straight into the running task, or starts a new task with the conversation as context. Permission cards stay as they are: they are real approval prompts, not questions.

**Why it never happened:** the worker really does stop waiting when it asks. But the waiting was moved into the Agent Hub and the Talker's rules instead of being removed. Six mechanisms (A to F below) keep an unanswered question alive, route your next message into it, queue it, and re-ask it.

## Before: what happens today

```mermaid
flowchart TD
    U1["Step 1: You ask for something"] --> W1["Step 2: Worker writes NEED<br/>and drops the task<br/>session_agent.py:696-707"]
    W1 --> H1["Step 3: Hub keeps the task OPEN,<br/>holding the question (A)<br/>agent_hub/tasks.py:387-391<br/>and tasks.py:77-84<br/>Nothing times it out.<br/>It survives a Hub reload<br/>tasks.py:187-189"]
    H1 --> U2["Step 4: You move on<br/>and ask something new"]
    U2 --> R1["Step 5: Hub picks the old<br/>question's task for it (B)<br/>tasks.py:177-181 open_task_of<br/>agent_hub/module.py:253-259<br/>Talker task_of returns<br/>the OLDEST task<br/>talker/module.py:234"]
    R1 --> R2["Step 6: Your words are<br/>wrapped as 'Answer to your<br/>question in task X' (B)<br/>tasks.py:119 and 311-312"]
    R2 --> Q1{"Worker busy?"}
    Q1 -- yes --> Q2["Step 7: Parked in a queue,<br/>saved across restarts (D)<br/>agent_hub/delivery.py:93-100<br/>module.py:322-329"]
    Q1 -- no --> F1
    Q2 --> F1["Step 8: A fresh session gets<br/>the OLD job's notes (C)<br/>CONTEXT_AGAIN<br/>infra/session_agent.py:338-346"]
    F1 --> F2["Step 9: Worker re-reads<br/>the old job and asks again (F)<br/>cv/worker.py:40-41 and 59 gates"]
    F2 --> H1
    H1 --> T1["Step 10: Talker: one task<br/>at a time, wait, pause<br/>or cancel (E)<br/>talker/prompt.py:196-199<br/>talker/prompt.py:147-148<br/>talker/session.py:524"]
    H1 --> X1["Step 11: After a restart:<br/>closed as failed, kept<br/>behind the tab's !<br/>and read out again (A, E)<br/>tasks.py:209-219<br/>talker/prompt.py:74"]
```

The loop from step 9 back to step 3 is the re-asking you keep seeing. Today's evidence: your "open the CV Tool for Atoms" reached cv as "Answer to your question in task 93dbdcf0 …" (`cv_agent.jsonl` line 38); 11 of cv's messages this launch were wrapped that way.

## After: what this note proposes

```mermaid
flowchart TD
    U1["Step 1: You ask for something"] --> W1["Step 2: Worker writes NEED"]
    W1 --> E1["Step 3: The task ENDS.<br/>The question is only text<br/>in the chat and the log.<br/>Nothing stays open,<br/>nothing waits."]
    E1 --> U2["Step 4: Your next message,<br/>whatever it is"]
    M1["Step 4b: A module's message<br/>to its agent"] --> Q1
    U2 --> Q1{"Is a task running<br/>right now?"}
    Q1 -- yes --> R1["Step 5a: It goes straight<br/>into that running task<br/>as an extra instruction.<br/>No queue, nothing parked"]
    Q1 -- no --> R2["Step 5b: It starts a NEW task,<br/>with the Talker's conversation<br/>as context. If it answers<br/>the question, the worker<br/>sees that in the context."]
    U2 --> O1["Question about old work?"]
    O1 --> L1["Answered from the live chat,<br/>or the worker reads<br/>logs/launch/*.jsonl<br/>and assistant.log"]
    R2 --> D1["You moved on? The question<br/>is simply dropped.<br/>Never brought up again."]
```

## A to F side by side

| | Today | New behaviour | Files that change |
|---|---|---|---|
| **A.** A question keeps its task open | `NEED` leaves the task open holding the question, with no time-out; it survives reloads; after a restart it is closed as failed and read out behind the tab's **!** | A `NEED` ends the task. The question lives only in the chat and the log | `agent_hub/tasks.py` (`asked`, `NEED` case, handover, `end_stopped`), `infra/session_agent.py` |
| **B.** Routing into the old question | A message with no task id goes to the newest task holding a question and is wrapped as "Answer to your question in task X"; the Talker's `task_of` picks the oldest open task | A message goes to the task running now, or starts a new task with the conversation as context. No `ANSWER` wrapper, no asked fallback, newest running task first | `agent_hub/tasks.py` (`open_task_of`, `ANSWER`, `_answer`), `agent_hub/module.py`, `talker/module.py` (`task_of`), `talker/session.py` |
| **C.** Fresh session re-reads the old job | An "answer" to a gone session starts a fresh one with the old job's notes (`CONTEXT_AGAIN`), so it re-orients and re-asks | A new task gets the conversation plus a pointer to this launch's logs; earlier work is read only when the message is about it | `infra/session_agent.py`; cv rebuilds its state from the job folder instead of its `question_key` resume (`cv/`) |
| **D.** The queue | If the worker is busy, an answer (or a module's message, such as job_search to its agent) is parked behind its other messages and saved across restarts | The queue is removed. Anything for a busy worker, from you or from a module, goes straight into its running task (as ASK already does); for an idle worker it starts a new task with the context. Nothing is parked, nothing is saved across a restart | `agent_hub/delivery.py` (the waiting list and its saved copy removed), `agent_hub/module.py` |
| **E.** Talker rules | "One task at a time … wait, pause or cancel"; "send their answer back with ASK"; "Waiting for the answer to"; questions carried over a restart | "One at a time" only for a task truly running. "If the next message answers it, pass it on with the context; if the user moves on, the question is dropped; never bring it up again." Old work: answer from the chat or have the worker read the logs | `talker/prompt.py`, `talker/session.py` |
| **F.** Worker prompts | "These wait until the user turns to you"; "Your NEED questions may wait"; cv's start and review gates each leave an open question | "A NEED ends your task. The user may answer or move on; if they move on, the question is gone. Don't re-ask unless the new task truly needs it." Same for the cv gates | `infra/agent_profile.py`, `main_assistant/module.py`, `cv/worker.py` |

## What breaks or needs care

- **The ! on tabs.** Today it marks an open question. It becomes "unread" only: shown when a question arrives, cleared once you've seen the tab.
- **`task_records` question counts.** Records count asked tasks; with no asked state those counts change meaning (a question becomes an event on a finished task).
- **The restart summary.** It lists questions that were waiting; that part goes. Nothing is carried over a restart.
- **Tests built on answer-by-task-id:** `test_end_waiting`, `test_saved_state`, `test_stale_task` and the talker restart tests get rewritten for the new routing.
- **Running turns can be interrupted.** Today the queue guarantees nothing cuts into a running turn; without it, a message (yours or a module's) lands in the running task straight away. That is the point, but the worker prompts must say a mid-turn message is context to take in, not a restart.
- **Saved deliveries.** The queue's saved copy goes; anything in it at the first restart after the build is dropped, not delivered.
- **Exact-session answers go.** An answer no longer reaches the exact old session; the worker gets it as context in a new task.
- **It needs an app restart**, not a module reload: `infra/session_agent.py` and `infra/agent_profile.py` are shared code.
- **Not touched:** permission cards (a real card you press) stay as they are.

## Decisions for you

Already settled by you, so not open: **no queue anywhere**. A module's message to its agent (job_search to its agent, say) is dropped from the queue like everything else: it goes straight into the running task, or starts a new task with its text as context. **Permission cards stay as they are**: real approval prompts, not questions.

1. **The WAIT kind** (a task waiting on a child task or an approval's result): when the result arrives, it starts a new task instead of holding the old one open? Recommended: **yes**. The delivery code already falls back to that, so nothing stays open waiting.
2. **The cap** (no new build while more than 10 notes wait on a hand check): build this anyway? Recommended: **yes**. It blocks daily use.

## Hand check (after the restart)

1. Let an agent ask you something, then ask about something else: the new request starts at once, and the old question never comes back.
2. While a task runs, send an extra instruction: it reaches the running task at once, not as "Answer to your question".
3. Restart the app with a question unanswered: nothing is read out again and no tab keeps a **!**.
4. While job_search's agent is busy, let the module send it something: it lands in the running task at once (no "when its agent is free").
5. Ask about earlier work: the answer comes from the chat or the logs, with no re-asking.
