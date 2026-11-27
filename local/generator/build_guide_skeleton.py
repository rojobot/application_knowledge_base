"""Build L1-L3 skeleton catalogs from the PDF outlines of Oracle guides.

L2 = guide chapter (outline depth 1), L3 = chapter section (outline depth 2). Pages are PRINTED pages,
read from the page footer of the PDF page each outline entry points at. No L4 steps are written: every
row is status: skeleton until someone reads the section and drafts the flow.

    cd generator
    python build_guide_skeleton.py --out ../../data/collected/catalog                # all five catalogs
    python build_guide_skeleton.py --only AST --out ../../data/collected/catalog

The spec below is the only thing to edit. node_type and relevance are PROPOSALS from title patterns,
for workshop validation, and say so in each catalog's version_note.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

import pypdf
import yaml

SRC = Path(__file__).resolve().parents[2] / "data" / "collected" / "source" / "oracle_pdf"
BASE = "https://docs.oracle.com/en/cloud/saas/"
CFX_FILE = "oaext_26d_configuring-and-extending-applications.pdf"
CFX_CHAPTERS = ["Sandboxes", "Page Content and Layout", "User Interface Text", "Flexfields",
                "Configure Navigation", "Help Content", "Oracle Fusion Cloud Applications Identity Domain"]
SCM = "supply-chain-and-manufacturing/"
FAIMS = ("faims_26d_implementing-mfg-scm-materials.pdf",
         "Implementing Manufacturing and Supply Chain Materials Management",
         SCM + "26d/faims/implementing-manufacturing-and-supply-chain-materials-management.pdf")

# source: key (None = the catalog's main guide), file, url, release, title; chapters: {outline title: L2 code}
SPECS = {
    "AST": dict(
        name="Fixed Assets", product="Oracle Fusion Cloud Financials", role="FIXED_ASSET_ADMIN",
        sources=[
            dict(key=None, file="faalm_26d_using-assets.pdf", title="Using Assets", release="26D",
                 url="financials/26d/faalm/using-assets.pdf",
                 chapters={"Asset Lifecycle Management": "LCM", "Asset Acquisitions": "ACQ",
                           "Asset Transactions": "TRX", "Retirements": "RET", "Assets Reports": "RPT"}),
            dict(key="impl_assets", file="faias_26d_implementing-assets.pdf", title="Implementing Assets",
                 release="26D", url="financials/26d/faias/implementing-assets.pdf",
                 chapters={"Overview of Assets Implementation": "IOV", "Assets Flexfields": "FLX",
                           "Asset Books": "BOK", "Depreciation Methods": "DEP", "Asset Categories": "CAT",
                           "Optional Setup Steps": "OPT"}),
        ]),
    "PRO": dict(
        name="Procurement", product="Oracle Fusion Cloud Procurement", role="PROC_APP_ADMIN",
        sources=[
            dict(key=None, file="oaprc_26d_using-procurement.pdf", title="Using Procurement", release="26D",
                 url="procurement/26d/oaprc/using-procurement.pdf",
                 chapters={"Introduction": "INT", "Supplier Information": "SUI", "Supplier Registrations": "REG",
                           "Supplier Profiles": "SUP", "Access Supplier Collaboration": "COL",
                           "Supplier Qualifications": "QUA", "Requisitions": "REQ", "Purchase Orders": "PO",
                           "Supplier Agreements": "AGR", "Transaction Console": "TXC",
                           "External Purchase Prices": "EPP", "Item Replacement": "IRP", "Global Search": "GSR",
                           "Supplier Negotiations": "SRC", "Spend Classification": "SPC",
                           "Troubleshoot Errors": "TRB"}),
            dict(key="contracts", file="fasca_using-procurement-contracts.pdf", title="Using Procurement Contracts",
                 release="unversioned", url="sales/fasca/using-procurement-contracts.pdf",
                 chapters={"Create Procurement Contracts": "CCR", "Author Contract Terms": "CTM",
                           "Approve and Accept Procurement Contracts": "CAP",
                           "Maintain Contracts and the Terms Library": "CMN",
                           "Set up Contract Terms and Clause Library Configurations": "CST",
                           "Manage Contract Fulfillment": "CFU"}),
        ]),
    "RCG": dict(
        name="Receiving", product="Oracle Fusion Cloud SCM", role="PROC_APP_ADMIN",
        sources=[
            dict(key=None, file="famli_26d_using-receiving.pdf", title="Using Receiving", release="26D",
                 url=SCM + "26d/famli/using-receiving.pdf",
                 chapters={"Overview": "OVR", "Manage Inbound Shipments": "INB",
                           "Receive Expected Shipment Lines": "EXP", "Inspect Receipts": "INS",
                           "Put Away Receipts": "PUT", "Monitor and Manage Deliveries": "DLV",
                           "Create and Match Unordered Receipts": "UNO", "Receipt Exceptions": "EXC",
                           "Correct Receipts": "COR", "Return Receipts": "RET",
                           "Manage Returns Without Receipt": "RWR", "Back-to-Back Receipts": "B2B",
                           "Drop Shipments": "DRP", "Receiving Processes and Reports": "PRC",
                           "Brazil Inbound Shipments": "BRZ", "Outside Processing Services": "OSP",
                           "Communicate Receiving Messages and Updates": "MSG",
                           "External System Integrations": "INT", "Self-Service Receipts": "SSR",
                           "Responsive Self-Service Receiving Application": "RSR"}),
            dict(key="impl_scm_materials", file=FAIMS[0], title=FAIMS[1], release="26D", url=FAIMS[2],
                 chapters={"Receiving": "RCV"}),
        ]),
    "IVM": dict(
        name="Inventory Management", product="Oracle Fusion Cloud SCM", role="PROC_APP_ADMIN",
        sources=[
            dict(key=None, file="famml_26c_using-inventory-management.pdf", title="Using Inventory Management",
                 release="26C", url=SCM + "26c/famml/using-inventory-management.pdf",
                 chapters={"Overview": "OVR", "Review Inventory Balances and Availability": "BAL",
                           "Inventory Transactions": "TRX", "Lot and Serial Numbers": "LOT",
                           "Inventory Replenishment": "REP", "Item Replacement": "IRP", "Cycle Counts": "CNT",
                           "Physical Inventory Counts": "PHY", "Transfer Orders": "TRO",
                           "Consigned Inventory From Supplier": "CNS", "Back-to-Back Orders": "B2B",
                           "Project-Specific Inventory": "PRJ", "External System Integrations": "INT",
                           "Mobile Inventory": "MOB"}),
            dict(key="impl_scm_materials", file=FAIMS[0], title=FAIMS[1], release="26D", url=FAIMS[2],
                 chapters={"Inventory Management": "CFG"}),
            dict(key="adv_inventory", file="famia_26d_how-do-i-set-up-oracle-advanced-inventory-management.pdf",
                 title="How do I set up Oracle Advanced Inventory Management?", release="26D",
                 url=SCM + "26d/famia/how-do-i-set-up-oracle-advanced-inventory-management.pdf",
                 chapters={"Introduction": "AIN", "Before You Start": "ABF", "Set Up and Configure": "ASC",
                           "Inventory Task Assignment and Execution": "ATK", "Single Level LPN Management": "LPN",
                           "Set Up Cross-Docking Notifications": "XDK",
                           "Assign Load Number to Group Shipments": "LDN", "Set Up Put Away Suggestions": "PAS",
                           "Set Up Material Handling Equipment": "MHE",
                           "Set Up Performance and Reward Plans": "PRP"}),
        ]),
    "MNT": dict(
        name="Maintenance", product="Oracle Fusion Cloud SCM", role="PROC_APP_ADMIN",
        sources=[
            dict(key=None, file="faumm_26d_using-maintenance.pdf", title="Using Maintenance", release="26D",
                 url=SCM + "26d/faumm/using-maintenance.pdf",
                 chapters={"Overview": "OVR", "Maintenance Organization": "ORG", "Assets": "AST",
                           "Asset Groups": "GRP", "Meters for Assets": "MTR", "Asset Supplier Warranty": "WAR",
                           "Maintenance Standard Operations": "OPS", "Maintenance Work Definitions": "DEF",
                           "Work Requests": "WRK", "Maintenance Programs": "PM",
                           "Manage Maintenance Work": "MGT", "Maintenance Supervision": "SUP",
                           "Execute Maintenance Work": "EXE", "Execute My Maintenance Work": "MYW",
                           "Reports and Analytics": "RPT"}),
            dict(key="start_mnt", file="fagmi_26d_getting-started-maintenance.pdf",
                 title="Getting Started with Your Maintenance Implementation", release="26D",
                 url=SCM + "26d/fagmi/getting-started-with-your-maintenance-implementation.pdf",
                 chapters={"Get Started With Your Implementation": "GST", "Set Up Your Maintenance Organization": "SOR",
                           "Set Up Cost Accounting for Your Maintenance Organization": "SCA",
                           "Define Maintenance Master Data": "SMD", "Define Costing Master Data": "SCM",
                           "Create Assets": "SAS", "Execute Your First Maintenance Work Order": "SWO"}),
        ]),
}

# Scope triage proposals: (area id regex, row title regex, note). First match wins; rows become relevance: review.
# These are proposals for the workshop, not decisions. Keep them here so a rebuild does not lose them.
TRIAGE = {
    "HDL": [
        (r"HDL-(LOP|LPA|LOA|X0[1-9]|X1[01])", r".", "Payroll data loading for a country other than Canada. The "
         "the business's payroll is Canadian only; confirm before treating this as in scope."),
    ],
    "AST": [
        (r"AST-(ACQ|CAT)", r"Leas", "Asset-level leases overlap the Lease Accounting module (LSA). Decide which "
         "handles the business's leases, and how leases are treated under public sector accounting standards, before "
         "treating this as in scope."),
        (r"AST-TRX", r"Revalue", "Revaluation is generally not used with the cost model for tangible capital "
         "assets under PSAB. Confirm the business never revalues assets."),
        (r"AST-DEP", r"Annuity", "Interest-based (annuity) depreciation. The working assumption is straight-line; "
         "confirm no class needs it."),
        (r"AST-BOK", r"Tax Book", "A tax book supports separate tax depreciation. Confirm whether the business needs a "
         "second book (see AST-FA-Q15)."),
        (r"AST-OPT", r"[Cc]ash-[Gg]enerating", "Cash-generating units come from impairment testing under IFRS. "
         "Confirm whether the business needs them under PSAB."),
        (r"AST-OPT", r"Price Index", "Price indexes support index-based revaluation. Confirm the business does not "
         "need them."),
        (r"AST-RET", r"Installed Base", "Depends on Installed Base and Maintenance scope. The business keeps work "
         "orders in Octave EAM; decide together with the MNT catalog."),
    ],
    "PRO": [
        (r"PRO-SPC", r"Performance and Analytics|^Configuration$|Data Sets|Knowledge Base|^Attributes$|"
         r"Training Exclusions|^Rules$|^Batches$", "Automated spend classification setup. Confirm the business wants "
         "purchases classified automatically, and against which taxonomy, before this is in scope."),
        (r"PRO-IRP", r"Prerequisites|Replacement Task|Reinstate|Mark as Completed", "Bulk replacement of an item or "
         "supplier across open documents. Confirm it is needed."),
        (r"PRO-EPP", r"Import|Update Item|Select and Import|Manage External|Mappings|Selection Criteria",
         "Imports prices from external sources. Confirm whether the business buys from outside price lists or "
         "cooperative agreements."),
        (r"PRO-CST", r"Contract Expert|Variables|Adoption of Content|Folders|Preview and Printing|Deliverables|"
         r"Index Clauses|Numbering", "Clause library setup depth depends on whether the business will author contracts "
         "in Oracle. Decide that first."),
    ],
    "FAR": [
        (r"FAR-(FER|FLA|FAP)", r".*", "Reports for EMEA, Latin America or Asia Pacific localizations. Non-Canadian; "
         "feature-level deferral."),
    ],
    "FPS": [
        (r"FPS-APS", r"GASB", "GASB 34 is a US standard. The business follows PSAB, so this is a non-Canadian "
         "feature-level deferral."),
    ],
    "TAX": [
        (r"TAX-TRN", r"^(?!Overview).*$", "Country-specific tax registration number validation. Canada has no row in "
         "Oracle's list, so GST/HST and QST number checks may need custom validation. Non-Canadian countries: "
         "feature-level deferral."),
    ],
    "RCG": [
        (r"RCG-BRZ", r".*", "Brazil-specific inbound fiscal flow. Non-Canadian; feature-level deferral."),
        (r"RCG-(DRP|B2B)", r".*", "Supplier-to-customer drop ship and back-to-back flows tie receiving to sales "
         "orders. Confirm the business has sales-order-driven purchasing at all."),
        (r"RCG-OSP", r".*", "Outside processing is a manufacturing flow (items sent to a vendor for work). Confirm "
         "the business uses it."),
    ],
    "IVM": [
        (r"IVM-(AIN|ABF|ASC|ATK|LPN|XDK|LDN|PAS|MHE|PRP)", r".*", "Advanced Inventory Management features. Oracle "
         "lists them under the Supply Chain Execution subscription; check the licence and whether the business needs "
         "task assignment, LPNs, cross-docking, loads or worker rewards before treating this as in scope."),
        (r"IVM-B2B", r".*", "Back-to-back fulfillment ties inventory to sales orders. Confirm the business has "
         "sales-order-driven stock."),
        (r"IVM-PRJ", r".*", "Project-specific inventory. Confirm whether stock is ever set aside for a capital "
         "project or grant."),
        (r"IVM-TRX", r"Discrete Manufacturing", "Manufacturing-sourced transactions. Confirm the business makes "
         "anything in-house."),
        (r"IVM-TRX", r"Country of Origin", "Country-of-origin tracking is customs-driven. Confirm whether any "
         "imported stock needs it."),
        (r"IVM-MOB", r"Outbound Shipments", "Outbound shipments to customers. Confirm whether the business ships stock "
         "outside the organization."),
    ],
    "MNT": [
        (r"MNT-AST", r"Service Logistics|B2B Service|Service Mapping|Sandbox for Service|Service mappings|"
         r"Manage Algorithms", "Service logistics and B2B service features. Not part of maintenance stores and "
         "asset links."),
        (r"MNT-(WRK|OPS|DEF|PM|MTR|WAR|GRP|SUP|MYW|SWO)", r".*", "Oracle Maintenance work management. Business decision "
         "recorded 2026-10-03: Octave EAM keeps work orders and Oracle serves maintenance stores, asset links and "
         "depreciation. Review whether any of this moves to Oracle."),
        (r"MNT-(MGT|EXE)", r"^(?!.*(Material|Reservation|Procured)).*$", "Oracle Maintenance work management. Business "
         "decision recorded 2026-10-03: Octave EAM keeps work orders. Material issue, pick and reservation rows stay "
         "in scope for maintenance stores."),
        (r"MNT-ORG", r"Work Areas|Resources|Work Centers", "Work areas, resources and work centers support Oracle "
         "work orders. Review together with the work-management decision."),
        (r"MNT-SMD", r"Work Areas|Work Definitions", "Supports Oracle work orders. Review together with the "
         "work-management decision."),
    ],
}

SKIP_CHAPTERS = {"Get Help"}
REFERENCE_RE = re.compile(r"\bFAQs?\b|^Overview\b|^Introduction$|^Guidelines? for|^Considerations? for|"
                          r"^How .* (Is|Are) |^Example of|^About |^Purpose and Scope|^How to Use|^Find Guides|"
                          r"^Troubleshoot|^What's|^Why ", re.I)
REPORT_RE = re.compile(r"\bReports?\b|Subject Areas|Analytics", re.I)
NON_CA_RE = re.compile(r"United States|U\.S\.|\bFederal\b|\bUS\b|\bBrazil\b|Mexico|Argentina|\bChile\b|Colombia|\bPeru\b")
NON_CA_RE = re.compile(NON_CA_RE.pattern + r"|\bCOBRA\b|401\(k\)|\bFMLA\b|\bHIPAA\b|\bERISA\b|\bEEO\b|\bOFCCP\b|"
                       r"\bW-2\b|\bI-9\b|Social Security|Medicare|Affordable Care|\bUK\b|United Kingdom")
AI_RE = re.compile(r"\bAI\b|Artificial Intelligence|Intelligent Advisor|\bAgentic\b|AI Agent", re.I)
PRIVACY_RE = re.compile(r"LinkedIn")
STOP_WORDS = {"and", "the", "for", "of", "to", "a", "an", "in", "with", "your", "you", "how", "do", "i", "or", "on",
              "using", "use", "set", "up", "oracle", "fusion", "cloud"}


def auto_code(title, taken):
    """Three-letter area code from a chapter title, unique within `taken`."""
    words = ([w for w in re.findall(r"[A-Za-z]+", title) if w.lower() not in STOP_WORDS]
             or re.findall(r"[A-Za-z]+", title) or ["X"])
    cands = []
    if len(words) >= 3:
        cands.append("".join(w[0] for w in words[:3]))
    if len(words) >= 2:
        cands += [words[0][:2] + words[1][0], words[0][0] + words[1][:2]]
    cands += [words[0][:3], (words[0] + "XXX")[:3]]
    for c in cands:
        c = c.upper()
        if len(c) == 3 and c not in taken:
            return c
    for i in range(1, 100):
        c = f"X{i:02d}"
        if c not in taken:
            return c


def src(code, title, fam, key=None, rel=None, chapters=None):
    """Source spec resolved from the downloaded PDFs; chapters=None means every chapter except SKIP_CHAPTERS."""
    pat = f"{code}_{rel}_*.pdf" if rel else f"{code}_*.pdf"
    hits = sorted(SRC.glob(pat))
    if not hits:
        sys.exit(f"no downloaded PDF for {code} {rel or ''}")
    f = hits[-1].name
    m = re.match(rf"{code}_(\d\d[a-d])_(.+)\.pdf$", f)
    release, slug = (m.group(1).upper(), m.group(2)) if m else ("unversioned", f[len(code) + 1:-4])
    path = f"{fam}/" + (f"{m.group(1)}/" if m else "") + f"{code}/{slug}.pdf"
    return dict(key=key, file=f, title=title, release=release, url=path, chapters=chapters)


FIN, SCMF, HRF, TAL, PSF = ("financials", "supply-chain-and-manufacturing", "human-resources",
                            "talent-management", "public-sector-compliance-regulation-common")
PJM, RMF, COM = "project-management", "risk-management-and-compliance", "applications-common"
SKIP_CHAPTERS |= {"Preface", "What's New", "Get Help"}
NON_CA_NOTE = ("Localization for a non-Canadian region. Feature-level fit-gap decision for the workshop: record the "
               "target jurisdiction and the reason.")


def _spec(name, product, role, *sources, review_all=None):
    return dict(name=name, product=product, role=role, sources=list(sources), review_all=review_all)


# Pilot-wave catalogs built automatically from the guide outlines (every chapter, generated area codes).
AUTO_SPECS = {
    "TAX": _spec("Tax", "Oracle Fusion Cloud Financials", "TAX_ADMIN",
                 src("fautx", "Using Tax", FIN, rel="26d"),
                 src("faitx", "Implementing Tax", FIN, key="impl_tax", rel="26c")),
    "EXP": _spec("Expenses", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("fawde", "Using Expenses", FIN, rel="26d")),
    "RVM": _spec("Revenue Management", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("fafrm", "Using Revenue Management", FIN, rel="26d")),
    "LSA": _spec("Lease Accounting", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("faula", "Using Lease Accounting", FIN, rel="26d")),
    "JVM": _spec("Joint Venture Management", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("fajvu", "Using Joint Venture Management", FIN, rel="26d")),
    "AHB": _spec("Accounting Hub", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("faiac", "Implementing Accounting Hub", FIN, rel="26d")),
    "FPS": _spec("Financials for the Public Sector", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("faups", "Using Financials for the Public Sector", FIN, rel="26d")),
    "FAM": _spec("Financials for the Americas", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("faufa", "Using Financials for the Americas", FIN, rel="26d"),
                 review_all="Localization for Latin America (Mexico, Brazil and others); the guide has no Canadian "
                            "content. Feature-level fit-gap decision for the workshop: record the target jurisdiction "
                            "and the reason."),
    "FEM": _spec("Financials for EMEA", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("faugf", "Using Financials for EMEA", FIN, rel="26d"), review_all=NON_CA_NOTE),
    "FAP": _spec("Financials for Asia Pacific", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("fauap", "Using Financials for Asia/Pacific", FIN, rel="26d"), review_all=NON_CA_NOTE),
    "OMG": _spec("Order Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauom", "Using Order Management", SCMF, rel="26d")),
    "SHP": _spec("Shipping", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("famlo", "Using Shipping", SCMF, rel="26d")),
    "SLG": _spec("Service Logistics", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fasul", "Using Service Logistics", "service-logistics", rel="26d")),
    "SPL": _spec("Supply Planning", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fausp", "Using Supply Planning", SCMF, rel="26c")),
    "DMG": _spec("Demand Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fasdm", "Using Demand Management", SCMF, rel="26d")),
    "SOP": _spec("Sales and Operations Planning", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fasop", "Using Sales and Operations Planning", SCMF, rel="26d")),
    "OPR": _spec("Order Promising", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fascp", "Using Order Promising", SCMF, rel="26d")),
    "BLM": _spec("Backlog Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faubm", "Using Backlog Management", SCMF, rel="26d")),
    "MFG": _spec("Manufacturing", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faumf", "Using Manufacturing", SCMF, rel="26d")),
    "PSC": _spec("Production Scheduling", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fapsu", "Using Production Scheduling", SCMF, rel="26c")),
    "QMG": _spec("Quality Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauqm", "Using Quality Management", SCMF, rel="26d")),
    "PDV": _spec("Product Development", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faupd", "Using Product Development", SCMF, rel="26d"),
                 src("faipr", "Implementing Product Management", SCMF, key="impl_product_mgmt", rel="26d")),
    "INN": _spec("Innovation Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauim", "Using Innovation Management", SCMF, rel="26d")),
    "PRM": _spec("Product Recall Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fampr", "Using Product Recall Management", SCMF, rel="26d")),
    "SCL": _spec("Supply Chain Collaboration", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faucc", "Using Supply Chain Collaboration", SCMF, rel="26d")),
    "DCL": _spec("Demand Collaboration", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faudc", "Using Demand Collaboration", SCMF, rel="26d")),
    "CCM": _spec("Customer Channel Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faccm", "Using Customer Channel Management", SCMF, rel="26d")),
    "SUC": _spec("Supplier Channel Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("facru", "Using Supplier Channel Management", SCMF, rel="26d")),
    "FDC": _spec("Fiscal Document Capture", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fafdc", "Using Fiscal Document Capture", SCMF, rel="26d")),
    "ESR": _spec("E-Signatures and E-Records", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauee", "Using E-Signatures and E-Records", SCMF, rel="26c")),
    "PSR": _spec("Public Sector Compliance and Regulation", "Oracle Public Sector Compliance and Regulation Common",
                 "IT_APP_ADMIN",
                 src("permi", "Implementing Permitting and Licensing", PSF, rel="26d"),
                 src("psagi", "Implementing Your Agency", PSF, key="agency", rel="26d"),
                 src("pscii", "Implementing Your Cloud Integrations", PSF, key="integrations", rel="26d"),
                 src("pscue", "Configuring User Experience", PSF, key="user_experience", rel="26d"),
                 src("psblu", "Using Business Licenses", PSF, key="business_licenses", rel="26d"),
                 src("psceu", "Using Community Development Code Enforcement", PSF, key="code_enforcement", rel="26d"),
                 src("psfbd", "File-Based Data Import for Public Sector Licensing and Permitting", PSF,
                     key="data_import", rel="22b")),
    "BEN": _spec("Benefits", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faibf", "Implementing Benefits", HRF),
                 src("facmb", "Using Benefits", HRF, key="using_benefits")),
    "CMP": _spec("Compensation", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faiwc", "Implementing Compensation", HRF),
                 src("facmc", "Using Compensation", HRF, key="using_compensation")),
    "REC": _spec("Recruiting", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("faimh", "Implementing Recruiting", TAL),
                 src("faush", "Using Recruiting", TAL, key="using_recruiting")),
    "TPR": _spec("Enhanced Talent Profiles", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("fauep", "Using Enhanced Talent Profiles", TAL)),
    "PRF": _spec("Performance Management", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("faipm", "Implementing Performance Management", TAL),
                 src("faupm", "Using Performance Management", TAL, key="using_performance")),
    "ABS": _spec("Absence Management", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faiam", "Implementing Absence Management", HRF),
                 src("fauam", "Using Absence Management", HRF, key="using_absence"),
                 src("faaac", "Administering Absences for Canada", HRF, key="absences_canada")),
    "TLB": _spec("Time and Labor", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faitl", "Implementing Time and Labor", HRF),
                 src("fautl", "Using Time and Labor", HRF, key="using_time_labor")),
    "GOL": _spec("Goal Management", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("faigm", "Implementing Goal Management", TAL),
                 src("faugm", "Using Goal Management", TAL, key="using_goals"),
                 src("faigc", "How to Implement Redwood Goals Center", TAL, key="redwood_goals")),
    "CAR": _spec("Career Development", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("fatcd", "Implementing Career Development", TAL),
                 src("faucd", "Using Career Development", TAL, key="using_career")),
    "FUS": _spec("U.S. Federal Financials", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("fausf", "Implementing U.S. Federal Financials", FIN, rel="26d"),
                 review_all="U.S. federal government functionality (FBWT, GTAS, Prompt Payment, SAM). Non-Canadian; "
                            "feature-level fit-gap decision for the workshop: record the target jurisdiction and the "
                            "reason."),
    "FAR": _spec("Analytics and Reports for Financials", "Oracle Fusion Cloud Financials", "FIN_APP_ADMIN",
                 src("ocuar", "Using Analytics and Reports for Financials", FIN, rel="26d"),
                 src("occar", "Creating and Administering Analytics and Reports for Financials", FIN,
                     key="admin_analytics", rel="26d")),
    "TSR": _spec("Talent Review and Succession Management", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("fatrs", "Implementing Talent Review and Succession Management", TAL),
                 src("fautr", "Using Talent Review and Succession Management", TAL, key="using_talent_review")),
    # Gap-close wave (2026-10-06): Oracle guides listed in the 26D / unversioned libraries with no catalog yet.
    # See Module_Scope_by_Pillar.md. Using Procurement Contracts is not here: it is already a PRO source.
    "PJC": _spec("Project Costing", "Oracle Fusion Cloud Project Management", "FIN_APP_ADMIN",
                 src("oapjc", "Using Project Costing", PJM, rel="26d"),
                 src("oapfm", "Implementing Project Financial Management and Grants Management", PJM,
                     key="impl_pfm", rel="26d")),
    "PJB": _spec("Project Revenue and Billing", "Oracle Fusion Cloud Project Management", "FIN_APP_ADMIN",
                 src("oapjb", "Using Project Revenue and Billing", PJM, rel="26d")),
    "CCT": _spec("Customer Contracts", "Oracle Fusion Cloud Project Management", "FIN_APP_ADMIN",
                 src("fascc", "Using Customer Contracts", "sales")),
    "PEM": _spec("Project Execution Management", "Oracle Fusion Cloud Project Management", "PROJ_MANAGER",
                 src("oapem", "Using Project Execution Management", PJM, rel="26d"),
                 src("oapex", "Implementing Project Execution Management", PJM, key="impl_pem", rel="26d")),
    "PPR": _spec("Project Performance Reporting", "Oracle Fusion Cloud Project Management", "PROJ_MANAGER",
                 src("oapjs", "Using Project Performance Reporting", PJM, rel="26d")),
    "PLC": _spec("Planning Central", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faupc", "Using Planning Central", SCMF, rel="26c")),
    "DNS": _spec("Deductions and Settlement", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauds", "Using Deductions and Settlement", SCMF, rel="26d")),
    "SCO": _spec("Supply Chain Orchestration", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauco", "Using Supply Chain Orchestration", SCMF, rel="26d")),
    "FOS": _spec("Supply Chain Financial Orchestration", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("fauso", "Using Supply Chain Financial Orchestration", SCMF, rel="26d")),
    "CRV": _spec("Channel Revenue Management", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("facri", "Implementing Channel Revenue Management", SCMF, rel="26d")),
    "PRI": _spec("Pricing", "Oracle Fusion Cloud SCM", "PROC_APP_ADMIN",
                 src("faupr", "Administering Pricing", SCMF, rel="26d")),
    "LRN": _spec("Learning", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("faiml", "Implementing Learning", TAL),
                 src("fatul", "Using Learning", TAL, key="using_learning")),
    "DSK": _spec("Dynamic Skills", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 src("faidy", "Implementing Dynamic Skills", TAL),
                 src("faudy", "Using Dynamic Skills", TAL, key="using_dynamic_skills")),
    "HDK": _spec("Help Desk", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("farhd", "Implementing Help Desk", "fusion-service"),
                 src("faurd", "Using Help Desk", "fusion-service", key="using_help_desk")),
    "WHS": _spec("Workforce Health and Safety", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("fawhs", "Using Workforce Health and Safety", HRF)),
    "WEL": _spec("Wellness", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("fauwe", "Using Wellness", HRF)),
    "VOL": _spec("Volunteering", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("fauuv", "Using Volunteering", HRF)),
    "WFS": _spec("Workforce Scheduling", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faiws", "Implementing and Administering Workforce Scheduling", HRF)),
    "OPI": _spec("Payroll Interface", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("oapnt", "Administering Oracle Payroll Interface", HRF)),
    "RMC": _spec("Risk Management and Compliance", "Oracle Fusion Cloud Risk Management and Compliance",
                 "SECURITY_ADMIN",
                 src("farrm", "Implementing Risk Management", RMF, rel="26c"),
                 src("faacm", "Using Advanced Controls", RMF, key="advanced_controls", rel="26c"),
                 src("fauac", "Using Access Certifications", RMF, key="access_certifications", rel="26c")),
    "CDP": _spec("Community Development Permits", "Oracle Public Sector Compliance and Regulation Common",
                 "IT_APP_ADMIN", src("permu", "Using Community Development Permits", PSF, rel="26d")),
    "PZN": _spec("Community Development Planning and Zoning", "Oracle Public Sector Compliance and Regulation Common",
                 "IT_APP_ADMIN", src("pspzu", "Using Community Development Planning and Zoning", PSF, rel="26d")),
    "PFF": _spec("Public Sector Financials Framework", "Oracle Public Sector Compliance and Regulation Common",
                 "IT_APP_ADMIN", src("psffi", "Implementing Your Financials Framework", PSF, rel="26d")),
    # Added to scope by the business 2026-10-06: identity and security controls, HCM approvals, HCM data loaders.
    "ISC": _spec("Identity and Security Controls", "Oracle Fusion Cloud Applications", "SECURITY_ADMIN",
                 src("facsa", "Securing Applications", COM, rel="26d"),
                 src("faser", "Securing ERP", COM, key="securing_erp", rel="26d"),
                 src("ochus", "Securing HCM", HRF, key="securing_hcm"),
                 src("fassc", "Securing SCM", SCMF, key="securing_scm", rel="26d"),
                 src("pssci", "Implementing Security (Public Sector Compliance and Regulation)", PSF,
                     key="securing_pscr", rel="26d"),
                 src("oaext", "Configuring and Extending Applications", COM, key="identity_domain", rel="26d",
                     chapters={"Oracle Fusion Cloud Applications Identity Domain": "IDD"})),
    "HAP": _spec("HCM Approvals", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 src("faucf", "Using Common Features for HCM", HRF,
                     chapters={"Workflow Notifications and Approvals": "WNA"}),
                 src("facia", "Implementing Applications", COM, key="impl_apps_workflow", rel="26d",
                     chapters={"Workflow Approvals and Notifications": "WFA"})),
    "HDL": _spec("HCM Data Loader and Spreadsheet Loaders", "Oracle Fusion Cloud Human Resources", "DATA_ADMIN",
                 src("fahdl", "HCM Data Loader", HRF),
                 src("fahbo", "HCM Data Loading Business Objects", HRF, key="business_objects")),
}
def _upl(file, title, release, url):
    """Source spec for a guide the business uploaded (data/uploaded/inbox, onboarded 2026-10-20). Each file was checked
    byte for byte against the PDF at its docs.oracle.com URL."""
    return dict(key=None, file=file, title=title, release=release, url=url, chapters=None)


# Guides uploaded by the business on 2026-10-20. Support and platform guides rather than business processes: rows are
# proposals for the scope workshop, not decisions.
UPLOADED_SPECS = {
    "FFM": _spec("Fast Formulas", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 _upl("oapff_administering-fast-formulas.pdf", "Administering Fast Formulas", "unversioned",
                      HRF + "/oapff/administering-fast-formulas.pdf")),
    "HEX": _spec("HCM Extracts", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 _upl("fahex_hcm-extracts.pdf", "HCM Extracts", "unversioned", HRF + "/fahex/hcm-extracts.pdf")),
    "HIN": _spec("HCM Integrations", "Oracle Fusion Cloud Human Resources", "HR_APP_ADMIN",
                 _upl("faihm_hcm-integrations.pdf", "HCM Integrations", "unversioned",
                      HRF + "/faihm/hcm-integrations.pdf")),
    "TMB": _spec("Talent Management Base", "Oracle Fusion Cloud Talent Management", "HR_APP_ADMIN",
                 _upl("faitm_implementing-talent-management-base.pdf", "Implementing Talent Management Base",
                      "unversioned", TAL + "/faitm/implementing-talent-management-base.pdf")),
    "ARP": _spec("Analytics and Reports", "Oracle Fusion Cloud Applications", "APP_IMPL",
                 _upl("faacc_26d_creating-and-administering-analytics-and-reports.pdf",
                      "Creating and Administering Analytics and Reports", "26D",
                      COM + "/26d/faacc/creating-and-administering-analytics-and-reports.pdf")),
    "SPB": _spec("Scheduled Process Best Practices", "Oracle Fusion Cloud Applications", "APP_IMPL",
                 _upl("fabps_26c_best-practices-for-scheduled-processes.pdf", "Best Practices for Scheduled Processes",
                      "26C", COM + "/26c/fabps/best-practices-for-scheduled-processes.pdf")),
    "VBS": _spec("Redwood Extensibility with Visual Builder Studio", "Oracle Fusion Cloud HCM and SCM", "APP_IMPL",
                 _upl("fauvb_extending-redwood-applications-for-hcm-and-scm-using-visual-builder-studio.pdf",
                      "Extending Redwood Applications for HCM and SCM Using Visual Builder Studio", "unversioned",
                      HRF + "/fauvb/extending-redwood-applications-for-hcm-and-scm-using-visual-builder-studio.pdf")),
    # Uploaded 2026-10-29. Oracle Fusion Cloud EPM guide; the docs.oracle.com URL is not verified, so none is recorded.
    "SWP": _spec("Strategic Workforce Planning", "Oracle Fusion Cloud EPM", "HR_APP_ADMIN",
                 _upl("swpad_administering-and-working-with-strategic-workforce-planning.pdf",
                      "Administering and Working with Strategic Workforce Planning", "unversioned", "")),
}
AUTO_SPECS.update(UPLOADED_SPECS)
SPECS.update(AUTO_SPECS)

# Modules that are unlikely to apply to the organization as a whole. Every row becomes `review`; the module's first
# question ("does the business do this at all?") decides at the scope workshop. These are proposals, not decisions.
_COMMERCIAL = ("Commercial or manufacturing functionality. Business use is unconfirmed; the first question in this "
               "module decides whether any of it is in scope.")
REVIEW_ALL = {
    "MFG": "Manufacturing. The business is not known to make products in-house; the first question in this module "
           "decides whether any of it is in scope.",
    "PSC": "Production scheduling depends on manufacturing. The first question in this module decides scope.",
    "QMG": "Quality management in Oracle is built around manufacturing and receiving inspection. Confirm the business's "
           "need with the first question before treating it as in scope.",
    "PDV": "Product lifecycle (bills of material, change orders). Business use is unconfirmed; the first question in "
           "this module decides scope.",
    "INN": "Innovation management (ideas to concepts). Business use is unconfirmed; the first question decides scope.",
    "SCL": _COMMERCIAL, "DCL": _COMMERCIAL,
    "CCM": "Customer rebate, co-op and promotion programs are commercial channel features. Business use is unconfirmed.",
    "SUC": "Supplier rebate and ship-and-debit programs are commercial channel features. Business use is unconfirmed.",
    "SPL": "Supply planning for stocked items. The business's stock model is small and Octave EAM holds much of it; "
           "confirm with the first question.",
    "DMG": "Demand forecasting. Confirm the business forecasts demand for stock at all, using the first question.",
    "SOP": "Sales and operations planning is a commercial planning cycle. Confirm with the first question.",
    "OPR": "Order promising supports sales-order fulfillment. Confirm with the first question.",
    "BLM": "Backlog management supports sales-order fulfillment. Confirm with the first question.",
    "FDC": "Fiscal document capture serves jurisdictions with mandatory electronic fiscal documents. Confirm with "
           "the first question that the business has no such obligation.",
    "JVM": "Joint venture management is built for shared-cost ventures (for example oil and gas). Confirm with the "
           "first question whether the business has any.",
    "PLC": "Planning Central is demand and supply planning for stocked items. The business's stock model is small and "
           "Octave EAM holds much of it; confirm with the first question.",
    "DNS": "Customer deductions and settlement against trade promotions are commercial channel features. Business use "
           "is unconfirmed.",
    "CRV": "Channel revenue setup supports the commercial channel modules (CCM, SUC, DNS). Business use is unconfirmed.",
}
for _k, _v in REVIEW_ALL.items():
    SPECS[_k]["review_all"] = _v


def outline(reader):
    out = []

    def walk(items, depth):
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1)
            else:
                out.append((depth, it.title.strip(), reader.get_destination_page_number(it) + 1))
    walk(reader.outline, 0)
    return out


class Guide:
    def __init__(self, path):
        self.reader = pypdf.PdfReader(str(path))
        self.items = outline(self.reader)
        self._printed = {}
        head = "".join((self.reader.pages[i].extract_text() or "") for i in range(min(4, len(self.reader.pages))))
        m = re.search(r"\b(G\d{5}-\d{2})\b", head)
        self.part_no = m.group(1) if m else "not-recorded"

    def printed(self, pdf_page):
        """Printed page number from the footer of a PDF page; None when the footer has no number."""
        if pdf_page not in self._printed:
            text = self.reader.pages[pdf_page - 1].extract_text() or ""
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            val = next((int(ln) for ln in reversed(lines[-3:]) if ln.isdigit()), None)
            if val is None:
                # no footer number on this page: use the offset from the nearest numbered neighbour
                for d in (1, -1, 2, -2, 3, -3, 4, -4, 5, -5):
                    q = pdf_page + d
                    if 1 <= q <= len(self.reader.pages):
                        t2 = [ln.strip() for ln in (self.reader.pages[q - 1].extract_text() or "").splitlines() if ln.strip()]
                        v2 = next((int(ln) for ln in reversed(t2[-3:]) if ln.isdigit()), None)
                        if v2 is not None:
                            val = v2 - d if v2 - d >= 1 else None
                            break
            self._printed[pdf_page] = val
        return self._printed[pdf_page]

    def chapters(self):
        """(title, pdf_page, [(section title, pdf_page), ...]) for each depth-1 entry."""
        res = []
        for i, (d, t, p) in enumerate(self.items):
            if d != 1:
                continue
            secs = []
            for d2, t2, p2 in self.items[i + 1:]:
                if d2 <= 1:
                    break
                if d2 == 2:
                    secs.append((t2, p2))
            res.append((t, p, secs))
        return res


def node_type(title):
    if title.strip().endswith("?"):
        return "reference"          # FAQ-style titles ("Why isn't ...?") are help text, not processes
    if REPORT_RE.search(title):
        return "report"
    if REFERENCE_RE.search(title):
        return "reference"
    return "process"


def build(guide_id, spec, out_dir):
    guides = {s["file"]: Guide(SRC / s["file"]) for s in spec["sources"]}
    cfx = Guide(SRC / CFX_FILE)
    main = spec["sources"][0]
    refs, areas, used, unnumbered = {}, [], set(), []
    # Area codes another catalog already uses under this prefix (PRJ uses PEM-*, PJC-*, PJB-* areas, for example).
    # Generated codes avoid them so no process ID exists in two catalogs.
    reserved = set()
    for other in (SRC.parent.parent / "catalog").glob("*.yaml"):
        if other.stem != guide_id.lower():
            reserved |= set(re.findall(rf"\bid: {guide_id}-([A-Z0-9]+)\n", other.read_text(encoding="utf-8")))
    for s in spec["sources"]:
        g = guides[s["file"]]
        key = s["key"]
        if key:
            refs[key] = dict(title=s["title"], guide=s["title"], release=s["release"], part_no=g.part_no,
                             file=s["file"], url=BASE + s["url"])
        if s["chapters"] is None:
            # automatic mode: every chapter except the skipped ones, with generated area codes
            codes = {}
            taken = {a.split("-", 1)[1] for a in used} | reserved
            for t, _, _ in g.chapters():
                if t not in SKIP_CHAPTERS:
                    codes[t] = auto_code(t, taken)
                    taken.add(codes[t])
            s["chapters"] = codes
        missing = set(s["chapters"]) - {t for t, _, _ in g.chapters()}
        if missing:
            sys.exit(f"{guide_id}: chapters not found in {s['file']}: {sorted(missing)}")
        for ch_title, ch_pdf, secs in g.chapters():
            if ch_title in SKIP_CHAPTERS or ch_title not in s["chapters"]:
                continue
            aid = f"{guide_id}-{s['chapters'][ch_title]}"
            if aid in used:
                sys.exit(f"duplicate area id {aid}")
            used.add(aid)
            area = dict(id=aid, name=ch_title, chapter=len(areas) + 1, page=g.printed(ch_pdf))
            if area["page"] is None:
                unnumbered.append(aid)
            if key:
                area["doc"] = key
            procs = []
            for n, (t, pdf) in enumerate(secs or [(ch_title, ch_pdf)], 1):
                p = dict(id=f"{aid}-{n:02d}", name=t, page=g.printed(pdf), node_type=node_type(t),
                         primary_role=spec["role"], relevance="standard", status="skeleton")
                if p["page"] is None:
                    p["page"] = area["page"]
                    unnumbered.append(p["id"])
                if NON_CA_RE.search(t):
                    p["relevance"] = "review"
                    p["relevance_note"] = ("Names a non-Canadian jurisdiction. Feature-level deferral decision "
                                           "for the workshop; record the target jurisdiction and reason.")
                if p["relevance"] == "standard" and AI_RE.search(t):
                    p["relevance"] = "review"
                    p["relevance_note"] = ("AI feature. Whether the business enables it depends on the AI and assistant "
                                           "scope decision (HCM-15) and business policy.")
                if p["relevance"] == "standard" and PRIVACY_RE.search(t):
                    p["relevance"] = "review"
                    p["relevance_note"] = ("Uses a third-party profile or data source. Check against business privacy "
                                           "rules before it is in scope.")
                if p["relevance"] == "standard" and spec.get("review_all"):
                    p["relevance"], p["relevance_note"] = "review", spec["review_all"]
                if p["relevance"] == "standard":
                    for a_re, t_re, note in TRIAGE.get(guide_id, []):
                        if re.fullmatch(a_re, aid) and re.search(t_re, t):
                            p["relevance"], p["relevance_note"] = "review", note
                            break
                procs.append(p)
            area["processes"] = procs
            areas.append(area)
    # Configuring and Extending Applications: shared reference, cited from a row in the first area
    refs["cfx"] = dict(title="Configuring and Extending Applications", guide="Configuring and Extending Applications",
                       release="26D", part_no=cfx.part_no, file=CFX_FILE,
                       url=BASE + "applications-common/26d/oaext/configuring-and-extending-applications.pdf")
    pages = {t: cfx.printed(p) for t, p, _ in cfx.chapters() if t in CFX_CHAPTERS}
    first = areas[0]
    first["processes"].append(dict(
        id=f"{first['id']}-{len(first['processes']) + 1:02d}",
        name="Configure and extend the application (shared Oracle reference)",
        page=pages["Flexfields"], doc="cfx", node_type="reference", primary_role=spec["role"],
        relevance="standard", status="skeleton",
        notes=("Reference row. Configuring and Extending Applications (26D) applies to every module on the "
               "common platform: " + "; ".join(f"{t} p.{pages[t]}" for t in CFX_CHAPTERS if t in pages) +
               ". Record which extensions the business needs (flexfields, page layout, UI text, navigation, "
               "sandboxes) in this module's questionnaire.")))
    mg = guides[main["file"]]
    guide = dict(
        id=guide_id, name=spec["name"], product=spec["product"], title=main["title"],
        target_release=main["release"], source_release=main["release"], source_doc=BASE + main["url"],
        source_part_no=mg.part_no, source_file=main["file"],
        target_index=BASE + main["url"].rsplit("/", 1)[0] + "/index.html",
        version_note=(
            f"Skeleton built {datetime.date.today().isoformat()} by generator/build_guide_skeleton.py from the PDF "
            f"outlines of the main guide and the guides in refs. L2 is a guide chapter and L3 a chapter section; "
            f"pages are PRINTED pages. node_type and relevance are proposals from title patterns, for workshop "
            f"validation. No L4 steps yet. "
            + (f"Replaces the questionnaire-shaped catalog archived in archive/catalog_legacy_2026-10-05/; see "
               f"catalog/crosswalk/{guide_id.lower()}_legacy_crosswalk.yaml. "
               if (SRC.parent.parent / "catalog" / "crosswalk" / f"{guide_id.lower()}_legacy_crosswalk.yaml").exists()
               else "") +
            f"Release assumption: latest available at build time (the 27A URLs return the docs landing page, so "
            f"{main['release']}). Configuring and Extending Applications is cited as ref cfx."))
    doc = dict(guide=guide, refs=refs, areas=areas)
    head = (f"# Process catalog -- {spec['name']} ({guide_id}). Skeleton: L1 to L3 only, built from the guide outlines.\n"
            f"# Same schema as catalog/c2c.yaml; see README. Do not renumber IDs once questions point at them.\n\n")
    path = Path(out_dir) / f"{guide_id.lower()}.yaml"
    path.write_text(head + yaml.dump(doc, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    n3 = sum(len(a["processes"]) for a in areas)
    print(f"{guide_id}: {len(areas)} areas, {n3} L3 -> {path}"
          + (f"  (no printed page found for {len(unnumbered)}: {unnumbered[:5]})" if unnumbered else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../../data/collected/catalog")
    ap.add_argument("--only")
    a = ap.parse_args()
    for gid, spec in SPECS.items():
        if not a.only or a.only == gid:
            build(gid, spec, a.out)
