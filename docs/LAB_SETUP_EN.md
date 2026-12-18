# Lab setup (anonymized)

🌐 **Language:** **English** | [Русский](LAB_SETUP_RU.md)

Example topology used during validation — replace addresses and busids for your site.

| Role | Example | Notes |
|------|---------|--------|
| USB host | `192.168.1.10` | usbipd-win `:3240`, mux `:3245` |
| Client A | `192.168.1.21` | `usbipw` → mux, attach shared busids |
| Client B | `192.168.1.22` | same mux busids (`max_clients_per_device` ≥ 2) |

```
                    ┌─────────────────────────────┐
                    │ USB host 192.168.1.10       │
                    │  usbipd :3240               │
   HID dongle ─────►│  mux    :3245 (+fallbacks)  │
                    │  telem. :3247 (optional)    │
                    └──────────▲──────────▲───────┘
                               │          │
                    ┌──────────┴──┐  ┌────┴──────────┐
                    │ Client A    │  │ Client B      │
                    │ .21 usbipw  │  │ .22 usbipw    │
                    └─────────────┘  └───────────────┘
```

## Devices

- Configure **busids** only in `config.json` (no serial numbers in git).
- Lab validation targeted **USB HID** license dongles.
- Treat the solution as **universal** for HID-class keys; application licensing semantics stay outside the mux.

## Autostart (example)

| Host | Mechanism |
|------|-----------|
| USB host | Task → `Start-Mux.bat` (Ensure + mux), optional port watch |
| Clients | Task → `Connect-MuxKeys.ps1` |

## Telemetry (optional)

Hub on USB host `:3247`; agents on clients. Profiles carry expected key/license **placeholders**, never production serials in the repository.

## Related

- [User manual](USAGE_EN.md)
- [Telemetry](TELEMETRY_EN.md)
