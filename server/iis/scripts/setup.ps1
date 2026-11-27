<#
  Grant the IIS application pool identity write access to this folder.

  The application and its Python runtime are already in the folder. Copying it onto the server is the deploy.
  Run this only when the app pool identity cannot write logs or the SQLite file (a 502, or an empty logs folder):

      .\scripts\setup.ps1

  Run in an elevated PowerShell. Safe to run again.
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "python\python.exe"
if (-not (Test-Path $python)) {
    throw "python\python.exe is missing. Copy a folder produced by server\build_dist.py, not the source tree."
}

New-Item -ItemType Directory -Force -Path (Join-Path $root "logs") | Out-Null
icacls (Join-Path $root "logs") /grant "IIS_IUSRS:(OI)(CI)M" | Out-Null
icacls $root /grant "IIS_IUSRS:(OI)(CI)M" | Out-Null
Write-Host "Granted IIS_IUSRS modify on $root (logs and the SQLite database)."
Write-Host "Recycle the application pool, then browse to /healthz."
