# Vendor dependencies (Server)

Pinned **usbipd-win** MSI for offline / release-bundle installs.

| Component | License | Redistribution |
|-----------|---------|----------------|
| [usbipd-win](https://github.com/dorssel/usbipd-win) | **GPL-3.0-only** | Allowed as mere aggregation with this MIT package. Ship `THIRD_PARTY_NOTICES.md` + GPL text; source remains at the upstream GitHub repo. |

## Fetch (maintainers)

```powershell
.\vendor\Fetch-Vendor.ps1
```

Downloads `usbipd-win_5.3.0_x64.msi` and verifies SHA-256 from `versions.json`.  
`*.msi` / `*.exe` are gitignored — include them in release ZIPs via `Publish-Release.ps1` after fetch.

## Install (operators)

`Install-FromRepo.ps1` copies `vendor\` and runs `Install-UsbipdWin.ps1` unless `-SkipVendorDeps`.
