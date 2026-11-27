"""ID uniqueness across catalogs, applications, pillars and questionnaire prefixes (DGM-10).

    python id_check.py            # checks the repository; exit code 1 when anything collides

A catalog ID (guide.id) must not repeat in another catalog file, must not equal an application ID or a pillar ID
(a module with the same ID as the pillar that lists it is reported as a warning, not an error: PSR in PSR), and
must not equal a questionnaire prefix that belongs to a different module. A prefix equal to a catalog ID is that
catalog's own questionnaire only when the questions file is named <id>_questions.yaml.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CATALOG_DIR = REPO / "data" / "collected" / "catalog"
APPLICATIONS = REPO / "data" / "collected" / "applications.yaml"
DISCOVERY = REPO / "data" / "collected" / "discovery.yaml"

_GUIDE_ID = re.compile(r"^guide:[ \t]*\n(?:[ \t]+.*\n|[ \t]*\n)*?[ \t]+id:[ \t]*['\"]?([^\s'\"#]+)", re.M)


def catalog_ids(catalog_dir: Path = CATALOG_DIR) -> dict[str, list[str]]:
    """Catalog ID -> the file names that declare it. Reads only the guide block, so the steps are not parsed."""
    out = defaultdict(list)
    for f in sorted(catalog_dir.glob("*.yaml")):
        m = _GUIDE_ID.search(f.read_text(encoding="utf-8"))
        if m:
            out[m.group(1)].append(f.name)
    return dict(out)


def check_ids(cat_ids: dict[str, list[str]], pillars: dict, modules: list[dict]) -> tuple[list[str], list[str]]:
    """(errors, warnings). pillars is the parsed applications.yaml, modules the 'modules' list of discovery.yaml."""
    errors, warnings = [], []
    for cid, files in sorted(cat_ids.items()):
        if len(files) > 1:
            errors.append(f"catalog ID {cid} is declared by {len(files)} files: {', '.join(files)}")
    apps = [a["id"] for a in pillars.get("applications", [])]
    for dup in sorted({i for i in apps if apps.count(i) > 1}):
        errors.append(f"application ID {dup} is listed more than once")
    pillar_ids = defaultdict(list)
    listed_in = defaultdict(list)
    for a in pillars.get("applications", []):
        for p in a.get("pillars") or []:
            pillar_ids[p["id"]].append(a["id"])
            for m in p.get("modules") or []:
                listed_in[m].append((a["id"], p["id"]))
    for pid, owners in sorted(pillar_ids.items()):
        if len(owners) > 1:
            errors.append(f"pillar ID {pid} is used by more than one application: {', '.join(owners)}")
    for cid in sorted(cat_ids):
        if cid in apps:
            errors.append(f"catalog ID {cid} equals an application ID")
        if cid in pillar_ids:
            if any(p == cid for _, p in listed_in.get(cid, [])):
                warnings.append(f"catalog ID {cid} equals the pillar that lists it")
            else:
                errors.append(f"catalog ID {cid} equals a pillar ID")
        if len(listed_in.get(cid, [])) > 1:
            errors.append(f"catalog ID {cid} is listed under more than one pillar: {listed_in[cid]}")
    prefixes = [m["prefix"] for m in modules]
    for dup in sorted({p for p in prefixes if prefixes.count(p) > 1}):
        errors.append(f"questionnaire prefix {dup} is registered more than once")
    for m in modules:
        pre = m["prefix"]
        if pre in cat_ids and Path(m["questions"]).name != f"{pre.lower()}_questions.yaml":
            errors.append(f"questionnaire prefix {pre} equals catalog ID {pre} but its questions file is "
                          f"{Path(m['questions']).name}, so it does not belong to that catalog")
        if pre in apps or (pre in pillar_ids and pre not in cat_ids):
            errors.append(f"questionnaire prefix {pre} equals an application or pillar ID")
    return errors, warnings


def check_repository() -> tuple[list[str], list[str]]:
    pillars = yaml.safe_load(APPLICATIONS.read_text(encoding="utf-8"))
    modules = yaml.safe_load(DISCOVERY.read_text(encoding="utf-8")).get("modules") or []
    return check_ids(catalog_ids(), pillars, modules)


def main() -> int:
    errors, warnings = check_repository()
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("error:  ", e)
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
