# agent_hub: tools

<!-- tools:start (generated from the module's menu by scripts/build_docs.py; don't edit) -->

Its menu, as the main AI sees it (`modules.menu`). Every item is called with `modules.use_item`.

## `hub.agents`

The big agents: state (active or idle; an idle one takes work, whatever it asked), focused (the one the user talks to), which have something unread (!), and their open task

No arguments.

## `hub.status`

Task status without disturbing the agent: one task, or the open and recent ones

| Argument | Type | Required | What it is |
|---|---|---|---|
| `task_id` | string | no | The task to show; leave out for the open and recent ones |

## `hub.start`

Start a task on a free agent (or the one named); your open task becomes its parent. When it ends (done or failed), its end comes to you as a message (the coordinator: a background note); don't wait for it

| Argument | Type | Required | What it is |
|---|---|---|---|
| `text` | string | yes | What to do, in full: the agent sees only this and context |
| `agent_id` | string | no | The agent to start it on; leave out for a free one |
| `context` | string | no | Background it needs: files, decisions so far |

## `hub.send`

Pass words to a task or an agent. task_id: your own child task (the Talker: any), straight in. agent_id: message that agent; its open task if it's your child, else straight into its running task, else a new task (nothing is queued), and the first message to it asks the user once on a card (Allow once / Always / Deny; the reply says 'waiting on the user's card'). The Talker with no task_id: the agent's (else the focused agent's) running task, else a new task with `context`

| Argument | Type | Required | What it is |
|---|---|---|---|
| `text` | string | yes | The words to pass on |
| `task_id` | string | no | Your own child task to send them into |
| `agent_id` | string | no | The agent to message |
| `pause` | boolean | no | true: the task stops after it answers and waits for your next send |
| `context` | string | no | Background used only if this starts a new task (the Talker: the conversation) |

## `hub.cancel`

Stop a task, like Esc (the Talker: any task; others: their child tasks)

| Argument | Type | Required | What it is |
|---|---|---|---|
| `task_id` | string | yes | The task to stop |

## `hub.answer`

Allow or deny a task's open permission request, once (the Talker, after the user answered)

| Argument | Type | Required | What it is |
|---|---|---|---|
| `task_id` | string | yes | The task whose permission request is open |
| `allow` | boolean | yes | true allows it once, false denies it |

## `hub.mode`

Switch an agent to Manual (only the user switches to Auto, with the app's button)

| Argument | Type | Required | What it is |
|---|---|---|---|
| `agent_id` | string | yes | The agent to switch |
| `mode` | string | yes | Only manual is accepted here |

## `hub.focus`

Move the focus to an agent, after the user said so (empty: back to the main one)

| Argument | Type | Required | What it is |
|---|---|---|---|
| `agent_id` | string | yes | The agent whose tab the user moves to; empty for the main one |

## `hub.suggest_focus`

Suggest the user talks to an agent directly (the coordinator only); the Talker asks them

| Argument | Type | Required | What it is |
|---|---|---|---|
| `agent_id` | string | yes | The agent the user should talk to |
| `reason` | string | no | One line on why; the Talker tells the user |


<!-- tools:end -->
