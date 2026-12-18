# Dynamic mux port pool

🌐 **Language:** **English** | [Русский](PORT_POOL_RU.md)

## Pools

| Role | Ports | Probe |
|------|-------|-------|
| **Mux** | **3245**, 3248, 3249 (prefer 3245) | USB/IP `DEVLIST` |
| Telemetry | **3247** fixed | length-prefixed JSON |
| Reserved examples | 3240 (`usbipd`), discovery ports used by some USB/IP suites | do not put mux here |
| Often filtered | 3246, 3250 | avoid for clients |

## Mutual setup

1. Server: `Ensure-MuxPort.ps1` clears a foreign listener on the preferred port if needed, picks a free pool port, writes `listen_port.state.json`.
2. `mux.py` binds first free port from `listen_ports`.
3. Clients: `Resolve-MuxPort` scans the pool (cache first), accepts the first `DEVLIST` with required busids.
4. Optional watchdog: if no mux answers in the pool → Ensure + restart mux task.

## Why a pool?

Lab hosts may already run other USB/IP-related listeners. A fixed single front-end port collides with exclusive brokers or leftover processes. The pool keeps the mux discoverable while preferring the conventional **3245** when free.

## After mux flap

HID may reappear in PnP while the application still holds a stale handle. Client helpers can restart a **configured** process list after attach (see Client package); no product-specific names are required in config.

## Related

- [Architecture](ARCHITECTURE_EN.md)
- [User manual](USAGE_EN.md)
