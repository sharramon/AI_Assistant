"""The service protocol (voice_service.protocol): the frames on the wire, and what the parsers refuse.

The voice contracts (assistant.contracts.voice) are held by the recorded surface, tests/test_contract_surface.py.
"""

import json

import pytest

from voice_service.protocol import (
    Error,
    ErrorCode,
    Final,
    Partial,
    ProtocolError,
    Start,
    Started,
    Stop,
    dump,
    parse_client_message,
    parse_service_message,
)


@pytest.mark.parametrize(
    ("message", "wire"),
    [
        (Start(), {"type": "start", "partials": True}),
        (Start(partials=False), {"type": "start", "partials": False}),
        (Stop(), {"type": "stop"}),
    ],
)
def test_client_messages_round_trip(message, wire):
    assert json.loads(dump(message)) == wire
    assert parse_client_message(dump(message)) == message


@pytest.mark.parametrize(
    ("message", "wire"),
    [
        (Started(), {"type": "started", "partials": True, "clean_pieces": False}),
        (Started(partials=False), {"type": "started", "partials": False, "clean_pieces": False}),
        (Partial(text="hel"), {"type": "partial", "text": "hel"}),
        (
            Final(text="hello", latency_ms=120),
            {"type": "final", "text": "hello", "latency_ms": 120, "complete": True, "ended_by": "stop", "parts": []},
        ),
        (
            Final(text="", latency_ms=5, complete=False, ended_by="silence"),
            {"type": "final", "text": "", "latency_ms": 5, "complete": False, "ended_by": "silence", "parts": []},
        ),
        (
            Error(reason=ErrorCode.BUSY, detail="another app"),
            {"type": "error", "reason": "busy", "detail": "another app"},
        ),
    ],
)
def test_service_messages_round_trip(message, wire):
    assert json.loads(dump(message)) == wire
    assert parse_service_message(dump(message)) == message


def test_parse_accepts_bytes_and_minimal_fields():
    assert parse_service_message(b'{"type": "error", "reason": "mic_lost"}') == Error(reason=ErrorCode.MIC_LOST)
    # An older service's frames without the flag: live text, as before.
    assert parse_service_message('{"type": "started"}').partials is True
    assert parse_client_message('{"type": "start"}').partials is True


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "[1, 2]",
        '{"type": "shout"}',
        '{"text": "no type"}',
        '{"type": "partial"}',
        '{"type": "final", "text": "x"}',
        '{"type": "final", "text": "x", "latency_ms": 1, "ended_by": "timeout"}',
        '{"type": "error", "reason": "unknown_code"}',
    ],
)
def test_service_parser_rejects_bad_frames(raw):
    with pytest.raises(ProtocolError):
        parse_service_message(raw)


def test_parsers_refuse_the_other_direction():
    with pytest.raises(ProtocolError):
        parse_client_message(dump(Started()))
    with pytest.raises(ProtocolError):
        parse_service_message(dump(Start()))
