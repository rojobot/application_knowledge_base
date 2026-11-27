# Microsoft Fabric Reporting, MDM and Purview Control Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Microsoft Fabric as an application (skeleton catalog FAB-ANA) and a cross-application catalog XAP-RPT that models:
- every application feeding Fabric through medallion layers (Bronze, Silver, Gold)
- Fabric as the MDM hub that shares six master-data domains with the applications
- Microsoft Purview as the control layer
- platform operations
- nine example reports

**Architecture:** This is data only: YAML catalogs, roles, registration and a proposal doc, following the UKG/D365 skeleton and XAP-UKG proposal patterns. A pytest file enforces the layer rules, and `rexflow.py --check` validates both catalogs.

**Tech Stack:** YAML, Python 3 (`pyyaml`, `pytest`), `local/generator/rexflow.py`, `local/viewer/server.py --check`.

**Spec:** `docs/superpowers/specs/2026-11-07-microsoft-fabric-design.md` (approved 2026-11-07). Read it first. Its tables are the content source for Tasks 2 to 5.

## Global Constraints

- IDs are frozen once written:
  - L3: `XAP-RPT-<AREA>-NN`
  - area: `XAP-RPT-<AREA>`
  - steps: `Snn` and `Enn`
- Every XAP-RPT L3 has:
  - `status: l4-draft`
  - `relevance: review`
  - `relevance_note: "Proposal (stated by the owner 2026-11-07). Design only; not documented behaviour of any product unless a step note cites an article, guide or catalog row."`
- Every L4 step has a `ref` that is a key in `refs`. Every exclusive gateway branch has a label. Every `next` target exists.
- Layer rules:
  - Only Bronze (BRZ) receives data from applications.
  - Only master-data sharing (MDS) sends data to applications, and only certified golden master records.
  - Only Silver reads Bronze.
  - Reports use only certified Gold models.
  - Purview (GOV) governs and never moves data.
- MDM authoring systems:
  - Oracle: GL account, cost centre, employee
  - Octave EAM: asset
  - Dynamics 365: customer
  - Fabric: location
- Write subscribers, the outbound mechanism and the Location MDM inputs as "TBD".
- Lanes and `primary_role` must exist in `data/collected/roles/oracle_roles.yaml`.
- Edit existing files with the Edit tool so line endings are preserved.
- Commit after each task. End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## File map

| File | Action | Responsibility |
|---|---|---|
| `data/collected/roles/oracle_roles.yaml` | Modify | 8 new lanes |
| `data/collected/roles/lane_pools.yaml` | Modify | Lane pools for pillars `ANA` and `RPT` |
| `docs/Fabric_Scope_Proposal.md` | Create | Proposal doc |
| `local/tests/test_xap_rpt_catalog.py` | Create | Layer-rule tests |
| `data/collected/catalog/xap-rpt.yaml` | Create | 7 areas, 42 L3s |
| `data/collected/source/fabric_web/fabric_toc.json` | Create | Saved Learn table of contents (git-ignored) |
| `data/collected/catalog/fab-ana.yaml` | Create | Fabric skeleton |
| `local/viewer/pillars.yaml`, `data/collected/discovery.yaml`, `data/collected/discovery_sources.yaml`, `docs/BACKLOG.md` | Modify | Registration and backlog |

---

### Task 1: Roles and lane pools

**Files:** Modify `data/collected/roles/oracle_roles.yaml` (append after `SYS_EAM`, same indentation) and `data/collected/roles/lane_pools.yaml` (under `pillars:`).

- [ ] **Step 1: Add the roles**

```yaml
  SYS_FABRIC:
    name: Microsoft Fabric
    kind: system
    note: "Microsoft Fabric reporting platform and MDM hub (OneLake, lakehouses, pipelines, semantic models, Power BI). Proposal 2026-11-07"
  SYS_PURVIEW:
    name: Microsoft Purview
    kind: system
    note: "Control layer over Fabric: Unified Catalog, lineage, sensitivity labels, DLP, access policies, data quality, audit. Proposal 2026-11-07"
  FABRIC_ADMIN:
    name: Fabric administrator
    kind: role
    oracle_predefined: false
    note: "Owns Fabric capacity, workspaces, deployment pipelines and access. Not yet named"
  DATA_ENG:
    name: Data engineer
    kind: role
    oracle_predefined: false
    note: "Owns Bronze and Silver, feeds, mappings, data-quality rules and the master-data outbound feeds. Not yet named"
  BI_DEV:
    name: BI developer
    kind: role
    oracle_predefined: false
    note: "Owns the Gold semantic models and builds reports and dashboards. Not yet named"
  REPORT_OWNER:
    name: Report owner (business)
    kind: role
    oracle_predefined: false
    note: "Business owner of a report's content; states measures, validates figures and signs off. Named per report (open question 7)"
  DATA_STEWARD:
    name: Master data steward
    kind: role
    oracle_predefined: false
    note: "Decides matches, conflicts and rejected records for a master-data domain. One per domain, TBD (open question 8)"
  DATA_GOV:
    name: Data governance lead
    kind: role
    oracle_predefined: false
    note: "Owns Purview policies: classification, sensitivity labels, DLP, access governance, quality scorecards and audit. Not yet named"
```

- [ ] **Step 2: Add the lane pools**

```yaml
  ANA: [FABRIC_ADMIN, DATA_ENG, BI_DEV, REPORT_OWNER, DATA_GOV, SYS_FABRIC, SYS_PURVIEW]
  RPT: [FABRIC_ADMIN, DATA_ENG, BI_DEV, REPORT_OWNER, DATA_STEWARD, DATA_GOV, SYS_FABRIC, SYS_PURVIEW, SYS_IT, SYS_GL, SYS_EAM, SYS_UKG, SYS_D365, SYS_POSSE]
```

- [ ] **Step 3: Verify**

Run: `python -c "import yaml;r=str(yaml.safe_load(open('data/collected/roles/oracle_roles.yaml',encoding='utf8')));print([k for k in ['SYS_FABRIC','SYS_PURVIEW','FABRIC_ADMIN','DATA_ENG','BI_DEV','REPORT_OWNER','DATA_STEWARD','DATA_GOV'] if k not in r])"`
Expected: `[]`, and `lane_pools.yaml` loads.

- [ ] **Step 4: Commit:** `git add data/collected/roles && git commit -m "Roles and lane pools for Microsoft Fabric and Purview"`

---

### Task 2: Proposal doc

**Files:** Create `docs/Fabric_Scope_Proposal.md` (the target of the `proposal` ref).

- [ ] **Step 1: Write the doc.** Copy content from the spec into these sections:
  1. `# Microsoft Fabric reporting platform, MDM hub and Purview control (proposal)`: the date and the spec's Assumption text.
  2. `## Layers`: the diagram below, the layer table and the layer rules.

```mermaid
flowchart LR
  ORA[Oracle Fusion<br/>BICC] --> BRZ
  EAM[Octave EAM] --> BRZ
  UKG[UKG] --> BRZ
  D365[Dynamics 365<br/>Dataverse link] --> BRZ
  POS[POSSE] --> BRZ
  BRZ[(Bronze<br/>raw, per source)] --> SLV[(Silver<br/>cleansed, conformed,<br/>golden master records)]
  SLV --> GLD[(Gold<br/>star schemas)]
  GLD --> SM[Direct Lake<br/>semantic models] --> PBI[Power BI reports,<br/>dashboards, apps]
  SLV -- MDS: certified master data --> SUB[Subscribing applications<br/>TBD]
  PUR{{Microsoft Purview<br/>catalog, lineage, labels,<br/>DLP, access, quality, audit}} -.governs.- BRZ & SLV & GLD & PBI
```

  3. `## Feeds`: the BRZ table.
  4. `## Master data management`: the MDS table (subscribers TBD), the MDS flow paragraph and the Location (SLV-06) paragraph (inputs TBD).
  5. `## Governance and control (Microsoft Purview)`: GOV-01 to GOV-06 from the spec.
  6. `## Example reports`: the EXM table, with one line of measures per report:
     - EXM-01: budget, actual, commitments, variance and variance % by cost centre and period
     - EXM-02: maintenance cost by asset class, open work orders by age
     - EXM-03: hours and cost by pay code, overtime % by department
     - EXM-04: days from application to decision, fees invoiced and collected
     - EXM-05: cases within SLA %, cases that created work orders, time to close
     - EXM-06: sales by store and day, statement variances
     - EXM-07: spend by supplier and category, contract coverage %
     - EXM-08: headcount, vacancies, turnover %
     - EXM-09: AP by aging bucket, cash balance by bank account
  7. `## Open questions`: the spec's eight questions. Add to question 4: "Sensitivity labels and DLP in Purview (GOV-02, GOV-03) are the proposed control; the label taxonomy is open."
- [ ] **Step 2: Verify.** The doc contains "TBD", covers EXM-01 to -09, MDS-01 to -06 and GOV-01 to -06, and has 8 open questions.
- [ ] **Step 3: Commit:** `git add docs/Fabric_Scope_Proposal.md && git commit -m "Fabric proposal: medallion layers, feeds, MDM hub, Purview control, example reports"`

---

### Task 3: Layer-rule tests, the XAP-RPT header and Bronze

**Files:** Create `local/tests/test_xap_rpt_catalog.py` and `data/collected/catalog/xap-rpt.yaml`.

**Produces these refs:** `proposal`, `bicc`, `learn_medallion`, `learn_directlake`, `learn_dataverse_link`, `learn_purview_fabric`, `learn_purview`, `eam_scope`, `ukg_scope`, `posse_scope`, `d365_scope`, `xap_ukg`.

- [ ] **Step 1: Write the failing tests**

```python
"""Layer rules for the XAP-RPT catalog (Microsoft Fabric reporting, MDM and Purview control, proposal 2026-11-07)."""
from pathlib import Path

import pytest
import yaml

CAT = Path(__file__).resolve().parents[2] / "data" / "collected" / "catalog" / "xap-rpt.yaml"
SOURCE_LANES = {"SYS_GL", "SYS_EAM", "SYS_UKG", "SYS_D365", "SYS_POSSE"}


@pytest.fixture(scope="module")
def cat():
    return yaml.safe_load(CAT.read_text(encoding="utf-8"))


def processes(cat, area_suffix=None):
    for area in cat["areas"]:
        if area_suffix is None or area["id"].endswith(area_suffix):
            yield from area["processes"]


def notes_of(p):
    return " ".join(s.get("notes", "") for s in p["steps"])


def test_every_step_has_a_known_ref(cat):
    for p in processes(cat):
        for s in p["steps"]:
            assert s.get("ref") in cat["refs"], (p["id"], s["id"])


def test_every_process_is_a_reviewable_proposal(cat):
    for p in processes(cat):
        assert p["status"] == "l4-draft" and p["relevance"] == "review", p["id"]


def test_only_bronze_and_mds_touch_application_lanes(cat):
    for p in processes(cat):
        if p["id"].startswith(("XAP-RPT-BRZ", "XAP-RPT-MDS")):
            continue
        assert not {s["lane"] for s in p["steps"]} & SOURCE_LANES, p["id"]


def test_one_bronze_feed_per_source(cat):
    found = sorted(next(iter({s["lane"] for s in p["steps"]} & SOURCE_LANES)) for p in processes(cat, "-BRZ"))
    assert found == sorted(SOURCE_LANES)


def test_mds_publishes_golden_records_with_tbd_subscribers(cat):
    for p in processes(cat, "-MDS"):
        assert "TBD" in p["notes"], p["id"]
        assert any(s["type"] == "exclusiveGateway" for s in p["steps"]), p["id"]
        assert "XAP-RPT-SLV-" in notes_of(p), p["id"]


def test_purview_governs_every_gov_flow(cat):
    for p in processes(cat, "-GOV"):
        assert "SYS_PURVIEW" in {s["lane"] for s in p["steps"]}, p["id"]


def test_access_requests_route_through_purview(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-OPS-04")
    assert "XAP-RPT-GOV-04" in notes_of(p)


def test_reports_read_gold_only(cat):
    for p in processes(cat, "-EXM"):
        text = notes_of(p)
        assert "XAP-RPT-GLD-" in text, p["id"]
        assert not any(k in text for k in ("XAP-RPT-BRZ-", "XAP-RPT-SLV-", "XAP-RPT-MDS-")), p["id"]


def test_location_mdm_inputs_are_tbd(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-SLV-06")
    assert "TBD" in p["notes"] and "shared" in p["notes"].lower()


def test_expected_counts(cat):
    counts = {a["id"]: len(a["processes"]) for a in cat["areas"]}
    assert counts == {"XAP-RPT-BRZ": 5, "XAP-RPT-SLV": 6, "XAP-RPT-MDS": 6, "XAP-RPT-GLD": 5,
                      "XAP-RPT-OPS": 5, "XAP-RPT-GOV": 6, "XAP-RPT-EXM": 9}
```

- [ ] **Step 2: Run the tests**

Run: `cd local && python -m pytest tests/test_xap_rpt_catalog.py -q`
Expected: errors with `FileNotFoundError`.

- [ ] **Step 3: Write the header and refs.** Use the comment header style of `xap-ukg.yaml` lines 1 to 5.

```yaml
guide:
  id: XAP-RPT
  name: Reporting and master data in Microsoft Fabric
  product: Cross-application (Oracle Fusion Cloud, Octave EAM, UKG, Dynamics 365, POSSE, Microsoft Fabric and Microsoft Purview)
  title: Medallion reporting platform and MDM hub in Microsoft Fabric, controlled by Microsoft Purview
  target_release: unrecorded
  source_release: unrecorded
  source_doc: docs/Fabric_Scope_Proposal.md
  source_part_no: not-applicable
  source_file: none (design proposal)
  target_index: docs/Fabric_Scope_Proposal.md
  version_note: >-
    Proposal, 2026-11-07. Feed mechanisms, Fabric capacity and tenant, data freshness, MDM subscribers and outbound
    mechanism (TBD), Location MDM inputs (TBD), the Purview label taxonomy and report owners are unconfirmed. Layer rules:
    only Bronze receives from applications; only MDS sends certified master data to them; only Silver reads Bronze;
    reports use certified Gold models only; Purview governs and moves no data. Unreviewed.
refs:
  proposal: {title: "Microsoft Fabric reporting platform, MDM hub and Purview control (proposal)", release: not-applicable, url: docs/Fabric_Scope_Proposal.md}
  bicc: {title: "Creating a Business Intelligence Cloud Extract", release: 26D, url: "https://docs.oracle.com/en/cloud/saas/applications-common/26d/biacc/creating-a-business-intelligence-cloud-extract.pdf"}
  learn_medallion: {title: "Implement medallion lakehouse architecture in Fabric", release: unrecorded, url: "https://learn.microsoft.com/en-us/fabric/onelake/onelake-medallion-lakehouse-architecture"}
  learn_directlake: {title: "Direct Lake overview", release: unrecorded, url: "https://learn.microsoft.com/en-us/fabric/fundamentals/direct-lake-overview"}
  learn_dataverse_link: {title: "Link your Dataverse environment to Microsoft Fabric", release: unrecorded, url: "https://learn.microsoft.com/en-us/power-apps/maker/data-platform/azure-synapse-link-view-in-fabric"}
  learn_purview_fabric: {title: "Use Microsoft Purview to govern Microsoft Fabric", release: unrecorded, url: "https://learn.microsoft.com/en-us/fabric/governance/microsoft-purview-fabric"}
  learn_purview: {title: "Microsoft Purview documentation", release: unrecorded, url: "https://learn.microsoft.com/en-us/purview/purview"}
  eam_scope: {title: "Octave EAM catalog ATN-EAM", release: "12.4", url: data/collected/catalog/atn-eam.yaml}
  ukg_scope: {title: "UKG scope proposal (decision A5)", release: not-applicable, url: docs/UKG_Scope_Proposal.md}
  posse_scope: {title: "POSSE PLS scope proposal", release: not-applicable, url: docs/POSSE_Scope_Proposal.md}
  d365_scope: {title: "Dynamics 365 scope proposal", release: not-applicable, url: docs/D365_Scope_Proposal.md}
  xap_ukg: {title: "UKG and Oracle HCM integration (proposal)", release: not-applicable, url: docs/XAP_UKG_and_Service_Requests.md}
```

- [ ] **Step 4: Write the Bronze area.** Area `XAP-RPT-BRZ`, "Bronze: landing raw source data", chapter 1. Each L3 has `primary_role: DATA_ENG`. Its `notes` carry the spec's mechanism, content and frequency, followed by "Unreviewed."

| L3 | name | source lane | S02 ref | S01 frequency note |
|---|---|---|---|---|
| BRZ-01 | Land Oracle Fusion Cloud extracts in Bronze | SYS_GL | bicc | Daily, incremental |
| BRZ-02 | Land Octave EAM data in Bronze | SYS_EAM | eam_scope | Daily |
| BRZ-03 | Land UKG time and labour data in Bronze | SYS_UKG | ukg_scope | Each pay period, daily for schedules |
| BRZ-04 | Land Dynamics 365 data in Bronze through the Fabric link | SYS_D365 | learn_dataverse_link | Near real time, as the link provides |
| BRZ-05 | Land POSSE data in Bronze | SYS_POSSE | posse_scope | Daily |

Use these steps in every row, swapping in that row's lane, ref and notes. BRZ-01 in full:

```yaml
    steps:
      - {id: S01, name: "The scheduled feed run starts", type: startEvent, lane: SYS_FABRIC, ref: proposal, notes: "Proposed frequency: daily, incremental (question 2).", next: [S02]}
      - {id: S02, name: "Extract the new and changed records in the source", type: serviceTask, lane: SYS_GL, ref: bicc, notes: "Candidate mechanism: BICC extract to object storage (guide biacc_26d, FAR material far-bicc). Undecided (question 3).", next: [S03]}
      - {id: S03, name: "Land the batch in the source's Bronze lakehouse as delivered, append-only, with load timestamp and batch ID", type: serviceTask, lane: SYS_FABRIC, ref: learn_medallion, next: [S04]}
      - {id: S04, name: "Do the row counts match the source control total?", type: exclusiveGateway, lane: SYS_FABRIC, ref: proposal, next: [{to: E01, label: "Yes"}, {to: S05, label: "No or failed"}]}
      - {id: S05, name: "Mark the run failed and alert the data engineer", type: serviceTask, lane: SYS_FABRIC, ref: proposal, next: [S06]}
      - {id: S06, name: "Find the cause and rerun the feed", type: userTask, lane: DATA_ENG, ref: proposal, next: [S02]}
      - {id: E01, name: "The batch is in Bronze and available to the Silver jobs", type: endEvent, lane: SYS_FABRIC, ref: proposal}
```

- [ ] **Step 5: Validate**

Run (from `local/generator`): `python rexflow.py --catalog ../../data/collected/catalog/xap-rpt.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`
Expected: `catalog OK: XAP-RPT`. The count, OPS-04 and SLV-06 tests still fail at this point.

- [ ] **Step 6: Commit:** `git add local/tests/test_xap_rpt_catalog.py data/collected/catalog/xap-rpt.yaml && git commit -m "XAP-RPT: layer-rule tests, header and Bronze feeds"`

---

### Task 4: Silver (with the Location MDM) and master-data sharing

**Files:** Modify `data/collected/catalog/xap-rpt.yaml`. Append after BRZ.

- [ ] **Step 1: Write the Silver area.** Area `XAP-RPT-SLV`, "Silver: cleansed and conformed data", chapter 2.
  - `primary_role: DATA_ENG`
  - Lanes: SYS_FABRIC, DATA_ENG and DATA_STEWARD.
  - Refs: `proposal`, except the "write to Silver" step, which uses `learn_medallion`.

| L3 | name | steps |
|---|---|---|
| SLV-01 | Cleanse, deduplicate and type Bronze batches | S01 "A new Bronze batch is available" → S02 remove duplicates on the source key → S03 cast types, standardise dates and codes → S04 write to the Silver lakehouse → E01 |
| SLV-02 | Maintain the golden records for the shared dimensions | S01 "Silver data refreshed" → S02 update GL account, cost centre and employee from Oracle, asset from Octave EAM, customer from Dynamics 365 → S03 take Location from XAP-RPT-SLV-06 → E01 "Golden records current; changes are picked up by XAP-RPT-MDS" |
| SLV-03 | Map source codes to the shared dimensions | S01 "Records with source codes arrive" → S02 look up the cross-reference → S03 gateway "Is every code mapped?" (Yes → E01; No → S04 add the codes to the mapping worklist → S05 userTask DATA_STEWARD "Supply the mapping" → S02) |
| SLV-04 | Keep history for changing dimensions | S01 "A dimension change is detected" → S02 close the current row (end date) → S03 insert the new row (type 2) → E01 |
| SLV-05 | Run data-quality rules and quarantine failures | S01 "Silver load finished" → S02 run the rules (scorecards in XAP-RPT-GOV-05) → S03 gateway "Did any row fail?" (No → E01; Yes → S04 quarantine the rows → S05 userTask DATA_STEWARD "Have the source data owner correct them in the source system, never in Fabric" → E02 "Corrections arrive with the next Bronze batch") |
| SLV-06 | Maintain the Location master (MDM) | S01 "Candidate locations arrive from the inputs (TBD)" → S02 match each candidate to existing Location records → S03 gateway "New record or conflict?" (No → S05; Yes → S04 userTask DATA_STEWARD "Review and decide") → S05 publish the golden record to the shared Location table → S06 update the source-code cross-references (XAP-RPT-SLV-03) → E01 |

SLV-06 `notes`: "Fabric authors the golden Location record. A single shared Location table, used by every Gold model and report, and shared with applications through XAP-RPT-MDS-06. Inputs TBD: contributing applications, attributes, match and survivorship rules, and the data steward (question 6). Unreviewed."

- [ ] **Step 2: Write the master-data sharing area.** Area `XAP-RPT-MDS`, "Sharing master data between applications (MDM hub)", chapter 3. Each L3 has `primary_role: DATA_STEWARD` and these notes: "Domain: <domain>. Authoring system: <author>. Subscribers TBD. Outbound mechanism TBD (API, files or a shortcut into the subscriber) (question 8). Unreviewed." MDS-03's notes also say: "Must not duplicate the Oracle-to-UKG worker feed XAP-UKG-WRK-01 (question 8)."

| L3 | name | domain | author | SLV source |
|---|---|---|---|---|
| MDS-01 | Share GL accounts with subscribing applications | GL account | Oracle | SLV-02 |
| MDS-02 | Share cost centres with subscribing applications | Cost centre | Oracle | SLV-02 |
| MDS-03 | Share employees with subscribing applications | Employee | Oracle | SLV-02 |
| MDS-04 | Share assets with subscribing applications | Asset | Octave EAM | SLV-02 |
| MDS-05 | Share customers with subscribing applications | Customer | Dynamics 365 | SLV-02 |
| MDS-06 | Share locations with subscribing applications | Location | Fabric | SLV-06 |

The author's lane does not appear in the steps, because the author's update reaches Fabric through Bronze. Use these steps in every row, swapping in the domain, author and SLV source. MDS-01 in full:

```yaml
    steps:
      - {id: S01, name: "A golden GL account record changes in Silver", type: startEvent, lane: SYS_FABRIC, ref: proposal, notes: "Golden record from XAP-RPT-SLV-02, cross-references from XAP-RPT-SLV-03. Authored in Oracle.", next: [S02]}
      - {id: S02, name: "Certify the record and its cross-references", type: userTask, lane: DATA_STEWARD, ref: proposal, next: [S03]}
      - {id: S03, name: "Is any application subscribed to this domain?", type: exclusiveGateway, lane: SYS_FABRIC, ref: proposal, notes: "Subscribers TBD (question 8).", next: [{to: S04, label: "Yes"}, {to: E02, label: "No"}]}
      - {id: S04, name: "Publish the change to each subscriber's outbound feed", type: serviceTask, lane: SYS_FABRIC, ref: proposal, notes: "Mechanism TBD.", next: [S05]}
      - {id: S05, name: "Did every subscriber accept the record?", type: exclusiveGateway, lane: SYS_FABRIC, ref: proposal, next: [{to: E01, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S06, name: "Resolve the rejected record with the subscriber and republish", type: userTask, lane: DATA_STEWARD, ref: proposal, next: [S04]}
      - {id: E01, name: "Subscribers hold the current golden record", type: endEvent, lane: SYS_FABRIC, ref: proposal}
      - {id: E02, name: "No subscriber; the golden record stays available in Fabric", type: endEvent, lane: SYS_FABRIC, ref: proposal}
```

- [ ] **Step 3: Validate.** `rexflow.py ... --check` reports OK. In pytest, only the counts, OPS-04 and EXM-related tests still fail.
- [ ] **Step 4: Commit:** `git commit -am "XAP-RPT: Silver with shared Location MDM and master-data sharing"`

---

### Task 5: Gold, operations, Purview governance and example reports

**Files:** Modify `data/collected/catalog/xap-rpt.yaml`. Append the areas GLD, OPS, GOV and EXM, in that order.

- [ ] **Step 1: Write the Gold area.** Area `XAP-RPT-GLD`, "Gold: business-ready models", chapter 4.
  - GLD-01 to GLD-05, each named "Build and certify the <subject> model". The subjects are Finance, Assets and Maintenance, Workforce, Permits and Licensing, and Customer and Commerce.
  - `notes` hold the spec's contents for that subject. `primary_role: BI_DEV`.
  - Use these steps in all five:

```yaml
    steps:
      - {id: S01, name: "Silver is refreshed for the subject's tables", type: startEvent, lane: SYS_FABRIC, ref: proposal, next: [S02]}
      - {id: S02, name: "Build the star schema (facts and shared dimensions) from Silver", type: serviceTask, lane: SYS_FABRIC, ref: learn_medallion, next: [S03]}
      - {id: S03, name: "Publish the Direct Lake semantic model", type: userTask, lane: BI_DEV, ref: learn_directlake, notes: "Sensitivity labels are inherited from XAP-RPT-GOV-02.", next: [S04]}
      - {id: S04, name: "Apply row-level security by department or cost centre", type: userTask, lane: BI_DEV, ref: proposal, next: [S05]}
      - {id: S05, name: "Do the model totals match the source control totals?", type: exclusiveGateway, lane: REPORT_OWNER, ref: proposal, next: [{to: S06, label: "Yes"}, {to: S02, label: "No"}]}
      - {id: S06, name: "Certify the semantic model", type: userTask, lane: BI_DEV, ref: proposal, next: [E01]}
      - {id: E01, name: "The certified Gold model is available to reports", type: endEvent, lane: SYS_FABRIC, ref: proposal}
```

- [ ] **Step 2: Write the operations area.** Area `XAP-RPT-OPS`, "Platform operations", chapter 5. Refs are `proposal`. Lanes: FABRIC_ADMIN, DATA_ENG, BI_DEV, REPORT_OWNER, SYS_FABRIC.

| L3 | name | primary_role | steps |
|---|---|---|---|
| OPS-01 | Set up workspaces and promote content through deployment pipelines | FABRIC_ADMIN | S01 start → S02 create workspaces per layer and per Dev, Test and Prod → S03 assign capacity → S04 configure the deployment pipeline → S05 gateway "Content accepted in Test?" (Yes → S06 promote to Prod → E01; No → S04) |
| OPS-02 | Orchestrate the nightly refresh | DATA_ENG | S01 timer start → S02 run the Bronze feeds → S03 run the Silver jobs → S04 publish master-data changes → S05 build Gold → S06 refresh the semantic models → E01. Notes name XAP-RPT-BRZ-01 to -05, MDS-01 to -06 and GLD-01 to -05 |
| OPS-03 | Monitor refreshes and handle failures | DATA_ENG | S01 refresh finished → S02 gateway "Did any step fail?" (No → E01; Yes → S03 keep the last good data and show a stale-data banner → S04 userTask DATA_ENG find the cause and rerun → E02) |
| OPS-04 | Request and approve access | FABRIC_ADMIN | S01 a user requests a workspace, app or RLS role, with notes "Approval runs in Purview: XAP-RPT-GOV-04." → S02 gateway (lane REPORT_OWNER) "Approved?" (Yes → S03 FABRIC_ADMIN grants access → E01; No → E02) |
| OPS-05 | Request a new report or a report change | REPORT_OWNER | S01 REPORT_OWNER raises the request → S02 BI_DEV builds it in Dev → S03 gateway (lane REPORT_OWNER) "Accepted in Test?" (Yes → S04 promote to Prod (OPS-01) → E01; No → S02) |

- [ ] **Step 3: Write the governance area.** Area `XAP-RPT-GOV`, "Governance and control with Microsoft Purview", chapter 6.
  - `primary_role: DATA_GOV`
  - Lanes: DATA_GOV, SYS_PURVIEW, DATA_STEWARD, FABRIC_ADMIN and REPORT_OWNER. Every flow has at least one step in `SYS_PURVIEW`.
  - Refs: `learn_purview_fabric` for the scan and label steps, `learn_purview` for the policy steps, `proposal` for the rest.

| L3 | name | steps |
|---|---|---|
| GOV-01 | Register and scan Fabric in the Purview Unified Catalog | S01 "A workspace is created or changed" → S02 FABRIC_ADMIN registers the Fabric tenant in Purview → S03 SYS_PURVIEW scans the workspaces and records lineage from source to report → S04 DATA_GOV assigns data owners and glossary terms → E01 |
| GOV-02 | Classify data and apply sensitivity labels | S01 "New or changed tables are scanned" → S02 SYS_PURVIEW classifies the columns (payroll, HR and permit-applicant personal data) → S03 gateway "Sensitive data found?" (No → E01; Yes → S04 DATA_GOV applies the sensitivity label → S05 SYS_PURVIEW passes the label down to Gold models and reports → E02) |
| GOV-03 | Enforce data loss prevention on labelled data | S01 "A DLP policy matches an action" → S02 SYS_PURVIEW blocks or warns, as the policy says → S03 DATA_GOV reviews the alert → S04 gateway "Breach?" (No → E01; Yes → S05 DATA_GOV records the incident and the action → E02) |
| GOV-04 | Govern access to data products and master-data domains | S01 "A user requests access in Purview" → S02 SYS_PURVIEW routes it to the data owner → S03 gateway (lane REPORT_OWNER, or DATA_STEWARD for master data) "Approved?" (Yes → S04 SYS_PURVIEW applies the access policy → E01; No → E02) |
| GOV-05 | Monitor data quality with Purview scorecards | S01 "Scheduled quality scan" → S02 SYS_PURVIEW scores the golden records and Gold models → S03 gateway "Below threshold?" (No → E01; Yes → S04 DATA_STEWARD acts on it with XAP-RPT-SLV-05 → E02) |
| GOV-06 | Review audit logs and compliance each quarter | S01 "Quarter end" → S02 SYS_PURVIEW produces the audit and access reports → S03 DATA_GOV reviews them with the owners → S04 DATA_GOV records findings and actions → E01 |

- [ ] **Step 4: Write the example reports area.** Area `XAP-RPT-EXM`, "Example reports, dashboards and analytics", chapter 7.
  - Nine L3s, named as in the spec. `primary_role: REPORT_OWNER`.
  - `notes` hold the audience, the Bronze sources as application names (never as BRZ IDs) and the measures from Task 2.
  - Use the same steps in all nine, swapping in the S01 measures, the S02 Gold IDs and the S03 validation source.

| L3 | Gold IDs in S02 notes | S03 validate against |
|---|---|---|
| EXM-01 Budget vs actual by department | XAP-RPT-GLD-01, XAP-RPT-GLD-02, XAP-RPT-GLD-03 | the Oracle trial balance |
| EXM-02 Asset maintenance cost and backlog | XAP-RPT-GLD-02, XAP-RPT-GLD-01 | Octave EAM work-order totals |
| EXM-03 Labour cost and overtime | XAP-RPT-GLD-03, XAP-RPT-GLD-01 | UKG approved hours and Oracle payroll costing |
| EXM-04 Permit turnaround and fee revenue | XAP-RPT-GLD-04, XAP-RPT-GLD-01 | POSSE permit counts and Oracle receivables |
| EXM-05 Service case SLA and resulting work orders | XAP-RPT-GLD-05, XAP-RPT-GLD-02 | Dynamics 365 case counts |
| EXM-06 Commerce sales and store reconciliation | XAP-RPT-GLD-05, XAP-RPT-GLD-01 | Dynamics 365 statements and the Oracle GL |
| EXM-07 Procurement spend analytics | XAP-RPT-GLD-01 | Oracle purchasing totals |
| EXM-08 Headcount, vacancies and turnover | XAP-RPT-GLD-03 | Oracle HCM headcount |
| EXM-09 Accounts payable aging and cash position | XAP-RPT-GLD-01 | the Oracle AP aging report and bank balances |

EXM-01 in full:

```yaml
    steps:
      - {id: S01, name: "The report owner states the measures, filters and audience", type: startEvent, lane: REPORT_OWNER, ref: proposal, notes: "Measures: budget, actual, commitments, variance and variance % by cost centre and period.", next: [S02]}
      - {id: S02, name: "Build the report on the certified Gold models", type: userTask, lane: BI_DEV, ref: learn_directlake, notes: "Gold models: XAP-RPT-GLD-01, XAP-RPT-GLD-02, XAP-RPT-GLD-03. Gold only (layer rule).", next: [S03]}
      - {id: S03, name: "Do the figures match the source?", type: exclusiveGateway, lane: REPORT_OWNER, ref: proposal, notes: "Validate against the Oracle trial balance.", next: [{to: S04, label: "Yes"}, {to: S02, label: "No"}]}
      - {id: S04, name: "Publish the report in a Power BI app with row-level security and its sensitivity label", type: userTask, lane: BI_DEV, ref: proposal, next: [S05]}
      - {id: S05, name: "Refresh with the nightly schedule", type: serviceTask, lane: SYS_FABRIC, ref: proposal, notes: "Schedule: XAP-RPT-OPS-02.", next: [E01]}
      - {id: E01, name: "The audience uses the published report", type: endEvent, lane: REPORT_OWNER, ref: proposal}
```

- [ ] **Step 5: Validate**

Run: `rexflow.py ... --check`
Expected: `catalog OK: XAP-RPT – 7 areas, 42 L3 entries`

Run: `cd local && python -m pytest tests/test_xap_rpt_catalog.py -q`
Expected: `11 passed`

- [ ] **Step 6: Commit:** `git commit -am "XAP-RPT: Gold, operations, Purview governance and nine example reports"`

---

### Task 6: FAB-ANA skeleton from Microsoft Learn

**Files:** Create `data/collected/source/fabric_web/fabric_toc.json` and `data/collected/catalog/fab-ana.yaml`.

- [ ] **Step 1: Find the table of contents.** Run `curl -sL -A "Mozilla/5.0" https://learn.microsoft.com/en-us/fabric/fundamentals/microsoft-fabric-overview | grep -o 'name="toc_rel" content="[^"]*"'`. Resolve the path it returns against the page URL, download the file to `data/collected/source/fabric_web/fabric_toc.json`, and check that it parses and has `items`.
- [ ] **Step 2: Build the catalog.**
  - Header: as in `d365-cid.yaml` lines 1 to 22, with `source_doc` and `target_index` set to the resolved TOC URL and `source_file` set to the saved path.
  - Areas:
    - `FAB-ANA-ADM`: administration and capacity
    - `-WSP`: workspaces and deployment pipelines
    - `-ONE`: OneLake and lakehouse
    - `-DFA`: Data Factory
    - `-WHS`: warehouse
    - `-SEM`: semantic models and Direct Lake
    - `-PBI`: Power BI
    - `-SEC`: security and governance, including the Purview integration article (ref `learn_purview_fabric`)
  - L3s are the TOC leaf articles in the matching branches. Leave out developer guides, what's new, trials, troubleshooting, Real-Time Intelligence, Data Science and Databases.
  - Each L3 has `node_type: process` and `status: skeleton`.
  - `primary_role`: FABRIC_ADMIN for ADM and WSP, DATA_GOV for SEC, DATA_ENG for ONE, DFA and WHS, BI_DEV for SEM and PBI.
  - Each L3 has a ref `art_fab_<area>_<nn>`.
  - `-ONE` must include "Implement medallion lakehouse architecture in Fabric".
  - Cap each area at 10 L3s in TOC order, and record the cap in `version_note` (owner, 2026-11-07).
- [ ] **Step 3: Validate**

Run: `python rexflow.py --catalog ../../data/collected/catalog/fab-ana.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`
Expected: `catalog OK: FAB-ANA – 8 areas`

- [ ] **Step 4: Commit:** `git add data/collected/catalog/fab-ana.yaml && git commit -m "FAB-ANA: Microsoft Fabric skeleton from the Learn table of contents"`

---

### Task 7: Registration, outputs and backlog

**Files:** Modify `local/viewer/pillars.yaml`, `data/collected/discovery.yaml`, `data/collected/discovery_sources.yaml` and `docs/BACKLOG.md`.

- [ ] **Step 1: Register the applications in pillars.yaml.** Insert this before `- id: XAP`:

```yaml
  - id: FABRIC
    name: Microsoft Fabric
    note: Proposal 2026-11-07 - every application sends reporting data to Fabric (medallion lakehouse - Bronze, Silver,
      Gold) for reports, dashboards and analytics. Fabric is also the MDM hub that shares GL account, cost centre,
      employee, asset, customer and location with subscribing applications (subscribers TBD); Location is authored in
      Fabric (inputs TBD). Microsoft Purview is the control layer. Skeleton catalog FAB-ANA from the Learn table of
      contents; the flows are XAP-RPT. See docs/Fabric_Scope_Proposal.md.
    pillars:
      - id: ANA
        name: Analytics platform
        modules: [FAB-ANA]
```

Append to the XAP `note`: "Added 2026-11-07 is reporting and master data in Microsoft Fabric, controlled by Microsoft Purview, for every application (see docs/Fabric_Scope_Proposal.md)." Then add the pillar:

```yaml
      - id: RPT
        name: Reporting and master data in Microsoft Fabric
        modules: [XAP-RPT]
```

- [ ] **Step 2: Register the catalogs in discovery.yaml.** Add after the `xap-svc` entry:

```yaml
  # Microsoft Fabric reporting, MDM and Purview control. Proposal and skeleton registered 2026-11-07. No questionnaire.
  - catalog: catalog/xap-rpt.yaml
    fit_gap: ../../dist/web/output/by_application/XAP/RPT/XAP-RPT/RPT_XAP-RPT_fit_gap.xlsx
  - catalog: catalog/fab-ana.yaml
    fit_gap: ../../dist/web/output/by_application/FABRIC/ANA/FAB-ANA/ANA_FAB-ANA_fit_gap.xlsx
```

- [ ] **Step 3: Add the source in discovery_sources.yaml.** Add after the `dynamics-365` block, at the same indentation. Set `url` to the `source_doc` value from Task 6.

```yaml
  microsoft-fabric:
    aliases:
    - microsoft-fabric
    - fabric
    allowed_url_prefixes:
    - https://learn.microsoft.com/en-us/fabric/
    modules:
      fab-ana:
        aliases:
        - fabric-analytics
        catalog: catalog/fab-ana.yaml
        materials:
        - id: fabric-toc
          kind: web-help-toc
          url: https://learn.microsoft.com/en-us/fabric/<path from fab-ana.yaml source_doc>
          local_path: source/fabric_web/fabric_toc.json
```

- [ ] **Step 4: Verify**
  - The three YAML files load.
  - `python local/viewer/server.py --check` lists FABRIC/ANA/FAB-ANA and XAP/RPT/XAP-RPT, and neither is under Unassigned.
  - Run `run_source_discovery.py --application microsoft-fabric --module fab-ana` with `--state` and `--report` in the scratchpad. If it fails with the `swp` allowlist error, record it as a failure that already existed before this work.
  - `cd local && python -m pytest tests -q` passes, or any failure is shown to have existed before this work.
- [ ] **Step 5: Regenerate the outputs** for XAP-RPT and FAB-ANA with the `regenerate-module-outputs` skill. Say which outputs were not opened.
- [ ] **Step 6: Add the BACKLOG entry** to section 11: "Microsoft Fabric (2026-11-07): application FABRIC with skeleton FAB-ANA, and XAP-RPT with 42 proposed flows (Bronze feeds from Oracle, Octave EAM, UKG, Dynamics 365 and POSSE; Silver with a shared Location MDM, inputs TBD; Fabric as the MDM hub sharing six master-data domains, subscribers TBD; five Gold models; operations; Microsoft Purview control; nine example reports). All unreviewed. Open: capacity, freshness, extract and outbound mechanisms, label taxonomy, retention, MDM inputs, subscribers and stewards, report owners (docs/Fabric_Scope_Proposal.md)."
- [ ] **Step 7: Commit:** `git add local/viewer/pillars.yaml data/collected/discovery.yaml data/collected/discovery_sources.yaml docs/BACKLOG.md && git commit -m "Register Microsoft Fabric (FAB-ANA) and XAP-RPT; backlog entry"`

---

### Task 8: Business Processes page grouped by application, pillar and module (viewers)

Requested by the owner on 2026-11-07: "update the viewers, the business process page should use a hierarchy of application, pillar, module."

**Files:** Find them first. The Business Processes page is served by `local/viewer/server.py` and published by `local/build_dist.py` to `dist/web` (the full site and the lite site). The shared fold controls are in `expandtools.js` (commit 20ce8d9). The hierarchy source is `local/viewer/pillars.yaml`. The Home catalogue already groups by it, so reuse that code; do not add a second parser.

- [ ] **Step 1: Read the current code.** Read how the Business Processes page groups processes today and how Home builds its application → pillar → module tree. Write both down in the report.
- [ ] **Step 2: Write a failing test** in the existing viewer test file in `local/tests/` (find the one covering the Business Processes page, or add `local/tests/test_business_processes_hierarchy.py`). Render the page with the real `pillars.yaml` and assert:
  - the nesting order is application, then pillar, then module, then the module's processes
  - FABRIC/ANA/FAB-ANA and XAP/RPT/XAP-RPT appear in that order
  - a catalog missing from `pillars.yaml` appears under "Unassigned"
  - an application with `status: planned` and no registered catalogs is not shown as an empty group
- [ ] **Step 3: Implement.** Group the page as application → pillar → module, using the same names, order and Unassigned rule as Home. Keep the existing behaviour:
  - Expand all and Collapse all work at every level (`expandtools.js`)
  - scope flags apply to the full site only, and `admin_only` still hides
  - the lite site shows every process and step
  - the List/Tiles switch and live counts (BACKLOG section 10), if the page has them
- [ ] **Step 4: Run** `cd local && python -m pytest tests -q`. Run `python local/viewer/server.py --check`. Then start the server and fetch `/` and the Business Processes route once to confirm the page renders. Report the commands and the output.
- [ ] **Step 5: Do not publish `dist/web`.** Publishing is the `publish-static-site` skill's job and is out of scope. In the report, say whether `build_dist.py` needs a rebuild for the change to show.
- [ ] **Step 6: Commit** only the files changed, by name (never `-am`): `git commit -m "Business Processes page: application, pillar, module hierarchy"`

---

### Task 9: Application overview graphic, with connections through Azure Integration Services

Requested by the owner on 2026-11-07: "add an overview graphic of all the applications and their connection. You can use Azure Integration Services to connect the applications."

**Files:**
- Create `local/viewer/app_connections.yaml`: the data the graphic is drawn from, so connections are edited without touching code.
- Modify the viewer page code found in Task 8, plus `local/build_dist.py` if pages are listed there.
- Test: `local/tests/test_app_overview.py`.

**Rule written into the data file's header (owner, 2026-11-07):**
- Microsoft product integrations use Azure Integration Services (AIS): API Management, Logic Apps, Service Bus, Event Grid and Data Factory.
- Oracle integrations use Oracle Integration Cloud (OIC).
- A connection with Oracle at one end uses OIC. Every other connection to a Microsoft product uses AIS.

This agrees with the `pillars.yaml` note for Octave EAM. Draw both hubs: OIC next to Oracle and AIS in the centre. In the tests, hub IDs (`OIC`, `AIS`) count as valid endpoints, and every `via` value must be `OIC`, `AIS` or `direct`.

- [ ] **Step 1: Write `app_connections.yaml`.** Its shape:

```yaml
# Application connections for the overview graphic (owner, 2026-11-07): Oracle integrations use Oracle Integration Cloud
# (OIC); Microsoft product integrations use Azure Integration Services (AIS). A connection with Oracle at one end uses OIC.
# Microsoft Fabric receives reporting data and shares master data; Microsoft Purview governs Fabric.
hubs:
  - {id: OIC, name: Oracle Integration Cloud, services: [Integrations, Adapters, Process Automation]}
  - {id: AIS, name: Azure Integration Services, services: [API Management, Logic Apps, Service Bus, Event Grid, Data Factory]}
connections:
  - {from: EAM, to: ORACLE, via: OIC, what: "Vendors, department and project IDs, receipts, issues, cost postings", catalog: XAP-EAM}
  - {from: EAM, to: ORACLE, via: OIC, what: "Subledger journals for month-end close", catalog: XAP-FIN}
  - {from: D365, to: ORACLE, via: OIC, what: "Commerce subledger journals", catalog: XAP-FIN}
  - {from: POSSE, to: ORACLE, via: OIC, what: "Fees and receivables subledger journals", catalog: XAP-FIN}
  - {from: ORACLE, to: UKG, via: OIC, what: "Workers, assignments, organizations", catalog: XAP-UKG}
  - {from: UKG, to: ORACLE, via: OIC, what: "Approved time and absence for payroll", catalog: XAP-UKG}
  - {from: D365, to: EAM, via: AIS, what: "Customer cases to service requests", catalog: XAP-SVC}
  - {from: ORACLE, to: FABRIC, via: OIC, what: "Reporting data (BICC extracts) to Bronze", catalog: XAP-RPT}
  - {from: EAM, to: FABRIC, via: AIS, what: "Reporting data to Bronze", catalog: XAP-RPT}
  - {from: UKG, to: FABRIC, via: AIS, what: "Reporting data to Bronze", catalog: XAP-RPT}
  - {from: D365, to: FABRIC, via: direct, what: "Dataverse link to Fabric", catalog: XAP-RPT}
  - {from: POSSE, to: FABRIC, via: AIS, what: "Reporting data to Bronze", catalog: XAP-RPT}
  - {from: FABRIC, to: ORACLE, via: OIC, what: "Golden master data to Oracle, if subscribed (subscribers TBD)", catalog: XAP-RPT}
  - {from: FABRIC, to: ALL, via: AIS, what: "Golden master data: GL account, cost centre, employee, asset, customer, location to other subscribers (TBD)", catalog: XAP-RPT}
  - {from: PURVIEW, to: FABRIC, via: direct, what: "Governance and control: catalog, lineage, labels, DLP, access, quality, audit", catalog: XAP-RPT}
```

  Before writing it, check every `catalog` value against the XAP catalogs (`data/collected/catalog/xap-*.yaml`), and every application ID against `pillars.yaml`. Read each XAP catalog's header and areas, fix any `what` text that doesn't match what the catalog models, and add any connection the XAP catalogs model that this list misses. Purview is the `PURVIEW` pillar module PUR-GOV inside the FABRIC application (Task 11), so draw it as a node attached to FABRIC, not as a separate application. Draw OIC and AIS as hubs only; they are not applications in the viewer tree. Leave REX out.
- [ ] **Step 2: Write the failing tests:**
  - every `from` and `to` is an application ID in `pillars.yaml`, or `ALL`, `AIS` or `PURVIEW`
  - every `catalog` exists in `discovery.yaml`
  - the rendered overview contains one node per application in `pillars.yaml` (except REX), plus OIC, AIS and PURVIEW
  - each connection appears with its `what` text available, as an SVG `<title>` or a visible label
- [ ] **Step 3: Implement** an "Application overview" section at the top of the Home page, or a page linked from the navigation (choose whichever fits the existing navigation, and say which in the report).
  - Draw it as inline SVG generated server-side from the YAML. Use no external libraries.
  - Put AIS in the centre as the hub, the applications around it, Fabric with Purview attached, and the `direct` connections drawn straight between their endpoints.
  - Label each connection, or show its text on hover through `<title>`, and link it to its XAP module page.
  - Use the site's existing CSS colour tokens so it works in light and dark mode, and make sure it fits at phone width (`viewBox` with `width:100%`).
  - Include it on both the full site and the lite site.
- [ ] **Step 4: Run** `cd local && python -m pytest tests -q` and `python local/viewer/server.py --check`. Start the server, fetch the page and confirm that the SVG is present. Save a screenshot to the scratchpad if a headless browser is available; otherwise say that no screenshot was taken.
- [ ] **Step 5: Commit** the changed files by name: `git commit -m "Viewer: application overview graphic with Azure Integration Services connections"`. Do not publish `dist/web`.

---

### Task 10: Owner decisions before building (run after Task 5)

Decided by the owner on 2026-11-07.

**Files:** Modify `data/collected/catalog/xap-rpt.yaml`, `docs/Fabric_Scope_Proposal.md`, `docs/superpowers/specs/2026-11-07-microsoft-fabric-design.md` and `local/tests/test_xap_rpt_catalog.py`.

- [ ] **Step 1: Write the failing tests** (append to `local/tests/test_xap_rpt_catalog.py`):

```python
def test_ukg_keeps_its_oic_worker_feed(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-MDS-03")
    assert "XAP-UKG-WRK-01" in p["notes"] and "not a subscriber" in p["notes"]


def test_location_candidates_listed_but_inputs_still_tbd(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-SLV-06")
    for source in ("Octave EAM", "POSSE", "Oracle", "Dynamics 365"):
        assert source in p["notes"], source
    assert "TBD" in p["notes"] and "candidate" in p["notes"].lower()
```

- [ ] **Step 2: Run** `cd local && python -m pytest tests/test_xap_rpt_catalog.py -q`. Expected: these 2 fail and the other 11 pass.
- [ ] **Step 3: MDS-03.** Replace the `XAP-UKG-WRK-01` sentence in its `notes` with: "UKG is not a subscriber: UKG keeps receiving workers directly from Oracle through OIC (XAP-UKG-WRK-01, owner decision 2026-11-07). MDS-03 serves other subscribers only." Make the S03 gateway note: "Subscribers TBD (question 8); UKG excluded (XAP-UKG-WRK-01)."
- [ ] **Step 4: SLV-06.** Insert this sentence into its `notes`, after "Inputs TBD: ...": "Candidate inputs, to confirm: Octave EAM locations (sites, buildings, functional locations), POSSE addresses and parcels, Oracle locations (HCM work locations, ship-to and bill-to, asset locations) and Dynamics 365 store and service locations." Make the S01 step name: "Candidate locations arrive from the inputs (TBD; candidates in notes)".
- [ ] **Step 5: Docs.** In the proposal and the spec, add the UKG exclusion to the MDS table row MDS-03, and the candidate list to the Location section, both marked "owner, 2026-11-07". Rewrite open question 8 so that it no longer asks about MDS-03 versus XAP-UKG-WRK-01. In the spec's Deliverables item 4, replace the 5 roles with the 8 actual roles: SYS_FABRIC, SYS_PURVIEW, FABRIC_ADMIN, DATA_ENG, BI_DEV, REPORT_OWNER, DATA_STEWARD and DATA_GOV.
- [ ] **Step 6: Verify.** Run `rexflow.py --check` on xap-rpt.yaml (catalog OK, 7 areas, 42 L3s) and the pytest file (13 passed).
- [ ] **Step 7: Commit** the four files by name: `git commit -m "XAP-RPT: UKG keeps its OIC worker feed; candidate Location inputs; spec roles"`

---

### Task 11: PUR-GOV skeleton catalog from Microsoft Learn (run after Task 6)

The owner decided on 2026-11-07 that Purview is in use and gets its own skeleton catalog. PUR-GOV sits in the FABRIC application under the pillar `GOV`, "Governance and control (Microsoft Purview)".

**Files:**
- Create `data/collected/source/purview_web/purview_toc.json`. It is git-ignored.
- Create `data/collected/catalog/pur-gov.yaml`.

- [ ] **Step 1: Find the table of contents.** Run `curl -sL -A "Mozilla/5.0" https://learn.microsoft.com/en-us/purview/purview | grep -o 'name="toc_rel" content="[^"]*"'`. Resolve the path against the page URL, download the file to `data/collected/source/purview_web/purview_toc.json`, and check that it parses and has `items`.
- [ ] **Step 2: Build the catalog** the same way FAB-ANA was built in Task 6.
  - **Header:** follow `d365-cid.yaml` lines 1 to 22. Set `source_doc` and `target_index` to the resolved TOC URL.
  - **Areas:**
    - `PUR-GOV-CAT`: Unified Catalog and data map, scanning, lineage
    - `-CLS`: classification and sensitivity labels
    - `-DLP`: data loss prevention
    - `-ACC`: access policies and data product access requests
    - `-DQ`: data quality
    - `-AUD`: audit and compliance
  - **L3s:** the matching TOC leaf articles. Leave out developer guides, what's new, trials, troubleshooting, and the Microsoft 365-only workloads such as eDiscovery, Communication Compliance, Insider Risk and records management.
  - **Each L3:** `node_type: process`, `status: skeleton`, `primary_role: DATA_GOV`, and a ref `art_pur_<area>_<nn>`.
  - **Cap:** at most 10 L3s per area, in TOC order. Record the cap in `version_note`.
  - **Notes:** the area notes say the flows that use these settings are XAP-RPT-GOV-01 to -06.
- [ ] **Step 3: Validate.** Run `python rexflow.py --catalog ../../data/collected/catalog/pur-gov.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`. Expected: `catalog OK: PUR-GOV – 6 areas`.
- [ ] **Step 4: Commit:** `git add data/collected/catalog/pur-gov.yaml && git commit -m "PUR-GOV: Microsoft Purview skeleton from the Learn table of contents"`

**Task 7 additions for PUR-GOV.** Task 7 runs after this task.
- `pillars.yaml`: in the FABRIC application, add `- {id: GOV, name: "Governance and control (Microsoft Purview)", modules: [PUR-GOV]}` as a block in the same style as `ANA`.
- `discovery.yaml`: add `catalog/pur-gov.yaml` with fit_gap `../../dist/web/output/by_application/FABRIC/GOV/PUR-GOV/GOV_PUR-GOV_fit_gap.xlsx`.
- `discovery_sources.yaml`:
  - Add `https://learn.microsoft.com/en-us/purview/` to the `microsoft-fabric` block's `allowed_url_prefixes`.
  - Add a module `pur-gov` with the material `purview-toc` (`kind: web-help-toc`), `local_path: source/purview_web/purview_toc.json`.
- `lane_pools.yaml`: add `GOV: [DATA_GOV, DATA_STEWARD, FABRIC_ADMIN, SYS_PURVIEW, SYS_FABRIC]`.
- Regenerate the outputs for PUR-GOV as well, and mention it in the BACKLOG entry.

**Execution order:** 5, 10, 6, 11, 7, 8, 9.

---

### Task 12: Per-module AI Context file for working out the necessary configuration tasks (run after Task 9)

The owner approved this on 2026-11-07. Each module gets an output file, `<PREFIX>_config_context.md`, that an AI uses to interview the business and decide which configuration tasks are needed. The AI derives its questions at runtime from the file, so there are no new question YAML files to author.

**Files:**
- Read first:
  - `local/viewer/config_support.py`: the rule for matching configuration tasks (`WORD` regex, `_collect`).
  - `local/generator/answers.py`: `context_pack(...)` and its loaders for facts, answers and question links.
  - `local/generator/run_discovery.py:118`: where the context packs are written.
  - `local/generator/regenerate_all_outputs.py`: where the per-module outputs are written.
- Create `local/generator/config_context.py`.
- Create `local/tests/test_config_context.py`.
- Modify `local/generator/run_discovery.py`, plus the per-module output writer if that is a separate file.
- Modify `local/README.md`: add the new output to the outputs list next to `<PREFIX>_context_pack.md`.

**Interface (produces):** `write_config_context(module: dict, catalog: dict, facts: dict, answers: dict, out_path: Path) -> Path`. It reuses the configuration-task matcher from `config_support.py`. Import it, or move the shared regex and the per-catalog collection into a function both files call. Don't copy the regex.

**File contents, in this order:**
1. `# <Module name> (<PREFIX>): configuration context for an AI interviewer`, with a date line and the generator name.
2. `## How to run this interview` (fixed text):
   - Ask one question at a time, in business wording.
   - Derive scoping questions only from the tasks and steps below.
   - Never state product behaviour the file does not give.
   - Accept "pass" and "unknown", and move on.
   - Do not mark a task Needed without a reason that quotes an answer or a confirmed fact.
   - Do not write anything back; the result is for the BA.
3. `## Module`: application, pillar, module and release (the guide's `target_release`). **All modules are in scope during analysis (owner, 2026-11-07); scope is used only in the viewers, for filtering.** So:
   - Do not copy scope notes or scope flags into the file. That covers `pillars.yaml` application notes, `process_flags`/scope_changes files, `relevance`/`relevance_note`, `admin_only`, and decision notes such as "out of scope under A5".
   - Do not filter out any task because of them.
   - Write the file for every module in `discovery.yaml`.
   - Add this rule to section 2: "Treat every task as in scope. Scope decisions are not part of this interview."
   - Add tests that a task with `relevance: out` and a module whose `pillars.yaml` note says "out of scope" still appear, and that no scope note text is copied.
4. `## Candidate configuration tasks`. For each matched L3:
   - ID, name, `notes`, source (`page` or `ref` title and URL)
   - its L4 steps (`Snn name: notes`), listed as "parameters to ask about"
   - questionnaire questions linked to it (ID, business wording, and the current answer and status, if any)
   - confirmed facts that bear on it

   If no task matches, write one line: "No configuration tasks were found in this module's catalog."
5. `## Result to return`. A Markdown table template with the columns Task ID, Task, Needed (Yes / No / Unknown), Reason (quote the answer or fact), Open parameters, Suggested owner. After it, add a "Passed or unanswered" list.

- [ ] **Step 1: Write the failing tests** in `local/tests/test_config_context.py`. Use a small in-memory catalog with three L3s, two named "Configure ..." and "Set up ..." and one plain process, and one L4 step with notes. Add one fact and one linked question with an answer. Assert:
  - the file has the five headings, in order
  - exactly the two configuration L3s are listed, and the plain one is absent
  - the L4 step appears under its L3
  - the linked question's ID and answer appear under the right L3
  - the confirmed fact appears
  - the result table header is present
  - for a catalog with no matches, the file contains "No configuration tasks were found"
  - the task set equals `config_support.py`'s matcher applied to the same catalog, so the two rules cannot drift apart
- [ ] **Step 2: Run** `cd local && python -m pytest tests/test_config_context.py -q`. It should fail with ImportError.
- [ ] **Step 3: Implement** `config_context.py` and wire it so that every module run writes `<PREFIX>_config_context.md`. Write it next to `<PREFIX>_context_pack.md` in `data/collected/answers/`, and also into the module's output folder under `dist/web/output/by_application/...` if that is where the per-module outputs go. Find out which, and say so in the report.
- [ ] **Step 4: Run the tests and a real module.** Run `cd local && python -m pytest tests -q`. Then generate the file for one Oracle module with configuration tasks (for example CFG or C2C) and for XAP-RPT, using a scoped `run_discovery.py --config ...` run as described in the `regenerate-module-outputs` skill. Quote the first 40 lines of the CFG file in the report.
- [ ] **Step 5: Commit** the changed files by name: `git commit -m "Per-module AI configuration context file (<PREFIX>_config_context.md)"`

**Final execution order:** 6, 11, 7, 8, 9, 12.

---

### Task 13: Hide an application in the viewers, for example POSSE (run after Task 12)

Owner, 2026-11-07: "I need the ability to hide an application in the viewers. e.g. hide all references to POSSE." Decisions:
- The switch is set per site in `pillars.yaml`.
- Hiding removes the application's own tree and **redacts the name** wherever other content mentions it. Cross-application processes stay visible.

**Config (in `local/viewer/pillars.yaml`, on the application):**

```yaml
  - id: POSSE
    name: POSSE Enterprise Platform
    hidden_in: [lite]            # any of: local, full, lite
    redact:
      terms: [POSSE, Computronix, POSSE PLS, POSSE Enterprise Platform]   # matched case-insensitively, as whole words, longest first
      as: "Permitting system"     # the neutral label that replaces them
      lanes: [SYS_POSSE, POSSE_USER]   # role keys shown under the neutral label
```

Add `hidden_in: []` with a comment explaining it, so the option is documented. Do not set POSSE as hidden in this task. The owner turns it on.

**Files:**
- Find them first.
- The tree loader and the Home and Business Processes pages are in `local/viewer/server.py`.
- `local/viewer/config_support.py` is the Configuration & Support group.
- Task 9 added the overview graphic, which reads `local/viewer/app_connections.yaml`.
- `local/build_dist.py` publishes the full and lite sites.
- Create `local/viewer/visibility.py` for a single `Visibility` helper, and `local/tests/test_hide_application.py`.

**Interface:**
- `Visibility.from_pillars(pillars: dict, site: str)`, where site is `local`, `full` or `lite`.
- `.hidden_apps -> set[str]`
- `.hidden_modules -> set[str]`
- `.redact(text: str) -> str`
- `.lane_label(role_key: str, default: str) -> str`

Every page and every published file goes through this one helper. Do not add per-page `if POSSE` checks.

**Behaviour on a site where the application is hidden:**
1. Its application, pillars and modules are absent from Home, Business Processes, Capabilities, Configuration & Support, search, counts and navigation. Its module pages and downloads are not published, and a direct link returns 404.
2. The overview graphic drops its node. Connections to it stay, with the endpoint drawn as the neutral label.
3. In every other page and published text file (HTML, JSON, CSV, MD, and any search index), each term is replaced by `as`. Lanes in `lanes` show the neutral label, everywhere the role key's name is printed.
4. Binary downloads (`.xlsx`, `.vsdx`, ArchiMate, `.docx`, `.pdf`) for other modules are left out of that site if they contain a term. Unzip the Office files and search their XML. List each omitted file in the build log.
5. **Leak guard:** after `build_dist.py` writes a site, scan every text file in it, plus the XML inside Office files, for every term of every application hidden on that site. If any is found, fail the build and list the file and the term. Run the guard on the lite site and the full site separately.
6. The local viewer (`server.py`) applies `local` only when `hidden_in` contains `local`.

- [ ] **Step 1: Write the failing tests** in `local/tests/test_hide_application.py`. Use a small fixture with a `pillars.yaml` holding two applications, A and a hidden B (`hidden_in: [lite]`, terms `[Bee, BeeCorp]`, `as: "Other system"`, `lanes: [SYS_B]`), one catalog per application, and one cross-application L3 with a SYS_B step whose notes mention "BeeCorp". Assert:
   - On `lite`: B's module is absent from the tree.
   - The cross-application L3 is present, its notes read "Other system", and its SYS_B lane label reads "Other system".
   - `redact` is whole-word and case-insensitive ("Beehive" is unchanged) and replaces the longest term first.
   - On `full`: nothing is hidden.
   - The leak guard fails on a temp dir containing "BeeCorp" in an HTML file, and also inside a `.xlsx` (build one with openpyxl), and passes on clean files.
- [ ] **Step 2: Run** `cd local && python -m pytest tests/test_hide_application.py -q`. It should fail with ImportError.
- [ ] **Step 3: Implement** `visibility.py`, wire it into the tree loader, the pages, the overview graphic and `build_dist.py`, and add the leak guard to `build_dist.py`.
- [ ] **Step 4: Verify with POSSE.**
  - Temporarily set `hidden_in: [lite]` on POSSE in a scratch copy of `pillars.yaml`. Use the config path option if the viewer has one; otherwise pass the copy in a test.
  - Render the lite Home, Business Processes, XAP-FIN and XAP-RPT pages, and confirm that "POSSE" and "Computronix" do not appear.
  - Run the leak guard against a small lite build if `build_dist.py` can build a subset. If it can't, say so; the full build takes about 50 minutes, so don't run it.
  - Leave the real `pillars.yaml` with POSSE visible.
  - Run `cd local && python -m pytest tests -q`.
- [ ] **Step 5: Commit** the changed files by name: `git commit -m "Viewers: hide an application per site (hidden_in) with name redaction and a leak guard"`. Update `local/README.md` with the option, in the section that describes `pillars.yaml`.

**Final execution order:** 7, 8, 9, 12, 13.

---

### Release (after Task 13 and the final review). The controller runs this, not a subagent.

The owner asked for this on 2026-11-07: "After building, commit and push to github, Set the WordPress site to hide the POSSE application. publish to all the sites, including the sftp wordpress content."

1. In `local/viewer/pillars.yaml`, set POSSE to `hidden_in: [lite]` and add the `redact` block from Task 13. The WordPress site is built only from the lite build (`dist/web-lite`, deployed by `local/wordpress/deploy_wp.py`), so `lite` is the WordPress site. Commit.
2. Run the full test suite: `cd local && python -m pytest tests -q`.
3. Push the branch `phase2-answers-facts` to `origin` (github.com/rojobot/business-process-discovery). Do not push to main.
4. Publish the full site with the `publish-static-site` skill, using a full build (about 50 minutes). Build the lite site the way that skill or `build_dist.py` documents. The leak guard from Task 13 must pass on the lite build.
5. WordPress: run `python local/wordpress/deploy_wp.py --plugin --data --pages --settings` first as a dry run and read its plan, then run it again with `--apply`. Credentials come from `.env.local`.
6. Report each step's result line. Then fetch the WordPress hub page once and confirm that "POSSE" and "Computronix" don't appear.
