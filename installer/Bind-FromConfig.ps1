#Requires -Version 5.1
<#
.SYNOPSIS
  Bind usbipd busids listed in mux config.json (single source of truth).
#>
param(
  [string]$Config = '',
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server'
)

$ErrorActionPreference = 'Continue'
if (-not $Config) {
  $Config = Join-Path $InstallDir 'config.json'
}
if (-not (Test-Path -LiteralPath $Config)) {
  Write-Error "config not found: $Config"
  exit 2
}

$j = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$devices = @($j.devices)
if (-not $devices -or $devices.Count -eq 0) {
  Write-Error "config.devices empty"
  exit 2
}

$usbipd = Get-Command usbipd.exe -ErrorAction SilentlyContinue
if (-not $usbipd) {
  Write-Error "usbipd.exe not on PATH"
  exit 2
}

foreach ($d in $devices) {
  $busid = [string]$d.busid
  if (-not $busid) { continue }
  & usbipd.exe bind --busid $busid --force 2>$null | Out-Null
  Write-Host "bound $busid"
}
