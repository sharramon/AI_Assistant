"""UsageMeter: one session's token counting. How a turn's extra tokens are shared among its
sub-agents is in tests/test_usage.py."""

from assistant.infra.usage_meter import UsageMeter


def _call(call_id, inp, out, cache_read=0):
    usage = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cache_read}
    return {"type": "assistant", "message": {"id": call_id, "usage": usage}}


def test_meter_counts_calls_once_and_takes_output_from_the_result():
    meter = UsageMeter()
    meter.line(_call("a", 100, 5, cache_read=900))
    meter.line(_call("a", 100, 8, cache_read=900))  # the same call, streamed again
    assert meter.context_tokens == 1000
    meter.line({"type": "result", "usage": {"output_tokens": 50}})
    assert meter.used == {"input": 100, "cache_write": 0, "cache_read": 900, "output": 50}
    meter.line({"type": "assistant", "parent_tool_use_id": "x", "message": {"id": "s", "usage": {"input_tokens": 7}}})
    assert meter.used["input"] == 100  # a sub-agent's line never counts as the session's own
    meter.restarted()
    assert meter.context_tokens == 0 and meter.used["input"] == 100
