"""The additive rule for `assistant.contracts` (docs/next-steps/contract-versions.md): the live
public surface against the recorded one, tests/contract_surface.json.

Something added: bump `VERSION` by one and run scripts/record_contracts.py. Something removed,
renamed or changed: a breaking change, which needs the owner's word. The rule itself is tested on
a small fake package, so those tests don't depend on the real contracts.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from assistant import contracts


def _script() -> ModuleType:
    """scripts/record_contracts.py: the one place that builds and compares surfaces."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "record_contracts.py"
    spec = importlib.util.spec_from_file_location("record_contracts", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cs = _script()


def test_the_contracts_match_the_recorded_surface() -> None:
    recorded = cs.read_recorded()
    assert recorded is not None, f"No recorded surface yet: {cs.RECORD}"
    problem = cs.check(recorded, cs.surface(contracts), contracts.VERSION)
    assert problem is None, problem


def test_the_recorded_file_is_what_the_script_would_write_again() -> None:
    recorded = cs.read_recorded()
    assert cs.RECORDED.read_bytes() == cs.dumps(recorded["surface"], recorded["version"]).encode("utf-8")
    assert cs.VERSION_NAME not in recorded["surface"] and "Manifest" in recorded["surface"]


# --- the rule, on a fake package ---

SOURCE = '''
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import ClassVar

VERSION = 1
LIMIT = 3
NAMES = ("a", "b")


class Kind(Enum):
    PLAIN = "plain"


@dataclass(frozen=True)
class Card:
    title: str
    size: int = 1
    tags: tuple[str, ...] = field(default_factory=tuple)


class IThing(ABC):
    multiple: ClassVar[bool] = False

    @abstractmethod
    async def run(self, x: int) -> str: ...

    def hint(self) -> str:
        return ""


class Handle:
    def __init__(self, what: str) -> None:
        self.what = what


def helper(name: str, strict: bool = False) -> bool:
    return True
'''
EXPORTS = ("VERSION", "LIMIT", "NAMES", "Kind", "Card", "IThing", "Handle", "helper")


def fake(*changes: tuple[str, str], more: tuple[str, ...] = (), less: tuple[str, ...] = ()) -> dict:
    """The surface of the fake package, its source changed by each (old text, new text)."""
    source = SOURCE
    for old, new in changes:
        assert old in source
        source = source.replace(old, new)
    package = ModuleType("fake_contracts")
    sys.modules[package.__name__] = package  # a dataclass looks its module up while it is made
    try:
        exec(source, package.__dict__)
    finally:
        del sys.modules[package.__name__]
    package.__all__ = [name for name in (*EXPORTS, *more) if name not in less]
    return cs.surface(package)


def recorded(surface: dict, version: int = 1) -> dict:
    return {"version": version, "surface": surface}


def test_the_surface_names_what_a_module_can_see() -> None:
    found = fake()
    assert sorted(found) == ["Card", "Handle", "IThing", "Kind", "LIMIT", "NAMES", "helper"]  # VERSION apart
    assert found["LIMIT"] == {"kind": "constant", "type": "int", "value": 3}
    assert found["NAMES"] == {"kind": "constant", "type": "tuple", "value": ["a", "b"]}
    assert found["helper"] == {"kind": "function", "signature": "(name: 'str', strict: 'bool' = False) -> 'bool'"}
    assert found["Kind"]["kind"] == "enum" and found["Kind"]["members"] == {"PLAIN": "'plain'"}
    assert found["Card"]["fields"] == {"title": {"type": "str"}, "size": {"type": "int", "default": "1"},
                                       "tags": {"type": "tuple[str, ...]", "default": "factory tuple"}}  # fmt: skip
    assert found["Card"]["bases"] == ["object"] and found["Card"]["methods"] == {}
    thing = found["IThing"]
    assert thing["bases"] == ["ABC"] and thing["abstract"] == ["run"]
    assert thing["fields"] == {"multiple": {"type": "ClassVar[bool]", "default": "False"}}
    assert thing["methods"] == {"run": "async (self, x: 'int') -> 'str'", "hint": "(self) -> 'str'"}
    assert found["Handle"]["methods"] == {"__init__": "(self, what: 'str') -> 'None'"}
    assert cs.dumps(found, 1) == cs.dumps(fake(), 1) and cs.dumps(found, 1).endswith("}\n")  # the same text again


def test_no_change_passes() -> None:
    assert cs.check(recorded(fake()), fake(), 1) is None
    assert cs.refusal(recorded(fake()), fake(), 1) is None  # recording again changes nothing
    # A bump with nothing new (a change the surface can't see) is recorded, and asked for.
    assert "recorded at 1" in cs.check(recorded(fake()), fake(), 2)
    assert cs.refusal(recorded(fake()), fake(), 2) is None
    assert "never goes down" in cs.refusal(recorded(fake(), 2), fake(), 1)


def test_an_addition_asks_for_a_bump_and_a_record() -> None:
    grown = fake(
        ("    size: int = 1\n", "    size: int = 1\n    note: str = ''\n"),  # a field with a default
        ('    PLAIN = "plain"\n', '    PLAIN = "plain"\n    RISKY = "risky"\n'),  # an enum member
        ("    def hint(self)", "    def more(self) -> int:\n        return 0\n\n    def hint(self)"),  # a method with a body
        ("LIMIT = 3\n", "LIMIT = 3\nMORE = 4\n\n\nclass Extra:\n    pass\n"),
        more=("MORE", "Extra"),
    )
    old = recorded(fake())
    assert cs.compare(old["surface"], grown) == cs.Diff(added=("Card.note", "Extra", "IThing.more", "Kind.RISKY", "MORE"))
    asked = cs.check(old, grown, 1)  # nothing done yet
    assert "Card.note" in asked and "Bump VERSION" in asked and "(to 2)" in asked and "record_contracts.py" in asked
    assert "Bump VERSION" in cs.refusal(old, grown, 1)  # the script won't record it without the bump
    bumped = cs.check(old, grown, 2)  # VERSION bumped, not recorded yet
    assert "Bump" not in bumped and "record_contracts.py" in bumped
    assert cs.refusal(old, grown, 2) is None  # the script records it
    assert cs.check(recorded(grown, 2), grown, 2) is None  # both done: the test passes


def test_a_removal_or_a_change_is_a_breaking_change() -> None:
    old = recorded(fake())
    breaks = {
        "Card.size: removed": fake(("    size: int = 1\n", "")),
        "Card.size: changed": fake(("size: int = 1", "size: str = 1")),  # a field's type
        "Card.size: changed from": fake(("size: int = 1", "size: int = 2")),  # a field's default
        "Card.note: a new field without a default": fake(("    title: str\n", "    title: str\n    note: str\n")),
        "Kind.PLAIN: changed": fake(('PLAIN = "plain"', 'PLAIN = "simple"')),
        "IThing.hint: removed": fake(("    def hint(self) -> str:\n        return \"\"\n", "")),
        "IThing.run: changed": fake(("x: int) -> str", "x: str) -> str")),
        "IThing.must: a new abstract method": fake(
            ("    def hint(self)", "    @abstractmethod\n    def must(self) -> int: ...\n\n    def hint(self)")),
        "IThing.hint: now abstract": fake(("    def hint(self)", "    @abstractmethod\n    def hint(self)")),
        "IThing: bases changed": fake(("class IThing(ABC):", "class IThing:")),
        "helper: signature changed": fake(("strict: bool = False", "strict: bool = True")),
        "LIMIT: value changed from 3 to 5": fake(("LIMIT = 3", "LIMIT = 5")),
        "Handle: removed": fake(less=("Handle",)),
        "Handle.__init__: changed": fake(("def __init__(self, what: str)", "def __init__(self, what: str, more: int)")),
    }  # fmt: skip
    for line, broken in breaks.items():
        for version in (1, 2):  # a bump alone never makes it pass
            problem = cs.check(old, broken, version)
            assert problem and "breaking change" in problem and "owner's word" in problem and line in problem, line
        assert "owner's word" in cs.refusal(old, broken, 2)  # not recorded without --breaking
        assert "Bump VERSION" in cs.refusal(old, broken, 1, breaking=True)  # nor without the bump
        assert cs.refusal(old, broken, 2, breaking=True) is None
        assert cs.check(recorded(broken, 2), broken, 2) is None  # recorded with the owner's yes
    # A rename is a removal and an addition: breaking, and the field is named.
    renamed = cs.check(old, fake(("size: int = 1", "width: int = 1")), 2)
    assert "breaking change" in renamed and "Card.size: removed" in renamed
    # An abstract method that gains a body is an addition, not a break.
    eased = fake(("    @abstractmethod\n    async def run(self, x: int) -> str: ...",
                  "    async def run(self, x: int) -> str:\n        return ''"))  # fmt: skip
    assert cs.compare(old["surface"], eased) == cs.Diff(added=("IThing.run (no longer abstract)",))
