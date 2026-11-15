"""The store port (`ctx.store`): a module's small state kept across an app restart, one JSON file
per module in `[core] state_dir`, written whole (`write_atomic`); without a folder, in memory only."""

from __future__ import annotations

import json
import logging
import tomllib
from pathlib import Path

import pytest

from assistant.contracts import Manifest, ModuleProtocol, ModuleStore
from assistant.core import App
from assistant.core.store import VERSION, StateStore, StorePort
from assistant.infra import write_atomic
from assistant.testkit import Calculator, StubContext, make_config

REPO = Path(__file__).resolve().parents[1]


def test_write_atomic_writes_the_file_whole_and_leaves_nothing_behind(tmp_path) -> None:
    path = tmp_path / "new" / "folder" / "notes.txt"
    write_atomic(path, "first\n")  # makes the folder
    assert path.read_text(encoding="utf-8") == "first\n"
    write_atomic(str(path), "second: é\n")  # replaces it; a str path works too
    assert path.read_text(encoding="utf-8") == "second: é\n"
    assert [p.name for p in path.parent.iterdir()] == ["notes.txt"]  # no .tmp left


def test_write_atomic_keeps_the_old_file_when_the_write_fails(tmp_path) -> None:
    path = tmp_path / "notes.txt"
    write_atomic(path, "kept")
    (tmp_path / "notes.txt.tmp").mkdir()  # the temp file can't be written
    with pytest.raises(OSError):
        write_atomic(path, "lost")
    assert path.read_text(encoding="utf-8") == "kept"


def test_save_load_and_clear(tmp_path) -> None:
    store = StateStore(tmp_path / "state", now=lambda: "2026-11-14T10:00:00+00:00")
    assert store.load("hub") is None  # nothing saved yet, and no folder made
    assert not (tmp_path / "state").exists()
    store.save("hub", {"focus": "cv", "tasks": [{"id": "a1", "held": True}]})
    file = tmp_path / "state" / "hub.json"
    assert json.loads(file.read_text(encoding="utf-8")) == {
        "version": VERSION, "module": "hub", "saved": "2026-11-14T10:00:00+00:00",
        "state": {"focus": "cv", "tasks": [{"id": "a1", "held": True}]}}  # fmt: skip
    assert StateStore(tmp_path / "state").load("hub") == {"focus": "cv", "tasks": [{"id": "a1", "held": True}]}
    store.save("hub", {"focus": "main"})  # replaced whole
    assert store.load("hub") == {"focus": "main"}
    assert [p.name for p in file.parent.iterdir()] == ["hub.json"]
    store.clear("hub")
    assert store.load("hub") is None and not file.exists()
    store.clear("hub")  # nothing there: no error


def test_without_a_folder_the_state_stays_in_memory_and_nothing_is_written(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    store = StateStore.from_config("")
    assert store.folder is None and store.path("hub") is None and StateStore.from_config(None).folder is None
    state = {"waiting": [{"text": "hi"}]}
    store.save("hub", state)
    state["waiting"].append({"text": "added after the save"})
    assert store.load("hub") == {"waiting": [{"text": "hi"}]}  # a copy, as a file would give
    store.clear("hub")
    assert store.load("hub") is None and not list(tmp_path.iterdir())


def test_the_state_folder_comes_from_the_config(tmp_path) -> None:
    assert StateStore.from_config(str(tmp_path / "s")).folder == tmp_path / "s"
    relative = StateStore.from_config("data/state").folder
    assert relative.is_absolute() and relative == REPO / "data" / "state"  # relative to the repo
    default = tomllib.loads((REPO / "config" / "default.toml").read_text(encoding="utf-8"))
    assert default["core"]["state_dir"] == "data/state"


@pytest.mark.parametrize("content", [
    "{ not json",
    json.dumps(["a", "list"]),
    json.dumps({"version": 1, "module": "hub", "state": "not a dict"}),
    json.dumps({"version": VERSION + 1, "module": "hub", "state": {"focus": "cv"}}),  # a newer app wrote it
    json.dumps({"module": "hub", "state": {}}),  # no version
    json.dumps({"version": 1, "module": "other", "state": {}}),  # another module's file
])  # fmt: skip
def test_a_bad_or_newer_file_is_logged_moved_aside_and_read_as_nothing(tmp_path, caplog, content) -> None:
    file = tmp_path / "hub.json"
    file.write_text(content, encoding="utf-8")
    (tmp_path / "hub.json.bad").write_text("an older bad one", encoding="utf-8")  # replaced
    store = StateStore(tmp_path)
    with caplog.at_level(logging.ERROR, logger="assistant.core.store"):
        assert store.load("hub") is None
    assert "Can't read hub's saved state" in caplog.text
    assert not file.exists() and (tmp_path / "hub.json.bad").read_text(encoding="utf-8") == content
    store.save("hub", {"focus": "cv"})  # the next save starts clean
    assert store.load("hub") == {"focus": "cv"}


def test_an_older_version_is_still_read(tmp_path) -> None:
    (tmp_path / "hub.json").write_text(json.dumps({"version": 0, "module": "hub", "state": {"a": 1}}), encoding="utf-8")
    assert StateStore(tmp_path).load("hub") == {"a": 1}


def test_only_plain_json_is_saved_and_a_failed_write_is_logged_not_raised(tmp_path, caplog) -> None:
    store = StateStore(tmp_path / "state")
    for bad in ({"when": object()}, {"n": float("nan")}, ["a", "list"], "text"):
        with pytest.raises(ValueError):
            store.save("hub", bad)
    assert not (tmp_path / "state").exists()

    blocker = tmp_path / "file"
    blocker.write_text("not a folder", encoding="utf-8")
    blocked = StateStore(blocker / "state")
    with caplog.at_level(logging.ERROR, logger="assistant.core.store"):
        blocked.save("hub", {"focus": "cv"})  # the write fails: logged, never raised
    assert "Couldn't save hub's state" in caplog.text
    assert blocked.load("hub") is None


def test_a_port_reaches_only_its_own_modules_state(tmp_path) -> None:
    store = StateStore(tmp_path)
    hub, talker = StorePort("hub", store), StorePort("talker", store)
    assert isinstance(hub, ModuleStore) and hub.load() is None
    hub.save({"focus": "cv"})
    talker.save({"tabs": 2})
    assert hub.load() == {"focus": "cv"} and talker.load() == {"tabs": 2}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["hub.json", "talker.json"]
    hub.clear()
    assert hub.load() is None and talker.load() == {"tabs": 2}

    alone = StorePort("hub")  # no store (a bare context): in memory, its own
    alone.save({"n": 1})
    assert alone.load() == {"n": 1} and StorePort("hub").load() is None
    assert StubContext().store.load() is None  # the test kit's context has one too


class Keeper(ModuleProtocol):
    manifest = Manifest(id="keeper", description="Keeps a count across a restart")

    async def init(self, ctx) -> None:
        self.ctx = ctx
        self.count = (ctx.store.load() or {}).get("count", 0)

    def add(self) -> None:
        self.count += 1
        self.ctx.store.save({"count": self.count})


def _keeper(app: App) -> Keeper:
    return app._lifecycle._active["keeper"][0]


async def test_a_modules_state_survives_an_app_restart(tmp_path) -> None:
    folder = tmp_path / "state"
    app = App([Keeper, Calculator], make_config("keeper", "calculator", state_dir=str(folder)))
    await app.start()
    assert isinstance(_keeper(app).ctx.store, ModuleStore) and _keeper(app).count == 0
    _keeper(app).add()
    _keeper(app).add()
    await app.stop()
    assert [p.name for p in folder.iterdir()] == ["keeper.json"]  # one file, named by the core
    assert json.loads((folder / "keeper.json").read_text(encoding="utf-8"))["module"] == "keeper"

    again = App([Keeper, Calculator], make_config("keeper", "calculator", state_dir=str(folder)))
    await again.start()
    assert _keeper(again).count == 2
    await again.stop()


async def test_an_app_without_a_state_folder_keeps_it_for_the_run_only(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    app = App([Keeper], make_config("keeper"))
    assert app.state.folder is None
    await app.start()
    _keeper(app).add()
    await app.stop()
    assert not list(tmp_path.iterdir())  # nothing written

    again = App([Keeper], make_config("keeper"))
    await again.start()
    assert _keeper(again).count == 0  # another app, another memory
    await again.stop()
