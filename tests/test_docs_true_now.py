"""The permanent docs say what is true now: no date stamps outside a measurement, no `file.py:123`
citations, no tool or event name that no menu and no manifest has (scripts/docs_check.py)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = {"cv.task", "cv.job_finished", "modules.on", "hub.send"}


def build_docs():
    spec = importlib.util.spec_from_file_location("build_docs", ROOT / "scripts" / "build_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def found(text: str, page: str = "docs/api/page.md") -> list[tuple[int, str, str]]:
    return [(f.line, f.kind, f.text) for f in build_docs().docs_check.check_page(page, text, NAMES)]


def test_the_permanent_docs_have_no_stale_spots():
    docs = build_docs()
    findings = docs.docs_findings()
    assert not findings, docs.docs_check.report(findings)


def test_the_real_names_come_from_the_menus_and_the_manifests():
    docs = build_docs()
    names = docs.real_names()
    assert {"cv.task", "hub.send", "modules.on", "permissions.grant", "cv.job_finished", "modules.use_item"} <= names
    pages = {docs.shown(p) for p in docs.permanent_pages()}
    assert {"docs/architecture/README.md", "docs/agents/spike.md", "src/assistant/modules/cv/docs/README.md"} <= pages
    assert not [p for p in pages if "next-steps" in p or p.endswith(".html")]


def test_a_date_is_flagged_unless_the_line_is_a_measurement_or_the_page_a_dated_record():
    text = "Built 2026-11-12, reloaded 2026-11-13.\n\nFirst word in 1.2 s (Measured 2026-11-03).\nTrue as of 2026-01-05."
    assert found(text) == [(1, "date", "2026-11-12"), (1, "date", "2026-11-13")]
    assert found(text, "docs/agents/spike.md") == []
    assert found('model = "sherpa-onnx-streaming-zipformer-en-2023-06-26"') == []  # a name, not a date stamp


def test_a_line_citation_is_flagged_and_a_file_name_is_not():
    text = "See `callers.py:23` and tools.py:87-92.\nThe class is in `callers.py`; the port is 8000:80."
    assert found(text) == [(1, "line citation", "callers.py:23"), (1, "line citation", "tools.py:87-92")]


def test_an_unknown_name_is_flagged_and_real_names_wildcards_files_and_config_keys_are_not():
    text = ("It sends `cv.job_ready` through `hub.tell`.\n"
            "`cv.task` publishes `cv.job_finished`; a listener takes `cv.*`.\n"
            "`modules.toml` holds `modules.enabled`; `voice.start` and `os.path` have no real prefix.\n"
            "`cv.task(job)` and cv.nothing outside backticks aren't checked.")
    assert found(text) == [(1, "unknown name", "cv.job_ready"), (1, "unknown name", "hub.tell")]
