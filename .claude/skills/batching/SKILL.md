---
name: batching
description: Use before any multi-step task (several reads, edits, builds, or questions). The single source of the batching rules that keep the step count and per-step cost down.
---

# Batching

Every step resends the whole conversation, so each extra step costs the full context again. These rules are mechanical: follow them as written, not as advice.

**The slip to avoid.** In this project the same file kept getting edited again and again: eight separate edits to one API page, and runs of two edits on the same README and the same architecture page. Each was "a small fix far from the last one". That reason doesn't count.

## Rules

1. **Plan first.** Before the first edit of a task, write one message that lists every file you will change and every change in each. Read everything that plan needs in one batch, each file once.
2. **One edit per file per task.** Each file gets exactly one Edit or one Write in the task. If a file has three or more separate changes, or it's any docs page (`docs/**/*.md`), use a single Write of the whole file.
3. **Check before every edit.** Ask: "Have I already edited this file in this task?" If yes, don't edit it again: fold the change into the pending changes for a file you haven't touched yet, or, if none is left, note it for the end-of-task check.
4. **Tests once.** Write test code and assertions carefully the first time. Run the tests once, at the end. Rerun only after a real failure, and only after fixing it. Which tests to run is in the [tests](../tests/SKILL.md) skill: the files for what changed while building, the whole suite once per task.
5. **One docs build, at the end.**
6. **Group edits across files** into one tool batch, and **ask one consolidated question**, not several.
7. **End-of-task check.** In the report, list every file you edited more than once and why. If none, say "no file edited twice".
8. **Fresh sessions.** The Main Assistant gets a fresh session per task on its own, and is reminded at 150k to hand off (`HANDOFF:`) to a fresh session by itself. In your own Claude Code sessions, reset between tasks so the next task doesn't resend this one's context.

**Never skip checks.** Grouping edits means fewer edit rounds, not fewer checks: the architecture-check, the tests and ruff always run.

**The hook's note.** An edit hook (`scripts/hooks/edit_tracker.py`) adds a note to your second edit of a file (for the Main Assistant: once per file per task, across `Edit`, `Write`, `MultiEdit` and `NotebookEdit`). When you see it, stop editing that file again: fold any remaining changes into one pass, and list the file in the end-of-task check.
