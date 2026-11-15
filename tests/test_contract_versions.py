"""A version on the contracts (docs/next-steps/contract-versions.md): `assistant.contracts.VERSION`,
and `contracts = N` in a module's `module.toml`. A module asking for more than the app has is
refused alone, at startup and on `AddModule`; one asking for less or nothing runs; a bad value is a
startup error. `scripts/move_add_on.py` writes the line into the copy it moves out."""

from __future__ import annotations

import importlib
import importlib.util
import logging
import re
import sys
import tomllib
import uuid
from pathlib import Path

import pytest

from assistant import contracts
from assistant.contracts import ActivateModule, AddModule, Manifest, ModuleContext, ModuleProtocol, ModuleState
from assistant.core import App, StartupError, loader
from assistant.core.registry import resolve_modules
from assistant.testkit import make_config

REPO = Path(__file__).resolve().parents[1]


class Plain(ModuleProtocol):
    manifest = Manifest(id="plain_part")

    async def init(self, ctx: ModuleContext) -> None:
        pass


class Older(Plain):
    manifest = Manifest(id="older_part")


class Newer(Plain):
    manifest = Manifest(id="newer_part")


class NeedsNewer(Plain):
    manifest = Manifest(id="needs_newer", needs=("newer_part",))


def tomls(monkeypatch, app_has: int = 3, **by_id: dict) -> None:
    """Each module's module.toml content by id (none: no file), and the app's contracts version."""
    monkeypatch.setattr(loader, "module_defaults", lambda cls: by_id.get(cls.manifest.id, {}))
    monkeypatch.setattr(loader, "CONTRACTS_VERSION", app_has)


def test_the_contracts_have_one_version_number() -> None:
    assert isinstance(contracts.VERSION, int) and contracts.VERSION >= 1 and "VERSION" in contracts.__all__
    assert loader.CONTRACTS_VERSION == contracts.VERSION


def test_a_module_asking_for_more_is_refused_alone(monkeypatch, caplog) -> None:
    tomls(monkeypatch, newer_part={"contracts": 4}, older_part={"contracts": 2})
    message = "newer_part needs contracts 4, this app has 3: update the app"
    with pytest.raises(loader.NeedsNewerContracts) as refused:
        loader.check_contracts(Newer)
    assert str(refused.value) == message and isinstance(refused.value, loader.LoadError)
    for runs in (Older, Plain):  # asks for less, or says nothing (1)
        loader.check_contracts(runs)
    tomls(monkeypatch, plain_part={"contracts": 3})  # exactly the app's
    loader.check_contracts(Plain)

    tomls(monkeypatch, newer_part={"contracts": 4}, older_part={"contracts": 2})
    with caplog.at_level(logging.ERROR, logger="assistant.core.registry"):
        order = resolve_modules([Newer, Older, Plain, NeedsNewer],
                                ["newer_part", "older_part", "plain_part", "needs_newer"])  # fmt: skip
    assert [cls.manifest.id for cls in order] == ["older_part", "plain_part", "needs_newer"]
    assert message in caplog.text  # logged as an error, nothing raised
    # Not enabled but needed: it isn't pulled in either, and the one that needs it still starts.
    assert [cls.manifest.id for cls in resolve_modules([Newer, NeedsNewer], ["needs_newer"])] == ["needs_newer"]


def test_a_bad_value_is_a_startup_error_naming_the_module(monkeypatch) -> None:
    for bad in ("2", 0, -1, 1.5, True, [2]):
        tomls(monkeypatch, older_part={"contracts": bad})
        with pytest.raises(loader.LoadError, match="'older_part': contracts in its module.toml"):
            loader.apply_module_toml(Older)
        with pytest.raises(StartupError, match="'older_part': contracts"):
            resolve_modules([Plain, Older], ["plain_part"])  # like a bad `needs`: even when it isn't enabled


async def test_the_app_starts_without_the_refused_module_and_wont_turn_it_on(monkeypatch) -> None:
    tomls(monkeypatch, newer_part={"contracts": 4}, older_part={"contracts": 2})
    app = App([Newer, Older, Plain, NeedsNewer], make_config("newer_part", "older_part", "plain_part", "needs_newer"))
    await app.start()
    try:
        states = {info.id: info.state for info in app._lifecycle.modules()}
        assert states.pop("newer_part") is ModuleState.INACTIVE
        assert set(states.values()) == {ModuleState.ACTIVE} and len(states) == 3
        result = await app.router.send(ActivateModule(module_id="newer_part"))
        assert not result.is_ok and "newer_part needs contracts 4, this app has 3: update the app" in result.error
        assert "newer_part" not in app._lifecycle._active
    finally:
        await app.stop()


ADD_ON = '''
from assistant.contracts import Manifest, ModuleProtocol


class Probe(ModuleProtocol):
    manifest = Manifest(id={id!r}, description="An add-on outside the repo")

    async def init(self, ctx):
        pass
'''


@pytest.fixture
def outside(tmp_path, monkeypatch):
    """An outside module folder, added to the modules package for this test only."""
    package = importlib.import_module(loader.MODULES_PACKAGE)
    monkeypatch.setattr(package, "__path__", list(package.__path__))
    monkeypatch.setattr(sys, "path", list(sys.path))
    folder = tmp_path / "AddOns"
    folder.mkdir()
    loader.add_module_folders([folder])
    yield folder
    for name in [n for n in sys.modules if re.match(r"assistant\.modules\.vprobe_[0-9a-f]{8}", n)]:
        del sys.modules[name]


def plant(folder: Path, toml: str) -> str:
    """A fake add-on in `folder` with `toml` as its module.toml; returns its id."""
    module_id = f"vprobe_{uuid.uuid4().hex[:8]}"
    home = folder / module_id
    home.mkdir()
    (home / "__init__.py").write_text(ADD_ON.format(id=module_id), encoding="utf-8")
    (home / "module.toml").write_text(toml, encoding="utf-8")
    return module_id


async def test_add_module_refuses_an_add_on_written_for_newer_contracts(outside) -> None:
    has = contracts.VERSION
    newer, same, silent = plant(outside, f"contracts = {has + 1}\n"), plant(outside, f"contracts = {has}\n"), plant(outside, "")
    app = App([Plain], make_config("plain_part"))
    await app.start()
    try:
        for activate in (True, False):
            refused = await app.router.send(AddModule(package=f"assistant.modules.{newer}", activate=activate))
            assert not refused.is_ok
            assert f"{newer} needs contracts {has + 1}, this app has {has}: update the app" in refused.error
        for module_id in (same, silent):
            added = await app.router.send(AddModule(package=f"assistant.modules.{module_id}"))
            assert added.is_ok and added.value == module_id, added.error
        states = {info.id: info.state for info in app._lifecycle.modules()}
        assert newer not in states and states[same] is states[silent] is ModuleState.ACTIVE
        assert states["plain_part"] is ModuleState.ACTIVE  # nothing else was touched
    finally:
        await app.stop()


def test_moving_an_add_on_out_writes_the_contracts_line(tmp_path) -> None:
    spec = importlib.util.spec_from_file_location("move_add_on", REPO / "scripts" / "move_add_on.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    toml = tmp_path / "module.toml"
    toml.write_text('# its defaults\nneeds = []\nsuffix = "x"\n\n[agent]\nmodel = "m"\n', encoding="utf-8")
    assert script.stamp_contracts(tmp_path, 4)
    assert toml.read_text(encoding="utf-8").startswith("contracts = 4\n# its defaults\n")
    assert tomllib.loads(toml.read_text(encoding="utf-8")) == {
        "contracts": 4, "needs": [], "suffix": "x", "agent": {"model": "m"}}  # fmt: skip
    assert not script.stamp_contracts(tmp_path, 5)  # it has the line: left as it is
    assert tomllib.loads(toml.read_text(encoding="utf-8"))["contracts"] == 4
    bare = tmp_path / "bare"
    bare.mkdir()
    assert script.stamp_contracts(bare, 2) and (bare / "module.toml").read_text(encoding="utf-8") == "contracts = 2\n"
    # No module in the repo has the line: they change with the contracts in one commit.
    with_line = [p.parent.name for p in (REPO / "src" / "assistant" / "modules").glob("*/module.toml")
                 if "contracts" in tomllib.loads(p.read_text(encoding="utf-8"))]  # fmt: skip
    assert with_line == []
