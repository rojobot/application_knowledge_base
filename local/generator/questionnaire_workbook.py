"""
questionnaire_workbook -- regenerate the consolidated questionnaire workbook (the team's Excel layout)
from the question YAML files, without losing anything typed into it.

Layout (same as the original workbook): one sheet per module with columns ID | Category | Question |
Answer / Notes, and a '<module> Volumes' sheet for each volume worksheet.

Rules:
  * Question text is the BUSINESS edition (shared facts rendered for the business).
  * SHARED questions keep appearing on every module sheet that references them, but their Answer cell
    is a formula that reads '00 Shared', so each shared question is answered once.
  * Values typed into Answer / Notes (and volume cells) are carried forward by sheet + ID (+ column).
    A value typed over a SHARED formula on a module sheet is moved to '00 Shared' if that answer is
    empty, otherwise reported as a conflict and left in the report.
  * Answers already captured in a module's answer workbook fill empty cells; if both hold different
    answers, the workbook value is kept and the difference is reported.
  * The previous file is backed up to .backup/ before rewriting.
"""
from __future__ import annotations

import datetime as dt
import re
import shutil
from pathlib import Path

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from render_questionnaire import question_items

HEAD = ["ID", "Category", "Question", "Answer / Notes"]
SHARED_SHEET = "00 Shared"
SID = re.compile(r"(SHARED-[A-Z0-9]+-Q\d+)")


def _read_existing(path: Path):
    """answers[(sheet, id)] = value typed (not formulas); volumes[(sheet, label, col)] = value."""
    answers, volumes, orphans = {}, {}, []
    if not path.exists():
        return answers, volumes, orphans
    wb = load_workbook(path)
    for ws in wb.worksheets:
        hdr = [c.value for c in ws[1]]
        if hdr[:4] == HEAD:
            for r in ws.iter_rows(min_row=2):
                qid, val = r[0].value, r[3].value
                if qid and val not in (None, "") and not (isinstance(val, str) and val.startswith("=")):
                    answers[(ws.title, str(qid))] = val
        elif ws.title == "Orphaned Answers":
            orphans = [dict(zip(hdr, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r and r[0]]
        elif ws.title.endswith("Volumes"):
            for r in ws.iter_rows(min_row=2):
                for j, c in enumerate(r[1:], 1):
                    if r[0].value and c.value not in (None, ""):
                        volumes[(ws.title, str(r[0].value), str(hdr[j]))] = c.value
    return answers, volumes, orphans


def _module_answers(path: Path | None):
    if not path or not Path(path).exists():
        return {}
    ws = load_workbook(path)["Answers"]
    hdr = [c.value for c in ws[1]]
    ai, qi = hdr.index("Answer"), hdr.index("Question ID")
    return {r[qi]: r[ai] for r in ws.iter_rows(min_row=2, values_only=True) if r[qi] and r[ai]}


def typed_by_module(root: Path, spec: dict) -> dict:
    """Answers typed in the questionnaire workbook, grouped by the answer workbook they sync to:
    {answers_path: {question_id: value}}. A shared answer typed over a formula on a module sheet counts for
    00 Shared when 00 Shared is empty (the same rule build() applies)."""
    out_path = root / spec["out"]
    typed, _, _ = _read_existing(out_path)
    sheet_to_answers = {sh["name"]: sh["answers"] for sh in spec["sheets"] if sh.get("answers")}
    result = {}
    for (sheet, qid), val in typed.items():
        target = sheet
        if sheet != SHARED_SHEET and qid.startswith("SHARED-"):
            if typed.get((SHARED_SHEET, qid)) not in (None, ""):
                continue
            target = SHARED_SHEET
        if target in sheet_to_answers:
            result.setdefault(sheet_to_answers[target], {})[qid] = val
    return result


def build(root: Path, spec: dict, facts, today: str | None = None):
    today = today or dt.date.today().isoformat()
    out = root / spec["out"]
    typed, typed_vol, old_orphans = _read_existing(out)
    notes = []

    loaded = []
    for sh in spec["sheets"]:
        q = yaml.safe_load((root / sh["questions"]).read_text(encoding="utf-8"))
        loaded.append((sh, q))
    shared_q = next((q for sh, q in loaded if sh["name"] == SHARED_SHEET), None)
    shared_text = {}
    if shared_q:
        for _, it, qid in question_items(shared_q)[0]:
            shared_text[qid] = facts.render(it["text"], "business")

    # answers typed over SHARED formulas on module sheets -> 00 Shared (or conflict)
    for (sheet, qid), val in list(typed.items()):
        if sheet != SHARED_SHEET and qid.startswith("SHARED-"):
            del typed[(sheet, qid)]
            cur = typed.get((SHARED_SHEET, qid))
            if cur in (None, ""):
                typed[(SHARED_SHEET, qid)] = val
                notes.append(f"{qid}: answer typed on '{sheet}' moved to '{SHARED_SHEET}'")
            elif str(cur).strip() != str(val).strip():
                notes.append(f"{qid}: conflicting answer typed on '{sheet}' was not kept "
                             f"(00 Shared already holds one). Text: {str(val)[:200]}")

    if out.exists():
        bdir = out.parent / ".backup"
        bdir.mkdir(exist_ok=True)
        shutil.copy2(out, bdir / f"{out.stem}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}{out.suffix}")

    F = "Arial"
    base, bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
    hfont = Font(name=F, size=10, bold=True, color="FFFFFF")
    hfill = PatternFill("solid", fgColor="1F3864")
    infill = PatternFill("solid", fgColor="FFF9DB")
    shfill = PatternFill("solid", fgColor="EDEDED")
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    wb = Workbook()
    wb.remove(wb.active)
    counts = {}
    for sh, q in loaded:
        name = sh["name"]
        pulled = _module_answers(root / sh["answers"]) if sh.get("answers") else {}
        ws = wb.create_sheet(name)
        for j, h in enumerate(HEAD, 1):
            c = ws.cell(row=1, column=j, value=h)
            c.font, c.fill, c.border = hfont, hfill, box
        for col, w in zip("ABCD", (12, 34, 90, 60)):
            ws.column_dimensions[col].width = w
        items, ws_id, _ = question_items(q)
        by_section = {}
        for sec_name, it, qid in items:
            by_section.setdefault(sec_name, []).append((it, qid))
        r = 2
        nq = 0
        for sec in q["sections"]:
            rows = []
            if name != SHARED_SHEET:
                for ref in sec.get("shared", []):
                    m = SID.search(ref)
                    if m:
                        rows.append(("shared", m.group(1), shared_text.get(m.group(1), ref)))
            rows += [("q", qid, facts.render(it["text"], "business")) for it, qid in by_section.get(sec["name"], [])]
            for kind, qid, text in rows:
                vals = [qid, sec["name"], text]
                for j, v in enumerate(vals, 1):
                    c = ws.cell(row=r, column=j, value=v)
                    c.font, c.border, c.alignment = base, box, wrap
                a = ws.cell(row=r, column=4)
                a.border, a.alignment, a.font = box, wrap, base
                if kind == "shared":
                    a.value = (f"=IFERROR(IF(INDEX('{SHARED_SHEET}'!$D:$D,MATCH($A{r},'{SHARED_SHEET}'!$A:$A,0))=\"\",\"\","
                               f"INDEX('{SHARED_SHEET}'!$D:$D,MATCH($A{r},'{SHARED_SHEET}'!$A:$A,0))),\"\")")
                    for j in range(1, 5):
                        ws.cell(row=r, column=j).fill = shfill
                    a.comment = Comment(f"Shared question: answer it once on the '{SHARED_SHEET}' sheet.", "pipeline")
                else:
                    nq += 1
                    a.fill = infill
                    val = typed.get((name, qid))
                    src = pulled.get(qid)
                    if val in (None, "") and src:
                        val = src
                    elif val not in (None, "") and src and str(src).strip() != str(val).strip():
                        notes.append(f"{qid}: workbook answer differs from the {sh.get('answers')} answer; workbook value kept")
                    a.value = val
                r += 1
        if ws_id:
            vs_name = sh.get("volumes_sheet", f"{name} Volumes")
            vals = [ws_id, "Transaction Volume Worksheet", facts.render(q["worksheet"]["text"], "business") +
                    f" (see sheet '{vs_name}')"]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v)
                c.font, c.border, c.alignment = base, box, wrap
            wa = ws.cell(row=r, column=4, value=typed.get((name, ws_id)))
            wa.border, wa.fill, wa.font, wa.alignment = box, infill, base, wrap
            nq += 1
            r += 1
            vs = wb.create_sheet(vs_name)
            cols = q["worksheet"].get("columns") or ["Metric", "Current Volume", "Target Volume"]
            for j, h in enumerate(cols, 1):
                c = vs.cell(row=1, column=j, value=h)
                c.font, c.fill, c.border = hfont, hfill, box
                vs.column_dimensions[get_column_letter(j)].width = 48 if j == 1 else 22
            for i, label in enumerate(q["worksheet"]["rows"], 2):
                c = vs.cell(row=i, column=1, value=label)
                c.font, c.border = base, box
                for j, h in enumerate(cols[1:], 2):
                    cell = vs.cell(row=i, column=j, value=typed_vol.get((vs_name, label, h)))
                    cell.font, cell.border, cell.fill = base, box, infill
            vs.freeze_panes = "B2"
        ws.freeze_panes = "D2"
        ws.auto_filter.ref = f"A1:D{max(r - 1, 1)}"
        counts[name] = nq

    # values typed against IDs or volume rows that no longer exist: keep them visibly
    known = {(sh["name"], qid) for sh, q in loaded for *_, qid in question_items(q)[0]}
    known |= {(sh["name"], question_items(q)[1]) for sh, q in loaded if question_items(q)[1]}
    orphans = [(k, v) for k, v in typed.items() if k not in known]
    vol_known = {(ws.title, str(r[0].value), str(ws.cell(row=1, column=j + 1).value))
                 for ws in wb.worksheets if ws.title.endswith("Volumes")
                 for r in ws.iter_rows(min_row=2) for j in range(1, ws.max_column)}
    orphans += [(k, v) for k, v in typed_vol.items() if k not in vol_known]
    carried = [((o.get("Sheet"), o.get("ID / Row"), o.get("Column")), o.get("Value"), o.get("Found On")) for o in old_orphans]
    if orphans or carried:
        oa = wb.create_sheet("Orphaned Answers")
        for j, h in enumerate(["Sheet", "ID / Row", "Column", "Value", "Found On"], 1):
            c = oa.cell(row=1, column=j, value=h)
            c.font, c.fill = hfont, hfill
        allrows = carried + [((k[0], k[1], k[2] if len(k) > 2 else "Answer / Notes"), v, today) for k, v in orphans]
        for i, (k, v, found) in enumerate(allrows, 2):
            for j, x in enumerate([k[0], k[1], k[2], v, found], 1):
                oa.cell(row=i, column=j, value=x).font = base
    if orphans:
        notes.append(f"{len(orphans)} typed value(s) no longer match a question or volume row; kept on 'Orphaned Answers'")

    ab = wb.create_sheet("About")
    about = [("Questionnaire workbook — generated", bold),
             (f"Generated {today} by the discovery pipeline from the question files; do not edit question text here.", base),
             ("Type answers in the yellow Answer / Notes cells and the yellow volume cells. They are kept when the workbook is regenerated.", base),
             (f"Grey rows are shared questions: answer them once on '{SHARED_SHEET}'; every module sheet shows that answer.", base),
             ("Question IDs never change once a questionnaire has gone out (they are <process code>-Q<n>). Retired questions disappear from the sheets; anything typed against them moves to 'Orphaned Answers'.", base)]
    for i, (t, f) in enumerate(about, 1):
        c = ab.cell(row=i, column=1, value=t)
        c.font, c.alignment = f, Alignment(wrap_text=True)
    ab.column_dimensions["A"].width = 120
    for s in wb.worksheets:
        s.sheet_view.zoomScale = 90
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out, counts, notes
