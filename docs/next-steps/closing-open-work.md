# Closing the open work, and keeping it closed

> **Status: built (waiting on you) (2026-11-14).** Your answers of 2026-11-14: archive all 14, both rules, split the hand checks, run on. What is left is the hand checks themselves: [the list](hand-checks.md). Cycle 1 of six (the order is at the end).

**Asked:** "Unclosed work, overtesting should probably be fixed", then "Can you just do all of this? Doing it in cycles of docs, check docs, fix, update docs."

**Why:** the Pending changes table has 69 rows and almost none can be closed, so "built" has stopped meaning "works". The review of the docs named this as the main thing holding the project's process back.

## What was found (2026-11-14)

Two readers sorted every row of the table against its note, later notes, the code and the launch logs.

| Group | Rows | What it means |
|-------|------|---------------|
| Loaded, waiting only on a hand check | 50 | Built and running in the last launch; nobody has tried it by hand, or the result was never written down |
| Superseded | 11 | A later note or the 2026-11-13 restructuring replaced it |
| Proposal or idea, nothing built | 5 | Waiting on a decision of yours |
| Finished | 3 | Built, loaded and checked; can be archived now |
| Built but not loaded | 0 | The app was restarted on 2026-11-13 at 23:52, after every build |

- **No restart is waiting.** Thirteen or more rows still say "waiting on the restart"; that wording is stale.
- **Four rows contradict their own note:** `auto-skips-cards` says proposed (it's built), `cv-rezi-click-signal` says parked with nothing built (it's built and in the code), `job-cv-finish-event` says not verified (verified 2026-11-13), `code-review` says chunks 1 to 4 (all 14 are built).
- **Results aren't written back.** The job and cv smoke test ran end to end twice on 2026-11-14, in Auto, and no note records it. Its row still says "nothing run".
- **The same check is asked many times.** Closing a helper's tab is asked by four rows, the mic check by five, the smoke test by four. Merged, the 50 rows need eight sittings: [the hand-check list](hand-checks.md).
- **Some written checks no longer match the code** (five, listed at the end of the hand-check list).
- **Gaps in the table:** `live-permission-mode` has five hand checks and no row; `voice-in` has two rows; nine notes with no row say done in their own text.
- **The tests are green:** 1008 passed, 0 failed (2026-11-14). The "2 failed" in `pytest_run.txt` is a run from 2026-11-13 and no longer true. Two tests are recorded as flaky in full runs: `voice_in/tests/test_voice_pieces.py::test_closing_the_socket_cancels_the_running_piece_and_frees_the_slot` (it waits on fixed 2 s and 3 s deadlines) and `html_viewer/tests/test_html_viewer.py::test_refuses_what_it_cant_do` (a socket abort).
- **Overtesting:** little was found. The tests that read docs are link, layout and generated-table checks, which catch real breaks. The one wording lock is `tests/test_module_layout.py` item 2 (strings in `CLAUDE.md`). The heavy part is the process, not the tests: a note, a docs list and an HTML rebuild for every small UI change.

## Approach

**1. The table (one rewrite of `README.md`'s Pending changes section).**
- Four short groups instead of one long table: **Building**, **Waiting on your hand check** (one line per note, pointing at its sitting), **Waiting on your decision**, and nothing else. Row text shrinks to the title and what is left; the detail stays in the note.
- Stale statuses corrected; the missing row added; the doubled row merged.

**2. Archive what is closed** (one pass, links rewritten as the `next-steps-html` skill says).
- Finished (3): `cv-submit-delivers`, `cv-pdf-only`, `named-module-events`.
- Superseded (11): `agent-claude-md-options`, `cv-agent-folders`, `cv-module-flow`, `door-at-session-start`, `module-self-contained`, `permissions-handler`, `module-folders-audit`, `module-folders-launch-check`, `usage-tallies`, the first `voice-in` row, `module-layouts.html`. Each archive row says what replaced it.
- Notes with no row that say done (2 certain: `handoff-93bcbd29`, `handoff-privacy-cleanup`; the other seven after a read).

**3. The hand checks.** [The list](hand-checks.md) is the one place results go. A note is done when its lines are ticked, and is archived then.

**4. Rules, so it stays closed** (in the `app-update` and `next-steps-html` skills).
- **A cap:** no new build starts while more than 10 notes wait on a hand check; the session says so and offers the sitting instead. *Removed for good 2026-12-09 at your word; the hand-check list stays.*
- **Results are written back:** a hand check's result goes on the hand-check list the day it's run, pass or fail.
- **"Waiting on the restart" needs a date:** a status that names a restart or reload is corrected at the next launch.
- **A lighter path for small changes:** a full change note only when a change touches the core, a contract or more than one module. A change inside one module gets one line in that module's page and a commit; no note, no Pending row.

**5. The two flaky tests.** Reproduce each under a full run, fix the cause (the fixed deadlines are the first suspect), and delete the "known flake" lines from the notes. No test is left known-red or known-flaky; if one can't be fixed in the sitting, it gets a skip mark with a date on it.

**6. Small things.** Delete the stale `pytest_run.txt` (untracked, yours: on your yes).

**Touches:** `docs/next-steps/README.md`, `archive/README.md`, about 16 moved notes and the links to them, `hand-checks.md` (new), `.claude/skills/app-update/SKILL.md`, `.claude/skills/next-steps-html/SKILL.md`, the two test files and whatever they show is wrong. No core code. No restart.

## Open questions

1. **Archive the 11 superseded notes?** Recommended: yes. Three carry something of yours that isn't elsewhere, and I'd move each to the Open decisions list first: the "umbrellas" design (`module-self-contained`), whether the old copies under `C:\Jobs` can go (`cv-agent-folders`), and whether rezi's grant still has extra repo access (`module-folders-launch-check`).
2. **The cap of 10 notes waiting on a hand check?** Recommended: yes. Today it is 50, so it bites at once: nothing new is built until the sittings bring it under 10, apart from the five later cycles you already asked for.
3. **The lighter path for one-module changes?** Recommended: yes. It changes your `app-update` skill.
4. **Who runs the hand checks?** Recommended: you run sittings 1, 2 and 7 (your mic, your job data, your Submit). I run sittings 3 to 6 and 8 through the browser where a page can show it, after your yes to start the app, and write each result down; what I can't see, I leave unticked for you. It uses your subscription's tokens.
5. **The later cycles: check each note, or run on?** Recommended: I write each cycle's note, check it against the code and the docs myself, build, update the docs and go on, and stop only for a decision that is yours (a new core port, a restart, anything deleted). You read the notes at the end. The other way is a stop after each note, as `app-update` says today.

## The six cycles

1. Closing the open work and the flaky tests (this note).
2. Docs that say what is true now: dates and "built" history out of the architecture and module pages, a check in `build_docs.py`, the contradictions fixed, `runtime.md` split.
3. Persistence: the Hub's task board and waiting messages survive a restart, through one small core store port.
4. Control tags become tool calls through the door; prompt-only rules enforced in code where they can be, and listed where they can't.
5. Agent quality and traces: a replay set of real tasks, one line per task, a per-task trace, counters.
6. Contract versioning: one version number, additive changes, a `version` key in saved files.

## As built (2026-11-14)

- **The table:** rewritten into three groups; 14 notes archived (3 finished, 9 superseded, 2 finished handoffs), each archive row saying what replaced it. `module-layouts.html` stays, with the flowchart page, under your decisions: restructuring step 3 is still open on it. Six other notes I thought might be finished stay active, because their own text names something still open.
- **Carried to the Open decisions list first:** the umbrellas design, the old copies under `C:\Jobs`, rezi's grant.
- **The rules** are in the `app-update` and `next-steps-html` skills: the cap of 10 (removed 2026-12-09), the small path for one-module changes, results written back, a date on any status that names a restart.
- **The two flaky tests:**
  - The voice one was a real fault in the voice service, reproduced about one run in five under load: when a client's socket closed as the server task was cancelled, the session's abort could be skipped, leaving a piece running and the mic open. Fixed in `voice_service/server.py` (the abort is shielded). 0 failures in 20 loaded runs after.
  - The viewer one was not reproduced. A refused POST closed the connection without reading the request body, which can reset the connection on Windows; `viewer.py` now reads the body first. Whether that caused the one recorded abort is not proven.
- **Overtesting:** nothing was removed. The one wording lock (`tests/test_module_layout.py`, strings in `CLAUDE.md`) guards the token cost of every session, so it stays.
- **Not done:** the hand checks. The browser extension was not connected in this session, so sittings 3 to 6 and 8, which I was to run, are still open with yours. `pytest_run.txt` is still there (yours to delete).
- **Tests at the end of the day:** 1094 passed, 0 failed; ruff clean.
