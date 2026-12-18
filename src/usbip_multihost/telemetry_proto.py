"""Length-prefixed JSON framing for mux telemetry. MIT license."""
from __future__ import annotations

import json
import struct
from typing import Any, Dict, Optional, Tuple


MAX_FRAME = 4 * 1024 * 1024  # 4 MiB


def pack_frame(obj: Dict[str, Any]) -> bytes:
    body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_FRAME:
        raise ValueError(f"frame too large: {len(body)}")
    return struct.pack("!I", len(body)) + body


def try_unpack(buf: bytearray) -> Tuple[Optional[Dict[str, Any]], bytearray]:
    if len(buf) < 4:
        return None, buf
    (n,) = struct.unpack("!I", buf[:4])
    if n > MAX_FRAME:
        raise ValueError(f"frame length {n} exceeds max")
    if len(buf) < 4 + n:
        return None, buf
    body = bytes(buf[4 : 4 + n])
    rest = bytearray(buf[4 + n :])
    obj = json.loads(body.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("frame root must be object")
    return obj, rest


def recv_exact(sock, n: int) -> bytes:
    chunks = []
    got = 0
    while got < n:
        chunk = sock.recv(n - got)
        if not chunk:
            raise ConnectionError("socket closed")
        chunks.append(chunk)
        got += len(chunk)
    return b"".join(chunks)


def recv_frame(sock) -> Dict[str, Any]:
    hdr = recv_exact(sock, 4)
    (n,) = struct.unpack("!I", hdr)
    if n > MAX_FRAME:
        raise ValueError(f"frame length {n} exceeds max")
    body = recv_exact(sock, n)
    obj = json.loads(body.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("frame root must be object")
    return obj


def send_frame(sock, obj: Dict[str, Any]) -> None:
    sock.sendall(pack_frame(obj))
