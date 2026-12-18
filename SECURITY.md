# Security Policy

🌐 **Language:** **English** | [Русский](SECURITY_RU.md)

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.x     | Yes       |

## Reporting a vulnerability

Please open a **private** security advisory on the GitHub repository, or contact the maintainers out-of-band. Do not file public issues with exploit details.

## Threat model (lab)

This package is a **USB/IP fan-out mux** for a **usb-device-farm** on **trusted LAN** segments—not for exposure to the public Internet.

- Mux ports (**3245 / 3248 / 3249**) speak the USB/IP protocol with **no transport encryption**.
- Optional telemetry (**3247**) uses a shared token over **plaintext TCP**. Treat the token as a LAN shared secret; prefer firewall scoping (`LocalSubnet` / explicit CIDR). Token comparison uses `hmac.compare_digest`.
- `Ensure-MuxPort` reports foreign listeners by default; process kill requires **`-Force`**.

## Hardening checklist

- Firewall: allow mux ports (**3245/3248/3249**) and telemetry (**3247**) only from trusted subnets.
- Keep **usbipd :3240** unreachable from untrusted clients when mux fronts the LAN.
- Do not commit `telemetry_token.txt`, `creds/`, or host passwords.
- Disable competing listeners on the preferred mux port only when you understand the impact (`Ensure-MuxPort -Force`).
- Publish from an **orphan / scrubbed** git history — do not push lab commits that contain site inventories.
