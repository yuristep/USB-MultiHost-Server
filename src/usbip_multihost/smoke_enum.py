#!/usr/bin/env python3
"""Single-client enum + interrupt through mux. MIT."""
from __future__ import annotations

import argparse
import socket
import sys

from smoke_dual_import import _drain_devlist
from usbip_proto import (
    DIR_IN,
    DIR_OUT,
    OP_REQ_DEVLIST,
    OP_REQ_IMPORT,
    pack_cmd_submit,
    pack_op_common,
    read_urb_frame,
    recv_exact,
    unpack_op_common,
    unpack_ret_submit,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3240)
    ap.add_argument("--busid", default="2-1")
    args = ap.parse_args()

    s = socket.create_connection((args.host, args.port), timeout=20)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    s.sendall(pack_op_common(OP_REQ_DEVLIST))
    busnum, devnum, _vid, _pid = _drain_devlist(s, args.busid)
    s.close()

    s = socket.create_connection((args.host, args.port), timeout=20)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    s.sendall(pack_op_common(OP_REQ_IMPORT) + args.busid.encode().ljust(32, b"\0"))
    print("import", unpack_op_common(recv_exact(s, 8)))
    recv_exact(s, 256 + 32 + 24)
    devid = (busnum << 16) | devnum
    seq = 1

    def submit(direction: int, ep: int, tlen: int, setup: bytes, data: bytes = b"", tag: str = ""):
        nonlocal seq
        seq += 1
        s.sendall(pack_cmd_submit(seq, devid, direction, ep, 0, tlen, 0, 0, 0, setup, data))
        cmd, raw = read_urb_frame(s)
        ret = unpack_ret_submit(raw)
        print(
            f"{tag} seq={seq} status={ret['status']} len={ret['actual_length']} "
            f"data={ret['data'][:20].hex()}"
        )
        if ret["status"] != 0 and not tag.startswith("intIN"):
            raise RuntimeError(f"{tag} failed status={ret['status']}")
        return ret

    submit(DIR_IN, 0, 18, bytes([0x80, 0x06, 0x00, 0x01, 0x00, 0x00, 0x12, 0x00]), tag="devdesc")
    submit(DIR_IN, 0, 9, bytes([0x80, 0x06, 0x00, 0x02, 0x00, 0x00, 0x09, 0x00]), tag="cfg9")
    submit(DIR_IN, 0, 41, bytes([0x80, 0x06, 0x00, 0x02, 0x00, 0x00, 0x29, 0x00]), tag="cfg41")
    submit(DIR_OUT, 0, 0, bytes([0x00, 0x09, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00]), tag="setcfg")
    submit(DIR_OUT, 0, 0, bytes([0x21, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]), tag="setidle")
    for i in range(5):
        try:
            submit(DIR_IN, 1, 64, b"\0" * 8, tag=f"intIN{i}")
        except Exception as exc:
            print(f"intIN{i} transport FAIL {exc}")
            raise
    print("enum+interrupt transport OK")
    s.close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("FAIL", exc, file=sys.stderr)
        raise SystemExit(1)
