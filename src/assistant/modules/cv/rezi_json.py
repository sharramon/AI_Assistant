"""Rezi's resume JSON as the CV's plain sections (`read_rezi`), and back (`write_rezi`).

**Rezi's format** (seen live 2026-11-07; `get_resume_format` lists the fields): `read_resume`
answers `{id, name, hiddenSections, ..., data}`; `data` has `contact` (fields, `city`/`state`/
`country` maybe `{label, value}`), `summary: {summary}`, and list sections as `{<uuid>: {fields...,
index, hide?}}`. `write_resume` takes the same object (`{name, jobTitle, jobCompany, jobDescription,
data}`). `read_real` reads it into the CV's lines (`Role, Company | Duration`, `• ` bullets;
education `Degree, Date GPA : x` then `School, Place`), and `write_rezi` writes a CV's sections
into it, so a CV goes to Rezi and back unchanged. Sections it can't place come back as `skipped`,
so nothing is lost silently. Anything that isn't this format is refused.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from assistant.modules.cv.content import CvContent


def read_rezi(data: Any) -> tuple[CvContent, list[str]]:
    """The sections of a resume in Rezi's format (`read_resume`'s answer, or its `data`), and the
    sections it couldn't place (`skipped`). ValueError when it isn't Rezi's format."""
    real = rezi_data(data)
    if real is None:
        raise ValueError(f"no resume sections found in Rezi's data (keys: {_keys(data)})")
    return read_real(real, data.get("hiddenSections", ()) if isinstance(data, dict) else ())


def _keys(data: Any) -> list[str]:
    return list(data)[:20] if isinstance(data, dict) else [type(data).__name__]


def _text_lines(text: str) -> list[str]:
    return [line.strip() for line in str(text).splitlines() if line.strip()]


# --- Rezi's real format ------------------------------------------------------------------------------------

# Rezi's section -> the CV's section. Rezi splits out military/research/teaching/involvement; the CVs keep
# them under experience. References aren't on the one page.
REZI_SECTIONS: dict[str, str] = {
    "contact": "contact", "summary": "summary", "skills": "skills", "experience": "experience",
    "military": "experience", "research": "experience", "involvement": "experience", "teaching": "experience",
    "projects": "projects", "education": "education", "coursework": "education", "awards": "awards",
    "certification": "awards", "publication": "publications",
}  # fmt: skip
# Per Rezi section: the fields of an entry's first line, then its date fields.
_HEAD: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "experience": (("role", "company", "location"), ("duration",)),
    "military": (("title", "branch", "location"), ("duration",)),
    "research": (("position", "project"), ("duration",)),
    "involvement": (("role", "organization", "location"), ("duration",)),
    "teaching": (("position", "course", "institution"), ("duration",)),
    "projects": (("title", "organization"), ("duration", "date")),
    "coursework": (("name", "department"), ("date",)),
    "awards": (("name", "institution"), ("date",)),
    "certification": (("name", "department"), ("date",)),
    "publication": (("title", "conference"), ("date",)),
}  # fmt: skip
_BULLETED = ("awards", "certification", "publication")  # one "• " line per entry, as on the CVs
_DEGREE = re.compile(r"(?P<q>.+?),\s*(?P<d>(?:Expected\s+)?(?:[A-Z][a-z]+\.?\s+)?\d{4})(?:\s+GPA\s*:?\s*(?P<g>.+))?")
_BULLET = re.compile(r"^\s*[•·\-*]\s*")


def rezi_data(data: Any) -> dict[str, Any] | None:
    """The `data` of a resume in Rezi's real format (the whole answer or its `data`), else None."""
    inner = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    if not isinstance(inner, dict):
        return None
    for key, value in inner.items():
        if key == "summary" and isinstance(value, dict) and "summary" in value:
            return inner
        if key in REZI_SECTIONS and isinstance(value, dict) and value and all(
                isinstance(e, dict) and "index" in e for e in value.values()):  # fmt: skip
            return inner
    return None


def _value(value: Any) -> str:
    """A field as text: `{label, value}` gives its value."""
    if isinstance(value, dict):
        value = value.get("value") or value.get("label") or ""
    return str(value).strip() if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def entries(section: Any) -> list[tuple[str, dict[str, Any]]]:
    """A list section's (uuid, entry) in Rezi's order (`index`), hidden ones left out."""
    if not isinstance(section, dict):
        return []
    found = [(k, e) for k, e in section.items() if isinstance(e, dict) and not e.get("hide")]
    return sorted(found, key=lambda kv: kv[1].get("index", 0) if isinstance(kv[1].get("index"), int) else 0)


def _bullets(text: str) -> list[str]:
    return [f"• {_BULLET.sub('', line)}" for line in _text_lines(text) if _BULLET.sub("", line)]


def _real_entry(kind: str, entry: dict[str, Any]) -> list[str]:
    if kind == "skills":
        return _text_lines(_value(entry.get("skill")))
    if kind == "education":
        q, d, g = (_value(entry.get(k)) for k in ("qualification", "date", "gpa"))
        first = ", ".join(p for p in (q, d) if p) + (f" GPA : {g}" if g else "")
        place = ", ".join(p for p in (_value(entry.get("institution")), _value(entry.get("location"))) if p)
        minor = _value(entry.get("minor"))
        return [line for line in (first, place, f"Minor: {minor}" if minor else "") if line] + _bullets(
            _value(entry.get("description")))  # fmt: skip
    heads, dates = _HEAD.get(kind, ((), ()))
    head: list[str] = []
    for field in heads:
        text = _value(entry.get(field))
        if text and text not in head:  # Rezi often repeats the company as the location
            head.append(text)
    when = next((t for t in (_value(entry.get(f)) for f in dates) if t), "")
    line = ", ".join(head) + (f" | {when}" if when else "")
    if kind in _BULLETED:
        return ([f"• {line}"] if line else []) + _bullets(_value(entry.get("description")))
    lines = [line] if line else []
    if url := _value(entry.get("url")):
        lines.append(url)
    return lines + _bullets(_value(entry.get("description")))


def _real_contact(contact: dict[str, Any]) -> list[str]:
    place = ", ".join(p for p in (_value(contact.get("city")), _value(contact.get("state"))) if p) or _value(
        contact.get("country"))  # fmt: skip
    parts = [_value(contact.get(k)) for k in ("phone", "email", "linkedin", "website")] + [place]
    return [line for line in (_value(contact.get("name")), " | ".join(p for p in parts if p)) if line]


def read_real(data: dict[str, Any], hidden: Any = ()) -> tuple[CvContent, list[str]]:
    """A resume's `data` in Rezi's real format as the CV's sections; sections it doesn't map and
    sections Rezi hides (`hiddenSections`) come back as `skipped`."""
    hidden = {str(h) for h in hidden} if isinstance(hidden, (list, tuple, set)) else set()
    found: dict[str, list[str]] = {}
    skipped: list[str] = []
    for key, value in data.items():
        if value in (None, "", {}, []):
            continue
        name = REZI_SECTIONS.get(key)
        if name is None or key in hidden:
            skipped.append(key)
        elif key == "contact":
            found.setdefault(name, []).extend(_real_contact(value) if isinstance(value, dict) else [])
        elif key == "summary":
            found.setdefault(name, []).extend(_text_lines(_value(value.get("summary") if isinstance(value, dict)
                                                                 else value)))  # fmt: skip
        else:
            found.setdefault(name, []).extend(line for _, e in entries(value) for line in _real_entry(key, e))
    found = {n: lines for n, lines in found.items() if lines}
    if not found:
        raise ValueError(f"no resume sections found in Rezi's data (keys: {_keys(data)})")
    return CvContent(sections={n: tuple(lines) for n, lines in found.items()}), skipped


def split_head(line: str) -> tuple[str, str, str]:
    """`Role, Company | Dates` -> (role, company, dates); the role ends at the first comma."""
    head, _, when = line.rpartition(" | ") if " | " in line else (line, "", "")
    first, _, rest = head.partition(", ")
    return first.strip(), rest.strip(), when.strip()


def _contact_fields(lines: tuple[str, ...], left_out: list[str]) -> dict[str, Any]:
    fields: dict[str, Any] = {"name": lines[0].strip()} if lines else {}
    for line in lines[1:]:
        for part in (p.strip() for p in line.split("|")):
            if not part:
                continue
            if "@" in part and " " not in part:
                fields.setdefault("email", part)
            elif "linkedin" in part.lower():
                fields.setdefault("linkedin", part)
            elif re.fullmatch(r"[\d\s()+.\-]{7,}", part):
                fields.setdefault("phone", part)
            elif re.fullmatch(r"(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?", part, re.I):
                fields.setdefault("website", part)
            elif m := re.fullmatch(r"([^,]+),\s*([^,]+)", part):
                fields.setdefault("city", m[1].strip())
                fields.setdefault("state", m[2].strip())
            else:
                left_out.append(part)  # a headline like "XR Software Engineer": Rezi's contact has no field for it
    return fields


def _keyed(kind: str, items: list[dict[str, Any]], keys: list[str]) -> dict[str, Any]:
    """Entries keyed like Rezi's: the resume's own uuids first (`keys`, an update), then new ones;
    its entries beyond the new ones are hidden, so an update never leaves an old line showing."""
    out: dict[str, Any] = {}
    for i, item in enumerate(items):
        out[keys[i] if i < len(keys) else str(uuid.uuid4())] = item | {"index": i}
    for i, key in enumerate(keys[len(items):], start=len(items)):
        out[key] = {"index": i, "hide": True}
    return out


def _section_items(name: str, lines: tuple[str, ...]) -> tuple[str, list[dict[str, Any]]]:
    """One CV section as (Rezi section, its entries)."""
    plain = [line.strip() for line in lines if line.strip()]
    if name == "skills":
        return "skills", [{"skill": line} for line in plain]
    if name in ("awards", "publications"):
        field = "name" if name == "awards" else "title"
        return ("awards" if name == "awards" else "publication"), [{field: _BULLET.sub("", line)} for line in plain]
    items: list[dict[str, Any]] = []
    for line in plain:
        if _BULLET.match(line):
            if not items:
                items.append({})
            items[-1].setdefault("_bullets", []).append(_BULLET.sub("", line))
        elif name == "education":
            if items and "institution" not in items[-1] and "_bullets" not in items[-1]:
                school, _, place = line.partition(", ")
                items[-1] |= {"institution": school.strip()} | ({"location": place.strip()} if place.strip() else {})
            elif m := _DEGREE.fullmatch(line):
                items.append({"qualification": m["q"].strip(), "date": m["d"].strip()}
                             | ({"gpa": m["g"].strip()} if m["g"] else {}))  # fmt: skip
            else:
                items.append({"qualification": line})
        else:
            first, rest, when = split_head(line)
            title, org = ("role", "company") if name == "experience" else ("title", "organization")
            items.append({title: first} | ({org: rest} if rest else {}) | ({"duration": when} if when else {}))
    for item in items:
        if bullets := item.pop("_bullets", None):
            item["description"] = "\n".join(bullets)
    return name, items


def write_rezi(content: CvContent, name: str, job_title: str = "", job_company: str = "", job_description: str = "",
               existing: Any = None) -> tuple[dict[str, Any], list[str]]:  # fmt: skip
    """The CV's sections as Rezi's resume object for `write_resume`, and the lines Rezi has no field
    for (`left_out`). `existing`: the resume being updated (`read_resume`'s answer), whose entry
    uuids are reused so the update replaces its entries instead of adding to them."""
    old = rezi_data(existing) or {}
    left_out: list[str] = []
    data: dict[str, Any] = {}
    for section, lines in content.sections.items():
        if not any(line.strip() for line in lines):
            continue
        if section == "contact":
            data["contact"] = _contact_fields(tuple(line for line in lines if line.strip()), left_out)
        elif section == "summary":
            data["summary"] = {"summary": "\n".join(line.strip() for line in lines if line.strip())}
        else:
            kind, items = _section_items(section, lines)
            keys = [k for k, _ in entries(old.get(kind))]
            data[kind] = _keyed(kind, items, keys)
    resume: dict[str, Any] = {"name": name, "data": data}
    for key, value in (("jobTitle", job_title), ("jobCompany", job_company), ("jobDescription", job_description)):
        if value:
            resume[key] = value
    return resume, left_out
