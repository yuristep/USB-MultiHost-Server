#Requires -RunAsAdministrator
<#
.SYNOPSIS
  Ensure usbipd-win is installed (prefer bundled vendor MSI, else winget / skip if present).
#>
param(
  [string]$VendorDir = '',
  [switch]$SkipIfPresent
)

$ErrorActionPreference = 'Stop'

function Test-UsbipdPresent {
  $cmd = Get-Command usbipd.exe -EA SilentlyContinue
  if ($cmd) { return $true }
  $paths = @(
    (Join-Path ${env:ProgramFiles} 'usbipd-win\usbipd.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'usbipd-win\usbipd.exe')
  )
  foreach ($p in $paths) {
    if ($p -and (Test-Path -LiteralPath $p)) { return $true }
  }
  return $false
}

if ((Test-UsbipdPresent) -and $SkipIfPresent) {
  Write-Host 'usbipd-win already present'
  return
}

if (-not $VendorDir) {
  $candidates = @(
    (Join-Path $PSScriptRoot 'vendor'),
    (Join-Path (Split-Path $PSScriptRoot -Parent) 'vendor'),
    (Join-Path (Get-Location) 'vendor')
  )
  foreach ($c in $candidates) {
    if (Test-Path (Join-Path $c 'versions.json')) { $VendorDir = $c; break }
  }
}
if (-not $VendorDir -or -not (Test-Path $VendorDir)) {
  throw "vendor\ not found. Run vendor\Fetch-Vendor.ps1 or install usbipd via winget: winget install usbipd"
}

$manifest = Get-Content -LiteralPath (Join-Path $VendorDir 'versions.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$comp = @($manifest.components) | Where-Object { $_.id -eq 'usbipd-win' } | Select-Object -First 1
if (-not $comp) { throw 'usbipd-win entry missing in vendor\versions.json' }

$msi = Join-Path $VendorDir $comp.file
if (-not (Test-Path -LiteralPath $msi)) {
  Write-Host "Missing $msi — fetching..."
  & (Join-Path $VendorDir 'Fetch-Vendor.ps1') -VendorDir $VendorDir
}
$hash = (Get-FileHash -LiteralPath $msi -Algorithm SHA256).Hash
if ($hash -ne $comp.sha256) {
  throw "SHA256 mismatch for $($comp.file): got $hash expected $($comp.sha256)"
}

Write-Host "Installing $($comp.file) (usbipd-win $($comp.version), $($comp.license))..."
$p = Start-Process -FilePath 'msiexec.exe' -ArgumentList @(
  '/i', "`"$msi`"", '/qn', '/norestart'
) -Wait -PassThru
if ($p.ExitCode -ne 0 -and $p.ExitCode -ne 3010) {
  throw "msiexec failed with exit $($p.ExitCode)"
}

# Refresh PATH for current session
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
$env:Path = "$machinePath;$env:Path"
if (-not (Test-UsbipdPresent)) {
  Write-Warning 'usbipd.exe not on PATH yet; open a new elevated shell or reboot after install'
} else {
  Write-Host 'usbipd-win install OK'
}
