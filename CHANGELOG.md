# Changelog

## [1.1.0] — 2026-12-18

### Added

- Vendor bundle for **usbipd-win 5.3.0** MSI (`vendor\Fetch-Vendor.ps1`, `Install-UsbipdWin.ps1`); auto-install from `Install-FromRepo.ps1`
- `THIRD_PARTY_NOTICES.md` (GPL-3.0 mere aggregation)
- Example config exports shared working pair `1-6` / `2-1`; `Bind-FromConfig` + quieter `Start-Mux.bat`

### Changed

- EP0 end-to-end serialize on mux hot path (lab HID multi-client stability)
- Docs: where-to-get / how-to-install for usbipd-win and Python

## [1.0.0] — 2026-12-18

### Added

- USB/IP fan-out mux for usb-device-farm (trusted LAN)
- Dynamic listen port pool with `Ensure-MuxPort`
- Optional telemetry hub
- Optional mux port watchdog
- Anonymized docs (HID multi-host validation; no site serials)
- Full EN/RU documentation set (README, USAGE, architecture, lab setup, port pool, telemetry, security)
- Unit tests for `usbip_proto` / telemetry framing; CI runs pytest
- `Bind-FromConfig.ps1` — usbipd bind from `config.json` only
- Profile-driven telemetry matchers on the Client agent

### Changed

- Docs: explicit where-to-get / how-to-install for usbipd-win and Python (README, USAGE, portable)
- Default install root: `C:\ProgramData\OSS-MultiHost-Server`
- `Ensure-MuxPort` / `Clear-ForeignMuxPort`: kill foreign listeners only with `-Force`
- Telemetry token check uses `hmac.compare_digest`
- IMPORT client-slot accounting is atomic under `_clients_lock`
- Per-device EP0/unlink lock (no global cross-device URB lock)
- Removed exclusive-broker lease probe helpers from `PortDiscovery.ps1`
- `Install-Mux.ps1` firewall opens mux pool ports (not 3250); system/embed Python fallback
- `Start-Mux.bat` no longer hardcodes busids
