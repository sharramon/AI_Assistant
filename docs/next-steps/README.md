# Next steps

What we're working on now. This page changes as the work moves on.

## Where we are

**Decided earlier:**
- **Agent Hub** ([agents](../architecture/agents.md)): one module coordinating a Talker, a Main Assistant, and later subagents. Not an AI, not part of the core, launches nothing.
- **Two terminals for now:** terminal 1 to talk to the Talker, terminal 2 view-only on the Main Assistant. The chat window comes later as nicer UX for the same thing.
- **Modules own their resources** and start expensive things (a `claude` process, a model, a window) lazily.
- [Runtime module control](../architecture/core.md#runtime-module-control) is built (`ListModules`, `ActivateModule`, `DeactivateModule`).
- **Interfaces by inheritance, functionality by composition** ([principle 12](../architecture/principles.md)), with the `I` prefix for `Contract` subclasses only.
- **Subscription terms** (checked): runs on your subscription (personal use, official unmodified `claude` binary). Revisit subscription vs API key when the Hub becomes an always-on service. Sources: [Consumer Terms](https://www.anthropic.com/legal/consumer-terms) §3, [Claude Code legal page](https://code.claude.com/docs/en/legal-and-compliance).

**Done 2026-10-22:**
- **The task-agent design** is written: [agents](../architecture/agents.md#task-agents) and the [Agents API page](../api/agents.md) (planned). `message` = typing into Claude Code while it works (interrupt, quick reply, continue unless you meant stop or pause; the Talker infers which). `cancel` = Esc. Minimal Hub in v1. `AgentInfo` has `busy` and `working`, with `ListAgents` and `AgentStateChanged` for UIs.
- **The spike is done** and confirmed the design: interrupt → reply → continue works, and a session survives a cancel with its memory. Details on the [spike page](../agents/spike.md#findings). The relay script was never built.
- **CI:** GitHub Actions runs the tests on Windows and Linux, `ruff`, and checks that `docs/html` matches the Markdown. See [Testing and CI](#testing-and-ci).

## Done: the two-terminal setup (2026-10-25)

The [Agent runtime](../agents/runtime.md) is built and runs: `.\.venv\Scripts\python -m assistant` starts both `claude` sessions and opens the [temp UI](../agents/runtime.md#temp-ui) (Main Assistant left, Talker right) in its own window. Transcripts of both sessions go to `talker.jsonl` and `main_assistant.jsonl` in the launch's [log folder](../architecture/core.md#logging). Tested end to end (hand off, work, "done" notice, file in `workspace/`) and by `tests/test_agents.py`, which runs against `tests/fake_claude.py`.

**Known issues:**
- **Exit crash with piped stdin:** typing `exit` when stdin is a pipe (not a console) ends with "Fatal Python error … stdin … daemon threads". `console_io`'s stdin thread holds the stdin lock at shutdown. It also happened before the agents were added.
- **Interrupt and NEED untried with the real agents:** the fake-`claude` tests cover them; try a mid-task question, pause, and cancel by hand.
- **The Talker's working directory** is the app's, so it loads this project's `CLAUDE.md`. Set `[modules.talker] cwd` to a neutral folder if that slows it down.
- **The Talker invented facts** (that the worker could read the repo, that it had "granted" access, a permission prompt to approve). Its prompt now lists the facts about the system and forbids going beyond them; watch whether that holds.

## Pending changes

Changes you asked for, each with a note written before anything is built ([`app-update`](../../.claude/skills/app-update/SKILL.md) skill). Statuses: **proposed** · **approved** · **building** · **built (waiting on you)** · **done**. A note that is done with nothing waiting on you moves to the [archive](archive/README.md).

- **One restart is waiting (2026-11-14).** The four builds of 2026-11-14 (sitting 9) changed the core and the contracts, so they load with the next start of the app. Everything older was loaded by the launch of 2026-11-13 23:52 or a reload since.
- **One list of hand checks.** Every check you still owe is on [the hand-check list](hand-checks.md), merged into nine sittings. Results are written there, pass or fail, and a note is archived when its lines are ticked.
- **Small changes skip this table.** A change inside one module gets a line on that module's page and a commit, no note ([`app-update`](../../.claude/skills/app-update/SKILL.md)).

### Building

| Change | What's left | Date |
|--------|-------------|------|
| [A question is just context: nothing queued, nothing held open](questions-just-context.md) | Approved 2026-12-08 with both decisions (a waiting result starts a new task; built despite the cap). Built 2026-12-08 (1100 tests pass, ruff clean); waits on a restart, then the hand check. Supersedes the two question notes below | 2026-12-08 |
| [Workers start on Opus 5.5 until further notice (temporary)](workers-on-opus.md) | Built 2026-12-09: one constant in `infra/agent_profile.py`. Waits on an app restart (2026-12-09), then the hand check | 2026-12-09 |

### Waiting on your hand check

Built and loaded. The sitting numbers are the sections of [the hand-check list](hand-checks.md): 1 the job and cv smoke test, 2 voice, 3 temp UI, 4 tabs and helpers, 5 permissions and modes, 6 core and modules, 7 cv and the CV Tool, 8 Chrome agents.

| Change | Sitting | Also open | Date |
|--------|---------|-----------|------|
| [Leaner tests: a faster suite, the old one-page cv path retired, cleanup that runs by itself](leaner-tests.md) | 7 | Built 2026-12-08, despite the cap (your word). Needs a restart to drop `cv.build`, `cv.compare` and `cv.report` from the running app. `voice_in` and `html_viewer` tests are still slow | 2026-12-08 |
| [The Agent Hub's state survives a restart](state-survives-restart.md) | 9 | Needs the restart. A store port in the core (`ctx.store`), the Hub its first user | 2026-11-14 |
| [Control goes through tool calls, and prompt-only rules are named](control-by-tool-call.md) | 9 | Needs the restart. `RELOAD:` / `ADD_MODULE:` lines gone, card answers only on your turn, `git push` blocked anywhere in a command | 2026-11-14 |
| [A record per task, a trace per launch, and a replay set](task-records-and-traces.md) | 9 | Needs the restart. `task_records` is marked core, not add-on (see the decisions page) | 2026-11-14 |
| [A version on the contracts and on saved files](contract-versions.md) | 9 | Needs the restart | 2026-11-14 |
| [Closing the open work, and keeping it closed](closing-open-work.md) | 1 to 8 | Done apart from the sittings themselves; I could not run mine (the browser extension was not connected) | 2026-11-14 |
| [cv result fixes: an empty tool pick, and a clearer "no valid CV_RESULT"](cv-result-fixes.md) | 1 | | 2026-11-14 |
| [Smoke test: job_search brings up cv when it needs a CV](smoke-test-job-cv.md) | 1 | Ran twice in Auto on 2026-11-14; the Manual run with cards and a Deny is left. `modules.off` on a failed module isn't fixed | 2026-11-13 |
| [job_search turns cv on only when its agent needs a CV](job-cv-start-order.md) | 1 | | 2026-11-13 |
| [Job ↔ cv: module-to-module through named events](job-cv-finish-event.md) | 1, 7 | Why a bare `base_cv` file name is refused | 2026-11-12 |
| [Small code fixes from the architecture docs audit](audit-code-fixes.md) | 4, 6 | | 2026-11-13 |
| [Turning a module off by hand is never refused](manual-off-never-refused.md) | 6 | | 2026-11-13 |
| [Core, Agent Hub and modules: a definition to approve](core-and-hub-definition.md) | 4, 5, 6 | Built 2026-11-13 ([checklist](restructuring-checklist.md)). Open by design: the mic's request only logs (G13), the Talker's ALLOW / DENY tags (G17), step 7 | 2026-11-13 |
| [Module folders: the checklist](module-folders-checklist.md) | 1, 2, 6, 7 | Deleting the old folders it lists, after the checks | 2026-11-13 |
| [An agent in Auto gets no permission cards: one check at the gate](auto-skips-cards.md) | 5 | `talker/restart.py`'s `ASKED` doesn't list `WAIT` | 2026-11-13 |
| ["You" means the Talker and its worker together](you-means-the-pair.md) | 4 | | 2026-11-10 |
| [Agents talk to each other freely, and a question never makes an agent busy](agent-talk-and-questions.md) | 5 | Checks 1, 2, 4 and 6 passed | 2026-11-10 |
| [cv_agent hears about the Submit, without being woken; the font floor back to 9 pt](cv-submit-notice.md) | 7 | A rule file still says 10 pt | 2026-11-10 |
| [The "Send JD and CV to Rezi" click reaches cv_agent](cv-rezi-click-signal.md) | 7 | | 2026-11-10 |
| [A Chrome agent keeps its tab across a context reset](chrome-tab-after-reset.md) | 8 | | 2026-11-10 |
| [Close an agent's Chrome tabs when it's done with them](chrome-tabs-close.md) | 8 | | 2026-11-10 |
| [Flash the app's taskbar icon when an agent needs you](taskbar-flash.md) | 3 | | 2026-11-10 |
| [cv module: the CV Tool is its UI](cv-uses-cv-tool.md) | 7 | Closes with the handoff below | 2026-11-09 |
| [Handoff: cv one folder + CV Tool build](handoff-2389decf.md) | 7 | The cv manifest's one-line description | 2026-11-09 |
| [cv path: only cv.task for the job agent, a return address that survives a relaunch](cv-path-hardening.md) | 7 | Two of its four checks were overtaken | 2026-11-09 |
| [Handoff question stops repeating](handoff-repeat-fix.md) | 7 | | 2026-11-08 |
| [Code review: the code against our principles, and a cleanup plan](code-review.md) | 2, 4, 5, 6 | All 14 chunks built | 2026-11-08 |
| [The restart note says everything the next launch needs](restart-note-complete.md) | 4 | | 2026-11-08 |
| [Temp UI: drag the typing box taller or shorter](temp-ui-box-resize.md) | 3 | | 2026-11-08 |
| [Helpers' context reminder and reset](helper-context-reset.md) | 4 | | 2026-11-07 |
| [Usage: tokens only, clearer labels, two token fixes](usage-tokens-only.md) | 3, 4 | Whether `modelUsage` counts a sub-agent's every call | 2026-11-07 |
| [Closing a helper's tab ends its Talker at once; its usage row says "closed"](close-tab-ends-talker.md) | 4 | | 2026-11-06 |
| [Closing the tab you're in moves you to the Main Assistant's tab](closed-tab-moves-focus.md) | 4 | | 2026-11-06 |
| [Voice text goes to the tab you pressed stop in](voice-to-stop-tab.md) | 2 | | 2026-11-06 |
| [A new grant reaches a running agent without off and on](live-agent-grants.md) | 5 | A starting-Auto config key is unanswered | 2026-11-06 |
| [The Auto button sets the agent of the tab you're in](per-agent-auto-button.md) | 5 | | 2026-11-06 |
| [Auto / Manual applies at once](live-permission-mode.md) | 5 | Its five checks are in the note | 2026-11-08 |
| [Temp UI: switching tabs lands at the bottom, unless you'd scrolled up](temp-ui-tab-scroll.md) | 3, 4 | | 2026-11-06 |
| [Module system: one interface, a directory, menus everywhere](module-system.md) | 2, 6 | Tests 1, 2, 4 (Auto) and 6 passed on 2026-11-05 | 2026-11-05 |
| [Job agent: run the job project from the assistant](job-agent.md) | 5 | The real `job.search` runner is still a stub | 2026-11-05 |
| [Opening a page turns the viewer on](viewer-start-on-use.md) | 6 | | 2026-11-05 |
| [Temp UI: paste an image into the chat box](temp-ui-paste-image.md) | 3 | | 2026-11-05 |
| [Multi-agent: several task agents at once](multi-agent.md) | 4 | Its full check list is in [the handoff](handoff-99c9ff7c.md) | 2026-11-05 |
| [Task agents ask for their access when turned on](agent-permissions.md) | 5 | | 2026-11-05 |
| [Agent names: ids, named helpers, the duplicate check](agent-names.md) | 4 | | 2026-11-05 |
| [Temp UI: send a snip on its own, show it on the sent message, log every snip step](temp-ui-snip-send.md) | 3 | A snip sent alone passed on 2026-11-05 | 2026-11-05 |
| [Temp UI: a plus button to open your own agent tab](plus-agent-tab.md) | 4 | | 2026-11-05 |
| [Agent talkers: every tab a pair, its own Talker and worker](agent-talkers.md) | 4 | Checks 1 to 5 passed; check 6 is the close-tab check | 2026-11-05 |
| [Voice notes: a quick record-to-page module](voice-notes.md) | 2 | | 2026-11-04 |
| [Voice text cleanup (sentence case), then a hot-swap test](voice-text-cleanup.md) | 2 | | 2026-11-03 |
| [Voice: the layers in code, and whisper as a second engine](voice-layers-whisper.md) | 2 | | 2026-11-03 |
| [Voice: two passes (live text while you talk, whisper cleans it piece by piece)](voice-two-pass.md) | 2 | | 2026-11-03 |
| [Handoff: voice in](handoff-voice-in.md) | 2 | | 2026-11-03 |
| [Voice streamer: reusable parts](voice-reusable-parts.md) | 2 | Closes with the mic check | 2026-11-02 |
| [Voice in](voice-in.md) | 2 | Step 7 (a second engine and the comparison script) isn't built: see the decisions below | 2026-10-28 |
| [Viewer edits write back to the Markdown](markdown-write-back.md) | 6 | | 2026-10-27 |

### Waiting on your decision

Nothing is being built for these until you say.

| Change | The decision | Date |
|--------|--------------|------|
| [A reload never rolls back for an access card](reload-access-card-fix.md) | Proposed, step 1 of 2: questions 1, 2, 4 and 7 answered; 3 and 5 open (6, the cap, fell away 2026-12-09) | 2026-11-23 |
| [Nothing hangs, and the Talker always replies](no-hang-and-talker-replies.md) | Superseded by [questions-just-context](questions-just-context.md) (2026-12-08); to archive | 2026-11-23 |
| [A tab's Talker knows a question doesn't make its agent busy](talker-question-not-busy.md) | Superseded by [questions-just-context](questions-just-context.md) (2026-12-08); to archive | 2026-11-20 |
| [Docs that say what is true now](docs-true-now.md) | Built, with nothing to try by hand: read its As built section, then it is archived | 2026-11-14 |
| [A config folder outside the repo is protected like the repo's config/](outside-config-protected.md) | Built and loaded, with two automated tests and no hand check. Archive it? | 2026-11-13 |
| [A skill for the job and cv smoke test](job-cv-smoke-test-skill.md) | Your yes to the skill's name and to one line in CLAUDE.md | 2026-11-13 |
| [Module flow and piping: only the flowcharts](module-flow-and-piping.html) ([note](module-flow-and-piping-note.md)) and [module layouts](module-layouts.html) | Your look at the redrawn flowcharts (restructuring step 3), then whether the two original pages can go. Both layout steps on the module layouts page are built | 2026-11-13 |
| [Extensions like a marketplace: what's built, what's missing](extension-marketplace.md) | Whether it still stands: `[core] module_folders` now loads outside add-ons in the app's own process, which this note ruled out | 2026-11-07 |
| [Restarts that keep the agents running](restart-keep-agents.md) | Which design (C recommended) and its eight questions; its first step is a spike | 2026-11-06 |
| [Each agent's own Auto/Manual toggle, shown in the UI](per-agent-mode-toggle.md) | The per-tab part is built; close it, or keep it for an "all agents" switch | 2026-11-06 |
| [Voice in](voice-in.md), step 7 | Build the second engine and the comparison script, or drop the step now that whisper is the second pass | 2026-11-02 |

Finished and superseded notes are in the [archive](archive/README.md).

## Next: voice in, phase 1

The next thing to build. The design is [Voice](../../src/assistant/modules/voice_in/docs/voice-service.md), with the code-level design (threads, files, config, errors, the `voice_in` manifest and contracts) in its [Code design (phase 1)](../../src/assistant/modules/voice_in/docs/voice-service.md#code-design-phase-1) section, approved 2026-11-02. Follow `app-update` and `architecture-first`. Steps 1 to 4 are built. Step 6 is built: the `check` command and the unplug fixes. What's left of it is you speaking and unplugging a mic. Step 7, the engine comparison, is next. Where the build stands: [handoff](handoff-voice-in.md).

**The first version includes:** the shared `voice_service` app with the recorder, the receiver, and the Streaming Zipformer engine. It also includes the thin `voice_in` module, a mic button and a live-text line in the temp UI, one message to the Talker when the mic turns off, and latency per utterance in the log.

**Left out of it:** Silero VAD (not needed with a button), Ctrl+Space, the "didn't catch that" message, auto-restarting the service, `/ws/audio` for remote recorders, several listeners at once, and Nemotron (step 7).

**Before step 1:** the code steps of [Reusable parts](archive/reusable-parts.md#downstream-effects-in-order) (`app_kit` and the `ctx.permissions` stand-in, both built 2026-11-02), as revised in the [voice streamer note](voice-reusable-parts.md). Step 3 below then uses `CompanionApp` and `ctx.permissions` instead of copying `_ensure_running` and logging its own warning; step 2 uses `app_kit.load_layered`.

**Steps:**
1. ~~**Contracts:** `StartListening`, `StopListening`, `ListeningState`, `VoiceState`, `VoiceTranscript` in `src/assistant/contracts/voice.py`, and the protocol's messages in `src/voice_service/protocol.py`, with entries in the [Messaging API](../api/messaging.md#voice).~~ Done 2026-11-03 ([note](archive/voice-contracts.md)).
2. ~~**`src/voice_service/`** (doesn't import the assistant): the [files and classes](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-files-and-classes), [threads](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-threads-and-audio-flow), [config](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-config) (`config/voice_service.toml`), and [error handling](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice-service-errors) in the design. FastAPI + Uvicorn on `127.0.0.1:8767`, `/health`, `/quit`, `/ws/listen` per the [protocol](../../src/assistant/modules/voice_in/docs/voice-service.md#the-protocol); `SttEngine` / `SttStream` with `zipformer` and `fake`; `MicSource` and `FakeSource`; the `download` command. Runs alone with `python -m voice_service`.~~ Done 2026-11-03 ([note](archive/voice-service.md)): int8 Zipformer by default, the model downloaded outside the repo, checked on the model's test recordings.
3. ~~**`src/assistant/modules/voice_in/`:** per [the voice_in module](../../src/assistant/modules/voice_in/docs/voice-service.md#the-voice_in-module): launches the service through the shared `CompanionApp`, asks `ctx.permissions.request("microphone", ...)` on each start (the stand-in logs the warning), one WebSocket per mic session using `voice_service.protocol`, handles the two commands, publishes `VoiceState` and `VoiceTranscript`, and sends the final text as `InputReceived(source="voice")`. Off by default; `[modules.voice_in]` in `config/default.toml`, plus `core.command_timeouts.StartListening = 30`.~~ Done 2026-11-03 ([note](archive/voice-in-module.md)), with a wait for a dropped mic in the service (`mic_recovery_seconds`) and a `/health` check before reusing a running service.
4. ~~**`temp_ui`:** the mic button (shows *listening* or *failed*) and a grey live-text line above the input box; `dropped` as a drop symbol with a countdown from the `detail` and the word count of the last partial (added by step 3); `voice_in` in `enabled`.~~ Done 2026-11-03 ([note](archive/voice-temp-ui.md)).
5. ~~**`pyproject.toml`:** an optional `voice` extra (FastAPI, Uvicorn, sherpa-onnx, sounddevice, and `websockets` for `voice_in`'s client).~~ Done with step 2; CI installs it too.
6. **Tests and check:** the service with the `fake` engine and a fake recorder; `voice_in` against the real service app with its fake engine and fake mic (option A; built with step 3). No real mic or model in CI. Run `pytest` and `ruff`, then try it on your mic. That's the first real test of the latency targets. Update the docs (Voice: planned → built, the overview's Parts table, the [runtime](../agents/runtime.md) page) and rebuild.
7. **Next:** a Nemotron Speech Streaming EN 0.6B INT8 engine, and a comparison script on a folder of recordings with reference text (word error rate, latency, CPU per engine).

## Now: self-improvement

The [self-improvement plan](../agents/self-improvement.md): edits on a branch, tests on the new version, merge only when you're satisfied, CI/CD later.

1. ~~**Standing rules:** the Main Assistant reads the whole repo and writes `docs/` and `.claude/skills/`.~~ Done 2026-10-25.
2. ~~**Spike, then permission requests in the app**~~ ([note](archive/permission-requests.md)). Done 2026-10-26.
3. **Branch workflow** for `src/` edits, then CI/CD. Until then the worker edits the repo directly, with the [same access as Claude Code](archive/worker-access.md), and the [permission mode button](archive/permission-mode-button.md) (Manual / Auto, 2026-11-02) decides whether it asks.

**Also open:** the [UI handler](../architecture/decisions.md#open-decisions) design; the temp UI stands in until then. Voice in is next to build ([above](#next-voice-in-phase-1)); voice out after it.

## Testing and CI

- `pytest` runs the unit tests (fast, no `claude`). Tests that run a real `claude` process are marked `@pytest.mark.claude`, skipped by default and in CI; run them locally with `pytest -m claude`.
- Code that wraps `claude` is tested against fakes: a fake process replaying recorded events, a fake `ITaskAgent`.
- `ruff check src tests scripts` lints (config in `pyproject.toml`).
- **CI** (`.github/workflows/ci.yml`), on every push and pull request: tests on Windows and Linux (Python 3.12), then `ruff` and a docs check that fails if `docs/html` or `docs/html-next-steps` wasn't rebuilt after a Markdown change.
- Real `claude` calls stay out of CI: they'd need your login on GitHub's machines. Use an API key as a GitHub secret if that's ever wanted.
- No CD yet: nothing is deployed while it runs on your PC.
