#!/usr/bin/env python3
"""OSS USB/IP Multi-Host mux — one physical attach, N clients. MIT license."""
from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from server import MuxServer
from upstream import UpstreamDevice

log = logging.getLogger("usbip_mux")


def load_config(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as f:
        return json.load(f)


def main() -> int:
    ap = argparse.ArgumentParser(description="USB/IP multi-host mux (OSS)")
    ap.add_argument(
        "--config",
        default=str(Path(__file__).with_name("config.json")),
        help="config JSON path",
    )
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    cfg = load_config(Path(args.config))
    upstream_host = cfg.get("upstream_host", "127.0.0.1")
    upstream_port = int(cfg.get("upstream_port", 3240))
    listen_host = cfg.get("listen_host", "0.0.0.0")
    listen_ports = cfg.get("listen_ports")
    if not listen_ports:
        listen_ports = [int(cfg.get("listen_port", 3245))]
    else:
        listen_ports = [int(p) for p in listen_ports]
        preferred = cfg.get("listen_port")
        if preferred is not None:
            preferred = int(preferred)
            listen_ports = [preferred] + [p for p in listen_ports if p != preferred]
    max_clients = int(cfg.get("max_clients_per_device", 4))
    devices = cfg.get("devices") or []
    if not devices:
        log.error("config.devices empty")
        return 2

    upstreams = {}
    virtual = {}
    for d in devices:
        busid = d["busid"]
        vbus = d.get("virtual_busid", busid)
        up = UpstreamDevice(upstream_host, upstream_port, busid)
        try:
            up.connect()
        except Exception:
            log.exception("failed to attach upstream %s", busid)
            for u in upstreams.values():
                u.close()
            return 1
        upstreams[busid] = up
        virtual[busid] = vbus

    def _stop(*_a):
        log.info("shutting down")
        for u in upstreams.values():
            u.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    last_err: Optional[OSError] = None
    for listen_port in listen_ports:
        server = MuxServer(
            listen_host=listen_host,
            listen_port=listen_port,
            upstreams=upstreams,
            virtual_busids=virtual,
            max_clients_per_device=max_clients,
        )
        try:
            server.bind()
        except OSError as exc:
            last_err = exc
            log.warning(
                "bind %s:%s failed: %s — trying next port",
                listen_host,
                listen_port,
                exc,
            )
            continue

        state_path = Path(args.config).with_name("listen_port.state.json")
        try:
            state_path.write_text(
                json.dumps(
                    {
                        "listen_port": listen_port,
                        "listen_host": listen_host,
                        "updated": datetime.now()
                        .astimezone()
                        .isoformat(timespec="seconds"),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            log.exception("failed to write %s", state_path)

        log.info("mux listening on %s:%s (pool=%s)", listen_host, listen_port, listen_ports)
        try:
            server.serve_forever(already_bound=True)
        finally:
            for u in upstreams.values():
                u.close()
        return 0

    log.error("no free listen port in %s (last error: %s)", listen_ports, last_err)
    for u in upstreams.values():
        u.close()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
