# Archive

Finished change notes: done, with nothing waiting on you. They stay as a record of what was asked, decided and built; the design itself lives in the permanent docs. Active notes are on the [Next steps](../README.md#pending-changes) page.

Archived 2026-11-04; 14 more on 2026-11-14, finished or superseded (a superseded note's row says what replaced it).

| Change | Date | What it did |
|--------|------|-------------|
| [Logs button](logs-button.md) | 2026-10-26 | A Logs button opens the launch's log folder in Explorer. |
| [Logs per session](session-logs.md) | 2026-10-26 | One log folder per launch, named by start time and a theme of the first question. |
| [No logs until the first message](logs-after-first-message.md) | 2026-10-26 | No log folder until the first message and its theme exist. |
| [Permission requests in the app](permission-requests.md) | 2026-10-26 | The worker asks you in the app (buttons or the Talker); allow once, deny after 10 minutes. |
| [Permission requests on the Talker side](permission-on-talker-side.md) | 2026-10-26 | The worker's permission requests show on the Talker's side, not the worker's. |
| [Permissions handler](permissions-handler.md) | 2026-10-26 | Superseded: a per-module permissions handler; replaced by agent-permissions (the handler in the core) and the 2026-11-13 piping rebuild (the Callers port, one gate). |
| [Relaunch opens one fresh window](relaunch-keeps-window.md) | 2026-10-26 | A relaunch closes the old window and opens exactly one new one, on its own Edge profile. |
| [Worker gets full access](worker-access.md) | 2026-10-26 | The Main Assistant reads all the docs and edits every file, like Claude Code. |
| [Base HTML viewer](base-html-viewer.md) | 2026-10-27 | View and edit HTML in tabs, with undo; chat-opened HTML goes to the viewer. |
| [HTML viewer as its own app](viewer-own-app.md) | 2026-10-27 | The viewer is its own app, launched by the main app, with two-way hooks. |
| [Highlight for viewer](highlight-for-viewer.md) | 2026-10-27 | The AI opens a page in the viewer and highlights the part it means. |
| [Leaner worker: smaller contexts, fewer calls](leaner-worker.md) | 2026-10-27 | A fresh worker session per task, handoffs, a debugger subagent, peeks without interrupts. |
| [Snip for viewer](snip-for-viewer.md) | 2026-10-27 | Snip part of a viewer page; the image goes to the Talker. |
| [Blue highlight in the HTML viewer](blue-highlight.md) | 2026-10-28 | The viewer's highlight is blue, readable in the dark theme. |
| [Open in viewer brings the viewer to the front](viewer-to-front.md) | 2026-10-28 | Opening a page brings the viewer window to the front. |
| [Usage meters: context now and usage so far](usage-meters.md) | 2026-10-28 | Context size now and tokens and ~$ so far, for the Talker and the worker. |
| [Permission mode button (Manual / Auto)](permission-mode-button.md) | 2026-11-02 | A button switches the Main Assistant between Manual and Auto; `git push` stays blocked. |
| [Permissions stand-in (`ctx.permissions`)](permissions-stand-in.md) | 2026-11-02 | `ctx.permissions` with `has` and `request`: allows and logs until the real handler exists. |
| [Reusable parts as a core principle](reusable-parts.md) | 2026-11-02 | Principle 13, `app_kit`, `agent_tags` and the `ctx.permissions` stand-in; the voice build carries on in voice in. |
| [Handoff: voice layers and whisper](handoff-1c0ac7ff.md) | 2026-11-03 | The build handoff for the voice layers and whisper; finished. |
| [Handoff: voice two passes](handoff-voice-two-pass.md) | 2026-11-03 | The build handoff for the two passes; finished. |
| [Hot-loading of main-app modules](hot-load-modules.md) | 2026-11-03 | Reload a module's code while the app runs (`RELOAD:`), with the busy wait and the voice handover. |
| [Mic clear button](mic-clear-button.md) | 2026-11-03 | The ✕ throws away what the mic heard, sends nothing, and keeps listening. |
| [Restart with reset instructions](restart.md) | 2026-11-03 | A restart closes and reopens the app, with the worker's reset instructions as the first input. |
| [Spoken input reaches the Talker marked as spoken](voice-input-to-talker.md) | 2026-11-03 | Voice input reaches the Talker prefixed `[Spoken]`. |
| [Voice in: contracts (step 1)](voice-contracts.md) | 2026-11-03 | The voice commands, events and the service protocol's messages. |
| [Voice in: the temp UI's mic button (step 4)](voice-temp-ui.md) | 2026-11-03 | The temp UI's mic button and live-text line. |
| [Voice in: the voice service app (step 2)](voice-service.md) | 2026-11-03 | The `voice_service` app with the mic and the Zipformer engine. |
| [Voice in: the voice_in module (step 3)](voice-in-module.md) | 2026-11-03 | The thin `voice_in` module, with the mic-drop wait and the health check. |
| [Worker batching reminder](worker-batching-reminder.md) | 2026-11-03 | The worker is reminded when it edits a file it already edited in the task. |
| [Worker context reminder at 150k](worker-context-reminder.md) | 2026-11-03 | Past 150k the worker is reminded to find a reset point and hand off. |
| [The Main Assistant's session starts without the module door](door-at-session-start.md) | 2026-11-05 | Superseded: a session restart once the door was up; replaced by restructuring R4 (the core hosts the door, up before any module). |
| [Usage tallies for all agents](usage-tallies.md) | 2026-11-05 | Superseded: per-agent token and ~$ tallies; replaced by usage-tokens-only (tokens only, no ~$). |
| [Self-contained modules, like downloadable extensions](module-self-contained.md) | 2026-11-06 | Superseded: each module in its own folder; replaced by the module-folders plan (the module-folders checklist) and restructuring steps 4 and 6. |
| [The cv module at a glance](cv-module-flow.md) | 2026-11-09 | Superseded: a picture of the cv module on 2026-11-09; replaced by the cv module's overview page (`src/assistant/modules/cv/docs/README.md`). |
| [cv agent: everything in one folder](cv-agent-folders.md) | 2026-11-09 | Superseded: cv_agent's folder outside the repo; replaced by the module-folders plan (`modules/cv/workspace/`). |
| [cv module: PDF in, PDF out](cv-pdf-only.md) | 2026-11-09 | The cv module takes the base CV as a PDF and gives a PDF back; an `.odt` is refused everywhere. |
| [The Submit reaches the job agent by itself, and is never refused](cv-submit-delivers.md) | 2026-11-10 | The cv module watches the CV Tool's Submit and tells the job agent itself; a Submit is never refused. |
| [Handoff: personal-data cleanup and module docs into modules](handoff-privacy-cleanup.md) | 2026-11-12 | The build handoff for the placeholders, the `.gitignore` and each module's own docs folder; finished. |
| [Named module events](named-module-events.md) | 2026-11-12 | Any module raises and hears custom events (`ModuleEvent`, `publish_named`, `subscribe_named`). |
| [Agents and the repo's CLAUDE.md: options](agent-claude-md-options.md) | 2026-11-13 | Superseded: options for keeping the repo's CLAUDE.md out of module agents; replaced by the restructuring's module layout step 1 (`repo_claude_md = false`, the developer rules) and step 2 (`data_folder`). |
| [Handoff: job UI output folder, privacy paths, cv packages](handoff-93bcbd29.md) | 2026-11-13 | The build handoff for the output folder, the privacy paths and cv's packages; finished. |
| [Module folders: what was promised, what was done](module-folders-audit.md) | 2026-11-13 | Superseded: the audit of the module-folders plan; replaced by the module-folders checklist, which holds its safeguards and built the missing items. |
| [Module folders: where each module and agent lives](module-folders-launch-check.md) | 2026-11-13 | Superseded: a read-only check before the restart; replaced by restructuring step 4 (`repo_claude_md`, `data_folder`) and job-cv-start-order (when cv starts). |
