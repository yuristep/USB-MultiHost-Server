#!/usr/bin/env python3
"""TCP telemetry hub on OSS mux host. Listens :3247, writes events.jsonl + state_latest.json."""
from __future__ import annotations

import argparse
import hmac
import json
import logging
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Set, Tuple

from telemetry_proto import recv_frame, send_frame

log = logging.getLogger("telemetry_hub")


def utc_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")


class TelemetryHub:
    def __init__(
        self,
        host: str,
        port: int,
        data_dir: Path,
        token: str,
        mux_log: Optional[Path] = None,
    ):
        self.host = host
        self.port = port
        self.data_dir = data_dir
        self.token = token
        self.mux_log = mux_log
        self.events_path = data_dir / "events.jsonl"
        self.state_path = data_dir / "state_latest.json"
        self._lock = threading.Lock()
        self._clients: Dict[str, socket.socket] = {}  # host -> sock
        self._seen: Set[Tuple[str, int]] = set()
        self._state: Dict[str, Any] = {"epoch": 0, "hosts": {}, "updated": None}
        self._mux_counts: Dict[str, int] = {}
        self._mux_pos = 0
        self._load_state()
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _load_state(self) -> None:
        if self.state_path.exists():
            try:
                self._state = json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                log.exception("failed to load state")

    def _save_state(self) -> None:
        self._state["updated"] = utc_now()
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.state_path)

    def _append_event(self, evt: Dict[str, Any]) -> None:
        line = json.dumps(evt, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            # daily rotate
            day = datetime.now().strftime("%Y%m%d")
            day_path = self.data_dir / f"events-{day}.jsonl"
            with day_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            with self.events_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")

    def _broadcast_state(self, exclude: Optional[str] = None) -> None:
        msg = {
            "type": "state_broadcast",
            "server_ts": utc_now(),
            "state": self._state,
        }
        dead = []
        with self._lock:
            items = list(self._clients.items())
        for host, sock in items:
            if exclude and host == exclude:
                continue
            try:
                send_frame(sock, msg)
            except OSError:
                dead.append(host)
        for h in dead:
            self._drop_client(h)

    def _drop_client(self, host: str) -> None:
        with self._lock:
            sock = self._clients.pop(host, None)
        if sock:
            try:
                sock.close()
            except OSError:
                pass
        log.info("client dropped %s", host)

    def inject_local(self, kind: str, payload: Dict[str, Any], role: str = "mux") -> None:
        evt = {
            "type": "event",
            "ts": utc_now(),
            "host": socket.gethostname(),
            "role": role,
            "seq": int(time.time() * 1000) % 2_000_000_000,
            "kind": kind,
            "payload": payload,
        }
        self._append_event(evt)

    def _mux_activity_loop(self) -> None:
        """Tail mux_run.log SUBMIT lines → periodic key_activity events."""
        if not self.mux_log:
            return
        # start at EOF
        if self.mux_log.exists():
            self._mux_pos = self.mux_log.stat().st_size
        last_emit = time.time()
        while True:
            try:
                if self.mux_log.exists():
                    size = self.mux_log.stat().st_size
                    if size < self._mux_pos:
                        self._mux_pos = 0
                    if size > self._mux_pos:
                        with self.mux_log.open("rb") as f:
                            f.seek(self._mux_pos)
                            chunk = f.read()
                        self._mux_pos = size
                        text = chunk.decode("utf-8", "replace")
                        for line in text.splitlines():
                            if "SUBMIT" not in line:
                                continue
                            # bucket by client IP (anonymized label = last octet) + endpoint
                            key = "client"
                            m_ip = None
                            for part in line.replace("(", " ").replace(")", " ").split():
                                if part.count(".") == 3 and part.replace(".", "").isdigit():
                                    m_ip = part
                                    break
                            if m_ip:
                                key = "h" + m_ip.rsplit(".", 1)[-1]
                            ep = "ep?"
                            if " ep=" in line:
                                ep = line.split(" ep=", 1)[1].split(" ", 1)[0]
                            bucket = f"{key}:{ep}"
                            self._mux_counts[bucket] = self._mux_counts.get(bucket, 0) + 1
                if time.time() - last_emit >= 60 and self._mux_counts:
                    payload = {"window_sec": 60, "submit_counts": dict(self._mux_counts)}
                    self.inject_local("key_activity", payload)
                    self._mux_counts.clear()
                    last_emit = time.time()
            except Exception:
                log.exception("mux activity loop")
            time.sleep(2)

    def serve_forever(self) -> None:
        if self.mux_log:
            threading.Thread(target=self._mux_activity_loop, name="mux-act", daemon=True).start()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(16)
        log.info("telemetry hub listening on %s:%s dir=%s", self.host, self.port, self.data_dir)
        self.inject_local("agent_hello", {"msg": "hub_started", "port": self.port})
        while True:
            conn, addr = srv.accept()
            threading.Thread(
                target=self._handle,
                args=(conn, addr),
                name=f"tel-{addr[0]}-{addr[1]}",
                daemon=True,
            ).start()

    def _handle(self, conn: socket.socket, addr) -> None:
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        host_id = None
        try:
            hello = recv_frame(conn)
            if hello.get("type") != "hello":
                send_frame(conn, {"type": "error", "message": "expected hello"})
                return
            if not hmac.compare_digest(str(hello.get("token") or ""), self.token):
                send_frame(conn, {"type": "error", "message": "auth failed"})
                log.warning("auth failed from %s", addr)
                return
            host_id = str(hello.get("host") or addr[0])
            role = str(hello.get("role") or "unknown")
            with self._lock:
                old = self._clients.get(host_id)
                if old and old is not conn:
                    try:
                        old.close()
                    except OSError:
                        pass
                self._clients[host_id] = conn
            send_frame(
                conn,
                {
                    "type": "welcome",
                    "server_ts": utc_now(),
                    "state_epoch": self._state.get("epoch", 0),
                },
            )
            log.info("client hello %s role=%s from %s", host_id, role, addr)
            self._append_event(
                {
                    "type": "event",
                    "ts": utc_now(),
                    "host": host_id,
                    "role": role,
                    "seq": 0,
                    "kind": "agent_hello",
                    "payload": {"addr": f"{addr[0]}:{addr[1]}", "agent_ver": hello.get("agent_ver")},
                }
            )
            # ask full state
            send_frame(conn, {"type": "sync_req", "reason": "connected"})
            send_frame(
                conn,
                {"type": "state_broadcast", "server_ts": utc_now(), "state": self._state},
            )

            while True:
                msg = recv_frame(conn)
                mtype = msg.get("type")
                if mtype == "ping":
                    send_frame(conn, {"type": "pong", "server_ts": utc_now()})
                    continue
                if mtype == "pong":
                    continue
                if mtype == "event":
                    self._on_event(msg, host_id, role)
                    send_frame(conn, {"type": "ack", "seq": msg.get("seq")})
                    continue
                if mtype == "state":
                    self._on_state(msg, host_id, role)
                    send_frame(conn, {"type": "ack", "seq": msg.get("seq"), "what": "state"})
                    self._broadcast_state(exclude=host_id)
                    continue
                log.debug("unknown type %s from %s", mtype, host_id)
        except (ConnectionError, OSError, ValueError, json.JSONDecodeError) as exc:
            log.info("session %s ended: %s", host_id or addr, exc)
        finally:
            if host_id:
                with self._lock:
                    if self._clients.get(host_id) is conn:
                        self._clients.pop(host_id, None)
            try:
                conn.close()
            except OSError:
                pass

    def _on_event(self, msg: Dict[str, Any], host_id: str, role: str) -> None:
        seq = int(msg.get("seq") or 0)
        key = (host_id, seq)
        with self._lock:
            if seq and key in self._seen:
                return
            if seq:
                self._seen.add(key)
                if len(self._seen) > 200_000:
                    self._seen = set(list(self._seen)[-100_000:])
        evt = {
            "type": "event",
            "ts": msg.get("ts") or utc_now(),
            "host": host_id,
            "role": msg.get("role") or role,
            "seq": seq,
            "kind": msg.get("kind"),
            "payload": msg.get("payload") or {},
        }
        self._append_event(evt)
        # fold license-ish into state
        kind = evt["kind"]
        payload = evt["payload"]
        license_kinds = ("license_state", "cs_license_state")
        key_kinds = ("key_event", "cs_key_event")
        if kind in (*license_kinds, "usb_attach", *key_kinds, "key_check"):
            with self._lock:
                h = self._state.setdefault("hosts", {}).setdefault(host_id, {})
                h["role"] = evt["role"]
                h["last_event_kind"] = kind
                h["last_event_ts"] = evt["ts"]
                if kind in license_kinds:
                    h["license"] = payload
                if kind == "usb_attach":
                    h["usb"] = payload
                if kind in key_kinds:
                    h.setdefault("key_events", [])
                    h["key_events"] = (h["key_events"] + [payload])[-20:]
                self._state["epoch"] = int(self._state.get("epoch") or 0) + 1
                self._save_state()

    def _on_state(self, msg: Dict[str, Any], host_id: str, role: str) -> None:
        payload = msg.get("payload") or msg.get("state") or {}
        with self._lock:
            h = self._state.setdefault("hosts", {}).setdefault(host_id, {})
            h["role"] = role
            h["snapshot"] = payload
            h["snapshot_ts"] = msg.get("ts") or utc_now()
            self._state["epoch"] = int(self._state.get("epoch") or 0) + 1
            self._save_state()
        self._append_event(
            {
                "type": "event",
                "ts": msg.get("ts") or utc_now(),
                "host": host_id,
                "role": role,
                "seq": msg.get("seq") or 0,
                "kind": "state_snapshot",
                "payload": {"keys": list(payload.keys()) if isinstance(payload, dict) else []},
            }
        )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=3247)
    ap.add_argument(
        "--data-dir",
        default=str(Path(__file__).resolve().parent / "telemetry"),
    )
    ap.add_argument("--token-file", default="")
    ap.add_argument("--token", default="")
    ap.add_argument(
        "--mux-log",
        default="",
        help="optional mux_run.log path for key_activity counters",
    )
    ap.add_argument("-v", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.v else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    token = args.token
    if args.token_file:
        token = Path(args.token_file).read_text(encoding="utf-8").strip()
    if not token:
        env_path = Path(args.data_dir) / "telemetry_token.txt"
        if env_path.exists():
            token = env_path.read_text(encoding="utf-8").strip()
    if not token:
        log.error("token required (--token / --token-file / telemetry_token.txt)")
        return 2
    mux_log = Path(args.mux_log) if args.mux_log else Path(args.data_dir).parent / "mux_run.log"
    hub = TelemetryHub(args.host, args.port, Path(args.data_dir), token, mux_log=mux_log)
    hub.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
