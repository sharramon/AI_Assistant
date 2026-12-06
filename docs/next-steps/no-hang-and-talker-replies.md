# Nothing hangs, and the Talker always replies

> **Status: superseded (2026-12-08)** by [questions-just-context](questions-just-context.md), which the user approved in its place. Not built. Was: **proposed (2026-11-23), stub.** Step 2 of two, split from [reload-access-card-fix](reload-access-card-fix.md) (step 1). Written from reading the code only; no app code changed. It's built after step 1 is in, once you've checked it. No relaunch or reload happens until you agree.

**Asked:** "Nothing should hang. It should just ask the user to sign in or try again or press a button." The reason: you never want to type to the Talker and get back only "the worker is stuck", or nothing.

## The principle

1. **No step waits indefinitely.** When something is missing or slow (a sign-in, a permission, a browser step, a card nobody answered, a helper that isn't ready, a worker that is busy or stuck), the app doesn't wait silently. It ends or pauses that step with a plain message that says what to do next: sign in, try again, press this button, grant this and reload. Every agent stays free to talk and to take other work. A card can stay open; nothing waits on it.
2. **The Talker always replies with something useful.** When you type to the Talker, it answers promptly in plain words. It never answers only "the worker is stuck", and never nothing. If the worker is busy, waiting or stuck, the Talker says what the worker is doing (it can read its status), what you can do (wait, pause, cancel, or answer its question), and still answers whatever it can itself.

## Decided

- **Manual mode** (was question 4 in step 1, answered 2026-11-23): a tool prompt in Manual ends the agent's turn at once. You press Allow on the card, then say *go on*.

## The work list

Each place that still waits today, checked in the code. Paths are under `src/assistant/`.

1. **Claude Code tool prompts in Manual.**
   - *Today:* `infra/session_agent.py:501-503` sends `can_use_tool` to `PermissionGate.on_tool_request` (`infra/permission_gate.py:158`). In Manual, `_open` (:261) holds the agent's turn on a card for up to `permission_timeout`, 600 s (`session_agent.py:169`, set in each agent's `module.toml`). On timeout the tool is denied with "Nobody answered the permission request in time." (:24, :281). You see only an activity line; nothing reaches the chat.
   - *Instead:* the card opens and the task ends at once: "The Main Assistant wants to run `<tool>`. Press Allow on the card, then say *go on*." The agent stays free.
   - *Smallest change:* in `on_tool_request`, in Manual, deny at once and park the card, the way an open approval is parked (`gate.park`, `session_agent.py:657`).
2. **An approved action the task waits on.**
   - *Today:* an unanswered approval doesn't hold the agent: at the turn's end the task is parked (`session_agent.py:608-609`, `_drop_waiting` :657). After Allow, the task stays active while the approved action runs (`_finish_turn` :606-607, `_after_settle` :637-640). That's harmless for a quick action, but an action that itself waits on a card (item 3) keeps the agent busy for up to 600 s. An unanswered approval also times out after 600 s with only an activity line (`permission_gate.py:270`, :278).
   - *Instead:* "Started `<action>`. I'll tell you when it's done." On a timeout, a chat line: "Nobody answered the card for `<action>`. Ask me again when you're ready."
   - *Smallest change:* fixed mostly by item 3. Add a short cap on the outcome wait in `_after_settle`, after which the task ends and the outcome comes later as a note.
3. **Launching a helper.**
   - *Today:* `agents.launch` (`modules/task_agents/module.py:195`) opens the approval card. On Allow, `_launch` waits on a second card: `request_access(..., wait=True)` (:243) → `request_set` awaits the card (`core/permissions/handler.py:261`) for up to `ANSWER_TIMEOUT`, 600 s (:86, :520; `[core.permissions] answer_timeout` overrides it). The asking agent stays active the whole time. On timeout: "…'s access list was denied (no answer in time); it stays off." (:523, :621).
   - *Instead:* "I asked you for flight_search's access on a card. It starts when you press Allow." The agent is free at once.
   - *Smallest change:* in `TaskAgentsModule._launch`, use `wait=False`, catch `AccessPending`, and finish the launch from the card's outcome.
4. **job_search turning cv on.**
   - *Today:* `job.tailor_cv` already returns at once (`modules/job_search/module.py:354-361`). A background `_cv_on` waits up to `CV_WAIT`, 600 s (:173, :401), and on timeout sends the agent "no answer on cv_agent's access card in 600 seconds" (:398, :371). The agent isn't blocked, but you see only cv_agent's card, with no line in chat saying why.
   - *Instead:* "cv is off. Press Allow on cv_agent's access card and I'll carry on with the CV."
   - *Smallest change:* send that line when the card opens, and let the card's outcome drive `_cv_on` instead of a timed loop. Low priority.
5. **cv's Rezi sign-in.**
   - *Today:* `ReziTools.start_sign_in` (`modules/cv/rezi.py:148-159`) waits `sign_in_wait`, 20 s (`modules/cv/module.py:253`, :343), then returns "finish in the browser, then rezi.status". The background `LoopbackCallback.wait` (`modules/cv/mcp.py:242-250`) waits up to 300 s (`cv/module.py:340-342`). A timeout shows only through `rezi.status`.
   - *Instead:* at once: "Sign in to Rezi in the browser tab I opened, then tell me *signed in*." On a timeout, a chat line: "The Rezi sign-in timed out. Say *sign in again* to retry."
   - *Smallest change:* `sign_in_wait` to 0, and deliver the timeout to the agent as a message.
6. **The Talker treats an open question as a running task.**
   - *Today:* a `NEED:` question frees the worker (`infra/session_agent.py:696-707`), and the Hub agrees (`modules/agent_hub/tasks.py:265-266`). The Talker keeps the task in `open_tasks` (`modules/talker/module.py:303-304`), and its rule "runs one task at a time" (`modules/talker/prompt.py:196-199`) makes it say the worker is busy. Also, `task_of` (`module.py:234`) returns the first open task, so an answer can go to an old question.
   - *Instead:* "The Main Assistant is waiting for your answer to: `<question>`. Answer it, or I'll start your new request now."
   - *Smallest change:* in the Talker's prompt, a task waiting on a question isn't running. Already in [talker-question-not-busy](talker-question-not-busy.md); this note only links it.

## The Talker always replies

Your message goes `temp_ui/module.py:679-685` (POST `/say`) → `talker/module.py:295` `_on_input` → the session inbox → `talker/session.py:219` `_run` → `_say` → `ResponseReady` (:303) → shown by `temp_ui/module.py:529`. Where you can get a stuck-worker message or nothing today, and the fallback for each:

| Case | Today | Fallback reply |
|------|-------|----------------|
| Worker busy | The Talker gets no worker state with your message, only `[Usage]` (`session.py:246`). Its LOOK and AGENTS answers come a turn later. New work on a busy worker is refused with "main_assistant is active" (`agent_hub/tasks.py:272` → `session.py:393`) | "The Main Assistant is still on `<task>` (last step: `<step>`). You can wait, pause it or cancel it." Then it answers what it can itself. Change: send the worker's state line with each user message, next to `[Usage]` |
| Worker in a turn, you answer its question | "is in a turn; the answer waits for it to end" (`tasks.py:335` → `session.py:489`) | "Got your answer. The Main Assistant reads it when its current step ends." |
| Model call fails | "Sorry, something went wrong on my side." (`session.py:61`, :227-231), only for your own message. A failed turn on a task update or status shows nothing (logged only) | "Sorry, something went wrong on my side. Please send it again." For an update: show the update's own text as a plain line |
| Slow call or timeout | `turn_timeout` 120 s (`talker/module.py:123`), then an interrupt and 10 s more (`session.py:277-283`), then the Sorry line. Nothing shows while it waits | A "thinking…" mark on the page after a few seconds. On timeout: "That took too long, so I stopped. Please send it again." |
| Talker busy with an earlier turn | Your message waits in one queue with updates (`session.py:192-195`). Nothing shows it's queued | A "queued" mark on your message until its reply starts |
| Empty or tag-only reply | No `ResponseReady` is sent (`session.py:260-262`), so nothing shows. A bare `<<WORK: …>>` or `<<LOOK>>` is such a reply | A stock line per tag: "I've handed that to the Main Assistant." / "Checking on the Main Assistant." Otherwise "Got it." |
| Send fails on the page | `temp_ui/page.html:808` clears the box with no error check, so the message is lost | Keep the text and show "Not sent. Press Send again." (temp_ui is a stand-in; the real UI needs the same rule) |
| A card answer dropped | `_drop_answer` (`talker/session.py:466`) tells the Talker only on its next turn | The Talker says it on its next reply (as now); low priority |

## Tests to add

No hang (one per work-list item; each checks the step ends with the plain message and the agent is idle and free, with no wait on the timer):
- A Manual tool prompt: the turn ends at once, the card stays open, Allow then *go on* runs the tool.
- An approved action that waits on a card: the task ends after the cap, and the outcome arrives later as a note.
- A helper launch: `agents.launch` returns at once with the "press Allow" line; Allow starts the helper, Deny says it stays off.
- job_search: `job.tailor_cv` with cv off sends the "press Allow on cv_agent's card" line at once.
- A Rezi sign-in: returns at once with the sign-in line; a timeout reaches the agent as a message.
- An open question: the Talker starts new work while the worker waits on a question (in the talker-question-not-busy tests).

The Talker always replies (none of these is tested today; the existing tests are in `modules/talker/tests/` and `tests/test_talker_agents.py`):
- Your message while the worker is busy: a reply comes, and it names the worker's task and the options.
- The model call raises: the Sorry line with "send it again".
- The model call times out: the timeout line, within the turn timeout.
- An empty or tag-only reply: a stock line is shown.
- A failed turn on a task update: the update's text still shows.
- Two messages in a row: both get a reply, in order.

## Restart or reload

- **App restart:** items 1 and 2 (`infra/permission_gate.py`, `infra/session_agent.py`).
- **Module reload:** item 3 (task_agents), item 4 (job_search), item 5 (cv), item 6 and the Talker's replies (talker), the page marks (temp_ui). Each waits on your card, as always.

## Reusable parts

After the build, add to `docs/api/reusable.md`: a "card opened, task ends" helper, if items 1, 3 and 4 share one (ask on a card, return the plain line at once, act on the outcome later).

## Hand checks

1. Give the Main Assistant a long task, then type a question to the Talker: it answers at once, says what the worker is doing and your options, and answers the question.
2. Launch a helper and leave its access card: the Main Assistant says to press Allow and stays free to chat.
3. In Manual, have an agent use a tool its rules don't allow: its turn ends with the "press Allow, then say *go on*" line.

## Open questions

1. **The cap:** 55 notes wait on a hand check (the cap is 10). Building this needs your word, after step 1.
