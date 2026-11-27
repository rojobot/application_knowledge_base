#!/usr/bin/env python3
"""
rexflow -- generate ERP process flows from one catalog file.

    python rexflow.py --catalog ../../data/collected/catalog/c2c.yaml --roles ../../data/collected/roles/oracle_roles.yaml
    python rexflow.py ... --formats xlsx,mermaid        # subset
    python rexflow.py ... --xsd ../../dist/web/output/archi/xsd               # also schema-validate BPMN and ArchiMate output
    python rexflow.py ... --check                       # validate the catalog only, write nothing

Outputs (per guide), under --out (default ../../dist/web/output):
    by_application/<APP>/<PILLAR>/<GUIDE>/<PILLAR>_<GUIDE>_fit_gap.xlsx   process catalog + fit-gap workbook
    archimate/<APP>_<PILLAR>_<GUIDE>_archimate.xml  ArchiMate 3.1 (import into Archi)
    by_application/<APP>/<PILLAR>/<GUIDE>/<PILLAR>_<GUIDE>_review.md           Mermaid review page (overview + every L4 flow)
    by_application/<APP>/<PILLAR>/<GUIDE>/<PILLAR>_<GUIDE>_process_flows.vsdx  Visio flows
    by_application/<APP>/<PILLAR>/<GUIDE>/bpmn/<L3-ID>.bpmn                    BPMN 2.0 with diagram interchange, one file per process with L4 steps
    by_application/<APP>/<PILLAR>/<GUIDE>/preview/<L3-ID>.png                  layout preview (only with --formats preview)

The catalog is the only thing you edit. Never hand-edit generated files; regenerate instead.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import diagram_check as dcheck
import layout as ws_layout
import yaml

STEP_TYPES = {"startEvent", "endEvent", "userTask", "serviceTask", "manualTask",
              "exclusiveGateway", "parallelGateway"}
NODE_TYPES = {"process", "inquiry", "report", "reference"}
# An unquoted comma in a flow mapping splits the name and leaves the remainder as a null key.
# --check rejects anything outside these sets so that split is not silent.
# narrative: a hand-written account of the process (viewer, process_markdown.py). replaced_by / maps_to: a legacy
# application's process and steps mapped to their replacement (2026-11-11); the targets are checked across catalogs by
# the viewer (legacy_map.py), here only their form.
PROCESS_KEYS = {"id", "name", "page", "node_type", "primary_role", "relevance",
                "relevance_note", "status", "notes", "steps", "doc", "narrative", "replaced_by", "attests"}
STEP_KEYS = {"id", "name", "type", "lane", "page", "ref", "doc", "notes", "next",
             "app_service", "full_id", "maps_to"}
_PROC_ID = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-\d{2}$")
_STEP_REF = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-\d{2}/[SE]\d{2}$")
GATEWAYS = {"exclusiveGateway", "parallelGateway"}
EVENTS = {"startEvent", "endEvent"}
TASKS = {"userTask", "serviceTask", "manualTask"}


# ----------------------------------------------------------------------------- model

class CatalogError(Exception):
    pass


def load(catalog_path: Path, roles_path: Path) -> dict:
    cat = ws_layout.load_yaml(catalog_path)
    roles = ws_layout.load_yaml(roles_path)["roles"]
    cat["roles"] = roles
    for area in cat["areas"]:
        area["code"] = area["id"].split("-", 1)[1]
        area.setdefault("processes", [])
        for proc in area["processes"]:
            if area.get("doc") and "doc" not in proc:
                proc["doc"] = area["doc"]
            proc.setdefault("status", "skeleton")
            proc.setdefault("relevance", "standard")
            proc.setdefault("steps", [])
            for st in proc["steps"]:
                st["full_id"] = f"{proc['id']}-{st['id']}"
                if proc.get("doc") and "doc" not in st and "ref" not in st:
                    st["doc"] = proc["doc"]   # a process built from another PDF: its steps cite that PDF
                norm = []
                for n in st.get("next", []) or []:
                    norm.append({"to": n, "label": ""} if isinstance(n, str)
                                else {"to": n["to"], "label": n.get("label", "")})
                st["next"] = norm
    validate(cat)
    return cat


def validate(cat: dict) -> None:
    errs, seen = [], set()
    roles = cat["roles"]
    for area in cat["areas"]:
        if area.get("doc") and area["doc"] not in cat.get("refs", {}):
            errs.append(f"{area['id']}: doc {area['doc']} not defined in refs")
        if area.get("shared_with") and area["processes"]:
            errs.append(f"{area['id']}: a shared_with area must not define its own processes")
        if not area.get("shared_with") and not area["processes"]:
            errs.append(f"{area['id']}: area has no processes")
        for proc in area["processes"]:
            pid = proc["id"]
            extra = sorted(set(proc) - PROCESS_KEYS)
            if extra:
                errs.append(f"{pid}: unknown fields {extra} (an unquoted comma in a flow mapping splits the name)")
            if pid in seen:
                errs.append(f"duplicate id {pid}")
            seen.add(pid)
            if not pid.startswith(area["id"] + "-"):
                errs.append(f"{pid}: id does not start with area id {area['id']}")
            if proc.get("node_type") not in NODE_TYPES:
                errs.append(f"{pid}: node_type must be one of {sorted(NODE_TYPES)}")
            if proc.get("doc") and proc["doc"] not in cat.get("refs", {}):
                errs.append(f"{pid}: doc {proc['doc']} not defined in refs")
            if proc.get("primary_role") and proc["primary_role"] not in roles:
                errs.append(f"{pid}: primary_role {proc['primary_role']} not in role library")
            if "replaced_by" in proc and (not isinstance(proc["replaced_by"], list)
                                          or not all(isinstance(x, str) and _PROC_ID.match(x) for x in proc["replaced_by"])):
                errs.append(f"{pid}: replaced_by must be a list of process IDs")
            if proc["relevance"] == "review" and not proc.get("relevance_note"):
                errs.append(f"{pid}: relevance 'review' needs relevance_note")
            steps = proc["steps"]
            if not steps:
                continue
            ids = [s["id"] for s in steps]
            dup = {i for i in ids if ids.count(i) > 1}
            if dup:
                errs.append(f"{pid}: duplicate step ids {sorted(dup)}")
            idset = set(ids)
            incoming = defaultdict(int)
            for s in steps:
                sid = f"{pid}/{s['id']}"
                extra = sorted(set(s) - STEP_KEYS)
                if extra:
                    errs.append(f"{sid}: unknown fields {extra} (an unquoted comma in a flow mapping splits the name)")
                if s.get("type") not in STEP_TYPES:
                    errs.append(f"{sid}: type must be one of {sorted(STEP_TYPES)}")
                if "maps_to" in s:
                    if not proc.get("replaced_by"):
                        errs.append(f"{sid}: maps_to needs replaced_by on its process")
                    if not isinstance(s["maps_to"], list) or not all(isinstance(x, str) and _STEP_REF.match(x) for x in s["maps_to"]):
                        errs.append(f"{sid}: maps_to must be a list of <process ID>/<step ID>")
                    elif any(x.split("/")[0] not in (proc.get("replaced_by") or []) for x in s["maps_to"]):
                        errs.append(f"{sid}: maps_to names a process that is not in replaced_by")
                if s.get("lane") not in roles:
                    errs.append(f"{sid}: lane {s.get('lane')} not in role library")
                for n in s["next"]:
                    if n["to"] not in idset:
                        errs.append(f"{sid}: next -> unknown step {n['to']}")
                    incoming[n["to"]] += 1
                if s.get("type") == "endEvent" and s["next"]:
                    errs.append(f"{sid}: endEvent cannot have next")
                if s.get("type") != "endEvent" and not s["next"]:
                    errs.append(f"{sid}: only endEvents may have no next")
                if s.get("type") in GATEWAYS and len(s["next"]) > 1 and s["type"] == "exclusiveGateway":
                    if any(not n["label"] for n in s["next"]):
                        errs.append(f"{sid}: every branch of an exclusive gateway needs a label")
                if "page" not in s and "ref" not in s:
                    errs.append(f"{sid}: needs a source page or ref")
                if "ref" in s and s["ref"] not in cat.get("refs", {}):
                    errs.append(f"{sid}: ref {s['ref']} not defined in refs")
                if "doc" in s:
                    if s["doc"] not in cat.get("refs", {}):
                        errs.append(f"{sid}: doc {s['doc']} not defined in refs")
                    if "page" not in s:
                        errs.append(f"{sid}: doc needs a page")
                    if "ref" in s:
                        errs.append(f"{sid}: use either doc + page or ref, not both")
            starts = [s["id"] for s in steps if s.get("type") == "startEvent"]
            if not starts:
                errs.append(f"{pid}: no startEvent")
            for s in steps:
                if s.get("type") == "startEvent" and incoming[s["id"]]:
                    errs.append(f"{pid}/{s['id']}: startEvent cannot have incoming flow")
            # reachability
            nxt = {s["id"]: [n["to"] for n in s["next"]] for s in steps}
            reach, stack = set(), list(starts)
            while stack:
                x = stack.pop()
                if x in reach:
                    continue
                reach.add(x)
                stack.extend(nxt.get(x, []))
            unreached = idset - reach
            if unreached:
                errs.append(f"{pid}: steps unreachable from start {sorted(unreached)}")
    if errs:
        raise CatalogError("Catalog validation failed:\n  " + "\n  ".join(errs))


def iter_processes(cat):
    for area in cat["areas"]:
        for proc in area["processes"]:
            yield area, proc


def is_process_flow(proc) -> bool:
    return proc.get("node_type", "process") == "process" and bool(proc.get("steps"))


def src_ref(cat, page, doc=None) -> str:
    """Citation for a page. doc names a refs entry (a PDF other than the catalog's own guide)."""
    if page is None:
        return ""
    if doc:
        r = cat["refs"][doc]
        return f"{r['release']} PDF {_guide_name(r)} p.{page}"
    return f"{cat['guide']['source_release']} PDF p.{page}"


def step_src(cat, st) -> str:
    if "doc" in st:
        r = cat["refs"][st["doc"]]
        return f"{r['release']} PDF {_guide_name(r)} p.{st['page']}"
    if "ref" in st:
        r = cat["refs"][st["ref"]]
        return f"{r['release']} web: {r['title']}"
    return src_ref(cat, st["page"])


def step_url(cat, st) -> str:
    if "doc" in st:
        return cat["refs"][st["doc"]]["url"]
    if "ref" in st:
        return cat["refs"][st["ref"]]["url"]
    return cat["guide"]["source_doc"]


def _plain_release(rel) -> str:
    """'unversioned (G34740-15)' -> 'unversioned'; '26C' stays '26C'."""
    return re.sub(r"\s*\(.*?\)", "", str(rel)).strip()


def _guide_name(ref) -> str:
    """Explicit 'guide' on the ref, else its title without a trailing '(annotation)'."""
    return ref.get("guide") or re.sub(r"\s*\([^)]*\)\s*$", "", ref["title"])


def source_info(cat, page=None, st=None, doc=None) -> dict:
    """One source record for an element: Type, Guide, Part No, Release, Page, URL, File.
    Empty values are left out. st (a step) may carry doc + page (a page of a referenced PDF) or ref (a web topic);
    anything else cites a page of the catalog's own guide."""
    g = cat["guide"]
    if doc and st is None:
        st = {"doc": doc, "page": page}
    if st is not None and "doc" in st:
        r = cat["refs"][st["doc"]]
        info = {"Source Type": "PDF", "Source Guide": _guide_name(r), "Source Part No": r.get("part_no"),
                "Source Release": _plain_release(r["release"]), "Source Page": st["page"],
                "Source URL": r["url"], "Source File": r.get("file")}
    elif st is not None and "ref" in st:
        r = cat["refs"][st["ref"]]
        info = {"Source Type": "PDF" if r["url"].lower().endswith(".pdf") else "Web topic",
                "Source Guide": _guide_name(r), "Source Part No": r.get("part_no"),
                "Source Release": _plain_release(r["release"]), "Source URL": r["url"], "Source File": r.get("file")}
    else:
        info = {"Source Type": "PDF", "Source Guide": g["title"], "Source Part No": g.get("source_part_no"),
                "Source Release": _plain_release(g["source_release"]),
                "Source Page": page if page is not None else (st or {}).get("page"),
                "Source URL": g["source_doc"], "Source File": g.get("source_file")}
    return {k: str(v) for k, v in info.items() if v not in (None, "")}


# ----------------------------------------------------------------------------- layout

KIND_ORDER = {"external": 0, "role": 1, "system": 2}
SIZE = {"task": (130, 80), "gateway": (50, 50), "event": (36, 36)}
COL_W, LANE_H, LANE_LABEL_W, POOL_LABEL_W, MARGIN = 180, 180, 30, 30, 40
TASK_WIDTHS, EVENT_WIDTHS = (130, 170, 210, 250), (110, 150, 190, 230)
GAP_X, GAP_Y = 50, 80   # free space kept between neighbouring columns and above/below a lane's tallest box


def fit_box(text, widths, min_h, max_lines=4, kind="BusinessProcess"):
    """Smallest figure that holds `text`. A Business Process is Archi's arrow, so the box is larger than the label."""
    return dcheck.fit_figure(kind, text, widths, min_h, max_lines)


def shape_kind(t):
    return "task" if t in TASKS else "gateway" if t in GATEWAYS else "event"


def layout(proc: dict, roles: dict, measure: bool = True) -> dict:
    """Column = longest path from start (back edges ignored), bumped on lane collisions.
    Lanes ordered external -> human roles -> systems, then by first use.
    measure=False skips font sizing. Mermaid only needs the lane order."""
    steps = {s["id"]: s for s in proc["steps"]}
    order = [s["id"] for s in proc["steps"]]
    nxt = {k: [n["to"] for n in s["next"]] for k, s in steps.items()}

    # back edges via DFS from starts
    back, state = set(), {}

    def dfs(u):
        state[u] = 1
        for v in nxt[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for s in order:
        if steps[s]["type"] == "startEvent" and s not in state:
            dfs(s)

    preds = defaultdict(list)
    for u in order:
        for v in nxt[u]:
            if (u, v) not in back:
                preds[v].append(u)

    # topological order (Kahn) over forward edges, stable on catalog order
    indeg = {k: len(preds[k]) for k in order}
    ready = [k for k in order if indeg[k] == 0]
    topo = []
    while ready:
        u = ready.pop(0)
        topo.append(u)
        for v in nxt[u]:
            if (u, v) in back:
                continue
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
                ready.sort(key=order.index)

    first_use = {}
    for k in topo:
        first_use.setdefault(steps[k]["lane"], len(first_use))
    lanes = sorted(first_use, key=lambda r: (KIND_ORDER.get(roles[r]["kind"], 1), first_use[r]))
    lane_idx = {r: i for i, r in enumerate(lanes)}

    col, occupied = {}, set()
    for k in topo:
        c = max([col[p] + 1 for p in preds[k]], default=0)
        ln = lane_idx[steps[k]["lane"]]
        while (ln, c) in occupied:
            c += 1
        col[k] = c
        occupied.add((ln, c))

    if not measure:
        return {"lanes": lanes, "lane_boxes": {}, "boxes": {}, "pool": {},
                "edges": [], "col": col, "back": back}

    # Box sizes follow the label, so text is not clipped in ArchiMate, Visio or BPMN. A task grows in width
    # first and then in height; an event keeps its small BPMN circle (36x36) and carries the size ArchiMate
    # needs for its label in aw/ah. Column width and lane height grow with the largest box.
    size = {}
    for k in order:
        kind = shape_kind(steps[k]["type"])
        w, h = SIZE[kind]
        aw, ah = w, h
        if kind == "task":
            w, h = fit_box(step_label(steps[k]), TASK_WIDTHS, SIZE["task"][1])
            aw, ah = w, h
        elif kind == "event":
            aw, ah = fit_box(step_label(steps[k]), EVENT_WIDTHS, 55, kind="BusinessEvent")
        size[k] = (w, h, aw, ah)
    col_w = max(COL_W, max(max(v[0], v[2]) for v in size.values()) + GAP_X)
    lane_h = {r: max(LANE_H, max([max(v[1], v[3]) for k, v in size.items() if steps[k]["lane"] == r] or [0]) + GAP_Y)
              for r in lanes}

    ncols = max(col.values()) + 1
    pool_x, pool_y = MARGIN, MARGIN
    lane_x = pool_x + POOL_LABEL_W
    width = LANE_LABEL_W + ncols * col_w + 40
    lane_y, y = {}, pool_y
    for r in lanes:
        lane_y[r] = y
        y += lane_h[r]
    boxes = {}
    for k in order:
        kind = shape_kind(steps[k]["type"])
        w, h, aw, ah = size[k]
        r = steps[k]["lane"]
        cx = lane_x + LANE_LABEL_W + 20 + col[k] * col_w + col_w / 2
        cy = lane_y[r] + lane_h[r] / 2
        boxes[k] = {"x": cx - w / 2, "y": cy - h / 2, "w": w, "h": h, "cx": cx, "cy": cy, "kind": kind, "aw": aw, "ah": ah}

    pool = {"x": pool_x, "y": pool_y, "w": POOL_LABEL_W + width, "h": y - pool_y}
    lane_boxes = {r: {"x": lane_x, "y": lane_y[r], "w": width, "h": lane_h[r]} for r in lanes}

    edges = _route(order, steps, boxes, lane_boxes, back)
    place_labels(edges)
    return {"lanes": lanes, "lane_boxes": lane_boxes, "boxes": boxes, "pool": pool,
            "edges": edges, "col": col, "back": back}


def _route(order, steps, boxes, lane_boxes, back):
    """Orthogonal routing. Tries candidate paths in order and keeps the first whose segments
    do not cross any node other than its own ends. Channels run along lane top/bottom margins
    (nodes sit in the middle of a lane) and vertical legs run in the gaps between columns."""
    counters = defaultdict(int)

    def chan(key, base, step):
        counters[key] += 1
        return base + step * counters[key]

    def seg_ok(p, q, skip):
        (x1, y1), (x2, y2) = p, q
        for k, b in boxes.items():
            if k in skip:
                continue
            bx0, bx1, by0, by1 = b["x"] - 6, b["x"] + b["w"] + 6, b["y"] - 6, b["y"] + b["h"] + 6
            if abs(y1 - y2) < 0.5:  # horizontal
                if by0 <= y1 <= by1 and max(x1, x2) > bx0 and min(x1, x2) < bx1:
                    return False
            else:  # vertical
                if bx0 <= x1 <= bx1 and max(y1, y2) > by0 and min(y1, y2) < by1:
                    return False
        return True

    def ok(pts, skip):
        return all(seg_ok(pts[i], pts[i + 1], skip) for i in range(len(pts) - 1))

    edges = []
    for u in order:
        for n in steps[u]["next"]:
            v = n["to"]
            a, b = boxes[u], boxes[v]
            la, lb = lane_boxes[steps[u]["lane"]], lane_boxes[steps[v]["lane"]]
            skip = {u, v}
            gap_in = b["x"] - 22                      # vertical leg just left of the target
            gap_out = a["x"] + a["w"] + 22            # vertical leg just right of the source
            cands = []
            if (u, v) in back or b["cx"] <= a["cx"]:
                low = la if la["y"] >= lb["y"] else lb
                high = la if la["y"] < lb["y"] else lb
                for yk, ybase, st in ((("bot", low["y"]), low["y"] + low["h"] - 6, -6),
                                      (("top", high["y"]), high["y"] + 6, 6)):
                    y = ybase + st * (counters[yk] + 1)
                    cands.append((yk, [(a["x"] + a["w"], a["cy"]), (gap_out, a["cy"]), (gap_out, y),
                                       (gap_in, y), (gap_in, b["cy"]), (b["x"], b["cy"])]))
            elif la is lb:
                straight = [(a["x"] + a["w"], a["cy"]), (b["x"], b["cy"])]
                cands.append((None, straight))
                for yk, ybase, st, ya, yb in ((("top", la["y"]), la["y"] + 6, 6, a["y"], b["y"]),
                                              (("bot", la["y"]), la["y"] + la["h"] - 6, -6, a["y"] + a["h"], b["y"] + b["h"])):
                    y = ybase + st * (counters[yk] + 1)
                    cands.append((yk, [(a["cx"], ya), (a["cx"], y), (b["cx"], y), (b["cx"], yb)]))
            else:
                down = b["cy"] > a["cy"]
                sy = a["y"] + a["h"] if down else a["y"]
                A = [(a["x"] + a["w"], a["cy"]), (gap_in, a["cy"]), (gap_in, b["cy"]), (b["x"], b["cy"])]
                B = [(a["cx"], sy), (a["cx"], b["cy"]), (b["x"], b["cy"])]
                yk = ("bot", la["y"]) if down else ("top", la["y"])
                y = (la["y"] + la["h"] - 6 * (counters[yk] + 1)) if down else (la["y"] + 6 * (counters[yk] + 1))
                C = [(a["cx"], sy), (a["cx"], y), (gap_in, y), (gap_in, b["cy"]), (b["x"], b["cy"])]
                C2 = [(a["x"] + a["w"], a["cy"]), (gap_out, a["cy"]), (gap_out, y), (gap_in, y), (gap_in, b["cy"]), (b["x"], b["cy"])]
                if a["kind"] == "gateway":
                    cands += [(None, B), (yk, C), (None, A)]
                else:
                    cands += [(None, A), (yk, C2), (None, B)]
            chosen = next(((k, p) for k, p in cands if ok(p, skip)), cands[-1])
            if chosen[0] is not None:
                counters[chosen[0]] += 1
            edges.append({"src": u, "dst": v, "label": n["label"], "pts": chosen[1]})
    return edges


# ----------------------------------------------------------------------------- BPMN

def _x(s) -> str:
    return html.escape(str(s), quote=True)


def _bid(s) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", s)


def label_pos(pts):
    """Top-left of an edge label: beside the first segment, clear of the source shape."""
    (x1, y1), (x2, y2) = pts[0], pts[1]
    if abs(x1 - x2) < 0.5:  # vertical first leg: label to the right, a little way along
        return x1 + 5, (y1 + y2) / 2 - 7 if abs(y2 - y1) > 30 else y1 + (8 if y2 > y1 else -22)
    return x1 + 6, y1 - 16


def place_labels(edges):
    """Assign label positions, nudging any that would overlap an earlier label."""
    placed = []
    for e in edges:
        if not e["label"]:
            continue
        x, y = label_pos(e["pts"])
        while any(abs(x - px) < 90 and abs(y - py) < 13 for px, py in placed):
            y -= 14
        placed.append((x, y))
        e["lpos"] = (x, y)


def step_label(st) -> str:
    return f"[{st['id']}] {st['name']}"


def write_bpmn(cat: dict, proc: dict, out: Path) -> Path:
    roles = cat["roles"]
    L = layout(proc, roles)
    pid = _bid(proc["id"])
    steps = proc["steps"]
    inc, outg = defaultdict(list), defaultdict(list)
    flows = []
    for i, e in enumerate(L["edges"], 1):
        fid = f"Flow_{pid}_{i}"
        e["id"] = fid
        flows.append(e)
        outg[e["src"]].append(fid)
        inc[e["dst"]].append(fid)

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL" '
             'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
             'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
             'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
             f'id="Defs_{pid}" targetNamespace="urn:rexflow:{_x(cat["guide"]["id"])}" '
             'exporter="rexflow" exporterVersion="1.0">',
             f'  <collaboration id="Collab_{pid}">',
             f'    <participant id="Pool_{pid}" name="{_x(proc["id"] + " " + proc["name"])}" processRef="Proc_{pid}" />',
             '  </collaboration>',
             f'  <process id="Proc_{pid}" name="{_x(proc["name"])}" isExecutable="false">',
             f'    <documentation>{_x(proc_doc(cat, proc))}</documentation>',
             f'    <laneSet id="LaneSet_{pid}">']
    by_lane = defaultdict(list)
    for s in steps:
        by_lane[s["lane"]].append(s)
    for r in L["lanes"]:
        lines.append(f'      <lane id="Lane_{pid}_{r}" name="{_x(roles[r]["name"])}">')
        for s in by_lane[r]:
            lines.append(f'        <flowNodeRef>N_{_bid(s["full_id"])}</flowNodeRef>')
        lines.append('      </lane>')
    lines.append('    </laneSet>')
    for s in steps:
        nid = f'N_{_bid(s["full_id"])}'
        lines.append(f'    <{s["type"]} id="{nid}" name="{_x(step_label(s))}">')
        lines.append(f'      <documentation>{_x(step_doc(cat, s))}</documentation>')
        for f in inc[s["id"]]:
            lines.append(f'      <incoming>{f}</incoming>')
        for f in outg[s["id"]]:
            lines.append(f'      <outgoing>{f}</outgoing>')
        lines.append(f'    </{s["type"]}>')
    for e in flows:
        name = f' name="{_x(e["label"])}"' if e["label"] else ""
        lines.append(f'    <sequenceFlow id="{e["id"]}" sourceRef="N_{_bid(proc["id"] + "-" + e["src"])}" '
                     f'targetRef="N_{_bid(proc["id"] + "-" + e["dst"])}"{name} />')
    lines.append('  </process>')

    # diagram interchange
    p = L["pool"]
    lines += [f'  <bpmndi:BPMNDiagram id="Diagram_{pid}">',
              f'    <bpmndi:BPMNPlane id="Plane_{pid}" bpmnElement="Collab_{pid}">',
              f'      <bpmndi:BPMNShape id="Pool_{pid}_di" bpmnElement="Pool_{pid}" isHorizontal="true">',
              f'        <dc:Bounds x="{p["x"]:.0f}" y="{p["y"]:.0f}" width="{p["w"]:.0f}" height="{p["h"]:.0f}" />',
              '      </bpmndi:BPMNShape>']
    for r, b in L["lane_boxes"].items():
        lines += [f'      <bpmndi:BPMNShape id="Lane_{pid}_{r}_di" bpmnElement="Lane_{pid}_{r}" isHorizontal="true">',
                  f'        <dc:Bounds x="{b["x"]:.0f}" y="{b["y"]:.0f}" width="{b["w"]:.0f}" height="{b["h"]:.0f}" />',
                  '      </bpmndi:BPMNShape>']
    for s in steps:
        b = L["boxes"][s["id"]]
        nid = f'N_{_bid(s["full_id"])}'
        marker = ' isMarkerVisible="true"' if s["type"] == "exclusiveGateway" else ""
        lines += [f'      <bpmndi:BPMNShape id="{nid}_di" bpmnElement="{nid}"{marker}>',
                  f'        <dc:Bounds x="{b["x"]:.0f}" y="{b["y"]:.0f}" width="{b["w"]:.0f}" height="{b["h"]:.0f}" />']
        if b["kind"] != "task":  # external label under gateways/events
            lines += ['        <bpmndi:BPMNLabel>',
                      f'          <dc:Bounds x="{b["cx"] - 60:.0f}" y="{b["y"] + b["h"] + 4:.0f}" width="120" height="28" />',
                      '        </bpmndi:BPMNLabel>']
        lines.append('      </bpmndi:BPMNShape>')
    for e in flows:
        lines.append(f'      <bpmndi:BPMNEdge id="{e["id"]}_di" bpmnElement="{e["id"]}">')
        for x, y in e["pts"]:
            lines.append(f'        <di:waypoint x="{x:.0f}" y="{y:.0f}" />')
        if e["label"]:
            lx, ly = e["lpos"]
            lines += ['        <bpmndi:BPMNLabel>',
                      f'          <dc:Bounds x="{lx:.0f}" y="{ly:.0f}" width="110" height="14" />',
                      '        </bpmndi:BPMNLabel>']
        lines.append('      </bpmndi:BPMNEdge>')
    lines += ['    </bpmndi:BPMNPlane>', '  </bpmndi:BPMNDiagram>', '</definitions>', '']
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def proc_doc(cat, proc) -> str:
    g = cat["guide"]
    gtitle = _guide_name(cat["refs"][proc["doc"]]) if proc.get("doc") else g["title"]
    parts = [f"Catalog ID: {proc['id']}", f"Source: {gtitle} {src_ref(cat, proc.get('page'), proc.get('doc'))}",
             f"Status: {proc['status']}"]
    if proc.get("notes"):
        parts.append(f"Notes: {proc['notes']}")
    return " | ".join(parts)


def step_doc(cat, st) -> str:
    parts = [f"Catalog ID: {st['full_id']}", f"Source: {step_src(cat, st)}", f"URL: {step_url(cat, st)}"]
    if st.get("app_service"):
        parts.append(f"Application service: {st['app_service']}")
    if st.get("notes"):
        parts.append(f"Notes: {st['notes']}")
    return " | ".join(parts)


def step_documentation(cat, st) -> str:
    """Source citation for the Documentation field of an L4 ArchiMate box."""
    cite = step_src(cat, st)
    url = step_url(cat, st)
    lines = [cite] if cite else []
    if url and url not in cite:
        lines.append(url)
    return "\n".join(lines)


# ----------------------------------------------------------------------------- ArchiMate

def load_scope(path: Path | None = None):
    """(in-scope process IDs, steps_out keys) from the viewer's flags file (data/collected/scope/process_flags.yaml).
    A missing file means nothing is in scope, as in the viewer. A step is in scope when its process is and its
    'PROCESS/STEP' key is not in steps_out."""
    path = Path(path) if path else ws_layout.FLAGS
    if not path.exists():
        return set(), set()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    in_scope = {str(pid) for pid, flag in (raw.get("processes") or {}).items() if (flag or {}).get("in_scope")}
    return in_scope, {str(key) for key in (raw.get("steps_out") or [])}


def _yes_no(flag) -> str:
    return "Yes" if flag else "No"


def _scope_rollup(flags) -> str:
    """Level 1 and 2 elements: Yes when every process under them is in scope, No when none is, else Partial."""
    flags = list(flags)
    return "Yes" if flags and all(flags) else ("No" if not any(flags) else "Partial")


class Archi:
    """ArchiMate 3.1 Open Exchange Format writer.
    Conventions: every level is a BusinessProcess (L1 > L2 > L3 > L4 via Composition);
    events -> BusinessEvent; exclusive/parallel gateways -> OrJunction/AndJunction;
    flow -> Triggering; human role lane -> BusinessRole (Assignment); external lane -> BusinessActor (Assignment);
    system lane -> ApplicationComponent realizing ApplicationService(s) that Serve the automated steps."""

    # New definitions are appended so the identifiers of the existing ones (propid-1 ...) stay stable.
    PROPS = ["Catalog ID", "Level", "Node Type", "Step Type", "Source", "Source Type", "Source Guide",
             "Source Part No", "Source Release", "Source Page", "Source URL", "Source File",
             "Oracle Predefined", "Relevance", "Status", "Notes",
             "Pillar", "Application", "Module", "Primary Role", "In Scope"]

    def __init__(self, cat, scope=None):
        """scope: (in-scope process IDs, steps_out keys) as returned by load_scope; None reads the viewer's flags."""
        self.cat, self.elements, self.rels, self.views = cat, [], [], []
        self.rel_index, self.n = {}, 0
        gid = cat["guide"]["id"]
        self.ns = _bid(gid)  # scopes every generated identifier to this model
        self.ctx = {"Pillar": ws_layout.pillar_of(gid), "Application": ws_layout.application_of(gid), "Module": gid}
        self.in_scope, self.steps_out = scope if scope is not None else load_scope()

    @staticmethod
    def eid(key):
        return "id-" + re.sub(r"[^A-Za-z0-9_.-]", "_", key)

    def scoped(self, key):
        """Process, step and event keys already start with the catalog ID; the keys that do not (actors, services,
        groupings) take the catalog ID too, so no identifier repeats across ArchiMate files and an import into an
        existing repository never meets the same id with a different class."""
        return f"{self.ns}-{key}" if key.startswith(("actor-", "svc-", "grp-")) else key

    def el(self, key, typ, name, props=None, doc=None):
        key = self.scoped(key)
        self.elements.append((self.eid(key), typ, name, props or {}, doc))
        return self.eid(key)

    def rel(self, typ, src, dst):
        k = (typ, src, dst)
        if k not in self.rel_index:
            self.n += 1
            self.rel_index[k] = f"id-rel-{self.ns}-{self.n}"
            self.rels.append((self.rel_index[k], typ, src, dst))
        return self.rel_index[k]

    def build(self):
        cat, roles, g = self.cat, self.cat["roles"], self.cat["guide"]
        flagged = {p["id"]: p["id"] in self.in_scope for _, p in iter_processes(cat)}
        l1 = self.el(g["id"], "BusinessProcess", g["name"],
                     {"Catalog ID": g["id"], "Level": "L1", **self.ctx, "In Scope": _scope_rollup(flagged.values()),
                      "Source": f"{g['product']} - {g['title']} ({g['source_release']})", **source_info(cat)})
        actor_ids, service_ids = {}, {}

        def actor(rkey):
            if rkey not in actor_ids:
                r = roles[rkey]
                typ = {"role": "BusinessRole", "external": "BusinessActor", "system": "ApplicationComponent"}[r["kind"]]
                aprops = {"Notes": r.get("note", ""), "Source": r.get("source", "")}
                if r["kind"] == "role" and "oracle_predefined" in r:
                    aprops["Oracle Predefined"] = ("Yes - verify in Security Console" if r["oracle_predefined"]
                                                   else "No (custom)")
                actor_ids[rkey] = self.el("actor-" + rkey, typ, r["name"], aprops)
            return actor_ids[rkey]

        def service(sys_key, name):
            key = f"svc-{sys_key}-{name}"
            if key not in service_ids:
                service_ids[key] = self.el(key, "ApplicationService", name)
                self.rel("Realization", actor(sys_key), service_ids[key])
            return service_ids[key]

        area_ids, proc_ids, step_ids = {}, {}, {}
        for area in cat["areas"]:
            a = self.el(area["id"], "BusinessProcess", area["name"],
                        {"Catalog ID": area["id"], "Level": "L2", **self.ctx,
                         "In Scope": _scope_rollup(flagged[p["id"]] for p in area["processes"]),
                         "Source": src_ref(cat, area.get("page"), area.get("doc")),
                         **source_info(cat, page=area.get("page"), doc=area.get("doc"))})
            area_ids[area["id"]] = a
            self.rel("Composition", l1, a)
            for proc in area["processes"]:
                props = {"Catalog ID": proc["id"], "Level": "L3", **self.ctx,
                         "In Scope": _yes_no(flagged[proc["id"]]), "Node Type": proc["node_type"],
                         "Primary Role": roles[proc["primary_role"]]["name"] if proc.get("primary_role") else "",
                         "Source": src_ref(cat, proc.get("page"), proc.get("doc")),
                         **source_info(cat, page=proc.get("page"), doc=proc.get("doc")),
                         "Relevance": proc["relevance"], "Status": proc["status"]}
                note = "; ".join(x for x in [proc.get("relevance_note"), proc.get("notes")] if x)
                if note:
                    props["Notes"] = note
                p = self.el(proc["id"], "BusinessProcess", proc["name"], props)
                proc_ids[proc["id"]] = p
                self.rel("Composition", a, p)
                steps = proc["steps"] if proc["node_type"] == "process" else []
                for st in steps:
                    t = st["type"]
                    typ = ("BusinessEvent" if t in EVENTS else "OrJunction" if t == "exclusiveGateway"
                           else "AndJunction" if t == "parallelGateway" else "BusinessProcess")
                    step_in_scope = flagged[proc["id"]] and f"{proc['id']}/{st['id']}" not in self.steps_out
                    sprops = {"Catalog ID": st["full_id"], "Level": "L4", **self.ctx,
                              "In Scope": _yes_no(step_in_scope), "Step Type": t,
                              "Source": step_src(cat, st), **source_info(cat, st=st)}
                    if st.get("notes"):
                        sprops["Notes"] = st["notes"]
                    name = step_label(st) if typ != "OrJunction" and typ != "AndJunction" else st["name"]
                    s = self.el(st["full_id"], typ, name, sprops, step_documentation(cat, st) or None)
                    step_ids[st["full_id"]] = s
                    actor(st["lane"])  # every lane gets an element, even if it only holds events/junctions
                    if typ == "BusinessProcess":
                        self.rel("Composition", p, s)
                        lane = roles[st["lane"]]
                        if lane["kind"] == "system":
                            svc = st.get("app_service") or f"{lane['name']} automated processing"
                            self.rel("Serving", service(st["lane"], svc), s)
                        else:
                            self.rel("Assignment", actor(st["lane"]), s)
                for st in steps:
                    for n in st["next"]:
                        self.rel("Triggering", step_ids[st["full_id"]], step_ids[f"{proc['id']}-{n['to']}"])
        self.area_ids, self.proc_ids, self.step_ids = area_ids, proc_ids, step_ids
        self.actor_ids, self.service_ids = actor_ids, service_ids
        self._overview_view(l1)
        for area, proc in iter_processes(cat):
            if is_process_flow(proc):
                self._flow_view(proc)
        return self

    # -- views
    def _overview_view(self, l1):
        """L1 > L2 > L3 overview. Each column is only as tall as its title and its boxes, top-aligned."""
        cat = self.cat
        GAP, PAD, ROW_GAP = 8, 8, 20
        per_row = 5
        nodes, vn = [], [0]

        def nid():
            vn[0] += 1
            return f"id-vo-{self.ns}-{vn[0]}"

        def proc_label(proc):
            return f"{proc['id']} {proc['name']}" if is_process_flow(proc) else proc["name"]

        def pack(title, leaves):
            """A column only as tall as its title and its boxes, with a small gap between boxes."""
            content_w = max((w for w, _h in leaves), default=180)
            content_h = sum(h + GAP for _w, h in leaves) - (GAP if leaves else 0)
            parent_w = content_w + 2 * PAD
            title_h = dcheck.needed_height(title, parent_w * dcheck.SHAFT_W)[1]
            parent_h = title_h + PAD + content_h + PAD
            return parent_w, parent_h, title_h

        specs = []
        for area in cat["areas"]:
            leaves = []
            for proc in area["processes"]:
                label = proc_label(proc)
                # A view reference is a plain label. A reference row is a process arrow.
                kind = "rectangle" if is_process_flow(proc) else "BusinessProcess"
                leaves.append((proc, *fit_box(label, (180, 220, 260, 320), 44, kind=kind)))
            specs.append((area, leaves, *pack(area["name"], [(w, h) for _p, w, h in leaves])))

        # Lay the areas out, then wrap them in the L1 arrow.
        rows = [specs[i:i + per_row] for i in range(0, len(specs), per_row)]
        content_h, content_w, row_boxes = 0, 0, []
        for row in rows:
            row_h = max(spec[3] for spec in row)
            x = 0
            placed = []
            for area, leaves, pw, ph, title_h in row:
                placed.append((area, leaves, x, content_h, pw, ph, title_h))
                x += pw + ROW_GAP
            content_w = max(content_w, x - ROW_GAP)
            content_h += row_h + ROW_GAP
            row_boxes.append(placed)
        if rows:
            content_h -= ROW_GAP

        l1_name = cat["guide"]["name"]
        l1_w = content_w + 2 * PAD
        l1_title = dcheck.needed_height(l1_name, l1_w * dcheck.SHAFT_W)[1]
        l1_h = l1_title + PAD + content_h + PAD
        origin_x = 20 + PAD
        origin_y = 40 + l1_title + PAD
        area_nodes = []
        for row in row_boxes:
            for area, leaves, x, y, pw, ph, title_h in row:
                ax, ay = origin_x + x, origin_y + y
                ky = ay + title_h + PAD
                kids = []
                for proc, lw, lh in leaves:
                    box = (ax + PAD, ky, lw, lh)
                    ky += lh + GAP
                    # Archi 5.7 opens a view on double-click only for a View Reference:
                    # a Label node whose child is <viewRef ref="the-view"/>. A viewRef on
                    # the BusinessProcess element is valid exchange XML and is ignored.
                    if is_process_flow(proc):
                        kids.append((nid(), None, *box, [], f"id-view-{_bid(proc['id'])}", proc_label(proc)))
                    else:
                        kids.append((nid(), self.proc_ids[proc["id"]], *box, []))
                area_nodes.append((nid(), self.area_ids[area["id"]], ax, ay, pw, ph, kids))
        nodes.append((nid(), l1, 20, 40, l1_w, l1_h, area_nodes))
        self.views.append((f"id-view-overview-{self.ns}", f"{cat['guide']['id']} Overview (L1-L3)", None, nodes, []))

    def _flow_view(self, proc):
        cat, roles = self.cat, self.cat["roles"]
        L = layout(proc, roles)
        vn = [0]

        def nid():
            vn[0] += 1
            return f"id-v-{_bid(proc['id'])}-{vn[0]}"

        steps = {s["id"]: s for s in proc["steps"]}
        step_node = {}
        lane_nodes = []
        for r in L["lanes"]:
            lb = L["lane_boxes"][r]
            kids = []
            for s in proc["steps"]:
                if s["lane"] != r:
                    continue
                b = L["boxes"][s["id"]]
                # Archi sizes: events need room for their label; junctions use Archi's 15x15 default
                w, h = (b["w"], b["h"]) if b["kind"] == "task" else ((b["aw"], b["ah"]) if b["kind"] == "event" else (15, 15))
                n = nid()
                step_node[s["id"]] = n
                kids.append((n, self.step_ids[s["full_id"]], b["cx"] - w / 2, b["cy"] - h / 2, w, h, []))
            if roles[r]["kind"] == "system":
                grp_key = f"grp-{proc['id']}-{r}"
                gid = self.el(grp_key, "Grouping", f"{roles[r]['name']} (automated steps)")
                lane_nodes.append((nid(), gid, lb["x"], lb["y"], lb["w"], lb["h"] - 6, kids))
            else:
                lane_nodes.append((nid(), self.actor_ids.get(r) or self._ensure_actor(r),
                                   lb["x"], lb["y"], lb["w"], lb["h"] - 6, kids))
        # service row under the lanes
        pool = L["pool"]
        svc_y = pool["y"] + pool["h"] + 30
        svc_nodes, svc_node_of, comp_nodes = [], {}, []
        used, svc_name = [], {}
        for s in proc["steps"]:
            if s["type"] in TASKS and roles[s["lane"]]["kind"] == "system":
                svc = s.get("app_service") or f"{roles[s['lane']]['name']} automated processing"
                key = self.eid(self.scoped(f"svc-{s['lane']}-{svc}"))
                svc_name[key] = svc
                if key not in used:
                    used.append(key)
        # place each service under the first step it serves, so Serving lines stay short and vertical
        first_x = {}
        for s in proc["steps"]:
            if s["type"] in TASKS and roles[s["lane"]]["kind"] == "system":
                svc = s.get("app_service") or f"{roles[s['lane']]['name']} automated processing"
                first_x.setdefault(self.eid(self.scoped(f"svc-{s['lane']}-{svc}")), L["boxes"][s["id"]]["cx"])
        next_free = pool["x"]
        svc_h = 55
        for key in sorted(used, key=lambda k: first_x[k]):
            n = nid()
            svc_node_of[key] = n
            w, h = fit_box(svc_name[key], (220, 260, 300), 55, kind="ApplicationService")
            x = max(first_x[key] - w / 2, next_free)
            next_free = x + w + 20
            svc_h = max(svc_h, h)
            svc_nodes.append((n, key, x, svc_y, w, h, []))
        comps = sorted({s["lane"] for s in proc["steps"] if roles[s["lane"]]["kind"] == "system"})
        comp_node_of = {}
        xs = [sn[2] for sn in svc_nodes] or [pool["x"]]
        comp_x = (min(xs) + max(xs)) / 2
        for i, r in enumerate(comps):
            n = nid()
            comp_node_of[r] = n
            w, h = fit_box(roles[r]["name"], (220, 260, 300), 55, kind="BusinessRole")
            comp_nodes.append((n, self.actor_ids[r], comp_x, svc_y + svc_h + 55, w, h, []))
            comp_x += w + 40

        conns = []
        for e in L["edges"]:
            rid = self.rel_index[("Triggering", self.step_ids[f"{proc['id']}-{e['src']}"],
                                  self.step_ids[f"{proc['id']}-{e['dst']}"])]
            conns.append((rid, step_node[e["src"]], step_node[e["dst"]], e["pts"][1:-1]))
        for s in proc["steps"]:
            if s["type"] in TASKS and roles[s["lane"]]["kind"] == "system":
                svc = s.get("app_service") or f"{roles[s['lane']]['name']} automated processing"
                key = self.eid(self.scoped(f"svc-{s['lane']}-{svc}"))
                rid = self.rel_index[("Serving", key, self.step_ids[s["full_id"]])]
                conns.append((rid, svc_node_of[key], step_node[s["id"]], []))
        for key in used:
            for r in comps:
                k = ("Realization", self.actor_ids[r], key)
                if k in self.rel_index:
                    conns.append((self.rel_index[k], comp_node_of[r], svc_node_of[key], []))
        nodes = lane_nodes + svc_nodes + comp_nodes
        self.views.append((f"id-view-{_bid(proc['id'])}", f"{proc['id']} {proc['name']} (L4)",
                           "Business Process Cooperation", nodes, conns))

    def _ensure_actor(self, r):
        raise CatalogError(f"lane {r} has no ArchiMate element")

    # -- serialise
    def write(self, out: Path) -> Path:
        g = self.cat["guide"]
        P = {name: f"propid-{i + 1}" for i, name in enumerate(self.PROPS)}
        o = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model xmlns="http://www.opengroup.org/xsd/archimate/3.0/" '
             'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
             'xsi:schemaLocation="http://www.opengroup.org/xsd/archimate/3.0/ '
             'http://www.opengroup.org/xsd/archimate/3.1/archimate3_Diagram.xsd" '
             f'identifier="id-model-{_bid(g["id"])}">',
             f'  <name xml:lang="en">{_x(g["id"] + " " + g["name"] + " - " + g["title"])}</name>',
             f'  <documentation xml:lang="en">{_x("Generated by Retrieval EXpert (REX). Source: " + g["source_doc"] + ". " + g.get("version_note", ""))}</documentation>',
             '  <elements>']
        for eid, typ, name, props, doc in self.elements:
            o.append(f'    <element identifier="{eid}" xsi:type="{typ}">')
            o.append(f'      <name xml:lang="en">{_x(name)}</name>')
            if doc:
                o.append(f'      <documentation xml:lang="en">{_x(doc)}</documentation>')
            props = {k: v for k, v in props.items() if v}
            if props:
                o.append('      <properties>')
                for k, v in props.items():
                    o.append(f'        <property propertyDefinitionRef="{P[k]}"><value xml:lang="en">{_x(v)}</value></property>')
                o.append('      </properties>')
            o.append('    </element>')
        o.append('  </elements>')
        o.append('  <relationships>')
        for rid, typ, s, d in self.rels:
            o.append(f'    <relationship identifier="{rid}" source="{s}" target="{d}" xsi:type="{typ}" />')
        o.append('  </relationships>')
        # Archi copies a top-level organization item onto the built-in folder of the same name.
        o.append('  <organizations>')
        o.append('    <item>')
        o.append('      <label xml:lang="en">Strategy</label>')
        o.append('      <documentation xml:lang="en">'
                 f'{_x(ws_layout.strategy_folder_documentation(ws_layout.application_of(g["id"])))}'
                 '</documentation>')
        o.append('    </item>')
        o.append('  </organizations>')
        o.append('  <propertyDefinitions>')
        for k, pid in P.items():
            o.append(f'    <propertyDefinition identifier="{pid}" type="string"><name xml:lang="en">{_x(k)}</name></propertyDefinition>')
        o.append('  </propertyDefinitions>')
        o.append('  <views>')
        o.append('    <diagrams>')
        for vid, name, vp, nodes, conns in self.views:
            vpa = f' viewpoint="{vp}"' if vp else ""
            o.append(f'      <view identifier="{vid}" xsi:type="Diagram"{vpa}>')
            o.append(f'        <name xml:lang="en">{_x(name)}</name>')
            for n in nodes:
                self._node(o, n, 8)
            seen_conn = set()
            for i, (rid, s, d, bends) in enumerate(conns):
                cid = f"{vid}-c-{rid}-{s}-{d}"
                if cid in seen_conn:
                    cid = f"{cid}-{i}"
                seen_conn.add(cid)
                head = (f'        <connection identifier="{cid}" xsi:type="Relationship" '
                        f'relationshipRef="{rid}" source="{s}" target="{d}"')
                if not bends:
                    o.append(head + ' />')
                    continue
                o.append(head + '>')
                for bx, by in bends:  # absolute coordinates, integers (Archi parses with Integer.valueOf)
                    o.append(f'          <bendpoint x="{max(0, round(bx))}" y="{max(0, round(by))}" />')
                o.append('        </connection>')
            o.append('      </view>')
        o += ['    </diagrams>', '  </views>', '</model>', '']
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(o), encoding="utf-8")
        return out

    def _node(self, o, n, ind):
        nid, ref, x, y, w, h, kids = n[:7]
        view_ref = n[7] if len(n) > 7 else None
        label = n[8] if len(n) > 8 else None
        pad = " " * ind
        xy = f'x="{round(x)}" y="{round(y)}" w="{round(w)}" h="{round(h)}"'
        if view_ref:
            o.append(f'{pad}<node identifier="{nid}" xsi:type="Label" {xy}>')
            if label:
                o.append(f'{pad}  <label xml:lang="en">{_x(label)}</label>')
            o.append(f'{pad}  <viewRef ref="{view_ref}" />')
            o.append(f'{pad}</node>')
            return
        attrs = f'identifier="{nid}" elementRef="{ref}" xsi:type="Element" {xy}'
        if not kids:
            o.append(f'{pad}<node {attrs} />')
            return
        o.append(f'{pad}<node {attrs}>')
        for k in kids:
            self._node(o, k, ind + 2)
        o.append(f'{pad}</node>')


# ----------------------------------------------------------------------------- Mermaid

def _mid(s):
    return re.sub(r"[^A-Za-z0-9_]", "_", s)


def _mlabel(s):
    return str(s).replace('"', "#quot;")


# The first part is two to five characters (2026-11-13: ITSM-SVM-REQ-03, D365-SVC-UMI-02 and PS-HR-... were never matched).
_PROCESS_TOKEN = re.compile(r"\b[A-Z0-9]{2,5}(?:-[A-Z0-9]{2,4})+-\d{2}\b")


def process_ids(text, known=None) -> list:
    """Process IDs named in a step name. A token has three or more parts and ends in two digits. A process ID can have
    four parts ('ATN-EAM-PUR-03', when the guide ID is 'ATN-EAM'), and a token can carry a leading part that is not
    in the ID ('to GHR-DSK-QSE-08' names DSK-QSE-08). With known (a set of IDs) the longest tail of the token that is
    a known ID is used. Otherwise, or when no tail is known, the last three parts are used, as before."""
    out = []
    for token in _PROCESS_TOKEN.findall(str(text)):
        parts = token.split("-")
        pick = None
        if known:
            pick = next(("-".join(parts[i:]) for i in range(len(parts) - 2) if "-".join(parts[i:]) in known), None)
        out.append(pick or "-".join(parts[-3:]))
    return out


def anchor(kind, key) -> str:
    """Anchor id used in the review page: kind-key in lower case, e.g. flow-c2c-bil-02, step-c2c-bil-02-s01."""
    return kind + "-" + re.sub(r"[^a-z0-9]+", "-", str(key).lower()).strip("-")


def continuation_target(cat, proc, st):
    """Process ID this step hands over to, when its name says so (for example 'Pending: to C2C-BIL-02 Control ...')
    and that process has an L4 flow in the same catalog. Nothing is inferred beyond the catalog's own wording."""
    flows = {p["id"] for _, p in iter_processes(cat) if is_process_flow(p)}
    for pid in process_ids(st["name"], flows):
        if pid != proc["id"] and pid in flows:
            return pid
    return None


_REF_INDEX: dict = {}


def reference_index(catalog_dir: Path | None = None) -> dict:
    """Process and area IDs of every catalog, read once per run: {"flows": {process ID: module}, "noflow": {process ID:
    module}, "areas": {area ID: module}}. A file counts only when its name is the lower-case guide ID, so a stray copy
    of a catalog (a OneDrive conflict file, for example) is not read."""
    catalog_dir = Path(catalog_dir or ws_layout.COLLECTED / "catalog")
    key = str(catalog_dir)
    if key not in _REF_INDEX:
        loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
        idx = {"flows": {}, "noflow": {}, "areas": {}, "modules": {}}
        for f in sorted(catalog_dir.glob("*.yaml")):
            data = yaml.load(f.read_text(encoding="utf-8"), Loader=loader)
            if not isinstance(data, dict) or "guide" not in data:
                continue
            gid = data["guide"]["id"]
            if f.stem != gid.lower():
                continue
            idx["modules"].setdefault(str(data["guide"].get("name", "")).strip().lower(), []).append(gid)
            for area in data.get("areas") or []:
                idx["areas"][area["id"]] = gid
                for p in area.get("processes") or []:
                    flow = p.get("node_type", "process") == "process" and bool(p.get("steps"))
                    idx["flows" if flow else "noflow"][p["id"]] = gid
        _REF_INDEX[key] = idx
    return _REF_INDEX[key]


class Handovers:
    """Where the boxes of one catalog that name another process lead (DGM-01, DGM-02).

    Hand-overs are read from the step name, as before: a process ID in the name ('Pending: to C2C-BIL-02 ...'). The
    target may be a flow in this catalog (link '#flow-...'), or a flow in another module (relative link to that
    module's review page, only when the page exists and has the flow). Anything else is kept in self.unlinked so the
    review page lists it instead of leaving a dead link. out is the review file being written; without it only links
    inside the same page are made."""

    def __init__(self, cat, out: Path | None = None, index: dict | None = None, viewer: bool = False):
        """viewer=True is for the diagrams inside the web viewer: a hand-over opens the target process by ID
        ('#C2C-BIL-02'), in any module, and no other box is a link."""
        self.cat, self.out, self._index, self.viewer = cat, out, index, viewer
        self.gid = cat["guide"]["id"]
        self.own = {p["id"]: is_process_flow(p) for _, p in iter_processes(cat)}
        self.unlinked: list[dict] = []
        self._pages: dict = {}
        self.root = None
        if out is not None:
            by_app = out.parent.parent.parent.parent
            if by_app.name == "by_application" and out.parent.name == self.gid.upper():
                self.root = by_app.parent

    def index(self) -> dict:
        if self._index is None:
            self._index = reference_index()
        return self._index

    def _page_anchors(self, path: Path) -> set:
        if path not in self._pages:
            self._pages[path] = (set(re.findall(r'<a id="([^"]+)"', path.read_text(encoding="utf-8")))
                                 if path.exists() else set())
        return self._pages[path]

    def of(self, proc, st) -> dict | None:
        """None when the step names no other process. Otherwise {target, module, state, href, reason}; href is None
        when there is nothing to open. state: own | other | no_flow | unknown | page_missing."""
        known = None
        if _PROCESS_TOKEN.search(str(st["name"])):
            idx0 = self.index()
            known = set(self.own) | set(idx0["flows"]) | set(idx0["noflow"])
        ids = [i for i in process_ids(st["name"], known) if i != proc["id"]]
        if self.viewer:
            idx = self.index()
            for pid in ids:
                if self.own.get(pid) or pid in idx["flows"]:
                    return {"target": pid, "module": self.gid, "state": "viewer", "href": "#" + pid, "reason": ""}
            return None
        if not ids:
            return self._module_service(st)
        for pid in ids:
            if self.own.get(pid):
                return {"target": pid, "module": self.gid, "state": "own", "href": "#" + anchor("flow", pid), "reason": ""}
        idx = self.index()
        for pid in ids:
            mod = idx["flows"].get(pid)
            if mod and mod != self.gid:
                return self._other(pid, mod)
        pid = ids[0]
        if pid in self.own or pid in idx["noflow"]:
            return {"target": pid, "module": self.gid if pid in self.own else idx["noflow"][pid], "state": "no_flow",
                    "href": None, "reason": "the target process has no L4 flow yet"}
        return {"target": pid, "module": None, "state": "unknown", "href": None,
                "reason": "the process ID is not in any catalog"}

    def _module_service(self, st) -> dict | None:
        """A step whose app_service is exactly the name of one other module (for example 'Channel Revenue Management')
        opens that module's overview. Only the catalog's own wording is used; no partial or fuzzy match."""
        name = str(st.get("app_service") or "").strip().lower()
        mods = self.index().get("modules", {}).get(name) if name else None
        if not mods or len(mods) != 1 or mods[0] == self.gid:
            return None
        mod = mods[0]
        res = {"target": mod, "module": mod, "state": "module", "href": None, "reason": ""}
        page = (ws_layout.module_dir(mod, self.root) / ws_layout.module_filename(mod, "review.md")) if self.root else None
        if page and "module-overview" in self._page_anchors(page):
            res["href"] = os.path.relpath(page, self.out.parent).replace("\\", "/") + "#module-overview"
        else:
            res.update(state="page_missing", reason=f"{mod} review page has not been generated")
        return res

    def _other(self, pid, mod) -> dict:
        res = {"target": pid, "module": mod, "state": "other", "href": None, "reason": ""}
        if self.root is None:
            res.update(state="page_missing", reason="the output location of this page is unknown")
            return res
        page = ws_layout.module_dir(mod, self.root) / ws_layout.module_filename(mod, "review.md")
        a = anchor("flow", pid)
        if a not in self._page_anchors(page):
            res.update(state="page_missing", reason=f"{mod} review page with that flow has not been generated")
            return res
        res["href"] = os.path.relpath(page, self.out.parent).replace("\\", "/") + "#" + a
        return res

    def area_href(self, area, target_area: str) -> str | None:
        """Link from an area to the chapter it shares with (area['shared_with'], possibly in another module). Not
        linkable: noted in self.unlinked."""
        a = anchor("area", target_area)
        if any(x["id"] == target_area for x in self.cat["areas"]):
            return "#" + a
        mod = self.index()["areas"].get(target_area)
        page = (ws_layout.module_dir(mod, self.root) / ws_layout.module_filename(mod, "review.md")
                if mod and self.root else None)
        if page and a in self._page_anchors(page):
            return os.path.relpath(page, self.out.parent).replace("\\", "/") + "#" + a
        reason = ("the area ID is not in any catalog" if not mod
                  else f"{mod} review page with that area has not been generated")
        self.unlinked.append({"step": area["id"], "target": target_area, "module": mod, "state": "page_missing" if mod else "unknown",
                              "href": None, "reason": reason, "kind": "shared chapter"})
        return None

    def collect(self, proc, st) -> dict | None:
        """of(), also remembering an unlinkable result for the 'could not be linked' list."""
        h = self.of(proc, st)
        if h and not h["href"] and not any(u["step"] == st["full_id"] for u in self.unlinked):
            self.unlinked.append({"step": st["full_id"], **h})
        return h


def mermaid_flow(cat, proc, clicks=False, handovers: Handovers | None = None) -> str:
    """L4 flow. With clicks=True each box opens its step detail (#step-...) and a step that hands over to another
    process opens that process's flow (#flow-..., or the other module's review page). Click directives need a renderer
    that allows them (Mermaid securityLevel 'loose'); the review page also lists the same links as plain Markdown.
    Without handovers, only hand-overs inside this catalog are linked."""
    handovers = handovers or Handovers(cat, index={"flows": {}, "noflow": {}, "areas": {}})
    roles = cat["roles"]
    L = layout(proc, roles, measure=False)
    lines = ["flowchart LR"]
    for r in L["lanes"]:
        lines.append(f'  subgraph {_mid("lane_" + r)}["{_mlabel(roles[r]["name"])}"]')
        lines.append("    direction LR")
        for s in proc["steps"]:
            if s["lane"] != r:
                continue
            n, lab = _mid(s["id"]), _mlabel(step_label(s))
            shape = {"startEvent": f'(["{lab}"])', "endEvent": f'(["{lab}"])',
                     "exclusiveGateway": f'{{"{lab}"}}', "parallelGateway": f'{{"{lab}"}}'}.get(s["type"], f'["{lab}"]')
            lines.append(f"    {n}{shape}")
        lines.append("  end")
    for s in proc["steps"]:
        for nx in s["next"]:
            arrow = f'-->|"{_mlabel(nx["label"])}"|' if nx["label"] else "-->"
            lines.append(f"  {_mid(s['id'])} {arrow} {_mid(nx['to'])}")
    lines += ["  classDef ev fill:#e8f4ea,stroke:#2e7d32", "  classDef gw fill:#fff4d6,stroke:#b7791f",
              "  classDef sys fill:#eef2fb,stroke:#3b5bab", "  classDef next stroke:#1a56db,stroke-width:3px"]
    ev = [_mid(s["id"]) for s in proc["steps"] if s["type"] in EVENTS]
    gw = [_mid(s["id"]) for s in proc["steps"] if s["type"] in GATEWAYS]
    sy = [_mid(s["id"]) for s in proc["steps"] if s["type"] in TASKS and roles[s["lane"]]["kind"] == "system"]
    for cls, ids in (("ev", ev), ("gw", gw), ("sys", sy)):
        if ids:
            lines.append(f"  class {','.join(ids)} {cls}")
    if clicks:
        nxt = []
        for s in proc["steps"]:
            h = handovers.collect(proc, s)
            if h and h["href"]:
                lines.append(f'  click {_mid(s["id"])} href "{h["href"]}" "Open {_mlabel(h["target"])}"')
                nxt.append(_mid(s["id"]))
            elif not handovers.viewer:
                lines.append(f'  click {_mid(s["id"])} href "#{anchor("step", s["full_id"])}" "Step detail"')
        if nxt:
            lines.append(f"  class {','.join(nxt)} next")
    return "\n".join(lines)


def _l3_label(p) -> str:
    tag = "" if p["node_type"] == "process" else f" ({p['node_type']})"
    l4 = f"<br/>L4: {len(p['steps'])} steps" if is_process_flow(p) else ""
    return f"{_mlabel(p['id'] + ' ' + p['name'] + tag)}{l4}"


def _l3_classes(procs):
    cls = defaultdict(list)
    for p in procs:
        if p["relevance"] == "review":
            cls["review"].append(_mid(p["id"]))
        elif p["node_type"] in ("report", "reference", "inquiry"):
            cls["nonproc"].append(_mid(p["id"]))
        if is_process_flow(p):
            cls["l4"].append(_mid(p["id"]))
    return cls


MERMAID_CLASSES = ["  classDef review fill:#fdecea,stroke:#c0392b,stroke-dasharray:4 3",
                   "  classDef nonproc fill:#f4f4f4,stroke:#888,stroke-dasharray:2 2",
                   "  classDef l4 stroke:#2e7d32,stroke-width:3px"]


def mermaid_overview(cat, clicks=False) -> str:
    """Module overview as a tree, L1 -> L2 areas -> L3 entries, like the ArchiMate overview. With clicks=True an area
    opens its area section and an L3 entry with an L4 flow opens that flow. Labels and links are kept short because
    large modules have 200 or more L3 entries and Mermaid stops at 50,000 characters."""
    g = cat["guide"]
    root = _mid(g["id"])
    lines = ["flowchart LR", f'  {root}["{_mlabel(g["id"] + " " + g["name"])}"]']
    click_lines, all_procs = [], []
    for a in cat["areas"]:
        hdr = _mid(a["id"])
        n_proc = sum(1 for p in a["processes"] if p["node_type"] == "process")
        lines.append(f'  {root} --> {hdr}["{_mlabel(a["id"] + " " + a["name"])}<br/>{n_proc} processes"]')
        click_lines.append(f'  click {hdr} href "#{anchor("area", a["id"])}"')
        for p in a["processes"]:
            tag = "" if p["node_type"] == "process" else f" ({p['node_type']})"
            lines.append(f'  {hdr} --> {_mid(p["id"])}["{_mlabel(p["id"] + " " + p["name"] + tag)}"]')
            if is_process_flow(p):
                click_lines.append(f'  click {_mid(p["id"])} href "#{anchor("flow", p["id"])}"')
        all_procs += a["processes"]
    lines += MERMAID_CLASSES
    for c, ids in _l3_classes(all_procs).items():
        lines.append(f"  class {','.join(ids)} {c}")
    if clicks:
        lines += click_lines
    return "\n".join(lines)


def mermaid_area(cat, area, clicks=False, handovers: Handovers | None = None) -> str:
    lines = ["flowchart LR", f'  {_mid(area["id"])}["{_mlabel(area["id"] + " " + area["name"])}"]']
    if area.get("shared_with"):
        lines.append(f'  {_mid(area["id"])} -.-> {_mid(area["shared_with"])}["{_mlabel("Shared chapter: see " + area["shared_with"])}"]')
    for p in area["processes"]:
        lines.append(f'  {_mid(area["id"])} --> {_mid(p["id"])}["{_l3_label(p)}"]')
    lines += MERMAID_CLASSES
    for c, ids in _l3_classes(area["processes"]).items():
        lines.append(f"  class {','.join(ids)} {c}")
    if clicks:
        for p in area["processes"]:
            if is_process_flow(p):
                lines.append(f'  click {_mid(p["id"])} href "#{anchor("flow", p["id"])}" "Open the L4 flow"')
        if area.get("shared_with") and handovers is not None:
            href = handovers.area_href(area, area["shared_with"])
            if href:
                lines.append(f'  click {_mid(area["shared_with"])} href "{href}" "Open {_mlabel(area["shared_with"])}"')
    return "\n".join(lines)


def write_mermaid_review(cat, out: Path, index: dict | None = None) -> Path:
    g = cat["guide"]
    hand = Handovers(cat, out, index)
    n3 = sum(len(a["processes"]) for a in cat["areas"])
    process_count = sum(1 for _, p in iter_processes(cat) if p["node_type"] == "process")
    n4 = sum(len(p["steps"]) for _, p in iter_processes(cat) if p["node_type"] == "process")
    flows = [p for _, p in iter_processes(cat) if is_process_flow(p)]
    md = [f"# {g['id']} {g['name']} — process catalog review",
          "",
          f"**Source:** {g['product']}, *{g['title']}* ({g['source_release']} PDF; target release {g['target_release']}).  ",
          f"**Generated:** {dt.date.today().isoformat()} by rexflow. Edit the catalog, not this page.",
          "",
          f"> {g.get('version_note', '').strip()}",
          "",
          f"{len(cat['areas'])} areas, {n3} L3 entries ({process_count} processes), {n4} L4 process steps "
          f"drafted across {len(flows)} flow(s).",
          "",
          "**Legend:** red dashed = relevance flagged for review; grey dashed = report, inquiry or reference "
          "(not a process flow); thick green border = L4 flow drafted; thick blue border (flows) = the step hands over "
          "to another process.",
          "",
          "**Drilling down:** in a viewer that allows diagram links, click an area header to open the area, a green L3 "
          "box to open its L4 flow, and a flow step to open its detail (a blue step opens the process it continues in). "
          "The link lists under each diagram do the same in any viewer.",
          "",
          '<a id="module-overview"></a>', "## Module overview (L1 → L2 → L3)", "",
          "```mermaid", mermaid_overview(cat, clicks=True), "```", "",
          "**Areas:** " + " · ".join(f"[{a['id']}](#{anchor('area', a['id'])})" for a in cat["areas"]), ""]
    for a in cat["areas"]:
        page_bit = f", p.{a['page']}" if a.get("page") is not None else ""
        md += [f'<a id="{anchor("area", a["id"])}"></a>', f"## {a['id']} {a['name']} (chapter {a['chapter']}{page_bit})", "",
               "[↑ Module overview](#module-overview)", "",
               "```mermaid", mermaid_area(cat, a, clicks=True, handovers=hand), "```", ""]
        in_area = [p for p in a["processes"] if is_process_flow(p)]
        if in_area:
            md += ["**L4 flows:** " + " · ".join(f"[{p['id']}](#{anchor('flow', p['id'])})" for p in in_area), ""]
        flagged = [p for p in a["processes"] if p["relevance"] == "review"]
        for p in flagged:
            md.append(f"- **{p['id']}** relevance flag: {p['relevance_note']}")
        if flagged:
            md.append("")
    if flows:
        md += ["## L4 flows", ""]
        area_of = {p["id"]: a for a in cat["areas"] for p in a["processes"]}
        for p in flows:
            a = area_of[p["id"]]
            md += [f'<a id="{anchor("flow", p["id"])}"></a>', f"### {p['id']} {p['name']} — status: {p['status']}", "",
                   f"[↑ {a['id']} {a['name']}](#{anchor('area', a['id'])}) · [↑ Module overview](#module-overview)", "",
                   f"Source: {src_ref(cat, p.get('page'), p.get('doc'))} onward. Step numbers match the fit-gap workbook and BPMN/ArchiMate labels.", "",
                   "```mermaid", mermaid_flow(cat, p, clicks=True, handovers=hand), "```", ""]
            found = [(s, hand.collect(p, s)) for s in p["steps"]]
            found = [(s, h) for s, h in found if h]
            if found:
                md += ["**Continues in:** " + " · ".join(
                    (f"[{h['target']}]({h['href']}) (from {s['id']})" if h["href"]
                     else f"{h['target']} (from {s['id']}, not linked: {h['reason']})") for s, h in found), ""]
            md += ["| Step | Name | Role | Type | Source | Notes |", "|---|---|---|---|---|---|"]
            for s in p["steps"]:
                md.append(f'| <a id="{anchor("step", s["full_id"])}"></a>{s["id"]} | {_cell(s["name"])} | '
                          f'{_cell(cat["roles"][s["lane"]]["name"])} | {s["type"]} | {_cell(step_src(cat, s))} | {_cell(s.get("notes"))} |')
            md.append("")
    if hand.unlinked:
        md += ['<a id="unlinked-references"></a>', "## References that could not be linked", "",
               "These boxes name another process or chapter, but there is nothing to open. Each shows why.", "",
               "| Box | Refers to | Module | Why |", "|---|---|---|---|"]
        md += [f"| {_cell(u['step'])} | {_cell(u['target'])} | {_cell(u.get('module') or '-')} | {_cell(u['reason'])} |"
               for u in hand.unlinked]
        md.append("")
    out.write_text("\n".join(md), encoding="utf-8")
    return out


def _cell(v) -> str:
    return str(v or "").replace("|", "\\|").replace("\n", " ")


# ----------------------------------------------------------------------------- Excel

FIT = ["Fit", "Configure", "Extend", "Gap", "Not Applicable", "TBD"]
RESOLUTION = ["Standard", "Configuration", "Personalization", "Report", "Integration", "Extension",
              "Process Change", "Workaround", "Out of Scope"]
PRIORITY = ["Must", "Should", "Could", "Won't"]
STATUS_TEXT = {"skeleton": "L3 only", "l4-draft": "L4 draft - not reviewed", "reviewed": "Reviewed"}


def _read_fitgap_inputs(out: Path, in_cols):
    """Values people typed into the input columns of an existing fit-gap workbook, keyed by Catalog ID,
    plus rows already in its Archive sheet."""
    from openpyxl import load_workbook
    kept, archived = {}, []
    if not out.exists():
        return kept, archived
    wb = load_workbook(out)
    if "Process Catalog" in wb.sheetnames:
        ws = wb["Process Catalog"]
        hdr = [c.value for c in ws[1]]
        for r in ws.iter_rows(min_row=2, values_only=True):
            rec = dict(zip(hdr, r))
            vals = {c: rec.get(c) for c in in_cols if rec.get(c) not in (None, "")}
            if rec.get("Catalog ID") and vals:
                kept[rec["Catalog ID"]] = {"Catalog ID": rec["Catalog ID"], "L3 Process": rec.get("L3 Process"),
                                           "L4 Step": rec.get("L4 Step"), **vals}
    if "Archive" in wb.sheetnames:
        ws = wb["Archive"]
        hdr = [c.value for c in ws[1]]
        archived = [dict(zip(hdr, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r and r[0]]
    return kept, archived


def _linked_answers(qids, answer_status):
    if not qids or not answer_status:
        return ""
    cnt = defaultdict(int)
    for q in qids:
        cnt[answer_status.get(q, "Unanswered")] += 1
    parts = [f"{cnt[k]} {lbl}" for k, lbl in (("Captured", "captured"), ("Stale", "stale"), ("Unanswered", "open")) if cnt[k]]
    return ", ".join(parts)


def write_xlsx(cat, out: Path, l3_to_q=None, answer_status=None) -> Path:
    """Regenerates the fit-gap workbook. Input columns are carried forward from the existing file by Catalog ID;
    values on IDs that no longer exist go to the Archive sheet; the previous file is backed up first."""
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    g, roles = cat["guide"], cat["roles"]
    l3_to_q = l3_to_q or {}
    qrefs = lambda pid: ", ".join(sorted(set(l3_to_q.get(pid, [])), key=lambda q: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", q)]))
    F = "Arial"
    hdr_fill = PatternFill("solid", fgColor="1F3864")
    in_hdr_fill = PatternFill("solid", fgColor="7F6000")
    in_fill = PatternFill("solid", fgColor="FFF9DB")
    l2_fill = PatternFill("solid", fgColor="D9E1F2")
    rev_fill = PatternFill("solid", fgColor="FCE4E4")
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")
    hfont = Font(name=F, bold=True, color="FFFFFF")
    base = Font(name=F, size=10)
    bold = Font(name=F, size=10, bold=True)

    wb = Workbook()

    # -- How to Use
    hw = wb.active
    hw.title = "How to Use"
    rows = [
        (f"{g['id']} {g['name']} — Fit-Gap Process Catalog", "title"),
        (f"Source: {g['product']}, {g['title']}, {g['source_release']} PDF (target release {g['target_release']}).", ""),
        (g.get("version_note", "").strip(), "warn"),
        ("", ""),
        ("Purpose", "h"),
        ("Reference process catalog derived from Oracle's user guide, for ERP fit-gap workshops. It describes how Oracle "
         "expects the work to flow, not the business's current or future process.", ""),
        ("", ""),
        ("Levels", "h"),
        ("L1 = process family (this workbook). L2 = area (guide chapter). L3 = process (chapter section). "
         "L4 = step within an L3 flow. L4 rows are grouped under their L3; use the outline buttons (1/2) at left to expand.", ""),
        ("", ""),
        ("What to edit", "h"),
        ("Edit ONLY the yellow columns (Fit Status through Open Question) on the Process Catalog sheet. Blue-header columns are "
         "generated from the catalog; changes there are lost at the next regeneration.", ""),
        ("Assess at L4 where L4 exists; otherwise at L3. Leave L2 rows blank. The Summary sheet counts what you enter.", ""),
        ("", ""),
        ("Fit Status values", "h"),
        ("Fit = works as delivered. Configure = met through setup. Extend = needs extension, integration or report. "
         "Gap = cannot be met in Oracle. Not Applicable = the business does not do this. TBD = not yet decided.", ""),
        ("Priority uses MoSCoW: Must, Should, Could, Won't.", ""),
        ("", ""),
        ("Sources", "h"),
        ("Source Ref shows either a page in the source PDF or 'web:' plus an Oracle help topic (Source URL links to it). "
         "Web topics come from the release shown; any release earlier than the target should be spot-checked.", ""),
        ("", ""),
        ("Example of a completed row (illustrative only — not a real assessment)", "h"),
    ]
    r = 1
    for text, kind in rows:
        c = hw.cell(row=r, column=1, value=text)
        c.font = {"title": Font(name=F, size=14, bold=True), "h": Font(name=F, size=11, bold=True, color="1F3864"),
                  "warn": Font(name=F, size=10, italic=True, color="9C0006")}.get(kind, base)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        r += 1
    ex_hdr = ["Catalog ID", "L4 Step", "Fit Status", "Resolution Type", "Priority", "Business Current-State Notes", "Gap Description"]
    ex_val = ["C2C-BIL-02-S10", "[S10] Set Pending Approval and route to designated approver", "Configure", "Configuration",
              "Must", "Finance supervisor approves manual invoices over $5,000 by email today",
              "None if a User Approval rule over $5,000 is configured; confirm approver list with Finance"]
    for j, (h, v) in enumerate(zip(ex_hdr, ex_val), 1):
        hc, vc = hw.cell(row=r, column=j, value=h), hw.cell(row=r + 1, column=j, value=v)
        hc.font, hc.fill, hc.border = hfont, in_hdr_fill, box
        vc.font, vc.fill, vc.border, vc.alignment = Font(name=F, size=10, italic=True), in_fill, box, wrap
    hw.column_dimensions["A"].width = 110
    for col in "BCDEFG":
        hw.column_dimensions[col].width = 28
    hw.row_dimensions[r + 1].height = 45

    # -- Process Catalog
    ws = wb.create_sheet("Process Catalog")
    gen_cols = ["Catalog ID", "Level", "Area Code", "L2 Area", "L3 Process", "L4 Step", "Type", "Actor / Lane",
                "System / App Service", "Source Ref", "Source URL", "Relevance", "Analyst Note", "Build Status",
                "Questionnaire Refs", "Linked Answers"]
    in_cols = ["Fit Status", "Resolution Type", "Priority", "Business Current-State Notes", "Gap Description",
               "Workshop Owner", "Decision Date", "Open Question"]
    widths = [17, 6, 7, 26, 34, 48, 16, 26, 28, 22, 12, 10, 44, 16, 18, 20, 13, 16, 9, 40, 40, 18, 12, 36]
    for j, h in enumerate(gen_cols + in_cols, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font, c.border = hfont, box
        c.fill = hdr_fill if j <= len(gen_cols) else in_hdr_fill
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = widths[j - 1]
    ws.cell(row=1, column=6).comment = Comment("Step labels match BPMN and ArchiMate diagram labels.", "rexflow")
    ws.cell(row=1, column=15).comment = Comment("Questions in the AR assessment questionnaire whose answers inform this "
                                                "process. L4 rows inherit their L3's questions.", "rexflow")
    ws.cell(row=1, column=14).comment = Comment("L3 only = no L4 flow built yet. L4 draft = built from source, "
                                                "not yet reviewed with you.", "rexflow")
    ncols = len(gen_cols) + len(in_cols)
    r = 2
    for area in cat["areas"]:
        shared = (f"Shared chapter: modeled once as {area['shared_with']}; use those processes" if area.get("shared_with") else "")
        vals = [area["id"], "L2", area["code"], area["name"], "", "", "area", "", "", src_ref(cat, area.get("page"), area.get("doc")), "", "", shared, "", "", ""]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font, c.fill, c.border, c.alignment = bold, l2_fill, box, wrap
        for j in range(len(gen_cols) + 1, ncols + 1):
            ws.cell(row=r, column=j).fill = l2_fill
            ws.cell(row=r, column=j).border = box
        r += 1
        for p in area["processes"]:
            note = "; ".join(x for x in [p.get("relevance_note"), p.get("notes")] if x)
            vals = [p["id"], "L3", area["code"], area["name"], p["name"], "", p["node_type"],
                    roles[p["primary_role"]]["name"] + " (proposed)" if p.get("primary_role") else "", "",
                    src_ref(cat, p.get("page"), p.get("doc")), "", p["relevance"], note, STATUS_TEXT[p["status"]], qrefs(p["id"]),
                    _linked_answers(l3_to_q.get(p["id"]), answer_status)]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v)
                c.font, c.border, c.alignment = (bold if j == 5 else base), box, wrap
                if p["relevance"] == "review" and j <= len(gen_cols):
                    c.fill = rev_fill
            for j in range(len(gen_cols) + 1, ncols + 1):
                c = ws.cell(row=r, column=j)
                c.fill, c.border, c.font, c.alignment = in_fill, box, base, wrap
            r += 1
            for s in p["steps"]:
                lane = roles[s["lane"]]
                sysv = (s.get("app_service") or lane["name"]) if lane["kind"] == "system" else ""
                vals = [s["full_id"], "L4", area["code"], area["name"], p["name"], step_label(s), s["type"],
                        lane["name"], sysv, step_src(cat, s), "link" if "ref" in s else "", p["relevance"],
                        s.get("notes", ""), STATUS_TEXT[p["status"]], qrefs(p["id"]), ""]
                for j, v in enumerate(vals, 1):
                    c = ws.cell(row=r, column=j, value=v)
                    c.font, c.border, c.alignment = base, box, wrap
                if "ref" in s:
                    lc = ws.cell(row=r, column=11)
                    lc.hyperlink = step_url(cat, s)
                    lc.font = Font(name=F, size=10, color="0563C1", underline="single")
                for j in range(len(gen_cols) + 1, ncols + 1):
                    c = ws.cell(row=r, column=j)
                    c.fill, c.border, c.font, c.alignment = in_fill, box, base, wrap
                ws.row_dimensions[r].outlineLevel = 1
                r += 1
    last = r - 1
    # carry forward what people typed, by Catalog ID. A pillar-prefixed file wins; otherwise
    # read the earlier unprefixed name, or the file under another pillar, in this folder.
    source = out
    if not source.exists():
        earlier = ws_layout.stale_module_files(out.parent, g["id"], "fit_gap.xlsx", out)
        legacy = out.parent / f"{g['id'].upper()}_fit_gap.xlsx"
        source = legacy if legacy in earlier else (earlier[0] if earlier else out)
    kept, archived = _read_fitgap_inputs(source, in_cols)
    present = set()
    for rr in range(2, last + 1):
        cid = ws.cell(row=rr, column=1).value
        present.add(cid)
        for j, c in enumerate(in_cols, len(gen_cols) + 1):
            if cid in kept and c in kept[cid]:
                ws.cell(row=rr, column=j).value = kept[cid][c]
    retired = [k for k in kept if k not in present]
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{last}"
    ws.sheet_properties.outlinePr.summaryBelow = False
    fit_col = get_column_letter(len(gen_cols) + 1)
    res_col = get_column_letter(len(gen_cols) + 2)
    pri_col = get_column_letter(len(gen_cols) + 3)
    date_col = get_column_letter(len(gen_cols) + 7)
    for col, lst_col, n in ((fit_col, "A", len(FIT)), (res_col, "B", len(RESOLUTION)), (pri_col, "C", len(PRIORITY))):
        dv = DataValidation(type="list", formula1=f"=Lookups!${lst_col}$2:${lst_col}${n + 1}", allow_blank=True,
                            showErrorMessage=True, errorTitle="Pick from list",
                            error="Choose a value from the list (see Lookups sheet).")
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{last + 500}")
    dvd = DataValidation(type="date", operator="greaterThan", formula1="DATE(2020,1,1)", allow_blank=True)
    ws.add_data_validation(dvd)
    dvd.add(f"{date_col}2:{date_col}{last + 500}")
    for rr in range(2, last + 1):
        ws.cell(row=rr, column=len(gen_cols) + 7).number_format = "yyyy-mm-dd"

    # -- Lookups
    lk = wb.create_sheet("Lookups")
    for j, (h, lst) in enumerate((("Fit Status", FIT), ("Resolution Type", RESOLUTION), ("Priority", PRIORITY)), 1):
        c = lk.cell(row=1, column=j, value=h)
        c.font, c.fill = hfont, hdr_fill
        for i, v in enumerate(lst, 2):
            lk.cell(row=i, column=j, value=v).font = base
        lk.column_dimensions[get_column_letter(j)].width = 20

    # -- Summary (formulas)
    sm = wb.create_sheet("Summary", 1)
    heads = ["Area Code", "L2 Area", "L3 Processes", "L4 Steps", "Rows to Assess"] + FIT + ["Assessed", "% Assessed"]
    for j, h in enumerate(heads, 1):
        c = sm.cell(row=1, column=j, value=h)
        c.font, c.fill, c.border = hfont, hdr_fill, box
        c.alignment = Alignment(wrap_text=True, vertical="center")
        sm.column_dimensions[get_column_letter(j)].width = 11 if j > 2 else (10 if j == 1 else 38)
    PC = "'Process Catalog'"
    lvl, area_c, fit_rng = f"{PC}!$B$2:$B${last}", f"{PC}!$C$2:$C${last}", f"{PC}!${fit_col}$2:${fit_col}${last}"
    for i, area in enumerate(cat["areas"], 2):
        sm.cell(row=i, column=1, value=area["code"])
        sm.cell(row=i, column=2, value=area["name"])
        sm.cell(row=i, column=3, value=f'=COUNTIFS({lvl},"L3",{area_c},$A{i})')
        sm.cell(row=i, column=4, value=f'=COUNTIFS({lvl},"L4",{area_c},$A{i})')
        # assess L4 where present, else L3: rows to assess = L4 rows + L3 rows that have no L4 children
        sm.cell(row=i, column=5, value=f"=D{i}+C{i}-{_l3_with_l4(cat, area)}")
        for k, fv in enumerate(FIT):
            col = get_column_letter(6 + k)
            sm[f"{col}{i}"] = f'=COUNTIFS({area_c},$A{i},{fit_rng},"{fv}")'
        a_col = get_column_letter(6 + len(FIT))
        sm[f"{a_col}{i}"] = f"=SUM({get_column_letter(6)}{i}:{get_column_letter(5 + len(FIT))}{i})"
        p_col = get_column_letter(7 + len(FIT))
        sm[f"{p_col}{i}"] = f"=IF(E{i}=0,0,{a_col}{i}/E{i})"
        sm[f"{p_col}{i}"].number_format = "0.0%"
        for j in range(1, len(heads) + 1):
            sm.cell(row=i, column=j).font = base
            sm.cell(row=i, column=j).border = box
    tr = len(cat["areas"]) + 2
    sm.cell(row=tr, column=2, value="Total").font = bold
    for j in range(3, len(heads)):
        col = get_column_letter(j)
        sm[f"{col}{tr}"] = f"=SUM({col}2:{col}{tr - 1})"
    p_col, a_col = get_column_letter(7 + len(FIT)), get_column_letter(6 + len(FIT))
    sm[f"{p_col}{tr}"] = f"=IF(E{tr}=0,0,{a_col}{tr}/E{tr})"
    sm[f"{p_col}{tr}"].number_format = "0.0%"
    for j in range(1, len(heads) + 1):
        sm.cell(row=tr, column=j).font = bold
        sm.cell(row=tr, column=j).border = box
    note = sm.cell(row=tr + 2, column=1, value=(
        "Rows to Assess = L4 steps plus L3 processes that have no L4 flow (L3 rows with L4 children are assessed at step "
        "level). Counts include every row with a Fit Status, so an L3 marked while its L4 steps are also marked is "
        "double-counted — assess at one level per process."))
    note.font = Font(name=F, size=9, italic=True)
    sm.merge_cells(start_row=tr + 2, start_column=1, end_row=tr + 2, end_column=len(heads))
    note.alignment = Alignment(wrap_text=True)
    sm.row_dimensions[tr + 2].height = 42
    sm.freeze_panes = "C2"

    # -- Roles
    rs = wb.create_sheet("Roles")
    rh = ["Key", "Name", "Kind", "Oracle Predefined", "Used As Lane In", "Proposed Owner Of (L3)", "Note", "Source"]
    for j, h in enumerate(rh, 1):
        c = rs.cell(row=1, column=j, value=h)
        c.font, c.fill, c.border = hfont, hdr_fill, box
    lane_use, owner_use = defaultdict(set), defaultdict(list)
    for _, p in iter_processes(cat):
        if p.get("primary_role"):
            owner_use[p["primary_role"]].append(p["id"])
        for s in p["steps"]:
            lane_use[s["lane"]].add(p["id"])
    for i, (k, v) in enumerate(roles.items(), 2):
        vals = [k, v["name"], v["kind"], {True: "Yes - verify", False: "No (custom)"}.get(v.get("oracle_predefined"), "n/a"),
                ", ".join(sorted(lane_use[k])), ", ".join(owner_use[k]), v.get("note", ""), v.get("source", "")]
        for j, val in enumerate(vals, 1):
            c = rs.cell(row=i, column=j, value=val)
            c.font, c.border, c.alignment = base, box, wrap
    for j, w in enumerate([14, 34, 10, 14, 22, 50, 50, 40], 1):
        rs.column_dimensions[get_column_letter(j)].width = w
    rs.freeze_panes = "B2"

    # -- Sources
    so = wb.create_sheet("Sources")
    srows = [("Item", "Value"), ("Guide", f"{g['product']} — {g['title']}"),
             ("Source document", g["source_doc"]), ("Target release index", g["target_index"]),
             ("Source release", g["source_release"]), ("Target release", g["target_release"]),
             ("Version note", g.get("version_note", "").strip()), ("Generated", dt.date.today().isoformat()), ("", ""),
             ("Chapter", "Area / start page")]
    for a in cat["areas"]:
        page_bit = f" — p.{a['page']}" if a.get("page") is not None else ""
        srows.append((f"Ch.{a['chapter']}", f"{a['id']} {a['name']}{page_bit}"))
    for i, (a, b) in enumerate(srows, 1):
        ca, cb = so.cell(row=i, column=1, value=a), so.cell(row=i, column=2, value=b)
        ca.font = cb.font = bold if i in (1, 10) else base
        cb.alignment = wrap
    so.column_dimensions["A"].width = 22
    so.column_dimensions["B"].width = 110

    for sh in wb.worksheets:
        sh.sheet_view.zoomScale = 90
    arc = wb.create_sheet("Archive")
    acols = ["Catalog ID", "L3 Process", "L4 Step"] + in_cols + ["Archived On"]
    for j, h in enumerate(acols, 1):
        c = arc.cell(row=1, column=j, value=h)
        c.font, c.fill = hfont, hdr_fill
        arc.column_dimensions[get_column_letter(j)].width = 18
    today_s = dt.date.today().isoformat()
    arows = archived + [{**kept[k], "Archived On": today_s} for k in retired]
    for i, rec in enumerate(arows, 2):
        for j, h in enumerate(acols, 1):
            arc.cell(row=i, column=j, value=rec.get(h)).font = base
    wb.move_sheet("Lookups", offset=len(wb.worksheets))
    if out.exists():
        import shutil
        bdir = out.parent / ".backup"
        bdir.mkdir(exist_ok=True)
        shutil.copy2(out, bdir / f"{out.stem}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}{out.suffix}")
    wb.save(out)
    return out


def _l3_with_l4(cat, area) -> int:
    return sum(1 for p in area["processes"] if is_process_flow(p))


# ----------------------------------------------------------------------------- preview

def write_preview(cat, proc, out: Path) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Polygon, Circle, Rectangle
    import textwrap

    roles = cat["roles"]
    L = layout(proc, roles)
    p = L["pool"]
    fig_w, fig_h = (p["x"] + p["w"] + 40) / 100, (p["y"] + p["h"] + 40) / 100
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=110)
    ax.set_xlim(0, p["x"] + p["w"] + 40)
    ax.set_ylim(p["y"] + p["h"] + 40, 0)
    ax.axis("off")
    ax.add_patch(Rectangle((p["x"], p["y"]), p["w"], p["h"], fill=False, lw=1.2))
    for r, b in L["lane_boxes"].items():
        ax.add_patch(Rectangle((b["x"], b["y"]), b["w"], b["h"], fill=False, lw=0.8))
        ax.text(b["x"] + 12, b["y"] + b["h"] / 2, roles[r]["name"], rotation=90, va="center", ha="center", fontsize=7)
    for e in L["edges"]:
        xs, ys = zip(*e["pts"])
        ax.plot(xs, ys, color="#444", lw=0.9)
        ax.annotate("", xy=e["pts"][-1], xytext=e["pts"][-2], arrowprops=dict(arrowstyle="->", color="#444", lw=0.9))
        if e["label"]:
            lx, ly = e["lpos"]
            ax.text(lx, ly + 10, e["label"], fontsize=6, color="#8a4b00")
    for s in proc["steps"]:
        b = L["boxes"][s["id"]]
        if b["kind"] == "task":
            fc = "#eef2fb" if roles[s["lane"]]["kind"] == "system" else "white"
            ax.add_patch(FancyBboxPatch((b["x"], b["y"]), b["w"], b["h"], boxstyle="round,pad=0,rounding_size=8", fc=fc, ec="#333"))
            ax.text(b["cx"], b["cy"], "\n".join(textwrap.wrap(step_label(s), 22)), ha="center", va="center", fontsize=6)
        elif b["kind"] == "gateway":
            cx, cy = b["cx"], b["cy"]
            ax.add_patch(Polygon([(cx, cy - 25), (cx + 25, cy), (cx, cy + 25), (cx - 25, cy)], fc="#fff4d6", ec="#333"))
            ax.text(cx, cy + 34, "\n".join(textwrap.wrap(step_label(s), 24)), ha="center", va="top", fontsize=6)
        else:
            ax.add_patch(Circle((b["cx"], b["cy"]), 18, fc="#e8f4ea", ec="#333", lw=2.5 if s["type"] == "endEvent" else 1))
            ax.text(b["cx"], b["cy"] + 24, "\n".join(textwrap.wrap(step_label(s), 24)), ha="center", va="top", fontsize=6)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------- questionnaire

def load_questionnaire(path: Path, guide_id):
    """guide_id: one guide ID or a list of them. A questionnaire may reference processes in several catalogs."""
    """Parse a questionnaire .md: '- **<process code>-Qn** ...' followed by a '*Catalog:* ...' line.
    Returns (question -> [L3 ids], L3 id -> [questions], questions without a Catalog line)."""
    q_to_l3, l3_to_q, missing, current = {}, defaultdict(list), [], None
    # Q-suffixed IDs (C2C-PAY-Q4) and the legacy HCM IDs without the Q (HRS-01, PRL-12)
    qid_re = re.compile(r"^- \*\*([A-Z0-9]+(?:-[A-Z0-9]+)*-(?:Q\d+|\d+))\*\*")
    ref_re = re.compile(r"\b[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2}\b")
    for line in path.read_text(encoding="utf-8").splitlines():
        m = qid_re.match(line.strip())
        if m:
            current = m.group(1)
            q_to_l3.setdefault(current, None)
            continue
        if current and line.strip().startswith("*Catalog:*"):
            refs = sorted(set(ref_re.findall(line)))
            q_to_l3[current] = refs
            for r in refs:
                l3_to_q[r].append(current)
    missing = [q for q, v in q_to_l3.items() if v is None]
    return q_to_l3, l3_to_q, missing


def questionnaire_report(cat, q_to_l3, l3_to_q, missing, known=None):
    """known: optional set of valid process IDs across all catalogs (for cross-guide references)."""
    known = known or {p["id"] for _, p in iter_processes(cat)}
    errors, gaps = [], []
    for q, refs in q_to_l3.items():
        for r in refs or []:
            if r not in known:
                errors.append(f"{q} references unknown catalog id {r}")
    for q in missing:
        errors.append(f"{q} has no *Catalog:* line")
    for area, p in iter_processes(cat):
        if p["node_type"] != "reference" and not l3_to_q.get(p["id"]):
            gaps.append(f"{p['id']} {p['name']} ({p['relevance']})")
    return errors, gaps


# ----------------------------------------------------------------------------- CLI

def schema_check(xsd_dir: Path, bpmn_files, archi_file):
    from lxml import etree
    results = []
    bs = etree.XMLSchema(etree.parse(str(xsd_dir / "BPMN20.xsd")))
    for f in bpmn_files:
        ok = bs.validate(etree.parse(str(f)))
        results.append((f.name, ok, "" if ok else str(bs.error_log.last_error)))
    if archi_file:
        a = etree.XMLSchema(etree.parse(str(xsd_dir / "archimate3_Diagram.xsd")))
        ok = a.validate(etree.parse(str(archi_file)))
        results.append((archi_file.name, ok, "" if ok else str(a.error_log.last_error)))
    return results


def _retire_earlier(directory: Path, module_id: str, suffix: str, keep: Path) -> None:
    """Back up and remove this module's earlier file name in the same folder."""
    import shutil
    for stale in ws_layout.stale_module_files(directory, module_id, suffix, keep):
        bdir = directory / ".backup"
        bdir.mkdir(exist_ok=True)
        shutil.copy2(stale, bdir / f"{stale.stem}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}{stale.suffix}")
        stale.unlink()
        print("removed earlier export", stale.name)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", required=True, type=Path)
    ap.add_argument("--roles", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=ws_layout.OUTPUT)
    ap.add_argument("--formats", default="xlsx,archimate,mermaid,bpmn,vsdx")
    ap.add_argument("--xsd", type=Path, help="folder with BPMN20.xsd and archimate3_Diagram.xsd to validate output")
    ap.add_argument("--archi-rules", type=Path, help="folder with Archi 5.7 rule files; runs archi_check on the ArchiMate output")
    ap.add_argument("--flags", type=Path, default=ws_layout.FLAGS,
                    help="viewer scope flags file; sets the In Scope attribute of the ArchiMate elements")
    ap.add_argument("--questionnaire", type=Path, help="questionnaire .md with *Catalog:* lines; adds Questionnaire Refs and a coverage report")
    ap.add_argument("--check", action="store_true", help="validate catalog only")
    a = ap.parse_args(argv)
    try:
        cat = load(a.catalog, a.roles)
    except CatalogError as e:
        print(e, file=sys.stderr)
        return 2
    gid = cat["guide"]["id"]
    n3 = sum(len(x["processes"]) for x in cat["areas"])
    n4 = sum(len(p["steps"]) for _, p in iter_processes(cat) if p["node_type"] == "process")
    print(f"catalog OK: {gid} — {len(cat['areas'])} areas, {n3} L3 entries, {n4} L4 process steps")
    if a.check:
        return 0
    l3_to_q, qbad = {}, 0
    if a.questionnaire:
        q_to_l3, l3_to_q, qmissing = load_questionnaire(a.questionnaire, gid)
        qerrs, qgaps = questionnaire_report(cat, q_to_l3, l3_to_q, qmissing)
        print(f"questionnaire: {len(q_to_l3)} questions, {len(l3_to_q)} of {n3} L3 covered")
        for e in qerrs:
            print("questionnaire ERROR", e)
        for gp in qgaps:
            print("questionnaire GAP  ", gp)
        qbad = bool(qerrs)
    fm = set(a.formats.split(","))
    mod_out = ws_layout.module_dir(gid, a.out)
    mod_out.mkdir(parents=True, exist_ok=True)
    bpmn_files, archi_file = [], None
    if fm & {"xlsx", "vsdx", "mermaid", "archimate"} and ws_layout.pillar_of(gid) == ws_layout.UNASSIGNED:
        print(f"pillar WARN  {gid} is not listed in any pillar in {ws_layout.APPLICATIONS.name}; "
              f"file name is prefixed {ws_layout.UNASSIGNED}")
    if "xlsx" in fm:
        fit_gap = mod_out / ws_layout.module_filename(gid, "fit_gap.xlsx")
        print("wrote", write_xlsx(cat, fit_gap, l3_to_q))
        _retire_earlier(mod_out, gid, "fit_gap.xlsx", fit_gap)
    if "archimate" in fm:
        archi_out = ws_layout.archi_dir(gid, a.out)
        archi_out.mkdir(parents=True, exist_ok=True)
        archi_file = Archi(cat, scope=load_scope(a.flags)).build().write(archi_out / ws_layout.archi_filename(gid))
        print("wrote", archi_file)
        # earlier exports: the module folder, this application folder, and the flat output/archi folder
        for stale in [*ws_layout.stale_archi_files(archi_out, gid, keep=archi_file),
                      *ws_layout.stale_archi_files(ws_layout.old_archi_dir(gid, a.out), gid, keep=archi_file),
                      *ws_layout.stale_archi_files(mod_out, gid, keep=archi_file),
                      *ws_layout.stale_archi_files(a.out / "archi", gid, keep=archi_file)]:
            stale.unlink()
            print("removed earlier export", stale.name)
    if "vsdx" in fm:
        from vsdx_writer import write_vsdx
        visio = mod_out / ws_layout.module_filename(gid, "process_flows.vsdx")
        print("wrote", write_vsdx(cat, visio))
        _retire_earlier(mod_out, gid, "process_flows.vsdx", visio)
    if "mermaid" in fm:
        review = mod_out / ws_layout.module_filename(gid, "review.md")
        print("wrote", write_mermaid_review(cat, review))
        _retire_earlier(mod_out, gid, "review.md", review)
    for _, p in iter_processes(cat):
        if not is_process_flow(p):
            continue
        if "bpmn" in fm:
            bpmn_files.append(write_bpmn(cat, p, mod_out / "bpmn" / f"{p['id']}.bpmn"))
            print("wrote", bpmn_files[-1])
        if "preview" in fm:
            print("wrote", write_preview(cat, p, mod_out / "preview" / f"{p['id']}.png"))
    bad = qbad
    if a.archi_rules and archi_file:
        from archi_check import check as archi_check
        errs, warns, _ = archi_check(archi_file, a.archi_rules)
        for w in warns:
            print("archi WARN ", w)
        for e in errs:
            print("archi ERROR", e)
        print(f"archi 5.7 {'OK  ' if not errs else 'FAIL'} {archi_file.name} ({len(errs)} errors, {len(warns)} warnings)")
        bad += bool(errs)
    if a.xsd:
        for name, ok, err in schema_check(a.xsd, bpmn_files, archi_file):
            print(f"schema {'OK  ' if ok else 'FAIL'} {name} {err}")
            bad += not ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
