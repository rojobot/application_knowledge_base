# Checks allowlisted source materials for every configured module in one pillar.
# Pass -Download to store new or updated files beside the existing baselines.
# Calls run_source_discovery.py only. It does not call an agent or edit catalogs.
#
#   powershell -File local\generator\rediscover_pillar.ps1 -Pillar ERP
#   powershell -File local\generator\rediscover_pillar.ps1 -Pillar ERP -Download

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Pillar,
    [switch]$Download
)

$ErrorActionPreference = "Stop"

$Generator = $PSScriptRoot
if (-not $Generator) {
    $Generator = Split-Path -Parent $MyInvocation.MyCommand.Path
}
$Repo = (Resolve-Path (Join-Path $Generator "..\..")).Path
$Pillars = Join-Path $Repo "data\collected\applications.yaml"
$Sources = Join-Path $Repo "data\collected\discovery_sources.yaml"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "python was not found on PATH."
}
foreach ($required in @($Pillars, $Sources)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required file is missing: $required"
    }
}

$env:ERP_PILLARS = $Pillars
$env:ERP_SOURCES = $Sources
$env:ERP_PILLAR = $Pillar
Push-Location $Generator
try {
    $planText = python -c @'
import json
import os
import sys
from pathlib import Path

import yaml
from source_discovery import DiscoveryConfigError, resolve_request

def norm(value):
    return str(value).strip().lower()

requested = os.environ["ERP_PILLAR"]
pillars = yaml.safe_load(Path(os.environ["ERP_PILLARS"]).read_text(encoding="utf-8")) or {}
sources = yaml.safe_load(Path(os.environ["ERP_SOURCES"]).read_text(encoding="utf-8")) or {}

matches = []
for app in pillars.get("applications") or []:
    for pillar in app.get("pillars") or []:
        names = {norm(pillar.get("id", "")), norm(pillar.get("name", ""))}
        if norm(requested) in names:
            matches.append((app, pillar))
if not matches:
    print(f"unknown pillar {requested!r}", file=sys.stderr)
    raise SystemExit(2)
if len(matches) > 1:
    print(f"pillar {requested!r} matches more than one entry", file=sys.stderr)
    raise SystemExit(2)

app_meta, pillar = matches[0]
app_names = {norm(app_meta.get("id", "")), norm(app_meta.get("name", ""))}
app_hits = []
for app_id, app in (sources.get("applications") or {}).items():
    aliases = {norm(app_id), *(norm(alias) for alias in app.get("aliases") or [])}
    if app_names & aliases:
        app_hits.append(app_id)
if not app_hits:
    print(
        f"pillar {pillar.get('id')} is under {app_meta.get('id')}, which is not in discovery_sources.yaml",
        file=sys.stderr,
    )
    raise SystemExit(2)
if len(app_hits) > 1:
    print(
        f"application {app_meta.get('id')} matches more than one discovery source: {', '.join(app_hits)}",
        file=sys.stderr,
    )
    raise SystemExit(2)

application_id = app_hits[0]
configured = []
unconfigured = []
for module in pillar.get("modules") or []:
    try:
        _app_id, module_id, _app, _module = resolve_request(sources, application_id, str(module))
    except DiscoveryConfigError:
        unconfigured.append(str(module))
        continue
    configured.append(module_id)

print(json.dumps({
    "application": application_id,
    "pillar": pillar.get("id"),
    "modules": configured,
    "unconfigured": unconfigured,
}))
'@
} finally {
    Pop-Location
    Remove-Item Env:ERP_PILLARS, Env:ERP_SOURCES, Env:ERP_PILLAR -ErrorAction SilentlyContinue
}
if ($LASTEXITCODE -ne 0) {
    throw "Could not resolve pillar '$Pillar'."
}
$plan = $planText | ConvertFrom-Json
$configured = @()
$unconfigured = @()
if ($null -ne $plan.modules) { $configured = @($plan.modules) }
if ($null -ne $plan.unconfigured) { $unconfigured = @($plan.unconfigured) }
if ($configured.Count -eq 0 -and $unconfigured.Count -eq 0) {
    throw "Pillar $($plan.pillar) has no modules."
}

$reportDir = Join-Path $Repo ("dist\web\output\discovery\" + $plan.pillar)
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null

Write-Host "Pillar $($plan.pillar), application $($plan.application): $($configured.Count) configured, $($unconfigured.Count) not in discovery_sources.yaml"
if ($Download) {
    Write-Host "New and updated materials will be stored beside existing baselines."
} else {
    Write-Host "Check only. Pass -Download to store new and updated materials."
}

$failed = New-Object System.Collections.Generic.List[string]
$skipped = New-Object System.Collections.Generic.List[string]
$ok = New-Object System.Collections.Generic.List[string]
foreach ($module in $unconfigured) {
    Write-Host "SKIP  $module  not configured in discovery_sources.yaml"
    $skipped.Add([string]$module)
}

Push-Location $Generator
try {
    foreach ($module in $configured) {
        $moduleId = [string]$module
        $reportPath = Join-Path $reportDir ($moduleId + ".json")
        $arguments = @(
            "run_source_discovery.py",
            "--application", $plan.application,
            "--module", $moduleId,
            "--report", $reportPath
        )
        if ($Download) {
            $arguments += "--download"
        }

        Write-Host "CHECK $moduleId"
        & python @arguments 1> $null
        $exitCode = $LASTEXITCODE
        if (-not (Test-Path -LiteralPath $reportPath)) {
            Write-Host "FAIL  $moduleId  no report (exit $exitCode)"
            $failed.Add($moduleId)
            continue
        }

        $report = Get-Content -LiteralPath $reportPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $summary = $report.summary
        $line = "unchanged $($summary.unchanged), updated $($summary.updated), new $($summary.new), unavailable $($summary.unavailable)"
        if ($Download -and $report.downloaded) {
            $line += ", downloaded $($report.downloaded.Count)"
        }
        if ($exitCode -ne 0) {
            Write-Host "FAIL  $moduleId  $line"
            $failed.Add($moduleId)
            continue
        }
        Write-Host "OK    $moduleId  $line"
        $ok.Add($moduleId)
    }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Done. OK $($ok.Count), failed $($failed.Count), skipped $($skipped.Count)."
Write-Host "Reports: $reportDir"
if ($failed.Count -gt 0) {
    Write-Host ("Failed: " + ($failed -join ", "))
}
if ($skipped.Count -gt 0) {
    Write-Host ("Skipped: " + ($skipped -join ", "))
}
if ($failed.Count -gt 0 -or $skipped.Count -gt 0) {
    exit 1
}
exit 0
