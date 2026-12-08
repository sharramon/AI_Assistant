# Leaner tests: a faster suite, the old one-page cv path retired, cleanup that runs by itself

> **Status: built (waiting on you) (2026-12-08).** Approved the same day with every recommendation below, the cap lifted for this change. What's left: a restart of the app, so the running cv module drops the three items, then the hand checks.

## As built

| | Before | After |
|---|---|---|
| The whole suite on this PC | 194 to 206 s | 94 s |
| Test cases | 1,100 | 943 |
| The cv tests | 174 cases, 91.5 s | 113 cases, 19.5 s |

- **Part 1:** `PING_TIMEOUT` in `app_kit/companion.py`; the root `conftest.py` sets it to 0.2 s.
- **Part 2:** `cv.build`, `cv.compare` and `cv.report` are gone, with `build.py`, `report.py`, `pdf.py`, `order.py`, `odt.py`, `FieldCompare`, `with_defaults`, the guessed Rezi shapes and five `module.toml` keys. The heading tables that live code uses moved from `odt.py` to `content.py`.
- **Part 3:** the flagged tests are deleted, shrunk or merged, in every slice. `tests/test_core_tidy.py` is gone. The one-time copy from `data/permissions.toml` (`copy_old_grants`) went with its two tests.
- **Part 4:** `scripts/test_audit.py`, with `tests/test_test_audit.py`. CI runs it after the tests. It prints no dead code and no expired tripwire today, and eight tests over 1 s.
- **Skills:** `tests` is named in `CLAUDE.md`; `batching`, `app-update` and `architecture-check` point at it.

**Kept after a second look**, each the only guard of something live: the two "declares its named events" tests (`html_viewer`, `temp_ui`), the pywin32 path test in cv, and the two tripwires of question 5.

**Marked, not deleted** (`# audit: used by ...`): `open_cards` in the permissions handler and `result_line` / `read_job` in cv's `handoff.py`, which only tests call, as helpers; the four token-storage methods in cv's `mcp.py`, which the mcp package calls.

**Left open:**
- `CvResult` still has `report_path`, `check_copy`, `compare`, `match_ok` and `approved_by_user`. They are part of the `CV_RESULT` line, so removing them is a contract change.
- `config/permissions.toml` still holds a saved grant for a LibreOffice command that cv no longer runs.
- `voice_in` (about 30 s) and `html_viewer` are the slow files now (question 6).
- 130 tests reach into private attributes or monkeypatch; 65 of those reads are `app._lifecycle._active`, to get a module's object. A public helper in `assistant.testkit` would remove most of them.
- The line numbers in the list at the end are of the tree before this build.

**Asked:** "There seems to be a ton of bloat in the tests. Every time I make an edit, it takes ages." Then: qualify the tests ("if they test something that is now defunct, or test just to test"), retire the old one-page cv path, and "we need cleanup to be automatic".

**Why:** the whole suite takes 194 to 206 s for 1,100 tests, and a build ran it five times in 23 minutes on 2026-12-08. Half of the time is the cv tests. An audit of all 962 test functions found 113 (12%) that are defunct, check nothing, pin wording or repeat another test, and 27 more sound tests of a cv path the workflow no longer uses.

**Already done (2026-12-08):** the [`tests`](../../.claude/skills/tests/SKILL.md) skill: which tests to run while building, what makes a test worth writing, how to keep one fast, and that a removed feature's tests go in the same change.

## What was measured

| Where | Time | Tests |
|---|---|---|
| `cv` | 91.5 s | 174 |
| `tests/` (core) | 45.5 s | 585 |
| `voice_in` | 33.0 s | 160 |
| `html_viewer` | 12.2 s | 26 |
| everything else | 9.8 s | 155 |

- **The 1-second ping.** `CvModule.start` asks whether the CV Tool already runs (`cv/module.py`, `self.tool.running()`). In a test nothing listens on that port, and on Windows the failed connect lasts the whole 1 s timeout of `CompanionApp.ping`. Profiled on one test: 4.0 s of 4.9 s. `job_search` and `html_viewer` ping the same way.
- **An app per input.** `call()` in `cv/tests/test_build.py` and `test_compare_report.py` starts and stops an `App` for every item call: 13 starts in one test. The two files take 39 s. Both test only the old one-page path.

## The four parts

### 1. The ping doesn't wait in tests

- **Approach:** the ping's timeout becomes a module-level value in `app_kit/companion.py` (`PING_TIMEOUT = 1.0`), used by `ping` and `_answers_200`. The root `conftest.py` sets it to 0.2 s for every test, next to the card timeouts it already shortens. No module code changes.
- **Touches:** `src/app_kit/companion.py`, `conftest.py`, the `app_kit` API page.

### 2. Retire the old one-page cv path

- **Removed:** the items `cv.build`, `cv.compare` and `cv.report`, with `build.py`, `report.py`, `FieldCompare` in `compare.py`, the `.odt` reader and writer that only they use, `order.choose` and `wants_masters`, and the keys in `module.toml` only they read. `Comparison` stays: `CvResult` uses it.
- **Also removed, found by the audit:** `with_defaults` (the core merges `module.toml` itself), and the Rezi JSON shapes guessed before the real format was seen on 2026-11-07.
- **Tests removed with it:** `test_build.py` and most of `test_compare_report.py`, the four guessed-shape tests in `test_rezi_items.py`, and the `odt_path` refusals inside four other tests. About 33 tests.
- **Before deleting each file:** one Grep for its names outside the path, so nothing live goes with it.
- **Touches:** `src/assistant/modules/cv/` (code, `module.toml`, tests, `docs/`), the module library page, the contract surface file if the item arguments are in it.

### 3. Delete or merge the flagged tests

The per-test list is [at the end](#the-flagged-tests). Delete the defunct and no-check tests, shrink the wording tests to the lines that check behaviour, merge the duplicates into the test named beside each. Each deletion is checked against the source first; a test the check shows to be the only guard of something live is kept.

### 4. Cleanup that runs by itself

A script, `scripts/test_audit.py`, that needs no judgement and prints three lists:

1. **Dead code kept alive by tests:** a function or class under `src/` that only test files name. This is how the `.odt` reader and `with_defaults` were found by hand.
2. **Tripwires past their date:** a test under a `# tripwire: delete when <note> is archived` comment whose note is in `docs/next-steps/archive/`.
3. **Slow tests:** every test over 1 s in the last run, with no comment saying why.

- **Where it runs:** in CI, which fails on lists 1 and 2 and only prints list 3 (CI machines are slower than this PC). The `tests` skill runs it once at the end of a build, and `architecture-check` gets one line: "the tests of anything this chunk removed are deleted".
- **What stays a judgement:** whether a test checks anything real. No script finds that. The `tests` skill sets the rule when a test is written; the audit of 2026-12-08 can be rerun by hand when the suite grows.

## Hand checks

- [ ] `.\.venv\Scripts\python -m pytest -q` passes and takes under 90 s on this PC.
- [ ] A cv job from the job tab still reaches Submit with `cv.build`, `cv.compare` and `cv.report` gone (sitting 7).
- [ ] `.\.venv\Scripts\python scripts\test_audit.py` prints three empty lists, and fails after a function is left with only a test naming it.

## Open questions

1. **The cap.** 55 notes wait on a hand check, over the cap of 10. Lift it for this change? **Recommended: yes.** Parts 1, 3 and 4 change no app behaviour, and part 2 removes three items the worker's prompt never names.
2. **How far part 2 goes.** Remove `with_defaults` and the guessed Rezi shapes in the same pass? **Recommended: yes**, each after its own Grep.
3. **What fails CI.** Dead code and expired tripwires fail it; slow tests are only listed. **Recommended as written.**
4. **Naming the skill.** One line in `CLAUDE.md` under Workflow ("Running or writing tests: use the `tests` skill"), and "see the `tests` skill" where `batching` rule 4 and `app-update` say "run the tests". **Recommended: yes.**
5. **Two borderline tripwires.** `tests/test_module_docs.py:50` (each module's docs group) and `tests/test_module_folders.py:673` (no module-only test file in `tests/`) need a hand edit for every new module, but they do stop a quiet regrouping. **Recommended: keep both.**
6. **The other slow files.** `voice_in` (33 s) and `html_viewer` (12 s) start real servers and wait out real timeouts. **Recommended: a second pass after this one**, with the `tests` skill's speed rules, not in this note.

## The flagged tests

From the audit of 2026-12-08. Line numbers are of that day's working tree. Paths without a folder are under `tests/`; `<module>/` means `src/assistant/modules/<module>/tests/`.

**Defunct (27):**
- `test_agents.py:275`; `test_events_never_control.py:48`; `test_module_docs.py:44, 112`; `test_module_folders.py:504, 591, 635, 687, 746`
- `test_permissions_handler.py:69, 81` (with `copy_old_grants`); `test_worker_parts.py:165` (keep its `prefixes` line)
- `voice_notes/test_voice_notes.py:112`; `temp_ui/test_temp_ui.py:41`
- `agent_hub/test_agent_hub_parts.py:180`; `agent_hub/test_saved_state.py:117`; `talker/test_talker.py:28`; `main_assistant/test_main_assistant.py:38`; `console_io/test_console_io.py:17`
- `cv/test_build.py:57, 79`; `cv/test_cv.py:36`; `cv/test_rezi_mcp.py:216`; `cv/test_rezi_items.py:88, 102, 113, 286`

**No real check (27):**
- `test_app_kit.py:225, 232`; `test_contract_versions.py:53`; `test_core_tidy.py:17, 22`; `test_find_modules.py:79`; `test_honest_manifests.py:44, 98, 108`; `test_manifest.py:22`; `test_module_folders.py:834`
- `test_outside_modules.py:94`; `test_permissions.py:17, 66`; `test_question_kinds.py:31, 44`; `test_usage_meter.py:35`
- `voice_in/test_voice_contracts.py:38, 43, 57, 64`
- `job_search/test_cv_events.py:58`; `talker/test_talker_snips.py:29`; `task_records/test_task_records.py:58`; `usage/test_usage_module.py:23`
- `cv/test_cv.py:25`; `cv/test_tool.py:78`

**Pins wording or layout (36):**
- `test_agent_tabs.py:185`; `test_contract_surface.py:38`; `test_docs_true_now.py:28`; `test_edit_note.py:75`; `test_install_module_packages.py:39`; `test_menu.py:87`; `test_module_docs.py:50, 75, 120`; `test_module_folders.py:290, 490, 519, 541, 573, 673, 703`; `test_module_layout.py:119`
- `test_question_kinds.py:48`; `test_replay_tasks.py:63`; `test_worker_parts.py:133, 144`
- `voice_in/test_voice_contracts.py:53, 144`; `voice_notes/test_voice_notes.py:104`; `html_viewer/test_html_viewer.py:577`; `temp_ui/test_temp_ui_snips.py:52`
- `talker/test_talker_prompt.py:10`; `talker/test_talker_parts.py:74`; `talker/test_talker_snips.py:67`; `job_search/test_job_search.py:256`; `task_agents/test_task_agents.py:126, 199` (keep the `kind_configs` lines of 199)
- `cv/test_worker.py:68`; `cv/test_cv_tool.py:105`; `cv/test_compare_report.py:119, 131`

**Duplicates (23), each merged into the test that already covers it:**
- `test_agents.py:289`; `test_app_kit.py:183`; `test_core_tidy.py:10`; `test_mcp_door.py:178`; `test_module_docs.py:130`; `test_module_folders.py:163, 824`
- `test_permissions_handler.py:363`; `test_self_reload.py:34`; `test_usage_meter.py:25`
- `voice_in/test_voice_contracts.py:148`; `voice_notes/test_voice_notes.py:151`; `temp_ui/test_taskbar_flash.py:40`
- `agent_hub/test_agent_hub_parts.py:135`; `agent_hub/test_child_result.py:82`; `job_search/test_job_search.py:111`; `job_search/test_layout.py:32`; `task_agents/test_task_agents.py:112`; `echo_orchestrator/test_echo.py:28`
- `cv/test_handoff.py:215`; `cv/test_layout.py:21, 31`; `cv/test_rezi_mcp.py:204`

**Lines that can't fail, inside tests that stay:** `agent_hub/test_delivery.py:123-125, 133-134`; `agent_hub/test_gate.py:184`; `agent_hub/test_saved_state.py:71`; the `odt_path` refusals at `cv/test_cv.py:138`, `cv/test_handoff.py:72`, `cv/test_compare_report.py:203`, `cv/test_worker.py:221`.
