#!/usr/bin/env python3
"""
reorganize_questionnaires -- ONE-OFF migration (2026-10-04): group every question by business process and give
it a process-based ID.

    python local/generator/reorganize_questionnaires.py      # dry run: prints the plan summary only
    python local/generator/reorganize_questionnaires.py --apply # rewrites the question files and every reference

New ID format:  <process code>-Q<n>     e.g. C2C-PAY-Q4, I2P-INV-Q12, SHARED-FX-Q2
Each section carries `process: <code>`; questions keep the old ID in `was:` so answers carry over.
HCM questionnaires (HRS, PRL) are not touched.

What --apply does
  1. regroups the eight question files (rcv, apy, shr, fin, inv, prj, prc, eam) and writes questionnaires/id_map.yaml
  2. rewrites old IDs in catalog notes, the policy register, prefill files, the backlog and answers.py
  3. renames the Question ID cells in the answer workbooks and the consolidated questionnaire workbook
  Every file it changes is copied to questionnaires/archive/pre-reorg-2026-10-04/ first.
"""
import argparse
import re
import shutil
import sys
from collections import OrderedDict
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "data" / "collected"
QDIR = ROOT / "questionnaires"
BACKUP = QDIR / "archive" / "pre-reorg-2026-10-04"

# ----------------------------------------------------------------------------- the plan
# groups: (code, name, [old section names -- exact, or a substring when it starts with '~'])
# moves : {old question id: group code} for questions that belong to a different process than their old section

RCV = dict(
    version="v4", ws_code="C2C-VOL",
    groups=[
        ("C2C-ORG", "Organization and Operating Model", ["Organizational & Enterprise Structure"]),
        ("C2C-CFG", "Receivables Configuration and Policies", ["Receivables Configuration & Policies"]),
        ("C2C-CUS", "Customer Master and Account Model", ["Customers & Account Model"]),
        ("C2C-CRD", "Credit Management", ["Credit Management"]),
        ("C2C-BIL-03", "Billing Source Systems and AutoInvoice", ["Billing & Source Systems"]),
        ("C2C-TAX", "Tax Determination", ["Tax Determination"]),
        ("C2C-BIL", "Invoicing and Document Delivery", ["Invoicing & Document Delivery"]),
        ("C2C-PAY", "Receipts and Cash Application", ["Receipts & Cash Application"]),
        ("C2C-CSH", "Cash Management and Reconciliation", ["Cash Management & Reconciliation"]),
        ("C2C-BIL-05", "Adjustments, Write-offs and Disputes", ["Adjustments, Write-offs & Disputes"]),
        ("C2C-ARB-02", "Late Charges", ["Late Charges"]),
        ("C2C-ARB-03", "Statements", []),
        ("C2C-COL", "Collections and Dunning", ["Collections & Dunning"]),
        ("C2C-BMG", "Customer Self-Service", ["Customer Self-Service"]),
        ("C2C-REV", "Revenue Management (IFRS 15 / ASC 606)", ["~Revenue Management"]),
        ("C2C-ICO", "Intercompany and Netting", ["Intercompany & Netting"]),
        ("C2C-ARB-04", "Period Close and Accounting", ["Period Close & Accounting"]),
        ("C2C-FX", "Multi-Currency and Exchange Rates", ["Multi-Currency & Exchange Rates"]),
        ("C2C-RPT", "Reporting and Analytics", ["Reporting & Analytics"]),
        ("C2C-INT", "Integrations", ["Integrations"]),
        ("C2C-MIG", "Data Migration and Quality", ["Data Migration & Quality"]),
        ("C2C-SEC", "Security, Roles and Segregation of Duties", ["Security, Roles & Segregation of Duties"]),
        ("C2C-TEC", "Technology and Extensibility", ["Technology & Extensibility"]),
        ("C2C-OTH", "Other Requirements", ["Other Requirements"]),
    ],
    moves={"RCV-02": "C2C-BIL", "RCV-17": "C2C-ARB-03", "RCV-50": "C2C-ARB-03", "RCV-25": "C2C-REV"},
)

APY = dict(
    version="v3", ws_code=None,
    groups=[
        ("I2P-ORG", "Organization and Current Systems", ["~General Information"]),
        ("I2P-SUP", "Supplier Master and Onboarding", ["~Suppliers"]),
        ("I2P-INV", "Invoice Entry, Matching and Approval", ["~Invoices"]),
        ("I2P-INV-10", "Supplier Portal", ["Supplier Portal"]),
        ("I2P-INV-09", "Taxes and Withholding", ["~Tax"]),
        ("I2P-PAY", "Payments", ["~Payments"]),
        ("I2P-CSH", "Treasury and Banking", ["~Treasury"]),
        ("I2P-CTL", "Public Sector Spending Controls", ["~Public Sector"]),
        ("I2P-CAP", "Grants, Capital Projects and Infrastructure", ["~Grants"]),
        ("I2P-BAL-06", "Period Close and Accounting", ["~Closing"]),
        ("I2P-BAL-01", "Reporting", ["~Reporting"]),
        ("I2P-AUD", "Audit and Compliance", ["~Audit"]),
        ("I2P-SEC", "Security and Segregation of Duties", ["~Security"]),
        ("I2P-MIG", "Conversion and Data Migration", ["~Conversion"]),
        ("I2P-OTH", "Other", ["~Other"]),
    ],
    moves={"APY-98": "I2P-BAL-06", "APY-99": "I2P-BAL-06"},
)

SHR = dict(
    version="v2", ws_code=None,
    groups=[
        ("SHARED-ORG", "Enterprise and Legal Structure", ["Enterprise & Legal Structure"]),
        ("SHARED-FX", "Multi-Currency and Exchange Rates", ["Multi-Currency & Exchange Rates"]),
        ("SHARED-BUD", "Budgetary Control and Encumbrances", ["Budgetary Control & Encumbrances"]),
        ("SHARED-P2P", "Matching, Payments and Supplier Portal", ["Matching, Payments & Supplier Portal"]),
        ("SHARED-FAP", "Fixed Assets and Capital Projects", ["Fixed Assets & Capital Projects"]),
        ("SHARED-CLS", "Close Process and Orchestration", ["Close Process & Orchestration"]),
        ("SHARED-RPT", "Reporting Tools and Analytics", ["Reporting Tools & Analytics"]),
        ("SHARED-SEC", "Security, Roles and Segregation of Duties", ["Security, Roles & Segregation of Duties"]),
        ("SHARED-INT", "Integrations", ["Integrations"]),
        ("SHARED-MIG", "Data Migration and Quality", ["Data Migration & Quality"]),
    ],
    moves={},
)

FIN = dict(
    version="v1", ws_code=None,
    groups=[
        ("GLG-ENT", "Enterprise and Legal Structure", ["Enterprise & Legal Structure"]),
        ("GLG-LED", "Ledger Configuration", ["Ledger Configuration"]),
        ("GLG-COA", "Chart of Accounts Design", ["Chart of Accounts Design"]),
        ("GLG-CAL", "Accounting Calendar", ["Accounting Calendar"]),
        ("GLG-FX", "Multi-Currency", ["Multi-Currency"]),
        ("SLA-ACC", "Subledger Accounting (SLA)", ["Subledger Accounting (SLA)"]),
        ("GLG-JNL", "Journals and Approvals", ["Journals & Approvals"]),
        ("GLG-ALC", "Allocations and Automations", ["Allocations & Automations"]),
        ("GLG-AP", "Procurement and Payables Integration", ["Procurement & AP Integration"]),
        ("GLG-AR", "Receivables and Billing Integration", ["AR & Billing Integration"]),
        ("GLG-PRJ", "Projects and Grants", ["Projects & Grants"]),
        ("AST-FA", "Fixed Assets", ["Fixed Assets"]),
        ("GLG-BUD", "Budgetary Control and Encumbrances", ["Budgetary Control & Encumbrances"]),
        ("GLG-CLS", "Close Process and Orchestration", ["Close Process & Orchestration"]),
        ("GLG-RPT", "Financial Reporting and Analytics", ["Financial Reporting & Analytics"]),
    ],
    moves={},
)

INV = dict(
    version="v1", ws_code="IVM-VOL",
    groups=[
        ("IVM-FND", "Foundation and Enterprise Configuration", ["Foundation & Enterprise Configuration"]),
        ("PMD-ITM", "Item Model and Product Definitions", ["Item Model & Product Definitions"]),
        ("PMD-GOV", "Data Governance", ["Data Governance"]),
        ("RCG-RCV", "Receiving and Put-away", ["Receiving & Put-away"]),
        ("IVM-LOC", "Storage Locations and Warehouse Operations", ["Storage Locations & Warehouse Operations"]),
        ("IVM-TRX", "Inventory Transactions and Controls", ["Inventory Transactions & Controls"]),
        ("RPL-REP", "Replenishment and Planning", ["Replenishment & Planning"]),
        ("IVM-CON", "Consigned and VMI Inventory", ["Consigned & VMI Inventory"]),
        ("IVM-CNT", "Physical Inventory and Cycle Counting", ["Physical Inventory & Cycle Counting"]),
        ("SCC-VAL", "Costing and Valuation (Cost Management)", ["Costing & Valuation (Cost Management)"]),
        ("IVM-FUL", "Order Fulfillment Touchpoints", ["Order Fulfillment Touchpoints"]),
        ("IVM-RPT", "Reporting and Analytics", ["Reporting & Analytics"]),
        ("IVM-SEC", "Security and Roles", ["Security & Roles"]),
        ("IVM-INT", "Integrations", ["Integrations"]),
        ("IVM-MIG", "Data Migration (Conversions)", ["Data Migration (Conversions)"]),
        ("IVM-ENV", "Environments and Release Management", ["Environments & Release Management"]),
        ("IVM-OTH", "Other Considerations", ["Other Considerations"]),
    ],
    moves={},
)

PRJ = dict(
    version="v1", ws_code="PFP-VOL",
    groups=[
        ("PFP-ORG", "Organizational and Enterprise Structure", ["Organizational & Enterprise Structure"]),
        ("PFP-PRT", "Project Portfolio and Types", ["Project Portfolio & Types"]),
        ("PEM-STR", "Project Structures and Governance", ["Project Structures & Governance"]),
        ("PEM-BUD", "Planning, Budgets and Forecasts", ["Planning, Budgets & Forecasts"]),
        ("PEM-RES", "Resource Management and Time", ["Resource Management & Time"]),
        ("PJC-PRO", "Procurement for Projects", ["Procurement for Projects"]),
        ("PJC-CST", "Cost Collection and Accounting", ["Cost Collection & Accounting"]),
        ("PJC-ICO", "Intercompany, Interproject and Cross-Charge", ["Intercompany, Interproject & Cross-Charge"]),
        ("PJB-BIL", "Contract and Billing (Project Billing / Enterprise Contracts)", ["~Contract & Billing"]),
        ("PJC-CAP", "Assets Capitalization (CIP to FA)", ["Assets Capitalization (CIP to FA)"]),
        ("PJC-FX", "Multi-Currency and Exchange Rates", ["Multi-Currency & Exchange Rates"]),
        ("PJC-CLS", "Period Close and Controls", ["Period Close & Controls"]),
        ("PPR-RPT", "Reporting, Analytics and KPIs", ["Reporting, Analytics & KPIs"]),
        ("PFP-SEC", "Security, Roles and Segregation of Duties", ["Security, Roles & Segregation of Duties"]),
        ("PFP-INT", "Integrations", ["Integrations"]),
        ("PFP-MIG", "Data Migration and Quality", ["Data Migration & Quality"]),
        ("PFP-OTH", "Other Requirements", ["Other Requirements"]),
    ],
    moves={},
)

PRC = dict(
    version="v1", ws_code="PRO-VOL",
    groups=[
        ("PRO-ORG", "Organizational and Operating Model", ["Organizational & Operating Model"]),
        ("PRO-ENT", "Enterprise and Procurement Structure", ["Enterprise & Procurement Structure"]),
        ("PRO-SUP", "Supplier Lifecycle and Qualification", ["Supplier Lifecycle & Qualification"]),
        ("PRO-CAT", "Item and Catalog Management", ["Item & Catalog Management"]),
        ("PRO-SRC", "Sourcing and Negotiations", ["Sourcing & Negotiations"]),
        ("PCN-CON", "Procurement Contracts (Enterprise Contracts)", ["Procurement Contracts (Enterprise Contracts)"]),
        ("PRO-REQ", "Requisitions and Approvals (Self Service Procurement)", ["~Requisitions & Approvals"]),
        ("PRO-PO", "Purchase Orders and Agreements", ["Purchase Orders & Agreements"]),
        ("PRO-RCV", "Receiving, Inspection, and Returns", ["Receiving, Inspection, and Returns"]),
        ("PRO-INV", "Invoicing and Matching (Payables Integration)", ["~Invoicing & Matching"]),
        ("PRO-BUD", "Budgetary Control and Encumbrances", ["Budgetary Control & Encumbrances"]),
        ("PRO-PRC", "Pricing, Taxes and Charges", ["Pricing, Taxes & Charges"]),
        ("PRO-FX", "Multi-Currency and Multi-Language", ["Multi-Currency & Multi-Language"]),
        ("PRO-WFL", "Workflow and Notifications", ["Workflow & Notifications"]),
        ("PRO-CLS", "Close, Reconciliation and Controls", ["Close, Reconciliation & Controls"]),
        ("PRO-POL", "Compliance and Policies", ["Compliance & Policies"]),
        ("PRO-RPT", "Reporting and Analytics", ["Reporting & Analytics"]),
        ("PRO-SEC", "Security, Roles and Segregation of Duties", ["Security, Roles & Segregation of Duties"]),
        ("PRO-INT", "Integrations", ["Integrations"]),
        ("PRO-MIG", "Data Migration and Quality", ["Data Migration & Quality"]),
        ("PRO-TEC", "Technology and Extensibility", ["Technology & Extensibility"]),
        ("PRO-OTH", "Other Requirements", ["Other Requirements"]),
    ],
    moves={},
)

EAM = dict(
    version="v1", ws_code=None,
    groups=[
        ("EAM-SCP", "Scope, ownership and users", ["Scope, ownership and users"]),
        ("EAM-AST", "Assets", ["Assets"]),
        ("EAM-INV", "Inventory and stores", ["Inventory and stores"]),
        ("EAM-PUR", "Purchasing and receiving", ["Purchasing and receiving"]),
        ("EAM-CST", "Costing and finance links", ["Costing and finance links"]),
        ("EAM-BND", "Boundary between Octave and Oracle", ["Boundary between Octave and Oracle"]),
        ("EAM-INT", "Interfaces and feeds", ["Interfaces and feeds"]),
        ("EAM-IT", "IT and integration (Oracle Integration Cloud)", ["IT and integration (Oracle Integration Cloud)"]),
        ("EAM-SUP", "Reports, security and support", ["Reports, security and support"]),
    ],
    moves={},
)

PLANS = OrderedDict([("shr", SHR), ("rcv", RCV), ("apy", APY), ("fin", FIN), ("inv", INV), ("prj", PRJ),
                     ("prc", PRC), ("eam", EAM)])

NEW_ID_NOTE = [
    "# Reorganized by business process on 2026-10-04. Sections are processes (`process:` holds the code) and every",
    "# question ID is <process code>-Q<n>, for example C2C-PAY-Q4. `was:` holds the pre-reorganization ID;",
    "# questionnaires/id_map.yaml lists every old -> new pair.",
    "# IDs are FROZEN once a questionnaire has gone out: never renumber or reuse one. A new question needs no id;",
    "# the renderer gives it the next free number in its section. Retired questions: delete them; their answers",
    "# move to the Archive sheet and the number is not reused.",
]


# ----------------------------------------------------------------------------- helpers
def find_sections(old_secs, token):
    if token.startswith("~"):
        return [s for s in old_secs if token[1:] in s["name"]]
    return [s for s in old_secs if s["name"] == token]


def header_comment(raw: str):
    out = []
    for line in raw.splitlines():
        if line.startswith("#") or not line.strip():
            out.append(line)
        else:
            break
    drop = ("IDs are FROZEN", "New questions: add without an id", "Retired questions: delete", "IDs are not yet frozen",
            "IDs are numbered")
    out = [ln for ln in out if not any(d in ln for d in drop)]
    while out and not out[-1].strip():
        out.pop()
    return out


def regroup(key, plan):
    path = QDIR / f"{key}_questions.yaml"
    raw = path.read_text(encoding="utf-8")
    q = yaml.safe_load(raw)
    old_secs = q["sections"]
    sec_group = {}
    for code, name, tokens in plan["groups"]:
        for t in tokens:
            hits = find_sections(old_secs, t)
            if len(hits) != 1:
                sys.exit(f"{key}: token {t!r} matched {len(hits)} sections")
            if hits[0]["name"] in sec_group:
                sys.exit(f"{key}: section {hits[0]['name']!r} mapped twice")
            sec_group[hits[0]["name"]] = code
    unmapped = [s["name"] for s in old_secs if s["name"] not in sec_group]
    if unmapped:
        sys.exit(f"{key}: sections not in the plan: {unmapped}")
    groups = OrderedDict((code, dict(name=name, shared=[], gate=None, analyst_note=[], questions=[]))
                         for code, name, _ in plan["groups"])
    moves = plan["moves"]
    seen_moves = set()
    for s in old_secs:
        g = groups[sec_group[s["name"]]]
        g["shared"].extend(s.get("shared", []))
        if s.get("gate"):
            g["gate"] = s["gate"]
        if s.get("analyst_note"):
            g["analyst_note"].append(s["analyst_note"])
        for it in s["questions"]:
            if it["id"] in moves:
                seen_moves.add(it["id"])
                groups[moves[it["id"]]]["questions"].append(it)
            else:
                g["questions"].append(it)
    missing = set(moves) - seen_moves
    if missing:
        sys.exit(f"{key}: moves for unknown ids {missing}")
    id_map = OrderedDict()
    new_sections = []
    for code, g in groups.items():
        qs = []
        for n, it in enumerate(g["questions"], 1):
            new = f"{code}-Q{n}"
            id_map[it["id"]] = new
            d = OrderedDict(id=new)
            for k, v in it.items():
                if k != "id":
                    d[k] = v
            d["was"] = it["id"]
            qs.append(d)
        sec = OrderedDict(name=g["name"], process=code)
        if g["gate"]:
            sec["gate"] = g["gate"]
        if g["analyst_note"]:
            sec["analyst_note"] = " ".join(g["analyst_note"])
        if g["shared"]:
            sec["shared"] = g["shared"]
        sec["questions"] = qs
        new_sections.append(sec)
    ws = q.get("worksheet")
    if ws:
        wsn = OrderedDict(id=f"{plan['ws_code']}-Q1")
        for k, v in ws.items():
            if k != "id":
                wsn[k] = v
        wsn["was"] = ws["id"]
        id_map[ws["id"]] = wsn["id"]
        ws = wsn
    return q, raw, new_sections, ws, id_map


# ----------------------------------------------------------------------------- reference rewriting
def build_remapper(full_map):
    pfx = sorted({k.rsplit("-", 1)[0] for k in full_map}, key=len, reverse=True)
    alt = "|".join(re.escape(p) for p in pfx)
    single = re.compile(rf"(?<![A-Za-z0-9-])({alt})-(\d{{2,3}})(?![0-9A-Za-z])")
    rng = re.compile(rf"(?<![A-Za-z0-9-])({alt})-(\d{{2,3}})\s+(?:to|–|-)\s+\1-(\d{{2,3}})(?![0-9A-Za-z])")

    def expand(m):
        p, lo, hi = m.group(1), int(m.group(2)), int(m.group(3))
        ids = [f"{p}-{i:02d}" for i in range(lo, hi + 1) if f"{p}-{i:02d}" in full_map]
        return ", ".join(full_map[i] for i in ids) if ids else m.group(0)

    def remap(text):
        if not isinstance(text, str):
            return text
        text = rng.sub(expand, text)
        return single.sub(lambda m: full_map.get(m.group(0), m.group(0)), text)
    return remap


def remap_tree(x, remap, skip=("id", "was", "process", "v2")):
    if isinstance(x, str):
        return remap(x)
    if isinstance(x, list):
        return [remap_tree(i, remap) for i in x]
    if isinstance(x, dict):
        return type(x)((k, v if k in skip else remap_tree(v, remap)) for k, v in x.items())
    return x


# ----------------------------------------------------------------------------- yaml out
class D(yaml.SafeDumper):
    pass


D.add_representer(OrderedDict, lambda d, v: d.represent_mapping("tag:yaml.org,2002:map", v.items()))
D.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))
D.add_representer(list, lambda d, v: d.represent_sequence(
    "tag:yaml.org,2002:seq", v, flow_style=bool(v) and all(isinstance(i, str) and len(i) < 40 for i in v)))


def dump(doc):
    return yaml.dump(doc, Dumper=D, sort_keys=False, allow_unicode=True, width=140, default_flow_style=False)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    built, full_map = {}, OrderedDict()
    for key, plan in PLANS.items():
        q, raw, secs, ws, idm = regroup(key, plan)
        built[key] = (q, raw, secs, ws, idm)
        clash = set(idm) & set(full_map)
        if clash:
            sys.exit(f"old ids clash between files: {clash}")
        full_map.update(idm)
        n_old = sum(len(s["questions"]) for s in q["sections"]) + (1 if q.get("worksheet") else 0)
        assert n_old == len(idm), (key, n_old, len(idm))
        print(f"{key}: {len(idm)} questions -> {len(secs)} process sections")
    new_ids = list(full_map.values())
    assert len(new_ids) == len(set(new_ids)), "new ids not unique"
    remap = build_remapper(full_map)

    if not a.apply:
        for key, (q, raw, secs, ws, idm) in built.items():
            print(f"\n== {key}")
            for s in secs:
                print(f"  {s['process']:11} {s['name'][:55]:55} {len(s['questions']):3} q  shared={len(s.get('shared', []))}")
        print("\n(dry run; use --apply)")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)

    def backup(p: Path):
        dest = BACKUP / p.relative_to(REPO).as_posix().replace("/", "__")
        if not dest.exists():
            shutil.copy2(p, dest)

    # 1. question files
    for key, (q, raw, secs, ws, idm) in built.items():
        path = QDIR / f"{key}_questions.yaml"
        backup(path)
        doc = OrderedDict(prefix=q["prefix"], title=q["title"], version=PLANS[key]["version"])
        for k, v in q.items():
            if k not in ("prefix", "title", "version", "sections", "worksheet"):
                doc[k] = v
        doc["sections"] = secs
        if ws:
            doc["worksheet"] = ws
        doc = remap_tree(doc, remap)
        if "business_intro" in doc:
            doc["business_intro"] = doc["business_intro"].replace("SHARED-nn", "SHARED-...")
        head = [remap(ln) for ln in header_comment(raw)] + NEW_ID_NOTE
        path.write_text("\n".join(head) + "\n\n" + dump(doc), encoding="utf-8")
    (QDIR / "id_map.yaml").write_text(
        "# Old (pre-2026-10-04) question ID -> new process-based ID, for every reorganized questionnaire.\n"
        "# HCM questionnaires (HRS, PRL) are not included.\n" + dump(OrderedDict(full_map)), encoding="utf-8")

    # 2. text references elsewhere
    targets = [ROOT / "catalog" / "c2c.yaml", ROOT / "catalog" / "i2p.yaml", ROOT / "policy" / "policy_requirements.yaml",
               REPO / "local" / "prefill" / "netsuite_prefill.py", REPO / "local" / "prefill" / "build_prefill.py",
               ROOT / "prefill" / "netsuite_prefill_RCV.yaml", ROOT / "prefill" / "netsuite_prefill_APY.yaml",
               ROOT / "ERP_SCM_Backlog.md", REPO / "local" / "generator" / "answers.py"]
    for p in targets:
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8")
        new = remap(txt)
        if new != txt:
            backup(p)
            p.write_text(new, encoding="utf-8")
            print(f"rewrote references in {p.relative_to(REPO)}")

    # 3. workbooks: rename the Question ID cells
    from openpyxl import load_workbook
    wbs = [(ROOT / "answers" / "RCV_answers.xlsx", True), (ROOT / "answers" / "APY_answers.xlsx", True),
           (ROOT / "answers" / "SHARED_answers.xlsx", True), (QDIR / "Finance_Procurement_Questionnaire.xlsx", False)]
    for p, is_answers in wbs:
        if not p.exists():
            continue
        backup(p)
        wb = load_workbook(p)
        n = 0
        for ws in wb.worksheets:
            hdr = [c.value for c in ws[1]]
            if is_answers:
                if ws.title not in ("Answers", "Archive"):
                    continue
                col = hdr.index("Question ID")
            elif hdr[:1] == ["ID"]:
                col = 0
            elif ws.title == "Orphaned Answers":
                col = 1
            else:
                continue
            for row in ws.iter_rows(min_row=2):
                c = row[col]
                if isinstance(c.value, str) and c.value in full_map:
                    c.value = full_map[c.value]
                    n += 1
        wb.save(p)
        print(f"{p.name}: {n} question IDs renamed")


if __name__ == "__main__":
    main()
