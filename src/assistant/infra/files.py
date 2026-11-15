"""Writing a file whole: the one helper every part that saves a file uses."""

from __future__ import annotations

import os
from pathlib import Path


def write_atomic(path: str | Path, text: str) -> None:
    """Write `text` (UTF-8) to `path` whole: into `<name>.tmp` beside it, then replace, so a reader
    or a crash never sees half a file. Makes the folder if it's missing. Raises `OSError` when the
    write fails (the old file is left as it was)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)
