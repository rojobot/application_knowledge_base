#!/usr/bin/env python3
"""
Tests for the files-based discovery pipeline. Runs against a throwaway copy of the repo.

    python tests/test_discovery.py        (from the repo root)

Covers the PRD success criteria:
  1. typed values survive regeneration (answer workbook and fit-gap workbook)
  2. a newly confirmed, different fact value makes exactly the dependent answers stale;
     confirming the same value, or editing a Draft, does not
  3. business edition shows a placeholder for Draft facts and the value once confirmed
  4. a 'No' on a fact-reading question reaches the fact owner in the run report
plus: re-stamp clears Stale; a retired question's row moves to Archive with its answer.
"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

import yaml
from openpyxl import load_workbook

REPO = Path(__file__).resolve().parents[2]
COL = REPO / "data" / "collected"
sys.path.insert(0, str(REPO / "local" / "generator"))
import layout  # noqa: E402
import run_discovery  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f"  -- {detail}" if detail and not cond else ""))


def copy_repo():
    top = Path(tempfile.mkdtemp()) / "repo"
    tmp = top / "data" / "collected"
    shutil.copytree(COL, tmp, ignore=shutil.ignore_patterns(".backup", "__pycache__", ".fact_state.json",
                                                             "*_answers.xlsx"))
    (top / "output").mkdir()
    (top / "dist" / "web" / "output").mkdir(parents=True)
    return tmp


def fit_gap(repo, gid):
    name = layout.module_filename(gid, "fit_gap.xlsx")
    return repo.parents[1] / "dist" / "web" / "output" / "by_application" / "OFC" / layout.pillar_of(gid) / gid / name


def rows(path, sheet, key):
    ws = load_workbook(path)[sheet]
    hdr = [c.value for c in ws[1]]
    return {r[hdr.index(key)]: dict(zip(hdr, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[hdr.index(key)]}


def set_cells(path, sheet, key, updates):
    wb = load_workbook(path)
    ws = wb[sheet]
    hdr = [c.value for c in ws[1]]
    for rr in range(2, ws.max_row + 1):
        k = ws.cell(row=rr, column=hdr.index(key) + 1).value
        for col, val in updates.get(k, {}).items():
            ws.cell(row=rr, column=hdr.index(col) + 1).value = val
    wb.save(path)


def set_fact(repo, key, **kw):
    p = repo / "facts/shared_facts.yaml"
    d = yaml.safe_load(p.read_text())
    d["facts"][key].update(kw)
    p.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True))


NL, DASH = chr(10), chr(0x2014)


def process_code_checks():
    """Every non-HCM section needs a process code; the importer takes one per section."""
    import import_questionnaire
    import render_questionnaire
    q = yaml.safe_load((COL / "questionnaires/rcv_questions.yaml").read_text(encoding="utf-8"))
    del q["sections"][1]["process"]
    try:
        render_questionnaire.question_items(q)
        raised = False
    except ValueError as e:
        raised = "process" in str(e) and q["sections"][1]["name"] in str(e)
    check("a section without `process:` is an error for non-HCM questionnaires", raised)
    hrs = yaml.safe_load((COL / "questionnaires/hrs_questions.yaml").read_text(encoding="utf-8"))
    check("HCM questionnaires keep legacy ids without `process:`", render_questionnaire.question_items(hrs)[2] > 0)
    md = "# T" + NL + NL + "## Alpha [ZZZ-AAA]" + NL + NL + "- **XXX-01** " + DASH + " First?" + NL + "- **XXX-02** " + DASH + " See XXX-01." + NL + NL + "## Beta" + NL + NL + "- **XXX-03** " + DASH + " Third?" + NL
    try:
        import_questionnaire.parse(md)
        err = ""
    except ValueError as e:
        err = str(e)
    check("importer rejects a section with no process code and names it", "'Beta'" in err and "'Alpha'" not in err, err)
    d = import_questionnaire.parse(md, {"Beta": "ZZZ-BBB"})
    ids = [x["id"] for s in d["sections"] for x in s["questions"]]
    check("importer numbers questions per process and keeps the source id",
          ids == ["ZZZ-AAA-Q1", "ZZZ-AAA-Q2", "ZZZ-BBB-Q1"] and d["sections"][0]["questions"][0]["was"] == "XXX-01", ids)
    check("importer rewrites ids mentioned in question text", d["sections"][0]["questions"][1]["text"] == "See ZZZ-AAA-Q1.")


def main():
    process_code_checks()
    repo = copy_repo()
    cfg = repo / "discovery.yaml"
    ans = repo / "answers/RCV_answers.xlsx"
    fg = fit_gap(repo, "C2C")
    run = lambda day: run_discovery.run(cfg, today=day)
    ver = yaml.safe_load((repo / "questionnaires/rcv_questions.yaml").read_text())["version"]
    biz_path = repo / f"questionnaires/Accounts_Receivable_Assessment_{ver}_business.md"

    run("2026-10-01")
    biz = biz_path.read_text()
    check("3a business edition shows placeholder for Draft fact", "[to be confirmed by GL]" in biz)

    # BA answers four questions: two read facts (C2C-ORG-Q1 business_units, C2C-CFG-Q3 coa_structure), two don't
    typed = {
        "C2C-ORG-Q1": {"Answer": "Central AR; CLIENT_BU and RMRCH invoice", "Respondent": "AR lead", "Answer Source": "BA"},
        "C2C-CFG-Q3": {"Answer": "Standard coding is enough", "Agrees with Fact(s)?": "Yes"},
        "C2C-CFG-Q1": {"Answer": "Invoices and credit memos only", "Carry into Oracle?": "Yes - as is"},
        "C2C-ARB-02-Q1": {"Answer": "Rate is Prime + 3% since 2025", "Agrees with Fact(s)?": "No",
                   "Disagreement Detail": "Rate changed to Prime + 3%"},
    }
    set_cells(ans, "Answers", "Question ID", typed)
    set_cells(fg, "Process Catalog", "Catalog ID", {"C2C-BIL-02": {"Fit Status": "Configure", "Priority": "Must"},
                                                      "C2C-BIL-02-S10": {"Fit Status": "Fit"}})
    r1 = run("2026-10-02")
    a = rows(ans, "Answers", "Question ID")
    ok = all(a[q][c] == v for q, d in typed.items() for c, v in d.items())
    check("1a answer workbook keeps every typed value", ok)
    f = rows(fg, "Process Catalog", "Catalog ID")
    check("1b fit-gap workbook keeps typed values",
          f["C2C-BIL-02"]["Fit Status"] == "Configure" and f["C2C-BIL-02"]["Priority"] == "Must"
          and f["C2C-BIL-02-S10"]["Fit Status"] == "Fit")
    check("1c backups written", any((repo / "answers/.backup").glob("*.xlsx")) and any((fit_gap(repo, "C2C").parent / ".backup").glob("*.xlsx")))
    check("stamp recorded for fact-reading answers only",
          a["C2C-ORG-Q1"]["Fact Versions Used"].startswith("business_units@draft#") and not a["C2C-CFG-Q1"]["Fact Versions Used"])
    check("fit-gap Linked Answers column filled", "captured" in (f["C2C-BIL-01"]["Linked Answers"] or ""),
          f["C2C-BIL-01"]["Linked Answers"])
    report = (repo / "answers/run_report.md").read_text()
    check("4 disagreement routed to owner (AR) in report",
          "### AR" in report and "late_charge_policy" in report and "Prime + 3%" in report)

    # Editing a Draft value must not make anything stale
    set_fact(repo, "business_units", value=["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH", "CTRUS", "RTRUS", "NEWBU"])
    run("2026-10-03")
    a = rows(ans, "Answers", "Question ID")
    check("2a editing a Draft fact does not make answers stale", a["C2C-ORG-Q1"]["Answer Status"] == "Captured")

    # Confirming the value the answer was given against -> not stale.
    # (The answer was stamped against the ORIGINAL draft; confirm the original value.)
    set_fact(repo, "business_units", value=["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH", "CTRUS", "RTRUS"], status="Confirmed",
             confirmed_by="GL lead", confirmed_date="2026-10-04")
    r = run("2026-10-04")
    a = rows(ans, "Answers", "Question ID")
    check("2b confirming the same value does not make answers stale", a["C2C-ORG-Q1"]["Answer Status"] == "Captured",
          a["C2C-ORG-Q1"]["Stale Reason"])
    check("fact version recorded v1", ("business_units", 0, 1) in r["changes"])
    biz = biz_path.read_text()
    check("3b business edition shows the confirmed value", "CLIENT_BU; CLIENT_HOUSING_BU; RMRCH; CTRUS; RTRUS" in biz)

    # Confirming a different value -> exactly the dependent answer goes stale
    set_fact(repo, "business_units", value=["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH", "CTRUS", "RTRUS", "HPL"], status="Confirmed")
    run("2026-10-05")
    a = rows(ans, "Answers", "Question ID")
    stale = sorted(q for q, v in a.items() if v["Answer Status"] == "Stale")
    check("2c changed confirmation makes exactly the dependent answer stale", stale == ["C2C-ORG-Q1"], stale)
    check("stale reason names the fact and version", "business_units confirmed as v2" in (a["C2C-ORG-Q1"]["Stale Reason"] or ""))

    # BA re-checks and sets Re-stamp
    set_cells(ans, "Answers", "Question ID", {"C2C-ORG-Q1": {"Re-stamp?": "Yes"}})
    run("2026-10-06")
    a = rows(ans, "Answers", "Question ID")
    check("re-stamp clears Stale and the Re-stamp flag",
          a["C2C-ORG-Q1"]["Answer Status"] == "Captured" and not a["C2C-ORG-Q1"]["Re-stamp?"]
          and "@v2#" in a["C2C-ORG-Q1"]["Fact Versions Used"])

    # Retire a question: the row and its answer move to Archive
    qp = repo / "questionnaires/rcv_questions.yaml"
    q = yaml.safe_load(qp.read_text())
    sec = next(s for s in q["sections"] if s["name"] == "Receivables Configuration and Policies")
    sec["questions"] = [x for x in sec["questions"] if x["id"] != "C2C-CFG-Q1"]
    qp.write_text(yaml.safe_dump(q, sort_keys=False, allow_unicode=True))
    run("2026-10-07")
    arch = load_workbook(ans)["Archive"]
    hdr = [c.value for c in arch[1]]
    archived = [dict(zip(hdr, r)) for r in arch.iter_rows(min_row=2, values_only=True)]
    check("retired question's answer kept in Archive",
          any(x.get("Answer") == "Invoices and credit memos only" for x in archived))
    a = rows(ans, "Answers", "Question ID")
    check("retiring a question leaves other IDs and answers in place",
          "C2C-CFG-Q1" not in a and a["C2C-CFG-Q3"]["Answer"] == "Standard coding is enough"
          and a["C2C-ARB-02-Q1"]["Answer"] == "Rate is Prime + 3% since 2025" and "C2C-VOL-Q1" in a)

    # A new question without an id gets the next free number, never the retired C2C-CFG-Q1
    q = yaml.safe_load(qp.read_text())
    next(x for x in q["sections"] if x["process"] == "C2C-CFG")["questions"].append({"text": "New test question?", "catalog_note": "test"})
    qp.write_text(yaml.safe_dump(q, sort_keys=False, allow_unicode=True))
    run("2026-10-08")
    a = rows(ans, "Answers", "Question ID")
    new = [k for k, v in a.items() if v["Question"] == "New test question?"]
    check("new question gets next free id (C2C-CFG-Q5)", new == ["C2C-CFG-Q5"], new)

    # ---- two catalogs, two modules
    fg_i2p = fit_gap(repo, "I2P")
    check("two catalogs: I2P fit-gap workbook generated", fg_i2p.exists())
    pay = repo / "answers/APY_answers.xlsx"
    set_cells(pay, "Answers", "Question ID", {"I2P-CSH-Q2": {"Answer": "BAI2 files from RBC daily"},
                                               "I2P-INV-Q13": {"Answer": "Routed by department and dollar threshold"}})
    set_cells(fg_i2p, "Process Catalog", "Catalog ID", {"I2P-INV-14": {"Fit Status": "Configure"}})
    res = run("2026-10-09")
    c2c = rows(fg, "Process Catalog", "Catalog ID")
    i2p = rows(fg_i2p, "Process Catalog", "Catalog ID")
    check("cross-guide link: AP answer shows on the C2C shared process",
          "captured" in (c2c["C2C-CSH-02"]["Linked Answers"] or ""), c2c["C2C-CSH-02"]["Linked Answers"])
    check("I2P fit-gap keeps typed values and links AP answers",
          i2p["I2P-INV-14"]["Fit Status"] == "Configure" and "captured" in (i2p["I2P-INV-14"]["Linked Answers"] or ""))
    # Derived from discovery.yaml, not hard-coded: the pipeline takes any number of catalogs,
    # so adding one (GHR in HCM Wave 0) must not fail this check.
    expected_guides = {yaml.safe_load((repo / c["catalog"]).read_text(encoding="utf-8"))["guide"]["id"]
                       for c in yaml.safe_load((repo / "discovery.yaml").read_text(encoding="utf-8"))["catalogs"]}
    reported_guides = {g for g, *_ in res["coverage"]}
    check("coverage reported per catalog", reported_guides == expected_guides,
          f"reported {sorted(reported_guides)} vs configured {sorted(expected_guides)}")
    pq = repo / "questionnaires/apy_questions.yaml"
    pq.write_text(pq.read_text().replace("catalog: [I2P-BAL-06]", "catalog: [I2P-BAL-99]", 1))
    res = run("2026-10-10")
    check("unknown cross-guide reference reported", any("I2P-BAL-99" in p for p in res["problems"]), res["problems"])

    # ---- consolidated questionnaire workbook
    qwb = repo / "questionnaires/Finance_Procurement_Questionnaire.xlsx"
    def qrows(sheet):
        ws = load_workbook(qwb)[sheet]
        return {r[0].value: r[3].value for r in ws.iter_rows(min_row=2) if r[0].value}
    wb = load_workbook(qwb)
    for sheet, qid, val in (("05 Procurement", "PRO-REQ-Q2", "Approval by value per By-law Policy 2"),
                            ("00 Shared", "SHARED-FX-Q1", "CAD and USD"),
                            ("01 Finance", "SHARED-ORG-Q1", "One legal entity, five BUs")):   # typed over a formula
        ws = wb[sheet]
        for r in ws.iter_rows(min_row=2):
            if r[0].value == qid:
                r[3].value = val
    vs = wb["05 Procurement Volumes"]
    vs["B2"] = 12000
    wb.save(qwb)
    set_cells(repo / "answers/RCV_answers.xlsx", "Answers", "Question ID", {"C2C-CFG-Q2": {"Answer": "Gap-free invoice numbers"}})
    res = run("2026-10-12")
    check("workbook keeps typed answers", qrows("05 Procurement").get("PRO-REQ-Q2") == "Approval by value per By-law Policy 2")
    check("workbook keeps typed volumes", load_workbook(qwb)["05 Procurement Volumes"]["B2"].value == 12000)
    check("shared answer typed over a formula moves to 00 Shared",
          qrows("00 Shared").get("SHARED-ORG-Q1") == "One legal entity, five BUs"
          and str(qrows("01 Finance").get("SHARED-ORG-Q1", "")).startswith("=IFERROR"))
    check("module answer workbook fills empty workbook cells", qrows("04 Receivables").get("C2C-CFG-Q2") == "Gap-free invoice numbers")
    check("workbook backup written", any((repo / "questionnaires/.backup").glob("*.xlsx")))
    pr = repo / "questionnaires/prc_questions.yaml"
    d = yaml.safe_load(pr.read_text())
    for sec in d["sections"]:
        sec["questions"] = [x for x in sec["questions"] if x["id"] != "PRO-REQ-Q2"]
    pr.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True))
    run("2026-10-13")
    run("2026-10-14")   # twice: orphans must survive more than one regeneration
    oa = load_workbook(qwb)["Orphaned Answers"]
    check("retired question's typed answer kept on Orphaned Answers across regenerations",
          any(r[1] == "PRO-REQ-Q2" and r[3] == "Approval by value per By-law Policy 2" for r in oa.iter_rows(min_row=2, values_only=True)))

    # ---- reverse sync: questionnaire workbook (BA capture point) -> answer workbooks
    set_cells(repo / "answers/RCV_answers.xlsx", "Answers", "Question ID", {"C2C-CRD-Q2": {"Answer": "Old analyst text"}})
    wb = load_workbook(qwb)
    for r in wb["04 Receivables"].iter_rows(min_row=2):
        if r[0].value == "C2C-CUS-Q4":
            r[3].value = "Billing contacts complete for 80% of customers"
        if r[0].value == "C2C-CRD-Q2":
            r[3].value = "Workshop answer from the BA"
    wb.save(qwb)
    res = run("2026-10-15")
    ra = rows(repo / "answers/RCV_answers.xlsx", "Answers", "Question ID")
    check("reverse sync: workbook answer reaches the answer workbook",
          ra["C2C-CUS-Q4"]["Answer"] == "Billing contacts complete for 80% of customers" and ra["C2C-CUS-Q4"]["Answer Source"] == "BA")
    check("reverse sync: workbook wins a conflict, earlier text kept as superseded",
          ra["C2C-CRD-Q2"]["Answer"] == "Workshop answer from the BA" and "Old analyst text" in (ra["C2C-CRD-Q2"]["Superseded Answer"] or ""))
    check("reverse sync: conflict noted in the run report", any("C2C-CRD-Q2" in p and "Superseded" in p for p in res["problems"]))
    run("2026-10-16")
    ra = rows(repo / "answers/RCV_answers.xlsx", "Answers", "Question ID")
    check("reverse sync is stable on the next run (no duplicate superseded text)",
          (ra["C2C-CRD-Q2"]["Superseded Answer"] or "").count("Old analyst text") == 1)

    # ---- old single-catalog config still works
    old = repo / "old.yaml"
    d = yaml.safe_load(cfg.read_text())
    d["catalog"], d["fit_gap"] = d["catalogs"][0]["catalog"], d["catalogs"][0]["fit_gap"]
    del d["catalogs"]
    d["modules"] = d["modules"][:1]
    old.write_text(yaml.safe_dump(d))
    try:
        run_discovery.run(old, today="2026-10-11")
        check("single-catalog config (old form) still runs", True)
    except Exception as e:
        check("single-catalog config (old form) still runs", False, repr(e))

    # ---- Visio drawings
    import zipfile
    from lxml import etree
    from rexflow import load as load_cat, iter_processes as iter_p
    from vsdx_writer import write_vsdx
    cat = load_cat(COL / "catalog/c2c.yaml", COL / "roles/oracle_roles.yaml")
    vf = write_vsdx(cat, repo.parents[1] / "output" / "test.vsdx")
    z = zipfile.ZipFile(vf)
    ok = all(etree.fromstring(z.read(n)) is not None for n in z.namelist() if n.endswith((".xml", ".rels")))
    pages = [n for n in z.namelist() if n.startswith("visio/pages/page") and n != "visio/pages/pages.xml"]
    flows = [p for _, p in iter_p(cat) if p["steps"]]
    check("vsdx: package parts are well-formed XML", ok)
    check("vsdx: one page per flow plus contents", len(pages) == len(flows) + 1, f"{len(pages)} vs {len(flows) + 1}")
    page2 = z.read("visio/pages/page2.xml").decode()
    check("vsdx: steps carry Catalog ID shape data", f"{flows[0]['id']}-S01" in page2 and 'N="CatalogID"' in page2)
    names = set(z.namelist())
    check("vsdx: built on the Visio template (document, masters, windows parts present)",
          {"visio/document.xml", "visio/masters/master1.xml", "visio/windows.xml", "visio/pages/_rels/page2.xml.rels"} <= names)
    n_edges = sum(len(s["next"]) for s in flows[0]["steps"])
    check("vsdx: every flow edge is a glued connector (two Connect records each)",
          page2.count("<Connect ") == 2 * n_edges and page2.count('Master="2"') == n_edges,
          f"{page2.count('<Connect ')} connects for {n_edges} edges")

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
    shutil.rmtree(repo.parent)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
