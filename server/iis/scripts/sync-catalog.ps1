<#
  Load the catalogs, processes and questions in data\collected into the database. Run after copying a build
  that contains catalog files, and again after copying a newer build over this one.
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root "python\python.exe"
if (-not (Test-Path $python)) { throw "python\python.exe is missing. Copy a folder produced by server\build_dist.py." }
$env:ERP_ENV = "prod"
& $python -m server.bootstrap
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m server.cli sync-catalog
exit $LASTEXITCODE
