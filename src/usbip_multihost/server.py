"""Multi-client USB/IP server that fans out to UpstreamDevice. MIT license."""
from __future__ import annotations

import logging
import socket
import struct
import threading
import time
from typing import Dict, List, Optional, Tuple

from upstream import UpstreamDevice
from usbip_proto import (
    DIR_IN,
    DIR_OUT,
    OP_REQ_DEVLIST,
    OP_REQ_IMPORT,
    OP_REP_IMPORT,
    SYSFS_BUS_ID_SIZE,
    USBIP_CMD_SUBMIT,
    USBIP_CMD_UNLINK,
    USBIP_RET_SUBMIT,
    USBIP_RET_UNLINK,
    UsbDevice,
    pack_op_common,
    pack_op_rep_devlist,
    pack_op_rep_import,
    pack_ret_submit,
    pack_ret_unlink,
    read_urb_frame,
    recv_exact,
    unpack_cmd_submit,
    unpack_cmd_unlink,
    unpack_op_common,
)

log = logging.getLogger("usbip_mux.server")


class MuxServer:
    def __init__(
        self,
        listen_host: str,
        listen_port: int,
        upstreams: Dict[str, UpstreamDevice],
        virtual_busids: Optional[Dict[str, str]] = None,
        max_clients_per_device: int = 4,
    ):
        """
        upstreams: physical_busid -> UpstreamDevice (already connected)
        virtual_busids: optional map physical -> advertised busid (default same)
        """
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.upstreams = upstreams
        self.virtual_busids = virtual_busids or {k: k for k in upstreams}
        self.max_clients_per_device = max_clients_per_device
        self._sock: Optional[socket.socket] = None
        self._clients_lock = threading.Lock()
        # physical_busid -> list of ClientSession
        self._sessions: Dict[str, List["ClientSession"]] = {k: [] for k in upstreams}

    def advertised_devices(self) -> List[UsbDevice]:
        out: List[UsbDevice] = []
        for phys, up in self.upstreams.items():
            assert up.device
            d = up.device
            vbus = self.virtual_busids.get(phys, phys)
            # clone with virtual busid; keep same devid fields
            out.append(
                UsbDevice(
                    path=d.path,
                    busid=vbus,
                    busnum=d.busnum,
                    devnum=d.devnum,
                    speed=d.speed,
                    idVendor=d.idVendor,
                    idProduct=d.idProduct,
                    bcdDevice=d.bcdDevice,
                    bDeviceClass=d.bDeviceClass,
                    bDeviceSubClass=d.bDeviceSubClass,
                    bDeviceProtocol=d.bDeviceProtocol,
                    bConfigurationValue=d.bConfigurationValue,
                    bNumConfigurations=d.bNumConfigurations,
                    bNumInterfaces=d.bNumInterfaces,
                    interfaces=list(d.interfaces),
                )
            )
        return out

    def resolve_physical(self, busid: str) -> Optional[str]:
        for phys, virt in self.virtual_busids.items():
            if busid == virt or busid == phys:
                return phys
        return None

    def bind(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.listen_host, self.listen_port))
        self._sock.listen(16)

    def serve_forever(self, already_bound: bool = False) -> None:
        if not already_bound or self._sock is None:
            self.bind()
        log.info("mux listening on %s:%s devices=%s", self.listen_host, self.listen_port, list(self.upstreams))
        while True:
            conn, addr = self._sock.accept()
            threading.Thread(
                target=self._handle_client,
                args=(conn, addr),
                name=f"cli-{addr[0]}-{addr[1]}",
                daemon=True,
            ).start()

    def _handle_client(self, conn: socket.socket, addr) -> None:
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        log.info("client connected %s", addr)
        session: Optional[ClientSession] = None
        try:
            while True:
                hdr = recv_exact(conn, 8)
                ver, cmd, status = unpack_op_common(hdr)
                if cmd == OP_REQ_DEVLIST:
                    conn.sendall(pack_op_rep_devlist(self.advertised_devices()))
                    continue
                if cmd == OP_REQ_IMPORT:
                    busid_raw = recv_exact(conn, SYSFS_BUS_ID_SIZE)
                    busid = busid_raw.split(b"\0", 1)[0].decode("ascii", "replace")
                    phys = self.resolve_physical(busid)
                    if not phys or phys not in self.upstreams:
                        conn.sendall(pack_op_common(OP_REP_IMPORT, 1))  # ST_NA
                        continue
                    up = self.upstreams[phys]
                    alive = bool(getattr(up, "alive", True))
                    if not up.device or not alive:
                        try:
                            log.warning("upstream %s dead — reconnecting", phys)
                            up.close()
                            up.connect()
                        except Exception:
                            log.exception("upstream reconnect failed for %s", phys)
                            conn.sendall(pack_op_common(OP_REP_IMPORT, 3))  # ST_DEV_ERR
                            continue
                    assert up.device
                    adv = next(
                        d
                        for d in self.advertised_devices()
                        if d.busid == self.virtual_busids.get(phys, phys)
                    )
                    with self._clients_lock:
                        if len(self._sessions[phys]) >= self.max_clients_per_device:
                            conn.sendall(pack_op_common(OP_REP_IMPORT, 2))  # ST_DEV_BUSY
                            log.warning("reject IMPORT %s from %s (max clients)", busid, addr)
                            continue
                        conn.sendall(pack_op_rep_import(adv, 0))
                        session = ClientSession(self, conn, addr, phys, up)
                        self._sessions[phys].append(session)
                        n_clients = len(self._sessions[phys])
                    log.info(
                        "IMPORT ok %s->%s from %s clients=%d",
                        busid,
                        phys,
                        addr,
                        n_clients,
                    )
                    session.urb_loop()
                    return
                log.warning("unknown op 0x%x from %s", cmd, addr)
                return
        except Exception as exc:
            log.info("client %s ended: %s", addr, exc)
        finally:
            if session:
                with self._clients_lock:
                    if session in self._sessions.get(session.phys_busid, []):
                        self._sessions[session.phys_busid].remove(session)
            try:
                conn.close()
            except OSError:
                pass


class ClientSession:
    def __init__(self, server: MuxServer, conn: socket.socket, addr, phys_busid: str, upstream: UpstreamDevice):
        self.server = server
        self.conn = conn
        self.addr = addr
        self.phys_busid = phys_busid
        self.upstream = upstream
        self._map_lock = threading.Lock()
        # client_seq -> upstream_seq (for unlink)
        self._client_to_up: Dict[int, int] = {}
        self._up_to_client: Dict[int, int] = {}
        self._send_lock = threading.Lock()

    def urb_loop(self) -> None:
        while True:
            cmd, raw = read_urb_frame(self.conn)
            if cmd == USBIP_CMD_SUBMIT:
                self._on_submit(raw)
            elif cmd == USBIP_CMD_UNLINK:
                self._on_unlink(raw)
            else:
                log.warning("unexpected client cmd 0x%x", cmd)

    def _on_submit(self, raw: bytes) -> None:
        req = unpack_cmd_submit(raw)
        client_seq = req["seqnum"]
        # Control EP0: serialize end-to-end (issue + wait RET). Interleaved EP0 from
        # two license clients corrupts HID feature/report exchanges and can miss
        # short application search windows (~2–3s). Interrupt/bulk stay async so
        # pending IN does not stall enumeration.
        control = req["ep"] == 0
        done = threading.Event() if control else None

        def on_complete(ret: dict) -> None:
            with self._map_lock:
                self._up_to_client.pop(ret.get("seqnum"), None)
                self._client_to_up.pop(client_seq, None)
            out = pack_ret_submit(
                client_seq,
                req["devid"],
                req["direction"],
                req["ep"],
                ret.get("status", -108),
                ret.get("actual_length", 0),
                ret.get("start_frame", 0),
                ret.get("number_of_packets", 0),
                ret.get("error_count", 0),
                ret.get("data", b"") if req["direction"] == DIR_IN else b"",
                iso=ret.get("iso", b""),
            )
            try:
                with self._send_lock:
                    self.conn.sendall(out)
            except OSError:
                pass
            log.debug(
                "RET %s cli_seq=%s ep=%s dir=%s status=%s len=%s",
                self.addr,
                client_seq,
                req["ep"],
                req["direction"],
                ret.get("status"),
                ret.get("actual_length"),
            )
            if done is not None:
                done.set()

        def do_submit() -> int:
            # Hot path: avoid INFO I/O per URB (mux_run.log was multi-MB/hour).
            log.debug(
                "SUBMIT %s cli_seq=%s ep=%s dir=%s tlen=%s setup=%s npack=%s",
                self.addr,
                client_seq,
                req["ep"],
                req["direction"],
                req["transfer_buffer_length"],
                req["setup"].hex(),
                req["number_of_packets"],
            )
            up_seq = self.upstream.submit(
                direction=req["direction"],
                ep=req["ep"],
                transfer_flags=req["transfer_flags"],
                transfer_buffer_length=req["transfer_buffer_length"],
                start_frame=req["start_frame"],
                number_of_packets=req["number_of_packets"],
                interval=req["interval"],
                setup=req["setup"],
                data=req["data"],
                on_complete=on_complete,
                iso=req.get("iso", b""),
            )
            with self._map_lock:
                self._client_to_up[client_seq] = up_seq
                self._up_to_client[up_seq] = client_seq
            return up_seq

        if control:
            assert done is not None
            t0 = time.perf_counter()
            with self.upstream._control_lock:
                do_submit()
                # Wait for RET while holding lock so the peer cannot interleave EP0.
                if not done.wait(timeout=2.0):
                    log.warning(
                        "EP0 timeout 2s %s cli_seq=%s setup=%s — releasing lock",
                        self.addr,
                        client_seq,
                        req["setup"].hex(),
                    )
                else:
                    rtt_ms = (time.perf_counter() - t0) * 1000.0
                    # Surface slow license EP0 without logging every URB at INFO.
                    if rtt_ms >= 25.0:
                        log.info(
                            "EP0 slow rtt=%.1fms %s cli_seq=%s setup=%s",
                            rtt_ms,
                            self.addr,
                            client_seq,
                            req["setup"].hex(),
                        )
                    else:
                        log.debug(
                            "EP0 rtt=%.1fms %s cli_seq=%s",
                            rtt_ms,
                            self.addr,
                            client_seq,
                        )
        else:
            do_submit()

    def _on_unlink(self, raw: bytes) -> None:
        req = unpack_cmd_unlink(raw)
        client_seq = req["seqnum"]
        unlink_client = req["unlink_seqnum"]
        with self._map_lock:
            up_unlink = self._client_to_up.get(unlink_client)

        def on_complete(ret: dict) -> None:
            out = pack_ret_unlink(client_seq, ret.get("status", 0))
            try:
                with self._send_lock:
                    self.conn.sendall(out)
            except OSError:
                pass

        if up_unlink is None:
            # already completed
            on_complete({"status": -104})
            return
        with self.upstream._control_lock:
            self.upstream.unlink(up_unlink, on_complete)
