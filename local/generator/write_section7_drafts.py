#!/usr/bin/env python3
"""Draft configuration workbooks and role SOP outlines from the catalogs and downloaded guides.

    python write_section7_drafts.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))

import rexflow  # noqa: E402
import layout  # noqa: E402

PDF = layout.COLLECTED / "source" / "oracle_pdf"
ROLES = layout.COLLECTED / "roles" / "oracle_roles.yaml"

# Slug fragments of Implementing (or getting-started) PDFs that belong to the module.
GUIDES: dict[str, list[tuple[str, str]]] = {
    "C2C": [("implementing-receivables-credit-to-cash", "Implementing Receivables Credit to Cash")],
    "I2P": [("implementing-payables-invoice-to-pay", "Implementing Payables Invoice to Pay"),
            ("how-do-i-configure-approvals", "How do I configure approvals?")],
    "CFG": [("implementing-enterprise-structures-and-general-ledger", "Implementing Enterprise Structures and General Ledger"),
            ("understanding-enterprise-structures", "Understanding Enterprise Structures"),
            ("using-functional-setup-manager", "Using Functional Setup Manager"),
            ("getting-started-with-your-financials-implementation", "Getting Started with Your Financials Implementation"),
            ("implementing-applications", "Implementing Applications")],
    "GLG": [("implementing-enterprise-structures-and-general-ledger", "Implementing Enterprise Structures and General Ledger")],
    "AST": [("implementing-assets", "Implementing Assets")],
    "PRO": [("implementing-procurement", "Implementing Procurement")],
    "RCG": [("implementing-mfg-scm-materials", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("implementing-manufacturing-and-supply-chain-materials-management", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("manufacturing-and-supply-chain-materials-management-implementation", "Getting Started with Your Manufacturing and Supply Chain Materials Management Implementation")],
    "IVM": [("implementing-mfg-scm-materials", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("implementing-manufacturing-and-supply-chain-materials-management", "Implementing Manufacturing and Supply Chain Materials Management")],
    "MFG": [("implementing-mfg-scm-materials", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("implementing-manufacturing-and-supply-chain-materials-management", "Implementing Manufacturing and Supply Chain Materials Management")],
    "SCC": [("implementing-mfg-scm-materials", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("implementing-manufacturing-and-supply-chain-materials-management", "Implementing Manufacturing and Supply Chain Materials Management")],
    "QMG": [("implementing-mfg-scm-materials", "Implementing Manufacturing and Supply Chain Materials Management"),
            ("implementing-manufacturing-and-supply-chain-materials-management", "Implementing Manufacturing and Supply Chain Materials Management")],
    "MNT": [("getting-started-with-your-maintenance-implementation", "Getting Started with Your Maintenance Implementation"),
            ("getting-started-maintenance", "Getting Started with Your Maintenance Implementation")],
    "SLA": [("implementing-subledger-accounting", "Implementing Subledger Accounting")],
    "GHR": [("implementing-global-human-resources", "Implementing Global Human Resources")],
    "PYC": [("implementing-payroll-for-canada", "Implementing Payroll for Canada"),
            ("implementing-global-payroll", "Implementing Global Payroll")],
    "PCS": [("implementing-global-payroll", "Implementing Global Payroll")],
    "TAX": [("implementing-tax", "Implementing Tax")],
    "EXP": [("implementing-expenses", "Implementing Expenses")],
    "LSA": [("implementing-lease-accounting", "Implementing Lease Accounting")],
    "JVM": [("implementing-joint-venture-management", "Implementing Joint Venture Management")],
    "AHB": [("implementing-accounting-hub.pdf", "Implementing Accounting Hub"),
            ("implementing-accounting-hub-reporting", "Implementing Accounting Hub Reporting")],
    "FAP": [("implementing-financials-for-asia-pacific", "Implementing Financials for Asia/Pacific")],
    "FEM": [("implementing-financials-for-emea", "Implementing Financials for EMEA")],
    "FUS": [("implementing-u-s-federal-financials", "Implementing U.S. Federal Financials")],
    "OMG": [("implementing-order-management", "Implementing Order Management")],
    "INN": [("implementing-innovation-management", "Implementing Innovation Management")],
    "SLG": [("service-logistics-implementation", "Getting Started with Service Logistics Implementation")],
    "SPL": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "DMG": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "SOP": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "OPR": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "PLC": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "RPL": [("implementing-supply-chain-planning", "Implementing Supply Chain Planning")],
    "PDV": [("implementing-product-management", "Implementing Product Management")],
    "PMD": [("implementing-product-management", "Implementing Product Management")],
    "PRJ": [("implementing-project-financial-management", "Implementing Project Financial Management and Grants Management"),
            ("getting-started-with-your-project-management-implementation", "Getting Started with Your Project Management Implementation")],
    "PJC": [("implementing-project-financial-management", "Implementing Project Financial Management and Grants Management")],
    "PJB": [("implementing-project-financial-management", "Implementing Project Financial Management and Grants Management")],
    "GRM": [("implementing-project-financial-management", "Implementing Project Financial Management and Grants Management")],
    "PPR": [("implementing-project-financial-management", "Implementing Project Financial Management and Grants Management")],
    "PEM": [("implementing-project-execution-management", "Implementing Project Execution Management")],
    "CRV": [("implementing-channel-revenue-management", "Implementing Channel Revenue Management")],
    "PSR": [("implementing-permitting-and-licensing", "Implementing Permitting and Licensing"),
            ("implementing-your-agency", "Implementing Your Agency")],
    "PFF": [("implementing-your-financials-framework", "Implementing Your Financials Framework")],
    "ISC": [("securing-applications", "Securing Applications"),
            ("implementing-security", "Implementing Security")],
    "BEN": [("implementing-benefits", "Implementing Benefits"),
            ("configuring-and-extending-benefits", "Configuring and Extending Benefits")],
    "CMP": [("implementing-compensation", "Implementing Compensation")],
    "REC": [("implementing-recruiting", "Implementing Recruiting")],
    "PRF": [("implementing-performance-management", "Implementing Performance Management")],
    "ABS": [("implementing-absence-management", "Implementing Absence Management")],
    "TLB": [("implementing-time-and-labor", "Implementing Time and Labor")],
    "GOL": [("implementing-goal-management", "Implementing Goal Management")],
    "CAR": [("implementing-career-development", "Implementing Career Development")],
    "TSR": [("implementing-talent-review", "Implementing Talent Review and Succession Management")],
    "LRN": [("implementing-learning", "Implementing Learning")],
    "DSK": [("implementing-dynamic-skills", "Implementing Dynamic Skills")],
    "HDK": [("implementing-help-desk", "Implementing Help Desk")],
    "WFS": [("implementing-and-administering-workforce-scheduling", "Implementing and Administering Workforce Scheduling")],
    "RMC": [("implementing-risk-management", "Implementing Risk Management")],
}

NOT_PUBLISHED = {
    "FAM": "The Financials 26D books page lists Using Financials for the Americas and does not publish an Implementing guide. A direct Implementing URL redirects to the family home. United States implementation guidance was located in Oracle AI Success Navigator (sign-in required): https://navigator.oracle.com/navigator-ui/?ojr=process-flow%3Bid%3De163ad13-598f-4933-910d-3d051e594e55%3Btags%3DGlobal%252FUnited%2520States. The guide titles and steps on that page were not copied.",
    "RVM": "The Financials 26D books page lists Using Revenue Management and does not publish an Implementing guide. A direct Implementing URL redirects to the family home.",
    "TPR": "The Human Resources books page does not list Implementing Enhanced Talent Profiles. A direct URL redirects to the Human Resources home.",
    "HAP": "No Implementing guide for HCM common features is published on the Human Resources books page.",
    "HDL": "HCM Data Loader is a loading guide. No separate Implementing guide is published on the Human Resources books page.",
    "WHS": "No Implementing guide for Workforce Health and Safety is published on the Human Resources books page.",
    "WEL": "No Implementing guide for Wellness is published on the Human Resources books page.",
    "VOL": "No Implementing guide for Volunteering is published on the Human Resources books page.",
    "OPI": "No Implementing guide for Oracle Payroll Interface is published on the Human Resources books page.",
    "FAR": "No Implementing guide for Financials analytics is published on the Financials 26D books page.",
    "FPS": "No separate Implementing guide for Financials for the Public Sector is published on the Financials 26D books page.",
    "CCT": "No Implementing guide for Customer Contracts is published on the books pages checked.",
    "PRI": "No Implementing guide for Pricing is published on the Supply Chain 26D books page.",
    "SHP": "No Implementing guide for Shipping is published on the Supply Chain 26D books page.",
    "BLM": "No Implementing guide for Backlog Management is published on the Supply Chain 26D books page.",
    "PSC": "No Implementing guide for Production Scheduling is published on the Supply Chain 26D books page.",
    "ESR": "No Implementing guide for E-Signatures and E-Records is published on the books pages checked.",
    "FDC": "No Implementing guide for Fiscal Document Capture is published on the Supply Chain 26D books page.",
    "CCM": "No Implementing guide for Customer Channel Management is published on the Supply Chain 26D books page.",
    "SUC": "No Implementing guide for Supplier Channel Management is published on the Supply Chain 26D books page.",
    "SCL": "No Implementing guide for Supply Chain Collaboration is published on the Supply Chain 26D books page.",
    "DCL": "No Implementing guide for Demand Collaboration is published on the Supply Chain 26D books page.",
    "DNS": "No Implementing guide for Deductions and Settlement is published on the Supply Chain 26D books page.",
    "SCO": "No Implementing guide for Supply Chain Orchestration is published on the Supply Chain 26D books page.",
    "FOS": "No Implementing guide for Supply Chain Financial Orchestration is published on the Supply Chain 26D books page.",
    "CDP": "Community Development Permits is covered by the Permitting and Licensing implementing guide only as a related product. Chapter coverage is to be completed.",
    "PZN": "Planning and Zoning has a Using guide. Chapter coverage in the Permitting implementing guide is to be completed.",
}


def find_pdf(slug: str) -> Path | None:
    hits = [p for p in PDF.glob("*.pdf") if slug in p.name]
    if not hits:
        return None
    return sorted(hits, key=lambda p: len(p.name))[0]


TASK_ID = re.compile(r"^(?:SHARED|[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)-CFG-\d+$")
SHARED_ANSWER = "Shared answer:"


def setup_tasks_path() -> Path:
    return layout.COLLECTED / "configuration" / "setup_tasks.yaml"


def shared_config_path() -> Path:
    return layout.BY_APPLICATION / "OFC" / layout.SHARED / "OFC_configuration.md"


def load_setup_tasks(path: Path | None = None) -> list[dict]:
    path = path or setup_tasks_path()
    if not path.is_file():
        return []
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = []
    for raw in doc.get("items") or []:
        items.append({
            "id": str(raw["id"]),
            "section": raw.get("section") or "",
            "name": raw.get("name") or "",
            "modules": [str(module).upper() for module in raw.get("modules") or []],
        })
    return items


def _cell(value: str) -> str:
    return (value or "").replace("|", "/").replace("\n", " ").strip()


def parse_setup_answers(text: str) -> dict[str, str]:
    """Answers typed in the setup-task grid. A displayed shared answer is not a second typed answer."""
    lines = text.splitlines()
    start = next((i + 1 for i, line in enumerate(lines) if line.strip() == "## Setup tasks"), None)
    if start is None:
        return {}
    answers = {}
    for line in lines[start:]:
        if line.startswith("## "):
            break
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cols = [col.strip() for col in stripped.strip("|").split("|")]
        if not cols or not TASK_ID.match(cols[0]):
            continue
        answer = cols[-1]
        if not answer or answer == "To be completed." or answer.startswith(SHARED_ANSWER):
            continue
        answers[cols[0]] = answer
    return answers


def reconcile_answers(items: list[dict], module_answers: dict[str, dict[str, str]],
                      shared_answers: dict[str, str]) -> tuple[dict, dict, dict]:
    """One answer per shared id. A module answer is kept only while the shared answer is still empty."""
    local: dict[str, dict[str, str]] = {}
    shared: dict[str, str] = {}
    conflicts: dict[str, list[str]] = {}
    for item in items:
        item_id = item["id"]
        if len(item["modules"]) > 1:
            current = (shared_answers.get(item_id) or "").strip()
            typed = []
            for module in item["modules"]:
                text = ((module_answers.get(module) or {}).get(item_id) or "").strip()
                if text:
                    typed.append((module, text))
            if current:
                shared[item_id] = current
                for module, text in typed:
                    if text != current:
                        conflicts.setdefault(module, []).append(
                            f"{item_id} already has an answer in the shared configuration workbook. "
                            f"The answer typed in this workbook was not kept: {text[:200]}"
                        )
            else:
                unique = {text for _, text in typed}
                if len(unique) == 1:
                    shared[item_id] = typed[0][1]
                elif unique:
                    for module, text in typed:
                        conflicts.setdefault(module, []).append(
                            f"{item_id} was answered differently in more than one module workbook, "
                            f"and the shared workbook has no answer yet. The answer typed here was not kept: {text[:200]}"
                        )
        else:
            module = item["modules"][0]
            text = ((module_answers.get(module) or {}).get(item_id) or "").strip()
            if text:
                local.setdefault(module, {})[item_id] = text
    return local, shared, conflicts


def _setup_rows(module_id: str, items: list[dict], local: dict, shared: dict) -> list[str]:
    rows = [item for item in items if module_id in item["modules"]]
    lines = [
        "Type an answer in the Answer column. A row whose ID starts with SHARED-CFG is one configuration value "
        "used by every module named in Shared with. Type that answer once in the shared configuration workbook "
        "(`dist/web/output/by_application/OFC/_shared/OFC_configuration.md`). This grid shows the shared answer.",
        "",
        "| ID | Section | Setup task | Shared with | Answer |",
        "|---|---|---|---|---|",
    ]
    if not rows:
        lines.append("| | | To be completed. | | |")
        return lines
    for item in rows:
        others = ", ".join(module for module in item["modules"] if module != module_id)
        if len(item["modules"]) > 1:
            answer = shared.get(item["id"]) or ""
            shown = SHARED_ANSWER if not answer else f"{SHARED_ANSWER} {answer}"
        else:
            shown = (local.get(module_id) or {}).get(item["id"], "")
        lines.append(
            f"| {item['id']} | {_cell(item['section'])} | {_cell(item['name'])} | {_cell(others)} | {_cell(shown)} |"
        )
    if rows and all(len(item["modules"]) > 1 for item in rows):
        lines += [
            "",
            "Module-specific setup tasks are to be completed. The rows above are values shared with other modules.",
        ]
    return lines


def shared_workbook(items: list[dict], shared: dict[str, str]) -> str:
    rows = [item for item in items if len(item["modules"]) > 1]
    lines = [
        "# Shared configuration values",
        "",
        "**Status:** Draft. To be completed.",
        "",
        "These values are used by more than one module. Credit to Cash (C2C) and Invoice to Pay (I2P) share the rows "
        "below, including enterprise structure, ledger currency, and the tax decisions that are not specific to "
        "customers. Type each answer once in the Answer column. The module workbooks show that answer.",
        "",
        "## Setup tasks",
        "",
        "| ID | Section | Setup task | Used by | Answer |",
        "|---|---|---|---|---|",
    ]
    for item in rows:
        used = ", ".join(item["modules"])
        answer = shared.get(item["id"], "")
        lines.append(
            f"| {item['id']} | {_cell(item['section'])} | {_cell(item['name'])} | {_cell(used)} | {_cell(answer)} |"
        )
    if not rows:
        lines.append("| | | To be completed. | | |")
    lines.append("")
    return "\n".join(lines)


def cite(cat, proc) -> str:
    if proc.get("doc") or proc.get("page") is not None:
        return rexflow.src_ref(cat, proc.get("page"), proc.get("doc"))
    if proc.get("ref"):
        ref = (cat.get("refs") or {}).get(proc["ref"]) or {}
        return ref.get("title") or proc["ref"]
    return ""


def _values_section(module_id: str) -> list[str]:
    if module_id != "C2C":
        return ["## Values and decisions", "", "To be completed.", ""]
    return [
        "## Values and decisions",
        "",
        "The checklist suggests these columns: Section, Configuration Item, Business Decision Needed, Example Value, Owner, Priority, Notes.",
        "",
        "The rows below are the checklist's example rows. They are not adopted decisions.",
        "",
        "| Section | Configuration Item | Business Decision Needed | Example Value | Owner | Priority | Notes |",
        "|---|---|---|---|---|---|---|",
        "| Org Structure | Business Unit | Which BUs will process AR? | US Operations BU | Finance Lead | High | Separate BU for EMEA |",
        "| Currency | Transaction Currencies | Which currencies can invoices be entered in? | USD, EUR, GBP | Treasury | High | FX rates from corporate source |",
        "| Billing | Payment Terms | What standard terms are needed? | Net 30, Net 45 | AR Lead | High | Customer-specific overrides allowed |",
        "| Receipts | Receipt Methods | Which receipt methods are required? | Wire, Check, ACH | Cash Mgmt Lead | High | Lockbox for checks |",
        "| Collections | Aging Buckets | What aging buckets are needed? | Current, 1-30, 31-60, 61-90, 90+ | Collections Lead | Medium | Used for dunning |",
        "",
        "Decisions for the other setup items are typed in the Answer column of the setup-task grid.",
        "",
    ]


def configuration(cat, module_id: str, items: list[dict] | None = None, local: dict | None = None,
                  shared: dict | None = None, conflicts: dict | None = None) -> str:
    guide = cat["guide"]
    items = load_setup_tasks() if items is None else items
    local = local or {}
    shared = shared or {}
    conflicts = conflicts or {}
    lines = [f"# {module_id} configuration workbook", ""]
    if module_id == "C2C":
        lines += [
            "**Status:** Draft. The setup list is taken from the Accounts Receivable checklist. Business decisions are to be completed.",
            "",
            "The checklist says it is a practical list of configuration values to capture from the business. "
            "It does not assign a value to each item. The five rows in **Values and decisions** are the checklist's own examples.",
            "",
            "**Checklist:** `data/uploaded/inbox/business input checklist for Accounts Receivable.docx`",
            "**Title:** Recommended business input checklist for Accounts Receivable",
            "",
        ]
    else:
        lines += [
            "**Status:** Draft. To be completed.",
            "",
            "This workbook lists the implementation source on disk and the reference rows already in the catalog. "
            "Setup tasks are a grid with an Answer column. A value used by more than one module, such as business units "
            "or the ledger currency, is answered once in the shared configuration workbook.",
            "",
        ]
    lines += [
        "## Module",
        "",
        f"- Application: {layout.application_of(module_id)}",
        f"- Pillar: {layout.pillar_of(module_id)}",
        f"- Module: {module_id} {guide.get('name', '')}",
        f"- Catalog guide: {guide.get('title', '')}",
        "",
        "## Implementation source",
        "",
    ]
    if module_id == "EVD":
        lines.append("REX has no vendor configuration guide. To be completed.")
    elif module_id == "ATN-EAM":
        lines += [
            "Attune EAM publishes Help topics, not an Implementing PDF. The downloaded Help and integration books "
            "include administration and interface setup. Reference Data publications were not available for download. "
            "To be completed from those topics.",
        ]
    elif module_id == "POS-PLS":
        lines += [
            "Computronix publishes no Implementing guide. The copies on disk are the company portal page and the vendor "
            "product pages under `data/collected/source/posse_web/`. Setup tasks are to be completed when a licensed "
            "POSSE guide or the organization's process list is filed.",
        ]
    elif module_id.startswith("D365-"):
        lines += [
            "Microsoft Learn publishes the table of contents used for the skeleton. Copies are under "
            "`data/collected/source/d365_web/`. Article bodies were not modelled. Setup tasks are to be completed "
            "when the licensed apps and release are confirmed.",
        ]
    else:
        found = []
        for slug, title in GUIDES.get(module_id, []):
            path = find_pdf(slug)
            if path and path.name not in {n for _, n in found}:
                found.append((title, path.name))
        if found:
            for title, name in found:
                lines.append(f"- {title}: `data/collected/source/oracle_pdf/{name}`")
            if module_id == "C2C":
                lines.append(
                    "- Accounts Receivable business input checklist: "
                    "`data/uploaded/inbox/business input checklist for Accounts Receivable.docx`"
                )
                lines.append("")
                lines.append(
                    "The setup task list inside the Implementing guide is still to be completed. "
                    "The tasks below are the checklist."
                )
            else:
                lines.append("")
                lines.append("The setup task list inside this guide is to be completed.")
        else:
            note = NOT_PUBLISHED.get(module_id, "No Implementing guide for this module is on disk.")
            lines.append(note)
            lines.append("")
            lines.append("To be completed.")
    lines += ["", "## Reference and setup rows already in the catalog", ""]
    rows = []
    for _area, proc in rexflow.iter_processes(cat):
        if proc.get("node_type") != "reference":
            continue
        if proc.get("name") == "Overview":
            continue
        rows.append(proc)
    if not rows:
        lines.append("No reference or setup rows are in the catalog. To be completed.")
    else:
        lines.append("| ID | Name | Source |")
        lines.append("|---|---|---|")
        for proc in rows:
            lines.append(f"| {proc['id']} | {proc.get('name', '').replace('|', '/')} | {cite(cat, proc).replace('|', '/')} |")
    lines += ["", "## Setup tasks", ""]
    lines += _setup_rows(module_id, items, local, shared)
    notes = conflicts.get(module_id) or []
    if notes:
        lines += ["", "Answers not kept:"]
        lines += [f"- {note}" for note in notes]
    lines.append("")
    lines += _values_section(module_id)
    return "\n".join(lines)


def sop(cat, module_id: str) -> str:
    guide = cat["guide"]
    roles = cat.get("roles") or {}
    by_role: dict[str, list] = {}
    for _area, proc in rexflow.iter_processes(cat):
        if proc.get("node_type") == "questions":
            continue
        if proc["id"].endswith("-00") and proc.get("name") == "Overview":
            continue
        keys = []
        primary = proc.get("primary_role") or ""
        if roles.get(primary, {}).get("kind") == "role":
            keys.append(primary)
        for step in proc.get("steps") or []:
            lane = step.get("lane") or ""
            if roles.get(lane, {}).get("kind") == "role" and lane not in keys:
                keys.append(lane)
        for key in keys:
            by_role.setdefault(key, []).append(proc)
    lines = [
        f"# {module_id} standard operating procedures",
        "",
        "**Status:** Draft. To be refined with the business.",
        "",
        "Each section is one job role that acts in this module. The steps are the level 4 steps already in that role's lane. "
        "Purpose, triggers and exceptions are not added here.",
        "",
        f"Module: {module_id} {guide.get('name', '')}.",
        "",
    ]
    if not by_role:
        lines += ["No job role acts in this module yet. To be completed.", ""]
        return "\n".join(lines)
    for key in sorted(by_role, key=lambda k: (roles[k].get("name") or k, k)):
        lines += [
            f"## {roles[key].get('name') or key}",
            "",
            f'<a id="role-{key.lower()}"></a>',
            "",
            "**Status:** Draft. To be refined with the business.",
            "",
        ]
        for proc in by_role[key]:
            lines.append(f"### {proc['id']} {proc.get('name', '')}")
            lines.append("")
            steps = [s for s in proc.get("steps") or [] if s.get("lane") == key]
            if proc.get("primary_role") == key and not steps and not proc.get("steps"):
                lines.append("Steps are to be completed.")
            elif not steps:
                lines.append("This role does not have a level 4 step in this process. Steps are to be completed.")
            else:
                for i, step in enumerate(steps, 1):
                    lines.append(f"{i}. {step.get('id', '')} {step.get('name', '')}")
            lines.append("")
    return "\n".join(lines)


def write_configurations(disc: dict | None = None) -> int:
    """Rewrite configuration workbooks. Answers already typed in the grids are carried forward."""
    if disc is None:
        disc = yaml.safe_load(layout.DISCOVERY.read_text(encoding="utf-8")) or {}
    items = load_setup_tasks()
    prepared = []
    module_answers: dict[str, dict[str, str]] = {}
    for entry in disc.get("catalogs") or []:
        cat = rexflow.load(layout.COLLECTED / entry["catalog"], ROLES)
        module_id = cat["guide"]["id"]
        config = layout.module_dir(module_id) / layout.module_filename(module_id, "configuration.md")
        if config.is_file():
            module_answers[module_id] = parse_setup_answers(config.read_text(encoding="utf-8"))
        prepared.append((cat, module_id, config))
    shared_path = shared_config_path()
    shared_answers = parse_setup_answers(shared_path.read_text(encoding="utf-8")) if shared_path.is_file() else {}
    local, shared, conflicts = reconcile_answers(items, module_answers, shared_answers)
    if any(len(item["modules"]) > 1 for item in items):
        shared_path.parent.mkdir(parents=True, exist_ok=True)
        shared_path.write_text(shared_workbook(items, shared), encoding="utf-8")
    written = 0
    for cat, module_id, config in prepared:
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(configuration(cat, module_id, items, local, shared, conflicts), encoding="utf-8")
        written += 1
        print(f"OK {module_id} {config.name}")
    print(f"Wrote {written} configuration workbooks.")
    return 0


def main() -> int:
    disc = yaml.safe_load(layout.DISCOVERY.read_text(encoding="utf-8")) or {}
    write_configurations(disc)
    written = 0
    for entry in disc.get("catalogs") or []:
        cat = rexflow.load(layout.COLLECTED / entry["catalog"], ROLES)
        module_id = cat["guide"]["id"]
        folder = layout.module_dir(module_id)
        folder.mkdir(parents=True, exist_ok=True)
        outline = folder / layout.module_filename(module_id, "sop.md")
        outline.write_text(sop(cat, module_id), encoding="utf-8")
        written += 1
    print(f"Wrote {written} SOP outlines.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
