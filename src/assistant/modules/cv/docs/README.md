# cv: tailor a CV for one job with Rezi, one clean page, your yes

## Purpose

Takes a CV as a PDF (any `.pdf`) and a job description (JD) as text. The module's worker, `cv_agent`, edits a new copy for that JD in the CV Tool, the module's own app, which prints the one-page PDF (US Letter by default). The score comes from Rezi or from the CV Tool's own Internal estimate, your pick. You press Submit in the CV Tool, and the module passes the result on. One module with its worker inside; it stands alone, and other modules (the job agent) connect to it through `cv.task` and its two named events.

Built: the menu (`rezi.*`, `cv.*`), the Rezi connection with its resume guard, the worker `cv_agent` with its 5-step prompt, the job start in code, the CV Tool app and the module's link to it, the Submit watch, and the in-and-out contract below. The tests run against a fake Rezi and a fake `claude`. Off at launch; turning it on asks for the worker's access on one card.

**PDF in, PDF out:** the base CV comes in as a `.pdf` and an `.odt` is refused everywhere; the JD stays text; no `.odt` comes out.

How it works inside: [Architecture](architecture.md). Its menu, and what a job sends in and gets back: [Tools](tools.md).

## In and out

- **In** (`cv.task`): the job's company and role, the job description as text or as a `.txt`, `.md` or `.html` file, and the CV file: the path of any existing `.pdf`, in any folder and with any name, used as given (a non-`.pdf`, an `.odt` too, is refused, and so is a missing or 0-byte file). Optional: the posting's URL, Education first, a target score, notes, the tool pick (Internal or Rezi).
- **Out**, in three steps:
  - `cv.job_finished` (a named event) when the worker's task ends; `cv.read_result` on the task then gives the checked `CV_RESULT`: the PDF, the pick, the score after each round against the target, the keywords still missing and those left out because you don't have them, recommendations, the one-page check, and the Rezi resume it made (with the Rezi pick).
  - `cv.job_submitted` (a named event) at your Submit in the CV Tool: the final PDF `CV_Test_<Company>_final.pdf`, the final score and `result.json`.
  - The asker's module (job_search) turns each event into a message for its agent. cv itself messages no asker.

The calls and every field: [Tools](tools.md#the-hand-off-cvtask-and-cvread_result).

## Design: the CV Tool flow

The CV Tool is the cv module's own UI half. The module owns it: it launches the app, feeds it jobs and stops it. It isn't part of the Main Assistant or the core. The app's code sits in the module's folder as `cv/app/cv_tool/`. `app/` is no Python package: the core puts every module's `app/` folder on the import path at startup, so the app keeps its own name (`python -m cv_tool`) and never imports the module's code, and `CompanionApp` passes that folder on to the app's process (`PYTHONPATH`).

```mermaid
flowchart TD
    You(["<b>You</b>"])
    subgraph JobTab["Job search agent's tab"]
        JTalker["<b>Its Talker</b>"]
        JobAgent["<b>Job search agent</b><br/>finds the job, calls job.tailor_cv"]
        JTalker -- "work · questions" --> JobAgent
        JobAgent -- "progress · questions" --> JTalker
    end
    JS["<b>job_search module</b><br/>turns cv on, sends cv.task (for_agent)<br/>hears cv's named events"]
    Main["<b>Main Assistant</b><br/>may send a job too (cv.task)"]
    You <--> JTalker
    You <--> CTalker
    In["<b>Inputs</b><br/>JD as text · base CV as a PDF<br/>(cv.task)"]
    Rezi["<b>Rezi</b> (a scorer only)<br/>1 · API: write and read the text (rezi.* items)<br/>2 · your Chrome: read the score + keywords<br/>✗ its PDF: never downloaded"]

    subgraph CV["cv module"]
        Gate["<b>Job-start gate</b> (JobStartAgent)<br/>work folder · copy of the PDF<br/>loads the rule files"]
        Rules["<b>rules folder</b><br/>SKILL.md + rules/*.md<br/>(workspace\.claude\skills\cv-writing)"]
        Facts["<b>confirmed_facts.json</b><br/>your confirmed facts, as data"]
        Link["<b>CvTool + cv.open_tool / cv.tool_* items</b><br/>the module's link to its UI"]
        Watch["<b>Submit watch</b><br/>follows GET /api/events"]
        subgraph CvTab["cv agent's tab"]
            CTalker["<b>Its Talker</b>"]
            Agent["<b>cv_agent</b><br/>the cv module's worker"]
            CTalker -- "work · questions" --> Agent
            Agent -- "progress · questions" --> CTalker
        end
        Chrome["<b>Your Chrome</b><br/>Claude in Chrome extension<br/>(you watch it here)"]
        subgraph UI["CV Tool: the module's own UI half (its own window)"]
            T1["<b>1 · Job & CV</b>"]
            T2{"<b>2 · Pick</b><br/>Internal or Rezi"}
            T3["<b>3 · First Draft</b><br/>stop for your review"]
            T4["<b>4 · ATS Loop</b><br/>to the target, at most max_rounds<br/>small-text check"]
            Sub["<b>Submit</b><br/>yours, in the app"]
            Headless["<b>Headless Chrome</b><br/>prints the CV's own page"]
            T1 --> T2 --> T3 --> T4
            T4 -- "under the target" --> T4
            T4 --> Sub
        end
    end

    Out["<b>Outputs</b><br/>CV_Test_&lt;Company&gt;_final.pdf<br/>result.json · ready.flag"]

    JobAgent -- "job.tailor_cv" --> JS
    JS --> In
    Main --> In
    In --> Gate
    Rules --> Gate
    Facts --> Gate
    Gate --> Agent
    Agent -- "cv.open_tool · cv.tool_status · cv.tool_round · cv.check_fonts" --> Link
    Link -- "launches and calls the app (CompanionHandover, HTTP JSON)" --> UI
    T3 -- "Send JD and CV to Rezi: rezi_request event" --> Watch
    Watch -- "DeliverMessage: start the First Draft" --> Agent
    Agent -- "the CV text in (rezi.write_resume)" --> Rezi
    Agent -- "reads the score, categories, keywords" --> Chrome
    Chrome -- "app.rezi.ai, signed in as you" --> Rezi
    T4 -- "each round's content" --> Headless
    Headless -- "the local PDF" --> T4
    Sub --> Out
    Sub -- "submitted event" --> Watch
    Agent -. "task ends: cv.job_finished" .-> JS
    Watch -. "cv.job_submitted" .-> JS
    JS -. "DeliverMessage, never into a turn" .-> JobAgent
    T4 -. "Submit: yours" .-> You

    classDef person fill:#e6f0f7,stroke:#2f6f9f,color:#1d1d1b
    class You person
```

Solid arrows are calls; dotted arrows are named events and the messages they become.

**Rezi's PDF is never downloaded.** Rezi only scores the text; the PDF is always the CV's own page, printed by the CV Tool. The worker's prompt says so, and the app takes no PDF from a round.

**The ATS score comes from Rezi,** read in your Chrome. The CV Tool only shows it. With the Internal pick, the CV Tool's own estimate is used instead.

### The First Draft and ATS Loop tabs, close up

These are the same boxes as above, with the calls between the tabs, cv_agent and Rezi.

**First Draft (Rezi picked)**

```mermaid
flowchart LR
    You(["<b>You</b>"])
    T3["<b>Tab 3 · First Draft</b>"]
    Mod["<b>cv module</b><br/>SubmitWatch"]
    Agent["<b>cv_agent</b>"]
    Rezi["<b>Rezi</b><br/>the ATS score"]
    Chrome["<b>Your Chrome</b><br/>Claude in Chrome"]

    You -- "Send JD and CV to Rezi" --> T3
    T3 -- "1 · rezi_request on /api/events" --> Mod
    Mod -- "1 · DeliverMessage: the click is your yes" --> Agent
    Agent -- "2 · rezi.write_resume: the CV text, no resume_id" --> Rezi
    Rezi -- "app.rezi.ai" --> Chrome
    Chrome -- "3 · the score + keywords, read" --> Agent
    Agent -- "4 · cv.tool_round: content, score, keywords, request_id" --> T3

    classDef person fill:#e6f0f7,stroke:#2f6f9f,color:#1d1d1b
    class You person
```

A click made while cv was off sends nothing: the request stays pending on the job, and `cv.tool_status` shows it.

**One ATS Loop round**

```mermaid
flowchart LR
    You(["<b>You</b>"])
    T4["<b>Tab 4 · ATS Loop</b>"]
    Agent["<b>cv_agent</b>"]
    Rezi["<b>Rezi</b><br/>the ATS score"]
    Chrome["<b>Your Chrome</b><br/>Claude in Chrome"]
    Headless["<b>Headless Chrome</b><br/>on this PC"]

    You -- "ask for a tweak, in cv_agent's chat" --> Agent
    Agent -- "true edits: cv.tool_round with the content" --> T4
    T4 -- "the CV's own page in (export_pdf)" --> Headless
    Headless -- "the PDF, small_text" --> T4
    Agent -- "Rezi: rezi.write_resume with its resume_id" --> Rezi
    Rezi -- "app.rezi.ai, the tab reloaded" --> Chrome
    Chrome -- "score · issues · keywords, read" --> Agent
    Agent -- "cv.tool_round with the score fields" --> T4
    T4 -- "Submit: yours" --> You

    classDef person fill:#e6f0f7,stroke:#2f6f9f,color:#1d1d1b
    class You person
```

With the Internal pick there is no Rezi and no Chrome: `cv.tool_round` with the content prints the PDF and the app scores it.

### How cv_agent reaches Rezi today

There are two ways:
- **Rezi's MCP API, through the cv module.** The `rezi.*` items (`mcp.py`, `rezi.py`) call `https://api.rezi.ai/mcp` with your OAuth sign-in token. That covers `rezi.write_resume` (make or update a resume this module made), `rezi.read_resume`, `rezi.get_resume_format`, `rezi.generate_keywords`, `rezi.list_resumes`, `rezi.search_jobs` and `rezi.get_job_details`. No browser is involved.
- **Chrome, through the Claude in Chrome extension** (`chrome = true` in `module.toml`). The prompt allows it only on app.rezi.ai, signed in as you, and only to read the **Rezi Score**, its categories, and the matched and missing keywords.

The CV Tool app never talks to Rezi itself.

**You watch Rezi in your own Chrome.** cv_agent opens the job's Rezi resume in a tab of your normal Chrome, where you're signed in to Rezi, at the First Draft and keeps that tab through the ATS Loop. When it writes through the API, it reloads the tab, so you see the same text it scores. The CV Tool shows no live view of Rezi.

**Signing in to Rezi:** there are two sign-ins, and cv_agent asks for and checks both itself, with no other agent in between:
- **The API's** (OAuth, a 30-day token): `rezi.status` says whether it's signed in. cv_agent asks you with `NEED:`, then runs `rezi.sign_in`, which opens your browser, and checks `rezi.status` again.
- **Chrome's** (app.rezi.ai, for reading the score): when the page shows it signed out, cv_agent asks you with `NEED:` to sign in. Your answer goes back to cv_agent's own task on its tab, and it reloads the page to check.

### The ATS loop, round by round

```mermaid
flowchart TD
    Draft["<b>First Draft</b><br/>in the CV Tool"]
    Edit["<b>1 · cv_agent edits</b><br/>true edits only, with the module's rules in its task:<br/>truth · style · layout"]
    Round["<b>2 · Send the content to the CV Tool</b><br/>cv.tool_round: the edited content"]
    Print["<b>3 · The CV Tool prints its own page</b><br/>headless Chrome on this PC → the local PDF<br/>small-text check on that PDF"]
    Write["<b>4 · Rezi pick: write to Rezi</b><br/>rezi.write_resume (API)<br/>into the resume cv_agent made"]
    Score["<b>5 · Read Rezi's feedback</b><br/>in your own Chrome (you watch there):<br/>score · categories · issues · matched · missing"]
    NoPdf["✗ <b>Rezi's PDF: never downloaded</b><br/>feedback only"]
    Send["<b>6 · Send the score to the CV Tool</b><br/>cv.tool_round: score and lists"]
    Tab["<b>ATS Loop tab</b><br/>that local PDF · score · issues · rounds"]
    Check{"target reached?<br/>or max_rounds used?<br/>or only unbacked terms left?"}
    Ask["A missing term your CVs don't back<br/>→ a question to you, never added"]
    Ready["cv_agent ends its task: CV_RESULT ready<br/>→ cv.job_finished"]
    Submit["<b>Your Submit</b><br/>copies the current local PDF to<br/>CV_Test_&lt;Co&gt;_final.pdf + result.json + ready.flag"]
    Back["the cv module's Submit watch →<br/>cv.job_submitted for the asker's module"]

    Draft --> Edit --> Round --> Print --> Write --> Score --> Send --> Tab --> Check
    Score -.- NoPdf
    Check -- "no" --> Edit
    Check -- "yes" --> Ready --> Submit --> Back
    Score -. "unbacked term" .-> Ask

    classDef rule fill:#fbe9e7,stroke:#b3261e,color:#1d1d1b
    class NoPdf rule
```

**Where the PDF comes from:** at every round, and for the final PDF, it's the CV Tool's own page. The app's code (`export_pdf` in `cvlib.py`) prints it with headless Chrome on this PC. Submit copies that local PDF to `_final.pdf`. Rezi only scores the text.

**The round cap is in code too:** past `max_rounds` score rounds the module refuses another (`CvTool._refuse_past_cap`); a print without a score still works.

## The 5 steps

The worker's prompt (`WORKER_PROMPT` in `worker.py`) follows the CV Tool's tabs.

0. **Set up, in code:** a job comes in through `cv.task`, which starts `cv_agent` on it through the Hub (`StartTask`). Before the worker sees it, the gate makes `work\<date>_<Company>_<Role>` in the worker's workspace, copies the base CV and the JD into it, and puts the rules folder and the confirmed facts into the task in full. The worker says the job is set up and waits until you tell it to start.
1. **Job & CV:** `cv.open_tool` starts the CV Tool, opens the job in it (the JD, and the base CV's content read from the copy) and gives the app's job id. Text the reader couldn't place goes to you as a question.
2. **Pick:** Internal or Rezi, only one. The request's `tool` decides; else you pick in the CV Tool's tab 2 (`cv.tool_status` shows it).
3. **First Draft:** the worker makes true edits to the CV's content and sends them with `cv.tool_round`, which prints the local PDF and gives back any text under 10 pt. With Rezi, it writes the job's Rezi resume, opens it in your Chrome and keeps that tab, reads the score and keywords, and sends them in the same way. Your Send JD and CV to Rezi click is your yes for that write. Then it stops for your review.
4. **ATS Loop:** true edits each round, a new local PDF, the score read again. It stops at the target (90 by default) or more, after at most 5 rounds (`max_rounds`), or when only terms your CVs don't back are left. Such a term comes to you as a question. Text under 10 pt is shortened or asked about, never shrunk.
5. **Submit:** yours, in the CV Tool. It writes `CV_Test_<Company>_final.pdf` and `result.json`. A Submit is never refused: text under 10 pt only shows a warning on screen and in the message. The cv module sees the Submit on the CV Tool's event stream and publishes `cv.job_submitted`; the asker's module wakes its agent with it. The worker doesn't wait for it: when the CV is ready it tells you so and ends its task with `CV_RESULT` status `ready` (everything but your Submit), which goes out as `cv.job_finished`, and it hears of your Submit from one `[cv]` line at its next turn.

**The font floor is 10 pt** by default: the CV Tool's `min_pt` page setting (`<data_dir>\page_settings.json`, allowed 6 to 14). A warning only.

The code behind it is drawn on the [Architecture](architecture.md#the-cv-tool-code-as-built) page.

## Who does what

| Who | Does |
|-----|------|
| **Rezi** (MCP + web app) | A scorer only, with the Rezi pick: holds a new resume for each job (the base is never changed), and its score, categories and matched and missing keywords are read in your Chrome. Its PDF is never downloaded, and its AI writer isn't used. |
| **The CV Tool** (`cv/app/cv_tool`, its own window) | Shows the four tabs, prints the CV's own page as the local PDF, scores it with the Internal pick, keeps the rounds, and holds your Submit. |
| **The worker** (`cv_agent`) | The editor and the truth gate: keeps only wording backed by facts on your CVs or the confirmed facts, adds no skill, title, tool or number you don't have, no keyword stuffing. Drives the CV Tool through the `cv.open_tool` / `cv.tool_*` items and Rezi through the `rezi.*` items and Chrome. Asks you before starting and after the First Draft; tells you when it's ready for your Submit and ends its task. Never uploads or submits anything outside Rezi. |
| **The cv module's code** | Sets up each job (the gate), checks who may call each item, caps the rounds, watches for your Submit and publishes the two named events. |
| **You** | Say when to start, pick the tool if the request didn't, review the First Draft, and press Submit. |

## Wrapper

| Field | Value |
|-------|-------|
| id | `cv` |
| provides | `ITaskAgent`: its worker `cv_agent` (behind `JobStartAgent`), so the Hub lists it and starts its tasks |
| requires / optional | nothing; uses `IModuleDoor`, `IAgentNames` and `IPageOpener`. Its worker's agent id `cv_agent` is claimed in the core (`IAgentNames`, the core's Callers, `core/callers.py`), the way `job_search`'s agent's is (`ProfileAgent`) |
| needs | none (`needs = []`) |
| packages | `pymupdf>=1.24`, `pypdf>=7`, `mcp>=2.3`, `httpx2>=2.10` |
| permissions | `agent.access`: the worker's access list on one card when cv turns on (its workspace, read your CV folder and the output folder, Chrome only for app.rezi.ai). cv turns on when you allow. A later grant reaches the worker live |

## Config

Defaults in `module.toml` in this module's folder; your `config/cv.toml` (gitignored), or `[modules.cv]` in `config/local.toml`, only overrides them.

| Key | Default | Meaning |
|-----|---------|---------|
| `section_order` | Contact, Summary, Skills, Experience, Projects, Education, Awards, Publications | The usual order (`cv.build`) |
| `degree_first_order` | Education right under Skills | Used when the JD requires or prefers a master's |
| `drop_first` | `publications`, `awards` | What goes first when `cv.build`'s page is too long |
| `target_score` | 90 | The ATS score to reach in the ATS Loop (aim 100) |
| `max_rounds` | 5 | ATS Loop rounds before it stops and reports; the module refuses more |
| `paper` | `letter` | US Letter; `a4` later |
| `data_folder` | unset | A folder outside the repo, in the gitignored `config/cv.toml`. Set, it is the worker's workspace; the module's workspace is copied in at its first use |
| `output_dir` | unset: `<workspace>\out` | Where `cv.build` puts a PDF made without a job folder; a relative path is from the module's folder |
| `cv_dir` | `C:/Jobs/CV` (an example; yours in a gitignored config file) | Your CVs, read only. The CV Tool lists the `<cv_prefix>*` CVs here, and the worker never runs a command on a file here. Not a rule for `cv.task`'s `base_cv` or `cv.read`: both take any existing `.pdf`; an `.odt` is refused |
| `cv_prefix` | `CV_Test_` | The start of the PDFs the module makes (`<cv_prefix><Company>.pdf`) and of the CVs the CV Tool lists. It is not a rule for `cv.task`'s `base_cv`, which takes any `.pdf`. Letters, digits, `_`, `-`. Your real prefix goes in the gitignored `config/cv.toml` (or `[modules.cv]` in `config/local.toml`) and `cv/app/cv_tool/cv_tool.local.toml`; the module passes it to the CV Tool (`--cv-prefix`). This page's examples use `CV_Test_` |
| `work_dir` | unset: `<agent.workspace>\work` | Where each job's folder is made, `<date>_<Company>_<Role>` (folder-safe), with its copy of the base CV (`base_<its name>.pdf`, so it's never taken for a tailored CV), `jd.txt` and `job_start.json`. Must be in the workspace, never in `cv_dir`, and in the repo only inside cv's own `workspace/` |
| `rules_dir` | `.claude/skills/cv-writing` (in the workspace) | The cv module's general rules: `SKILL.md`, then every `rules/*.md`, read in full into every job's task. Listed at each job, so a new rule file needs no reload. No `SKILL.md` refuses the job; `""` loads none |
| `job_skills` | `data/confirmed_facts.json` | More files read in full into every job, after the rules: your confirmed facts, kept as data. A missing or empty one refuses the job. Relative paths are from the workspace; `~` is your home folder |
| `[hand_off]` | `callers` `job_search_agent`, `main_assistant`; `modules` `job_search` | Who may use `cv.task` and `cv.read_result`: the agents in `callers`, and the modules in `modules` sending for one of their agents (`for_agent`) |
| `[tool]` | `host` 127.0.0.1, `port` 8771, `data_dir` `<workspace>\cv_tool`, `facts` `<workspace>\data\confirmed_facts.json` | The CV Tool: where it listens (this machine only) and the folders it's given at launch. It also gets `cv_dir`, `cv_prefix`, `rules_dir` and `work_dir`. The page layout, the 10 pt floor included, is `<data_dir>\page_settings.json`, read at every print |
| `soffice` | `C:/Program Files/LibreOffice/program/soffice.exe` | LibreOffice, for `cv.build`'s PDF export |
| `rezi_url` | `https://api.rezi.ai/mcp` | Rezi's MCP server (`https://` only; `http://` only on this machine) |
| `token_file` | `""`: `%LOCALAPPDATA%\assistant\cv\rezi_token.json` | Where the 30-day Rezi token is kept; refused inside the repo |
| `callback_port` | 33418 | The sign-in comes back to `http://127.0.0.1:<port>/callback` |

The worker's table, `[agent]`, takes the same keys as `job_search`'s agent. They are its access list:

| Key | Default | Meaning |
|-----|---------|---------|
| `enabled` | `true` | `false`: the menu only, with no worker and no card |
| `agent_id` | `cv_agent` | Its id |
| `workspace` | `workspace` (the module's own `modules\cv\workspace\`, gitignored; a relative path is from the module's folder) | Its working folder and home (the only one it writes): `work\`, `out\`, `data\`, `cv_tool\`, `.claude\skills\cv-writing\`. A change here asks you again on the access card |
| `read_dirs` | `C:/Jobs/CV` | Folders it reads; the output folder is added when it's outside the workspace |
| `tools`, `chrome` | `default`, `true` | Its tools; Claude in Chrome, only for app.rezi.ai |
| `permission_mode`, `permission_timeout` | `acceptEdits`, `600.0` | Sessions start in Manual |
| `transcript` | `cv_agent.jsonl` | Its session's log |
| `repo_claude_md` | `false` | It skips the repo's CLAUDE.md and gets the short developer rules in its prompt |
| `named_only` | `true` | A free pick (`hub.start` with no agent) never lands on it; anyone may still name it |

## Code and tests

Everything is in this module's folder, `src/assistant/modules/cv/`:

- `module.py` (`CvModule`: the wrapper, its config check `settings`, the worker's wiring, every menu item, the two named events; `CallerMenu`), `module.toml` (the defaults), `worker.py` (the worker's prompt and its `[agent]` check), `job_start.py` (`JobStart`: the job's folder, the copy and the rules; `JobStartAgent`: the gate the Hub reaches the worker through), `handoff.py` (the `CV_REQUEST`, `CV_JOB` and `CV_RESULT` lines, `read_jd_file`, `result_view`, `job_finished`), `tool.py` (the CV Tool's side: `tool_settings`, `tool_content`, `CvTool` on `CompanionHandover`), `submit_watch.py` (`SubmitWatch`, `SeenSubmits`), `reply.py` (a Submit passed on once, and the message texts), `content.py` (`CvContent`, the eight sections; `from_pdf`), `pdf_read.py` (`read_pdf`: a CV PDF as sections, with the read check), `rezi.py` (`ReziTools`: the `rezi.*` items' work, `check_tools`, the error mapping), `guard.py` (`ResumeGuard`), `rezi_json.py` (`read_rezi`: Rezi's resume JSON as sections; `write_rezi`: sections into Rezi's real format), `order.py` (`SectionOrder`, `wants_masters`), `data.py` (`CvRequest`, `CvJob`, `SkillRef`, `CvResult`, `Round`, `ResumeRef`), `odt.py` (`OdtWriter`, `LAYOUTS`; `read_odt` only for the writer's own tests), `pdf.py` (`PdfExport`, `PageCheck`), `build.py` (`build_cv`: write, export, check, fit to one page; the `.odt` stays in a temporary folder, only the PDF comes out), `compare.py` (`FieldCompare`, `Comparison`), `report.py` (`ReportWriter`), `mcp.py` (the Rezi connection: `McpClient`, `TokenStore`, `LoopbackCallback`)
- `app/cv_tool/`: the CV Tool app, the module's UI half (`server.py`, `cvlib.py`, `static/`, `assets/`, `cv_tool.toml`; `python -m cv_tool`). `app/` is no package: the core puts it on the import path (`add_app_folders`), so the app keeps its own name and never imports the module. Its folder defaults are in the module's workspace (`cv/workspace/cv_tool`, `cvs`, `.claude/skills/cv-writing`); your own go in the gitignored `cv_tool.local.toml`. Run by hand from `app/`: `python -m cv_tool`
- `ruff.toml`: cv's own lint rules (the per-file ignore for `app/cv_tool/cvlib.py`: its short names, lambdas and `zip`s kept as they were), extending the root `pyproject.toml`, so every root setting still applies here
- Planned: retiring the separate Rezi helper kind in `task_agents`, as its own step
- Needs: the packages in `module.toml` (`pymupdf` for the CV Tool app, `pypdf` for reading a CV PDF and the page check, `mcp` and `httpx2` for Rezi; `scripts/install_module_packages.py` installs a module's `packages`), Chrome for the CV Tool's printing, and LibreOffice (`soffice`) only for `cv.build`
- `docs/`: this page, [Architecture](architecture.md), [Tools](tools.md) and `docs.toml`. These are the module's docs
- `tests/`: its own tests, run with `pytest src/assistant/modules/cv/tests`; every cv test lives here, and shared helpers come only from the [test kit](../../../../../docs/api/testkit.md) (`assistant.testkit`), never from `tests.*`. `fake_rezi.py` is a fake Rezi: the `mcp` package's own server with an in-memory OAuth sign-in and Rezi's tools in its real format, reached without the network. `test_cv.py` covers the config, order and data; `test_build.py` the one page (one test uses real LibreOffice); `test_compare_report.py` the compare and the report; `test_rezi_mcp.py` the connection; `test_rezi_items.py` and `test_rezi_format.py` the `rezi.*` items, the guard and Rezi's format; `test_worker.py` the worker and `cv.read`; `test_pdf_read.py` the PDF reader (lines, joins, small caps, the read check, real PDFs; one test uses LibreOffice); `pdf_fixture.py` writes a test CV as a real text PDF; `test_handoff.py` the contract, end to end through the Hub with a fake `claude`; `test_callers.py` who may call what; `test_reply_delivery.py` a Submit passed on once; `test_job_start.py` the job start: names, copy, refusals, the gate, end to end through the Hub; `test_tool.py` the CV Tool's side: the content in the app's shape, the rules folder, the pick, the items against a fake CV Tool, the Submit watch; `test_cv_tool.py` the CV Tool app itself: a job from the module, a round, Submit's final PDF, the small-text measure, and the server's guard, JSON-only posts and quit; `test_layout.py` and `test_packages.py` the folder's layout and that every imported package is in `module.toml`

## Build state

Every box of the flow is built. This table says where each one is in the code.

| Box | State | What the code shows |
|---|---|---|
| Each agent's own Talker (job search agent, cv agent) | Built | Every agent tab is a pair, its own Talker and its own worker (`talker`: one Talker per agent tab). A tab's Talker starts the first time you use the tab |
| Job search agent | Built | `job_search`: its `job.tailor_cv` turns cv on and sends `cv.task` for its agent; it hears `cv.job_finished` and `cv.job_submitted` |
| Inputs (cv.task) | Built | `cv.task` takes the JD as text or a file and any `.pdf` as the base CV, and starts `cv_agent` itself, as the asker's child task |
| Job-start gate | Built | `JobStartAgent` and `JobStart` in `job_start.py`: the folder, the copy, `rules_dir` (`SKILL.md` + `rules/*.md`) and `job_skills` |
| Rules folder, confirmed_facts.json | Built | Read from the worker's workspace (`.claude\skills\cv-writing\`, `data\confirmed_facts.json`) at every job |
| cv_agent | Built | The 5-step prompt, `WORKER_PROMPT` in `worker.py` |
| Rezi | Built | The `rezi.*` items |
| CV Tool, four tabs, the pick, First Draft, ATS Loop, Submit | Built | `app/cv_tool/` has the server (port 8771, the local-only guard, JSON-only posts, `/api/quit`, the `app_kit` window) and the engine |
| Links: open the job, `cv.tool_*` items | Built | `tool.py` (`CvTool` on `CompanionHandover`) and the items in `module.py` |
| Small-text check (10 pt) | Built | The app measures every text span (`font_sizes`); `cv.tool_round` and `cv.check_fonts` give it back; at Submit it's a warning only (`small_text` in `result.json`, on screen and in the message), never a refusal |
| Outputs: final PDF, result.json | Built | Submit writes `CV_Test_<Company>_final.pdf`, `result.json` and `ready.flag`; the module's Submit watch publishes `cv.job_submitted` at once, and `cv.tool_result` returns them |
| The old one-page path | Built, not used by the prompt | `cv.build`, `cv.compare` and `cv.report` are still on the menu for the worker |
| The app's by-hand file paths | Built, not used by the module | `inbox\`, `rezi_requests\results\` and `outbox\` in the CV Tool's data folder |
| Retiring the Rezi helper kind | Not built | `[agents.rezi]` is still in `task_agents`' `module.toml` |
