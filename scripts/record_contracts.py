"""Record the public surface of `assistant.contracts` in tests/contract_surface.json, and hold the
additive rule that compares two surfaces.

Run it after a contract change, once `VERSION` in src/assistant/contracts/__init__.py is one higher:

    .\\.venv\\Scripts\\python scripts\\record_contracts.py              # an addition (or no change)
    .\\.venv\\Scripts\\python scripts\\record_contracts.py --breaking   # a removal or change the owner said yes to

It refuses an addition without a higher `VERSION`, and a breaking change without `--breaking`. The
same contracts and `VERSION` always give the same bytes.

`surface(package)` describes every name the package exports (`__all__`, its `VERSION` apart): a
class with its bases, annotated fields (type text and default), abstract methods and public methods
(signatures); an enum with its members too; a function with its signature; a constant with its type
and, when plain, its value. `compare(old, new)` sorts the differences into `added` (allowed: a new
name, a field with a default, a method with a body, an enum member) and `broken` (anything removed,
renamed or changed, a new field without a default, a new abstract method).

`main` writes the surface to `RECORDED` with the `VERSION` it was recorded at (`dumps`, refused by
`refusal`); `tests/test_contract_surface.py` loads this file and checks the live contracts against
the recorded file (`check`). The surface code knows nothing about which contracts exist.
"""

from __future__ import annotations

import argparse
import dataclasses
import enum
import inspect
import json
import re
import sys
from pathlib import Path
from types import FunctionType, ModuleType
from typing import Any, NamedTuple

#: The exported name that holds the package's version: recorded beside the surface, not in it.
VERSION_NAME = "VERSION"
#: The recorded surface of `assistant.contracts`.
RECORDED = Path(__file__).resolve().parent.parent / "tests" / "contract_surface.json"
#: How to record, as the messages say it.
RECORD = "run .\\.venv\\Scripts\\python scripts\\record_contracts.py"

_ADDRESS = re.compile(r" at 0x[0-9A-Fa-f]+")
_PLAIN = (str, int, float, bool, type(None))
_MISSING = object()


def _show(value: Any) -> str:
    """A value's repr, without a memory address (the same text on every run)."""
    return _ADDRESS.sub("", repr(value))


def _annotation(annotation: Any) -> str:
    return annotation if isinstance(annotation, str) else inspect.formatannotation(annotation)


def _signature(function: Any) -> str:
    try:
        text = _ADDRESS.sub("", str(inspect.signature(function)))
    except (TypeError, ValueError):
        text = "(...)"
    return f"async {text}" if inspect.iscoroutinefunction(function) else text


def _factory(factory: Any) -> dict[str, str]:
    return {"default": f"factory {getattr(factory, '__name__', _show(factory))}"}


def _default(cls: type, name: str) -> dict[str, str]:
    """`{"default": text}` for a field that has one, `{}` for a required one: a dataclass's
    field, a model's field (anything with `model_fields`, as pydantic's models have), or a plain
    annotated attribute (a ClassVar too) with its class value."""
    data = {f.name: f for f in dataclasses.fields(cls)} if dataclasses.is_dataclass(cls) else {}
    model = getattr(cls, "model_fields", None)
    if name in data:
        if data[name].default_factory is not dataclasses.MISSING:
            return _factory(data[name].default_factory)
        return {} if data[name].default is dataclasses.MISSING else {"default": _show(data[name].default)}
    if isinstance(model, dict) and name in model:
        if model[name].default_factory is not None:
            return _factory(model[name].default_factory)
        return {} if model[name].is_required() else {"default": _show(model[name].default)}
    value = inspect.getattr_static(cls, name, _MISSING)
    return {} if value is _MISSING else {"default": _show(value)}


def _own(cls: type, package: str) -> list[type]:
    """`cls` and its bases that the package itself defines, base first: what a library's base class
    brings (a model's or an enum's own methods) is the library's surface, not the contracts'."""
    return [k for k in reversed(cls.__mro__) if k.__module__ == package or k.__module__.startswith(f"{package}.")]


def _fields(cls: type, package: str) -> dict[str, dict[str, str]]:
    """Every public annotated attribute of `cls` and its bases: its type as written, its default."""
    found = {}
    for klass in _own(cls, package):
        for name, annotation in vars(klass).get("__annotations__", {}).items():
            if not name.startswith("_"):
                found[name] = {"type": _annotation(annotation), **_default(cls, name)}
    return found


def _methods(cls: type, package: str) -> dict[str, str]:
    """Every public method and property, with its signature; `__init__` too, unless a dataclass
    made it (its fields say the same)."""
    found = {}
    for klass in _own(cls, package):
        for name, member in vars(klass).items():
            if name.startswith("_") and (name != "__init__" or dataclasses.is_dataclass(klass)):
                continue
            if isinstance(member, property):
                found[name] = "property"
            elif isinstance(member, staticmethod):
                found[name] = f"static {_signature(member.__func__)}"
            elif isinstance(member, classmethod):
                found[name] = f"class {_signature(member.__func__)}"
            elif isinstance(member, FunctionType):
                found[name] = _signature(member)
    return found


def _plain(value: Any) -> bool:
    return isinstance(value, _PLAIN) or (isinstance(value, (list, tuple)) and all(_plain(v) for v in value))


def describe(obj: Any, package: str) -> dict[str, Any]:
    """One object exported by `package` as plain data (see the module's docstring)."""
    if isinstance(obj, type):
        entry: dict[str, Any] = {
            "kind": "enum" if issubclass(obj, enum.Enum) else "class",
            "bases": [base.__name__ for base in obj.__bases__],
            "fields": _fields(obj, package),
            "abstract": sorted(getattr(obj, "__abstractmethods__", ())),
            "methods": _methods(obj, package),
        }
        if issubclass(obj, enum.Enum):
            entry["members"] = {name: _show(member.value) for name, member in obj.__members__.items()}
        return entry
    if inspect.isroutine(obj):
        return {"kind": "function", "signature": _signature(obj)}
    entry = {"kind": "constant", "type": type(obj).__name__}
    if _plain(obj):
        entry["value"] = obj
    return entry


def surface(package: ModuleType) -> dict[str, Any]:
    """The public surface of `package`: `{exported name: its description}`, as JSON-plain data."""
    names = [name for name in package.__all__ if name != VERSION_NAME]
    found = {name: describe(getattr(package, name), package.__name__) for name in names}
    return json.loads(json.dumps(found, sort_keys=True))


class Diff(NamedTuple):
    """What changed between two surfaces: `added` is allowed with a version bump, `broken` isn't."""

    added: tuple[str, ...] = ()
    broken: tuple[str, ...] = ()


def compare(old: dict[str, Any], new: dict[str, Any]) -> Diff:
    """The differences from the surface `old` to `new`, each a line naming the place."""
    added: list[str] = []
    broken: list[str] = []
    for name in sorted(old.keys() | new.keys()):
        if name not in old:
            added.append(name)
        elif name not in new:
            broken.append(f"{name}: removed")
        else:
            _compare_entry(name, old[name], new[name], added, broken)
    return Diff(tuple(added), tuple(broken))


def _compare_entry(name: str, old: dict[str, Any], new: dict[str, Any], added: list[str], broken: list[str]) -> None:
    for key in ("kind", "bases", "type", "value", "signature"):
        if old.get(key) != new.get(key):
            broken.append(f"{name}: {key} changed from {old.get(key)!r} to {new.get(key)!r}")
    for part in ("fields", "methods", "members"):
        was, now = old.get(part, {}), new.get(part, {})
        for item in sorted(was.keys() | now.keys()):
            place = f"{name}.{item}"
            if item not in now:
                broken.append(f"{place}: removed")
            elif item in was:
                if was[item] != now[item]:
                    broken.append(f"{place}: changed from {was[item]!r} to {now[item]!r}")
            elif part == "fields" and "default" not in now[item]:
                broken.append(f"{place}: a new field without a default")
            elif part == "methods" and item in new.get("abstract", ()):
                broken.append(f"{place}: a new abstract method")
            else:
                added.append(place)
    was, now = set(old.get("abstract", ())), set(new.get("abstract", ()))
    broken += [f"{name}.{item}: now abstract" for item in sorted(now - was) if item in old.get("methods", {})]
    added += [f"{name}.{item} (no longer abstract)" for item in sorted(was - now) if item in new.get("methods", {})]


def _breaking(diff: Diff) -> str:
    return ("A breaking change to the contracts (something removed, renamed, or with a changed type or default): "
            "it needs the owner's word.\n  " + "\n  ".join(diff.broken) + "\n"
            f"With the owner's yes: bump {VERSION_NAME} by one, add a line to docs/architecture/decisions.md, "
            f"raise every outside module's `contracts` number, and {RECORD} --breaking")  # fmt: skip


def _bump(diff: Diff, recorded_at: int) -> str:
    return (f"The contracts gained: {', '.join(diff.added)}. Bump {VERSION_NAME} in "
            f"src/assistant/contracts/__init__.py by one (to {recorded_at + 1}), then {RECORD}")  # fmt: skip


def check(recorded: dict[str, Any], live: dict[str, Any], version: int) -> str | None:
    """Why the live surface (at `version`) doesn't match the recorded file's content, with what to
    do about it; None when they match. The test's verdict."""
    diff, recorded_at = compare(recorded["surface"], live), recorded["version"]
    if diff.broken:
        return _breaking(diff)
    if diff.added and version <= recorded_at:
        return _bump(diff, recorded_at)
    if diff.added:
        return f"The contracts gained: {', '.join(diff.added)}, and {VERSION_NAME} is {version}. Now {RECORD}"
    if version != recorded_at:
        return (f"{VERSION_NAME} is {version}, but the surface was recorded at {recorded_at}: {RECORD} "
                f"(or set {VERSION_NAME} back)")  # fmt: skip
    return None


def refusal(recorded: dict[str, Any], live: dict[str, Any], version: int, breaking: bool = False) -> str | None:
    """Why the live surface may not be recorded over `recorded`; None when it may. An addition
    needs a higher `version`; a break needs that and `breaking` (the owner said yes)."""
    diff, recorded_at = compare(recorded["surface"], live), recorded["version"]
    if version < recorded_at:
        return f"{VERSION_NAME} is {version}, below the recorded {recorded_at}: it never goes down"
    if diff.broken and not breaking:
        return _breaking(diff)
    if (diff.broken or diff.added) and version <= recorded_at:
        return _bump(Diff((*diff.added, *diff.broken)), recorded_at)
    return None


def dumps(live: dict[str, Any], version: int) -> str:
    """The recorded file's text: the same surface and version always give the same text."""
    return json.dumps({"version": version, "surface": live}, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def read_recorded(path: Path = RECORDED) -> dict[str, Any] | None:
    """The recorded file's content, None when nothing is recorded yet."""
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record the contracts' public surface.")
    parser.add_argument("--breaking", action="store_true", help="record a breaking change (the owner said yes)")
    args = parser.parse_args(argv)

    from assistant import contracts

    live, version = surface(contracts), contracts.VERSION
    recorded = read_recorded()
    if recorded is not None and (why := refusal(recorded, live, version, args.breaking)):
        print(f"Not recorded. {why}")
        return 1
    content = dumps(live, version).encode("utf-8")
    same = RECORDED.is_file() and RECORDED.read_bytes() == content
    RECORDED.write_bytes(content)
    print(f"{'Unchanged' if same else 'Recorded'}: {RECORDED} ({len(live)} names, contracts version {version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
