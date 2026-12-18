"""Upstream USB/IP client (single attach to usbipd). MIT license."""
from __future__ import annotations

import logging
import socket
import struct
import threading
from typing import Callable, Dict, List, Optional

from usbip_proto import (
    DIR_IN,
    OP_REP_DEVLIST,
    OP_REP_IMPORT,
    OP_REQ_DEVLIST,
    OP_REQ_IMPORT,
    SYSFS_BUS_ID_SIZE,
    SYSFS_PATH_MAX,
    USBIP_RET_SUBMIT,
    USBIP_RET_UNLINK,
    UsbDevice,
    _iso_desc_bytes,
    pack_cmd_submit,
    pack_cmd_unlink,
    pack_op_common,
    recv_exact,
    unpack_op_common,
    unpack_ret_unlink,
)

log = logging.getLogger("usbip_mux.upstream")


def _read_devlist(sock: socket.socket) -> List[UsbDevice]:
    hdr = recv_exact(sock, 8)
    _ver, cmd, status = unpack_op_common(hdr)
    if cmd != OP_REP_DEVLIST or status != 0:
        raise RuntimeError(f"DEVLIST failed cmd=0x{cmd:x} status={status}")
    ndev = struct.unpack("!I", recv_exact(sock, 4))[0]
    devices: List[UsbDevice] = []
    for _ in range(ndev):
        fixed = recv_exact(sock, SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE + 24)
        path = fixed[:SYSFS_PATH_MAX].split(b"\0", 1)[0].decode("ascii", "replace")
        busid = fixed[SYSFS_PATH_MAX : SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE].split(b"\0", 1)[0].decode(
            "ascii", "replace"
        )
        (
            busnum,
            devnum,
            speed,
            idVendor,
            idProduct,
            bcdDevice,
            bDeviceClass,
            bDeviceSubClass,
            bDeviceProtocol,
            bConfigurationValue,
            bNumConfigurations,
            bNumInterfaces,
        ) = struct.unpack("!IIIHHHBBBBBB", fixed[SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE :])
        ifaces = []
        for _i in range(bNumInterfaces):
            cls, sub, proto, _pad = struct.unpack("!BBBB", recv_exact(sock, 4))
            ifaces.append((cls, sub, proto))
        devices.append(
            UsbDevice(
                path=path,
                busid=busid,
                busnum=busnum,
                devnum=devnum,
                speed=speed,
                idVendor=idVendor,
                idProduct=idProduct,
                bcdDevice=bcdDevice,
                bDeviceClass=bDeviceClass,
                bDeviceSubClass=bDeviceSubClass,
                bDeviceProtocol=bDeviceProtocol,
                bConfigurationValue=bConfigurationValue,
                bNumConfigurations=bNumConfigurations,
                bNumInterfaces=bNumInterfaces,
                interfaces=ifaces,
            )
        )
    return devices


def _read_import_device(sock: socket.socket, ifaces) -> UsbDevice:
    fixed = recv_exact(sock, SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE + 24)
    path = fixed[:SYSFS_PATH_MAX].split(b"\0", 1)[0].decode("ascii", "replace")
    busid = fixed[SYSFS_PATH_MAX : SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE].split(b"\0", 1)[0].decode(
        "ascii", "replace"
    )
    (
        busnum,
        devnum,
        speed,
        idVendor,
        idProduct,
        bcdDevice,
        bDeviceClass,
        bDeviceSubClass,
        bDeviceProtocol,
        bConfigurationValue,
        bNumConfigurations,
        bNumInterfaces,
    ) = struct.unpack("!IIIHHHBBBBBB", fixed[SYSFS_PATH_MAX + SYSFS_BUS_ID_SIZE :])
    return UsbDevice(
        path=path,
        busid=busid,
        busnum=busnum,
        devnum=devnum,
        speed=speed,
        idVendor=idVendor,
        idProduct=idProduct,
        bcdDevice=bcdDevice,
        bDeviceClass=bDeviceClass,
        bDeviceSubClass=bDeviceSubClass,
        bDeviceProtocol=bDeviceProtocol,
        bConfigurationValue=bConfigurationValue,
        bNumConfigurations=bNumConfigurations,
        bNumInterfaces=bNumInterfaces,
        interfaces=list(ifaces),
    )


class UpstreamDevice:
    def __init__(self, host: str, port: int, busid: str):
        self.host = host
        self.port = port
        self.busid = busid
        self.sock: Optional[socket.socket] = None
        self.device: Optional[UsbDevice] = None
        self.devid = 0
        self._lock = threading.Lock()
        # Serialize EP0 / unlink per physical device (not across unrelated busids).
        self._control_lock = threading.Lock()
        self._seq = 1
        self._pending: Dict[int, Callable[[dict], None]] = {}
        self._pending_dir: Dict[int, int] = {}
        self._reader: Optional[threading.Thread] = None
        self._alive = False

    @property
    def alive(self) -> bool:
        return self._alive

    def connect(self) -> UsbDevice:
        # usbipd-win: DEVLIST then IMPORT on the *same* TCP connection is reset;
        # use a fresh socket for IMPORT (matches usbipw behaviour).
        s_list = socket.create_connection((self.host, self.port), timeout=15)
        s_list.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s_list.sendall(pack_op_common(OP_REQ_DEVLIST))
        devices = _read_devlist(s_list)
        s_list.close()
        target = next((d for d in devices if d.busid == self.busid), None)
        if not target:
            raise RuntimeError(f"busid {self.busid} not in DEVLIST: {[d.busid for d in devices]}")

        s = socket.create_connection((self.host, self.port), timeout=15)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        try:
            # Windows: keepidle/keepintvl via ioctl if available
            s.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 3000, 1000))
        except (AttributeError, OSError):
            pass
        busid_bytes = self.busid.encode("ascii").ljust(SYSFS_BUS_ID_SIZE, b"\0")
        s.sendall(pack_op_common(OP_REQ_IMPORT) + busid_bytes)
        ihdr = recv_exact(s, 8)
        _ver, cmd, status = unpack_op_common(ihdr)
        if cmd != OP_REP_IMPORT or status != 0:
            s.close()
            raise RuntimeError(f"IMPORT {self.busid} failed status={status}")
        imported = _read_import_device(s, target.interfaces)
        # Connect used timeout=15 for handshake only. URB phase must block forever:
        # after EP0 enum the socket is idle until interrupt IN; a finite timeout
        # kills the upstream ~15s later ("timed out") and drops the client.
        s.settimeout(None)
        self.sock = s
        self.device = imported
        self.devid = (imported.busnum << 16) | imported.devnum
        self._alive = True
        # Defer reader until first submit — matches idle hold behaviour of usbipd-win.
        self._reader = None
        log.info(
            "upstream attached %s %04x:%04x devid=0x%x",
            self.busid,
            imported.idVendor,
            imported.idProduct,
            self.devid,
        )
        return imported

    def _ensure_reader(self) -> None:
        if self._reader and self._reader.is_alive():
            return
        self._reader = threading.Thread(target=self._read_loop, name=f"up-{self.busid}", daemon=True)
        self._reader.start()

    def close(self) -> None:
        self._alive = False
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def _next_seq(self) -> int:
        with self._lock:
            seq = self._seq
            self._seq = (self._seq + 1) & 0x7FFFFFFF
            if self._seq == 0:
                self._seq = 1
            return seq

    def submit(
        self,
        direction: int,
        ep: int,
        transfer_flags: int,
        transfer_buffer_length: int,
        start_frame: int,
        number_of_packets: int,
        interval: int,
        setup: bytes,
        data: bytes,
        on_complete: Callable[[dict], None],
        iso: bytes = b"",
    ) -> int:
        if not self.sock or not self._alive:
            raise RuntimeError("upstream not connected")
        seq = self._next_seq()
        frame = pack_cmd_submit(
            seq,
            self.devid,
            direction,
            ep & 0x7F,
            transfer_flags,
            transfer_buffer_length,
            start_frame,
            number_of_packets,
            interval,
            setup,
            data if direction != DIR_IN else b"",
            iso=iso,
        )
        self._ensure_reader()
        with self._lock:
            self._pending[seq] = on_complete
            self._pending_dir[seq] = direction
            self.sock.sendall(frame)
        return seq

    def unlink(self, unlink_seqnum: int, on_complete: Callable[[dict], None]) -> int:
        if not self.sock or not self._alive:
            raise RuntimeError("upstream not connected")
        seq = self._next_seq()
        frame = pack_cmd_unlink(seq, self.devid, unlink_seqnum)
        self._ensure_reader()
        with self._lock:
            self._pending[seq] = on_complete
            self.sock.sendall(frame)
        return seq

    def _read_loop(self) -> None:
        assert self.sock
        try:
            while self._alive:
                # Peek command; for RET_SUBMIT use remembered CMD direction so we
                # always drain IN payload (usbipd-win may zero direction on RET).
                basic = recv_exact(self.sock, 20)
                command, seqnum, devid, direction, ep = struct.unpack("!IIIII", basic)
                if command == USBIP_RET_SUBMIT:
                    rest_hdr = recv_exact(self.sock, 28)
                    status, actual, start_frame, number_of_packets, error_count = struct.unpack_from(
                        "!iiiii", rest_hdr, 0
                    )
                    with self._lock:
                        cmd_dir = self._pending_dir.get(seqnum, direction)
                    payload = b""
                    if cmd_dir == DIR_IN and actual > 0:
                        payload = recv_exact(self.sock, actual)
                    elif direction == DIR_IN and actual > 0 and not payload:
                        payload = recv_exact(self.sock, actual)
                    iso = b""
                    iso_len = _iso_desc_bytes(number_of_packets)
                    if iso_len:
                        iso = recv_exact(self.sock, iso_len)
                    ret = {
                        "command": command,
                        "seqnum": seqnum,
                        "devid": devid,
                        "direction": cmd_dir,
                        "ep": ep,
                        "status": status,
                        "actual_length": actual,
                        "start_frame": start_frame,
                        "number_of_packets": number_of_packets,
                        "error_count": error_count,
                        "data": payload,
                        "iso": iso,
                    }
                    with self._lock:
                        cb = self._pending.pop(seqnum, None)
                        self._pending_dir.pop(seqnum, None)
                    if cb:
                        try:
                            cb(ret)
                        except Exception:
                            log.exception("upstream callback failed")
                    else:
                        log.debug("orphan ret seq=%s", seqnum)
                    continue
                if command == USBIP_RET_UNLINK:
                    rest = recv_exact(self.sock, 28)
                    raw = basic + rest
                    ret = unpack_ret_unlink(raw)
                    with self._lock:
                        cb = self._pending.pop(ret["seqnum"], None)
                    if cb:
                        cb(ret)
                    continue
                raise ValueError(f"unknown URB command 0x{command:x}")
        except Exception as exc:
            if self._alive:
                log.error("upstream read loop ended: %s", exc)
        finally:
            self._alive = False
            with self._lock:
                pending = list(self._pending.items())
                self._pending.clear()
                self._pending_dir.clear()
            for _seq, cb in pending:
                try:
                    cb(
                        {
                            "command": USBIP_RET_SUBMIT,
                            "seqnum": _seq,
                            "status": -108,
                            "actual_length": 0,
                            "data": b"",
                            "direction": DIR_IN,
                            "ep": 0,
                            "devid": 0,
                            "start_frame": 0,
                            "number_of_packets": 0,
                            "error_count": 0,
                        }
                    )
                except Exception:
                    pass
