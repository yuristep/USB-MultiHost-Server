# 🔌 OSS Multi-Host Server

🌐 **Language:** **English** | [Русский](README_RU.md)

**v1.1.0** | Companion: [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client) | Upstream device host: [usbipd-win](https://github.com/dorssel/usbipd-win) | [📖 User Manual](docs/USAGE_EN.md)

> **USB/IP fan-out mux** for a **usb-device-farm**: keep **one** physical attach through `usbipd-win`, then fan URB traffic to **N** downstream USB/IP clients on a front-end TCP port.

Validated on **USB HID** license dongles (vendor-class HID). Application behaviour stays vendor-specific; the mux only forwards USB/IP traffic. Scope is a reusable HID multi-host path—not a product-specific integration.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-lightgrey?style=flat-square&logo=windows)](#-requirements)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white)](#-requirements)
[![Docs](https://img.shields.io/badge/docs-EN%20%7C%20RU-0ea5e9?style=flat-square)](docs/USAGE_EN.md)
[![Security](https://img.shields.io/badge/Security-Policy-10b981?style=flat-square&logo=shield&logoColor=white)](SECURITY.md)

---

## 📦 Which repository do I need?

| Repository | Role | Where to install |
| :--- | :--- | :--- |
| **OSS Multi-Host Server** *(this repo)* | USB/IP **mux** + optional telemetry hub + port hardening | On the **Windows PC where the USB HID device is plugged in** (alongside `usbipd-win`) |
| **[OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client)** | Port-pool discovery, `usbipw` attach helpers, optional telemetry agent | On each **consumer Windows host** that should see the shared HID device |
| **[usbipd-win](https://github.com/dorssel/usbipd-win)** | Upstream USB/IP device host (stock) | Same machine as the Server mux; listens on **TCP 3240** |

---

## 🧭 Project focus

OSS Multi-Host is a **USB/IP fan-out mux** for building a small **usb-device-farm**: a single upstream IMPORT to `usbipd-win`, with userspace URB fan-out to multiple clients on a trusted LAN.

Engineering effort centers on:

- reproducible Windows host/client scripts;
- a discoverable **listen port pool** (prefer **3245**);
- optional health / telemetry hooks;
- anonymized documentation suitable for public GitHub packages.

---

## 🔬 Research motivation

Typical USB/IP deployments on Windows use:

1. **`usbipd-win`** (or an equivalent device host) on the machine with the physical USB device;
2. a **Windows USB/IP client** (`usbipw` / VHCI) on each consumer host.

In that model a bound device is normally **imported by one client at a time**. Running the same HID license dongle on several hosts in parallel is therefore not available “out of the box”: you either move the exclusive attach between machines or add a higher-level time-slice / lease broker (still one active owner at the USB/IP layer).

Many USB-over-IP desktop suites follow the same **one client session ↔ one exported device** constraint when sharing a physical dongle. Those operational limits—exclusive ownership, session hand-off, and no native multi-import fan-out—motivated this laboratory study of a **mux** that keeps one upstream IMPORT and multiplexes URB traffic to several protocol-compatible clients.

**Scope:** HID multi-host fan-out / usb-device-farm on a trusted network. **Out of scope:** Internet exposure, product-specific application stacks, commercial brand comparisons, or publishing site serial numbers.

---

## ✨ Key features

- 🔌 **URB-level mux** — `max_clients_per_device` fan-out on shared busids
- 📡 **Listen port pool** — prefer **3245**, fallback **3248 / 3249**; clients discover via USB/IP `DEVLIST`
- 🛡️ **Bind hardening** — `Ensure-MuxPort` if another process holds the preferred port
- 📊 **Optional telemetry hub** — TCP **3247** (length-prefixed JSON)
- 🩺 **Optional port / health watchdogs**
- 🧱 **Stock `usbipd-win` on :3240** as upstream only (mux fronts the LAN)

---

## 🏗️ Architecture

```
Clients (usbipw) ──TCP 3245──► OSS mux ──TCP 3240──► usbipd-win ──► USB HID
                                     │
                                     └── TCP 3247 telemetry (optional)
```

| Port | Role |
|------|------|
| **3240** | `usbipd-win` upstream (prefer not exposing to untrusted clients when mux fronts the LAN) |
| **3245** | Mux preferred client port |
| **3248 / 3249** | Mux fallback |
| **3247** | Telemetry hub (optional) |

Details: [Architecture](docs/ARCHITECTURE_EN.md) · [Port pool](docs/PORT_POOL_EN.md)

---

## 📦 Installation

### External binaries

| Need | Where to get | How to install |
| :--- | :--- | :--- |
| **usbipd-win** (`usbipd.exe`, **:3240**) | **Bundled** pin **5.3.0** in `vendor\` (GPL-3.0) after `vendor\Fetch-Vendor.ps1`, or [Releases](https://github.com/dorssel/usbipd-win/releases) / `winget install usbipd` | `Install-FromRepo.ps1` runs `Install-UsbipdWin.ps1` (silent MSI) unless `-SkipVendorDeps`. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). |
| **Python 3.10+** | [python.org Windows](https://www.python.org/downloads/windows/) · `winget install Python.Python.3.12` · or embed under deploy `python\` | System PATH or embed (see [`portable/README.md`](portable/README.md)). Stdlib only. |

Consumer hosts need a USB/IP **client** from [OSS Multi-Host Client](https://github.com/yuristep/OSS-MultiHost-Client) (bundles **usbip-win2** / `usbip.exe`) — not usbipd-win.

### Option 1: From repository tree

1. Ensure **Python** is available; for offline usbipd: `.\vendor\Fetch-Vendor.ps1`.
2. Elevated: `installer\Install-FromRepo.ps1` (default `C:\ProgramData\OSS-MultiHost-Server\`) — installs usbipd-win from `vendor\` when present.
3. Edit `config.json` / `ports.json` (**busids** / host IP; no serials in git).

### Option 2: Release ZIP

1. Maintainers: `.\vendor\Fetch-Vendor.ps1` then `.\scripts\Publish-Release.ps1` (includes MSI).
2. Download `OSS-MultiHost-Server_vX.Y.Z.zip`, verify `SHA256SUMS.txt`.
3. Extract; elevated `installer\Install-FromRepo.ps1` (Python still required separately).

---

## 🚀 Quick start

1. Bind devices: `usbipd bind --busid <id>` (and keep `usbipd` listening on **3240**).
2. Elevated: `Ensure-MuxPort.ps1`, then start `mux.py` (or `Start-Mux.bat`).
3. On consumer hosts, install **OSS Multi-Host Client** and attach:

```powershell
cd C:\ProgramData\OSS-MultiHost-Client
.\Connect-MuxKeys.ps1 -Server 192.168.1.10 -Busids 1-6,2-1
```

Full walkthrough: [Lab setup](docs/LAB_SETUP_EN.md) · [User manual](docs/USAGE_EN.md)

---

## 🆕 What's new in v1.1.0

- Bundled **usbipd-win 5.3.0** vendor MSI + silent install from `Install-FromRepo.ps1`
- EP0 serialize for multi-client HID stability; example shared busid pair
- Third-party notices (GPL-3.0 aggregation)

See [CHANGELOG.md](CHANGELOG.md).

---

## 🧪 Lab notes

- After a mux restart, some applications keep a **stale HID handle**: the OS shows the device, the app does not. Client helpers can optionally restart a configured process list after re-attach.
- Exclusive lease / time-slice brokers that bind the **same client port** as the mux must stay off in this design.
- Do not commit secrets, tokens, or site-specific inventories.

---

## 📚 Documentation

| Guide | Description | Language |
|---|---|---|
| **[User Manual](docs/USAGE_EN.md)** | Install, start, attach, troubleshooting | [English](docs/USAGE_EN.md) · [Русский](docs/USAGE_RU.md) |
| **[Architecture](docs/ARCHITECTURE_EN.md)** | Data path, coexistence, ports | [English](docs/ARCHITECTURE_EN.md) · [Русский](docs/ARCHITECTURE_RU.md) |
| **[Lab Setup](docs/LAB_SETUP_EN.md)** | Example topology for validation | [English](docs/LAB_SETUP_EN.md) · [Русский](docs/LAB_SETUP_RU.md) |
| **[Port Pool](docs/PORT_POOL_EN.md)** | Discovery, Ensure-MuxPort, watchdogs | [English](docs/PORT_POOL_EN.md) · [Русский](docs/PORT_POOL_RU.md) |
| **[Telemetry](docs/TELEMETRY_EN.md)** | Optional hub protocol | [English](docs/TELEMETRY_EN.md) · [Русский](docs/TELEMETRY_RU.md) |
| **[Security Policy](SECURITY.md)** | Reporting & hardening checklist | [English](SECURITY.md) · [Русский](SECURITY_RU.md) |

---

## ✅ Requirements

- Windows 10/11 x64
- Administrator for bind / scheduled tasks / firewall
- [usbipd-win](https://github.com/dorssel/usbipd-win) on TCP **3240** (obtain/install as in the table above)
- Python 3.10+ (stdlib) or embeddable runtime under `python\` (obtain/install as in the table above)

---

## 📁 Repository layout

```
src/usbip_multihost/   # mux core + telemetry hub
config/                # example JSON (no site secrets)
installer/             # install / ensure / start scripts
scripts/               # watchdogs, release zip
docs/                  # EN + RU manuals (anonymized)
portable/              # optional embed runtime notes
```

---

## 🙏 Credits

| | |
|--|--|
| **Maintainer** | YURI STEP ([GitHub](https://github.com/yuristep) · [Telegram](https://t.me/Piligrim1204) · `sun@1o.ru`) |
| [usbipd-win](https://github.com/dorssel/usbipd-win) | Windows USB/IP device host used as upstream |
| [USB/IP](https://www.kernel.org/doc/html/latest/usb/usbip_protocol.html) | Protocol / URB model |
| Community USB/IP Windows clients (`usbipw` / VHCI) | Consumer-side attach |

Documentation structure inspired by public open-source USB/IP client manuals (language switcher, role tables, guide index).

---

## 📄 License

MIT — see [LICENSE](LICENSE).
