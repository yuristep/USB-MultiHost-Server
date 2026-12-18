"""Unit tests for length-prefixed JSON telemetry framing."""
from __future__ import annotations

import telemetry_proto as T


def test_pack_unpack_buffer():
    obj = {"type": "ping", "n": 1}
    raw = T.pack_frame(obj)
    buf = bytearray(raw)
    got, rest = T.try_unpack(buf)
    assert got == obj
    assert rest == bytearray()


def test_partial_frame():
    obj = {"type": "hello", "token": "x"}
    raw = T.pack_frame(obj)
    buf = bytearray(raw[:5])
    got, rest = T.try_unpack(buf)
    assert got is None
    assert rest == buf
