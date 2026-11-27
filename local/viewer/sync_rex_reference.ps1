<#
.SYNOPSIS
  Mirror dist/web onto the REX reference folder.

.DESCRIPTION
  Makes the destination match the current contents of dist/web. New files and
  folders are copied, and files or folders that the export removed or moved
  are removed from the destination. Nothing in this script assumes a fixed
  site layout.

  The copy is robocopy /MIR. Anything already in the destination that is not
  in dist/web is deleted, except desktop.ini and Thumbs.db.

  With -NoPurge nothing in the destination is deleted: the copy is robocopy /E, so new and
  changed files are copied and anything else already there is kept.

.EXAMPLE
  powershell -File local/viewer/sync_rex_reference.ps1 -NoPurge

.EXAMPLE
  powershell -File local/viewer/sync_rex_reference.ps1 -WhatIf

.EXAMPLE
  powershell -File local/viewer/sync_rex_reference.ps1
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Source,
    # Default: the REX reference folder in the work OneDrive ($env:OneDriveCommercial).
    [string]$Destination = (Join-Path $env:OneDriveCommercial "Documents\00 Projects\ERP\Documents\Reference Materials\REX"),
    # Copy new and changed files but delete nothing in the destination (robocopy /E instead of /MIR).
    [switch]$NoPurge
)

$ErrorActionPreference = "Stop"
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not $Source) {
    $Source = Join-Path $repo "dist\web"
}

$sourcePath = (Resolve-Path -LiteralPath $Source).Path
if (-not (Test-Path -LiteralPath $sourcePath -PathType Container)) {
    throw "Source is not a folder: $sourcePath"
}

$hasFile = Get-ChildItem -LiteralPath $sourcePath -Recurse -File -Force -ErrorAction Stop | Select-Object -First 1
if (-not $hasFile) {
    throw "Source is empty, so nothing was copied: $sourcePath"
}

$destinationPath = $Destination
if (Test-Path -LiteralPath $destinationPath) {
    $destinationPath = (Resolve-Path -LiteralPath $destinationPath).Path
}
if ($sourcePath.TrimEnd("\") -eq $destinationPath.TrimEnd("\")) {
    throw "Source and destination are the same folder."
}

$robocopy = Join-Path $env:SystemRoot "System32\robocopy.exe"
if (-not (Test-Path -LiteralPath $robocopy)) {
    throw "robocopy.exe was not found."
}

# /MIR copies the tree and deletes destination files and folders that are no
# longer in the source, so a layout change in dist/web is applied in full.
# /FFT tolerates OneDrive's coarse timestamps. /XJ skips links that point
# outside the site. /XF keeps OneDrive and Explorer junk from being purged.
$mode = if ($NoPurge) { "/E" } else { "/MIR" }
$arguments = @(
    $sourcePath,
    $destinationPath,
    $mode,
    "/COPY:DAT",
    "/DCOPY:DAT",
    "/R:2",
    "/W:5",
    "/FFT",
    "/XJ",
    "/MT:8",
    "/XF", "desktop.ini", "Thumbs.db",
    "/NFL",
    "/NDL",
    "/NP"
)
if ($WhatIfPreference) {
    $arguments += "/L"
}

Write-Host "Source:      $sourcePath"
Write-Host "Destination: $destinationPath"
if ($NoPurge) {
    Write-Host "NoPurge: files already in the destination that are not in the source are kept."
}
if ($WhatIfPreference) {
    Write-Host "Preview only. No files will be copied or deleted."
}

& $robocopy @arguments
$code = $LASTEXITCODE
if ($null -eq $code) {
    throw "robocopy did not return an exit code."
}
# 0-7 means the copy finished. 8 and above means robocopy failed.
if ($code -ge 8) {
    exit $code
}
exit 0
