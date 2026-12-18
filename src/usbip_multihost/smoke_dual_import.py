#!/usr/bin/env python3
"""Smoke: two simultaneous IMPORT + GET_DESCRIPTOR via mux. MIT."""
from __future__ import annotations

import argparse
import socket
import struct
import threading

from usbip_proto import (
    DIR_IN,
    OP_REP_DEVLIST,
    OP_REP_IMPORT,
    OP_REQ_DEVLIST,
    OP_REQ_IMPORT,
    SYSFS_BUS_ID_SIZE,
    SYSFS_PATH_MAX,
    USBIP_RET_SUBMIT,
    pack_cmd_submit,
    pack_op_common,
    read_urb_frame,
    recv_exact,
    unpack_op_common,
    unpack_ret_submit,
)


def _drain_devlist(sock: socket.socket, want_busid: str):
    hdr = recv_exact(sock, 8)
    _v, cmd, status = unpack_op_common(hdr)
    if cmd != OP_REP_DEVLIST or status != 0:
        raise RuntimeError(f"DEVLIST fail status={status}")
    ndev = struct.unpack("!I", recv_exact(sock, 4))[0]
    found = None
    for _ in range(ndev):
        fixed = recv_exact(sock, SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE + 24)
        busid = fixed[SYSFS_PATH_MAX : SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE].split(b"\0", 1)[0].decode()
        fields = struct.unpack("!IIIHHHBBBBBB", fixed[SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE :])
        busnum, devnum = fields[0], fields[1]
        idVendor, idProduct = fields[3], fields[4]
        bNumInterfaces = fields[11]
        for _i in range(bNumInterfaces):
            recv_exact(sock, 4)
        if busid == want_busid:
            found = (busnum, devnum, idVendor, idProduct)
    if not found:
        raise RuntimeError(f"busid {want_busid} missing")
    return found


def import_and_get_desc(host: str, port: int, busid: str, tag: str, results: dict) -> None:
    try:
        s = socket.create_connection((host, port), timeout=20)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.sendall(pack_op_common(OP_REQ_DEVLIST))
        busnum, devnum, idVendor, idProduct = _drain_devlist(s, busid)
        s.close()
        s = socket.create_connection((host, port), timeout=20)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.sendall(pack_op_common(OP_REQ_IMPORT) + busid.encode().ljust(SYSFS_BUS_ID_SIZE, b"\0"))
        ih = recv_exact(s, 8)
        _v, cmd, status = unpack_op_common(ih)
        if cmd != OP_REP_IMPORT or status != 0:
            raise RuntimeError(f"IMPORT status={status}")
        recv_exact(s, SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE + 24)
        devid = (busnum << 16) | devnum
        setup = bytes([0x80, 0x06, 0x00, 0x01, 0x00, 0x00, 0x12, 0x00])
        s.sendall(
            pack_cmd_submit(
                seqnum=1,
                devid=devid,
                direction=DIR_IN,
                ep=0,
                transfer_flags=0,
                transfer_buffer_length=18,
                start_frame=0,
                number_of_packets=0,
                interval=0,
                setup=setup,
            )
        )
        cmd, raw = read_urb_frame(s)
        if cmd != USBIP_RET_SUBMIT:
            raise RuntimeError("expected RET_SUBMIT")
        ret = unpack_ret_submit(raw)
        results[tag] = {
            "ok": ret["status"] == 0 and ret["actual_length"] > 0,
            "status": ret["status"],
            "len": ret["actual_length"],
            "vidpid": f"{idVendor:04x}:{idProduct:04x}",
            "data_hex": ret["data"][:18].hex(),
        }
        s.close()
    except Exception as exc:
        results[tag] = {"ok": False, "error": str(exc)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3245)
    ap.add_argument("--busid", default="2-2")
    args = ap.parse_args()
    results: dict = {}
    threads = [
        threading.Thread(target=import_and_get_desc, args=(args.host, args.port, args.busid, tag, results))
        for tag in ("A", "B")
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(results)
    ok = len(results) == 2 and all(v.get("ok") for v in results.values())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
