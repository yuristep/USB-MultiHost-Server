#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Watchdog: ensure a mux USB/IP endpoint answers in the port pool; restart if missing.
#>
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server'
)

$ErrorActionPreference = 'Continue'
. (Join-Path $InstallDir 'PortDiscovery.ps1')

$cfg = Get-UsbipPortConfig -Path (Join-Path $InstallDir 'ports.json')
$server = '127.0.0.1'
$ports = @($cfg.mux_ports)
$usbipw = [string]$cfg.usbipw
if (-not $usbipw) { $usbipw = 'C:\Program Files\USBIP-Client\usbipw.exe' }
$log = Join-Path $InstallDir 'mux_port_watch.log'

function WLog([string]$m) {
  Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format o), $m)
}

$okPort = $null
$statePath = Join-Path $InstallDir 'listen_port.state.json'
$cached = Get-CachedMuxPort -Path $statePath
$ordered = @()
if ($cached) { $ordered += $cached }
foreach ($p in $ports) { if ($ordered -notcontains $p) { $ordered += $p } }

# Fast path: preferred/cached port owned by mux.py
foreach ($p in $ordered) {
  $owningPid = Get-PortListenerPid -Port $p
  if ($owningPid -and (Test-IsMuxPythonPid -OwningPid $owningPid)) {
    if (Test-MuxDevlistTcp -Server $server -Port $p -RequireBusids @('1-6', '2-1')) {
      $okPort = $p
      break
    }
    # mux process present but DEVLIST failed once - still treat as up if listen holds
    WLog "WARN DEVLIST fail on :$p but mux.py listens - skip restart"
    $okPort = $p
    break
  }
}

if (-not $okPort) {
  foreach ($p in $ordered) {
    if (Test-MuxDevlistProbe -Server $server -Port $p -Usbipw $usbipw -RequireBusids @('1-6', '2-1')) {
      $okPort = $p
      break
    }
  }
}

if ($okPort) {
  Save-MuxListenPort -Port $okPort -Path $statePath
  WLog "OK mux DEVLIST on :$okPort"
  exit 0
}

WLog "WARN no mux DEVLIST in pool $($ports -join ',') - Ensure + restart"
Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
  action = 'watchdog_restart'; pool = $ports
} -InstallDir $InstallDir

& (Join-Path $InstallDir 'Ensure-MuxPort.ps1') -InstallDir $InstallDir -Force
Stop-ScheduledTask -TaskName 'OSS Multi-Host Mux' -ErrorAction SilentlyContinue
Stop-ScheduledTask -TaskName 'USBIP MultiHost Mux' -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'mux\.py' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
Start-ScheduledTask -TaskName 'OSS Multi-Host Mux' -ErrorAction SilentlyContinue
Start-ScheduledTask -TaskName 'USBIP MultiHost Mux' -ErrorAction SilentlyContinue
WLog "Restarted mux scheduled task"
exit 1
