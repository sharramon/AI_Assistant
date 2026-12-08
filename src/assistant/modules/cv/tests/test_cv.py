"""cv's own tests: the config check, the CV content, the request and result data, and that the
module loads, turns off and on, and swaps in place. No Rezi or Chrome."""

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from assistant.contracts import ActivateModule, DeactivateModule, ListModules, ModuleState, ReloadModule
from assistant.core import App
from assistant.modules.cv import CvModule
from assistant.modules.cv.content import SECTIONS, CvContent
from assistant.modules.cv.data import CvRequest, CvResult, ResumeRef
from assistant.modules.cv.module import settings

DEFAULTS = tomllib.loads((Path(__file__).parents[1] / "module.toml").read_text(encoding="utf-8"))


# --- the config -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change, problem", [
    ({"target_score": 0}, "target_score"),
    ({"max_rounds": 0}, "max_rounds"),
])
def test_a_bad_config_is_refused_with_the_reason(change, problem):
    with pytest.raises(ValueError, match=problem):
        settings(DEFAULTS | change)


# --- content and data -------------------------------------------------------------------------------------

def test_cv_content_knows_only_the_standard_sections():
    with pytest.raises(ValidationError, match="unknown sections"):
        CvContent(sections={"hobbies": ("chess",)})
    cv = CvContent(sections={"skills": ("Python",), "contact": ("me",), "summary": ("",)})
    assert cv.names() == ["skills", "contact"]  # an empty section counts as missing
    assert cv.lines("skills") == ("Python",) and CvContent(sections={}).lines("skills") == ()


def request(**change) -> dict:
    return {"company": "Acme", "role": "Engineer", "jd_text": "Build robots.",
            "base_cv": r"C:\Jobs\CV\CV_Test_Acme.pdf"} | change


def test_a_request_needs_the_job_and_a_pdf_base_cv():
    req = CvRequest(**request(target_score=95))
    assert req.degree_first is None and CvRequest.model_validate_json(req.model_dump_json()) == req
    assert CvRequest(**request(base_cv=r"C:\Jobs\CV\CV_Test_Acme.PDF")).base_cv.endswith(".PDF")
    for any_pdf in ("cv.pdf", r"D:\elsewhere\My Resume.pdf", "/tmp/resume.PDF"):  # any name, any folder, as given
        assert CvRequest(**request(base_cv=any_pdf)).base_cv == any_pdf
    for bad in (request(company=""), request(target_score=101), request(extra=1)):
        with pytest.raises(ValidationError):
            CvRequest(**bad)
    for not_pdf in (r"C:\Jobs\CV\CV_Test_Acme.odt", "resume.docx", "resume", "resume.pdf.txt"):
        with pytest.raises(ValidationError, match=r"base_cv must be a \.pdf file"):
            CvRequest(**request(base_cv=not_pdf))


def test_a_result_is_approved_only_with_your_yes_one_page_and_rezis_match():
    ok = CvResult(status="approved", pdf_path="out/CV.pdf", approved_by_user=True,
                  one_page=True, match_ok=True, scores=[78, 91], section_order=list(SECTIONS),
                  rezi_resume=ResumeRef(name="Acme – Engineer", id="r1"))
    assert ok.score == 91 and CvResult.model_validate_json(ok.model_dump_json()) == ok
    with pytest.raises(ValidationError, match="your yes"):
        CvResult(status="approved", pdf_path="x.pdf", one_page=True, match_ok=True)
    with pytest.raises(ValidationError, match="stop_reason"):
        CvResult(status="stopped")
    with pytest.raises(ValidationError):
        CvResult(status="stopped", stop_reason="rounds used up", scores=[101])
    with pytest.raises(ValidationError, match="unknown sections"):
        CvResult(status="stopped", stop_reason="x", section_order=["hobbies"])
    assert CvResult(status="stopped", stop_reason="rounds used up").score is None


def test_a_results_section_order_ignores_case_as_the_worker_may_write_it():
    """Fake job 3: cv_agent wrote "Summary", "Skills" …; the result must still read."""
    result = CvResult(status="stopped", stop_reason="x", section_order=["Summary", " Skills ", "EXPERIENCE"])
    assert result.section_order == ["summary", "skills", "experience"]
    with pytest.raises(ValidationError, match="listed twice"):
        CvResult(status="stopped", stop_reason="x", section_order=["summary", "Summary"])


def test_a_ready_result_is_everything_but_the_submit():
    from assistant.modules.cv.handoff import read_result, result_line, result_view

    ready = CvResult(status="ready", pdf_path="out/CV.pdf", one_page=True, scores=[80, 92])
    assert read_result(result_line(ready)) == ready
    assert result_view(ready, target_score=90)["status"] == "ready"
    with pytest.raises(ValidationError, match="ready needs one page, the PDF"):
        CvResult(status="ready")
    with pytest.raises(ValidationError, match="before the user's Submit"):
        CvResult(status="ready", pdf_path="out/CV.pdf", one_page=True, approved_by_user=True)
    with pytest.raises(ValidationError):
        CvResult(status="submitted", stop_reason="x")


# --- the module in the app --------------------------------------------------------------------------------

def config(section: dict | None = None) -> dict:
    return {"modules": {"enabled": ["cv"], "cv": (section or {}) | {"agent": {"enabled": False}}}, "core": {}}


async def state(app: App) -> ModuleState:
    return {m.id: m.state for m in (await app.router.send(ListModules())).value}["cv"]


async def test_it_loads_turns_off_and_on_and_swaps_in_place():
    app = App([CvModule], config())
    await app.start()
    try:
        assert await state(app) is ModuleState.ACTIVE
        assert (await app.router.send(DeactivateModule(module_id="cv"))).is_ok
        assert await state(app) is not ModuleState.ACTIVE
        assert (await app.router.send(ActivateModule(module_id="cv"))).is_ok
        assert await state(app) is ModuleState.ACTIVE
        reloaded = await app.router.send(ReloadModule(module_id="cv", now=True))
        assert reloaded.is_ok, reloaded.error
        assert await state(app) is ModuleState.ACTIVE
    finally:
        await app.stop()


async def test_a_bad_override_keeps_it_off():
    app = App([CvModule], config({"target_score": 0}))
    await app.start()
    try:
        assert await state(app) is not ModuleState.ACTIVE
    finally:
        await app.stop()
