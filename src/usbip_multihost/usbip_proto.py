"""USB/IP wire helpers (network byte order). MIT license."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

USBIP_VERSION = 0x0111

OP_REQ_DEVLIST = 0x8005
OP_REP_DEVLIST = 0x0005
OP_REQ_IMPORT = 0x8003
OP_REP_IMPORT = 0x0003

USBIP_CMD_SUBMIT = 0x0001
USBIP_CMD_UNLINK = 0x0002
USBIP_RET_SUBMIT = 0x0003
USBIP_RET_UNLINK = 0x0004

DIR_OUT = 0
DIR_IN = 1

SYSFS_PATH_MAX = 256
SYSFS_BUS_ID_SIZE = 32


def recv_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("socket closed")
        buf.extend(chunk)
    return bytes(buf)


@dataclass
class UsbDevice:
    path: str
    busid: str
    busnum: int
    devnum: int
    speed: int
    idVendor: int
    idProduct: int
    bcdDevice: int
    bDeviceClass: int
    bDeviceSubClass: int
    bDeviceProtocol: int
    bConfigurationValue: int
    bNumConfigurations: int
    bNumInterfaces: int
    interfaces: List[Tuple[int, int, int]] = field(default_factory=list)

    def pack_device(self) -> bytes:
        path = self.path.encode("ascii", "replace")[: SYSFS_PATH_MAX - 1].ljust(SYSFS_PATH_MAX, b"\0")
        busid = self.busid.encode("ascii", "replace")[: SYSFS_BUS_ID_SIZE - 1].ljust(
            SYSFS_BUS_ID_SIZE, b"\0"
        )
        return path + busid + struct.pack(
            "!IIIHHHBBBBBB",
            self.busnum,
            self.devnum,
            self.speed,
            self.idVendor,
            self.idProduct,
            self.bcdDevice,
            self.bDeviceClass,
            self.bDeviceSubClass,
            self.bDeviceProtocol,
            self.bConfigurationValue,
            self.bNumConfigurations,
            self.bNumInterfaces,
        )

    def pack_interfaces(self) -> bytes:
        out = bytearray()
        for cls, sub, proto in self.interfaces:
            out += struct.pack("!BBBB", cls, sub, proto, 0)
        return bytes(out)

    @staticmethod
    def unpack(data: bytes, offset: int = 0) -> Tuple["UsbDevice", int]:
        path = data[offset : offset + SYSFS_PATH_MAX].split(b"\0", 1)[0].decode("ascii", "replace")
        offset += SYSFS_PATH_MAX
        busid = data[offset : offset + SYSFS_BUS_ID_SIZE].split(b"\0", 1)[0].decode("ascii", "replace")
        offset += SYSFS_BUS_ID_SIZE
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
        ) = struct.unpack_from("!IIIHHHBBBBBB", data, offset)
        offset += struct.calcsize("!IIIHHHBBBBBB")
        ifaces: List[Tuple[int, int, int]] = []
        for _ in range(bNumInterfaces):
            cls, sub, proto, _pad = struct.unpack_from("!BBBB", data, offset)
            offset += 4
            ifaces.append((cls, sub, proto))
        return (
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
            ),
            offset,
        )


def pack_op_common(command: int, status: int = 0) -> bytes:
    return struct.pack("!HHI", USBIP_VERSION, command, status)


def unpack_op_common(data: bytes) -> Tuple[int, int, int]:
    return struct.unpack("!HHI", data[:8])


def pack_op_rep_devlist(devices: List[UsbDevice]) -> bytes:
    body = pack_op_common(OP_REP_DEVLIST, 0) + struct.pack("!I", len(devices))
    for d in devices:
        body += d.pack_device() + d.pack_interfaces()
    return body


def pack_op_rep_import(dev: UsbDevice, status: int = 0) -> bytes:
    return pack_op_common(OP_REP_IMPORT, status) + (b"" if status else dev.pack_device())


def pack_cmd_submit(
    seqnum: int,
    devid: int,
    direction: int,
    ep: int,
    transfer_flags: int,
    transfer_buffer_length: int,
    start_frame: int,
    number_of_packets: int,
    interval: int,
    setup: bytes,
    data: bytes = b"",
    iso: bytes = b"",
) -> bytes:
    if len(setup) != 8:
        raise ValueError("setup must be 8 bytes")
    hdr = struct.pack(
        "!IIIIIIiiii",
        USBIP_CMD_SUBMIT,
        seqnum,
        devid,
        direction,
        ep & 0x7F,
        transfer_flags,
        transfer_buffer_length,
        start_frame,
        number_of_packets,
        interval,
    )
    return hdr + setup + data + iso


def unpack_cmd_submit(data: bytes) -> dict:
    (
        command,
        seqnum,
        devid,
        direction,
        ep,
        transfer_flags,
        transfer_buffer_length,
        start_frame,
        number_of_packets,
        interval,
    ) = struct.unpack_from("!IIIIIIiiii", data, 0)
    # usbipw sometimes ORs 0x80 into ep; usbipd wants 0..15 + separate direction
    ep = ep & 0x7F
    setup = data[40:48]
    rest = data[48:]
    payload = b""
    offset = 0
    if direction == DIR_OUT and transfer_buffer_length:
        payload = rest[:transfer_buffer_length]
        offset = transfer_buffer_length
    iso = b""
    iso_len = _iso_desc_bytes(number_of_packets)
    if iso_len:
        iso = rest[offset : offset + iso_len]
    return {
        "command": command,
        "seqnum": seqnum,
        "devid": devid,
        "direction": direction,
        "ep": ep,
        "transfer_flags": transfer_flags,
        "transfer_buffer_length": transfer_buffer_length,
        "start_frame": start_frame,
        "number_of_packets": number_of_packets,
        "interval": interval,
        "setup": setup,
        "data": payload,
        "iso": iso,
    }


def pack_ret_submit(
    seqnum: int,
    devid: int,
    direction: int,
    ep: int,
    status: int,
    actual_length: int,
    start_frame: int,
    number_of_packets: int,
    error_count: int,
    data: bytes = b"",
    iso: bytes = b"",
) -> bytes:
    hdr = struct.pack(
        "!IIIIIiiiii",
        USBIP_RET_SUBMIT,
        seqnum,
        devid,
        direction,
        ep & 0x7F,
        status,
        actual_length,
        start_frame,
        number_of_packets,
        error_count,
    )
    # USB/IP pads basic header to 48 bytes with 8 zero bytes (no setup on RET)
    return hdr + b"\0" * 8 + data + iso


def unpack_ret_submit(data: bytes) -> dict:
    (
        command,
        seqnum,
        devid,
        direction,
        ep,
        status,
        actual_length,
        start_frame,
        number_of_packets,
        error_count,
    ) = struct.unpack_from("!IIIIIiiiii", data, 0)
    payload = data[48 : 48 + max(0, actual_length)] if direction == DIR_IN else b""
    return {
        "command": command,
        "seqnum": seqnum,
        "devid": devid,
        "direction": direction,
        "ep": ep,
        "status": status,
        "actual_length": actual_length,
        "start_frame": start_frame,
        "number_of_packets": number_of_packets,
        "error_count": error_count,
        "data": payload,
    }


def pack_cmd_unlink(seqnum: int, devid: int, unlink_seqnum: int) -> bytes:
    # basic + unlink_seqnum + padding to 48
    return struct.pack("!IIIIII", USBIP_CMD_UNLINK, seqnum, devid, 0, 0, unlink_seqnum) + b"\0" * 24


def unpack_cmd_unlink(data: bytes) -> dict:
    command, seqnum, devid, _d, _e, unlink_seqnum = struct.unpack_from("!IIIIII", data, 0)
    return {
        "command": command,
        "seqnum": seqnum,
        "devid": devid,
        "unlink_seqnum": unlink_seqnum,
    }


def pack_ret_unlink(seqnum: int, status: int) -> bytes:
    return struct.pack("!IIIIIi", USBIP_RET_UNLINK, seqnum, 0, 0, 0, status) + b"\0" * 24


def unpack_ret_unlink(data: bytes) -> dict:
    command, seqnum, _devid, _dir, _ep, status = struct.unpack_from("!IIIIIi", data, 0)
    return {"command": command, "seqnum": seqnum, "status": status}


def _iso_desc_bytes(number_of_packets: int) -> int:
    # non-ISO uses 0 or -1 (0xffffffff)
    if number_of_packets <= 0 or number_of_packets > 256:
        return 0
    return number_of_packets * 16


def read_urb_frame(sock) -> Tuple[int, bytes]:
    """Read one USB/IP URB PDU (CMD/RET) from socket; return (command, full_bytes)."""
    basic = recv_exact(sock, 20)
    command, seqnum, devid, direction, ep = struct.unpack("!IIIII", basic)
    if command in (USBIP_CMD_SUBMIT, USBIP_RET_SUBMIT):
        rest_hdr = recv_exact(sock, 28)  # total header 48
        full = basic + rest_hdr
        if command == USBIP_CMD_SUBMIT:
            _tf, tlen, _sf, npack, _iv = struct.unpack_from("!Iiiii", rest_hdr, 0)
            setup = rest_hdr[20:28]
            assert len(setup) == 8
            payload = b""
            if direction == DIR_OUT and tlen > 0:
                payload = recv_exact(sock, tlen)
            iso = b""
            iso_len = _iso_desc_bytes(npack)
            if iso_len:
                iso = recv_exact(sock, iso_len)
            return command, full + payload + iso
        # RET_SUBMIT
        status, actual, _sf, npack, _ec = struct.unpack_from("!iiiii", rest_hdr, 0)
        payload = b""
        if direction == DIR_IN and actual > 0:
            payload = recv_exact(sock, actual)
        iso = b""
        iso_len = _iso_desc_bytes(npack)
        if iso_len:
            iso = recv_exact(sock, iso_len)
        return command, full + payload + iso
    if command in (USBIP_CMD_UNLINK, USBIP_RET_UNLINK):
        rest = recv_exact(sock, 28)
        return command, basic + rest
    raise ValueError(f"unknown URB command 0x{command:x}")
