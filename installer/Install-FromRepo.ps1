#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Copy OSS Multi-Host Server tree into ProgramData, seed configs, optionally install usbipd-win from vendor\.
#>
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [string]$RepoRoot = '',
  [switch]$SkipVendorDeps,
  [switch]$ForceVendorInstall
)

$ErrorActionPreference = 'Stop'
if (-not $RepoRoot) { $RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
if (-not (Test-Path (Join-Path $RepoRoot 'src\usbip_multihost\mux.py'))) {
  $RepoRoot = Split-Path $PSScriptRoot -Parent
}

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null

# Flat layout expected by Start-Mux.bat / PYTHONPATH
Copy-Item (Join-Path $RepoRoot 'src\usbip_multihost\*') $InstallDir -Force
Copy-Item (Join-Path $RepoRoot 'installer\*') $InstallDir -Force
Copy-Item (Join-Path $RepoRoot 'scripts\*') $InstallDir -Force -EA SilentlyContinue

$vendorSrc = Join-Path $RepoRoot 'vendor'
$vendorDst = Join-Path $InstallDir 'vendor'
if (Test-Path $vendorSrc) {
  New-Item -ItemType Directory -Force -Path $vendorDst | Out-Null
  Copy-Item (Join-Path $vendorSrc '*') $vendorDst -Recurse -Force
}

$cfg = Join-Path $InstallDir 'config.json'
$ports = Join-Path $InstallDir 'ports.json'
if (-not (Test-Path $cfg)) {
  Copy-Item (Join-Path $RepoRoot 'config\config.example.json') $cfg
}
if (-not (Test-Path $ports)) {
  Copy-Item (Join-Path $RepoRoot 'config\ports.example.json') $ports
}

if (-not $SkipVendorDeps) {
  $installUsbipd = Join-Path $InstallDir 'Install-UsbipdWin.ps1'
  if (-not (Test-Path $installUsbipd)) {
    $installUsbipd = Join-Path $PSScriptRoot 'Install-UsbipdWin.ps1'
  }
  if (Test-Path $installUsbipd) {
    $args = @{ VendorDir = $vendorDst; SkipIfPresent = (-not $ForceVendorInstall) }
    if (-not (Test-Path $vendorDst)) { $args.Remove('VendorDir') }
    & $installUsbipd @args
  }
}

Write-Host "Installed to $InstallDir"
Write-Host "Edit config.json / ports.json, then run Ensure-MuxPort.ps1 and Start-Mux.bat / Install-Mux.ps1"
Write-Host "Third-party notices: THIRD_PARTY_NOTICES.md (usbipd-win GPL-3.0)"
