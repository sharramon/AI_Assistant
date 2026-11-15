"""A saved JSON file that says which shape it has: a top-level `version` key, and one way up from
an older shape.

`save(path, version, data)` writes `data` (a dict) with `"version": version` first, whole
(`write_atomic`). `load(path, version, migrate)` reads it back, taking an older file up to `version`
one step at a time: `migrate` is a table `{old version: function(old data) -> the next version's
data}`; a version with no entry kept its shape. A file written by a newer version raises
`NewerVersion`, so the caller decides (set it aside, ask again), never guesses at a shape.
`loads` / `dumps` are the same on text, for a caller that keeps the text elsewhere.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from assistant.infra.files import write_atomic

#: The top-level key every versioned file carries.
VERSION_KEY = "version"

#: `{old version: function(old data) -> the next version's data}`.
Migrate = Mapping[int, Callable[[dict[str, Any]], dict[str, Any]]]


class NewerVersion(ValueError):
    """The file was written by a newer version than this code reads (`found` > `version`)."""

    def __init__(self, found: int, version: int):
        super().__init__(f"its version is {found}, this app reads up to {version}")
        self.found = found
        self.version = version


def loads(text: str, version: int, migrate: Migrate | None = None) -> dict[str, Any]:
    """The data in `text`, migrated up to `version` (its `version` key says so). Raises ValueError
    for text that isn't a JSON object with a whole-number version, `NewerVersion` (a ValueError)
    for a version above `version`."""
    data = json.loads(text)
    found = data.get(VERSION_KEY) if isinstance(data, dict) else None
    if isinstance(found, bool) or not isinstance(found, int):
        raise ValueError(f"not a JSON object with a whole-number {VERSION_KEY!r} key")
    if found > version:
        raise NewerVersion(found, version)
    for step in range(found, version):
        if migrate and step in migrate:
            data = migrate[step](data)
    return {**data, VERSION_KEY: version}


def dumps(version: int, data: Mapping[str, Any]) -> str:
    """`data` as the file's text: `version` first, then `data`'s keys in their order. Raises
    TypeError or ValueError unless `data` holds plain JSON values only."""
    content = {VERSION_KEY: version, **{k: v for k, v in data.items() if k != VERSION_KEY}}
    return json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def load(path: str | Path, version: int, migrate: Migrate | None = None) -> dict[str, Any] | None:
    """The data saved in `path`, migrated up to `version`; None when there is no file. Raises
    like `loads`, and OSError when the file can't be read."""
    path = Path(path)
    if not path.exists():
        return None
    return loads(path.read_text(encoding="utf-8"), version, migrate)


def save(path: str | Path, version: int, data: Mapping[str, Any]) -> None:
    """Write `data` to `path` with its version, whole (`write_atomic`). Raises like `dumps` before
    anything is written, and OSError when the write fails (the old file is left as it was)."""
    write_atomic(path, dumps(version, data))
