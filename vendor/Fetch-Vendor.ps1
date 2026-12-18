#Requires -Version 5.1
<#
.SYNOPSIS
  Download pinned third-party installers into vendor\ (not committed to git).
#>
param(
  [string]$VendorDir = $PSScriptRoot,
  [switch]$Force
)

$ErrorActionPreference = 'Stop'
$manifestPath = Join-Path $VendorDir 'versions.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

foreach ($c in @($manifest.components)) {
  $dest = Join-Path $VendorDir $c.file
  if ((Test-Path -LiteralPath $dest) -and -not $Force) {
    $h = (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash
    if ($h -eq $c.sha256) {
      Write-Host "OK cached $($c.file)"
      continue
    }
    Write-Host "Hash mismatch for $($c.file); re-downloading"
  }
  Write-Host "GET $($c.url)"
  Invoke-WebRequest -Uri $c.url -OutFile $dest -UseBasicParsing
  $h = (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash
  if ($h -ne $c.sha256) {
    Remove-Item -LiteralPath $dest -Force -EA SilentlyContinue
    throw "SHA256 mismatch for $($c.file): got $h expected $($c.sha256)"
  }
  Write-Host "OK $($c.file) $h"
}

Write-Host "Vendor fetch complete under $VendorDir"
