"""The Talker's prompt, for the coordinator's tab and for a helper's: every placeholder is filled."""

from __future__ import annotations

from assistant.modules.talker.prompt import talker_prompt


def test_every_placeholder_is_filled() -> None:
    for partner in ("main_assistant", "job_search_agent"):  # the two heads: the coordinator's, a helper's
        text = talker_prompt(partner, "main_assistant", "finds jobs", door=True)
        assert "{" not in text.replace("{folder", ""), partner
