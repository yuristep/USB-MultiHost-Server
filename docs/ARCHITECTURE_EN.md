# Architecture

🌐 **Language:** **English** | [Русский](ARCHITECTURE_RU.md)

## Motivation

Standard USB/IP on Windows binds a physical device on the host and allows **one** client IMPORT at a time. Parallel use of the same HID license dongle from several machines therefore needs either exclusive hand-off or a mux.

This lab stack keeps one upstream IMPORT to `usbipd-win` and fans URB traffic to multiple USB/IP clients on a front-end port.

Commercial and desktop USB-over-IP suites often preserve the same **one session ↔ one device** constraint. Studying those operational limits led to this laboratory mux design—without embedding third-party product names or site deployments in the public docs.

## Data path

1. Bind devices with `usbipd bind --busid <id>`.
2. `mux.py` attaches each configured busid to `127.0.0.1:3240`.
3. Mux listens on the client pool (default **3245**, fallback **3248/3249**).
4. Clients: `usbipw … attach -r <host> -t <port> -b <busid>` (exact flags depend on the client binary).
5. Optional telemetry hub on **3247**.

```
┌────────────┐     USB/IP      ┌─────────┐   USB/IP    ┌───────────┐
│ Client A   │────────3245────►│  mux.py │────3240────►│ usbipd-win│──► HID
│ (usbipw)   │                 │         │             └───────────┘
└────────────┘                 │  fan-out│
┌────────────┐                 │  URBs   │
│ Client B   │────────3245────►│         │
│ (usbipw)   │                 └────┬────┘
└────────────┘                      │ 3247 optional telemetry
                                    ▼
                              telemetry hub
```

## Coexistence

- Do not run another service on the preferred mux client port.
- Optional vendor GUIs for USB/IP hosting are not required for the mux path.
- Prefer firewalling **3240** away from untrusted clients when the mux fronts the LAN.

## Related

- [Port pool](PORT_POOL_EN.md)
- [User manual](USAGE_EN.md)
