"""Build a clean copy of the laptop app under dist/.

    python local/build_dist.py

Run from anywhere. dist/local is deleted and rebuilt. It holds the generator and the viewer, without tests,
caches, prefill (NetSuite design content) or this machine's scope flags and change log.

Catalogs live beside it, where the viewer looks (dist/data/collected). They are empty: discovery.yaml lists
no catalogs, and catalog/ is an empty folder. Copy catalog YAML in and list it there when you have it.
"""
from __future__ import annotations

import os
import shutil
import stat
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEST_ROOT = REPO / "dist"
LOCAL = DEST_ROOT / "local"
DATA = DEST_ROOT / "data" / "collected"

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".backup", "tests"}
SKIP_SUFFIXES = {".pyc", ".pyo"}

REQUIREMENTS = """\
# Packages the viewer imports at startup, and the generator uses for workbooks and diagrams.
pyyaml
openpyxl
lxml
matplotlib
"""

DISCOVERY = """\
# Empty on purpose. Put catalog YAML files in catalog/ and list each one under catalogs.
# Paths are relative to this folder (data/collected).
roles: roles/oracle_roles.yaml
catalogs: []
"""

ROLES = """\
# Shared actor library. Empty until catalogs that name roles are added.
roles: {}
"""

FLAGS = """\
# Scope and visibility flags, written by the viewer. Empty in this copy.
processes: {}
steps_out: []
"""


def ignore(_dir, names):
    return [n for n in names if n in SKIP_DIRS or Path(n).suffix in SKIP_SUFFIXES]


def remove_tree(path: Path) -> None:
    """Delete a folder, retrying read-only files and brief locks (OneDrive and antivirus hold files open)."""
    def onerror(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            time.sleep(1)
            func(p)

    for _ in range(3):
        if not path.exists():
            return
        shutil.rmtree(path, onerror=onerror)
        time.sleep(0.5)
    if path.exists():
        raise SystemExit(f"Could not delete {path}. Close anything using it (Explorer, an editor) and run again.")


def main() -> int:
    remove_tree(LOCAL)
    remove_tree(DEST_ROOT / "data")
    LOCAL.mkdir(parents=True)

    shutil.copytree(REPO / "local" / "generator", LOCAL / "generator", ignore=ignore)
    shutil.copytree(REPO / "local" / "viewer", LOCAL / "viewer", ignore=ignore)
    (DATA / "scope").mkdir(parents=True)
    (DATA / "scope" / "process_flags.yaml").write_text(FLAGS, encoding="utf-8")
    (DATA / "scope" / "scope_changes.jsonl").write_text("", encoding="utf-8")
    (LOCAL / "requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")

    (DATA / "catalog").mkdir(parents=True)
    (DATA / "catalog" / ".keep").write_text("", encoding="utf-8")
    (DATA / "questionnaires").mkdir()
    (DATA / "questionnaires" / ".keep").write_text("", encoding="utf-8")
    (DATA / "answers").mkdir()
    (DATA / "answers" / ".keep").write_text("", encoding="utf-8")
    (DATA / "roles").mkdir()
    (DATA / "discovery.yaml").write_text(DISCOVERY, encoding="utf-8")
    shutil.copy2(REPO / "data" / "collected" / "applications.yaml", DATA / "applications.yaml")   # the viewer's grouping
    (DATA / "roles" / "oracle_roles.yaml").write_text(ROLES, encoding="utf-8")
    (DEST_ROOT / "output").mkdir(exist_ok=True)
    (DEST_ROOT / "output" / ".keep").write_text("", encoding="utf-8")
    (DEST_ROOT / "data" / "uploaded" / "inbox").mkdir(parents=True)
    (DEST_ROOT / "data" / "uploaded" / "inbox" / ".keep").write_text("", encoding="utf-8")

    size = sum(p.stat().st_size for p in LOCAL.rglob("*") if p.is_file())
    count = sum(1 for p in LOCAL.rglob("*") if p.is_file())
    print(f"Built {LOCAL} ({count} files, {size / 1e6:.1f} MB)")
    print(f"Empty catalogs: {DATA / 'catalog'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
