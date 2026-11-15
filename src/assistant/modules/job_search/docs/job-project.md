# Job project

The job project is a Claude Code project: a `CLAUDE.md`, six skills in its `.claude` folder, scripts, and files that hold all its state. It applies to jobs, one per Claude session, and runs job searches. This page says where it lives in the app and how it's shaped (its shape was checked 2026-11-04).

## Where it lives

The job agent works in the module's own folder, `src/assistant/modules/job_search/workspace/` (the `workspace` key's default; gitignored, never committed; pytest skips it). With `data_folder` set in the gitignored `config/job_search.toml`, a folder outside the repo is its workspace instead, and the module's workspace is copied into it at its first use ([Config](README.md#config)). The workspace is a copy of the job project; your documents folder (`C:\Jobs\CV` in this page's examples) keeps the rest:

| In the workspace | Left in your documents folder (`C:\Jobs\CV`) |
|---|---|
| `CLAUDE.md`, `.claude/skills/` (the six skills and their scripts), `Recruiters/scripts/` (the live scripts and their tests), `Recruiters/docs/` (all job state: the queue, applications, keywords, the company registry, the job UI's pages and state), `recruiters_tracker.csv`, `outreach_messages.md` | Your CVs (`.pdf`, `.odt`), `2025/`, `2026/`, `CoverLetter/`, `StartUp/`, `UnderRadar/`, `_upload/`, the old history (`Recruiters/docs/archive`, `backups`, `cv_drafts`), the one-off `tmp_*` scripts and `backups`, `handoff.ps1`, `next_job.ps1`, the launchers |

- **One paths file.** Every script in the workspace reads the folders outside it from `workspace/job_paths.json` through a small helper beside it, `job_paths.py` (`documents`: your CV folder; `jobs`; `jobradar` and `jobradar_python`: JobRadar and its Python; `cv_output`: the tailored CV PDFs the job UI shows, by default `../../cv/workspace/out`, the cv module's own output folder, where cv writes new CV PDFs when its `output_dir` is unset). A relative path is from the workspace. Any key may point anywhere, outside the repo too: put it in `job_paths.local.json` beside the file (gitignored), which overrides it. Paths inside the workspace (`Recruiters/docs`, the scripts) come from the helper's own place. Change a path there, never in a script.
- **Your documents** stay outside the repo: job_search's `documents` key names the folder, read and write, set in a gitignored config file (`config/job_search.toml` or `config/local.toml`).
- **JobRadar's Python** runs the scripts (the `python` key); nothing new is installed.
- **The job UI:** `job.open_ui` runs the workspace's `Recruiters/scripts/job_ui.py` (`ui_settings`' default in `ui.py`).
- **The CV for a job:** the agent calls `job.tailor_cv`, and the module sends `cv.task` for it. The job descriptions saved by `save_jd.py` sit in the workspace, which cv doesn't read, so the agent sends `jd_text` rather than `jd_file`.
- **Memory:** the job agent's memory notes are under the workspace's own key in `~/.claude/projects/` (Claude Code derives the key from the workspace's path).

The sections below describe the project as it runs on its own from `C:\Jobs\CV`, outside the app. Inside the app, the job prompt (`JOB_PROMPT`) replaces `handoff.ps1` with a final report (or a `HANDOFF:` line), and the Hub starts each session instead of `next_job.ps1`.

## The project in one picture

```mermaid
flowchart TD
    You(["<b>You</b><br/>double-click start_job.cmd<br/>or type in a Claude window"])
    Start["<b>next_job.ps1</b><br/>goes to C:\Jobs\CV · reads next_prompt.txt"]
    Session["<b>One fresh claude session per job</b><br/>first prompt = next_prompt.txt<br/>reads CLAUDE.md and the six skills"]

    subgraph Skills["Skills: .claude/skills"]
        Apply["<b>apply-session</b><br/>one application per session"]
        Fill["<b>fill-application</b><br/>fill a form, stop before Submit"]
        Sweep["<b>company-sweep</b><br/>the search run (Python scripts)"]
        LinkedIn["<b>linkedin-job-pass</b><br/>read-only LinkedIn in Chrome"]
        Compile["<b>job-list-compile</b><br/>the 50/30/20 apply list"]
        Outreach["<b>outreach</b><br/>draft recruiter messages, never send"]
    end

    subgraph Files["Files: all state lives here, not in the chat"]
        Apps["<b>Recruiters/docs/applications/</b><br/>QUEUE.md · one .md per application<br/>answer_bank.md · next_prompt.txt"]
        Docs["<b>Recruiters/docs/</b><br/>job_criteria.md · company_boards.json<br/>applications_log.md · auto_apply.md<br/>open_items.md · cv_guide.md"]
        CVs["<b>CVs</b><br/>CV_Test_* .odt source · .pdf sent<br/>2025/ · 2026/ · CoverLetter/"]
        Lists["<b>Company lists</b><br/>StartUp/docs/ · UnderRadar/docs/<br/>recruiters_tracker.csv"]
    end

    subgraph Outside["Outside the folder"]
        Chrome["<b>Chrome, your account</b><br/>Claude in Chrome: forms · LinkedIn<br/>the Google Sheet"]
        Boards["<b>Job boards over HTTP</b><br/>Greenhouse · Ashby · Lever<br/>Workday · Indeed"]
        Radar["<b>JobRadar</b><br/>its Python runs the sweep<br/>jobs.db read-only"]
    end

    Handoff["<b>handoff.ps1</b><br/>opens the next session in a new window<br/>kills this claude.exe 12 s later"]

    You --> Start --> Session --> Skills
    Skills -- read · write --> Files
    Skills --> Outside
    Session -- end of a job --> Handoff
    Handoff -. next job .-> Start

    classDef person fill:#e6f0f7,stroke:#2f6f9f,color:#1d1d1b
    classDef module fill:#dbe9f4,stroke:#2f6f9f,color:#1d1d1b
    classDef file fill:#ffffff,stroke:#8a877c,color:#1d1d1b
    classDef later fill:#f2f1ee,stroke:#8a877c,stroke-dasharray:5 4,color:#5f5e58
    classDef step fill:#efeaf7,stroke:#6b4fa0,color:#1d1d1b
    class You person
    class Start,Session,Apply,Fill,Sweep,LinkedIn,Compile,Outreach module
    class Apps,Docs,CVs,Lists file
    class Chrome,Boards,Radar later
    class Handoff step
```

**Blue:** the session and its skills. **White:** files in the folder. **Dashed:** outside the folder. **Purple:** the hand-off to the next job.

## What starts a job

`start_job.cmd` runs `Recruiters\scripts\next_job.ps1`. That script goes to `C:\Jobs\CV`, reads `Recruiters\docs\applications\next_prompt.txt` (if it's missing, a fixed "Next job…" prompt) and starts an interactive `claude.exe` with that text as the first prompt. There is no loop: each job is one session, and the session itself starts the next one.

## One fresh session per job, and the handoff

At the end of a job, the `apply-session` skill rewrites the "Next session" note in `QUEUE.md` and `next_prompt.txt`, then runs `handoff.ps1`. That script opens a new window running `next_job.ps1`, so the next job starts in a fresh session, and kills the old `claude.exe` 12 seconds later. Nothing is carried over in the chat: the next session learns where things stand from the files.

## Inputs and outputs

| | What |
|---|---|
| **Inputs** | The first prompt (`next_prompt.txt`); the top row of `QUEUE.md` and its "Next session" note; the job's own `.md` if it's half done; the form defaults in `auto_apply.md`; `answer_bank.md`; the CV made for that company (`.pdf` to upload); the posting in your logged-in Chrome; the cap of 3 applications per company, from the log and the Sheet |
| **Work** | `apply-session` with `fill-application`: Claude fills every field in Chrome. You tick consent boxes and CAPTCHAs and press Submit |
| **Outputs** | One application file (`<date>_<company>_<role>.md`), a row in the Google Sheet (the source of truth for applications), a line in `applications_log.md`, the Done table in `auto_apply.md`, an updated `QUEUE.md` and a new `next_prompt.txt` |

Claude fills the form; you submit. The project never submits or sends anything itself.

## The skills

The `.claude` folder holds only `skills/`: no settings, agents, commands or MCP config, and the folder isn't a git repo. Permissions come from your user-level Claude settings.

| Skill | What it does |
|---|---|
| `apply-session` | One application per session: picks the job, runs the form, logs it, writes the next prompt and runs `handoff.ps1` |
| `fill-application` | Fills one application form in Chrome and stops before Submit. Has a script for the CV's bullets (`odt_bullets.py`) |
| `company-sweep` | The search run over the job boards. Has the scripts `sweep.py`, `detect_ats.py` and `discover.py` |
| `linkedin-job-pass` | Goes through LinkedIn in Chrome, read-only |
| `job-list-compile` | Turns search results into the 50/30/20 apply list, which becomes new `QUEUE.md` rows |
| `outreach` | Drafts messages to recruiters; never sends them |

## The folders

| Folder | What it holds |
|---|---|
| Top level | `CLAUDE.md`, `start_job.cmd`, the base `CV_Test.pdf` and the CVs made for each company (`CV_Test_<Company>`, `.odt` and `.pdf`) |
| `Recruiters/` | Everything else: the queue and application files (`docs/applications/`), the criteria, logs and registry (`docs/`), the scripts (`scripts/`), `recruiters_tracker.csv` |
| `2025/`, `2026/` | Older CVs |
| `CoverLetter/` | Cover letters |
| `StartUp/` | Startup companies to search, with their funding rounds (`docs/`) |
| `UnderRadar/` | A map of established companies to search (`docs/`) |

The parent folder, `C:\Jobs`, holds the rest of the job material (cover letters, interviews, transcripts, info, pictures, prize proof); the job project reads it as needed.

## How a search runs

`CLAUDE.md`'s rule: Claude confirms with you before running any search.

1. **`company-sweep`:** syncs the registry (`company_boards.json`) from the StartUp and UnderRadar docs, then runs `sweep.py --days 14` with JobRadar's Python (10 to 15 minutes). It covers every tracked board, Indeed and keyword searches. Then it fixes boards that failed, runs web searches, checks the boards that only work in Chrome (Meta, Google, Apple…), and finds new companies with `detect_ats.py` and `discover.py`.
2. **`linkedin-job-pass`:** the recommended feed and keyword searches on LinkedIn, read-only, under 10 minutes, 8 to 20 seconds between pages.
3. **Screening and the list:** the results are checked against `job_criteria.md` (H-1B sponsorship, mid level, no contract roles, the caps), then `job-list-compile` builds the list, split 50/30/20 between startups, big tech and safer bets, as new `QUEUE.md` rows.
4. **Log:** the run is logged in `job_criteria.md` §6.

A search run is long, mostly HTTP and web searches, and needs Chrome only for some boards and LinkedIn. Applying is short per job but needs Chrome on your logged-in profile and your hand on Submit.

## JobRadar

JobRadar (`C:\Projects\Resume`) is a separate code project: a Streamlit app for finding jobs and scoring how well they fit, with its own `CLAUDE.md` and docs. The job project only borrows its Python environment (`.venv`, which has jobspy) to run the sweep scripts, and reads its `data\jobs.db` as leads. It never changes either. JobRadar is a data source, not part of the per-job flow.
