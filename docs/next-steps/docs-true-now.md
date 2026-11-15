# Docs that say what is true now

> **Status: built (waiting on you) (2026-11-14).** Nothing to try by hand; it waits only on your read. Cycle 2 of six ([the order](closing-open-work.md#the-six-cycles)).

**Asked:** "The docs themselves will age badly. Many pages read as changelogs ('built 2026-11-xx'), and the readers found several stale or contradictory statements." Then: "Make sure to compare to code where needed. If possible, update code diagrams for long term memory use for the important parts of the apps."

**Why:** the permanent docs are what every later session reads first. A page that mixes what is true with when it became true gets longer every week and is wrong the moment the next change lands. A diagram that no longer matches the code misleads the session that trusts it.

## What was found (2026-11-14)

- **Dates in the permanent docs:** 225 date stamps across 31 pages. The heaviest: `voice_in/docs/voice-service.md` (55), `api/infra.md` (35), the cv module's three pages (34), `html_viewer/docs/viewer-app.md` (13), `api/app_kit.md` (13), `agents/runtime.md` (11), `api/agents.md` (10), `agent_hub/docs/architecture.md` (10).
- **Line-number citations:** 5, in `architecture/agents.md` and `agents-code.md`; two are already off by one.
- **Statements the readers found wrong or contradictory:**
  - `api/modules.md` says nothing installs a module's `packages`; `scripts/install_module_packages.py` does.
  - `api/reusable.md` says SHOW tags go out "as `InvokeTool`"; `api/infra.md` says through `IPageOpener`.
  - `api/reusable.md` and `api/messaging.md` name an event `cv.job_ready`; the event is `cv.job_finished`.
  - `api/control.md` says an Auto agent's `permissions.*` calls apply at once; `api/core.md` says an agent gets a card.
  - `agents/runtime.md` says "four OS processes", "one task at a time, so no task ids", and maps `<<WORK>>` to the `StartTask` command; `architecture/agents.md` says the Talker reaches the Hub only through its menu. The two pages also give different startup orders.
  - `architecture/module-library.md` says the generator doesn't write a block that sits right under it, generated.
  - `agents/self-improvement.md` says the Main Assistant never edits `main`; its own status line says it edits the whole repo.
  - `voice_in/docs/voice-service.md` opens "Status: being built", says neither engine has run on this PC above its own measurements, and shows a manifest that provides nothing (the module provides `IVoice`).
  - `cv/docs/architecture.md` says `DeliverMessage` goes "never to the asker" above a diagram that sends it to the asker, and still explains why the app isn't in the module's folder (it is).
  - `cv/docs/README.md` says an agent id is claimed "from the Hub"; names are the core's.
  - The font floor is "9 pt" in prose and "under 10 pt" on cv's tools page.
- **A definition that no longer fits:** the core is "what the app can't start without", and 9 of 14 modules are marked core, among them the throwaway `temp_ui`, `task_agents` (off at launch) and `assistant_view` (off by default). That is a decision of yours, so it goes on the Open decisions list and nothing is changed.
- **Size:** `agents/runtime.md` is 58 KB and mixes the agent runtime with temp UI behaviour.

## Approach

**1. One rule for a permanent page:** it says what is true now. When it was built, what it replaced and which reload loaded it belong in the change note and in git. "Planned" and "not built yet" stay, without dates. A measurement keeps its date ("measured 2026-11-03") because the number is only true for that day.

**2. Clean the pages, against the code.** Five readers, one area each, one Write per page:
- every date stamp and "built / live after / was X until" remark removed, unless it's a measurement;
- every claim they touch checked in the code, and the wrong ones above corrected to what the code does;
- line-number citations replaced by the function or class name;
- no heading renamed, so links keep working.

**3. The code diagrams, as long-term memory.** For each important part, the page's class diagram and runtime flow are checked name by name against the code and corrected: the core (`core.md`), messaging (`communication.md`), permissions (`permissions.md`), the agents (`agents.md`, `agents-code.md`), the Agent Hub, the Talker, the Main Assistant, task agents, the voice service, the viewer app, cv and job_search. A part with no diagram of its real classes gets one. `code-map.md` is brought in line with the tree.

**4. A check that keeps it so.** `scripts/build_docs.py` gains a small check, run by the build and by one test in CI:
- a date in a permanent page outside a measurement line;
- a `file.py:123` citation;
- a tool or event name in backticks (`cv.job_ready`) that no menu and no manifest has.

**5. Split `runtime.md`,** after the cleaning, in one step with every link to it rewritten: the runtime itself stays; the temp UI's behaviour moves to the temp UI's own page.

**6. The next-steps front page:** its "Where we are", "Next: voice in" and "Now: self-improvement" sections are from October and early November; they're cut down to what is still true.

**Touches:** `docs/architecture/*.md`, `docs/api/*.md`, `docs/agents/*.md`, every module's `docs/README.md` and `architecture.md` (not the generated `tools.md` pages), `scripts/build_docs.py`, one new test, `docs/next-steps/README.md`. No app code, unless a wrong statement turns out to be a wrong menu description in the code (the font floor is one candidate). No restart.

## Open questions

None that stop the build. One is put on the Open decisions list for you: which modules count as core.

## As built (2026-11-14)

- **Every permanent page was rewritten against the code** by six readers, one area each: 14 architecture pages, 11 API pages, 4 agent pages and every module's own pages. Dates and build history are gone; measurements keep theirs.
- **The check:** `scripts/docs_check.py`, run by the docs build (as warnings) and by `tests/test_docs_true_now.py` (as a failure). It found 256 stale spots at the start (244 dates, 7 line citations, 5 names that don't exist) and finds none now.
- **Statements that were false against the code and are corrected** include: the start order (the Agent Hub starts last), "four OS processes", the Talker's `<<WORK>>` going to `StartTask` (it calls the Hub's menu), who gets a permission card in Auto, `cv.job_ready`, "nothing installs a module's packages", and the voice service's "being built" status and its manifest.
- **The code diagrams:** every important part now has a class diagram of its real classes, checked name by name. The core's class diagram gained eight missing classes; one arrow in the code map was reversed; the agent and task state machines were redrawn from the code. Two diagrams are new in `agents-code.md` (a turn there and back; the permission gate's two roads). All 89 diagrams were rendered in a real browser (headless Edge) and render without errors; three had failed first, each on a second colon in a state-diagram label.
- **`runtime.md` is split:** the temp UI's behaviour moved to a new page in the temp UI's docs, the viewer part into the viewer's page; the old headings stay as short pointers.
- **Four pictures** (SVG labels) corrected to match the code; a fifth, the core-line picture, now says eight ports.
- **A bug found while checking the docs:** in `temp_ui` and `voice_notes`, a request refused by the local guard got no answer at all (a missing reason phrase raised an error). Fixed, with a test in each.
- **Put on the Open decisions list, not decided:** which modules count as core (10 of 15 are marked core); the CV's font floor (the code says 10 pt, a change note said 9).
- **Not done:** the front page's own "Where we are", "Next: voice in" and "Now: self-improvement" sections are still the October and early November text.
