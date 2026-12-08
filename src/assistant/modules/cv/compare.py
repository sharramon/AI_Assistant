"""A compare of the CV with what Rezi read of it, as data: the `compare` of a `CvResult`.

`Comparison` holds the issues and how many lines were checked; `CvResult` checks its `compare`
value with `Comparison.from_value` and refuses a result that says `match_ok` beside issues.

The issue kinds:
- `missing_section`: Rezi has nothing under a section the CV has;
- `missing`: a line Rezi didn't read anywhere;
- `moved`: a line Rezi read under another section (`found_in`);
- `extra`: a line Rezi shows that isn't on the CV.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from assistant.modules.cv.content import SECTIONS

KINDS = ("missing_section", "missing", "moved", "extra")


@dataclass(frozen=True)
class Issue:
    """One difference: its kind, the section, the line, and where Rezi put it (`moved` only)."""

    kind: str
    section: str
    line: str = ""
    found_in: str = ""

    def as_value(self) -> dict[str, str]:
        value = {"kind": self.kind, "section": self.section, "line": self.line}
        if self.found_in:
            value["found_in"] = self.found_in
        return value


@dataclass(frozen=True)
class Comparison:
    """The compare's outcome: every issue, and how many lines were checked."""

    issues: tuple[Issue, ...] = ()
    checked: int = 0
    mode: str = "sections"  # or "text"

    @property
    def match_ok(self) -> bool:
        return not self.issues

    def summary(self) -> str:
        if self.match_ok:
            return f"same content: all {self.checked} lines found"
        n = {k: sum(1 for i in self.issues if i.kind == k) for k in KINDS}
        parts = [f"{n[k]} {k.replace('_', ' ')}" for k in KINDS if n[k]]
        return f"{len(self.issues)} issue(s) in {self.checked} lines: {', '.join(parts)}"

    def as_value(self) -> dict[str, Any]:
        return {"match_ok": self.match_ok, "mode": self.mode, "checked": self.checked,
                "summary": self.summary(), "issues": [i.as_value() for i in self.issues]}  # fmt: skip

    @classmethod
    def from_value(cls, value: dict[str, Any]) -> Comparison:
        """Back from `as_value` (a `CvResult`'s `compare`). ValueError if it isn't one."""
        if not isinstance(value, dict) or not isinstance(value.get("issues", []), list):
            raise ValueError("compare must be a compare's value (match_ok, issues, ...)")
        issues = []
        for item in value.get("issues", []):
            if not isinstance(item, dict) or item.get("kind") not in KINDS or item.get("section") not in SECTIONS:
                raise ValueError(f"compare: not an issue {item!r}; kinds {list(KINDS)}")
            issues.append(Issue(item["kind"], item["section"], str(item.get("line", "")), str(item.get("found_in", ""))))
        checked = value.get("checked", 0)
        comparison = cls(tuple(issues), checked if isinstance(checked, int) else 0, str(value.get("mode", "sections")))
        if "match_ok" in value and bool(value["match_ok"]) != comparison.match_ok:
            raise ValueError("compare: match_ok doesn't agree with its issues")
        return comparison
