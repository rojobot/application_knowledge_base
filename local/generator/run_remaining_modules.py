#!/usr/bin/env python3
"""run_remaining_modules -- build level 4 for every remaining process that has guide text.

Owner decision 2026-10-12: build all modules to level 4 where the source is available.
Reference rows, module overviews, and processes whose PDF is not on disk are left without steps.

    python run_remaining_modules.py --list          # what would be added, and what is still unfinished
    python run_remaining_modules.py                 # add any missing tasks, load the model, run them

The run drafts with the local model and merges each task as l4-draft. A task already marked
merged is run again when its processes still have no steps (a skip does not count as built),
until it has been tried --max-attempts times.
Create docs/sprints/L4_STOP to stop after the current batch. Task IDs already in the backlog
are never renumbered; new tasks are appended.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_guide_section as ex  # noqa: E402
import l4_coord as co  # noqa: E402
import l4_drive  # noqa: E402
import run_l4_task as rtask  # noqa: E402

REPO = ex.REPO
DISCOVERY = REPO / "data" / "collected" / "discovery.yaml"
APPLICATIONS = REPO / "data" / "collected" / "applications.yaml"
CHUNK = 10
BUILDABLE = {"process", "inquiry", "report"}
TASK_ID = re.compile(r"L4B-([A-Z0-9]+)-(\d+)$")
# The model that completed a real draft in the backlog notes. Override with --model.
DEFAULT_MODEL = "gemma-4-12b-coder-fable5-composer2.5-v1"


def pillar_by_module(doc: dict) -> dict[str, str]:
    out = {}
    for app in doc.get("applications") or []:
        for pillar in app.get("pillars") or []:
            for module in pillar.get("modules") or []:
                out[module] = pillar["id"]
    return out


def is_overview(proc: dict) -> bool:
    return str(proc.get("id", "")).endswith("-00") and proc.get("name") == "Overview"


def classify(cat: dict, pdf_dir: Path) -> tuple[list[dict], list[dict]]:
    """Buildable L3 rows that have a PDF, and rows skipped because the source is not available."""
    ready, skipped = [], []
    for area in cat.get("areas") or []:
        for proc in area.get("processes") or []:
            if proc.get("steps") or is_overview(proc):
                continue
            if proc.get("node_type") not in BUILDABLE:
                continue
            if not isinstance(proc.get("page"), int):
                skipped.append({"id": proc["id"], "reason": "no printed page"})
                continue
            source = ex.source_file_for(cat, area, proc)
            if not (pdf_dir / source).is_file():
                skipped.append({"id": proc["id"], "reason": f"source file missing: {source}"})
                continue
            ready.append({
                "id": proc["id"], "name": proc.get("name") or proc["id"], "page": proc["page"],
                "type": proc.get("node_type") or "process", "area": area["id"],
                "area_name": area.get("name") or "", "source_file": source,
            })
    return ready, skipped


def tasked_ids(tasks: list[dict]) -> set[str]:
    return {row["id"] for task in tasks for row in task.get("l3") or []}


def next_seq(tasks: list[dict]) -> dict[str, int]:
    seq = defaultdict(int)
    for task in tasks:
        match = TASK_ID.match(str(task.get("id") or ""))
        if match:
            seq[match.group(1)] = max(seq[match.group(1)], int(match.group(2)))
    return seq


def make_tasks(module: str, pillar: str, catalog: str, rows: list[dict], seq: dict[str, int]) -> list[dict]:
    """Chunk one module's new rows into backlog tasks. One task is one area and one source file."""
    groups: dict[tuple, list] = defaultdict(list)
    order: list[tuple] = []
    for row in rows:
        key = (row["area"], row["area_name"], row["source_file"])
        if key not in groups:
            order.append(key)
        groups[key].append(row)
    made = []
    for key in order:
        area, area_name, source = key
        chunk = groups[key]
        for i in range(0, len(chunk), CHUNK):
            seq[module] += 1
            part = chunk[i:i + CHUNK]
            made.append({
                "id": f"L4B-{module}-{seq[module]:02d}",
                "module": module,
                "pillar": pillar,
                "catalog": catalog,
                "source_file": source,
                "area": area,
                "area_name": area_name,
                "l3": [{"id": r["id"], "name": r["name"], "page": r["page"], "type": r["type"]} for r in part],
                "status": "not-started",
            })
    return made


def scan(tasks: list[dict], pdf_dir: Path | None = None) -> dict:
    pdf_dir = pdf_dir or ex.PDF_DIR
    pillars = pillar_by_module(yaml.safe_load(APPLICATIONS.read_text(encoding="utf-8")))
    disc = yaml.safe_load(DISCOVERY.read_text(encoding="utf-8"))
    known = tasked_ids(tasks)
    seq = next_seq(tasks)
    new_tasks, skipped, ready_ids = [], [], []
    modules = []
    for entry in disc.get("catalogs") or []:
        rel = "data/collected/" + entry["catalog"].replace("\\", "/")
        path = REPO / rel
        if not path.is_file():
            skipped.append({"id": rel, "reason": "catalog file missing"})
            continue
        cat = yaml.safe_load(path.read_text(encoding="utf-8"))
        module = cat["guide"]["id"]
        ready, missed = classify(cat, pdf_dir)
        ready_ids.extend(row["id"] for row in ready)
        skipped.extend(missed)
        fresh = [row for row in ready if row["id"] not in known]
        if not fresh:
            continue
        added = make_tasks(module, pillars.get(module, "UNASSIGNED"), rel, fresh, seq)
        new_tasks.extend(added)
        modules.append({"module": module, "l3": len(fresh), "tasks": len(added)})
    return {"tasks": new_tasks, "modules": modules, "skipped": skipped, "ready_ids": ready_ids}


def open_task_ids(tasks: list[dict], ready_ids: set[str], states: dict | None = None,
                  max_attempts: int | None = None) -> tuple[list[str], list[str]]:
    """Tasks that still contain a process with guide text and no steps.

    A task marked merged can be in this list: a skip writes no steps, and the catalog is still empty.
    The second list is tasks left for a person because they were already tried max_attempts times.
    """
    states = states or {}
    run, held = [], []
    for task in tasks:
        if not any(row.get("id") in ready_ids for row in task.get("l3") or []):
            continue
        tried = states.get(task["id"], {}).get("attempts", 0)
        if max_attempts and tried >= max_attempts:
            held.append(task["id"])
        else:
            run.append(task["id"])
    return run, held


def append_tasks(path: Path, tasks: list[dict]) -> None:
    text = yaml.safe_dump(tasks, sort_keys=False, allow_unicode=True, width=120)
    with path.open("a", encoding="utf-8", newline="") as handle:
        if path.stat().st_size and not path.read_bytes().endswith(b"\n"):
            handle.write("\n")
        handle.write(text if text.endswith("\n") else text + "\n")


def loaded_model(base: str) -> list[str]:
    return l4_drive.loaded_models(base)


def load_model(base: str, model: str, context: int, timeout: int) -> None:
    """Ask LM Studio to load the model, then wait until it is the loaded chat model."""
    root = base.rstrip("/").rsplit("/v1", 1)[0]
    body = json.dumps({"model": model, "context_length": context}).encode()
    req = urllib.request.Request(root + "/api/v1/models/load", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"LM Studio refused to load {model}: {exc.code} {detail}") from exc
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            loaded = loaded_model(base)
        except OSError:
            loaded = []
        if loaded == [model]:
            return
        time.sleep(5)
    raise RuntimeError(f"timed out waiting for {model} to load; loaded now: {loaded_model(base)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Add and run level 4 tasks for every module that still has guide text.")
    ap.add_argument("--list", action="store_true", help="print the plan and write nothing")
    ap.add_argument("--no-run", action="store_true", help="add missing tasks, but do not start the model")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--agent", default="agent-1")
    ap.add_argument("--base", default="http://localhost:1234/v1")
    ap.add_argument("--context", type=int, default=32768)
    ap.add_argument("--batch", type=int, default=5)
    ap.add_argument("--max-attempts", type=int, default=2)
    ap.add_argument("--load-timeout", type=int, default=600)
    a = ap.parse_args(argv)
    tasks = co.load_tasks()
    found = scan(tasks)
    print(f"modules with new tasks: {len(found['modules'])}")
    for row in found["modules"]:
        print(f"  {row['module']}: {row['l3']} processes in {row['tasks']} tasks")
    print(f"skipped (no level 4 source): {len(found['skipped'])}")
    for row in found["skipped"]:
        print(f"  {row['id']}: {row['reason']}")
    ready = set(found["ready_ids"])
    pending, held = open_task_ids(tasks, ready, co.all_states(), a.max_attempts)
    print(f"tasks to run (guide text on disk, no steps yet): {len(pending)}")
    print(f"left for a person (already tried {a.max_attempts} times): {len(held)}")
    for tid in held:
        print(f"  {tid}")
    if a.list:
        return 0
    if found["tasks"]:
        append_tasks(co.TASKS, found["tasks"])
        print(f"appended {len(found['tasks'])} tasks to {co.TASKS.name}")
        tasks = co.load_tasks()
        pending, held = open_task_ids(tasks, ready, co.all_states(), a.max_attempts)
    if a.no_run:
        return 0
    if not pending:
        print("nothing left to do")
        return 0
    if (co.SPRINTS / "L4_STOP").exists():
        print("stop file docs/sprints/L4_STOP is present; the run was not started")
        return 0
    try:
        loaded = loaded_model(a.base)
    except OSError as exc:
        print(f"LM Studio is not answering at {a.base}: {exc}")
        return 3
    if loaded != [a.model]:
        if loaded:
            print(f"a different model is loaded ({loaded}); load {a.model} or pass --model")
            return 3
        print(f"loading {a.model}")
        try:
            load_model(a.base, a.model, a.context, a.load_timeout)
        except (OSError, RuntimeError) as exc:
            print(exc)
            return 3
    started = dt.datetime.now().isoformat(timespec="seconds")
    while pending:
        if (co.SPRINTS / "L4_STOP").exists():
            l4_drive.write_progress(co.load_tasks(), co.all_states(), started, a.model, "Stopped: stop file present.")
            print("stop file found; stopping")
            return 0
        chunk, pending = pending[:a.batch], pending[a.batch:]
        argv = ["--merge", "--agent", a.agent, "--model", a.model, "--base", a.base,
                "--context", str(a.context), "--max-tokens", "6000", "--timeout", "1500", "--think"]
        for tid in chunk:
            argv += ["--task", tid]
        print(f"batch {' '.join(chunk)}", flush=True)
        code = rtask.main(argv)
        l4_drive.write_progress(co.load_tasks(), co.all_states(), started, a.model)
        if code not in (0, 4):
            return code
    print("nothing left to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
