"""A CV as plain sections: the eight standard section ids, each with its lines of text.

A CV holds any of the sections (`SECTIONS`), in any order. Lines are plain text with two marks:
- `• text` is a bullet (`BULLET`);
- `left | right` in Experience, Projects, Education, Awards or Publications (`ENTRY_SECTIONS`) is
  an entry line: the left part, then the dates.
The first Contact line is the name.

Readers: `pdf_read.read_pdf` (a CV PDF) and `rezi_json.read_rezi` (Rezi's resume JSON). Both map
the headings found on the CVs to the sections with `heading_section` (`HEADINGS`: "Introduction"
is the summary, "Additional Experience" joins Experience, "Accomplishments & Publications" is
Awards).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict, field_validator

# Every section a CV can have, in the usual order.
SECTIONS: tuple[str, ...] = (
    "contact", "summary", "skills", "experience", "projects", "education", "awards", "publications",
)  # fmt: skip

# The page's heading for each section (Contact has none).
TITLES = {
    "summary": "Summary", "skills": "Skills", "experience": "Experience", "projects": "Projects",
    "education": "Education", "awards": "Awards", "publications": "Publications",
}  # fmt: skip

# Heading names found on the CVs (lower case, "&" as "and") -> section. The titles above map back too.
HEADINGS = {
    **{title.lower(): name for name, title in TITLES.items()},
    "introduction": "summary", "professional summary": "summary", "profile": "summary", "objective": "summary",
    "technical skills": "skills", "core skills": "skills",
    "relevant experience": "experience", "work experience": "experience",
    "professional experience": "experience", "additional experience": "experience",
    "selected projects": "projects",
    "accomplishments": "awards", "accomplishments and publications": "awards", "honors": "awards",
    "awards and honors": "awards", "honors and awards": "awards",
}  # fmt: skip

ENTRY_SECTIONS = ("experience", "projects", "education", "awards", "publications")
BULLET = "• "


def heading_section(heading: str) -> str | None:
    """The section a heading name stands for, or None if it isn't one the CVs use."""
    key = re.sub(r"\s+", " ", heading.replace("&", " and ")).strip().lower()
    return HEADINGS.get(key)


def check_sections(names: Iterable[str], what: str) -> list[str]:
    """`names` as a list of section ids (case and spaces ignored: "Summary" is `summary`), if each
    is a known section and none repeats; else ValueError naming `what`."""
    names = [n.strip().lower() if isinstance(n, str) else n for n in names]
    unknown = [n for n in names if n not in SECTIONS]
    if unknown:
        raise ValueError(f"{what}: unknown sections {unknown}; known: {list(SECTIONS)}")
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        raise ValueError(f"{what}: sections listed twice {repeated}")
    return names


class CvContent(BaseModel):
    """One CV's text by section id (each a list of lines). Read only: a change makes a new one."""

    model_config = ConfigDict(frozen=True)

    sections: dict[str, tuple[str, ...]]

    @field_validator("sections")
    @classmethod
    def _known(cls, value: dict[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
        check_sections(value, "CV")
        return value

    def names(self) -> list[str]:
        """The sections this CV has, with at least one line, in the order they were given."""
        return [name for name, lines in self.sections.items() if any(line.strip() for line in lines)]

    def lines(self, name: str) -> tuple[str, ...]:
        """One section's lines; () if the CV doesn't have it."""
        return self.sections.get(name, ())
