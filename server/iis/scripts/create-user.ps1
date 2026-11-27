<#
  Create a user. Prompts for the password (at least 12 characters).

      .\scripts\create-user.ps1 alice admin       # roles: viewer, editor, admin
#>
param(
    [Parameter(Mandatory = $true)][string]$Username,
    [Parameter(Mandatory = $true)][ValidateSet("viewer", "editor", "admin")][string]$Role
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root "python\python.exe"
if (-not (Test-Path $python)) { throw "python\python.exe is missing. Copy a folder produced by server\build_dist.py." }
$env:ERP_ENV = "prod"
& $python -m server.bootstrap
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m server.cli create-user $Username $Role
exit $LASTEXITCODE
