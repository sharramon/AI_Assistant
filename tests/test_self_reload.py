"""An agent can't cut its own session: `modules.reload` with `now` on the module that claimed
the caller's name is refused by the core's menu. Without `now` the reload goes on (it waits for
the task to end), and any other caller may use `now`."""

from assistant.contracts import ReloadModule, Result
from assistant.core.directory import CoreMenu


def _menu(sent: list) -> CoreMenu:
    async def send(command):
        sent.append(command)
        return Result.ok()

    owners = {"cv_agent": "cv", "helper": "task_agents"}
    return CoreMenu(send, permissions=None, owner_of=owners.get)


async def test_an_agent_cannot_reload_its_own_module_now():
    sent: list = []
    refused = await _menu(sent).reload("cv", now=True, caller="cv_agent")
    assert not refused.is_ok and "your own module" in refused.error and sent == []


async def test_its_own_module_without_now_and_another_module_with_now_go_through():
    sent: list = []
    menu = _menu(sent)
    assert (await menu.reload("cv", caller="cv_agent")).is_ok
    assert (await menu.reload("voice_in", now=True, caller="cv_agent")).is_ok
    assert (await menu.reload("cv", now=True, caller="temp_ui")).is_ok  # you, or anyone who isn't cv's agent
    assert all(isinstance(command, ReloadModule) for command in sent)
    assert [(c.module_id, c.now) for c in sent] == [("cv", False), ("voice_in", True), ("cv", True)]


async def test_with_no_owner_lookup_nothing_is_refused():
    sent: list = []

    async def send(command):
        sent.append(command)
        return Result.ok()

    assert (await CoreMenu(send, permissions=None).reload("cv", now=True, caller="cv_agent")).is_ok and len(sent) == 1
