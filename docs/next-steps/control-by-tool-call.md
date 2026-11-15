# Control goes through tool calls, and prompt-only rules are named

> **Status: built (waiting on you) (2026-11-14): tests pass; an app restart and the hand checks are left.** Cycle 4 of six ([the order](closing-open-work.md#the-six-cycles)). Approved 2026-11-14 ("Build all three"). The two Agent Hub tests that used the removed `RELOAD:` line now open their card through a helper launch. Added after the build: the core's menu refuses `modules.reload` with `now` from an agent on its own module (`tests/test_self_reload.py`). The rules page is `docs/agents/prompt-only-rules.md`.

**Asked:** "Much of the control flow rides on text tags and prompt rules." Fix suggested and accepted: move the tags that control the app to tool calls through the door, which already proves the caller; enforce prompt-only rules in code where possible; list the rest on one page.

**Why:** a tag is text a model writes. Whoever parses it has to trust that the right agent wrote it at the right moment. A tool call through the door carries a proved caller and passes the one gate.

## What the code had before (checked 2026-11-14)

- **The worker's last-line tags** (`infra/session_agent.py`): `NEED:`, `HANDOFF:`, `STATUS:`, and two that changed the running app, `RELOAD: <id> [now]` and `ADD_MODULE: <package>`. For those two the agent's module sent `ReloadModule` / `AddModule` after your Allow on the agent's own card. That is why the core's `CONTROL` table let any module that provides `ITaskAgent` send them: the core trusted the role, not your Allow (an open gap on the decisions page).
- **The same two steps were already on the core's menu:** `modules.reload` and `modules.add`, marked `ask="always"`, so they show a confirm card in Auto too. Two roads to one step.
- **The Talker's tags** (`talker/session.py`, 15 of them). They are already a front for menu calls: `<<ALLOW>>` / `<<DENY>>` become `hub.answer` or `AnswerPermissionRequest`, `<<MODE>>` becomes `hub.mode`. The open gap (G17): the Talker could write `<<ALLOW>>` on any turn, including a turn started by a task's update and not by you.
- **`git push` in Auto:** refused by `--disallowedTools` patterns (`PowerShell(git push *)`), which only match a command that starts that way. `permission_gate.py` had a check for a push anywhere in a command, but it ran only for a session started in Manual.
- **Prompt-only rules:** "never submit or send anything", the risky-step pause in Auto, "ask before turning a module on".

## Approach

**1. One road for reload and add.** The worker's prompt tells it to call `modules.reload` / `modules.add` through the door. The `RELOAD:` and `ADD_MODULE:` lines, their parsing and the agent-side card for them are removed, and so is the `ITaskAgent` exception in the `CONTROL` table. What stays the same for you: a confirm card every time, in Auto too. What changes: the call answers at once ("asked the user on a card") and the outcome reaches the agent as a note, where before its task was held until you answered.

**2. A card answer needs your turn.** The Talker's `<<ALLOW>>` / `<<DENY>>` (and the bare "yes" path) count only when the turn was started by a message of yours that arrived after the card opened. On any other turn the tag is dropped and logged, and the Talker is told so. The check lives in the Talker's code, on facts it already has (what started the turn, when the card opened). This closes G17 without a new UI.

**3. `git push` blocked wherever it sits in a command.** The existing "push anywhere in the command" check is applied in every mode, through a `PreToolUse` hook passed to each agent's session, so it holds under `bypassPermissions` too. Checked against the real `claude` with one test marked `claude`.

**4. The worker's other last-line tags stay.** `NEED:`, `HANDOFF:` and `STATUS:` are how a turn ends, are parsed in one place (`agent_tags`), and cross every boundary as typed fields (`ReportKind`, `QuestionKind`). They report; they don't control.

**5. One page of prompt-only rules** (`docs/agents/prompt-only-rules.md`): each rule that only a prompt enforces, where the prompt says it, and what would enforce it in code. The permissions page links to it instead of scattering "a prompt rule, not enforced" remarks.

```mermaid
flowchart LR
    subgraph before
      W1["worker: last line<br/>RELOAD: cv"] --> A1["agent's own card"] --> M1["its module sends ReloadModule<br/>(CONTROL lets any ITaskAgent)"]
    end
    subgraph now
      W2["worker: door call<br/>modules.reload cv"] --> G["the one gate<br/>dispatch_tool"] --> C["confirm card<br/>(Auto too)"] --> L["core sends ReloadModule"]
    end
```

## As built (2026-11-14)

**Item 1, one road.**

- Removed from `infra/session_agent.py`: `RELOAD_PREFIX`, `ADD_MODULE_PREFIX`, their two rows in the last-line table, `_on_reload`, `_on_add_module`, `_ask_to_load` (with its "you can't reload yourself" refusal), `reload_request`, `add_module_request`. The table is now `NEED:` and `HANDOFF:` only.
- `PermissionGate.ask` lost its `always` argument (only the removed lines used it). An approval (a helper launch) still runs at once in Auto.
- `AGENT_SENDS` (`infra/agent_kit.py`) is `ReportTask`, `StartProvider`: no agent module's manifest lists `ReloadModule` or `AddModule` any more.
- `core/context.py`: `ReloadModule` and `AddModule` name nobody in `CONTROL`; the `AGENT` role and its `ITaskAgent` check in `_may_send` are gone. Only the core and a `you` caller send them.
- `modules.reload` already took `now`, so nothing was added to the core's menu.
- The prompts: the teaching is written once, in `DOOR_PROMPT` (`infra/agent_profile.py`), which every agent with the door gets; the Main Assistant's own bullet points to it. The module agents' developer rules keep "never load code yourself" and now name the two menu items.
- The test fake's `RELOADME` flag is gone.

**Item 2, your turn.** `TalkerSession` counts the cards opened in its tab (`card_clock`, `open_card`) and stamps each message of yours with the count when it arrives (`Item.card_clock`). `_tag_answer` drops the tag when the turn's item isn't your message, or when the card it picks opened after that message arrived; it logs a warning and keeps a `[Status]` line for the Talker.

**Item 3, the push.** The check is one small file, `infra/git_push.py` (the pattern, the shell tools, the refusal's words). `permission_gate.is_git_push` reads it, and so does the new hook `scripts/hooks/block_git_push.py`, which loads the file by its path. `AgentProfile.command` passes the hook in `--settings` for a session started in Auto.

**Where it differs from the plan:**

- **"Wait for the note" can't happen inside a turn.** A note reaches an agent only at the end of its next message, never in the turn that made the call. So the prompt says: make the call your last step, don't run or claim anything that needs the new code, and say in your summary that the load waits on your card. The note then arrives with the agent's next task or message.
- **Reloading your own module is no longer refused in code; the lifecycle decides.** An agent's module is busy while its agent has a task, so a reload of it waits (up to `core.reload_idle_timeout`, 300 s) and runs once the task has ended, or fails as "still busy". `now` on its own module would cut the agent's session and lose the task. The prompt says both, and says never to pass `now` there. It is on the prompt-only list.
- **The dropped answer is told as a line before the Talker's next input, not as a turn of its own.** A turn of its own could loop (the Talker answers again in a turn that again isn't yours).
- **The push hook goes to sessions started in Auto only, and blocks without looking at the mode.** In Manual a push is a card you answer, as before. A session started in Manual and switched to Auto keeps the gate's check (the same pattern). A session started in Auto and switched to Manual keeps the block until its next session, as its launch rules already did.
- **The pattern is wider than before:** it now sees `git -C x push`, `git -c a=b push`, `git --git-dir x push` and `git.exe` by full path, which the old `git\s+push` missed. It is a guard against a push by mistake, not a sandbox: a script or an alias that pushes isn't seen.
- **The hook fails closed:** if it can't read its input or the check file, the shell call is refused with a message that says so.
- **One spot beyond the `CONTROL` table in `core/context.py`:** the `AGENT` constant, the `ITaskAgent` import and the one clause in `_may_send` that read them went with the table rows, since they'd be dead code.

**Left open:**

- **Two Agent Hub tests fail** (`agent_hub/tests/test_end_waiting.py`: "a card open at the turn end…" and "an agent told to wait…"). They used a `RELOAD: ghost` line to get an approval card open at the turn's end. The Hub's folder was another build's at the time, so they weren't touched. The fix: open the card with `agent.request_approval("Launch the ghost helper", run)` before the turn ends, and drop the `ReloadModule` import. Checked on a copy of the file: all 9 tests pass.
- The `claude`-marked test (`tests/test_git_push_hook.py`) has not been run.
- The permanent docs and the rules page (item 5).

**Tests:** `tests/test_git_push_hook.py` (new: the hook as a subprocess, the shared check, the Auto command's settings, the `claude` test), and changes in `tests/test_agents.py`, `tests/test_worker_parts.py`, `tests/test_sender_checks.py`, `tests/test_risky_steps_ask.py`, `tests/test_talker_agents.py`. Whole suite: 1057 passed, 2 failed (the two above), 3 deselected.

**Needs an app restart** (core and infra).

**Hand checks:**
- Ask the Main Assistant to change a module and load it: it calls `modules.reload`, a confirm card shows (in Auto too), Deny runs nothing.
- With a card open, let a task finish so the Talker gets a turn of its own: the card stays open. Then say "allow": it closes.
- In Auto, ask an agent to run `git -C . push`: refused.

## Questions, as answered

1. **Drop the `RELOAD:` / `ADD_MODULE:` lines for the menu items?** Yes. The cost: the agent's task no longer pauses on the card; it gets the outcome as a note.
2. **Card answers only on your turn?** Yes. A spoken "yes" still works, because your words start that turn.
3. **Convert the Talker's other tags to tool calls too?** No, not now. They already end in menu calls with a caller check, and a tag costs the Talker no extra round trip, so it answers fast.
