#Requires -RunAsAdministrator
param(
  [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server',
  [Parameter(Mandatory = $true)][string]$HostPassword,
  [string]$UserName = 'Administrator',
  [string]$RemoteAddress = 'LocalSubnet'
)

$ErrorActionPreference = 'Stop'

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
foreach ($f in @(
    'PortDiscovery.ps1', 'Ensure-MuxPort.ps1', 'Watch-MuxPort.ps1', 'Bind-FromConfig.ps1',
    'ports.json', 'Start-Mux.bat'
  )) {
  $src = Join-Path $PSScriptRoot $f
  $dst = Join-Path $InstallDir $f
  if ((Test-Path $src) -and ([IO.Path]::GetFullPath($src) -ne [IO.Path]::GetFullPath($dst))) {
    Copy-Item -Force $src $dst
  }
}

foreach ($port in @(3245, 3248, 3249)) {
  $name = "OSS Multi-Host Mux (TCP $port)"
  Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule -ErrorAction SilentlyContinue
  New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $port -RemoteAddress $RemoteAddress -Profile Any | Out-Null
}

$taskName = 'OSS Multi-Host Mux'
$bat = Join-Path $InstallDir 'Start-Mux.bat'
$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"$bat`""
$trigger = New-ScheduledTaskTrigger -AtStartup
$trigger.Delay = 'PT45S'
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -User $UserName -Password $HostPassword -RunLevel Highest -Settings $settings -Force | Out-Null

$watchName = 'OSS Multi-Host Mux Port Watch'
$ps1 = Join-Path $InstallDir 'Watch-MuxPort.ps1'
Unregister-ScheduledTask -TaskName $watchName -Confirm:$false -ErrorAction SilentlyContinue
$wAction = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$ps1`""
$wTrigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1)) -RepetitionInterval (New-TimeSpan -Minutes 2) -RepetitionDuration (New-TimeSpan -Days 9999)
Register-ScheduledTask -TaskName $watchName -Action $wAction -Trigger $wTrigger -User $UserName -Password $HostPassword -RunLevel Highest -Settings $settings -Force | Out-Null

Write-Host "Installed mux AtStartup+delay and port watch. Edit ports.json / config.json before first run."
