#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Register OSS Multi-Host mux as a startup scheduled task (after Install-FromRepo).
#>
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [string]$PythonExe = '',
  [string]$RemoteAddress = 'LocalSubnet'
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path (Join-Path $InstallDir 'mux.py'))) {
  throw "mux.py missing in $InstallDir — run Install-FromRepo.ps1 first"
}
if (-not (Test-Path (Join-Path $InstallDir 'config.json'))) {
  throw "config.json missing in $InstallDir — copy config.example.json and edit busids"
}

if (-not $PythonExe) {
  $embed = Join-Path $InstallDir 'python\python.exe'
  $candidates = @(
    $embed,
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
    (Join-Path ${env:ProgramFiles} 'Python312\python.exe'),
    'C:\Python312\python.exe'
  )
  foreach ($c in $candidates) {
    if ($c -and (Test-Path $c)) { $PythonExe = $c; break }
  }
  if (-not $PythonExe) {
    $cmd = Get-Command python.exe -EA SilentlyContinue
    if ($cmd) { $PythonExe = $cmd.Source }
  }
}
if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
  throw "Python 3.10+ not found. Install Python, place embed under $InstallDir\python\, or pass -PythonExe"
}

foreach ($port in @(3245, 3248, 3249)) {
  $name = "OSS Multi-Host Mux (TCP $port)"
  Get-NetFirewallRule -DisplayName $name -EA SilentlyContinue | Remove-NetFirewallRule -EA SilentlyContinue
  New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $port -RemoteAddress $RemoteAddress -Profile Any | Out-Null
}

$taskName = 'OSS Multi-Host Mux'
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
# Prefer Start-Mux.bat (Ensure-MuxPort + Bind-FromConfig + mux.py)
$bat = Join-Path $InstallDir 'Start-Mux.bat'
if (Test-Path $bat) {
  $action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"$bat`""
} else {
  $action = New-ScheduledTaskAction -Execute $PythonExe `
    -Argument "`"$InstallDir\mux.py`" --config `"$InstallDir\config.json`" -v" `
    -WorkingDirectory $InstallDir
}
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
  -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Installed $InstallDir"
Write-Host "Task: $taskName (Python=$PythonExe)"
Write-Host "Start: Start-ScheduledTask -TaskName '$taskName'"
