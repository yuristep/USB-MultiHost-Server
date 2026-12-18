# Shared port discovery for OSS Multi-Host mux.
# Dot-source: . .\PortDiscovery.ps1

function Get-UsbipPortConfig {
  param(
    [string]$Path = $(Join-Path $PSScriptRoot 'ports.json')
  )
  if (-not (Test-Path $Path)) {
    return [pscustomobject]@{
      mux_host         = '192.168.1.10'
      mux_ports        = @(3245, 3248, 3249)
      telemetry_port   = 3247
      probe_timeout_ms = 900
      usbipw           = 'C:\Program Files\USBIP-Client\usbipw.exe'
      hid_instance_re  = 'VID_'
      recycle_processes = @()
      competing_task_name = ''
    }
  }
  return Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}

function Write-TelemetryLocalEvent {
  param(
    [string]$Kind,
    [hashtable]$Payload,
    [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server'
  )
  $telDir = Join-Path $InstallDir 'telemetry'
  if (-not (Test-Path $telDir)) { return }
  $evt = @{
    type    = 'event'
    ts      = (Get-Date).ToString('o')
    host    = $env:COMPUTERNAME
    role    = 'mux'
    seq     = [int](Get-Random -Maximum 2000000000)
    kind    = $Kind
    payload = $Payload
  } | ConvertTo-Json -Compress -Depth 6
  Add-Content -Path (Join-Path $telDir 'events.jsonl') -Value $evt -Encoding UTF8
}

function Get-PortListenerPid {
  param([int]$Port)
  $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
  if ($c) { return [int]$c.OwningProcess }
  return $null
}

function Test-IsMuxPythonPid {
  param([int]$OwningPid)
  if ($OwningPid -le 0) { return $false }
  $p = Get-CimInstance Win32_Process -Filter "ProcessId=$OwningPid" -ErrorAction SilentlyContinue
  if (-not $p) { return $false }
  $cmd = [string]$p.CommandLine
  $name = [string]$p.Name
  return ($name -match 'python' -and $cmd -match 'mux\.py')
}

function Clear-ForeignMuxPort {
  <#
    Report (and optionally stop) a non-mux listener on a mux pool port.
    Kill requires -Force — safe default for OSS installs.
  #>
  param(
    [int]$Port,
    [switch]$Force,
    [switch]$KillBrokerTask,
    [string]$InstallDir = 'C:\ProgramData\OSS-MultiHost-Server'
  )
  if ($KillBrokerTask) {
    $cfg = Get-UsbipPortConfig
    $tn = [string]$cfg.competing_task_name
    if ($tn) {
      if ($Force) {
        Disable-ScheduledTask -TaskName $tn -ErrorAction SilentlyContinue | Out-Null
        Stop-ScheduledTask -TaskName $tn -ErrorAction SilentlyContinue
      } else {
        Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
          port = $Port; task = $tn; action = 'report_only_use_Force'
        } -InstallDir $InstallDir
      }
    }
  }
  $owningPid = Get-PortListenerPid -Port $Port
  if (-not $owningPid) { return $true }
  if (Test-IsMuxPythonPid -OwningPid $owningPid) { return $true }
  $proc = Get-Process -Id $owningPid -ErrorAction SilentlyContinue
  $pname = if ($proc) { $proc.ProcessName } else { '?' }
  if (-not $Force) {
    Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
      port = $Port; pid = $owningPid; process = $pname; action = 'report_only_use_Force'
    } -InstallDir $InstallDir
    Write-Warning "Port $Port held by $pname pid=$owningPid — pass -Force to stop it"
    return $false
  }
  Write-TelemetryLocalEvent -Kind 'port_conflict' -Payload @{
    port = $Port; pid = $owningPid; process = $pname; action = 'stop'
  } -InstallDir $InstallDir
  Stop-Process -Id $owningPid -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 1
  $left = Get-PortListenerPid -Port $Port
  if (-not $left) {
    Write-TelemetryLocalEvent -Kind 'port_cleared' -Payload @{
      port = $Port; was_pid = $owningPid; process = $pname
    } -InstallDir $InstallDir
    return $true
  }
  return $false
}

function Select-FirstFreeListenPort {
  param(
    [int[]]$Ports,
    [int]$Preferred = 0
  )
  $ordered = @()
  if ($Preferred -gt 0 -and ($Ports -contains $Preferred)) {
    $ordered += $Preferred
    $ordered += @($Ports | Where-Object { $_ -ne $Preferred })
  } else {
    $ordered = @($Ports)
  }
  foreach ($p in $ordered) {
    $owningPid = Get-PortListenerPid -Port $p
    if (-not $owningPid) { return $p }
    if (Test-IsMuxPythonPid -OwningPid $owningPid) { return $p }
  }
  return $null
}

function Save-MuxListenPort {
  param(
    [int]$Port,
    [string]$Path = 'C:\ProgramData\OSS-MultiHost-Server\listen_port.state.json'
  )
  $obj = @{
    listen_port = $Port
    updated     = (Get-Date).ToString('o')
    host        = $env:COMPUTERNAME
  }
  $dir = Split-Path $Path -Parent
  if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
  ($obj | ConvertTo-Json) | Set-Content -LiteralPath $Path -Encoding UTF8
}

function Get-CachedMuxPort {
  param(
    [string]$Path
  )
  if (-not (Test-Path $Path)) { return $null }
  try {
    $o = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($o.listen_port) { return [int]$o.listen_port }
    if ($o.port) { return [int]$o.port }
  } catch {}
  return $null
}

function Test-MuxDevlistTcp {
  param(
    [string]$Server,
    [int]$Port,
    [int]$TimeoutMs = 900,
    [string[]]$RequireBusids = @('1-6', '2-1')
  )
  # USB/IP OP_REQ_DEVLIST: version=0x0111 cmd=0x8005 status=0
  $req = [byte[]](0x01, 0x11, 0x80, 0x05, 0x00, 0x00, 0x00, 0x00)
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $iar = $client.BeginConnect($Server, $Port, $null, $null)
    if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) { return $false }
    $client.EndConnect($iar)
    $stream = $client.GetStream()
    $stream.ReadTimeout = $TimeoutMs
    $stream.WriteTimeout = $TimeoutMs
    $stream.Write($req, 0, $req.Length)
    $ms = New-Object System.IO.MemoryStream
    $buf = New-Object byte[] 8192
    $deadline = [Environment]::TickCount + $TimeoutMs
    do {
      if (-not $stream.DataAvailable -and $ms.Length -gt 0) { break }
      $n = $stream.Read($buf, 0, $buf.Length)
      if ($n -le 0) { break }
      $ms.Write($buf, 0, $n)
      if ($ms.Length -ge 12 -and -not $stream.DataAvailable) { Start-Sleep -Milliseconds 30 }
    } while ([Environment]::TickCount -lt $deadline -and $ms.Length -lt 65536)
    $data = $ms.ToArray()
    if ($data.Length -lt 12) { return $false }
    if ($data[0] -ne 0x01 -or $data[1] -ne 0x11) { return $false }
    if ($data[2] -ne 0x00 -or $data[3] -ne 0x05) { return $false }
    if ($data[4] -ne 0 -or $data[5] -ne 0 -or $data[6] -ne 0 -or $data[7] -ne 0) { return $false }
    $txt = [Text.Encoding]::ASCII.GetString($data)
    if (-not $RequireBusids -or $RequireBusids.Count -eq 0) { return $true }
    foreach ($b in $RequireBusids) {
      if ($txt.IndexOf($b) -lt 0) { return $false }
    }
    return $true
  } catch {
    return $false
  } finally {
    try { $client.Close() } catch {}
  }
}

function Test-MuxDevlistProbe {
  param(
    [string]$Server,
    [int]$Port,
    [string]$Usbipw = '',
    [string[]]$RequireBusids = @('1-6', '2-1')
  )
  if (-not $Usbipw) {
    $cfg = Get-UsbipPortConfig
    $Usbipw = [string]$cfg.usbipw
  }
  if ($Usbipw -and (Test-Path $Usbipw)) {
    $list = & $Usbipw -t $Port list -r $Server 2>&1 | Out-String
    if ($list -match 'Incompatible USB/IP') { return $false }
    $ok = $true
    foreach ($b in $RequireBusids) {
      if ($list -notmatch [regex]::Escape($b)) { $ok = $false }
    }
    if ($ok) { return $true }
  }
  return (Test-MuxDevlistTcp -Server $Server -Port $Port -RequireBusids $RequireBusids)
}

function Resolve-MuxPort {
  param(
    [string]$Server = '',
    [int[]]$Ports = @(),
    [string]$CachePath = '',
    [string]$Usbipw = '',
    [string[]]$RequireBusids = @('1-6', '2-1'),
    [int]$Retries = 1
  )
  $cfg = Get-UsbipPortConfig
  if (-not $Server) { $Server = [string]$cfg.mux_host }
  if (-not $Ports -or $Ports.Count -eq 0) { $Ports = @($cfg.mux_ports) }
  if (-not $Usbipw) { $Usbipw = [string]$cfg.usbipw }
  if (-not $CachePath) {
    $CachePath = Join-Path $env:ProgramData 'OSS-MultiHost-Client\mux_port_cache.json'
  }

  $ordered = New-Object System.Collections.Generic.List[int]
  $cached = Get-CachedMuxPort -Path $CachePath
  if ($cached -and ($Ports -contains $cached)) { $ordered.Add($cached) | Out-Null }
  foreach ($p in $Ports) {
    if (-not $ordered.Contains($p)) { $ordered.Add($p) | Out-Null }
  }

  for ($r = 0; $r -lt [Math]::Max(1, $Retries); $r++) {
    foreach ($p in $ordered) {
      if (Test-MuxDevlistProbe -Server $Server -Port $p -Usbipw $Usbipw -RequireBusids $RequireBusids) {
        $dir = Split-Path $CachePath -Parent
        if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
        (@{ port = $p; listen_port = $p; server = $Server; updated = (Get-Date).ToString('o') } |
          ConvertTo-Json) | Set-Content -LiteralPath $CachePath -Encoding UTF8
        return $p
      }
    }
    if ($r -lt $Retries - 1) { Start-Sleep -Seconds 3 }
  }
  return $null
}

function Wait-HidDeviceOk {
  param(
    [int]$TimeoutSec = 60,
    [int]$MinOk = 1,
    [string]$InstanceRegex = ''
  )
  if (-not $InstanceRegex) {
    $cfg = Get-UsbipPortConfig
    $InstanceRegex = [string]$cfg.hid_instance_re
    if (-not $InstanceRegex) { $InstanceRegex = 'VID_' }
  }
  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  do {
    $ok = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
      Where-Object { $_.InstanceId -match $InstanceRegex -and $_.Status -eq 'OK' }).Count
    if ($ok -ge $MinOk) { return $true }
    Start-Sleep -Seconds 2
  } while ((Get-Date) -lt $deadline)
  return $false
}

function Restart-AppAfterUsbReattach {
  <#
    After USB/IP re-attach, some apps keep a stale HID handle while PnP already shows OK.
    Recycle process names listed in ports.json → recycle_processes (exe basenames without .exe).
  #>
  param(
    [scriptblock]$Log = { param($m) Write-Host $m },
    [switch]$Force
  )
  $cfg = Get-UsbipPortConfig
  $names = @($cfg.recycle_processes)
  if (-not $names -or $names.Count -eq 0) {
    & $Log 'recycle_processes empty — skip app recycle'
    return
  }
  $running = @()
  foreach ($n in $names) {
    $running += @(Get-Process -Name $n -ErrorAction SilentlyContinue)
  }
  if ($running.Count -eq 0 -and -not $Force) {
    & $Log 'target processes not running — skip recycle (boot path)'
    return
  }

  $workdir = [string]$cfg.recycle_workdir
  if (-not $workdir -and $running.Count -gt 0 -and $running[0].Path) {
    $workdir = Split-Path $running[0].Path -Parent
  }

  & $Log ("Recycling processes: " + ($names -join ', '))
  foreach ($n in $names) {
    Get-Process -Name $n -ErrorAction SilentlyContinue | ForEach-Object {
      try {
        Stop-Process -Id $_.Id -Force -ErrorAction Stop
        & $Log "Stopped $n pid=$($_.Id)"
      } catch {
        & $Log "Stop $n fail: $($_.Exception.Message)"
      }
    }
  }
  Start-Sleep -Seconds 4
  if (-not $workdir) {
    & $Log 'WARN: recycle_workdir unknown — processes stopped but not restarted'
    return
  }
  foreach ($n in $names) {
    $exe = Join-Path $workdir ($n + '.exe')
    if (Test-Path $exe) {
      Start-Process -FilePath $exe -WorkingDirectory $workdir
      & $Log "Started $exe"
      Start-Sleep -Seconds 2
    }
  }
}
