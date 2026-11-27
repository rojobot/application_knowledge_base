#!/usr/bin/env python3
"""Regenerate ArchiMate for every catalog registered in discovery.yaml.

The list is the catalogs, so Oracle, REX, EAM and any later application are included.
It does not read a single pillar out of applications.yaml.

    python regenerate_archimate.py
    python regenerate_archimate.py --module C2C,EVD,ATN-EAM
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "local" / "generator"))

import layout as ws_layout  # noqa: E402
import regenerate_all_outputs as regen  # noqa: E402

REXFLOW = REPO / "local" / "generator" / "rexflow.py"


def catalog_paths(discovery: Path, collected: Path, module: str | None) -> tuple[list[Path], list[str]]:
    """Registered catalogs, optionally limited to comma-separated module ids. Missing names are returned separately."""
    paths = regen.registered_catalogs(discovery, collected)
    if not module:
        return paths, []
    want = {m.strip().upper() for m in module.split(",") if m.strip()}
    chosen = [p for p in paths if p.stem.upper() in want]
    missing = sorted(want - {p.stem.upper() for p in chosen})
    return chosen, missing


def roles_path(discovery: Path, collected: Path) -> Path:
    doc = yaml.safe_load(discovery.read_text(encoding="utf-8")) or {}
    rel = str(doc.get("roles") or "roles/oracle_roles.yaml").replace("\\", "/")
    return (collected / rel).resolve()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate ArchiMate for every registered catalog.")
    ap.add_argument("--module", help="comma-separated module IDs; default every catalog in discovery.yaml")
    ap.add_argument("--discovery", type=Path, default=ws_layout.DISCOVERY)
    ap.add_argument("--collected", type=Path, default=ws_layout.COLLECTED)
    ap.add_argument("--xsd", type=Path, default=ws_layout.OUTPUT / "archi" / "xsd")
    a = ap.parse_args(argv)
    catalogs, missing = catalog_paths(a.discovery, a.collected, a.module)
    roles = roles_path(a.discovery, a.collected)
    validate = regen.validation_args(a.xsd)
    print(f"catalogs: {len(catalogs)}")
    if "--xsd" not in validate:
        print("schema check not run: BPMN20.xsd or archimate3_Diagram.xsd is missing")
    if "--archi-rules" not in validate:
        print("archi 5.7 check not run: dist/web/output/archi/xsd/archi-5.7 is missing")
    ok, failed, skipped = [], [], list(missing)
    for name in missing:
        print(f"SKIP  {name}  not in {a.discovery.name}")
    for catalog in catalogs:
        module = catalog.stem.upper()
        if not catalog.is_file():
            print(f"SKIP  {module}  catalog missing: {catalog}")
            skipped.append(module)
            continue
        archi_file = ws_layout.archi_dir(module) / ws_layout.archi_filename(module)
        print(f"GENERATE {module}  {ws_layout.application_of(module)}", flush=True)
        code = subprocess.run(
            [sys.executable, str(REXFLOW), "--catalog", str(catalog), "--roles", str(roles),
             "--formats", "archimate", *validate],
            cwd=str(REXFLOW.parent),
        ).returncode
        if code != 0:
            print(f"FAIL  {module}")
            failed.append(module)
            continue
        print(f"OK    {module}  {archi_file}")
        ok.append(module)
    print(f"Done. OK {len(ok)}, failed {len(failed)}, skipped {len(skipped)}.")
    if failed:
        print("Failed: " + ", ".join(failed))
    if skipped:
        print("Skipped: " + ", ".join(skipped))
    return 1 if failed or skipped else 0


if __name__ == "__main__":
    sys.exit(main())
