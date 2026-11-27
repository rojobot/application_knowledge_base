#!/usr/bin/env python3
"""Regenerate every registered module's output with the current generator.

For each catalog in data/collected/discovery.yaml this runs rexflow --check, then writes the
fit-gap workbook, ArchiMate model, Mermaid review, BPMN and Visio. ArchiMate is checked against
the Archi 5.7 rules and the schema when those files are present. After the modules, the
application and pillar overview pages are rebuilt so their links match the new review pages.

It does not run run_discovery.py, so the shared questionnaire workbook, answer workbooks and
run report are left as they are. Hand-tidied BPMN is overwritten.

    python regenerate_all_outputs.py
    python regenerate_all_outputs.py --module C2C,EXP
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

import hierarchy_overview
import layout as ws_layout

HERE = Path(__file__).resolve().parent
REXFLOW = HERE / "rexflow.py"


def registered_catalogs(discovery: Path, collected: Path) -> list[Path]:
    """Catalog files named in discovery.yaml, in that file's order. Missing files are included so the run can report them."""
    doc = yaml.safe_load(discovery.read_text(encoding="utf-8")) or {}
    out = []
    for entry in doc.get("catalogs") or []:
        rel = str(entry.get("catalog") or "").replace("\\", "/")
        if not rel:
            continue
        out.append((collected / rel).resolve())
    return out


def validation_args(xsd: Path) -> list[str]:
    args = []
    if (xsd / "BPMN20.xsd").is_file() and (xsd / "archimate3_Diagram.xsd").is_file():
        args += ["--xsd", str(xsd)]
    if (xsd / "archi-5.7").is_dir():
        args += ["--archi-rules", str(xsd / "archi-5.7")]
    return args


def _run(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=str(HERE)).returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate output for every registered module.")
    ap.add_argument("--module", help="comma-separated module IDs; default every catalog in discovery.yaml")
    ap.add_argument("--discovery", type=Path, default=ws_layout.DISCOVERY)
    ap.add_argument("--collected", type=Path, default=ws_layout.COLLECTED)
    ap.add_argument("--roles", type=Path, default=ws_layout.COLLECTED / "roles" / "oracle_roles.yaml")
    ap.add_argument("--xsd", type=Path, default=ws_layout.OUTPUT / "archi" / "xsd")
    ap.add_argument("--no-overviews", action="store_true", help="do not rebuild the application and pillar overview pages")
    a = ap.parse_args(argv)
    want = {m.strip().upper() for m in a.module.split(",")} if a.module else None
    catalogs = registered_catalogs(a.discovery, a.collected)
    if want:
        catalogs = [p for p in catalogs if p.stem.upper() in want]
        missing_names = want - {p.stem.upper() for p in catalogs}
        for name in sorted(missing_names):
            print(f"SKIP  {name}  not in {a.discovery.name}")
    else:
        missing_names = set()
    print(f"modules: {len(catalogs)}")
    validate = validation_args(a.xsd)
    if "--xsd" not in validate:
        print("schema check not run: BPMN20.xsd or archimate3_Diagram.xsd is missing")
    if "--archi-rules" not in validate:
        print("archi 5.7 check not run: dist/web/output/archi/xsd/archi-5.7 is missing")
    ok, failed, skipped = [], [], sorted(missing_names)
    for catalog in catalogs:
        module = catalog.stem.upper()
        if not catalog.is_file():
            print(f"SKIP  {module}  catalog missing: {catalog}")
            skipped.append(module)
            continue
        print(f"CHECK {module}", flush=True)
        if _run([sys.executable, str(REXFLOW), "--catalog", str(catalog), "--roles", str(a.roles), "--check"]) != 0:
            print(f"FAIL  {module}  catalog check")
            failed.append(module)
            continue
        print(f"GENERATE {module}", flush=True)
        code = _run([sys.executable, str(REXFLOW), "--catalog", str(catalog), "--roles", str(a.roles), *validate])
        if code != 0:
            print(f"FAIL  {module}  generation")
            failed.append(module)
            continue
        print(f"OK    {module}")
        ok.append(module)
    if not a.no_overviews and ok:
        print("GENERATE overviews", flush=True)
        if hierarchy_overview.main([]) != 0:
            failed.append("overviews")
    print(f"Done. OK {len(ok)}, failed {len(failed)}, skipped {len(skipped)}.")
    if failed:
        print("Failed: " + ", ".join(failed))
    if skipped:
        print("Skipped: " + ", ".join(skipped))
    return 1 if failed or skipped else 0


if __name__ == "__main__":
    sys.exit(main())
