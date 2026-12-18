#Requires -Version 5.1
<#
.SYNOPSIS
  Build a source release ZIP (no secrets, no embed Python) for GitHub Releases.
#>
param(
  [string]$Version = '1.0.0',
  [string]$OutDir = ''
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

$exclude = @('.git', 'dist', '__pycache__', 'python', '_python_embed', 'creds', '.venv')
Get-ChildItem $root -Force | Where-Object { $exclude -notcontains $_.Name } | ForEach-Object {
  Copy-Item $_.FullName -Destination (Join-Path $stage $_.Name) -Recurse -Force
}

$zip = Join-Path $OutDir "$name.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -Force
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash
Set-Content -Path (Join-Path $OutDir 'SHA256SUMS.txt') -Value "$hash  $name.zip" -Encoding ASCII
Write-Host "Wrote $zip"
Write-Host "SHA256 $hash"
