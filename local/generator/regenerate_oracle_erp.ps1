# Regenerates fit-gap, Visio, Mermaid, BPMN, and ArchiMate for every module in the
# Oracle ERP pillar (data/collected/applications.yaml, application OFC, pillar ERP).
# This script calls rexflow.py only. It does not call an agent or edit catalogs.
#
#   powershell -File local\generator\regenerate_oracle_erp.ps1

$ErrorActionPreference = "Stop"

$Generator = $PSScriptRoot
if (-not $Generator) {
    $Generator = Split-Path -Parent $MyInvocation.MyCommand.Path
}
$Repo = (Resolve-Path (Join-Path $Generator "..\..")).Path
$Pillars = Join-Path $Repo "data\collected\applications.yaml"
$CatalogDir = Join-Path $Repo "data\collected\catalog"
$Roles = Join-Path $Repo "data\collected\roles\oracle_roles.yaml"
$Xsd = Join-Path $Repo "dist\web\output\archi\xsd"
$ArchiRules = Join-Path $Xsd "archi-5.7"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "python was not found on PATH."
}
foreach ($required in @($Pillars, $Roles)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required file is missing: $required"
    }
}

$env:ERP_PILLARS = $Pillars
$moduleText = python -c @'
import os
import yaml
from pathlib import Path
doc = yaml.safe_load(Path(os.environ["ERP_PILLARS"]).read_text(encoding="utf-8")) or {}
modules = []
for app in doc.get("applications") or []:
    if app.get("id") != "OFC":
        continue
    for pillar in app.get("pillars") or []:
        if pillar.get("id") == "ERP":
            modules.extend(pillar.get("modules") or [])
if not modules:
    raise SystemExit("No modules listed for OFC / ERP in applications.yaml")
print("\n".join(modules))
'@
if ($LASTEXITCODE -ne 0) {
    throw "Could not read the Oracle ERP module list from applications.yaml."
}
$modules = @($moduleText -split '\r?\n' | Where-Object { $_ })

$validate = @()
$bpmnXsd = Join-Path $Xsd "BPMN20.xsd"
$archiXsd = Join-Path $Xsd "archimate3_Diagram.xsd"
if ((Test-Path -LiteralPath $bpmnXsd) -and (Test-Path -LiteralPath $archiXsd)) {
    $validate += "--xsd", $Xsd
} else {
    Write-Host "schema check not run: dist\web\output\archi\xsd is missing BPMN20.xsd or archimate3_Diagram.xsd"
}
if (Test-Path -LiteralPath $ArchiRules) {
    $validate += "--archi-rules", $ArchiRules
} else {
    Write-Host "archi 5.7 check not run: dist\web\output\archi\xsd\archi-5.7 is missing"
}

Write-Host "Oracle ERP modules: $($modules.Count)"
$failed = New-Object System.Collections.Generic.List[string]
$skipped = New-Object System.Collections.Generic.List[string]
$ok = New-Object System.Collections.Generic.List[string]

Push-Location $Generator
try {
    foreach ($module in $modules) {
        $catalog = Join-Path $CatalogDir ($module.ToLower() + ".yaml")
        if (-not (Test-Path -LiteralPath $catalog)) {
            Write-Host "SKIP  $module  catalog missing: $catalog"
            $skipped.Add($module)
            continue
        }

        Write-Host "CHECK $module"
        python rexflow.py --catalog $catalog --roles $Roles --check
        if ($LASTEXITCODE -ne 0) {
            Write-Host "FAIL  $module  catalog check"
            $failed.Add($module)
            continue
        }

        Write-Host "GENERATE $module"
        python rexflow.py --catalog $catalog --roles $Roles @validate
        if ($LASTEXITCODE -ne 0) {
            Write-Host "FAIL  $module  generation"
            $failed.Add($module)
            continue
        }
        Write-Host "OK    $module"
        $ok.Add($module)
    }
} finally {
    Pop-Location
    Remove-Item Env:ERP_PILLARS -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "Done. OK $($ok.Count), failed $($failed.Count), skipped $($skipped.Count)."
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
