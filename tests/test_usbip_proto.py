"""Unit tests for USB/IP wire helpers (no network)."""
from __future__ import annotations

import struct

import usbip_proto as P


def test_op_common_roundtrip():
    raw = P.pack_op_common(P.OP_REQ_DEVLIST, 0)
    ver, cmd, status = P.unpack_op_common(raw)
    assert ver == P.USBIP_VERSION
    assert cmd == P.OP_REQ_DEVLIST
    assert status == 0


def test_pack_op_rep_devlist_empty():
    raw = P.pack_op_rep_devlist([])
    ver, cmd, status = P.unpack_op_common(raw[:8])
    assert cmd == P.OP_REP_DEVLIST
    assert status == 0
    (ndev,) = struct.unpack("!I", raw[8:12])
    assert ndev == 0


def test_usb_device_pack_unpack():
    d = P.UsbDevice(
        path="/sys/devices/test",
        busid="1-6",
        busnum=1,
        devnum=6,
        speed=3,
        idVendor=0x04D8,
        idProduct=0x053F,
        bcdDevice=0x0100,
        bDeviceClass=0,
        bDeviceSubClass=0,
        bDeviceProtocol=0,
        bConfigurationValue=1,
        bNumConfigurations=1,
        bNumInterfaces=1,
        interfaces=[(3, 0, 0)],
    )
    body = d.pack_device() + d.pack_interfaces()
    got, offset = P.UsbDevice.unpack(body, 0)
    assert got.busid == "1-6"
    assert got.idVendor == 0x04D8
    assert got.idProduct == 0x053F
    assert got.interfaces == [(3, 0, 0)]
    assert offset == len(body)


def test_cmd_submit_out_payload():
    setup = bytes([0x00, 0x09, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00])
    data = b"\x01\x02\x03\x04"
    frame = P.pack_cmd_submit(
        seqnum=7,
        devid=0x10006,
        direction=P.DIR_OUT,
        ep=0,
        transfer_flags=0,
        transfer_buffer_length=len(data),
        start_frame=0,
        number_of_packets=0,
        interval=0,
        setup=setup,
        data=data,
    )
    req = P.unpack_cmd_submit(frame)
    assert req["seqnum"] == 7
    assert req["direction"] == P.DIR_OUT
    assert req["ep"] == 0
    assert req["setup"] == setup
    assert req["data"] == data


def test_ret_submit_in_payload():
    payload = b"ABCDEF"
    frame = P.pack_ret_submit(
        seqnum=3,
        devid=0x10006,
        direction=P.DIR_IN,
        ep=1,
        status=0,
        actual_length=len(payload),
        start_frame=0,
        number_of_packets=0,
        error_count=0,
        data=payload,
    )
    ret = P.unpack_ret_submit(frame)
    assert ret["seqnum"] == 3
    assert ret["status"] == 0
    assert ret["data"] == payload


def test_unlink_roundtrip():
    cmd = P.pack_cmd_unlink(10, 0x10006, 9)
    u = P.unpack_cmd_unlink(cmd)
    assert u["seqnum"] == 10
    assert u["unlink_seqnum"] == 9
    ret = P.pack_ret_unlink(10, -104)
    r = P.unpack_ret_unlink(ret)
    assert r["seqnum"] == 10
    assert r["status"] == -104


def test_iso_desc_bytes():
    assert P._iso_desc_bytes(0) == 0
    assert P._iso_desc_bytes(-1) == 0
    assert P._iso_desc_bytes(2) == 32
    assert P._iso_desc_bytes(300) == 0
