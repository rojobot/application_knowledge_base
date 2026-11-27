#!/usr/bin/env python3
"""
training_folders -- create dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/Training/<L3-ID>/ for every L3 process.

    python training_folders.py --config ../../data/collected/discovery.yaml [--dry-run]

Training materials for a process go in its folder; the simplified viewer's Training page links them.
Only missing folders are created. Existing folders and their files are never changed or removed, and a folder
whose process is later dropped from the catalog is reported, not deleted. run_discovery.py calls
ensure_training_folders() on every run, so a process added to a catalog gets its folder on the next run.
"""
import argparse
import sys
from pathlib import Path

import yaml

import layout
from rexflow import CatalogError, iter_processes, load

TRAINING = "Training"


def ensure_training_folders(catalog: dict, output: Path = layout.OUTPUT, dry_run: bool = False):
    """(created, orphaned) folder lists for one loaded catalog. orphaned = process folders not in the catalog."""
    module_id = catalog["guide"]["id"]
    root = layout.module_dir(module_id, output) / TRAINING
    wanted = {p["id"] for _, p in iter_processes(catalog)}
    created = []
    for pid in sorted(wanted):
        folder = root / pid
        if not folder.is_dir():
            created.append(folder)
            if not dry_run:
                folder.mkdir(parents=True, exist_ok=True)
    orphaned = sorted(d for d in root.iterdir() if d.is_dir() and d.name not in wanted) if root.is_dir() else []
    return created, orphaned


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true", help="report what would be created; change nothing")
    a = ap.parse_args()
    config = a.config.resolve()
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    total = 0
    for entry in cfg.get("catalogs", []):
        try:
            catalog = load(config.parent / entry["catalog"], config.parent / cfg["roles"])
        except CatalogError as e:
            print(f"SKIPPED {entry['catalog']}: {e}", file=sys.stderr)
            continue
        created, orphaned = ensure_training_folders(catalog, dry_run=a.dry_run)
        total += len(created)
        print(f"{catalog['guide']['id']}: {len(created)} {'to create' if a.dry_run else 'created'}")
        for folder in orphaned:
            print(f"  NOT IN CATALOG (left in place): {folder}")
    print(f"{total} folders {'would be created' if a.dry_run else 'created'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
