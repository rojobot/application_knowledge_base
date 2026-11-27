"""
policy_register -- render the policy requirements register to Excel and check its references.

Every question ID must exist in a questionnaire, and every process ID in a catalog. Unknown references
are returned as problems (the run report lists them). The fit column is a hypothesis to validate in
workshops, not a decision.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

FITS = ["Standard", "Configure", "Extend", "Gap", "Manual", "To validate"]
COLS = ["Req ID", "Source", "Clause", "Category", "Requirement", "Questions", "Catalog Processes",
        "Planned Catalog Area", "Related Fact", "Fit Hypothesis", "Notes",
        "Workshop Outcome", "Confirmed Fit", "Decision / Owner"]


def build(root: Path, spec: dict, known_questions: set, known_processes: set, facts, today=None):
    today = today or dt.date.today().isoformat()
    src = yaml.safe_load((root / spec["source"]).read_text(encoding="utf-8"))
    problems = []
    ids = [r["id"] for r in src["requirements"]]
    for d in {i for i in ids if ids.count(i) > 1}:
        problems.append(f"policy register: duplicate id {d}")
    for r in src["requirements"]:
        for q in r.get("questions") or []:
            if q not in known_questions:
                problems.append(f"policy register: {r['id']} references unknown question {q}")
        for p in r.get("processes") or []:
            if p not in known_processes:
                problems.append(f"policy register: {r['id']} references unknown process {p}")
        if r.get("related_fact") and r["related_fact"] not in facts.facts:
            problems.append(f"policy register: {r['id']} references unknown fact {r['related_fact']}")
        if r.get("fit") not in FITS:
            problems.append(f"policy register: {r['id']} fit must be one of {FITS}")
        if not r.get("questions"):
            problems.append(f"policy register: {r['id']} has no question covering it")

    F = "Arial"
    base, hfont = Font(name=F, size=10), Font(name=F, size=10, bold=True, color="FFFFFF")
    gen, inp = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="7F6000")
    infill = PatternFill("solid", fgColor="FFF9DB")
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")
    wb = Workbook()
    ws = wb.active
    ws.title = "Register"
    widths = [12, 9, 26, 13, 70, 22, 26, 30, 22, 13, 50, 40, 13, 26]
    for j, h in enumerate(COLS, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font, c.border, c.alignment = hfont, box, Alignment(wrap_text=True, vertical="center")
        c.fill = inp if j > 11 else gen
        ws.column_dimensions[c.column_letter].width = widths[j - 1]
    for i, r in enumerate(src["requirements"], 2):
        vals = [r["id"], r["source"], r.get("clause"), r.get("category"), r["text"],
                ", ".join(r.get("questions") or []), ", ".join(r.get("processes") or []),
                r.get("planned"), r.get("related_fact"), r.get("fit"), r.get("notes")]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.font, c.border, c.alignment = base, box, wrap
        for j in range(12, 15):
            c = ws.cell(row=i, column=j)
            c.fill, c.border, c.font, c.alignment = infill, box, base, wrap
    last = len(src["requirements"]) + 1
    dv = DataValidation(type="list", formula1='"' + ",".join(FITS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"M2:M{last}")
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:N{last}"

    so = wb.create_sheet("Sources")
    for j, h in enumerate(["Key", "Document", "Date", "Classification"], 1):
        c = so.cell(row=1, column=j, value=h)
        c.font, c.fill = hfont, gen
    for i, (k, v) in enumerate(src["sources"].items(), 2):
        for j, x in enumerate([k, v["title"], v["date"], v["classification"]], 1):
            so.cell(row=i, column=j, value=x).font = base
    so.column_dimensions["B"].width = 55
    ab = wb.create_sheet("About")
    for i, t in enumerate([
            f"Generated {today} from policy/policy_requirements.yaml; edit that file, not this sheet (except the yellow columns).",
            "Fit Hypothesis is a starting position for workshops, not a decision. Record the outcome in the yellow columns.",
            "Contains the internal AP policy: treat as internal."], 1):
        ab.cell(row=i, column=1, value=t).font = base
    ab.column_dimensions["A"].width = 120
    out = root / spec["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out, len(src["requirements"]), problems
