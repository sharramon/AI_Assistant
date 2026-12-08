---
name: tests
description: Use before running any tests, and before writing, changing or deleting a test. Says which tests to run while building (only the files for what changed; the whole suite once, at the end), what a test must check to be worth writing, how to keep a test fast, and that a removed feature's tests are deleted in the same change.
---

# Tests

The whole suite is about 1,100 tests and takes about 3.5 minutes. On 2026-12-08 one build ran it five times in 23 minutes, each fresh session starting with a full run. An audit the same day found 113 of 962 test functions were defunct, checked nothing, pinned wording, or repeated another test. These rules are mechanical: follow them as written.

When another skill says "run the tests", this skill says which ones.

## Which tests to run

1. **While building: only the files for what changed.**
   - A change inside one module: `.\.venv\Scripts\python -m pytest src\assistant\modules\<id> -q`.
   - A change in the core, the contracts, `infra` or `app_kit`: the test files that name what you changed. Find them with one Grep for the function or class name over `tests/` and `src/assistant/modules/*/tests/`, and pass those files to `pytest`.
2. **The whole suite once per task**, at the end, after the targeted files pass and before the report: `.\.venv\Scripts\python -m pytest -q -rfE --tb=short --junitxml=.pytest_cache\junit.xml`. One run, with the output you need the first time. Never a second full run to see the same result in another format. Then the audit, once: `.\.venv\Scripts\python scripts\test_audit.py --junit .pytest_cache\junit.xml` (see [The audit script](#the-audit-script)).
3. **After a failure: only what failed.** Fix it, then `pytest --lf -q` (so don't pass `-p no:cacheprovider`). The whole suite runs again only once those pass.
4. **A fresh session that continues a build doesn't start with a full run.** Read the handoff note's last test result and run the files it names. If the note has no result, run the files of the change, not the suite.
5. **A handoff note carries the last result:** the command, the counts, and every failing test by name.
6. **Two sessions never run the suite at the same time.** If another build is running in the repo, run only your own files.

The small path of `app-update` (a change inside one module) runs that module's folder and no more. CI runs everything on every push.

## Before writing a test

Ask: **what bug would make this test fail?** If you can't name one, don't write it.

Don't write a test that:

- **Restates a value:** a constant, a default, an enum's members, a `module.toml` key, a manifest tuple. Reading back what the code literally says checks nothing.
- **Tests a library:** pydantic refusing a bad value, a frozen model, the standard library.
- **Pins wording:** exact prompt sentences, log lines, page HTML, CSS or JavaScript text. A prompt gets one test at most: every placeholder is filled. Check what the code does with the text, not the text.
- **Says something is gone:** "X no longer exists", "the old file is absent", "the old argument is refused". See [Removing a feature](#removing-a-feature).
- **Repeats a central check.** `tests/test_boundaries.py`, `tests/test_module_folders.py` and `tests/test_module_layout.py` already check every module's imports, layout and `module.toml`. Look there before adding a per-module copy.
- **Repeats a test with one input changed.** Use `pytest.mark.parametrize`, or loop over the inputs inside one test.

A test of the same behaviour at a second layer (a unit against a fake, and the whole app) is fine when each asserts something the other can't.

## Keeping a test fast

1. **One app per test.** Start the `App` once and send it every input. Never start and stop an app per input: a helper like `call()` that builds an app for each call is the slip to avoid. Logic that needs no app is tested without one.
2. **No real waiting.** No `sleep` to let something settle: use `wait_until` from `assistant.testkit`. To show that nothing happened, wait on the next thing that does happen, then assert.
3. **No timeout waited out.** A test of a timeout sets it to 0.05 s in its own config. Nothing connects to a port where nothing listens: on Windows that costs the whole timeout, 1 s each time.
4. **A real subprocess or server only when it is the thing under test,** and one such test per feature. Everything else uses the fakes in `assistant.testkit`.
5. **A test that takes over 1 s carries a comment saying why.** Check with `--durations=15` on the files you touched.

## Removing a feature

Cleanup is part of the change, never a later task.

1. **Removing or replacing a function, a menu item, a config key or a feature: delete its tests in the same change.** Grep the test folders for its names first. Never rewrite its tests into "it is absent" tests.
2. **Code that only tests use is dead.** Delete the code and its tests together.
3. **A tripwire for a move or a migration is temporary.** Write `# tripwire: delete when <note> is archived` above it. Archiving that note (`next-steps-html`) includes deleting every test that names it.
4. **A test that breaks only because wording changed:** delete the assertion; don't update the string.
5. **A test that fails or flakes** is fixed or deleted before the build is called built (`app-update`).

## In the report

One line: which test files ran, the counts, the time of the one full run, and the tests deleted with what they were for.

## The audit script

`scripts/test_audit.py` finds the cleanup that needs no judgement. CI runs it after the tests.

- **Code only tests name** (fails the run): a function or class under `src/` that no other source line names. Delete it with its tests. If something outside the source really uses it (a library calls it by name, or it is a helper the tests need), say so on its `def` line: `# audit: used by <what>`.
- **Tripwires whose note is archived** (fails the run): delete the test.
- **Tests over 1 s** with no `# slow: <why>` comment in or just above them (listed, never a failure): make the test fast, or write the comment.

It can't tell whether a test checks anything real. That stays with [Before writing a test](#before-writing-a-test).
