#!/usr/bin/env python3
"""
Scope workshop pack: one workbook listing every scope decision the workshop has to make.

    cd generator
    python scope_workshop_pack.py --config ../../data/collected/discovery.yaml --out ../../dist/web/output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx

Module decisions: modules with no business scope decision (NOT_ASSESSED) and modules whose every row is marked `review`.
Row decisions: `review` rows in the other modules. Each row carries the reason (the catalog's relevance_note) and the
questions linked to it. Decision, Decided by, Date and Notes are typed in by the workshop; a rerun keeps them,
matched by Module ID or Process ID, so the pack can be regenerated after catalog changes.
"""
import argparse
import datetime
import layout
from collections import Counter
from pathlib import Path

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# Modules the project cataloged with no business scope decision yet (Module_Scope_by_Pillar.md, 2026-10-06).
NOT_ASSESSED = {"OPI", "WFS", "LRN", "DSK", "HDK", "WHS", "WEL", "VOL", "CDP", "PZN", "PFF", "RMC", "CRV", "PRI"}
DECISIONS = ["In scope", "Out of scope", "Defer to phase 2", "Partly in scope (see notes)", "Need more information"]
INPUT_COLS = ["Decision", "Decided by", "Date", "Notes"]

FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F4E79")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _font(**kw):
    return Font(name=FONT, size=kw.pop("size", 10), **kw)


def _load(cfg_path: Path):
    root = cfg_path.parent
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    pillars = {}
    viewer = layout.APPLICATIONS
    if viewer.exists():
        for app in yaml.safe_load(viewer.read_text(encoding="utf-8")).get("applications") or []:
            for p in app.get("pillars") or []:
                for mid in p["modules"]:
                    pillars[mid] = p["name"]
    links, first_q = {}, {}
    for m in cfg.get("modules", []):
        doc = yaml.safe_load((root / m["questions"]).read_text(encoding="utf-8"))
        for sec in doc.get("sections", []):
            for q in sec.get("questions", []):
                if not isinstance(q, dict) or "id" not in q:
                    continue
                first_q.setdefault(m["prefix"], q)
                for pid in q.get("catalog") or []:
                    links.setdefault(pid, []).append(q["id"])
    cats = [yaml.safe_load((root / e["catalog"]).read_text(encoding="utf-8")) for e in cfg["catalogs"]]
    return cats, pillars, links, first_q


def build_rows(cats, pillars, links, first_q):
    modules, rows = [], []
    for cat in cats:
        g = cat["guide"]
        gid = g["id"]
        procs = [(a, p) for a in cat["areas"] for p in a.get("processes", [])]
        review = [(a, p) for a, p in procs if p.get("relevance") == "review"]
        nonref = [p for _, p in procs if p.get("doc") != "cfx"]
        whole = bool(review) and len(review) == len(nonref)
        if gid in NOT_ASSESSED or whole:
            # The module-level reason is the note most of its review rows share (a few rows carry AI or
            # jurisdiction notes of their own).
            notes = [n for n, _ in Counter(p.get("relevance_note") for _, p in review if p.get("relevance_note"))
                     .most_common()]
            if gid in NOT_ASSESSED:
                status = "Not assessed"
                why = ("Oracle publishes this module, but the business has not said whether it needs it."
                       + (" Analyst note: " + notes[0] if whole and notes else ""))
            else:
                status = "In scope, whole module flagged review"
                why = notes[0] if notes else "Every row is marked review."
            q = first_q.get(gid) or {}
            modules.append({
                "Pillar": pillars.get(gid, "Unassigned"), "Module ID": gid, "Module": g["name"],
                "Scope status": status, "Why it needs a decision": why, "L3 rows": len(nonref),
                "Rows marked review": len(review), "Scope question ID": q.get("id", ""),
                "Scope question": " ".join(str(q.get("text", "")).split()),
            })
            continue
        for a, p in review:
            rows.append({
                "Pillar": pillars.get(gid, "Unassigned"), "Module ID": gid, "Module": g["name"],
                "Area": a["name"], "Process ID": p["id"], "Process": p["name"],
                "Why it needs a decision": p.get("relevance_note") or "Marked review.",
                "Linked questions": ", ".join(links.get(p["id"], [])) or "None",
            })
    order = {"ERP / Finance": 0, "SCM": 1, "HCM": 2, "Public Sector": 3, "Cross-cutting (Security and Controls)": 4}
    modules.sort(key=lambda r: (order.get(r["Pillar"], 9), r["Scope status"], r["Module ID"]))
    rows.sort(key=lambda r: (order.get(r["Pillar"], 9), r["Module ID"], r["Process ID"]))
    return modules, rows


def _typed(path: Path) -> dict:
    """Decisions already typed into an earlier pack, keyed by (sheet, key)."""
    kept = {}
    if not path.exists():
        return kept
    wb = load_workbook(path)
    for sheet, key in (("Module decisions", "Module ID"), ("Row decisions", "Process ID")):
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        head = [c.value for c in ws[1]]
        if key not in head:
            continue
        for row in ws.iter_rows(min_row=2, values_only=True):
            rec = dict(zip(head, row))
            vals = {c: rec.get(c) for c in INPUT_COLS if rec.get(c) not in (None, "")}
            if rec.get(key) and vals:
                kept[(sheet, rec[key])] = vals
    return kept


def _table(ws, cols, records, widths, kept, sheet, key):
    for i, name in enumerate(cols, 1):
        c = ws.cell(row=1, column=i, value=name)
        c.font = _font(bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = widths.get(name, 14)
    restored = 0
    for r, rec in enumerate(records, 2):
        typed = kept.get((sheet, rec[key]), {})
        restored += bool(typed)
        for i, name in enumerate(cols, 1):
            value = typed.get(name) if name in INPUT_COLS else rec.get(name)
            c = ws.cell(row=r, column=i, value=value)
            c.font = _font()
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
            if name in INPUT_COLS:
                c.fill = INPUT_FILL
            if name == "Date":
                c.number_format = "yyyy-mm-dd"
    last = len(records) + 1
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last}"
    dv = DataValidation(type="list", formula1='"' + ",".join(DECISIONS) + '"', allow_blank=True,
                        errorTitle="Decision", error="Choose a decision from the list.",
                        promptTitle="Decision", prompt="Choose from the list.")
    ws.add_data_validation(dv)
    dcol = get_column_letter(cols.index("Decision") + 1)
    dv.add(f"{dcol}2:{dcol}{max(last, 2)}")
    return restored


def _readme(ws, n_mod, n_row, today):
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 26
    ws.column_dimensions["D"].width = 60
    put = lambda r, c, v, **f: ws.cell(row=r, column=c, value=v).__setattr__("font", _font(**f))
    put(1, 1, "Scope workshop pack", bold=True, size=14)
    put(2, 1, f"Generated {today} from the catalogs and questionnaires by generator/scope_workshop_pack.py.", color="595959")
    lines = [
        "Purpose: record the business's scope decision for each module or row the analysts could not decide alone. "
        "Nothing is in or out of scope until the business confirms it here.",
        "Module decisions: one row per module. 'Not assessed' modules are published by Oracle but the business has not "
        "said whether it needs them. 'Whole module flagged review' modules look unlikely to apply to the organization "
        "(commercial, manufacturing or non-Canadian). The module decision covers all of its rows.",
        "Row decisions: individual rows marked review inside modules that are otherwise in scope.",
        "Each row gives the reason it needs a decision and the questions linked to it, so the questionnaire answer "
        "can inform the decision.",
    ]
    for i, t in enumerate(lines, 4):
        ws.cell(row=i, column=1, value=t).font = _font()
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
        ws.cell(row=i, column=1).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 42
    r = 9
    put(r, 1, "How to fill it in", bold=True, size=11)
    c = ws.cell(row=r + 1, column=1, value="Yellow cells")
    c.fill = INPUT_FILL
    c.font = _font(bold=True)
    c.border = BORDER
    ws.cell(row=r + 1, column=2, value="Decision, Decided by, Date and Notes. Type only in these columns; every other "
            "column is regenerated from the catalogs.").font = _font()
    ws.merge_cells(start_row=r + 1, start_column=2, end_row=r + 1, end_column=4)
    ws.cell(row=r + 2, column=1, value="Decision values").font = _font(bold=True)
    ws.cell(row=r + 2, column=2, value="; ".join(DECISIONS)).font = _font()
    ws.merge_cells(start_row=r + 2, start_column=2, end_row=r + 2, end_column=4)
    put(r + 4, 1, "Example (not a real decision)", bold=True, size=11)
    for i, h in enumerate(["Module ID", "Decision", "Decided by", "Notes"], 1):
        h_cell = ws.cell(row=r + 5, column=i, value=h)
        h_cell.font = _font(bold=True, color="FFFFFF")
        h_cell.fill = HEAD_FILL
    for i, v in enumerate(["WHS", "Out of scope", "J. Smith, Health and Safety",
                           "The business keeps its current incident system; interface employee data only."], 1):
        e = ws.cell(row=r + 6, column=i, value=v)
        e.font = _font(italic=True, color="595959")
        e.fill = INPUT_FILL if i > 1 else PatternFill()
    put(r + 8, 1, "Progress", bold=True, size=11)
    for i, h in enumerate(["Sheet", "Items", "Decided", "Remaining"], 1):
        h_cell = ws.cell(row=r + 9, column=i, value=h)
        h_cell.font = _font(bold=True, color="FFFFFF")
        h_cell.fill = HEAD_FILL
    for k, (sheet, n, col) in enumerate((("Module decisions", n_mod, "J"), ("Row decisions", n_row, "I")), r + 10):
        ws.cell(row=k, column=1, value=sheet).font = _font()
        ws.cell(row=k, column=2, value=f"=COUNTA('{sheet}'!A2:A{n + 1})").font = _font()
        ws.cell(row=k, column=3, value=f"=COUNTA('{sheet}'!{col}2:{col}{n + 1})").font = _font()
        ws.cell(row=k, column=4, value=f"=B{k}-C{k}").font = _font()
    note = ws.cell(row=r + 12, column=1, value="Items and Decided are counts of the filled cells on each sheet; "
                   "Remaining is Items minus Decided.")
    note.font = _font(color="595959")
    ws.merge_cells(start_row=r + 12, start_column=1, end_row=r + 12, end_column=4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(layout.DISCOVERY))
    ap.add_argument("--out", default=str(layout.BY_APPLICATION / "OFC" / layout.SHARED / "Scope_Workshop_Pack.xlsx"))
    a = ap.parse_args()
    cfg_path, out = Path(a.config).resolve(), Path(a.out).resolve()
    cats, pillars, links, first_q = _load(cfg_path)
    modules, rows = build_rows(cats, pillars, links, first_q)
    kept = _typed(out)
    today = datetime.date.today().isoformat()

    wb = Workbook()
    readme = wb.active
    readme.title = "Read me"
    _readme(readme, len(modules), len(rows), today)
    mcols = ["Pillar", "Module ID", "Module", "Scope status", "Why it needs a decision", "L3 rows",
             "Rows marked review", "Scope question ID", "Scope question"] + INPUT_COLS
    ws = wb.create_sheet("Module decisions")
    r1 = _table(ws, mcols, modules, {"Pillar": 16, "Module ID": 10, "Module": 26, "Scope status": 20,
                "Why it needs a decision": 50, "L3 rows": 8, "Rows marked review": 10, "Scope question ID": 16,
                "Scope question": 50, "Decision": 20, "Decided by": 18, "Date": 12, "Notes": 40},
                kept, "Module decisions", "Module ID")
    ws.cell(row=1, column=mcols.index("Scope question") + 1).comment = Comment(
        "The opening question of the module's questionnaire. Its answer is the main input to the decision.", "pack")
    rcols = ["Pillar", "Module ID", "Module", "Area", "Process ID", "Process", "Why it needs a decision",
             "Linked questions"] + INPUT_COLS
    ws = wb.create_sheet("Row decisions")
    r2 = _table(ws, rcols, rows, {"Pillar": 16, "Module ID": 10, "Module": 22, "Area": 26, "Process ID": 16,
                "Process": 36, "Why it needs a decision": 55, "Linked questions": 22, "Decision": 20,
                "Decided by": 18, "Date": 12, "Notes": 40}, kept, "Row decisions", "Process ID")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"{out.name}: {len(modules)} module decisions, {len(rows)} row decisions; "
          f"kept typed decisions for {r1 + r2} rows")


if __name__ == "__main__":
    main()
