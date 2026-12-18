#Requires -RunAsAdministrator
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [string]$Token = '',
  [string]$PythonExe = '',
  [string]$RemoteAddress = 'LocalSubnet'
)

$ErrorActionPreference = 'Stop'
$tel = Join-Path $InstallDir 'telemetry'
New-Item -ItemType Directory -Force -Path $tel | Out-Null

if (-not $Token) {
  $Token = -join ((48..57 + 97..102) | Get-Random -Count 32 | ForEach-Object { [char]$_ })
}
Set-Content -Path (Join-Path $tel 'telemetry_token.txt') -Value $Token -Encoding ASCII -NoNewline

foreach ($rule in @(
  @{ Name = 'OSS Multi-Host Telemetry Hub 3247'; Port = 3247 },
  @{ Name = 'OSS Multi-Host Mux 3245'; Port = 3245 },
  @{ Name = 'OSS Multi-Host Mux 3248'; Port = 3248 },
  @{ Name = 'OSS Multi-Host Mux 3249'; Port = 3249 }
)) {
  Get-NetFirewallRule -DisplayName $rule.Name -EA SilentlyContinue | Remove-NetFirewallRule
  New-NetFirewallRule -DisplayName $rule.Name -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $rule.Port -RemoteAddress $RemoteAddress -Profile Any | Out-Null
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
  throw "Python not found. Install Python, place embed under $InstallDir\python\, or pass -PythonExe"
}

$bat = @"
@echo off
set PYTHONPATH=$InstallDir
cd /d $InstallDir
"$PythonExe" -u -B telemetry_hub.py --data-dir "$tel" --token-file "$tel\telemetry_token.txt" --mux-log "$InstallDir\mux_run.log" -v >> "$tel\hub.log" 2>&1
"@
Set-Content (Join-Path $InstallDir 'Start-TelemetryHub.bat') -Value $bat -Encoding ASCII

$taskName = 'OSS Multi-Host Telemetry Hub'
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -EA SilentlyContinue
$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"$InstallDir\Start-TelemetryHub.bat`""
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'telemetry_hub\.py' } | ForEach-Object {
  Stop-Process -Id $_.ProcessId -Force -EA SilentlyContinue
}
Start-Sleep 1
Start-ScheduledTask -TaskName $taskName
Write-Host "Telemetry hub installed. Token in $tel\telemetry_token.txt (Python=$PythonExe)"
