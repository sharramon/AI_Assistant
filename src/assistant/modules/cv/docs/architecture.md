# cv: architecture

How the `cv` module works inside. What it is, the CV Tool flow and the 5 steps: [Overview](README.md). The CV Tool's code as built: [below](#the-cv-tool-code-as-built). Its menu: [Tools](tools.md).

## One module with its worker inside

- **One module, id `cv`**, holds everything it needs: the Rezi connection, the CV output side, and its worker.
- **Its worker, `cv_agent`**, is a `ProfileAgent` (a Claude session with its own access card), the way `job_search` bundles its agent. It runs the CV Tool's 5 steps and is the truth gate.
- **Its UI half, the CV Tool**, is its own app in the module's folder, `cv/app/cv_tool/`, launched and called by the module through `CompanionHandover` (`tool.py`), the way `html_viewer` runs its viewer.
- **Chrome only in the worker:** only this worker's session uses Chrome, only on app.rezi.ai, with your Rezi login, and only to read the Rezi Score, its categories and the matched and missing keywords. They are not menu items.
- **Jobs sent through the Hub:** the job module sends `cv.task` for its agent (its `job.tailor_cv`, which first turns cv on: [on-demand chaining](../../../../../docs/architecture/modules.md#dependencies)), and cv starts `cv_agent` on the job itself (`StartTask`, the caller's open task as parent; no coordinator in between). If `cv_agent` is busy on another job, `cv.task` says which job and who it's for; nothing is queued. cv tells the asker nothing by message: it publishes two named events, `cv.job_finished` when the worker's task ends and `cv.job_submitted` at your Submit, and the asker's module turns them into messages for its agent. The task's own result is read with `cv.read_result`. There is no separate tailor item on the rezi side of the menu.
- **Who may call what** (`[hand_off]` in `module.toml`, checked by `CallerMenu` through `CvModule.may_call` on every call; the core sets the caller, so it can't be faked): `cv.task` and `cv.read_result` only for `hand_off.callers` (the job agent and the Main Assistant) and `hand_off.modules` (`job_search`: a module sending for one of its agents; `for_agent` is then required and becomes the asker, `reply_to` and the parent task; anyone else passing `for_agent` gets `invalid_arguments`); `rezi.status` for anyone; every other item (`cv.open_tool`, `cv.tool_*`, `cv.check_fonts`, `cv.build`, `cv.read`, `cv.compare`, `cv.report`, `rezi.*`) only for the worker. `named_only = true` in cv's own `[agent]` section keeps free picks (`hub.start` with no agent) off `cv_agent` (the Hub reads it from [`AgentInfo.named_only`](../../../../../docs/api/agents.md#agentinfo)); anyone may still name it.
- **It stands alone:** no other module is changed for it. The job agent (or any caller) reaches it through `cv.task` and `cv.read_result`, the Hub's `StartTask` contract, and cv's two named events.
- **The worker uses its own module's menu through the door**, like any caller, so every call gets the one permission check and the resume guard stays in code.
- **Each job starts in code** ([Job start](#job-start-job_startpy)): before the worker sees a job, the module makes the job's own folder, copies the base CV into it, and loads the job's rules into the task. The worker doesn't have to remember to do it.

## Interface

| | |
|---|---|
| Tools | the `rezi.*` and `cv.*` items: see [Tools](tools.md) |
| Its worker | `cv_agent`: one job per task through the Hub (`cv.task` starts it as the caller's child task); the task's result ends with a `CV_RESULT` line (`cv.read_result`) |
| Provides | `ITaskAgent`: the worker behind `JobStartAgent`, so the Hub lists it and starts its tasks, each job set up first |
| Uses | `AGENT_USES`: `IModuleDoor`, `IAgentNames` (the core's Callers: the worker's id is claimed there), `IPageOpener` |
| Handles | nothing beyond its menu |
| Sends | `ReportTask` (the worker's task reports), `StartProvider` (its SHOW tags), `ReloadModule` / `AddModule` (after your Allow on its card), as every `ProfileAgent` does (`AGENT_SENDS`); `GetTaskStatus` and `StartTask` (`cv.task`, with `tell_parent=False`; `cv.read_result` with a `task_id`); [`DeliverMessage`](../../../../../docs/api/agents.md#delivermessage) only to cv_agent (the Rezi click), never to the asker; [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) to cv_agent (a command the Hub handles; the line reads `[cv] …`, labelled with the sending module) |
| Publishes | the worker's agent events (`AGENT_PUBLISHES`): `AgentActivity`, `AgentStateChanged`, `SessionUsage`, `PermissionModeChanged`; `ResponseReady`, the one plain reminder of a Submit pressed while cv was down. Named events ([`ModuleEvent`](../../../../../docs/api/messaging.md#moduleevent), `publishes_named`), cv's only way back to the asker: `cv.job_finished` when cv_agent's job task ends (`CvModule._on_task`, data from `job_finished` in `handoff.py`) and `cv.job_submitted` at the user's Submit (`CvModule._pass_submit`, data from `job_submitted` in `reply.py`), each with `reply_to` |
| Listens to | `ModuleStateChanged` (`AGENT_LISTENS`), `PermissionChanged` (a new grant reaches the worker live), `TaskUpdated` (cv_agent's own `done` or `failed` → `cv.job_finished`) |
| Permissions | `agent.access`: the worker's access list on one card |

## Class chart

```mermaid
classDiagram
  direction LR
  class CvModule {
    module.py
    rezi.* and cv.* items
    +may_call(name, caller)
    +export_state() guard, tool
    +busy()
    -_on_task(TaskUpdated)
    -_pass_submit(value, notice)
    -_deliver_submit(value)
    -_tell_worker_rezi(item)
    -_remind(text)
    -_tool_call(name, work)
    -_job_folder(job_dir)
  }
  class CallerMenu {
    module.py: a Menu
    +call(module, name, args, caller)
  }
  class AgentKit {
    <<infra>>
    +open() +follow_grant() +stop()
  }
  class ProfileAgent {
    <<infra>>
    AgentProfile + ClaudeSession + SessionTaskAgent
  }
  class worker {
    <<functions>>
    in worker.py
    WORKER_PROMPT
    worker_config(section, output_dir)
    worker_prompt(agent_id, settings, cv_dir)
  }
  class JobStartAgent {
    job_start.py: an ITaskAgent
    +attach(inner)
    +assign(task)
    +message(task_id, text, resume)
    +question_key(task_id)
    the rest passed through
  }
  class JobStart {
    job_start.py
    +prepare(request) CvJob, block
    +rule_files()
    +load_skills()
    +folder_for(company, role)
  }
  class job_start_functions {
    <<functions>>
    in job_start.py
    name_part, job_folder_name, start_block
    read_record, write_record, job_notes
  }
  class handoff {
    <<functions>>
    in handoff.py
    task_text, read_request, has_request, request_tool
    job_line, read_job
    result_line, read_result, result_view
    job_finished, finish_summary, read_jd_file
  }
  class data {
    in data.py
    CvRequest, CvJob, SkillRef
    CvResult, Round, ResumeRef
  }
  class CvTool {
    tool.py
    +open(job_dir) +status(job_id) +round(job_id, fields)
    +fonts(job_id) +draft(job_id, apply, reorder, add)
    +internal_round(job_id) +result(job_id)
    +events() +submitted() +running()
    +export() +stop()
  }
  class SubmitWatch {
    submit_watch.py
    +follow() +stop()
    -_catch_up(jobs) -_live(job_id, submitted_at) -_rezi(item)
  }
  class SeenSubmits {
    submit_watch.py: submits_seen.json
    +load() +add(keys)
  }
  class reply {
    <<functions>>
    in reply.py
    pending_reply, mark_replied, job_submitted
    reply_text, small_text_note
    rezi_click_text, submit_notice
  }
  class McpClient {
    mcp.py
    +status() +list_tools() +call(name, arguments) +sign_in(open_browser)
  }
  class TokenStore {
    mcp.py
    +load() +save(token) +days_left() +clear_token()
  }
  class LoopbackCallback {
    mcp.py
    +redirect_uri +wait(timeout)
  }
  class ReziTools {
    rezi.py: the rezi.* items' work
    +status() +start_sign_in() +list_resumes() +read_resume()
    +get_resume_format() +write_resume() +write_cv()
    +generate_keywords() +search_jobs() +get_job_details()
  }
  class ResumeGuard {
    guard.py
    +check_write(resume_id, fields) +created(resume_id, name)
    +owns(resume_id) +as_value() +from_value(value)
  }
  class CvContent {
    content.py
    +from_pdf(path) +from_rezi(data)
    +names() +lines(name) +ordered(order)
  }
  class read_pdf {
    <<function>>
    in pdf_read.py
    a CV PDF to sections, the read check
  }
  class rezi_json {
    <<functions>>
    in rezi_json.py
    read_rezi, read_real, write_rezi, split_head
  }
  class SectionOrder {
    order.py
    +pick(degree_first) +drop(order, n) +choose(content, degree_first, drop)
  }
  class build_cv {
    <<function>>
    in build.py
    write, export, check, fit to one page
  }
  class OdtWriter {
    odt.py
    +write(content, order, path)
  }
  class PdfExport {
    pdf.py
    +export(odt) pdf
  }
  class PageCheck {
    pdf.py
    +read(pdf, paper, titles, name) PageReport
  }
  class FieldCompare {
    compare.py
    +diff(edited, parsed) +diff_text(edited, text)
  }
  class ReportWriter {
    report.py
    +render() +write(folder, ...)
  }
  CvModule *-- CallerMenu : its menu
  CvModule *-- AgentKit
  AgentKit o-- ProfileAgent : the worker cv_agent
  ProfileAgent ..> worker : its prompt and access
  CvModule *-- JobStartAgent : the worker, as the Hub sees it
  JobStartAgent --> ProfileAgent : its SessionTaskAgent
  JobStartAgent *-- JobStart
  JobStart ..> job_start_functions
  JobStart ..> data
  CvModule *-- CvTool
  CvModule *-- SubmitWatch
  SubmitWatch --> CvTool : events, submitted, result
  SubmitWatch *-- SeenSubmits
  CvModule ..> reply : a Submit, the Rezi click
  CvModule ..> handoff : cv.task, cv.read_result, cv.job_finished
  handoff ..> data
  CvModule *-- McpClient
  McpClient *-- TokenStore
  McpClient ..> LoopbackCallback : sign_in only
  CvModule *-- ReziTools : rezi.* items
  ReziTools --> McpClient
  ReziTools --> ResumeGuard : every write
  ReziTools ..> rezi_json
  CvModule *-- ResumeGuard
  CvTool ..> read_pdf : the base CV copy
  CvContent ..> read_pdf : from_pdf
  CvContent ..> rezi_json : from_rezi
  CvModule ..> CvContent
  CvModule ..> SectionOrder
  CvModule *-- PdfExport
  CvModule ..> build_cv : cv.build
  build_cv ..> OdtWriter
  build_cv ..> PdfExport
  build_cv ..> PageCheck
  CvModule ..> FieldCompare : cv.compare
  CvModule ..> ReportWriter : cv.report
  ReportWriter ..> data
```

Everything on the chart is built. The tests run against a fake Rezi and a fake `claude` only.

| Class | Its one job | Reuse or new |
|-------|-------------|--------------|
| `ModuleProtocol`, `Manifest`, `Menu`, `Result`, `ctx.permissions`, `ctx.logs` | The wrapper, the menu, permission asks, logs | Reuse |
| `AgentKit`, `ProfileAgent` (`AgentProfile`, `ClaudeSession`, `SessionTaskAgent`) | The worker: its Claude session with Chrome, its access card (`request_access`), its id, its tasks, grants taken live (`follow_grant`) | Reuse |
| `ITaskAgent`, the Hub (`StartTask`, `GetTaskStatus`) | `cv.task` starts `cv_agent` on a job, and `cv.read_result` reads the ended task | Reuse |
| `CompanionHandover` (`app_kit`) | Launches the CV Tool, hands it over on a reload, quits it | Reuse |
| `CvModule`, `CallerMenu` (`module.py`) | The menu, who may call each item, the owner of the worker, the two named events | New |
| `handoff.py` | The contract: `task_text` / `read_request` (`CV_REQUEST`), `job_line` / `read_job` (`CV_JOB`), `result_line` / `read_result` (`CV_RESULT`; the job's pick from `request_tool` when the line names none), `read_jd_file` (`.txt`, `.md`, `.html`, `.htm`), `result_view` (what `cv.read_result` returns), `job_finished` (the data of `cv.job_finished`) | New (standard library) |
| `CvRequest`, `CvJob`, `SkillRef`, `CvResult`, `Round`, `ResumeRef` (`data.py`) | One job in (with `tool` and `reply_to`); what the job start set up (folder, copy, its sha256, the JD file, the rules loaded); its outcome out, with rounds, target, keywords, recommendations, compare and files; refuses a result that contradicts itself (a Rezi pick with no `rezi_resume` too; Internal needs none) | New (pydantic) |
| `JobStart`, `start_block`, `name_part`, `job_folder_name`, `read_record`, `write_record`, `job_notes` (`job_start.py`) | A job's folder `<date>_<Company>_<Role>`, the checked copy of the base CV, `jd.txt`, `job_start.json`, and its rule files read in full; refuses an unsafe start | New (standard library) |
| `JobStartAgent` (`job_start.py`) | The worker as the Hub sees it: sets up each job before passing it on, refuses a job it can't set up, passes everything else through | New, composes the worker's `SessionTaskAgent` (principle 12) |
| `CvTool`, `tool_settings`, `tool_content` (`tool.py`) | The module's side of the CV Tool: its checked settings, the CV in the app's shape, every call to the app, the round cap | New |
| `SubmitWatch`, `SeenSubmits` (`submit_watch.py`) | Follows the CV Tool's event stream: each live Submit and each Send JD and CV to Rezi click | New |
| `reply.py` | A Submit passed on once (`pending_reply`, `mark_replied`, `job_submitted`), and the texts (`reply_text`, `rezi_click_text`, `submit_notice`) | New |
| `McpClient` (`mcp.py`) | Rezi's MCP server: Streamable HTTP, OAuth with PKCE (the `mcp` package's `Client` and `OAuthClientProvider`), list and call tools, sign in | New, in this module only |
| `TokenStore` (`mcp.py`) | Keeps the 30-day token and the registered client in one file outside the repo; days left; the `mcp` package's `TokenStorage` | New |
| `LoopbackCallback` (`mcp.py`) | Catches the browser's redirect after the sign-in on `127.0.0.1` | New (standard library) |
| `worker.py` (`WORKER_PROMPT`, `worker_config`, `worker_prompt`) | The worker's prompt (the CV Tool's 5 steps, the truth gate, the never list, the config's target, rounds and folders) and its checked `[agent]` table (output folder added to `read_dirs`) | New (prompt + config) |
| `ReziTools` (`rezi.py`) | The `rezi.*` items' work: Rezi's seven tools used here, one write at a time, the new resume's id, the read-back, `check_tools` against the live list, the error mapping (`run()` in `rezi.py`) | New |
| `ResumeGuard` (`guard.py`) | Refuses writes to any Rezi resume not created by this module; handed over on a reload | New |
| `CvContent` (`content.py`) | The base CV `.pdf` (`from_pdf`, refused unless every word is placed) and Rezi's resume JSON (`from_rezi`, through `read_rezi` in `rezi_json.py`) as plain sections | New |
| `read_pdf` (`pdf_read.py`) | A CV PDF as sections: pypdf's layout runs into lines (small caps, bullet glyphs, the entry's ` \| ` gap), wrapped lines joined, headings mapped as on the CVs; the read check lists every word not placed (`PdfCv.unplaced`). Built on pypdf's `_layout_mode` internals: a change there gives a RuntimeError (`cv.read` → `not_available`) | New (`pypdf`) |
| `SectionOrder` (`order.py`) | Default or degree-first order; drops Publications, then Awards | New |
| `OdtWriter` (`odt.py`) | One column, standard headings, no tables, text boxes or images | New (standard library) |
| `PdfExport` (`pdf.py`) | `.odt` to PDF with headless LibreOffice, inside `build_cv`'s temporary folder only | New |
| `PageCheck` (`pdf.py`) | Page count, page size and clean text (`assess` holds the rules, tested without a PDF) | New (`pypdf`) |
| `build_cv` (`build.py`) | The fit: roomy to tight layouts (`LAYOUTS` in `odt.py`), then the drop list, first one-page result wins. The `.odt` and each export stay in a temporary folder; only the checked PDF is copied to its target | New |
| `FieldCompare` (`compare.py`) | What Rezi read from the PDF against the edited resume: missing sections, missing, moved and extra lines (`Comparison`, `Issue`) | New (standard library) |
| `ReportWriter` (`report.py`) | `report.md`: result, files, score rounds, keywords still missing and left out, recommendations, the compare; refuses a report that contradicts itself | New |

## Code flow

The main path, from `cv.task` to `cv.job_finished` and `cv.job_submitted`:

```mermaid
sequenceDiagram
    participant S as job_search (for job_search_agent)
    participant M as CvModule
    participant H as Agent Hub
    participant G as JobStartAgent
    participant W as cv_agent (its session)
    participant T as CV Tool
    participant Y as You
    S->>M: InvokeTool cv.task (for_agent)
    M->>M: CallerMenu and may_call, CvRequest (reply_to = the asker), task_text
    M->>H: GetTaskStatus (the asker's newest open task)
    M->>H: StartTask(agent_id = cv_agent, parent_task_id, tell_parent = False)
    H->>G: ITaskAgent.assign(task)
    G->>G: JobStart.prepare: folder, base CV copy, jd.txt, job_start.json, rules
    G->>W: assign(task text + CV_JOB block)
    M-->>S: ok {agent_id, task_id, text, next}
    W->>M: cv.open_tool, cv.tool_status, cv.tool_round (through the door)
    M->>T: CvTool: POST /api/job/import, /api/window, /api/round
    W->>H: ReportTask done, the result ends with CV_RESULT
    H-->>M: TaskUpdated (cv_agent, done or failed)
    M-->>S: publish_named cv.job_finished (job_finished, reply_to)
    S->>H: DeliverMessage(job_search_agent, cv_finished_text)
    Y->>T: Submit
    T-->>M: GET /api/events: submitted (SubmitWatch._live)
    M->>T: GET /api/job/result
    M->>M: _pass_submit: pending_reply, mark_replied
    M-->>S: publish_named cv.job_submitted (job_submitted, reply_to)
    M->>H: AgentNotice(cv_agent, submit_notice)
    S->>H: DeliverMessage(job_search_agent, cv_submitted_text)
```

The parts, and which item reaches which:

```mermaid
flowchart LR
  subgraph JA["the asker: the job agent (via job_search's job.tailor_cv: hand_off.modules, for_agent), or a caller in hand_off.callers"]
    j_task["cv.task<br/>(job_search turns cv on first)"]
    j_msg["woken by its module with<br/>the end, then the Submit"]
    j_read["use_item cv.read_result<br/>task_id, or the result's text"]
  end
  subgraph HUB["Hub (agent_hub)"]
    h_start["StartTask<br/>(parent: the asker's task)"]
    h_report["TaskUpdated: done or failed"]
    h_deliver["Delivery<br/>never into a turn"]
  end
  JS["job_search: _on_cv<br/>hears cv's named events"]
  subgraph CVM["cv module"]
    c_task["cv.task: check the job,<br/>StartTask agent_id = cv_agent"]
    c_tell["_on_task → cv.job_finished<br/>SubmitWatch (or cv.tool_result):<br/>_pass_submit → cv.job_submitted"]
    g_start["JobStartAgent: CV_REQUEST?<br/>JobStart.prepare: folder, copy, rules<br/>+ CV_JOB block"]
    subgraph WK["worker: ProfileAgent cv_agent"]
      w_cs["Claude session with Chrome<br/>the 5 CV Tool steps, truth gate"]
      w_chrome["Chrome on app.rezi.ai:<br/>reads the Score and keywords"]
      w_door["use_item rezi.* / cv.*"]
      w_fin["finish: NEED, or CV_RESULT"]
    end
    subgraph ITEMS["menu items (the worker only)"]
      t_items["cv.open_tool · cv.tool_status · cv.tool_round ·<br/>cv.tool_draft · cv.tool_internal_round ·<br/>cv.check_fonts · cv.tool_result → CvTool"]
      r_read["rezi.read_resume · list_resumes ·<br/>get_resume_format · generate_keywords ·<br/>search_jobs · get_job_details"]
      v_read["cv.read: a CV PDF as sections + read check"]
      r_write["rezi.write_resume"]
      r_guard["ResumeGuard.check_write"]
      v_build["cv.build → build_cv"]
      v_cmp["cv.compare → FieldCompare"]
      v_rep["cv.report → ReportWriter"]
    end
    subgraph MC["McpClient"]
      m_call["call(name, arguments)"]
      m_tok["TokenStore.load<br/>expired → not_available"]
    end
    subgraph CVP["CV parts (cv.build)"]
      p_content["CvContent"] --> p_order["SectionOrder"] --> p_odt["OdtWriter"] --> p_pdf["PdfExport"] --> p_page["PageCheck"]
    end
  end
  CORE["door → InvokeTool → dispatch_tool → CallerMenu.call"]
  REZI[("api.rezi.ai/mcp")]
  WEB[("app.rezi.ai, your login")]
  TOOL[("CV Tool app<br/>127.0.0.1:8771")]

  j_task -. "door, or job_search's InvokeTool" .-> c_task
  c_task -. "StartTask" .-> h_start
  h_report -. "TaskUpdated" .-> c_tell
  c_tell -. "named events (reply_to)" .-> JS
  JS -. "DeliverMessage(its agent)" .-> h_deliver
  h_deliver -. "its open task, or a new one" .-> j_msg
  h_start -- "ITaskAgent.assign" --> g_start --> w_cs
  w_cs --> w_chrome -. "Claude in Chrome" .-> WEB
  w_cs --> w_door -. door .-> CORE
  CORE --> t_items & r_read & r_write & v_read & v_build & v_cmp & v_rep
  t_items -. "HTTP JSON" .-> TOOL
  TOOL -. "GET /api/events" .-> c_tell
  r_write --> r_guard
  r_read --> m_call
  r_write --> m_call
  m_call --> m_tok
  m_call -. "HTTPS + Bearer" .-> REZI
  v_build --> p_content
  w_cs --> w_fin -. "ReportTask" .-> h_report
```

## The worker (`worker.py`)

```mermaid
flowchart TB
  t0["modules.on cv, or job.tailor_cv's ActivateModule"]
  t1{"agent.enabled?"}
  t2["the menu only<br/>(no card, no agent)"]
  t3["AgentKit.open → request_access: the [agent] list<br/>(workspace, read folders, Chrome)"]
  t4{"saved grant still matches?"}
  t5["a card: cv waits<br/>(AccessPending); Allow turns it on"]
  t6["ProfileAgent cv_agent from what you allowed<br/>claims its id in the core's Callers; the Hub<br/>reaches it through JobStartAgent"]
  t7["its claude session starts on its first task<br/>(Manual mode, Chrome, the door)"]
  t0 --> t1
  t1 -- no --> t2
  t1 -- yes --> t3 --> t4
  t4 -- no --> t5 --> t6
  t4 -- yes --> t6 --> t7
```

- **Built like `job_search`'s agent.** One `ProfileAgent` with `subject` = its id, so it can ask for more access itself with `permissions.request`. `AgentKit.follow_grant` passes a widened grant to it live (`set_access`). A reset is the `ResetRequested` command, which the Hub handles by calling its `ITaskAgent.reset`.
- **A reload** waits while the worker has a task (`busy`; a question waiting on you doesn't count) or a Rezi sign-in is waiting for the browser. The new copy claims the id again, and the guard's ids and the running CV Tool come over through the handover.
- **Questions are messages:** a `NEED:` ends the worker's turn and frees it for another job. The question's key is the job's folder (`JobStartAgent.question_key`, from `_jobs`: task id → job folder), set with `SessionTaskAgent.set_context(gate.question_key, job_notes)` in `CvModule.start`. When your answer comes and the session no longer has the question, `job_notes(key)` (`job_start.py`) adds the job's `job_start.json` in brief (company, role, folder, the base CV copy and JD, the files there, where the result went) and points it at the folder's `*handoff*.md` notes; a key that isn't a job folder gets the default (`default_context`: the handoff note).
- **Its prompt** is `WORKER_PROMPT` with the config's target, rounds, CV folder and CV prefix filled in (`worker_prompt`). It names the items for each step: `cv.open_tool` (step 1), `cv.tool_status` (the pick, step 2), `cv.tool_round` and, with Rezi, `rezi.write_resume` with sections and no id (step 3), the same again each round with that resume's id, plus `cv.check_fonts` (step 4), and the `CV_RESULT` line (step 5). `cv.read` reads your CVs for the truth gate. It asks with `NEED:` before starting, for unplaced text, for the pick when none is set, for your review of the First Draft, for a term your CVs don't back, and before `rezi.sign_in` opens your browser. The prompt names no `cv.build`, `cv.compare` or `cv.report`.
- **Tested with a fake `claude`** (`assistant.testkit.FAKE`, from the [test kit](../../../../../docs/api/testkit.md)) and a pre-saved grant (`pre_grant`). The tests run no session against Rezi.

## The hand-off (`handoff.py`)

A Hub task is plain text, so each direction is one marked line of JSON. Newlines in the JD are escaped, and the last marked line counts.

- **In:** a caller calls `cv.task` with the job: the JD as `jd_text`, or as `jd_file` (`read_jd_file`: `.txt`, `.md`, `.html` or `.htm` in `cv_dir`, `output_dir` or `work_dir`), plus the CV file. It checks the job (`CvRequest`, the base CV: any `.pdf` that exists, the worker on), makes `text` (a first line saying what to do, then `CV_REQUEST: <json>`) and starts `cv_agent` with it: `StartTask(agent_id=cv_agent, parent_task_id=<the asker's newest open task>)`, found with `GetTaskStatus`, and `tell_parent=False`, so the Hub sends the asker no message at the end: cv publishes `cv.job_finished` instead (below). The parent lets the asker `hub.send` to the job as its own child. A refusal (the worker busy on another job) names that job and its asker (`CvModule._on_job`): "Nothing was queued; try again when it's free". A `CV_RESULT:` inside the JD can't be mistaken for a result: it's inside the JSON string, not at the start of a line.
- **Out:** the worker ends its task with `CV_RESULT: <json>` as the very last line, a `CvResult` whose status is `ready` (everything but your Submit: one page and the PDF, `approved_by_user` left out) or `stopped`; `approved` stays valid for older results. The worker ends it before your Submit, with no NEED for it: your Submit reaches the asker later (`cv.job_submitted`), which is the yes. When the task ends `done` or `failed`, cv (`CvModule._on_task`, listening to `TaskUpdated`) reads the job's `job_start.json` for its `reply_to` and publishes `cv.job_finished` (`job_finished`: the asker, the task, the job, the parsed `CV_RESULT` and a one-line `summary`). A cancel, a task with no job folder, or a job with no `reply_to` publishes nothing. The asker's module (job_search) hears it and wakes its agent. The asker reads the line with `cv.read_result` (`result_view`), giving the task's id (`task_id`: cv fetches the ended task's whole result with `GetTaskStatus`) or the result's text, one of them. That gives the files with whether each exists, the score per round against the target (`vs_target`), the keywords still missing and left out, the recommendations, the one-page check and the compare. It refuses a missing line, bad JSON, or a result that contradicts itself: `approved` without your yes, scores that aren't the rounds', or `match_ok` with compare issues.
- **`CvResult` holds the metadata**: `target_score`, `rounds` (`Round`, in `data.py`; `scores` filled from them), `missing_keywords`, `recommendations`, `compare` (checked as a `Comparison`) and `report_path`. `cv.report` uses the result's own rounds, compare and target when none are given.
- **Tested end to end through the real Hub** with a fake `claude` that echoes its task (`tests/test_handoff.py`). Also tested: `test_callers.py` (a free pick skips `cv_agent`; a second job while it's busy is refused naming the first) and `test_reply_delivery.py` (a Submit passed on once, recorded, and told once).

## Job start (`job_start.py`)

A job's folder and rules are set up in code, every time, before the worker sees the job. The Hub reaches `cv_agent` only through `JobStartAgent`, which holds the worker's own `SessionTaskAgent` and passes every call through, with one difference: a task that holds a job is set up first.

```mermaid
flowchart TB
  a0["Hub: assign(task) or message(task_id, text)"]
  a1{"the worker active,<br/>or an answer to a question?"}
  a2["passed through<br/>(an active worker refuses it)"]
  a3{"a CV_REQUEST: line?"}
  a4["passed through unchanged<br/>(not a job, e.g. a code task)"]
  a5{"a valid CvRequest?"}
  p0{"base CV (any .pdf)<br/>there, not 0 bytes?"}
  p1{"SKILL.md, every rules/*.md and<br/>every job_skills file there, not empty?"}
  p2["mkdir work_dir/date_Company_Role<br/>(reused if it's there)"]
  p3["copy the base CV in as base_name (sha256 checked)<br/>jd.txt, job_start.json (one per job)<br/>copies never overwritten: _2, _3"]
  p4["task text + CV_JOB: json<br/>+ the rule + each rule file in full"]
  w0["the worker's SessionTaskAgent"]
  no["refused: failed,<br/>'the job can't start: why'<br/>nothing made"]
  a0 --> a1
  a1 -- yes --> a2
  a1 -- no --> a3
  a3 -- no --> a4 --> w0
  a3 -- yes --> a5
  a5 -- no --> no
  a5 -- yes --> p0
  p0 -- no --> no
  p0 -- yes --> p1
  p1 -- no --> no
  p1 -- yes --> p2 --> p3 --> p4 --> w0
```

- **The folder's name:** `<work_dir>\<YYYY-MM-DD>_<Company>_<Role>`, e.g. `<date>_ExampleCorp_StaffEngineerWidgetDesign` (`job_folder_name`). `name_part` drops accents and keeps only letters and digits, upper-casing each word's first letter: the company's first 3 words, the role's first 4, at most 40 characters each, `Company` / `Role` if none are left. `output_path` (in `module.py`) names the output folder with the same `name_part`.
- **In the folder:** the copy of the base CV as `base_<its name>`, e.g. `base_CV_Test_ExampleCorp.pdf`, so no agent takes it for a tailored CV (it's read once, written with `open("xb")`, its sha256 checked against the original), `jd.txt` (the JD) and `job_start.json` (the request without the JD, with its `reply_to`; the `CvJob`; the first `started` and the last `set_up`; later `replied`). Nothing else is ever overwritten: a same-bytes file is reused, a different one gets `_2`, `_3`. `job_start.json` is the job's one record, replaced at a second set-up. A second start of the same job on the same day reuses the folder (`created` false).
- **The rules:** the cv module's general rules from `rules_dir` (`SKILL.md`, then every `rules/*.md`, listed at each job so a new file needs no reload; `JobStart.rule_files`), then every file in `job_skills` (by default the confirmed facts, `data\confirmed_facts.json`), each read in full into the task under a `--- <path> ---` header, with its sha256 in `CV_JOB`. A missing `SKILL.md` or a missing or empty file refuses the job, before anything is made.
- **Refused, with nothing made:** a base CV that's missing or 0 bytes (any `.pdf` path is taken as given; there is no folder or name rule for it); a missing or empty rule file; a `CV_REQUEST:` line that isn't a valid job. The starter (`cv.task`'s `StartTask`, or a `hub.start`) gets `failed` with the reason.
- **The block survives handoffs:** the session agent keeps the task's text it was given, and a handoff resends that text, so a fresh session gets the folder and the rules again.
- **A job given later:** a message with a `CV_REQUEST:` line to a task that has no job yet is set up once, the same way.
- **The wiring:** `CvModule.start` provides the gate before `AgentKit.open` and takes the worker's own agent back after (`ctx.withdraw`), so the Hub, which uses the first provider per id, only ever reaches the gate. While the worker opens, the gate says active and refuses tasks ("is starting"). If the Hub happens to look during that moment, it logs "Two agents share the id" once.
- **The config:** `work_dir` (unset: `<agent.workspace>\work`) must be in the worker's workspace, so it can write its drafts, never in `cv_dir`, and in the repo only inside cv's own `workspace/` (`job_folders` in `module.py`). `job_skills` can't be empty while the worker is on. A relative path is taken from the workspace; `~` is expanded. `cv.read` reads any existing `.pdf`, so the worker can read the `base_…` copy, and `cv.build` with `job_dir` exports its PDF into the job's folder as `CV_Test_<Company>.pdf` (named `…_tailored.pdf` only if that name is the job's base copy, as in a job folder whose copy has no `base_` prefix).
- **Tested** (`tests/test_job_start.py`): the names; the copy, its hash and never overwriting; each refusal making nothing; the config; the gate on its own (pass-through, a job by message once, a busy worker left alone); and through the real Hub with a fake `claude`.

**What code can't enforce:** that the worker follows the rules it was given, which is model behaviour. Whether a shell or Python command writes into `cv_dir`: `Edit` and `Write` are read-only there through the grant, but a PowerShell or Python command can write wherever the Windows user can. Closing that needs a settings or system change: a `PreToolUse` hook that blocks commands naming the CV folder, or read-only attributes or ACLs on the CV files. A job given in prose, without a `CV_REQUEST:` line, gets no folder: the prompt tells the worker to ask for `cv.task`'s text instead.

## The Rezi connection (`mcp.py`)

Every `list_tools` or `call` opens one connection with the stored token and closes it again. Only `sign_in` opens a browser.

```mermaid
flowchart TB
  subgraph CALL["list_tools / call (never a browser)"]
    c0{"TokenStore.load:<br/>a token, not expired?"}
    c1["NotSignedIn<br/>(no request sent)"]
    c2["httpx2 + OAuthClientProvider (Bearer)<br/>mcp Client over Streamable HTTP"]
    c3{"Rezi's answer"}
    c4["ToolOutput(text, data)<br/>ToolInfo list"]
    c5["ReziError: the tool's error"]
    c6["401: token forgotten → NotSignedIn"]
    c7["no answer → ReziUnreachable<br/>(token kept)"]
    c0 -- no --> c1
    c0 -- yes --> c2 --> c3
    c3 -- ok --> c4
    c3 -- is_error --> c5
    c3 -- refused --> c6
    c3 -- network --> c7
  end
  subgraph SIGN["sign_in (rezi.sign_in)"]
    s0["LoopbackCallback on 127.0.0.1:callback_port"]
    s1["first request → 401 → discovery,<br/>client registration, PKCE challenge"]
    s2["open_browser(authorize URL):<br/>you sign in to Rezi"]
    s3["redirect → /callback?code&state"]
    s4["code + verifier → token<br/>TokenStore.save (30 days)"]
    s0 --> s1 --> s2 --> s3 --> s4
  end
```

- **Errors for the items** (`run()` in `rezi.py`): `NotSignedIn` → `not_available` ("use rezi.sign_in"), a guard refusal → `invalid_arguments`, `ReziError` → `failed`, `ReziUnreachable` → `failed`, retryable.
- **The token file** (`token_file`, by default `%LOCALAPPDATA%\assistant\cv\rezi_token.json`) holds `token`, `saved_at`, `expires_at` and `client`. It is written through a temporary file. A config that puts it inside the repo is refused.
- **Tested against a fake Rezi** (`tests/fake_rezi.py`): the `mcp` package's own server with an in-memory OAuth provider and Rezi's tools over in-memory resumes in Rezi's real shape, reached through `httpx2.ASGITransport`.
- **The live tool list.** `rezi.sign_in` lists the live tools (12 when checked on 2026-11-07) and their `schemas`, and `check_tools` reports a tool missing, a new one, or an argument we send that it doesn't take. The read items take `extra` arguments, passed through.
- **Rezi's real format** (`rezi_json.py`): `read_real` reads a live resume exactly (sections keyed by id, in `index` order, hidden entries skipped), and `write_rezi` writes the CV's sections into the same shape, `{name, jobTitle, jobCompany, jobDescription, data}`. `ReziTools.write_cv` uses it for `rezi.write_resume` with `sections`. The round trip of a CV's sections is exact except the contact headline, which Rezi has no field for (`left_out`).
- **Started in the background:** a sign-in that waits on the browser outlives the module door's 30-second limit, so `start_sign_in` runs it as a task and `rezi.status` reports it.

## The resume guard (`guard.py`) and writes

```mermaid
flowchart TB
  w0["rezi.write_resume(sections or resume, resume_id?)"]
  g0{"an id key (id, resume_id, resumeid, _id)<br/>inside the fields?"}
  g1{"resume_id given?"}
  g2{"created by this module?"}
  n0["list_resumes (before)<br/>write_resume → new resume"]
  n1["its id: from Rezi's answer,<br/>else the one new id in the list"]
  n2["guard.created(id, name)"]
  u0["write_resume(resume_id)"]
  rb["read_resume: read back (verify)"]
  no["refused → invalid_arguments"]
  w0 --> g0
  g0 -- yes --> no
  g0 -- no --> g1
  g1 -- no --> n0 --> n1 --> n2 --> rb
  g1 -- yes --> g2
  g2 -- no --> no
  g2 -- yes --> u0 --> rb
```

- **Every resume already in your Rezi account is protected.** There's no fixed base resume; only ids this module made can be updated.
- **An id Rezi gives back that was already in the list** isn't taken as made here (a warning comes back instead), and neither is a new resume whose id can't be found.
- **Writes run one at a time** (a lock), so the before/after lists can't mix two writes.
- **A reload keeps the ids** (`export_state` → the handover); a restart forgets them, so the worker makes a new resume rather than touching one it can no longer prove it made.

## Conceptual flow: the old 8 steps

The worker's prompt no longer runs these steps: it runs the 5 CV Tool steps ([Overview](README.md#the-5-steps)), and the final PDF is the CV Tool's own page. What is left of the 8 steps is four menu items, still on the menu for the worker and tested, which the prompt doesn't name for a job (`cv.read` it names only for the truth gate):

| Item | What it still does |
|------|--------------------|
| `cv.read` | A CV PDF as sections, with the read check |
| `cv.build` | The one page through LibreOffice (`build_cv`): single column, standard headings, no tables, text boxes or images. Order: Contact, Summary, Skills, Experience, Projects, Education, Awards, Publications; Education moves up under Skills when the JD requires or prefers a master's (`wants_masters`) or `degree_first` is set. When space is tight, Publications goes first, then Awards |
| `cv.compare` | What Rezi read against the edited CV. Rezi splits an entry line into its own fields and order, so each `\|` part of a line is checked on its own: found when 90% of its words are there (any order) and every number is. A line under another section is `moved`; text Rezi shows that isn't on the CV is `extra`. What Rezi read comes in as `rezi.read_resume`'s data (`parsed_resume`, read by `from_rezi`), as sections, or as one text |
| `cv.report` | `report.md` next to the PDF, never outside `output_dir` or `work_dir`. It's refused if the result's scores aren't the rounds' scores, or if the result says `match_ok` and the compare found issues |

## The CV Tool: code as built

This follows the [main flow](README.md#design-the-cv-tool-flow): the links between cv_agent and the CV Tool's tabs are these classes and calls.

```mermaid
classDiagram
    class CvModule {
        in module.py
        +cv.open_tool(job_dir)
        +cv.tool_status(job_id)
        +cv.tool_round(job_id, content, score, ...)
        +cv.tool_draft(job_id, apply, reorder, add)
        +cv.tool_internal_round(job_id)
        +cv.check_fonts(job_id)
        +cv.tool_result(job_id)
        +export_state() guard + tool
        -_job_folder(job_dir) Path
        -_tool_call(name, work) Result
        -_pass_submit(value, notice)
        -_tell_worker_rezi(item)
    }
    class CvTool {
        in tool.py
        +open(job_dir) job_id
        +status(job_id)
        +round(job_id, fields)
        +draft(job_id, apply, reorder, add)
        +internal_round(job_id)
        +fonts(job_id)
        +result(job_id)
        +events() / submitted()
        +export() / stop()
        -_refuse_past_cap(job_id, content_tool)
    }
    class SubmitWatch {
        in submit_watch.py
        +follow() / stop()
        deliver, remind, on_rezi
    }
    class tool_content {
        <<function>>
        in tool.py
        CvContent → the app's shape
    }
    class CompanionHandover {
        in app_kit
    }
    class JobStart {
        in job_start.py
        +rule_files() SKILL.md + rules/*.md
        +load_skills() rules, then job_skills
    }
    class CvRequest {
        in data.py
        +tool: Internal | Rezi | None
        +reply_to
    }
    class read_pdf {
        <<function>>
        in pdf_read.py
    }
    class split_head {
        <<function>>
        in rezi_json.py
    }
    class cv_tool_server {
        <<app>>
        in cv/app/cv_tool/server.py
        /api/ping · /api/quit · /api/window
        /api/job/import · /api/job/status
        /api/round · /api/job/result · /api/rules
        /api/draft/internal · /api/draft/internal/apply
        /api/loop/internal
        /api/events · /api/submitted
    }
    class cvlib {
        <<app engine>>
        in cv/app/cv_tool/cvlib.py
        +import_request · agent_round
        +draft_internal · apply_internal_draft · internal_round
        +job_status · job_result · submit · submitted_jobs
        +font_sizes (under min_pt, 10 by default) · rules()
    }
    CvModule --> CvTool : items call
    CvModule --> SubmitWatch : owns
    SubmitWatch --> CvTool : events · submitted · result
    CvModule --> JobStart : the gate
    CvTool --> CompanionHandover : launch · hand over · quit
    CvTool --> read_pdf : base CV copy
    CvTool --> tool_content
    tool_content --> split_head
    CompanionHandover ..> cv_tool_server : python -m cv_tool · HTTP JSON
    cv_tool_server --> cvlib
    JobStart ..> CvRequest
```

```mermaid
sequenceDiagram
    participant A as cv_agent
    participant M as cv module (CvModule, CvTool, SubmitWatch)
    participant T as CV Tool (cv/app/cv_tool)
    participant Y as You
    participant J as the asker's module (job_search)
    Note over A: the gate already made the job's folder and loaded the rules + facts
    A->>Y: NEED: open the CV Tool and start?
    Y->>A: start
    A->>M: cv.open_tool(job_dir)
    M->>M: job_start.json · read_pdf(copy) · tool_content
    M->>T: ensure_running (python -m cv_tool --window none, port 8771)
    M->>T: POST /api/job/import · POST /api/window
    M-->>A: job_id, tool (from the request, or ""), unplaced, left_out
    A->>M: cv.tool_status → the pick, the content
    opt Rezi: Send JD and CV to Rezi (the pick alone sends no event)
        Y->>T: click: POST /api/draft/rezi writes rezi_requests\<id>.json, rezi_pending
        T-->>M: GET /api/events: rezi_request {job_id, request_id, at, company, role} (SubmitWatch._rezi)
        M->>A: DeliverMessage(cv_agent, rezi_click_text, sender cv): the click is the yes, start the First Draft
    end
    A->>M: cv.tool_round(content, score...) → PDF, small_text, loop state, rules
    M->>T: POST /api/round
    A->>Y: NEED: review the First Draft
    loop ATS Loop: to target_score, at most max_rounds
        A->>M: cv.tool_round
    end
    A->>Y: the CV is ready for your Submit (no NEED)
    A-->>M: task ends: CV_RESULT status "ready" (TaskUpdated → _on_task)
    M-->>J: cv.job_finished (reply_to), and J sends its agent a DeliverMessage
    Y->>T: Submit: POST /api/submit (CV_Test_<Company>_final.pdf, result.json, outbox copy, ready.flag, small text only warns)
    T->>T: older unsubmitted jobs of the same work folder → jobs\_archive
    T-->>M: GET /api/events: submitted {job_id, submitted_at} (SubmitWatch._live)
    M->>T: GET /api/job/result
    M->>M: _pass_submit: job_start.json has a reply_to, not passed on for this Submit yet
    M-->>J: cv.job_submitted (reply_to, summary), and J sends its agent a DeliverMessage
    M->>M: mark_replied: job_start.json gets replied
    M-->>A: AgentNotice: one [cv] line for cv_agent's next turn (submit_notice), no wake
```

- **The return address** (`reply.py`): `cv.task` puts the asker in the request (`CvRequest.reply_to`), and the gate saves the request in the job's `job_start.json`. The module notices each Submit itself (`submit_watch.py`, `SubmitWatch`): it follows the CV Tool's `GET /api/events` stream through `CompanionApp.events` while the app runs, and each live Submit is passed on by itself. A Submit pressed while cv was down is **never passed on by itself**: on start (and when the app comes up) the watch looks once at `GET /api/submitted`, and for each Submit it hasn't seen it sends you one plain notice (`ResponseReady`, naming the job and the time, and that `cv.tool_result` on the job would send it), then leaves it to you. What it has seen is in `<data_dir>\submits_seen.json` (`SeenSubmits`, one `job_id@submitted_at` key per Submit); when that file doesn't exist yet (the first start), every Submit already there is marked seen and nothing is reminded or sent. For a live Submit or a `cv.tool_result` call, whichever comes first publishes the named event `cv.job_submitted` once (`CvModule._pass_submit`; an `asyncio.Lock` keeps the two from doing it at once), with the asker's id as `reply_to` and `summary` (`reply_text`). cv sends the asker no message: the asker's module (job_search) hears the event and wakes its agent with a [`DeliverMessage`](../../../../../docs/api/agents.md#delivermessage). cv_agent gets an [`AgentNotice`](../../../../../docs/api/agents.md#agentnotice) when the watch passed a Submit on (not when its own `cv.tool_result` did, since that call already says `told`): `submit_notice` in `reply.py`, one plain line naming the job, the time, who it's for, and the small-text note if any. The Hub hands it over with cv_agent's next turn and never wakes it; if cv_agent isn't running, the Hub drops and logs it. The summary has the PDF, the score, where `result.json` is, and a note when text prints under the floor (10 pt by default; a warning only: a Submit is never refused for it). `job_start.json` then holds `replied` (that Submit's time, who, and how: `published cv.job_submitted`), so a second look tells nobody, and a second Submit tells again. No task id, no worker memory and no reload is involved, so a relaunch on either side loses nothing.
- **The Send JD and CV to Rezi click:** the CV Tool's `/api/draft/rezi` writes the request file and publishes `{"kind": "rezi_request", "job_id", "request_id", "at", "company", "role"}` on `GET /api/events`, as `/api/submit` does. The same watch (`SubmitWatch`, its `on_rezi`) hands each live one, once per request id, to `CvModule._tell_worker_rezi`, which sends cv_agent one `DeliverMessage` (`rezi_click_text` in `reply.py`, `sender="cv"`): the click is the user's yes for the Rezi write, so it starts the First Draft by itself. Never into a turn: it answers an open NEED or waits for the turn's end. With the worker off, nobody is told (logged). A click made while cv was down sends nothing; the request stays pending on the job, and `cv.tool_status` shows it (`rezi_request`). The worker answers it with `cv.tool_round` and its `request_id`. The Internal or Rezi pick in tab 2 is only saved on the job and sends no event.
- **The Internal pick, with no agent:** `cv.tool_draft` gives the Internal First Draft's proposals (`/api/draft/internal`), and with `apply` puts them in and scores (`/api/draft/internal/apply`); `cv.tool_internal_round` prints and scores one Internal round (`/api/loop/internal`).
- **One `job_start.json` per job:** a second set-up of the same job replaces it (written whole, beside it then moved; `write_record`), keeping the first `started` and adding `set_up`; the newest request, with its `reply_to`, wins.
- **The round cap in code:** `CvTool._refuse_past_cap` refuses a score round (a `score` or a `request_id`; on an Internal job also a content round, which the app scores) and `cv.tool_internal_round` once the job has `max_rounds` rounds (`invalid_arguments`, telling the worker to stop and report). A print without a score and `cv.check_fonts` still work, so small text can still be fixed.
- **The font floor:** 10 pt by default. It is the app's `min_pt` page setting (`LAYOUT_DEFAULTS` in `cvlib.py`, changed in `<data_dir>\page_settings.json`, allowed 6 to 14), and `MIN_PT = 10` in `tool.py` is the module's copy for its advice text. `font_sizes` measures every printed span of the PDF; `cv.tool_round`, `cv.check_fonts` and `cv.tool_result` give the spans under it back as `small_text`. A warning only.
- **Archive at Submit** (`archive_older` in `cvlib.py`): the CV Tool's other jobs for the same work folder that were never submitted move to `cv_tool\jobs\_archive\` (moved, never deleted; a failure leaves them and the Submit stands).
- **Two ways into the app, one used by the module:** the module uses only the app's JSON API. The app also keeps its by-hand file paths: a request dropped in `<data_dir>\inbox\*.json` is imported when the page polls `/api/inbox` (`process_inbox`), a result file in `rezi_requests\results\` becomes a Rezi round when the page calls `/api/rezi/results` (`rezi_results`), and Submit copies `result.json` to `outbox\<job_id>.json`. The module and the worker's prompt use none of these three.

- **The app never imports the module:** `CompanionApp` runs `python -m cv_tool`, and a companion app never imports `assistant` (the [companion app checklist](../../../../../docs/architecture/reusable-parts.md#companion-app-checklist)). So the module reads the PDF with its own `pdf_read` and sends the content; the app's own readers are only for a CV you open in it by hand.
- **No window needed:** the items use only the app's API, so the app starts with `--window none`; `cv.open_tool` opens or raises the window (`/api/window`).
- **A reload** hands the running app to the new copy (`export_state` → `{"guard", "tool"}`), unless the app's code changed: then it quits and the next call starts the new code. `init` also takes a handover that is the guard's value alone.
- **Errors** (`CvModule._tool_call`): the app's error → `failed` ("the CV Tool says"); it can't start or answer → `not_available`; a bad job folder or `job_start.json` → `invalid_arguments`.
- **Tested** (`tests/test_tool.py`): the content in the app's shape, the settings, the pick, the rules folder (order, a new file without a reload, a missing `SKILL.md`), the items against a fake CV Tool on a free port, a CV Tool that doesn't start, and the Submit watch (a live Submit passed on with no agent, and cv_agent's one notice about it; on the first start old Submits only marked seen; one missed while down reminded once and not sent; `cv.tool_result` then sends it).

## The CV Tool app (`cv/app/cv_tool`)

The module's UI half, an independent app on the [companion app checklist](../../../../../docs/architecture/reusable-parts.md#companion-app-checklist): its own package, `python -m cv_tool`, never importing `assistant`. It lives in the module's folder as `app/cv_tool/`; `app/` is no package. The core puts every module's `app/` folder on the import path at startup (`add_app_folders` in the core's loader, found by folder, as the test setup does), and `CompanionApp` launches it with that folder first on `PYTHONPATH` (`launch_env`). Unset, its folders are in the module's workspace (`cv/workspace/`: `cv_tool`, `cvs`, `.claude/skills/cv-writing`; `WORKSPACE` in `cvlib.py`); your own go in the gitignored `cv_tool.local.toml`, and the module passes its own on the command line.

| Part | What it does |
|---|---|
| `server.py` (`Tool`, `api`, `settings`, `main`) | A `ThreadingHTTPServer` on `127.0.0.1:8771` (`require_loopback`); `local_request(Host, Origin)` on every request (403 otherwise); every POST is JSON (415 otherwise); the page's files from `static/` and `assets/`; the Edge app window through `app_kit.window` (`open_app_window` 1500×950, `raise_window`, `close_app_windows` on stop; profile `window_profile("cv_tool")`); the `submitted` and `rezi_request` pushes to the event stream's listeners (`Tool.listen` / `unlisten` / `publish`) |
| `cvlib.py` | The engine: jobs (`new_job`, `import_request`, `load_job`, `save_job`), the page (`render`, sized by `layout()` from `page_settings.json`: body 10 pt by default; `export_pdf` prints it with headless Chrome), the Internal score and draft (`internal_score`, `draft_internal`, `apply_internal_draft`, `internal_round`), Rezi requests and results (`rezi_request`, `rezi_results`, `apply_result`), the loop (`loop_state`), `submit` (`CV_Test_<Company>_final.pdf`, `result.json` with `small_text` and `min_pt`, the outbox copy, `ready.flag`; refused only with no PDF or no score yet, never for small text), `archive_older`, `submitted_jobs()`, the module's side (`agent_round`, `job_status`, `job_result`), `font_sizes` (text under `min_pt`, measured on the PDF's spans), `rules()` (the module's rules folder, read, never copied) |
| `cv_tool.toml` (+ `.local.toml`) | Defaults under the CLI flags, read with `load_layered` + `merge`: `host`, `port`, `window` (`app` or `none`), `data_dir`, `cv_dir`, `cv_prefix`, `rules_dir`, `agent_work`, `facts`, `profile` |
| `static/`, `assets/` | The four tabs' page (`index.html`, `app.js`, `app.css`) and Source Sans 3 |

**Routes:** `GET /api/ping` → `{"app": "cv_tool", "data_dir"}`; `POST /api/quit`; the module's: `POST /api/job/import`, `GET /api/job/status?id=`, `POST /api/round`, `GET /api/job/result?id=`, `GET /api/rules`, `POST /api/window`, `POST /api/draft/internal`, `POST /api/draft/internal/apply`, `POST /api/loop/internal`, `GET /api/events` (Server-Sent Events: `submitted {job_id, submitted_at}` and `rezi_request`), `GET /api/submitted` (every submitted job, for the catch-up look); the page's own (`/api/jobs`, `/api/job/save`, `/api/draft/rezi`, `/api/loop`, `/api/inbox`, `/api/submit`, …). **Run by hand:** `python -m cv_tool` from `cv/app/` opens its window at once; the module starts it with `--window none` and the folders from `[tool]`. **Data:** `<data_dir>\jobs\<id>\` per job, plus `inbox\`, `outbox\`, `rezi_requests\` and `page_settings.json`. **Needs:** `pymupdf` (in the module's `packages`) and Chrome. **Tested** in `tests/test_cv_tool.py`; its place, the import path and the independence rule in the repo's `tests/test_module_folders.py`.

## Owns and launches

- **Its worker**, `cv_agent`: a Claude session with Chrome, started on its first task, working in its own workspace (`modules\cv\workspace\` by default, gitignored, inside the module folder its grant already lets it write; its job folders may be there and nowhere else in the repo). **Your data folder:** set `data_folder = "C:/…"` (outside the repo) in the gitignored `config/cv.toml`, and it becomes the worker's workspace, so `work/`, `out/`, `cv_tool/`, the rules and the facts all follow it; at its first use the module's workspace is copied in (`copy_data_once`, never moved or deleted), and the new workspace asks with a new access card. Unset, nothing moves ([`data_folder`](../../../../../docs/api/infra.md#agent_access)). The worker skips the repo's CLAUDE.md (`repo_claude_md = false` in `[agent]`) and gets the short developer rules in its prompt, with this folder and this page named.
- **The CV Tool** (`python -m cv_tool` on `127.0.0.1:8771`): started by the first `cv.open_tool` / `cv.tool_*` call, handed over on a reload, quit at the module's stop if it launched it. Its data is in `<workspace>\cv_tool`.
- **The Submit watch**: one background task while the CV Tool runs (`SubmitWatch.follow`, started by `CvModule.start` when the app already answers, and after each call to the app), stopped with the module.
- **The Rezi connection**: an MCP client of `https://api.rezi.ai/mcp` (OAuth with PKCE, a 30-day token kept outside the repo). It connects on each use and never on load. During a sign-in it listens briefly on `127.0.0.1:callback_port`.
- **LibreOffice** runs headless for each `cv.build` export (`.odt` → PDF), in a temporary folder that's removed after the build.
- **Files**: `<work_dir>\<date>_<Company>_<Role>\` for each job (the copy of the base CV, `base_<its name>.pdf`, `jd.txt`, `job_start.json`, the worker's drafts). The CV Tool's own job folder, `<data_dir>\jobs\<id>\`, holds the printed PDFs, and after your Submit `CV_Test_<Company>_final.pdf`, `result.json` and `ready.flag`. `cv.build` writes `CV_Test_<Company>.pdf` into `job_dir`, or without one into `<output_dir>\<date>_<Company>\`; `cv.report` writes `report.md` beside the PDF. No `.odt` comes out. The base CV and every Rezi resume it didn't create are never changed.

## Decisions

- **One module with its worker inside**, not a module plus a separate helper. Retiring the separate Rezi helper kind (`rezi` in `task_agents`) is its own later step.
- **It stands alone.** No other module is changed for it; they connect through `cv.task`, `cv.read_result` and cv's two named events.
- **The contract:** in, the JD as text or a file plus the CV file; out, the new CV as a PDF with the score per round against the target, the missing keywords, recommendations and the one-page check.
- **Chrome only in the worker**, only on app.rezi.ai, to read the Score and keywords.
- **No Rezi AI writer.** The worker edits; Rezi scores.
- **Jobs sent through the Hub:** `cv.task` starts `cv_agent` itself with `StartTask`; there is no tailor item among the Rezi items.
- **The asker hears through named events**, not a message from cv: `cv.job_finished` and `cv.job_submitted`, each with `reply_to`.
- **No fixed base Rezi resume.** The base is always the `.pdf` and the JD the caller passes in; the guard refuses writes to every Rezi resume not created by this module.
- **US Letter by default** (`paper`), A4 later.
- **PDF in, PDF out:** the base CV is a PDF, the JD text, the result a PDF; every `cv.*` item refuses an `.odt`. The module's own PDF reader reads the base CV. The worker keeps read access to your CV folder (`read_dirs`).
- **The final PDF is the CV Tool's own page**, printed with headless Chrome on this PC. Rezi's PDF is never downloaded.
- **A Submit is never refused.** Small text is a warning; the user's Submit is the yes.
- **A Submit pressed while cv was down is only reminded**, never passed on by itself.
- **A fixed menu**, not the server's tool list passed through.
- **The MCP client lives in this module only**, an exception to "modules never import MCP", until a second module needs one.
- **Real runs only with your yes.** The tests touch no real Rezi account.
- **The job start is the module's code, not the worker's memory.** A job's folder, the copy and the rules come from code, in the gate in front of the worker, so they run on every job; shared infra is unchanged.
- **These pages are the module's docs.** The old plan page `cv_module_workflow.html` in your documents folder is left as it was, as the history of the design.
