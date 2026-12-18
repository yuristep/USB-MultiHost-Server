#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Pick a free mux listen port from the pool; optionally clear foreign listeners with -Force.
#>
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [switch]$RestartMux,
  [switch]$Force
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'PortDiscovery.ps1')

$cfg = Get-UsbipPortConfig -Path (Join-Path $InstallDir 'ports.json')
if (-not (Test-Path (Join-Path $InstallDir 'ports.json'))) {
  $cfg = Get-UsbipPortConfig -Path (Join-Path $PSScriptRoot 'ports.json')
}
$ports = @($cfg.mux_ports)
$preferred = [int]$ports[0]

$null = Clear-ForeignMuxPort -Port $preferred -KillBrokerTask -Force:$Force -InstallDir $InstallDir

foreach ($p in $ports) {
  if ($p -eq $preferred) { continue }
  $owningPid = Get-PortListenerPid -Port $p
  if ($owningPid -and -not (Test-IsMuxPythonPid -OwningPid $owningPid)) {
    $proc = Get-Process -Id $owningPid -ErrorAction SilentlyContinue
    $pname = if ($proc) { $proc.ProcessName } else { '?' }
    if ($pname -match 'powershell|pwsh') {
      if ($Force) {
        Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
          port = $p; pid = $owningPid; process = $pname; action = 'stop_fallback_clear'
        } -InstallDir $InstallDir
        Stop-Process -Id $owningPid -Force -ErrorAction SilentlyContinue
      } else {
        Write-Warning "Fallback port $p held by $pname pid=$owningPid — pass -Force to clear"
      }
    }
  }
}

$chosen = $null
for ($i = 1; $i -le 15; $i++) {
  $chosen = Select-FirstFreeListenPort -Ports $ports -Preferred $preferred
  if ($chosen) {
    $listener = Get-PortListenerPid -Port $chosen
    if ($chosen -eq $preferred -or -not $listener -or (Test-IsMuxPythonPid -OwningPid $listener)) {
      break
    }
  }
  Start-Sleep -Seconds 2
  if ($Force) {
    $null = Clear-ForeignMuxPort -Port $preferred -KillBrokerTask -Force -InstallDir $InstallDir
  }
}

if (-not $chosen) {
  Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
    ports = $ports; action = 'ensure_failed'; reason = 'no_free_port'
  } -InstallDir $InstallDir
  Write-Error "Ensure-MuxPort: no free port in $($ports -join ',') (try -Force if a foreign listener holds the preferred port)"
  exit 2
}

$statePath = Join-Path $InstallDir 'listen_port.state.json'
Save-MuxListenPort -Port $chosen -Path $statePath

$cfgPath = Join-Path $InstallDir 'config.json'
if (Test-Path $cfgPath) {
  $j = Get-Content -LiteralPath $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
  $j.listen_port = $chosen
  if (-not $j.listen_ports) {
    $j | Add-Member -NotePropertyName listen_ports -NotePropertyValue $ports -Force
  } else {
    $j.listen_ports = $ports
  }
  $json = $j | ConvertTo-Json -Depth 8
  [System.IO.File]::WriteAllText($cfgPath, $json + "`n")
}

Write-TelemetryLocalEvent -Kind 'port_bound' -Payload @{
  listen_port = $chosen
  preferred   = $preferred
  pool        = $ports
} -InstallDir $InstallDir

Write-Host "Ensure-MuxPort: listen_port=$chosen (preferred=$preferred)"

if ($RestartMux) {
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'mux\.py' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 2
  Start-ScheduledTask -TaskName 'OSS Multi-Host Mux' -ErrorAction SilentlyContinue
  Start-ScheduledTask -TaskName 'USBIP MultiHost Mux' -ErrorAction SilentlyContinue
}

exit 0
