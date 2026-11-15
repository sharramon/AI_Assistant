# job_search: the job agent and its menu

## Purpose

The job agent, bundled with its own module: one big agent (id `job_search_agent`) that works in the job project ([job project](job-project.md)), applies to one job per session and runs job searches, plus its `job.*` menu. Off at launch (turn it on with `modules.on`). Design: [working together](../../../../../docs/architecture/agents.md#working-together).

## Wrapper

| Field | Value |
|-------|-------|
| id | `job_search` |
| provides | [`ITaskAgent`](../../../../../docs/api/agents.md#itaskagent), the job agent (only the Hub calls it) |
| requires / optional | none; uses `IModuleDoor`, `IAgentNames` and `IPageOpener` (`AGENT_USES`) |
| needs | none (`needs = []`, [`Manifest.needs`](../../../../../docs/api/modules.md#manifest)): turning job_search on turns on only job_search. cv comes on only when the job agent needs a CV: its `job.tailor_cv` turns cv on then ([on-demand chaining](../../../../../docs/architecture/modules.md#dependencies); in Manual cv_agent's access card shows at that moment), sends `cv.task` for the agent and hears cv's named events. If cv can't come on (a Deny, a failure, or no answer in `cv_wait` seconds), the agent is told and asks you whether to use your chosen PDF untailored. The code reaches cv only through `ActivateModule`, its menu (`cv.task`) and its named events |
| packages | none (its job UI and searches run with JobRadar's own Python) |
| permissions | `agent.access`: it asks for its config's access list when turned on ([access lists](../../../../../docs/architecture/permissions.md#access-lists-built)) |

## Config

Defaults in `module.toml` in this module's folder, with their comments; your `config/job_search.toml` (top-level keys, gitignored; `[modules.job_search]` in `config/local.toml` still works, last) only overrides them, key by key ([how a module's config is built](../../../../../docs/api/core.md#app)). `config/default.toml` has no section for it.

The keys are `ProfileAgent`'s, plus the module's own. The agent's keys are its access list, asked for on one card ([`access_items`](../../../../../docs/api/infra.md#agent_access)).

| Key | Default | Meaning |
|-----|---------|---------|
| `cv_wait` | `600.0` | Seconds `job.tailor_cv` waits for cv to come on, your answer on its card included |
| `agent_id` | `job_search_agent` (in code: the module id plus `_agent`) | The agent's id |
| `workspace` | `"workspace"` | The agent's working folder: the module's own `workspace/` (gitignored). A relative path is from the module's folder ([`in_module_folder`](../../../../../docs/api/infra.md#agent_access)) |
| `data_folder` | unset | A folder outside the repo, set in the gitignored `config/job_search.toml`. Set, it is the agent's workspace instead (below) |
| `documents` | `""` | Your CV folder, read and write, outside the repo; set in a gitignored config file. It joins `write_dirs` |
| `read_dirs` | `["C:/Jobs", "C:/Projects/Resume"]` | Folders it reads: the rest of the job material and JobRadar |
| `python` | `"C:/Projects/Resume/.venv/Scripts/python.exe"` | JobRadar's Python, any arguments |
| `tools` / `chrome` | `"default"` / `true` | Its tools; the Claude in Chrome tools |
| `permission_mode` / `permission_timeout` | `"acceptEdits"` / `600.0` | Manual modes only: every session starts in Manual |
| `transcript` | `"job_search_agent.jsonl"` | Its session's log |
| `repo_claude_md` | `false` | The agent skips the repo's CLAUDE.md and gets the short developer rules in its prompt; its project's own CLAUDE.md, in its workspace, still loads |

**Your data folder:** with `data_folder = "C:/…"` (outside the repo), that folder is the agent's workspace (the job project, its state, scripts and `job_paths.json`). At its first use the module's own workspace is copied in (`copy_job_data`, never moved or deleted) and the copy's relative `job_paths.json` paths (the `cv_output` link into cv's workspace) are written absolute, from the old place (`fix_copied_paths`); the new workspace asks with a new access card. Unset, nothing moves ([`data_folder`](../../../../../docs/api/infra.md#agent_access)).

`[ui]` (`[modules.job_search.ui]` in `config/local.toml`; optional, not part of the access list): `script` (default `<workspace>/Recruiters/scripts/job_ui.py`), `python` (default the module's `python`, JobRadar's), `port` (8781), `page` (`/tracker`). With no script or Python, the agent still runs and `job.open_ui` says what's missing.

## Code and tests

- `src/assistant/modules/job_search/module.py` (`JobSearchModule`, `job_config`, `copy_job_data`, `JOB_PROMPT`, the `cv_*_text` messages), `ui.py` (`JobUi`, `ui_settings`), `module.toml` (defaults, `needs`, `packages`)
- `tests/` in this folder, on the [test kit](../../../../../docs/api/testkit.md) only: `test_job_search.py` (the agent, its menu, the job UI, its config under `module.toml`, cv left off at start, `job.tailor_cv` turning a fake cv on, a Deny, a failure and the `cv_wait` timeout), `test_cv_events.py` (cv's named events) and `test_layout.py`. The stand-in job UI is `fake_job_ui.py` in the test kit (`FAKE_JOB_UI`); `CompanionApp`'s command-line mode is tested in `tests/test_app_kit.py`
- `docs/`: this overview, [Architecture](architecture.md), [Tools](tools.md) (generated from its menu), [the job project](job-project.md), and `docs.toml` (its docs tab and group)
