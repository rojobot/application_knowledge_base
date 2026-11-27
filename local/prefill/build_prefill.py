import yaml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from netsuite_prefill import P, SRC

q = yaml.safe_load(open('../../data/collected/questionnaires/rcv_questions.yaml'))
rows, n = [], 0
for sec in q['sections']:
    for it in sec['questions']:
        n += 1; rows.append((f"RCV-{n:02d}", sec['name'], it['text']))
n += 1; rows.append((f"RCV-{n:02d}", "Transaction Volume Worksheet", q['worksheet']['text']))
assert len(rows) == 68 and set(P) == {r[0] for r in rows}, set(r[0] for r in rows) ^ set(P)

F = "Arial"; base = Font(name=F, size=10); bold = Font(name=F, size=10, bold=True)
hfont = Font(name=F, size=10, bold=True, color="FFFFFF")
gen, inp = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="7F6000")
infill = PatternFill("solid", fgColor="FFF9DB")
stfill = {"Prefilled": "E2EFDA", "Partial": "FFF2CC", "Not in source": "F2F2F2"}
thin = Side(style="thin", color="BFBFBF"); box = Border(left=thin, right=thin, top=thin, bottom=thin)
wrap = Alignment(wrap_text=True, vertical="top")
wb = Workbook()

hw = wb.active; hw.title = "How to Use"
lines = [
 ("AR Assessment v3 — Prefill from Interim NetSuite Design", Font(name=F, size=14, bold=True)),
 ("PRIVILEGED & CONFIDENTIAL — derived from the " + SRC + ". Personal names and bank account numbers deliberately omitted.",
  Font(name=F, size=10, bold=True, color="9C0006")),
 ("", base),
 ("What this is", Font(name=F, size=11, bold=True, color="1F3864")),
 ("Draft answers to each AR questionnaire v3 question, taken from the interim NetSuite design. They describe the CURRENT "
  "(interim) state, which was built quickly after the Feb 2024 cyber incident. They are starting points for the interview, "
  "not answers: confirm each with the business, and decide separately whether it should carry into Oracle.", base),
 ("", base),
 ("Columns", Font(name=F, size=11, bold=True, color="1F3864")),
 ("Blue headers are prefilled from the design. Yellow headers and cells are for the BA during the interview: "
  "Confirmed Answer, Carry into Oracle? (dropdown), Confirmed By, Date, BA Notes.", base),
 ("Prefill Status: Prefilled = design answers the question; Partial = design answers part of it; Not in source = ask from scratch.", base),
 ("Confidence: High = stated explicitly in the design; Medium = implied or partly stated; Low = inferred from a sample or indirect evidence.", base),
 ("Evidence gives the design section and printed page number.", base),
 ("", base),
 ("Example of a completed interview row (illustrative only)", Font(name=F, size=11, bold=True, color="1F3864")),
]
r = 1
for t, f in lines:
    c = hw.cell(row=r, column=1, value=t); c.font = f; c.alignment = Alignment(wrap_text=True, vertical="top"); r += 1
ex_h = ["ID", "Confirmed Answer", "Carry into Oracle?", "Confirmed By", "Date"]
ex_v = ["C2C-ARB-02-Q1", "Confirmed Prime + 2%, per AR policy; 30 + 10 day grace unchanged", "Yes - as is", "AR Supervisor", "2026-10-06"]
for j, (h, v) in enumerate(zip(ex_h, ex_v), 1):
    a, b = hw.cell(row=r, column=j, value=h), hw.cell(row=r + 1, column=j, value=v)
    a.font, a.fill, a.border = hfont, inp, box
    b.font, b.fill, b.border, b.alignment = Font(name=F, size=10, italic=True), infill, box, wrap
hw.column_dimensions["A"].width = 120
for col in "BCDE": hw.column_dimensions[col].width = 26

ws = wb.create_sheet("AR Prefill")
gh = ["ID", "Section", "Question (v3)", "Prefill Status", "Confidence", "Draft Answer (interim NetSuite)", "Evidence",
      "Confirm With Business", "Oracle Fit-Gap Note"]
ih = ["Confirmed Answer", "Carry into Oracle?", "Confirmed By", "Date", "BA Notes"]
widths = [9, 22, 50, 12, 11, 70, 30, 42, 50, 50, 16, 18, 12, 36]
for j, h in enumerate(gh + ih, 1):
    c = ws.cell(row=1, column=j, value=h); c.font, c.border = hfont, box
    c.fill = gen if j <= len(gh) else inp
    c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.column_dimensions[get_column_letter(j)].width = widths[j - 1]
for i, (qid, sec, text) in enumerate(rows, 2):
    d = P[qid]
    vals = [qid, sec, text, d["status"], d["conf"], d["answer"], d["evidence"], d["confirm"], d["fit"]]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=i, column=j, value=v); c.font, c.border, c.alignment = base, box, wrap
    ws.cell(row=i, column=4).fill = PatternFill("solid", fgColor=stfill[d["status"]])
    for j in range(len(gh) + 1, len(gh) + len(ih) + 1):
        c = ws.cell(row=i, column=j); c.fill, c.border, c.font, c.alignment = infill, box, base, wrap
    ws.cell(row=i, column=len(gh) + 4).number_format = "yyyy-mm-dd"
last = len(rows) + 1
ws.freeze_panes = "D2"; ws.auto_filter.ref = f"A1:{get_column_letter(len(gh)+len(ih))}{last}"
dv = DataValidation(type="list", formula1='"Yes - as is,Yes - changed,No - interim only,Undecided"', allow_blank=True)
ws.add_data_validation(dv); dv.add(f"K2:K{last}")
dvd = DataValidation(type="date", operator="greaterThan", formula1="DATE(2024,1,1)", allow_blank=True)
ws.add_data_validation(dvd); dvd.add(f"M2:M{last}")

fc = wb.create_sheet("Shared Fact Candidates")
fh = ["Fact Key", "Proposed Owner", "Current Value (interim NetSuite)", "Evidence", "Status", "Note for Oracle"]
facts = [
 ("legal_entities", "GL", "CLIENT_NAME (single entity; Dec 31 year end; CAD functional currency)", "p.5", "Current state - not confirmed for Oracle", ""),
 ("business_units", "GL", "CLIENT_BU; CLIENT_HOUSING_BU (partial CityHousing); RMRCH (Mar 31 year end); CTRUS; RTRUS", "p.5-6", "Current state - not confirmed for Oracle",
  "A reporting dimension in NetSuite; Oracle mapping (BU / ledger / balancing segment) is a GL decision. AR questions that mention business units should read this fact."),
 ("coa_structure", "GL", "Main account (5-digit); DeptID or ProjectID (mandatory; 6 / 10 digits); Business Unit; Product Code (optional)", "p.6-7", "Current state - not confirmed for Oracle", ""),
 ("accounting_calendar", "GL", "13 periods; period 13 = one-day Dec 31 period for year-end entries; RMRCH Mar 31 year end handled by reporting adjustments", "p.5, p.8", "Current state - not confirmed for Oracle", ""),
 ("currencies", "GL", "CAD; USD", "p.8", "Current state - not confirmed for Oracle", ""),
 ("fx_rate_source", "GL", "Xignite (automated)", "p.29", "Current state - not confirmed for Oracle", ""),
 ("banks", "Cash Mgmt", "RBC; 33 accounts; 2 AP accounts (CAD, USD) connected by SFTP, rest reconciled outside NetSuite", "p.29", "Current state - not confirmed for Oracle", "Account numbers intentionally omitted."),
 ("hst_registrations", "Tax", "Multiple business HST registrations; the one printed is chosen by DeptID/ProjectID (Farmers' Market has its own)", "p.35", "Current state - not confirmed for Oracle", "See separate Tax Solution document."),
 ("late_charge_policy", "AR", "Prime + 2%; 30 days + 10-day grace; from due date; non-compounding; tax exempt; account 47519", "p.8-9", "Current state - not confirmed for Oracle", ""),
 ("entities_outside_erp", "GL", "CLIENT_HOUSING (own system); H.U.C./H.E.H.C.O./HRP Inc.; Confederation Park; BIAs; others not consolidated", "p.5-6", "Current state - not confirmed for Oracle", "Scope question for Oracle."),
]
for j, h in enumerate(fh, 1):
    c = fc.cell(row=1, column=j, value=h); c.font, c.fill, c.border = hfont, gen, box
for i, row in enumerate(facts, 2):
    for j, v in enumerate(row, 1):
        c = fc.cell(row=i, column=j, value=v); c.font, c.border, c.alignment = base, box, wrap
for j, w in enumerate([22, 14, 70, 10, 30, 60], 1): fc.column_dimensions[get_column_letter(j)].width = w
fc.cell(row=len(facts) + 3, column=1, value="Candidates for the shared facts file proposed in the files + pipeline PRD (not yet approved). "
        "Owners are proposals.").font = Font(name=F, size=9, italic=True)

sm = wb.create_sheet("Summary", 1)
sh = ["Prefill Status", "Questions", "Share"]
for j, h in enumerate(sh, 1):
    c = sm.cell(row=1, column=j, value=h); c.font, c.fill, c.border = hfont, gen, box
for i, s in enumerate(["Prefilled", "Partial", "Not in source"], 2):
    sm.cell(row=i, column=1, value=s).font = base
    sm.cell(row=i, column=2, value=f"=COUNTIF('AR Prefill'!$D$2:$D${last},A{i})").font = base
    c = sm.cell(row=i, column=3, value=f"=IF($B$5=0,0,B{i}/$B$5)"); c.font = base; c.number_format = "0%"
sm.cell(row=5, column=1, value="Total").font = bold
sm.cell(row=5, column=2, value="=SUM(B2:B4)").font = bold
sm.cell(row=7, column=1, value="Confirmed so far").font = base
sm.cell(row=7, column=2, value=f"=COUNTA('AR Prefill'!$J$2:$J${last})").font = base
sm.cell(row=8, column=1, value="Marked 'No - interim only'").font = base
sm.cell(row=8, column=2, value=f"=COUNTIF('AR Prefill'!$K$2:$K${last},\"No - interim only\")").font = base
for col, w in (("A", 26), ("B", 12), ("C", 10)): sm.column_dimensions[col].width = w

for s in wb.worksheets: s.sheet_view.zoomScale = 90
out = "../../data/collected/prefill/AR_Assessment_v3_Prefill_NetSuite.xlsx"
wb.save(out); print(out)
