#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Copy OSS Multi-Host Server tree into ProgramData and seed example configs.
#>
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [string]$RepoRoot = ''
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

$cfg = Join-Path $InstallDir 'config.json'
$ports = Join-Path $InstallDir 'ports.json'
if (-not (Test-Path $cfg)) {
  Copy-Item (Join-Path $RepoRoot 'config\config.example.json') $cfg
}
if (-not (Test-Path $ports)) {
  Copy-Item (Join-Path $RepoRoot 'config\ports.example.json') $ports
}

Write-Host "Installed to $InstallDir"
Write-Host "Edit config.json / ports.json, then run Ensure-MuxPort.ps1 and Start-Mux.bat / Install-Mux.ps1"
