---
name: commit
description: Use whenever the user asks to split, group or make commits. Groups the changes into a handful of commits by core idea, gives each a short plain title, shows the proposal for the user's go first, and commits locally only.
---

# Commit

A commit list is read by a person, later, to see what changed. So the titles are short and plain, and there are few of them.

**The slip to avoid.** On 2026-11-13 one afternoon's work became 21 commits, titled like "Module folders item 12: config/ holds your choices per module (config/<id>.toml, gitignored) and the on/off list...; tests; docs". The user's words: "both too long and doesn't tell me what changed", "keep it human readable and understandable via core ideas", "it seems over split".

## Steps

1. **Look.** Run `git status` and `git diff` (and `git log` for the recent titles). Read what really changed; don't work from memory of the task.
2. **Group by core idea.** Sort the changes into a handful of commits, one per core idea. Not one per sub-step or checklist item. The tests, docs and rebuilt HTML of a change go in that change's commit. A day's work is a handful of commits.
3. **Write each title.** One short plain line, roughly under 70 characters, saying what changed in human words.
   - No step labels: no "item 12", no "R5-R6".
   - No tails: no "; tests; docs; docs rebuilt".
   - Detail goes in the body, and only if it's needed.
   - Good: `Config choices live in config/, one file per module`. Bad: `Module folders item 12: config/ holds your choices per module (config/<id>.toml, gitignored) and the on/off list; load order ...; tests; docs`.
4. **Propose, then wait.** Show the whole list in one `NEED:`, with each commit's title, its date and its files, and ask for a go. The full list goes inside the NEED text, never "see the note".
5. **Commit after the go.** Local commits only. Stage each commit's files by name (`git add <files>`), never `git add -A` or `git add .`.
6. **Report.** Give each commit's hash and title, and say whether anything is left uncommitted (and what).

## Rules

- **A file edited for several topics** goes whole into its last topic's commit. Don't split one file across commits.
- **Dates.** When the user asks for commit dates to match when the work was done, set both the author date and the committer date (`GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE`) for that commit. Otherwise leave the dates alone.
- **Leave out:** gitignored files, workspace files (`workspace/`), secrets, real local paths, and stray output such as `pytest_run.txt`. If a tracked file holds a secret or a real local path, stop and say so in the NEED.

## Never

- `git push`. If the work needs one, say so in the report and the user pushes.
- Amend, rebase, force or otherwise rewrite commits already pushed, unless the user asks.
- Commit before the user's go.
