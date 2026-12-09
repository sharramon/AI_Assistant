# A reload never rolls back for an access card

> **Status: proposed (2026-11-23).** Step 1 of two; step 2 is [no-hang-and-talker-replies](no-hang-and-talker-replies.md). Written from reading the code only; no app code changed. Questions 1, 2, 4 and 7 answered 2026-11-23. Nothing is built, reloaded or relaunched until you agree.
>
> **Still open, for you to answer:**
> - **Question 3:** when new code moves its working folder and the card is denied, should the app refuse it plainly ("its working folder changed: allow the card, or keep the old folder") instead of today's silent log line? Recommended: yes.
> - **Question 5:** the docs disagree with the code in three places (listed below). Should the build fix the docs to match the new behavior? Recommended: yes.
> - **Question 6, the cap:** fell away. The cap was removed for good on 2026-12-09.

**Asked:** a reload whose new code changes the access list should not roll back. "Ask for it up front. And if denied, then just run the new code." When the new code then needs something it lacks, the agent tells you: grant it and reload the module. "The task should stop, but the agent shouldn't."

**Why:** today a reload of cv (or any agent module) whose access list changed opens the access card, counts the wait as a failure and puts the old code back. The card stays open. Allow then saves the grant but loads nothing, and cv's old copy picks up the new access. Deny replaces the old working grant with a denied one. The diagrams are in `docs/temp/reload-access-card-*.html` (scratch, gitignored).

## The principle: nothing hangs

No step waits indefinitely: a missing permission ends or pauses that step with a plain message saying what to do, and the agent stays free. A card can stay open; nothing waits on it. This note applies that to reloads and module starts. The rest of the app, and the rule that the Talker always replies, are step 2: [no-hang-and-talker-replies](no-hang-and-talker-replies.md).

## The design

1. **A start or reload never waits on, or rolls back for, an access card.** If the new code's access list changed, the access card opens up front, as it does today. The new code starts at once with only the access already granted, and the agent is told: "Reloaded. The new access list waits on your card." This holds for every start of a module with a saved grant (a reload, a launch, `modules.on`). A module with no saved grant at all still stays off until you allow.
   - **Allow** saves the new grant. A module that follows its grant live (cv, job_search, task_agents and main_assistant through `AgentKit.follow_grant` or `watch_grant`) takes it at once: an idle session restarts, and a running task takes it at its next session. Any other module takes it at its next reload, and the card's outcome says so.
   - **Deny** keeps the old grant. Deny must never replace a working grant, which `GrantStore.put` does today. The denial is saved next to the grant (the new list's fingerprint, marked denied), so the next start uses the old grant without a card instead of asking at every start.
   - **No answer yet:** the same as Deny for now, with the card still open.
2. **A missing item gives a plain refusal, and the agent keeps running.** When the new code needs an item it doesn't have, that one action is refused with a message that names the item: "cv_agent needs write access to `C:\…\out`. Grant it and reload the module." The task ends or pauses with that message, and the agent stays free and can tell you in chat. `permissions.request` stays the way an agent asks for more. There's no card mid-task.
3. **cv's old copy no longer takes the new grant.** With step 1, the old copy is stopped before the new code starts, and nothing runs old code while the card waits. The hook stays correct for the new copy: `AgentKit.follow_grant`'s `on_grant` already does nothing while its agent isn't open (`infra/agent_kit.py:96-98`), so a grant saved during `init` or before `open` is skipped, and `open` reads the saved grant anyway. **No cv-only fix is needed.** If one turns out to be needed, it belongs in the shared helper (`assistant.infra`: `agent_kit.follow_grant`, `agent_access.watch_grant`), because job_search (`module.py:272`) and task_agents (`module.py:117`) use the same hooks.
4. **The reload card shows tool changes.** It lists tools added, removed or renamed, and changes to who may call a tool or when it asks. They're read from the new source text without running it: the `MenuItem(...)` lines, parsed with `ast` and compared with the running menu. A rename shows when a method name stays but the item name changes, or the reverse. When the access list changed, the card adds a warning: "Its access list changed: a second card asks for it."
5. **Dependents restart only when needed.** If what the reloaded module provides (its manifest's `provides`) is unchanged, the modules that need it keep running. That's safe because no module caches a provider (core.md, Reloading a module's code). They still restart when `provides` changed.

## Files and functions to touch

All of these are core or `assistant.infra`, so this needs an **app restart**, not a reload.

| File | Function | Change |
|------|----------|--------|
| `core/lifecycle.py` | `LifecycleManager.reload` (:121) | Don't roll back on a waiting card. Read the new `provides` before stopping dependents (step 5) |
| `core/lifecycle.py` | `_activate` (:256), `_fail` (:396) | `AccessPending` during a start with a saved grant isn't a failure, and with step 1 shouldn't be raised at all |
| `core/lifecycle.py` | `_roll_back` (:214) | Only for real failures (import, init, start raising something else) |
| `core/lifecycle.py` | `activate` (:110) | The same rule for every start of a module with a saved grant (question 2) |
| `core/permissions/handler.py` | `request_set` (:232) | With a saved working grant and a changed list: open the card, but return the granted part of the list instead of raising `AccessPending` |
| `core/permissions/handler.py` | `_apply_access` (:615) | Allow saves and publishes `PermissionChanged` (as now). Deny saves the denial beside the grant, never over it |
| `core/permissions/handler.py` | `_apply_confirm` (:572) | The note to the agent: "reloaded, the access card is open" |
| `core/permissions/store.py` | `GrantStore.put` (:104), `Grant` (:58) | Keep the old grant on Deny. Hold the denied fingerprint. Saved-file version bump |
| `core/tools.py` (:107-108) or `core/directory.py` (:98-107) | The reload card text | The tool diff and the access warning (step 4) |
| `core/loader.py` | New: read a module's menu items and `provides` from source | Step 4 and step 5, without importing |
| `infra/permission_gate.py`, `core/tools.py` (:103-106) | The refusal message path | A refused item names itself and says "grant it and reload the module" |
| `infra/agent_profile.py` | The standing rules | On such a refusal: end or pause the task and tell the user. Don't wait |

## Tests to add

- A reload whose new code changes the access list, with Allow: the new code runs at once, and after Allow it has the new access, with no rollback.
- The same with Deny: the new code runs with the old access, and the old grant is still saved.
- The same with no answer yet: the new code runs, and the card stays open.
- The same rule on `modules.on` and a launch of a module with a saved grant.
- A denial is remembered: the next start opens no card and uses the old grant.
- The old copy never gets the new grant (cv's case, `tests/test_agent_kit.py`).
- A refused item gives the clear message, the task ends or pauses, and the agent stays idle and free.
- The tool diff: added, removed, renamed, a callers change, and an `ask` change, read from source with no import.
- No dependent restart when `provides` is unchanged, and a restart when it changed (`tests/test_reload.py`).

## Restart or reload

- **App restart:** everything above (core, contracts, `infra`).
- **Module reload:** nothing in this note. A cv-only change would be a reload, but none is needed (step 3).

## Questions

1. **Pending record or start at once?** *Answered 2026-11-23: start at once* with the access already granted; the card stays open.
2. **Only reloads, or every start?** *Answered 2026-11-23: every start* of a module with a saved grant.
3. **How each kind of access reaches a running agent** (from `ProfileAgent.set_access`, `infra/profile_agent.py:119-129`). **Open.**
   - **Folders, commands, Python, Chrome:** an idle session restarts with them. A running task takes them at its next session (its next task or a handoff).
   - **Module access** (which menu items it may call) is checked at the gate on every call, so it applies at once. This is not verified for every module.
   - **The working folder:** a change is only logged (`granted_config` raises `AccessDenied`, `agent_kit.py:101-102`), and nothing is applied. With Deny, new code that moved its working folder can't start. Recommended: refuse it plainly ("its working folder changed: allow the card, or keep the old folder") instead of a silent log line.
4. **Manual mode.** *Answered 2026-11-23:* a tool prompt in Manual ends the agent's turn at once; you press Allow, then say *go on*. Built in step 2.
5. **Three places where the docs and the code disagree.** **Open.** Recommended: the build fixes the docs to match.
   - core.md says the old code comes back when new code fails to import, set up or start. It doesn't say that a waiting card counts as a failure.
   - core.md (module states) describes a module waiting on its card. A reload never uses that state.
   - `permissions.request` says what you allow applies from the agent's next session. A module that follows its grant applies it at once to an idle session.
6. **The cap:** *fell away 2026-12-09: the cap was removed for good.*
7. **Split into two steps?** *Answered 2026-11-23: yes.* This note is step 1; the no-hang work and the Talker's replies are step 2, [no-hang-and-talker-replies](no-hang-and-talker-replies.md).

## Reusable parts

After the build, add these to the reusable parts index (`docs/api/reusable.md`):
- the source reader for menu items and `provides` (`core/loader.py`), used by the reload card and `LifecycleManager.reload`;
- the "grant it and reload" refusal text, if it becomes one shared helper.

`AgentKit` and `watch_grant` are already listed there and are reused as they are.

## Hand checks (after the restart)

1. Reload cv with a changed access list and click Allow: cv runs the new code, and the agent gets the new access.
2. The same with Deny: cv runs the new code with the old access, and a restart doesn't ask again.
3. Ask cv for something the old access doesn't cover: the message names the item and says to grant it and reload, and cv_agent still answers in chat.
4. The reload card lists the tool changes.
5. Reload cv with nothing else changed: job_search keeps running.

## Tidy-up

The two scratch handoff notes `handoff-8bb27a40.md` and `handoff-8bb6db86.md` (the call graph pages, finished) are to delete. The notes convention archives finished notes and never deletes them, so they're left in place for your word.
