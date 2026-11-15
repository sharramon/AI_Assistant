---
name: app-update
description: Use whenever the user asks for a change to the assistant app itself (a feature, a UI tweak, a behavior fix, a new permission), whether in a Claude Code session or through the app's own Talker. Write and save a change note first, get the user's check, then build it, then offer to relaunch the app.
---

# App update

A change the user asks for takes one of two paths. Pick the path first.

## Which path

- **The small path:** the change stays inside one module's folder and touches no contract, no core code, no shared helper (`infra`, `app_kit`) and no permission rule. Go to [A small change](#a-small-change).
- **The full path:** everything else, and any change you aren't sure about. It goes through the four steps below, in order. Don't skip ahead: nothing is built before the user has checked the note.

## The cap

Before starting any build on the full path, count the rows under **Waiting on your hand check** in `docs/next-steps/README.md`. If more than 10 notes wait there, don't start the build: tell the user the count, and offer a sitting from [the hand-check list](../../../docs/next-steps/hand-checks.md) instead. Writing the note is still fine. The user may lift the cap for one change by saying so.

## 1. Write the change note

Create `docs/next-steps/<short-slug>.md`:

```markdown
# <Change title>

> **Status: proposed (<date>).** Waiting for the user's check.

**Asked:** what the user asked for, in their words where possible.
**Why:** the problem it solves.
**Touches:** modules, files, docs, config.
**Approach:** how, in a few bullets or a small diagram. Reuse what the API reference already has.
**Hand checks:** the checks the user will run once it's built, one line each, written so a line can be ticked.
**Open questions:** anything the user has to decide. Recommend an answer for each.
```

Keep it short; the user reads it before anything happens.

## 2. Save it for the next session

- Add it to the **Pending changes** section of `docs/next-steps/README.md`, under the group that fits (title linked to the note, what's left, date). The next session reads that page first (CLAUDE.md), so a note there is never lost when a session or the app restarts.
- Rebuild the docs (`docs-html` skill). If you can't run scripts (the app's Main Assistant has no shell), say the rebuild is still needed.
- Show the user the note (a short summary plus the path) and **ask them to check it**. Stop here until they answer.

## 3. Build it, after the user's check

- Apply their corrections to the note first, then set its status to `approved`.
- Set it to `building` and build it. For anything touching more than one function or file, follow `architecture-first`. Run the tests and `ruff`. A test that fails or flakes is fixed or deleted before the build is called built; none is left known-red.
- Update the docs it affects, and rebuild them.
- Set the note's status, both in the note and in the Pending changes section: `built (waiting on you)` if the user's check is left, else `done (<date>)`. The status values and archiving a done note are in the `next-steps-html` skill.
- Copy the note's hand checks onto [the hand-check list](../../../docs/next-steps/hand-checks.md), under the sitting they fit, each with a "Closes:" naming the note. Merge a check that is already there instead of adding it twice.
- If a restart or a reload is left, the status says which and carries the date. At the next launch it's corrected: a "waiting on the restart" that outlives a restart is wrong.
- If you can't make the change yourself (e.g. the app's Main Assistant can't write `src/`), leave the status at `approved` and say so in the row; the next Claude Code session picks it up from the table.

## 4. Offer to relaunch

Ask the user whether to relaunch the app with the changes. Only if they say yes, stop the running app and start it again (from a Claude Code session on this PC):

```powershell
$app = Get-CimInstance Win32_Process | Where-Object { ($_.Name -match "python" -and $_.CommandLine -match "-m assistant") -or ($_.Name -eq "powershell.exe" -and $_.CommandLine -match "Assistant: talk here") }
$claude = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "claude.exe" -and $app.ProcessId -contains $_.ParentProcessId }
($app + $claude) | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Process powershell -WorkingDirectory (git rev-parse --show-toplevel) -ArgumentList '-NoExit', '-Command', '$host.UI.RawUI.WindowTitle = ''Assistant: talk here''; .\.venv\Scripts\python -m assistant'
```

The new app closes the old temp UI window and opens one fresh one. The app's own agents can't relaunch the app they run in; they ask the user to (or to ask a Claude Code session).

## Hand-check results

When a hand check is run, by the user or by a session, its result goes on [the hand-check list](../../../docs/next-steps/hand-checks.md) the same day: tick it, or write what was seen if it failed. When every line that closes a note is ticked, set the note to `done` and archive it (`next-steps-html`). A result that lives only in a chat or a log doesn't count.

## A small change

For a change on the small path:

1. Say in one or two lines what you'll change and wait for the user's go, unless they already asked for exactly that.
2. Build it. Run that module's tests and `ruff`.
3. Add one line to the module's own page (`src/assistant/modules/<id>/docs/`) only if what the page says is no longer true. No change note, no Pending changes row.
4. If the user has to try it by hand, add that one check to the hand-check list.
5. Tell the user which reload loads it, and ask before doing it.

If the change grows past one module while you build it, stop and move to the full path.

## Never

- Build a full-path change before the user has checked the note.
- Keep a change only in the conversation. A full-path change belongs in its note, linked from Pending changes.
- Start a full-path build past the cap without the user's word.
- Leave a hand check's result unwritten.
- Relaunch without asking.
