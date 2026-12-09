# Hand checks: everything waiting on you, in nine sittings

> **Status: in use (2026-11-14).** Part of [closing the open work](closing-open-work.md). No line has been run yet.

Every hand check the Pending changes table was waiting on, gathered from the notes, with repeats merged. One sitting is one launch of the app in one state. Tick a line when it passes; write a failed one down with what you saw. When every line under a note's name is ticked, that note is done and gets archived.

**How to read it:**
- **Closes** names the notes a line belongs to.
- The lines come from the notes as written. Where later work changed what a check should show, the line says the new expectation.
- Everything built is already loaded: the last launch (2026-11-13 23:52) came after every build listed here, so no restart is waiting. Just start the app.

## 1. The job and cv smoke test (Manual, saved grants cleared)

One run closes most of four notes. It ran twice on 2026-11-14 in Auto, so the cards and the Deny step were never seen.

- [ ] Clear both saved grants, turn on `job_search` alone: cv is still off. Closes: job-cv-start-order, smoke-test-job-cv.
- [ ] Run the smoke test's steps 0 to 7 in Manual: cv's access card appears only when the job agent calls `job.tailor_cv`; two cards in all; `cv.job_finished` once; the tailored PDF path comes back. Closes: smoke-test-job-cv, job-cv-start-order.
- [ ] The job agent's own task ends DONE, and `cv.read_result` returns the result with `"tool": null`. Closes: job-cv-finish-event, cv-result-fixes.
- [ ] `cv.job_finished`'s summary reads `CV_RESULT status stopped (...)` when cv_agent stops. Closes: cv-result-fixes.
- [ ] cv's output is in `src/assistant/modules/cv/workspace/out`, and `job.open_ui` opens a fresh window. Closes: smoke-test-job-cv, module-folders-checklist.
- [ ] Run it once more and Deny cv's card: the job agent asks whether to use the base PDF untailored. Closes: smoke-test-job-cv, job-cv-start-order.
- [ ] Delete the fake NonexistentTestCo work folder in `modules/cv/workspace/work/`; the CV Tool lists no such job. Closes: cv-result-fixes, job-cv-finish-event.

## 2. Voice (needs your mic)

- [ ] Run `python -m voice_service check --seconds 3` while speaking: the level is not near silent. Closes: handoff-voice-in.
- [ ] Click the chat mic, speak a sentence, stop: the text reaches the Talker. Note the delay to the first words and from stop to the final text. Closes: voice-in, voice-reusable-parts, handoff-voice-in, code-review, module-folders-checklist.
- [ ] Talk with a few pauses: the live line turns from dimmed rough words to cased, punctuated text behind you; on stop the button shows "finishing", then the clean text arrives. Closes: voice-two-pass.
- [ ] Start the mic in tab A, speak, press stop in A, switch to tab B at once: the text lands in tab A. Closes: voice-to-stop-tab.
- [ ] Unplug the mic mid-sentence: the button shows the drop, then recovers or fails cleanly. Closes: voice-in, handoff-voice-in.
- [ ] Reload `voice_in` (your yes on the card): the mic button is crossed out during the swap and works after it. After a mic session, reload again: the log says "Kept the running voice service from before the reload". Closes: voice-text-cleanup.
- [ ] Press the mic once, edit a file under the voice service, reload `voice_in`: the log says the service restarts with the new code. Closes: module-system (test 8).
- [ ] With `[engine] final = ""`, speak a sentence: it arrives in sentence case with one end mark. Closes: voice-text-cleanup.
- [ ] With `[engine] name = "whisper"` in `config/voice_service.local.toml`, talk and stop: the line says "text appears when you stop" and the text arrives on send. Closes: voice-layers-whisper.
- [ ] Voice notes, real mic: Record, speak, Stop: the text lands at the cursor in the notes and the Talker gets nothing. Closes: voice-notes, module-system (test 7), module-folders-checklist.
- [ ] Chat mic on, then Record in notes: the chat button shows "cancelled" and notes records. Then the other way round: notes shows "cancelled" and the chat's text reaches the Talker. Closes: voice-notes.
- [ ] `modules.on voice_notes` with `voice_in` off turns `voice_in` on first. Closes: module-folders-checklist.

## 3. Temp UI (no mic, no agents' work needed)

- [ ] Paste a screenshot and send with no text: the bubble shows it and the Talker describes it. Paste one with typed text: both go. Closes: temp-ui-paste-image.
- [ ] Paste or snip, press × on the thumbnail, send text: no image goes out. Closes: temp-ui-paste-image, temp-ui-snip-send.
- [ ] Send a snip with typed text, and one with a spoken message: the image is on the sent bubble. Then read the launch log: one line per snip step. Closes: temp-ui-snip-send.
- [ ] Worker pane at the bottom, switch tabs, wait for new lines, switch back: still at the bottom. The same in the Talker pane. Closes: temp-ui-tab-scroll.
- [ ] Scroll up so a known line is mid-pane, switch away and back: that line is mid-pane again, in both panes, and once more after resizing the window. Closes: temp-ui-tab-scroll.
- [ ] Scrolled up in the Talker pane while another agent's dot changes: the pane doesn't jump. At the bottom, send a snip: still at the bottom once the thumbnail loads. Closes: temp-ui-tab-scroll.
- [ ] Drag the bar above the typing box: it grows and shrinks, never below one line, and stops at about 60 % of the window. Closes: temp-ui-box-resize.
- [ ] Send a message, switch tabs, refresh the window: the box keeps its height each time. Double-click the bar: back to one line. Closes: temp-ui-box-resize.
- [ ] With the mic on and a snip waiting: the live line and thumbnail sit between the bar and the box. Closes: temp-ui-box-resize.
- [ ] With the app window behind another: a finished task, a failed task, a question and a permission card each flash the taskbar icon; progress lines, replies and a task you cancelled don't. Closes: taskbar-flash.
- [ ] The `[Usage]` line shows no ~$ and reads "context … (last call), used … (incl. resent cache)"; the header and dropdown show tokens only. Closes: usage-tokens-only.
- [ ] Click through two or more agent tabs: the header's Worker, Talker and Used follow each tab. Closes: usage-tokens-only.

## 4. Tabs and helpers

- [ ] Press **+**, open a `helper` with no first task, Allow its card: the tab opens and takes the focus. Type a small task: it runs there, not under the Main Assistant. Closes: plus-agent-tab, multi-agent.
- [ ] Use the helper's tab once, then close it with × while you're on it: "Close this agent?" shows; you land on the Main Assistant's tab; the log says its Talker closed at once; both usage rows read "closed" and the total is unchanged. Closes: close-tab-ends-talker, closed-tab-moves-focus, agent-talkers (check 6), plus-agent-tab, code-review.
- [ ] Scroll up in a helper's tab, close it, reopen the same name: it starts at the bottom. Closes: temp-ui-tab-scroll.
- [ ] In Manual, have the Main Assistant launch two helpers under different names; Allow each: each gets its card and its own tab, and `hub.agents` lists both. Launch one under a taken name: refused, with a free name offered. Closes: agent-names.
- [ ] Launch a rezi helper: it finds the `rezi.*` items through the door. Closes: audit-code-fixes.
- [ ] Click a helper's tab with a **!**: the focus moves and its held card shows. Closes: multi-agent.
- [ ] In cv_agent's tab press the worker's Reset: its Worker number drops and the Main Assistant's doesn't. Press the Talker's Reset there: that tab's Talker number drops. In the Main Assistant's tab both buttons reset the main pair. Closes: helper-context-reset.
- [ ] Ask any tab "can you look over the files": it hands the work over, with no "I can't, but the agent can". Closes: you-means-the-pair.
- [ ] With a helper tab open (one in Auto, one with a question behind its **!**), ask the Talker for a restart: the confirm card comes first; after the relaunch its first message names where the work stands, the hand checks due, the helpers that were open, that everyone is back in Manual, and the waiting question. Closes: restart-note-complete, core-and-hub-definition, code-review.
- [ ] Note "all agents used", reload `task_agents` (your yes), send a message: the total doesn't drop. Run a task with an Explore sub-agent making several tool calls: its row is far larger than one context. Closes: usage-tokens-only.

## 5. Permissions and modes

- [ ] Open the Grants screen: it lists the saved grants. Revoke the job agent's grant: `job_search` turns off and asks again when turned on. Closes: agent-permissions, job-agent.
- [ ] Turn on `task_agents`: its access card shows the review's notes or "not reviewed". Closes: core-and-hub-definition.
- [ ] Answer one access card in the app, and one by telling the Talker "allow" or "deny". Tell the Talker "switch to Manual". Closes: code-review, agent-talk-and-questions.
- [ ] In Manual, have the job agent message cv_agent: the card has Allow once, Always allow, Deny. Pick Always: the next message has no card. Revoke it: it asks again. Closes: agent-talk-and-questions (check 3).
- [ ] Relaunch between an agent's question and your answer: the answer still finds its job. The tabs show active or idle, never "busy". Closes: agent-talk-and-questions (checks 5 and 7).
- [ ] In the job agent's tab press Auto: its button shows Auto, the Main Assistant's tab is unchanged, and the job agent stops asking. Switch back to Manual: the cards return. Closes: per-agent-auto-button, auto-skips-cards.
- [ ] With an agent in Auto, have it message an agent that isn't its child: no card, nothing saved. Closes: auto-skips-cards.
- [ ] Give the Main Assistant a task that starts a helper: it takes a new task while waiting, and the helper's end resumes the same task. End a turn with a card open: the task ends waiting and your answer resumes it. Closes: auto-skips-cards.
- [ ] Ask the Main Assistant for `modules.reload echo_orchestrator`: a confirm card shows in Auto too, and Deny runs nothing. Closes: core-and-hub-definition.
- [ ] Grant an idle agent an extra item already on its list: it has the access at once. Have an agent ask with `permissions.request`: a card shows, and Allow grants it on the spot. Have an agent open a snip: no card. Closes: live-agent-grants.
- [ ] The five checks in live-permission-mode.md (that note has no row in the table today). Closes: live-permission-mode.

## 6. Core and modules

- [ ] Ask the Talker "which modules are there?": it calls `list_modules` and names them plus `core`; the core line names docs, remove and `permissions.*`. Closes: module-system (test 3), audit-code-fixes.
- [ ] The Main Assistant's first session lists the modules through the door. In Manual, a worker's `use_item` call shows a card; `list_modules` and `show_menu` don't. Closes: core-and-hub-definition, module-system (test 4).
- [ ] Reload `agent_hub` (no task open) and `main_assistant` (from the Talker): both end `active`. Closes: module-system (test 5).
- [ ] `modules.off voice_in` with `voice_notes` on: it works, and the reply says voice_notes stays on. `modules.on voice_in`: it comes back. Closes: manual-off-never-refused.
- [ ] Call a tool of a module that is off: the answer says it "isn't on", and the agent asks you before turning it on. Closes: manual-off-never-refused.
- [ ] With `html_viewer` off, ask the Talker to SHOW a page, and click **Open in viewer** on a path in the chat: each turns the viewer on, opens the page and brings the window to the front. Closes: viewer-start-on-use, module-folders-checklist.
- [ ] SHOW a page from a task and from the Talker, with and without a quote. Reload `html_viewer` once: the viewer is handed over or restarted. Closes: code-review.
- [ ] Open a built docs page in the viewer, change a word, save: the note says "also written to `<file>.md`" and the `.md` has the change. Change a repeated table cell: a warning lists it as not written back. Closes: markdown-write-back.
- [ ] `generated/modules.json`, `directory.json` and `dependencies.json` exist and change when a module goes on or off. `config/permissions.toml` holds your old grants. Closes: module-folders-checklist.
- [ ] A `job.search` note starts `[job_search]`. Ask cv_agent whether it sees the repo's CLAUDE.md: it shouldn't. Closes: core-and-hub-definition.
- [ ] Then delete the old folders the module-folders checklist lists (`C:\Jobs\CV_Module`, the copied parts of `C:\Jobs\CV`, `data/permissions.toml`, the two old memory keys). Closes: module-folders-checklist, cv-agent-folders.
- [ ] After the restart, start one task each on the Main Assistant, job_search_agent and cv_agent: the first line of each one's log in the launch folder (`"subtype": "init"`) names `claude-opus-5-5`; the Talkers' logs still name `claude-sonnet-5-5`. Closes: workers-on-opus.
- [ ] After ten minutes of normal work, the 5-hour meter has risen more slowly than on 2026-12-09 (0% to 23% in nine minutes). Closes: workers-on-opus.

## 7. The cv module and the CV Tool

- [ ] `cv.open_tool` opens the CV Tool; the cv menu has `cv.tool_draft` and `cv.tool_internal_round`. Closes: handoff-2389decf, module-folders-checklist.
- [ ] In the CV Tool, "modular" and "sim-to-real" are not flagged "not on your CVs". With an Internal job, run `cv.tool_draft` with `apply`, then `cv.tool_internal_round`: the score and missing keywords show with no agent. Closes: handoff-2389decf, cv-uses-cv-tool.
- [ ] Type on cv_agent's tab: the message reaches its live task. Closes: handoff-2389decf.
- [ ] Have the job agent call `cv.open_tool`: refused. Try a 6th score round in the CV Tool: refused. Closes: cv-path-hardening.
- [ ] After a restart, the cv menu has no `cv.build`, `cv.compare` or `cv.report`, and a cv job from the job tab still reaches Submit. Closes: leaner-tests.
- [ ] Pick Rezi and press "Send JD and CV to Rezi" while cv_agent is in a turn: it gets one message after the turn and doesn't ask again; the panel's hint says the click counts as your yes. Closes: cv-rezi-click-signal.
- [ ] On your next real job: cv_agent ends with status "ready" before your Submit, with no question. After your Submit, its next turn carries the `[cv]` line, and the job agent is woken once. Closes: cv-submit-notice, job-cv-finish-event.
- [ ] Let the job agent finish a job: its task reports done with no `HANDOFF:`. After a "handed off 3 times" question, answer yes: it continues in a fresh session and doesn't ask again at the next handoff. Closes: handoff-repeat-fix.

## 8. Chrome agents

- [ ] Run a Chrome task past a handoff: progress reads "Handed off in place, context compacted", and the agent still reaches its tab. Closes: chrome-tab-after-reset.
- [ ] Finish a Chrome task: only the tabs you should act on stay open. Cancel one: its tabs stay. Closes: chrome-tabs-close.
- [ ] Close the two example.com spike tabs by hand. Closes: chrome-tab-after-reset.

## 9. Today's six cycles (after one app restart)

Everything below was built on 2026-11-14 and needs one restart to load (the core and the contracts changed).

- [ ] Start a task, close the app's window mid-task, start the app again: the Talker says the task was open when the app stopped. Closes: state-survives-restart.
- [ ] Send an agent a message while it is busy and restart before it is delivered: it arrives after the restart. Closes: state-survives-restart.
- [ ] After a restart, ask "what ran earlier?": the finished tasks from before are listed. Closes: state-survives-restart.
- [ ] Ask the Main Assistant to change a module and load it: it calls `modules.reload`, a confirm card shows (in Auto too), and Deny runs nothing. Closes: control-by-tool-call.
- [ ] With a card open, let a task finish so the Talker gets a turn of its own: the card stays open. Then say "allow": it closes. Closes: control-by-tool-call.
- [ ] In Auto, ask an agent to run `git -C . push`: refused. Closes: control-by-tool-call.
- [ ] Run two tasks, one that ends done and one you cancel: `tasks.jsonl` in the launch's log folder has a line for each, with tokens and the right ending. Closes: task-records-and-traces.
- [ ] Set `[core] trace = true`, restart, run one tool call across two modules: the lines in `trace.jsonl` share a correlation id. Closes: task-records-and-traces.
- [ ] Ask an agent for `modules.stats`: it lists the counters. Closes: task-records-and-traces.
- [ ] Put `contracts = 99` in one add-on's `module.toml` and start the app: that module is left off with the message, everything else starts. Take the line out again. Closes: contract-versions.

## Checks that were dropped, and why

- **cv-path-hardening, checks 2 and 3:** cv now starts cv_agent itself, and "told once after Submit" is the named event in job-cv-finish-event.
- **module-system, test 6** ("turning voice_in off is refused"): reversed by manual-off-never-refused; sitting 6 checks the new behaviour.
- **manual-off-never-refused's own cv and job_search checks:** job_search no longer needs cv; sitting 6 uses the voice pair.
- **auto-skips-cards, "a reload runs at once in Auto":** reload, add, remove and the restart now ask in Auto too; sitting 5 checks that.
- **handoff-2389decf, check 1** (a stale task id): moot after later restarts.
