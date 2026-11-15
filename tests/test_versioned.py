"""Saved files carry a version (docs/next-steps/contract-versions.md): the `versioned` part
(`assistant.infra`) for JSON files, and the grants file's own `version` key (TOML). The state
store's use of `versioned` is in tests/test_store.py."""

from __future__ import annotations

import json
import logging
import tomllib

import pytest

from assistant.core.permissions import store as grant_store
from assistant.core.permissions.store import Grant, GrantStore
from assistant.infra import versioned


def test_a_round_trip_keeps_the_data_and_writes_the_version_first(tmp_path) -> None:
    path = tmp_path / "new" / "seen.json"
    assert versioned.load(path, 1) is None  # no file: nothing, and no folder made
    assert not path.parent.exists()
    versioned.save(path, 2, {"seen": ["a", "é"], "count": 2})
    assert path.read_text(encoding="utf-8") == '{\n  "version": 2,\n  "seen": [\n    "a",\n    "é"\n  ],\n  "count": 2\n}\n'
    assert versioned.load(path, 2) == {"version": 2, "seen": ["a", "é"], "count": 2}
    versioned.save(str(path), 2, {"version": 9, "count": 3})  # the version is the caller's, never the data's
    assert versioned.load(str(path), 2) == {"version": 2, "count": 3}
    assert [p.name for p in path.parent.iterdir()] == ["seen.json"]  # written whole: no .tmp left
    assert versioned.loads(versioned.dumps(1, {"a": 1}), 1) == {"version": 1, "a": 1}  # the same on text


def test_an_older_file_is_migrated_step_by_step(tmp_path) -> None:
    path = tmp_path / "seen.json"
    path.write_text(json.dumps({"version": 1, "seen": "a,b"}), encoding="utf-8")
    steps = []

    def split(old: dict) -> dict:  # 1 -> 2: the text becomes a list
        steps.append(1)
        return {**old, "seen": old["seen"].split(",")}

    def count(old: dict) -> dict:  # 2 -> 3: a count beside it
        steps.append(2)
        return {**old, "count": len(old["seen"])}

    migrate = {1: split, 2: count}
    assert versioned.load(path, 3, migrate) == {"version": 3, "seen": ["a", "b"], "count": 2}
    assert steps == [1, 2]
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1  # reading never rewrites the file
    path.write_text(json.dumps({"version": 2, "seen": ["x"]}), encoding="utf-8")
    assert versioned.load(path, 3, migrate) == {"version": 3, "seen": ["x"], "count": 1}  # only the steps left
    assert versioned.load(path, 4, migrate)["version"] == 4  # a version with no entry kept its shape
    assert versioned.load(path, 2, migrate) == {"version": 2, "seen": ["x"]}  # already there: untouched


def test_a_newer_or_bad_file_raises_an_error_the_caller_can_handle(tmp_path) -> None:
    path = tmp_path / "seen.json"
    path.write_text(json.dumps({"version": 3, "seen": []}), encoding="utf-8")
    with pytest.raises(versioned.NewerVersion, match="its version is 3, this app reads up to 2") as raised:
        versioned.load(path, 2)
    assert (raised.value.found, raised.value.version) == (3, 2) and isinstance(raised.value, ValueError)
    for bad in ("{ not json", json.dumps(["a"]), json.dumps({"seen": []}), json.dumps({"version": "1"}),
                json.dumps({"version": True})):  # fmt: skip
        path.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError) as raised:
            versioned.load(path, 2)
        assert not isinstance(raised.value, versioned.NewerVersion)
    with pytest.raises((TypeError, ValueError)):
        versioned.save(tmp_path / "other.json", 1, {"when": object()})
    assert not (tmp_path / "other.json").exists()  # refused before anything is written


def test_the_grants_file_carries_its_version(tmp_path, caplog) -> None:
    path = tmp_path / "permissions.toml"
    grant = Grant("jobs", "jobs_agent", "abc", ("write:x",), granted=("write:x",), date="2026-11-14")
    GrantStore(path).put(grant)
    saved = tomllib.loads(path.read_text(encoding="utf-8"))
    assert saved["version"] == grant_store.VERSION == 1 and set(saved) == {"version", "jobs"}
    assert GrantStore(path).all() == [grant]  # the key is no module

    # A file from before the key reads as version 1, and gets the key at its next save.
    old = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("version"))
    path.write_text(old + "\n", encoding="utf-8")
    assert "version" not in tomllib.loads(old)
    store = GrantStore(path)
    assert store.all() == [grant]
    store.put(Grant("cv", "cv_agent", "def", ()))
    assert tomllib.loads(path.read_text(encoding="utf-8"))["version"] == 1 and len(GrantStore(path).all()) == 2

    # A newer file isn't loaded: logged as an error, like an unreadable one.
    for newer in ("2", '"1"'):
        path.write_text(old.replace("\n[", f"\nversion = {newer}\n\n[", 1) + "\n", encoding="utf-8")
        caplog.clear()
        with caplog.at_level(logging.ERROR, logger="assistant.core.permissions.store"):
            assert GrantStore(path).all() == []
        assert "Can't read the grants" in caplog.text and "this app reads up to 1" in caplog.text
