"""Oracle setup tasks (FSCR) linked to the Hub processes they configure (BACKLOG OCP-04).

Two steps, so the site never reads the FSCR clone:

    python local/generator/fscr_links.py --project <FSCR project folder>
        reads the project's task sequence (JSON only) and writes the snapshot
        data/collected/fscr/<project ID>/task_links.yaml: each setup task with its Hub links and how they were found.
    The Hub's fscr_tasks module reads the exported snapshots from content/fscr and builds data/setup_tasks.json.

Linking: the offering map (fscr_map, OCP-02, a module shared with the Hub) gives the Hub catalogs of a task's functional area. In those catalogs the task
name is matched against L3 process names, then L4 step names, then process and step notes. A leading verb (Manage,
Define ...) and plural endings are ignored. Status:
    linked    an exact process name, or a step name match that finds one to three steps for a name of two or more words
              (or exactly one step for a one-word name)
    proposed  any other match: generic names (Elements, Fast Formulas), a process name that only contains the task name,
              and notes; for review
    common    common application setup with no Hub business process (lookups, profile options, flexfields, value sets,
              attachments, audit, reference data sets, currencies, global search, geography loads); see COMMON
    unlinked  no match in the mapped catalogs
    gap       the offering map has no Hub catalog for the functional area
When a task finds nothing in its own catalogs, every catalog in the offering map is tried (shared HCM tasks are filed
under many offerings: Manage Job Families sits in Compensation but is a Global HR process); only an exact process name
found that way is linked. A task code that occurs under several offerings then takes its best result everywhere.
    reviewed  set by hand in data/collected/fscr/task_links_reviewed.yaml, which wins over the matcher
The catalogs are never changed: the link lives here, not on the step.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
_VIEWER = str(REPO / "local" / "viewer")
if _VIEWER not in sys.path:
    sys.path.append(_VIEWER)      # appended, so a viewer module never shadows a generator module
import fscr_map  # noqa: E402  (shared with the Hub: both sides read the offering map)
from layout import load_yaml  # noqa: E402

FSCR_DATA = REPO / "data" / "collected" / "fscr"
CATALOGS = REPO / "data" / "collected" / "catalog"
REVIEWED = FSCR_DATA / "task_links_reviewed.yaml"
SEQUENCE = Path("artifacts/shared/implementation-planning/task-dependency-resolver/current/setup-task-sequence.json")
MAX_LINKS = 6
VERBS = re.compile(r"^(manage|define|configure|create|maintain|set ?up|review|specify|edit|enable|run|load|assign|import|"
                   r"upload|generate)\s+")
STATUSES = ("linked", "reviewed", "proposed", "common", "unlinked", "gap")
COMMON = re.compile(r"\b(lookups?|lookup codes?|profile options?|profile option values|profile values|flexfields?|"
                    r"flexfield mapping|value sets?|attachment (entities|categories|file formats)|audit (policies|types)|"
                    r"reference data sets?|currencies|global search|geography (loader|interface data|name referencing))\b",
                    re.I)
RANK = {"reviewed": 0, "linked": 1, "proposed": 2, "common": 3, "unlinked": 4, "gap": 5}


def words(text) -> list:
    """Lower-case words, with a plural s dropped (grades -> grade, but not class)."""
    out = re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower()).split()
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in out]


def padded(text) -> str:
    return " " + " ".join(words(text)) + " "


def core(name: str) -> str:
    """The task name without its leading verb, as padded words: "Manage Departments" -> " department "."""
    return padded(VERBS.sub("", str(name).lower().strip()))


class CatalogIndex:
    """Process and step text of the Hub catalogs, read once per catalog."""

    def __init__(self, folder: Path = CATALOGS):
        self.folder = folder
        self.cache = {}

    def rows(self, catalog: str) -> list:
        if catalog not in self.cache:
            doc = load_yaml(self.folder / f"{catalog.lower()}.yaml")
            self.cache[catalog] = [
                (p["id"], padded(p.get("name")), [(s["id"], padded(s.get("name"))) for s in p.get("steps") or []],
                 padded(" ".join([str(p.get("notes") or "")] + [str(s.get("notes") or "") for s in p.get("steps") or []])))
                for area in doc.get("areas") or [] for p in area.get("processes") or []]
        return self.cache[catalog]


def match(task_name: str, catalogs, index: CatalogIndex) -> tuple:
    """(links, match kind, status) for one task name in the given catalogs. A link is "L3" or "L3/step"."""
    if not catalogs:
        return [], "", "gap"
    want, whole = core(task_name), padded(task_name)
    found = {"process": [], "step": [], "name": [], "notes": []}
    for catalog in catalogs:
        for pid, name, steps, notes in index.rows(catalog):
            if name in (want, whole):
                found["process"].append(pid)
            elif want in name:
                found["name"].append(pid)
            found["step"] += [f"{pid}/{sid}" for sid, step in steps if want in step]
            if want in notes:
                found["notes"].append(pid)
    for kind in ("process", "step", "name", "notes"):
        links = list(dict.fromkeys(found[kind]))
        if not links:
            continue
        one_word = len(want.split()) == 1
        if kind == "process" or (kind == "step" and (len(links) == 1 or (not one_word and len(links) <= 3))):
            return links[:MAX_LINKS], kind, "linked"
        return links[:MAX_LINKS], kind, "proposed"
    return [], "", "unlinked"


def all_catalogs(entry: dict) -> list:
    """Every catalog an offering-map entry names, its own and its areas'."""
    out = list(entry.get("catalogs") or [])
    for area in (entry.get("areas") or {}).values():
        out += area if isinstance(area, list) else list((area or {}).get("catalogs") or [])
    return out


def load_reviewed(path: Path = REVIEWED) -> dict:
    """{task code: {links, note}} set by hand. links: [] means the task configures no Hub process."""
    doc = load_yaml(path) if path.is_file() else {}
    return doc.get("tasks") or {}


def build_links(project_dir: Path, offerings: dict | None = None, index: CatalogIndex | None = None,
                reviewed: dict | None = None) -> dict:
    """The task_links.yaml document for one FSCR project folder."""
    offerings = offerings if offerings is not None else fscr_map.load_map()
    index = index or CatalogIndex()
    reviewed = reviewed if reviewed is not None else load_reviewed()
    sequence = json.loads((project_dir / SEQUENCE).read_text(encoding="utf-8"))["setup_task_sequence"]
    every = list(dict.fromkeys(c for entry in offerings.values() for c in all_catalogs(entry)))
    tasks = []
    for t in sequence:
        resolved = fscr_map.resolve(offerings, t["offering"], t["functional_area"])
        catalogs = resolved.catalogs if resolved else ()
        if t["task_code"] in reviewed:
            links, kind, status = list(reviewed[t["task_code"]].get("links") or []), "review", "reviewed"
        else:
            links, kind, status = match(t["task_name"], catalogs, index)
            if kind != "process" and COMMON.search(t["task_name"]):
                links, kind, status = [], "common", "common"
            elif status == "unlinked":
                wider = [c for c in every if c not in catalogs]
                found, how, _ = match(t["task_name"], wider, index)
                if found:
                    links, kind, status = found, "other " + how, "linked" if how == "process" else "proposed"
        tasks.append({"item": t["task_list_item_id"], "code": t["task_code"], "name": t["task_name"],
                      "offering": t["offering"], "area": t["functional_area"], "phase": t["phase"],
                      "sequence": t.get("sequence"), "catalogs": list(catalogs), "status": status, "match": kind,
                      "links": links})
    best = {}
    for t in tasks:
        if t["code"] not in best or RANK[t["status"]] < RANK[best[t["code"]]["status"]]:
            best[t["code"]] = t
    for t in tasks:
        top = best[t["code"]]
        if top is not t and RANK[top["status"]] < RANK[t["status"]] and t["status"] != "gap":
            t.update(status=top["status"], links=list(top["links"]), match="same task")
    counts = {s: sum(1 for t in tasks if t["status"] == s) for s in STATUSES}
    return {"project": project_dir.name, "source": "FSCR setup task sequence (setup-task-sequence.json)",
            "counts": counts, "tasks": tasks}


def snapshot_path(project_id: str) -> Path:
    return FSCR_DATA / project_id / "task_links.yaml"


def write_snapshot(doc: dict) -> Path:
    path = snapshot_path(doc["project"])
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ("# Generated by local/generator/fscr_links.py from the FSCR project's setup task sequence (BACKLOG OCP-04).\n"
              "# Do not edit: correct a link in data/collected/fscr/task_links_reviewed.yaml and run the script again.\n")
    path.write_text(header + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Link an FSCR project's setup tasks to Hub processes (OCP-04).")
    parser.add_argument("--project", required=True, type=Path, help="the FSCR project folder (project/<project ID>)")
    args = parser.parse_args(argv)
    doc = build_links(args.project)
    path = write_snapshot(doc)
    print(f"{path.relative_to(REPO)}: {len(doc['tasks'])} tasks, " + ", ".join(f"{k} {v}" for k, v in doc["counts"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
