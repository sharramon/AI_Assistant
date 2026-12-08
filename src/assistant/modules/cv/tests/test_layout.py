"""cv's data folder (`data_folder`, config/cv.toml): set, it becomes the worker's workspace, with
everything kept in it, and the module's own workspace is copied there at its first use."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from app_kit.config import merge
from assistant.contracts import ListModules, ModuleState
from assistant.core import App
from assistant.modules.cv import CvModule
from assistant.modules.cv.module import settings

CV = Path(__file__).resolve().parents[1]  # cv's own module folder
DEFAULTS = tomllib.loads((CV / "module.toml").read_text(encoding="utf-8"))


def test_a_data_folder_is_the_workspace_with_everything_in_it(tmp_path) -> None:
    unset = settings(DEFAULTS)
    assert unset["data_folder"] == "" and unset["data_from"] == str(CV / "workspace")
    data = tmp_path / "cv_data"
    checked = settings(merge(DEFAULTS, {"data_folder": str(data)}))
    assert checked["data_folder"] == str(data.resolve()) and checked["data_from"] == str(CV / "workspace")
    assert Path(checked["agent"]["config"]["workspace"]) == data.resolve()
    assert Path(checked["output_dir"]) == data.resolve() / "out" and Path(checked["work_dir"]) == data.resolve() / "work"
    assert Path(checked["tool"]["data_dir"]) == data.resolve() / "cv_tool"
    assert Path(checked["rules_dir"]).is_relative_to(data.resolve())
    assert all(Path(s).is_relative_to(data.resolve()) for s in checked["job_skills"])
    with pytest.raises(ValueError, match="outside the repo"):
        settings(merge(DEFAULTS, {"data_folder": str(CV / "data")}))


async def test_turning_it_on_copies_the_old_workspace_once(tmp_path) -> None:
    old, data = tmp_path / "old", tmp_path / "data"
    (old / "out").mkdir(parents=True)
    (old / "out" / "CV_Test_Acme.pdf").write_bytes(b"%PDF")
    section = {"data_folder": str(data), "agent": {"enabled": False, "workspace": str(old)}}
    app = App([CvModule], {"modules": {"enabled": ["cv"], "cv": section}, "core": {}})
    await app.start()
    try:
        states = {m.id: m.state for m in (await app.router.send(ListModules())).value}
        assert states["cv"] is ModuleState.ACTIVE
        assert (data / "out" / "CV_Test_Acme.pdf").read_bytes() == b"%PDF"
        assert (old / "out" / "CV_Test_Acme.pdf").is_file()  # copied, never moved
    finally:
        await app.stop()
