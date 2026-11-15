"""The check that keeps the permanent docs saying what is true now.

A permanent page (docs/architecture, docs/api, docs/agents, every module's own docs) holds no date
stamp outside a measurement line, no `file.py:123` citation, and no tool or event name in backticks
that no menu and no manifest has. This file only reads text: scripts/build_docs.py gives it the pages
and the real names (`docs_findings`), prints what it finds after a build, and
tests/test_docs_true_now.py fails on any finding.

The exemptions are the constants below: change them there, never in a check.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from typing import NamedTuple

DATE = "date"
CITATION = "line citation"
UNKNOWN_NAME = "unknown name"

# A date stays on a line that says it is a measurement or a dated outside fact.
MEASUREMENT_WORDS = ("measured", "checked", "as of", "tested on")
# Pages that are the record of a dated experiment: no date on them is a finding.
DATED_PAGES = frozenset({"docs/agents/spike.md"})
# `settings.json`, `site.css`: a file, not a tool.
FILE_EXTENSIONS = frozenset({"toml", "json", "jsonl", "md", "py", "js", "css", "html", "pdf", "txt", "log", "ps1",
                             "yml", "svg"})
# Config keys whose first word is also a tool prefix.
CONFIG_KEYS = frozenset({"modules.enabled"})

# Not after a hyphen: `zipformer-en-2023-06-26` is a model's name, not a date stamp.
DATE_RE = re.compile(r"(?<![\w-])20\d\d-\d\d-\d\d\b")
CITATION_RE = re.compile(r"\b\w+\.py:\d+(?:-\d+)?")
CODE_RE = re.compile(r"`([^`\n]+)`")
NAME_RE = re.compile(r"([a-z0-9_]+)\.([a-z0-9_]+|\*)")
WILDCARD = "*"


class Finding(NamedTuple):
    """One stale spot: the page (as the caller named it), the 1-based line, the kind, the offending text."""

    page: str
    line: int
    kind: str
    text: str

    def __str__(self) -> str:
        return f"{self.page}:{self.line}: {self.kind}: {self.text}"


def dates(page: str, line: str, names: frozenset[str]) -> Iterator[str]:
    """Every date stamp on the line, unless the page is a dated record or the line a measurement."""
    lowered = line.lower()
    if page in DATED_PAGES or any(word in lowered for word in MEASUREMENT_WORDS):
        return
    yield from DATE_RE.findall(line)


def citations(page: str, line: str, names: frozenset[str]) -> Iterator[str]:
    """Every source line citation (`callers.py:23`, tools.py:87-92) on the line."""
    yield from CITATION_RE.findall(line)


def unknown_names(page: str, line: str, names: frozenset[str]) -> Iterator[str]:
    """Every backticked `prefix.name` whose prefix is a real one and whose name isn't (a `prefix.*`
    wildcard passes; a file name and a listed config key are skipped)."""
    prefixes = {name.partition(".")[0] for name in names}
    for token in CODE_RE.findall(line):
        match = NAME_RE.fullmatch(token)
        if not match or match[1] not in prefixes or token in names:
            continue
        if match[2] == WILDCARD or match[2] in FILE_EXTENSIONS or token in CONFIG_KEYS:
            continue
        yield token


# Each kind of finding and the check that yields its offending texts for one line.
CHECKS: dict[str, Callable[[str, str, frozenset[str]], Iterable[str]]] = {
    DATE: dates,
    CITATION: citations,
    UNKNOWN_NAME: unknown_names,
}


def check_page(page: str, text: str, names: Iterable[str] = ()) -> list[Finding]:
    """The findings in one page's Markdown `text`. `names` are the real tool and event names."""
    real = frozenset(n for n in names if not n.endswith(WILDCARD))
    return [Finding(page, number, kind, found)
            for number, line in enumerate(text.splitlines(), 1)
            for kind, check in CHECKS.items()
            for found in check(page, line, real)]


def check_pages(pages: dict[str, str], names: Iterable[str] = ()) -> list[Finding]:
    """The findings in every page (`pages`: name to Markdown text), in page then line order."""
    real = frozenset(names)
    return [finding for page, text in pages.items() for finding in check_page(page, text, real)]


def counts(findings: Iterable[Finding]) -> dict[str, int]:
    """How many findings of each kind, every kind listed."""
    found = list(findings)
    return {kind: sum(f.kind == kind for f in found) for kind in CHECKS}


def report(findings: list[Finding]) -> str:
    """The findings as readable lines under a one-line count, for the build's warning and the test."""
    total = ", ".join(f"{n} {kind}" for kind, n in counts(findings).items())
    return "\n".join([f"{len(findings)} stale spots in the permanent docs ({total}):", *(f"  {f}" for f in findings)])
