#Requires -Version 5.1
<#
.SYNOPSIS
  Build a release ZIP for GitHub Releases.
  Run vendor\Fetch-Vendor.ps1 first to include the pinned usbipd-win MSI.
#>
param(
  [string]$Version = '1.1.0',
  [string]$OutDir = '',
  [switch]$SkipVendor
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path (Join-Path $root 'README.md'))) {
  throw "Package root not found from $PSScriptRoot"
}
if (-not $OutDir) { $OutDir = Join-Path $root 'dist' }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$name = "OSS-MultiHost-Server_v$Version"
$stage = Join-Path $OutDir ("_stage_" + $name)
if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path $stage | Out-Null

$excludeTop = @('.git', 'dist', '__pycache__', 'python', '_python_embed', 'creds', '.venv', '.pytest_cache', '.github', '.idea', '.vscode')
Get-ChildItem $root -Force | Where-Object { $excludeTop -notcontains $_.Name } | ForEach-Object {
  if ($SkipVendor -and $_.Name -eq 'vendor') { return }
  Copy-Item $_.FullName -Destination (Join-Path $stage $_.Name) -Recurse -Force
}

# Strip junk that Copy-Item -Recurse may have pulled in
Get-ChildItem $stage -Recurse -Directory -Force -Filter '__pycache__' -EA SilentlyContinue |
  Remove-Item -Recurse -Force
Get-ChildItem $stage -Recurse -Force -Include '*.pyc', '*.pyo', '.DS_Store', 'Thumbs.db' -EA SilentlyContinue |
  Remove-Item -Force -EA SilentlyContinue
# Keep vendor MSI/EXE; drop accidental nested dist
if (Test-Path (Join-Path $stage 'dist')) {
  Remove-Item (Join-Path $stage 'dist') -Recurse -Force -EA SilentlyContinue
}

if (-not $SkipVendor) {
  $msi = Get-ChildItem (Join-Path $stage 'vendor') -Filter '*.msi' -EA SilentlyContinue
  if (-not $msi) {
    Write-Warning 'No vendor MSI staged. Run .\vendor\Fetch-Vendor.ps1 for an offline usbipd-win bundle, or pass -SkipVendor.'
  }
}

$zip = Join-Path $OutDir "$name.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -Force
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash
Set-Content -Path (Join-Path $OutDir 'SHA256SUMS.txt') -Value "$hash  $name.zip" -Encoding ASCII
Write-Host "Wrote $zip"
Write-Host "SHA256 $hash"
