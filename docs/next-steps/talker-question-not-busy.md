# A tab's Talker knows a question doesn't make its agent busy

> **Status: superseded (2026-12-08)** by [questions-just-context](questions-just-context.md): a question now ends its task, so nothing waits on an answer. Not built.

**Asked:** "After I asked for the 'waiting' state to go away, agents are still blocking future questions b/c it's waiting on answers for old questions. Why hasn't this been fixed?"

## What was done about the first request

It was built on 2026-11-10: [agent-talk-and-questions](agent-talk-and-questions.md), step 3 (commit b654834). Its hand checks 1, 2, 4 and 6 passed. In the code:

- A `NEED:` ends the agent's turn and the agent goes idle (`session_agent.py` `_ask_user`, then `_send_reports` sets it idle once the Hub has the question).
- The Hub keeps the question on the task's record, which stays idle (`TaskRecord.asked`, `agent_hub/tasks.py`). `TaskBoard.start` counts only active tasks, so an agent holding a question takes a new task.
- The answer goes back into the same task id (`_answer`).

Only the Hub and the agents were changed. Nothing was added to the Talker's prompt to say what this means, and the checks only tested a hand-off through the Hub, never a Talker that already had a question open.

## Why it still blocks

**1. The Talker's own rules (the main cause).** `talker/prompt.py` `_RULES` still says, from before the 11-10 build: "One change per task: a new request gets its own WORK once the running task is done. {Agent} runs one task at a time. If the user asks for new work while one runs, … let them choose: wait, pause it, or cancel it." Nothing says that a task holding a question isn't running. The `[Task update: need]` line and LOOK's status ("Waiting for the answer to: …") then make the open question look like a running task. So the Talker refuses on its own and never sends the WORK, which the Hub would have taken. In today's log (`talker-job_search_agent.jsonl`, 13:18) the Talker told you: "it's still waiting on your answer about the Amazon re-listing. It runs one task at a time, so I'll start Bedrock once that one is settled." At that moment job_search_agent was idle.

**2. A routing bug in the Talker.** `TalkerModule.task_of(agent)` (`talker/module.py:234`) returns the agent's *oldest* open task, and a task holding a question counts as open. Once a new task runs beside an old question, the tab's ASK, PAUSE and CANCEL go to the old question's task, not to the running one: an instruction arrives as "Answer to your question …", or CANCEL drops the question instead of stopping the work. The Hub's own `open_task_of` already prefers the task in progress. The Talker's copy doesn't.

**3. Nothing ever retires a question.** What clears one: your answer (the task carries on), a cancel (`hub.cancel` / CANCEL), the agent's own done or failed after the answer, and an app restart (`TaskBoard.end_stopped` ends every open task as failed). A module reload keeps the question (handover). A new task on the same agent leaves it on purpose (the 11-10 choice: "the question stays answerable however much happens in between"). So an unanswered question stays open until you cancel it. Its tab keeps the **!**, and the Talker and the agent keep bringing it up ("The open questions on the Intuitive job are still waiting too", cv tab, 14:54). Cancelling or restarting doesn't leave one behind; only ignoring it does.

**In short:** it was built for the Hub and the agents, but not for the Talker, which still follows the old rule (cause 1), and a stale question also catches the tab's later messages (cause 2). It isn't a stored "waiting" flag left over in the code.

## The fix (proposed)

Only in the `talker` module, so a reload of `talker` loads it (no app restart).

1. **Prompt** (`prompt.py`, `_RULES` and `_UPDATES`): "A task waiting on the user's answer isn't running: {agent} is free. When the user asks for new work, hand it over with WORK at once; the question stays open and can be answered later. Mention an open question once when it's useful, not in every reply." "One task at a time" then applies only to a task in a turn.
2. **Status lines** (`session.py` `describe_tasks` / `describe_agents`): a task holding a question reads "idle, waiting on your answer (the agent is free and takes new work)". Nothing in them suggests the agent is busy.
3. **Routing** (`module.py` `task_of`): keep which open tasks hold a question (from `TaskUpdated.question_kind`). ASK, PAUSE and CANCEL go to the agent's newest task that is in progress. Only when it has none do they go to its newest question. The user's answer to an older question while another task runs goes by its task id (open question 1).
4. **Retiring a stale question** (open question 2): recommended, nothing automatic. The Talker offers "drop it" when you move on, and CANCEL drops it.
5. **Tests** (`talker/tests/`): the prompt holds the new rule and no longer the old one; `task_of` with a question task plus a running one picks the running one; a WORK while a question is open starts a task (through the real Hub with fake `claude`); the status text for a question task says "free".
6. **Docs:** the talker module's `docs/architecture.md` (tags and routing); this note; rebuilt.

## Hand check (after the reload)

1. Let a tab's agent ask you something, don't answer, and ask it for new work: the Talker starts it at once and mentions the open question at most once.
2. While that new task runs, give it an extra instruction: it reaches the running task, not the old question.
3. Then answer the old question: it reaches the old task.

## Open questions

1. **How the Talker answers an older question while another task runs:** recommended, `<<ASK: task_id | text>>` (the task id comes in the `[Task update: need]` line); or answer only after the running task ends.
2. **Should a new task on the same agent drop its older unanswered question by itself?** Recommended: **no**, keep the 11-10 choice; the Talker offers to drop it.
3. **The cap:** the next-steps page says no new build starts while more than 10 notes wait on a hand check (55 do). Build this anyway? Recommended: **yes**, it's small, in one module, and blocks daily use.
