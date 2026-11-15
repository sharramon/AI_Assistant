# Self-improvement

The plan for the assistant to read and change its own source and docs, so it keeps improving itself. Back to [Agents](README.md).

> **Status: steps 1–3 are built; steps 4 and 5 are planned.** Today the Main Assistant has the same access as Claude Code: it reads and edits the whole repo, on whatever branch is checked out (normally `main`), and asks you for shell commands that aren't on its allowed list ([permissions](README.md#permissions)). The branch workflow and CI/CD are not built.

## Goal

You ask for a change by talking; the Main Assistant makes it on a branch, the tests run on the new version, and it lands only when you say you're satisfied. Later, CI/CD makes that loop fast: change, test, try it, merge.

The picture shows the goal. The branch, the test run on it and the merge step are planned, not built: today the edits go straight into the working tree.

```mermaid
flowchart LR
    You(["<b>You</b>"])
    Talker["<b>Talker</b>"]
    Main["<b>Main Assistant</b>"]
    Branch["<b>Branch</b> (planned)<br/>its edits only"]
    Tests["<b>Tests</b><br/>on the new version"]
    Merge["<b>Merge</b> (planned)<br/>into main"]

    You -- "change X" --> Talker
    Talker -- "WORK → hub.start" --> Main
    Main -- edits --> Branch
    Branch --> Tests
    Tests -- "results, diff" --> Talker
    Talker -- "ready, try it?" --> You
    You -- "I'm satisfied" --> Merge
```

## Guardrails

What holds today:

- **A change note first.** The Talker hands an app change over with the app-update process: a short change note saved in the docs, your check, then the change (the `app-update` skill; the Talker's prompt says so).
- **Tests before it reports.** The Main Assistant may run the tests, `ruff check` and the docs build without asking (its `allowed_commands`); its prompt and the skills tell it to run them. Nothing in code stops a change that skipped them.
- **Git changes ask you.** In Manual, `git commit`, `push`, `reset`, `checkout` and every other shell command outside the allowed list show an Allow / Deny card. In Auto nothing asks except `git push`, which is blocked wherever it sits in a command (a hook, [permission mode](runtime.md#permission-mode)), and its prompt tells it to stop before rewriting git history.
- **Reload to run new code.** Reload the changed module, or add a new one ([core](../architecture/core.md#reloading-a-modules-code)): the Main Assistant calls `modules.reload` or `modules.add` on the core's menu as its last step, and you are asked on a confirm card in Manual and in Auto ([runtime](runtime.md#loading-new-code)). Restart only for changes to the core, contracts or shared helpers, including a new contract or port type.

Planned, not built:

- **Every change on its own branch.** The Main Assistant never edits `main`. Today it does: it edits the checked-out branch directly, and no code makes or switches a branch.
- **Tests run on the new version** before you're asked to approve: `pytest`, `ruff`, and the docs check, the same as CI, enforced by the workflow.
- **You approve each merge.** Nothing lands until you say so.
- **Later:** CI/CD on the branch, and trying the new version side by side before merging.

## Permissions

Two layers. Standing rules cover most asks; asks in the moment cover the rest.

| Layer | How | For |
|-------|-----|-----|
| **Standing rules** (built) | `read_dirs`, `write_dirs` and `allowed_commands` in the Main Assistant's config become `--allowedTools` rules like `Read(//c/repo/**)`, `Edit(//c/repo/docs/**)` ([`path_rule`](../api/infra.md#path_rule)) and `PowerShell(git status *)` (`command_rules`). Built by `AgentProfile.command` and read again at every session start, so a config change applies after the module is turned off and on, no app restart | Read and edit the repo, the tests, `ruff check`, the docs build, read-only git |
| **Asks in the moment** (built) | `claude -p --permission-prompt-tool stdio` sends a `can_use_tool` request → `PermissionGate.on_tool_request` → `SessionTaskAgent` reports `permission` → Hub → you answer with the Allow / Deny buttons or by telling the Talker (`<<ALLOW>>` / `<<DENY>>` → `hub.answer`) → `AnswerPermission` → the answer goes back and the tool runs (or not) in the same turn. Allow-once; "always" (saving a standing rule) is planned | Anything the rules don't cover |

Which paths are core, modules, or protected (never writable by an agent): [repo zones](../architecture/permissions.md#repo-zones).

## Steps

| # | Step | Result |
|---|------|--------|
| 1 | Standing rules: read and write the whole repo (**done**) | It can read and edit its source and the docs |
| 2 | Spike: permission prompts over the pipe (**done**) | Know the message shapes |
| 3 | Asks in the moment, through the Talker and the UI (**done**) | You grant permissions by talking or clicking |
| 4 | Branch workflow: its own branch per change, tests, your approval to merge (**planned**) | Its edits stay off `main` until you approve |
| 5 | CI/CD on its branches (**planned**) | The fast change → test → merge loop |
