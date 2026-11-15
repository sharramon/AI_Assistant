# A version on the contracts and on saved files

> **Status: built (waiting on you) (2026-11-14): tests pass; an app restart and the hand checks are left.** Cycle 6 of six ([the order](closing-open-work.md#the-six-cycles)).

## As built (2026-11-14)

Built as written. What differs from the plan, or was left open by it:

- **Startup refuses only that module.** `resolve_modules` could only stop the whole app, so it gained one small path: a module asking for newer contracts is logged as an error ("cv needs contracts 99, this app has 1: update the app") and left out of the start order. It stays in the module list, off; turning it on (`ActivateModule`) is refused with the same message, and `AddModule` refuses it before it joins the list. A module that only `needs` it starts without it. A value that isn't a whole number from 1 is a startup error naming the module, like a bad `needs`.
- **The surface code lives in `scripts/record_contracts.py`**, and the test loads that file: only tests may import the test kit, so a script can't share code from there.
- **The record script guards the rule too.** It refuses to record an addition until `VERSION` is higher, and a breaking change without `--breaking` (your yes).
- **What counts as breaking is strict.** Besides a removal, a rename, or a changed type or default: a new field without a default, a new abstract method, a changed base class, a changed method or function signature (a new argument with a default too), and a changed constant value. A library's own methods on a contract (pydantic's, an enum's) are not part of the surface.
- **`versioned` has `loads` and `dumps` too** (the same on text), because the state store keeps its text in memory when it has no folder. A version with no entry in the migrate table kept its shape. A newer file raises `NewerVersion` (a `ValueError`).
- **The grants file** is TOML, so it carries its own `version = 1` line and doesn't go through `versioned`. A newer file isn't loaded and is logged as an error, as an unreadable one is today.
- **`scripts/move_add_on.py`** writes `contracts = N` at the top of the copy's `module.toml`, unless the line is there.
- **Left:** the permanent docs pages aren't updated yet; and `tests/contract_surface.json` must be recorded again once the two builds running beside this one have landed (delete the file and run the script: the first record is free).

**Asked:** "There is no versioning or migration story for contracts." Fix suggested and accepted: one contracts version number in the core and a minimum in each `module.toml`, checked at startup; contract changes kept additive; a `version` key in saved files and one migrate function, replacing the one-off copy helpers. It matters once add-ons live outside the repo.

**Why:** inside the repo, a contract and every module using it change in one commit. An add-on in an outside folder (`[core] module_folders`) doesn't: it can be older or newer than the app it is dropped into, and today nothing notices until something breaks at a call.

## What the code has today (checked 2026-11-14)

- `assistant.contracts` has no version. `resolve_modules` checks that manifests name real contracts, not which shape of them.
- `module.toml` holds a module's defaults, `needs` and `packages`.
- Saved files have no version: `config/permissions.toml` (the grants), the Talker's reset instructions, cv's `submits_seen.json`. Two one-off helpers move old data: `copy_old_grants` (the grants file's old place) and `copy_data_once` (a workspace to a data folder). Those move files; they don't change a file's shape.
- Adding a contract or a field needs an app restart; that rule stays.

## Approach

**1. One number: `assistant.contracts.VERSION`** (an integer, 1 today). It goes up by one whenever the contracts change in any way.

**2. A module says what it was written for:** `contracts = 3` in its `module.toml` (missing means 1). At startup and on `modules.add`:
- the module's number is higher than the app's: it is refused, with "needs contracts 3, this app has 2: update the app";
- lower or equal: it runs, because changes are additive (rule 3).

**3. The additive rule, checked by a test.** A contract change may add a class, a method with a default body, or a field with a default. It may not remove or rename one, or change a field's type. `tests/test_contract_surface.py` compares the public surface of `assistant.contracts` (every class, its fields and defaults, its abstract methods) with a recorded file, `tests/contract_surface.json`:
- something added: the test asks you to bump `VERSION` and re-record (`scripts/record_contracts.py`);
- something removed or changed: the test fails and says a breaking change needs your word (and then a bump, a line on the decisions page, and every module's number raised).

**4. Saved files carry a version.** One small reusable part, `versioned` in `assistant.infra`: `load(path, version, migrate)` and `save(path, version, data)`, where `migrate` is a table from an old version to a function that returns the next shape. The state store of cycle 3 uses it from the start; `config/permissions.toml` gets `version = 1` written at its next save and reads a file without one as version 1. The two copy helpers stay: they move files, which is a different job.

```mermaid
flowchart LR
    T["module.toml<br/>contracts = 3"] --> R{"resolve_modules<br/>3 ≤ contracts.VERSION ?"}
    R -- yes --> Run["starts"]
    R -- no --> Stop["refused: update the app"]
    C["assistant.contracts"] --> S["test_contract_surface<br/>vs contract_surface.json"]
    S -- "added" --> Bump["bump VERSION, re-record"]
    S -- "removed / changed" --> Fail["fails: breaking"]
```

**Touches:** `contracts/__init__.py` (`VERSION`), `core/registry.py` and `core/loader.py` (the check), `infra` (`versioned`), `core/permissions/store.py`, `core/store.py` (if cycle 3 is built), `scripts/record_contracts.py`, `tests/test_contract_surface.py`, `tests/contract_surface.json`, and the docs: `modules.md` (the `contracts` key), `core.md` (startup validation), `principles.md` (principle 9 gains the additive rule), `decisions.md`, `api/modules.md`, `api/infra.md`, `reusable.md`. **Needs an app restart** (core and contracts).

**Hand checks:**
- Put `contracts = 99` in one add-on's `module.toml` and start the app: that module is refused with the message, everything else starts.
- Remove a field from a contract in a scratch branch and run the tests: the surface test fails and names the field.

## Open questions

1. **One number for all contracts, not one per contract?** Recommended: yes. Fourteen modules and one user; a number per contract is bookkeeping with no reader.
2. **A newer module on an older app is refused; an older module on a newer app runs?** Recommended: yes, that is what "additive" buys.
3. **Do the repo's own modules write `contracts = N` too?** Recommended: no. They change with the contracts in one commit; only an add-on outside the repo needs the line, and `scripts/move_add_on.py` writes it when it moves one out.
