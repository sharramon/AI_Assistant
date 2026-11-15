# job_search: architecture

## Interface

| | |
|---|---|
| Tools | `job.search(days)`: answers at once; the result reaches the caller as an [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) at its next turn (a command the Hub handles; the line reads `[job_search] …`, labelled with the sending module). A **stub** today: the notice says the runner isn't built (`SEARCH_STUB`). `job.open_ui()`: opens the job UI in its own window on the Tracker, every time: starts the server first if it isn't answering, closes the job UI window already open, then opens a fresh one, so there's only ever one; gives `{url, launched, window}`, or `not_available` if it can't start. `job.tailor_cv(company, role, base_cv, jd_text or jd_file, …)`, only for the job agent (anyone else: `not_available`): answers at once (`TAILOR_STARTED`); in the background (`_tailor`) it turns cv on (`ActivateModule`; if cv_agent's card is open it waits for `ModuleStateChanged` active, or a Deny in `PermissionChanged`, up to `cv_wait`), sends `cv.task` with `for_agent` = its agent, and tells the agent with one `DeliverMessage`: the job was taken (`cv_taken_text`), or cv couldn't come on or refused the job, ask the user whether to use the base PDF untailored (`cv_untailored_text`) ([on-demand chaining](../../../../../docs/architecture/modules.md#dependencies)) |
| Handles | nothing: the agent is called through `ITaskAgent`, the menu through `InvokeTool` |
| Calls | [`ctx.permissions.request_set`](../../../../../docs/api/modules.md#modulecontextpermissions) on start (through [`request_access`](../../../../../docs/api/infra.md#agent_access), in `AgentKit.open`); [`ReportTask`](../../../../../docs/api/agents.md#reporttask); [`DeliverMessage`](../../../../../docs/api/agents.md#delivermessage) to its own agent (cv's events, `job.tailor_cv`'s outcome; `sender="job_search"`); [`ActivateModule`](../../../../../docs/api/control.md#activatemodule)`("cv")` and `InvokeTool` with `cv.task` (`job.tailor_cv`); [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) (`job.search`'s result, a command the Hub handles); the [Hub's menu](../../../../../docs/api/agents.md#the-hubs-menu) through the core's door, as `job_search_agent`; [`IAgentNames`](../../../../../docs/api/agents.md#iagentnames), the core's Callers (`ProfileAgent` claims the id on start, releases it on stop) |
| Publishes | [`AgentActivity`](../../../../../docs/api/agents.md#agentactivity), [`AgentStateChanged`](../../../../../docs/api/agents.md#agentstatechanged), [`SessionUsage`](../../../../../docs/api/agents.md#sessionusage), [`PermissionModeChanged`](../../../../../docs/api/agents.md#permissionmodechanged) |
| Listens to | `ModuleStateChanged` and `PermissionChanged` (cv's state and cv's grant, for `job.tailor_cv`'s wait; `_on_cv_state`, `_on_cv_grant`). The job agent's reset is the `ResetRequested` command, which the Hub handles by calling its `ITaskAgent.reset`. cv's named events ([`ModuleEvent`](../../../../../docs/api/messaging.md#moduleevent), `listens_named`) `cv.job_finished` and `cv.job_submitted`, subscribed in `init` with `ctx.subscribe_named` (matched by name, so cv may be off then): one whose `reply_to` is its agent becomes one `DeliverMessage` waking it (`_on_cv`; `cv_finished_text`: the job, the folder, cv's one-line summary, "update this job's row in the tracker", `cv.read_result task_id=…`; `cv_submitted_text`: cv's summary, the folder, the tracker row, carry on). The agent updates the tracker; the module writes nothing into the job project. An event published while job_search is off or reloading, or across an app restart, is lost (the bus keeps nothing); that's accepted, with no fallback ([decisions](../../../../../docs/architecture/decisions.md#decided)) |

## Owns and launches

```mermaid
classDiagram
    direction LR
    class JobSearchModule {
        module.py
        +open_ui() job.open_ui
        +search(days) job.search
        +tailor_cv(company, role, base_cv, ...) job.tailor_cv
        +busy() str
        +export_state() ui
        -_tailor(args)
        -_cv_on() str
        -_on_cv(ModuleEvent)
        -_on_cv_state(ModuleStateChanged)
        -_on_cv_grant(PermissionChanged)
        -_search(days, caller)
    }
    class AgentKit {
        infra/agent_kit.py
        +open(agent_id, config, prompt, subject, reason)
        +follow_grant(agent_id, config)
        +busy()
        +stop()
    }
    class ProfileAgent {
        infra/profile_agent.py
        the job agent, job_search_agent
        JOB_PROMPT
    }
    class JobUi {
        ui.py
        +url
        +running() bool
        +open() dict
        +export() dict
        +stop()
    }
    class CompanionHandover {
        in app_kit
    }
    class CvWait {
        module.py
        changed, state, starts, denied
    }
    class job_config {
        <<function>>
        workspace, documents, data_folder
    }
    class copy_job_data {
        <<function>>
        data folder's first use
    }
    class ui_settings {
        <<function>>
        in ui.py
        script, python, port, page
    }
    JobSearchModule *-- AgentKit
    AgentKit o-- ProfileAgent
    JobSearchModule *-- JobUi
    JobUi *-- CompanionHandover
    JobSearchModule ..> CvWait : one per job.tailor_cv
    JobSearchModule ..> job_config : init
    JobSearchModule ..> copy_job_data : init
    JobSearchModule ..> ui_settings : init
```

In the diagram, `CvWait` is the code's `_CvWait`: the leading underscore is left out of a class's name there.

```mermaid
sequenceDiagram
    participant A as job_search_agent
    participant J as JobSearchModule
    participant C as core
    participant H as Agent Hub
    participant V as cv
    A->>J: job.tailor_cv(company, role, base_cv, jd_text) through the door
    J-->>A: TAILOR_STARTED (answers at once)
    J->>C: ActivateModule("cv")
    opt cv_agent's access card is open (Manual)
        C-->>J: ModuleStateChanged(cv active), or PermissionChanged with nothing granted, up to cv_wait
    end
    J->>V: InvokeTool cv.task (for_agent = job_search_agent)
    V->>H: StartTask(cv_agent, parent: the agent's open task, tell_parent false)
    J->>H: DeliverMessage(job_search_agent, cv_taken_text or cv_untailored_text)
    H->>A: the message, never into a turn
    V-->>J: cv.job_finished (reply_to = job_search_agent)
    J->>H: DeliverMessage(job_search_agent, cv_finished_text)
    V-->>J: cv.job_submitted (your Submit in the CV Tool)
    J->>H: DeliverMessage(job_search_agent, cv_submitted_text)
```

- **Its access, asked for on start:** `start` asks for the whole list in one request (`AgentKit.open`, which uses `request_access`, subject `job_search_agent`). If the saved grant matches the list, the agent is built at once. Otherwise a card opens and the start ends with `AccessPending`, so the module stays off; your Allow turns it on. A denied card leaves it off. The agent is built from the config cut down to what you allowed, and anything outside it asks with a normal card.
- **Grants live:** `AgentKit.follow_grant` listens to `PermissionChanged` for its subject ([`watch_grant`](../../../../../docs/api/infra.md#agent_access)) and calls `ProfileAgent.set_access`, so a widened grant reaches it with no off and on (an idle open session restarts once; a busy one at its next session). The agent may ask for more itself with `permissions.request`, and reads your snips with no card.
- **One [`ProfileAgent`](../../../../../docs/api/infra.md#profileagent)** with the job prompt (`JOB_PROMPT`): one job per session; `HANDOFF:` instead of the project's `handoff.ps1`; never submit or send (the user submits); confirm before any search. Its `claude` process starts on its first task, a fresh one per task, in Manual.
- **Its workspace:** `job_config` resolves it: your `data_folder` when set, else `workspace` (default the module's own `workspace/`). `documents`, when set, joins `write_dirs`. See [the job project](job-project.md).
- **Chrome:** `chrome = true` starts its session with `--chrome` (the Claude in Chrome tools).
- **Background work:** each `job.search` and each `job.tailor_cv` is a background task, cancelled on stop. A reload waits while the agent has a task or one of these runs (`busy`).
- **The job UI** (`ui.py`: `JobUi`): the job project's `Recruiters/scripts/job_ui.py` in the module's workspace, a local server at `127.0.0.1:8781` with the Tracker, Job stack, Live search and Keywords pages. `job.open_ui` launches it the way `cv.open_tool` launches the CV Tool, through [`CompanionHandover`](../../../../../docs/api/app_kit.md#companionapp), but by its command line (the `ui` section's Python, `-I`, the script, plus `--port` and `--no-browser`), because it's another project's script with no JSON ping and no quit call: its ping is any 200 from `/tracker`, and the module's stop ends the server only if this module launched it (one you started yourself stays). The module opens the window itself, an Edge app window on its own profile (`window_profile("job_ui")`), whether it launched the server now or found it running. Each call first closes the window on that profile ([`close_app_windows`](../../../../../docs/api/app_kit.md#window): that window and nothing else; none open, nothing to close), then opens a fresh one ([`open_app_window`](../../../../../docs/api/app_kit.md#window)), so there's only ever one job UI window. It's always its own window, never a tab: without Edge, `job.open_ui` answers `not_available` instead of `open_app_window`'s browser-tab fallback, and the server always runs with `--no-browser`, so it opens no tab or window of its own. A job UI started by hand outside the app opens its own browser window, which isn't on that profile, so `job.open_ui` can't close it. A reload hands the running server to the new copy (`export_state`). Items that read or update the Tracker may follow.
- **"Open the UI" means `job.open_ui`:** one line, `UI_SHORTCUT` in `module.py`, is in the job agent's prompt and in its default description. The tab's Talker reads that description in its prompt ("{agent}'s job: …"), and so does `hub.agents`. So "open the UI" or "open the job UI" means calling `job.open_ui` straight away, with no searching for a tool and no looking in the folder. The Talker calls it itself when it has the door; without the door it hands the request to the agent.

## Planned

- The real `job.search` runner (the project's `sweep.py` with JobRadar's Python, 10 to 15 minutes), replacing the stub.
