"""The `ctx.store` port: a module's small state, kept across an app restart.

`StateStore` owns the folder (`[core] state_dir`): one JSON file per module, `<module id>.json`,
holding `{"version", "module", "saved", "state"}` and written whole (a `versioned` file). `StorePort`
is one module's side of it, bound to its id by the core, so a module reaches only its own file.

Without a folder (no `state_dir`: tests, a bare context) the store keeps the same JSON text in
memory and writes nothing. A file that can't be read, isn't this shape, or was written by a newer
version is logged, moved aside as `<module id>.json.bad`, and read as nothing. A failed write is
logged, never raised: a module must not trip over its save.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from assistant.contracts import ModuleStore
from assistant.core.permissions.rules import REPO
from assistant.infra import versioned

log = logging.getLogger(__name__)

VERSION = 1  # the file's shape; a file with a higher one is set aside, not guessed at
#: How an older file becomes the next version's shape (`versioned`): nothing to change yet.
MIGRATE: versioned.Migrate = {}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class StateStore:
    """Every module's saved state, by module id. One instance serves the whole app."""

    def __init__(self, folder: Path | None = None, now: Callable[[], str] = _now):
        """`folder` None keeps the state in memory only (nothing is written)."""
        self.folder = folder
        self._now = now
        self._memory: dict[str, str] = {}

    @classmethod
    def from_config(cls, state_dir: str | None) -> StateStore:
        """`[core] state_dir`: relative to the repo unless absolute; empty or missing for none."""
        folder = None
        if state_dir:
            folder = Path(state_dir)
            if not folder.is_absolute():
                folder = REPO / folder
        return cls(folder)

    def path(self, module_id: str) -> Path | None:
        """`module_id`'s file, or None when the store has no folder."""
        return self.folder / f"{module_id}.json" if self.folder is not None else None

    def load(self, module_id: str) -> dict[str, Any] | None:
        """The dict `module_id` saved last, or None: nothing saved, or a file set aside as bad."""
        try:
            data = self._read(module_id)
            if data is None:
                return None
            if not isinstance(data.get("state"), dict):
                raise ValueError("not a saved state")
            if data.get("module") != module_id:
                raise ValueError(f"it is {data.get('module')!r}'s state")
        except (OSError, ValueError) as exc:  # a newer file too: versioned.NewerVersion is a ValueError
            log.error("Can't read %s's saved state (%s); set aside, starting without it", module_id, exc)
            self._set_aside(module_id)
            return None
        return data["state"]

    def save(self, module_id: str, state: dict[str, Any]) -> None:
        """Replace `module_id`'s saved state. Raises ValueError unless `state` is a dict of plain
        JSON values; a failed write is logged, not raised."""
        if not isinstance(state, dict):
            raise ValueError(f"{module_id}: the saved state must be a dict, not {type(state).__name__}")
        content = {"module": module_id, "saved": self._now(), "state": state}
        path = self.path(module_id)
        try:
            if path is None:
                self._memory[module_id] = versioned.dumps(VERSION, content)
            else:
                versioned.save(path, VERSION, content)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{module_id}: the saved state must be plain JSON values ({exc})") from None
        except OSError:
            log.exception("Couldn't save %s's state in %s", module_id, path)

    def clear(self, module_id: str) -> None:
        """Forget `module_id`'s saved state."""
        self._memory.pop(module_id, None)
        path = self.path(module_id)
        try:
            if path is not None:
                path.unlink(missing_ok=True)
        except OSError:
            log.exception("Couldn't delete %s's saved state %s", module_id, path)

    def _read(self, module_id: str) -> dict[str, Any] | None:
        """The file's content at today's `VERSION` (`versioned`), or None when nothing is saved."""
        path = self.path(module_id)
        if path is not None:
            return versioned.load(path, VERSION, MIGRATE)
        text = self._memory.get(module_id)
        return None if text is None else versioned.loads(text, VERSION, MIGRATE)

    def _set_aside(self, module_id: str) -> None:
        """Move a bad file to `<module id>.json.bad` (over an older one), so the next save starts clean."""
        self._memory.pop(module_id, None)
        path = self.path(module_id)
        try:
            if path is not None and path.exists():
                os.replace(path, path.with_name(path.name + ".bad"))
        except OSError:
            log.exception("Couldn't move %s aside", path)


class StorePort(ModuleStore):
    """`ModuleStore` for one module: the core binds it to the module's id. Built without a store
    (a bare context in a test), it keeps the state in memory."""

    def __init__(self, module_id: str, store: StateStore | None = None):
        self.module_id = module_id
        self._store = store if store is not None else StateStore()

    def load(self) -> dict[str, Any] | None:
        return self._store.load(self.module_id)

    def save(self, state: dict[str, Any]) -> None:
        self._store.save(self.module_id, state)

    def clear(self) -> None:
        self._store.clear(self.module_id)
