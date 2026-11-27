"""
answers -- per-module answer capture workbook for BAs, regenerated without losing anything typed into it.

Each run:
  1. Read the existing workbook (if any): BA input columns, pipeline stamps, and the facts stamp that was
     shown on each row last time.
  2. Back it up to answers/.backup/.
  3. Rebuild it from the questionnaire, facts and prefill, then put every BA value back by Question ID.
     Rows whose question no longer exists move to the Archive sheet with everything they held.
  4. Stamp newly answered rows with the facts they were answered against; mark Stale where a newly
     confirmed fact value differs; honour 'Re-stamp = Yes' (BA has reviewed a stale answer).
"""
from __future__ import annotations

import datetime as dt
import shutil
from collections import defaultdict
from pathlib import Path

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from render_questionnaire import question_items

GEN = ["Question ID", "Section", "Question", "Catalog Refs", "Reads Facts", "Facts Shown",
       "Prefill Status", "Prefill Answer (interim)", "Prefill Evidence"]
INPUT = ["Answer", "Evidence / Interview Notes", "Respondent", "Interview Date", "Answer Source",
         "Agrees with Fact(s)?", "Disagreement Detail", "Carry into Oracle?", "Re-stamp?"]
PIPE = ["Fact Versions Used", "Answer Status", "Stale Reason", "Superseded Answer", "Facts Shown Stamp"]
COLS = GEN + INPUT + PIPE
LISTS = {
    "Answer Source": ["BA", "AI-assisted (BA reviewed)", "AI-conducted (respondent confirmed)"],
    "Agrees with Fact(s)?": ["Yes", "No", "Partly", "n/a"],
    "Carry into Oracle?": ["Yes - as is", "Yes - changed", "No - interim only", "Undecided"],
    "Re-stamp?": ["Yes"],
}
KEEP = INPUT + ["Fact Versions Used", "Facts Shown Stamp", "Superseded Answer"]  # carried forward from the previous file
F = "Arial"


def _read_existing(path: Path):
    rows, archive = {}, []
    if not path.exists():
        return rows, archive
    wb = load_workbook(path)
    for sheet, target in (("Answers", "rows"), ("Archive", "archive")):
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        hdr = [c.value for c in ws[1]]
        for r in ws.iter_rows(min_row=2, values_only=True):
            rec = {h: v for h, v in zip(hdr, r) if h}
            if not rec.get("Question ID"):
                continue
            if target == "rows":
                rows[rec["Question ID"]] = rec
            else:
                archive.append(rec)
    return rows, archive


def _has_answer(rec):
    return bool(str(rec.get("Answer") or "").strip())


def build(questions_path: Path, facts, prefill_path: Path | None, out: Path, today: str | None = None,
          overrides: dict | None = None, notes: list | None = None):
    """Returns list of row dicts (current questions) and archive list, after writing the workbook.
    overrides: {question_id: answer} typed in the questionnaire workbook (the BA capture point). They replace
    the Answer here; a different earlier answer is kept in 'Superseded Answer' and noted."""
    overrides = overrides or {}
    notes = notes if notes is not None else []
    today = today or dt.date.today().isoformat()
    q = yaml.safe_load(Path(questions_path).read_text(encoding="utf-8"))
    items, ws_id, _ = question_items(q)
    prefill = {}
    if prefill_path and Path(prefill_path).exists():
        prefill = (yaml.safe_load(Path(prefill_path).read_text(encoding="utf-8")) or {}).get("answers", {})
    old, archive = _read_existing(out)

    rows = []
    entries = [(sec, it, qid, it["text"]) for sec, it, qid in items]
    if ws_id:
        entries.append(("Transaction Volume Worksheet", q["worksheet"], ws_id, q["worksheet"]["text"]))
    current_ids = set()
    for sec, it, qid, text in entries:
        current_ids.add(qid)
        keys = facts.keys_in(text)
        rec = {c: None for c in COLS}
        pf = prefill.get(qid, {})
        rec.update({
            "Question ID": qid, "Section": sec, "Question": facts.render(text, "analyst"),
            "Catalog Refs": ", ".join(it.get("catalog", [])) or it.get("catalog_note", ""),
            "Reads Facts": ", ".join(keys),
            "Facts Shown": "\n".join(f"{k}: {facts.display(k, 'analyst')}" for k in keys),
            "Prefill Status": pf.get("status"), "Prefill Answer (interim)": pf.get("answer"),
            "Prefill Evidence": pf.get("evidence"),
        })
        prev = old.get(qid, {})
        for c in KEEP:
            rec[c] = prev.get(c)
        ov = overrides.get(qid)
        if ov not in (None, "") and str(ov).strip() != str(rec.get("Answer") or "").strip():
            if _has_answer(rec):
                stamp = f"[{today}] {rec['Answer']}"
                rec["Superseded Answer"] = (str(rec.get("Superseded Answer")) + "\n" + stamp) if rec.get("Superseded Answer") else stamp
                notes.append(f"{qid}: answer replaced by the questionnaire workbook value; previous text kept in Superseded Answer")
            rec["Answer"] = ov
            rec["Answer Source"] = rec.get("Answer Source") or "BA"
        shown_before = prev.get("Facts Shown Stamp")
        current_stamp = facts.stamp(keys) if keys else ""
        if _has_answer(rec) and keys:
            if str(rec.get("Re-stamp?") or "").strip().lower() == "yes":
                rec["Fact Versions Used"] = current_stamp          # BA reviewed after a change
                rec["Re-stamp?"] = None
            elif not rec.get("Fact Versions Used"):
                # first time we see this answer: it was given against what the row showed last run
                rec["Fact Versions Used"] = shown_before or current_stamp
        reasons = facts.stale_reasons(rec.get("Fact Versions Used")) if (_has_answer(rec) and keys) else []
        rec["Answer Status"] = "Unanswered" if not _has_answer(rec) else ("Stale" if reasons else "Captured")
        rec["Stale Reason"] = "; ".join(reasons) or None
        rec["Facts Shown Stamp"] = current_stamp
        rows.append(rec)
    for qid, prev in old.items():
        if qid not in current_ids:
            prev = dict(prev)
            prev["Archived On"] = today
            archive.append(prev)

    if out.exists():
        bdir = out.parent / ".backup"
        bdir.mkdir(exist_ok=True)
        shutil.copy2(out, bdir / f"{out.stem}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}{out.suffix}")
    _write(out, q, rows, archive)
    return rows, archive


def _write(out: Path, q, rows, archive):
    base, bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
    hfont = Font(name=F, size=10, bold=True, color="FFFFFF")
    fills = {"gen": PatternFill("solid", fgColor="1F3864"), "in": PatternFill("solid", fgColor="7F6000"),
             "pipe": PatternFill("solid", fgColor="595959")}
    infill = PatternFill("solid", fgColor="FFF9DB")
    status_fill = {"Stale": "F8CBAD", "Captured": "E2EFDA", "Unanswered": "FFFFFF"}
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    wb = Workbook()
    hw = wb.active
    hw.title = "How to Use"
    lines = [
        (f"{q['title']} — answer capture ({q['prefix']})", Font(name=F, size=14, bold=True)),
        ("PRIVILEGED & CONFIDENTIAL when it contains interview answers or prefill from internal design documents.",
         Font(name=F, size=10, bold=True, color="9C0006")),
        ("", base),
        ("Edit only the yellow columns (Answer through Re-stamp?). Blue columns are regenerated every run; grey columns are "
         "set by the pipeline. Anything you type in yellow columns is kept when the file is regenerated; a backup of the "
         "previous file is saved in the .backup folder each run.", base),
        ("Facts Shown lists the shared facts a question depends on, with their status (Draft, or a confirmed version such as v2).", base),
        ("Fact Versions Used is stamped automatically the first time a row has an answer. If the owning module later confirms a "
         "different value, the row turns Stale and Stale Reason says which fact changed.", base),
        ("To clear Stale: re-check the answer with the respondent, update it if needed, and set Re-stamp? to Yes. The next run "
         "stamps it against the current facts and clears Re-stamp?.", base),
        ("If a question shows a fact value the business says is wrong, set Agrees with Fact(s)? to No or Partly and explain in "
         "Disagreement Detail. The run report routes it to the fact's owning module.", base),
        ("Prefill columns show what the interim NetSuite design says. They describe the current state, not decisions.", base),
        ("Answers are typed in the questionnaire workbook (the BA capture point) and copied here on each run. "
         "If this file held a different answer, it is kept in Superseded Answer.", base),
        ("", base),
        ("Example (illustrative only)", Font(name=F, size=11, bold=True, color="1F3864")),
    ]
    for i, (t, f) in enumerate(lines, 1):
        c = hw.cell(row=i, column=1, value=t)
        c.font, c.alignment = f, Alignment(wrap_text=True, vertical="top")
    r = len(lines) + 1
    ex = [("Question ID", "C2C-ARB-02-Q1"), ("Answer", "Rate confirmed Prime + 2% per AR policy; 30 + 10 day grace unchanged"),
          ("Respondent", "AR Supervisor"), ("Interview Date", "2026-10-06"), ("Answer Source", "BA"),
          ("Agrees with Fact(s)?", "Yes"), ("Carry into Oracle?", "Yes - as is")]
    for j, (h, v) in enumerate(ex, 1):
        a, b = hw.cell(row=r, column=j, value=h), hw.cell(row=r + 1, column=j, value=v)
        a.font, a.fill, a.border = hfont, fills["in"], box
        b.font, b.fill, b.border, b.alignment = Font(name=F, size=10, italic=True), infill, box, wrap
    hw.column_dimensions["A"].width = 115
    for j in range(2, len(ex) + 1):
        hw.column_dimensions[get_column_letter(j)].width = 24

    ws = wb.create_sheet("Answers")
    widths = {"Question ID": 9, "Section": 20, "Question": 55, "Catalog Refs": 18, "Reads Facts": 16, "Facts Shown": 40,
              "Prefill Status": 11, "Prefill Answer (interim)": 55, "Prefill Evidence": 22, "Answer": 55,
              "Evidence / Interview Notes": 40, "Respondent": 18, "Interview Date": 12, "Answer Source": 16,
              "Agrees with Fact(s)?": 12, "Disagreement Detail": 30, "Carry into Oracle?": 16, "Re-stamp?": 9,
              "Fact Versions Used": 30, "Answer Status": 12, "Stale Reason": 40, "Superseded Answer": 40,
              "Facts Shown Stamp": 30}
    for j, h in enumerate(COLS, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font, c.border = hfont, box
        c.fill = fills["gen"] if h in GEN else fills["in"] if h in INPUT else fills["pipe"]
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = widths[h]
    ws.cell(row=1, column=COLS.index("Re-stamp?") + 1).comment = Comment(
        "Set to Yes after re-checking a Stale answer. The next run re-stamps it and clears this cell.", "pipeline")
    for i, rec in enumerate(rows, 2):
        for j, h in enumerate(COLS, 1):
            c = ws.cell(row=i, column=j, value=rec.get(h))
            c.font, c.border, c.alignment = base, box, wrap
            if h in INPUT:
                c.fill = infill
        ws.cell(row=i, column=COLS.index("Answer Status") + 1).fill = PatternFill(
            "solid", fgColor=status_fill[rec["Answer Status"]])
        ws.cell(row=i, column=COLS.index("Interview Date") + 1).number_format = "yyyy-mm-dd"
    last = len(rows) + 1
    for h, vals in LISTS.items():
        col = get_column_letter(COLS.index(h) + 1)
        dv = DataValidation(type="list", formula1='"' + ",".join(vals) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{last}")
    ws.column_dimensions[get_column_letter(COLS.index("Facts Shown Stamp") + 1)].hidden = True
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{last}"

    ar = wb.create_sheet("Archive")
    acols = COLS + ["Archived On"]
    for j, h in enumerate(acols, 1):
        c = ar.cell(row=1, column=j, value=h)
        c.font, c.fill, c.border = hfont, fills["pipe"], box
        ar.column_dimensions[get_column_letter(j)].width = widths.get(h, 14)
    for i, rec in enumerate(archive, 2):
        for j, h in enumerate(acols, 1):
            c = ar.cell(row=i, column=j, value=rec.get(h))
            c.font, c.alignment = base, wrap

    sm = wb.create_sheet("Summary", 1)
    sc = get_column_letter(COLS.index("Answer Status") + 1)
    for j, h in enumerate(["Status", "Questions"], 1):
        c = sm.cell(row=1, column=j, value=h)
        c.font, c.fill = hfont, fills["gen"]
    for i, s in enumerate(["Captured", "Stale", "Unanswered"], 2):
        sm.cell(row=i, column=1, value=s).font = base
        sm.cell(row=i, column=2, value=f"=COUNTIF(Answers!${sc}$2:${sc}${last},A{i})").font = base
    sm.cell(row=5, column=1, value="Total").font = bold
    sm.cell(row=5, column=2, value="=SUM(B2:B4)").font = bold
    sm.cell(row=6, column=1, value="Share captured").font = base
    c = sm.cell(row=6, column=2, value="=IF(B5=0,0,B2/B5)")
    c.font, c.number_format = base, "0%"
    sm.cell(row=8, column=1, value="Status counts are recalculated by Excel; the pipeline refreshes Answer Status on each run.").font = Font(
        name=F, size=9, italic=True)
    sm.column_dimensions["A"].width = 22
    for s in wb.worksheets:
        s.sheet_view.zoomScale = 90
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)


# ----------------------------------------------------------------------------- reporting

def status_by_question(rows):
    return {r["Question ID"]: r["Answer Status"] for r in rows}


def report(module_rows: dict, facts, out: Path, today: str | None = None, coverage=None, problems=None):
    """module_rows: {prefix: rows}. Writes a Markdown run report."""
    today = today or dt.date.today().isoformat()
    L = [f"# Discovery run report — {today}", ""]
    if facts.changes:
        L += ["## Facts confirmed this run", ""]
        for k, old, new in facts.changes:
            L.append(f"- **{k}** ({facts.facts[k]['owner']}): v{old} → v{new}")
        L.append("")
    L += ["## Answer status", "", "| Module | Captured | Stale | Unanswered |", "|---|---|---|---|"]
    for pfx, rows in module_rows.items():
        cnt = defaultdict(int)
        for r in rows:
            cnt[r["Answer Status"]] += 1
        L.append(f"| {pfx} | {cnt['Captured']} | {cnt['Stale']} | {cnt['Unanswered']} |")
    L.append("")
    stale = [(p, r) for p, rows in module_rows.items() for r in rows if r["Answer Status"] == "Stale"]
    L += ["## Stale answers (re-check with respondent, then set Re-stamp? = Yes)", ""]
    L += [f"- **{r['Question ID']}** — {r['Stale Reason']}" for _, r in stale] or ["None."]
    L.append("")
    by_owner = defaultdict(list)
    for p, rows in module_rows.items():
        for r in rows:
            if str(r.get("Agrees with Fact(s)?") or "") in ("No", "Partly"):
                for k in filter(None, (x.strip() for x in (r.get("Reads Facts") or "").split(","))):
                    by_owner[facts.facts[k]["owner"]].append((k, r))
    L += ["## Disagreements with shared facts (for the owning module)", ""]
    if not by_owner:
        L.append("None.")
    for owner in sorted(by_owner):
        L.append(f"### {owner}")
        for k, r in by_owner[owner]:
            L.append(f"- **{k}** — {r['Question ID']} says *{r['Agrees with Fact(s)?']}*: {r.get('Disagreement Detail') or '(no detail given)'}")
        L.append("")
    draft_used = defaultdict(list)
    for p, rows in module_rows.items():
        for r in rows:
            for k in filter(None, (x.strip() for x in (r.get("Reads Facts") or "").split(","))):
                if not facts.latest_confirmed(k):
                    draft_used[k].append(r["Question ID"])
    L += ["", "## Facts not yet confirmed but read by questions", "",
          "Business editions show a placeholder for these until the owner confirms them.", ""]
    L += [f"- **{k}** ({facts.facts[k]['owner']}): {', '.join(v)}" for k, v in sorted(draft_used.items())] or ["None."]
    L.append("")
    if coverage:
        L += ["## Question coverage by catalog", "",
              "Processes no question in any module covers (reference items excluded).", ""]
        for gid, got, n, gaps in coverage:
            L.append(f"### {gid}: {got} of {n} covered")
            L += [f"- {g}" for g in gaps] or ["- All covered."]
            L.append("")
    L += ["## Questionnaire problems", ""]
    L += [f"- {p}" for p in (problems or [])] or ["None."]
    L.append("")
    out.write_text("\n".join(L), encoding="utf-8")
    return out


def process_link(link_base, process_id):
    """ArchiMate business-process URL: the configured base plus the catalog ID, or None when no base is set."""
    base = (link_base or "").strip()
    return f"{base.rstrip('/')}/{process_id}" if base else None


def context_pack(prefix, questionnaire_title, rows, facts, out: Path, catalog_names: dict | None = None,
                 link_base: str | None = None):
    """One Markdown file with facts, questions, answers and statuses, for pasting into an AI session."""
    catalog_names = catalog_names or {}
    by_process = {}
    for r in rows:
        for x in [x.strip() for x in str(r.get("Catalog Refs") or "").split(",") if x.strip()]:
            by_process.setdefault(x, []).append(r["Question ID"])
    L = [f"# Context pack — {questionnaire_title} ({prefix})", "",
         "PRIVILEGED & CONFIDENTIAL. Contains interview answers. Use only in AI tools approved for business data.", "",
         "## Shared facts", "", "| Key | Owner | Status | Value |", "|---|---|---|---|"]
    for k, f in facts.facts.items():
        L.append(f"| {k} | {f['owner']} | {f['status']} | {facts.display(k, 'analyst')} |")
    L += ["", "## Questions by business process", "",
          "| Process | Name | Questions | ArchiMate |", "|---|---|---|---|"]
    for p in sorted(by_process):
        link = process_link(link_base, p)
        L.append(f"| {p} | {catalog_names.get(p, '')} | {', '.join(by_process[p])} | "
                 f"{f'[{p}]({link})' if link else '-'} |")
    L += ["", "## Questions and answers", ""]
    for r in rows:
        refs = [x.strip() for x in str(r.get("Catalog Refs") or "").split(",") if x.strip()]
        named = ", ".join(f"{x} ({catalog_names[x]})" if x in catalog_names else x for x in refs)
        links = ", ".join(f"[{x}]({process_link(link_base, x)})" for x in refs if process_link(link_base, x))
        L += [f"### {r['Question ID']} — {r['Section']}", "", r["Question"], "",
              f"- Status: {r['Answer Status']}", f"- Catalog: {named or '-'}"]
        if links:
            L.append(f"- ArchiMate: {links}")
        if r.get("Answer"):
            L.append(f"- Answer: {r['Answer']}")
        if r.get("Evidence / Interview Notes"):
            L.append(f"- Evidence: {r['Evidence / Interview Notes']}")
        if r.get("Prefill Answer (interim)"):
            L.append(f"- Interim-system prefill: {r['Prefill Answer (interim)']}")
        if r.get("Stale Reason"):
            L.append(f"- Stale: {r['Stale Reason']}")
        L.append("")
    out.write_text("\n".join(L), encoding="utf-8")
    return out
