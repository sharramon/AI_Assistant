"""Chunk 11 (principle 17): manifests declare everything a module uses.

`Manifest.uses` for call-time lookups with no start order, and `ScopedContext` logging an
undeclared subscription or lookup once.
"""

from __future__ import annotations

import logging

import pytest

from assistant.contracts import (
    IAgentNames,
    IModuleDoor,
    InputReceived,
    ITaskAgent,
    Manifest,
    ResponseReady,
)
from assistant.core.bus import EventBus
from assistant.core.container import Container
from assistant.core.context import ScopedContext
from assistant.core.registry import StartupError, resolve_modules
from assistant.core.router import CommandRouter


def make_ctx(manifest: Manifest, name: str = "honest") -> ScopedContext:
    return ScopedContext(manifest, CommandRouter(), EventBus(), Container(), {}, logging.getLogger(name))


async def nothing(_event) -> None:
    return None


async def test_declared_use_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    ctx = make_ctx(Manifest(id="good", listens=(InputReceived,), uses=(IModuleDoor,), optional=(ITaskAgent,)))
    with caplog.at_level(logging.WARNING):
        ctx.subscribe(InputReceived, nothing)
        assert ctx.get_one(IModuleDoor) is None
        assert ctx.get_all(ITaskAgent) == []
    assert not caplog.records
    ctx.close()


async def test_undeclared_use_is_logged_once_and_still_works(caplog: pytest.LogCaptureFixture) -> None:
    ctx = make_ctx(Manifest(id="sloppy"))
    with caplog.at_level(logging.WARNING):
        ctx.subscribe(ResponseReady, nothing)
        ctx.subscribe(ResponseReady, nothing)
        assert ctx.get_one(IAgentNames) is None
        assert ctx.get_all(IAgentNames) == []
    messages = [r.getMessage() for r in caplog.records]
    assert messages == [
        "sloppy uses ResponseReady without declaring it in its manifest (listens)",
        "sloppy uses IAgentNames without declaring it in its manifest (requires / optional / uses)",
    ]
    assert len(ctx._subscriptions) == 2  # not refused
    ctx.close()


def test_uses_must_be_contracts_and_add_no_start_order() -> None:
    class NotAContract:
        pass

    class Bad:
        manifest = Manifest(id="bad", uses=(NotAContract,))  # type: ignore[arg-type]
        menu = None

    with pytest.raises(StartupError, match="not a contract"):
        resolve_modules([Bad], ["bad"])

    class Provider:
        manifest = Manifest(id="provider", provides=(IModuleDoor,), optional=(ITaskAgent,))
        menu = None

    class User:
        manifest = Manifest(id="user", provides=(ITaskAgent,), uses=(IModuleDoor,))
        menu = None

    # With `optional` both ways this would be circular; `uses` adds no edge.
    order = resolve_modules([Provider, User], ["provider", "user"])
    assert [cls.manifest.id for cls in order] == ["user", "provider"]
