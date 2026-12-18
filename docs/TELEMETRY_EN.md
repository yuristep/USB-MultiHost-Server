# Telemetry hub (optional)

🌐 **Language:** **English** | [Русский](TELEMETRY_RU.md)

| Component | Default |
|-----------|---------|
| Hub | TCP **3247**, `events.jsonl`, `state_latest.json` |
| Agent | Client package → hub |
| Mux activity | optional tail of mux log → `key_activity` |

## Protocol

Length-prefixed JSON (`uint32` BE + UTF-8): `hello` / `welcome`, `event`, `state`, `ping` / `pong`, `sync_req`, `state_broadcast`, `ack`.

## Sources (generic)

- Application log files listed in the agent profile (paths are site-specific).
- USB attach state via `usbipw port` + PnP HID presence.
- Expected key/license identifiers come **only** from the local profile, not from source code.

## Privacy

- Do not commit production serial numbers, tokens (`telemetry_token.txt`), or internal hostnames.
- Prefer bucketing clients by opaque id or last IP octet in shared demos.

## Related

- Client [TELEMETRY_EN.md](https://github.com/yuristep/OSS-MultiHost-Client/blob/main/docs/TELEMETRY_EN.md)
- [Security](../SECURITY.md)
