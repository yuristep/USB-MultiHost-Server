# 📖 OSS Multi-Host Server — User Manual

🌐 **Language:** **English** | [Русский](USAGE_RU.md)

**v1.1.0** · Companion client: [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client)

---

## Overview

The Server package runs on the Windows machine that has the physical **USB HID** device(s). It:

1. relies on **usbipd-win** to export devices on **TCP 3240**;
2. runs **`mux.py`**, which IMPORT-s those devices once and listens for multiple USB/IP clients on the **port pool**;
3. optionally runs a **telemetry hub** on **TCP 3247**.

```
╔══════════════════════════════════════════════════════════════╗
║  OSS Multi-Host Server (USB host)                            ║
╠══════════════════════════════════════════════════════════════╣
║  usbipd-win  ················ :3240  (upstream only)         ║
║  mux.py      ················ :3245 (prefer) / 3248 / 3249   ║
║  telemetry   ················ :3247  (optional)              ║
║  Ensure-MuxPort / Start-Mux / optional watchdog              ║
╚══════════════════════════════════════════════════════════════╝
            ▲ USB/IP clients (usbipw) from consumer hosts
```

---

## Prerequisites

| Component | Where to get | How to install / configure |
|-----------|--------------|----------------------------|
| Windows 10/11 x64 | — | Elevated PowerShell for install / bind |
| usbipd-win | Bundled pin **5.3.0** in `vendor\` (GPL-3.0) or [Releases](https://github.com/dorssel/usbipd-win/releases) / `winget install usbipd` | `Install-FromRepo.ps1` → `Install-UsbipdWin.ps1` unless `-SkipVendorDeps`; service on **3240**; verify `usbipd list` |
| Python 3.10+ | [python.org](https://www.python.org/downloads/windows/), `winget install Python.Python.3.12`, or embed zip → deploy `python\` | On PATH or next to mux; stdlib only (see [`portable/README.md`](../portable/README.md)) |
| Firewall | — | Allow **3245/3248/3249** (and **3247** if used) from trusted clients only |

Consumer `usbipw` + VHCI: see [Client USAGE](https://github.com/yuristep/OSS-MultiHost-Client/blob/main/docs/USAGE_EN.md) (not part of this Server package).

---

## Install

```powershell
# From the package root (elevated) — after usbipd-win + Python are present
.\installer\Install-FromRepo.ps1
```

Default deploy directory: `C:\ProgramData\OSS-MultiHost-Server\` (flat layout: `mux.py`, `config.json`, `ports.json` next to installer scripts).

1. Edit seeded examples:

```powershell
cd C:\ProgramData\OSS-MultiHost-Server
notepad config.json
notepad ports.json
```

2. Edit `config.json`: list **busids** to share (`1-6`, …). Do not put serial numbers in the repo or in shared configs committed to git.
3. Edit `ports.json`: `mux_ports` order (default prefer **3245**).
4. Optional port hygiene: `.\Ensure-MuxPort.ps1` reports conflicts; use `-Force` only when you intend to stop a foreign listener.

---

## Bind devices (usbipd-win)

```powershell
usbipd list
usbipd bind --busid 1-6
# ensure usbipd is listening on 3240
```

Keep **3240** off untrusted networks when the mux fronts the LAN.

---

## Start the mux

```powershell
cd C:\ProgramData\OSS-MultiHost-Server
.\Ensure-MuxPort.ps1          # clear foreign listener / pick free pool port
.\Start-Mux.bat               # or: python .\src\usbip_multihost\mux.py
```

Confirm the listen port (state file / log). Preferred is **3245**.

Optional scheduled task: use the installer helpers so the mux starts at boot after `Ensure-MuxPort`.

---

## Client attach (summary)

On each consumer host (Client package):

```powershell
cd C:\ProgramData\OSS-MultiHost-Client
.\Connect-MuxKeys.ps1 -Server <USB_HOST_IP> -Busids 1-6
```

The client resolves the active mux port via `DEVLIST` across the pool. See Client [USAGE_EN.md](https://github.com/yuristep/OSS-MultiHost-Client/blob/main/docs/USAGE_EN.md).

---

## Telemetry (optional)

1. Start the hub on the USB host (see [TELEMETRY_EN.md](TELEMETRY_EN.md)).
2. Point client agents at `hub_host` / port **3247**.
3. Keep expected key identifiers in **local** profiles only.

---

## Troubleshooting

| Symptom | Likely cause | What to try |
|---------|--------------|-------------|
| Client `DEVLIST` empty on all pool ports | Mux not listening / wrong host IP | `Ensure-MuxPort`, check mux log, firewall |
| Preferred port in use | Another process bound **3245** | `Ensure-MuxPort`; disable exclusive lease brokers on that port |
| OS shows HID, app does not after flap | Stale application HID handle | Client optional process recycle after attach |
| Upstream attach fails | usbipd not bound / not on 3240 | `usbipd list`, bind, restart usbipd |
| Two clients fight for exclusive import | Connecting to **3240** instead of mux | Point clients at mux pool, not usbipd |

---

## Coexistence rules

- Do **not** expose raw **3240** to the same clients that should go through the mux.
- Do **not** run another USB/IP front-end on the preferred mux port.
- Optional vendor GUIs for USB/IP hosting are **not required** for this lab path.

---

## Related guides

- [Architecture](ARCHITECTURE_EN.md)
- [Lab setup](LAB_SETUP_EN.md)
- [Port pool](PORT_POOL_EN.md)
- [Security](../SECURITY.md)
