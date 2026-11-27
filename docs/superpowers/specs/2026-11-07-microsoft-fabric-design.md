# Microsoft Fabric as the reporting platform: design

Date: 2026-11-07. Status: approved 2026-11-07 (Location MDM added at review; MDM hub for data sharing between applications added the same day).

## Assumption

Every application in scope sends reporting data to Microsoft Fabric, where reports, dashboards and analytics are built. The sources are Oracle Fusion Cloud, Octave EAM, UKG, Dynamics 365 (CRM and Commerce) and POSSE. Fabric is also the master data management (MDM) hub for sharing master data between applications. It holds the golden record and the cross-references for six shared domains (GL account, cost centre, employee, asset, customer, location) and publishes them to the applications that subscribe. Each domain keeps its authoring system: Oracle for GL account, cost centre and employee; Octave EAM for asset; Dynamics 365 for customer. Location is authored in Fabric (inputs TBD). The source systems stay the systems of record for transactions. Fabric sends only master data to applications, never transactions or report data. Microsoft Purview is the control layer: catalog and lineage, sensitivity labels, data loss prevention, access governance, data quality and audit (XAP-RPT-GOV). Fabric is organised as a medallion lakehouse: Bronze (raw), Silver (cleansed and conformed) and Gold (business-ready).

This is a proposal stated by the owner on 2026-11-07. The feed mechanisms, the Fabric capacity and tenant, how fresh the data must be, and the report owners are not decided.

## Deliverables

1. **The `FABRIC` application** in `local/viewer/pillars.yaml`. Pillar `ANA` "Analytics platform", module `FAB-ANA`. Its `note` states the assumption and points to the proposal doc.
2. **The FAB-ANA catalog** (`data/collected/catalog/fab-ana.yaml`): a skeleton typed from the Microsoft Learn Fabric table of contents, with L1 to L3 titles only and `status: skeleton`. L2 areas:
   - administration and capacity
   - workspaces and deployment pipelines
   - OneLake and lakehouse, including the L3 "Implement medallion lakehouse architecture" (`https://learn.microsoft.com/en-us/fabric/onelake/onelake-medallion-lakehouse-architecture`)
   - Data Factory pipelines and dataflows
   - warehouse
   - semantic models and Direct Lake (`https://learn.microsoft.com/en-us/fabric/fundamentals/direct-lake-overview`)
   - Power BI reports, dashboards and apps
   - security and governance

   Left out, as in the D365 catalogs: developer guides, what's new, trials, troubleshooting, and the Real-Time Intelligence, Data Science and Databases workloads. `/fabric/toc.json` returns 404; find the real table of contents from the `toc_rel` meta tag of a Fabric Learn page and save it under a new `data/collected/source/fabric_web/`, as the D365 catalogs did. Each L3 cites its article through a `ref`.
3. **The XAP-RPT catalog** (`data/collected/catalog/xap-rpt.yaml`) under the XAP application, pillar `RPT` "Reporting and master data in Microsoft Fabric". Every L3 is `status: l4-draft` and `relevance: review`, with a `relevance_note` saying it is a proposal, written as in XAP-UKG. Steps cite source catalog rows in their notes and use `ref` keys for the proposal, the Learn articles and each source guide.
4. **Roles** in `data/collected/roles/oracle_roles.yaml`: `SYS_FABRIC` (system), `SYS_PURVIEW` (system), `FABRIC_ADMIN`, `DATA_ENG`, `BI_DEV`, `REPORT_OWNER` (the business owner of a report's content), `DATA_STEWARD` and `DATA_GOV` (data governance lead). Lane pools for FAB-ANA and XAP-RPT go in `lane_pools.yaml`. Existing source lanes are reused: `SYS_IT`, `SYS_UKG`, `SYS_HDL`, and the Oracle, EAM, D365 and POSSE system lanes already defined.
5. **The proposal doc** `docs/Fabric_Scope_Proposal.md`: the assumption; a layer diagram (sources → Bronze → Silver → Gold → semantic models → Power BI apps); a layer table; a feed table; the example reports table; the layer rules; and the open questions.
6. **Registration**: `discovery.yaml` catalog entries with `fit_gap` paths (`FABRIC/ANA/FAB-ANA/ANA_FAB-ANA_fit_gap.xlsx` and `XAP/RPT/XAP-RPT/RPT_XAP-RPT_fit_gap.xlsx`), and a `discovery_sources.yaml` block for FAB-ANA (application `microsoft-fabric`, allowlist `learn.microsoft.com/en-us/fabric/`). No questionnaire.
7. **A BACKLOG entry** and the XAP `note` in `pillars.yaml` extended with XAP-RPT.

## Layer rules (stated in the proposal and in the XAP-RPT header)

- Only Bronze receives data from source applications.
- Only the master-data sharing flows (XAP-RPT-MDS) send data to applications, and they send certified golden master records only.
- Nothing reads Bronze except the Silver jobs.
- Reports, dashboards and analytics use only certified Gold semantic models.
- Owners: Bronze and Silver belong to `DATA_ENG`, Gold models to `BI_DEV`, and report content and sign-off to `REPORT_OWNER`. `FABRIC_ADMIN` owns capacity, workspaces and access.

| Layer | Holds | Form | Owner | Kept (proposal) |
|---|---|---|---|---|
| Bronze | Source extracts as delivered, append-only, with load timestamp and source batch ID | Delta tables or files in one lakehouse per source | DATA_ENG | 90 days of batches, then purged (open question 5) |
| Silver | Cleansed, deduplicated, typed records; shared dimensions; source-to-shared code mappings; history kept where needed | Delta tables in a shared Silver lakehouse | DATA_ENG | Full history (open question 5) |
| Gold | Star schemas by subject | Delta tables, plus a Direct Lake semantic model per subject | BI_DEV | Full history (open question 5) |

## XAP-RPT contents

### XAP-RPT-BRZ: Bronze, landing raw data (one L3 per source)

| L3 | Source | Candidate mechanism (undecided) | Example content | Proposed frequency |
|---|---|---|---|---|
| BRZ-01 | Oracle Fusion Cloud | BICC extract to object storage, picked up by a Fabric pipeline (guide `biacc_26d`, FAR material `far-bicc`) | GL balances and journals, AP and AR invoices, purchase orders, assets, workers, payroll costing | Daily, incremental |
| BRZ-02 | Octave EAM | Database or REST extract by a Fabric pipeline | Work orders, assets, maintenance history, labour and material cost, service requests | Daily |
| BRZ-03 | UKG | UKG reporting or export files by a Fabric pipeline | Approved timecards, schedules, absences, labour cost allocations | Each pay period, plus daily for schedules |
| BRZ-04 | Dynamics 365 | Link to Microsoft Fabric from Dataverse (`https://learn.microsoft.com/en-us/power-apps/maker/data-platform/azure-synapse-link-view-in-fabric`) | Cases, accounts, opportunities, Commerce store transactions and statements | Near real time, as provided by the link |
| BRZ-05 | POSSE | Database extract or scheduled file export by a Fabric pipeline | Permits, licences, inspections, bylaw cases, fees | Daily |

Each flow: the schedule fires, the extract runs in the source, it lands in the Bronze lakehouse with batch metadata, and row counts are checked against the source control total. On a mismatch or failure, the run is marked failed, DATA_ENG is alerted, and the gateway loops back to a rerun.

### XAP-RPT-SLV: Silver, cleansing and conforming

- SLV-01 Cleanse, deduplicate and type Bronze batches.
- SLV-02 Build and maintain the shared dimensions: GL account, cost centre, asset, employee, location, customer. Oracle is the master for GL account, cost centre and employee. Octave EAM is the master for asset. Dynamics 365 is the master for customer. Location is mastered in Fabric (SLV-06).
- SLV-03 Map each source's codes to the shared dimensions (for example Octave cost codes and UKG labour categories to Oracle cost centres). Unmapped codes go to a mapping worklist owned by the data owner.
- SLV-04 Keep history for dimensions that change (slowly changing, type 2), so a value can be reported as it stood at the time.
- SLV-05 Run data-quality rules. Failing rows are quarantined and reported to the source data owner, who corrects them in the source system, never in Fabric.
- SLV-06 Maintain the Location master (MDM) in Fabric. Fabric holds the golden Location record, the one exception to "sources are the systems of record". It is a single shared Location table in Silver: every Gold model and every report uses it, and every source's location codes are mapped to it (SLV-03). Inputs are **TBD**: which applications contribute locations, which attributes each one supplies, the survivorship rules and the data steward are open questions. Steps: candidate locations arrive from the inputs (TBD), they are matched to existing Location records, the data steward reviews new records and conflicts, the golden record is published to the shared table, and source-code cross-references are updated. Candidate inputs, to confirm (owner, 2026-11-07): Octave EAM locations (sites, buildings, functional locations), POSSE addresses and parcels, Oracle locations (HCM work locations, ship-to and bill-to, asset locations) and Dynamics 365 store and service locations. The final inputs stay TBD (open question 6).

### XAP-RPT-MDS: sharing master data between applications (MDM hub)

The golden records come from the Silver shared dimensions (SLV-02, with Location from SLV-06) and their cross-references (SLV-03). There is one L3 per domain:

| L3 | Domain | Authoring system | Subscribers |
|---|---|---|---|
| MDS-01 | GL account | Oracle | TBD |
| MDS-02 | Cost centre | Oracle | TBD |
| MDS-03 | Employee | Oracle | TBD. UKG is not a subscriber: it keeps receiving workers directly from Oracle through OIC (XAP-UKG-WRK-01) (owner, 2026-11-07) |
| MDS-04 | Asset | Octave EAM | TBD |
| MDS-05 | Customer | Dynamics 365 | TBD |
| MDS-06 | Location | Fabric (SLV-06) | TBD |

Each flow: the golden record changes in Silver, the record and its cross-references are certified, a gateway checks whether any subscriber is registered, and if so the change is published through each subscriber's outbound feed. The mechanism is TBD (an API, files or a shortcut into the subscriber). Each subscriber acknowledges receipt, and a rejected record is routed to the domain's data steward.

### XAP-RPT-GLD: Gold, business-ready models

- GLD-01 Finance (GL actuals and budget, AP, AR, cash).
- GLD-02 Assets and Maintenance (work orders, asset cost, backlog).
- GLD-03 Workforce (headcount, positions, labour hours and cost).
- GLD-04 Permits and Licensing (applications, decisions, fees, inspections).
- GLD-05 Customer and Commerce (cases, SLAs, sales, store reconciliation).

Each flow: build the star schema from Silver, publish the Direct Lake semantic model, apply row-level security (by department or cost centre), have REPORT_OWNER validate it against the source control totals, and certify it.

### XAP-RPT-OPS: platform operations

- OPS-01 Set up workspaces per layer and environment (Dev, Test, Prod) and promote content through deployment pipelines.
- OPS-02 Orchestrate the nightly refresh in order: Bronze, then Silver, then Gold, then semantic model refresh.
- OPS-03 Monitor refreshes and handle failures. Reports keep showing the last good data, with a stale-data banner.
- OPS-04 Request and approve access to a workspace, app or row-level-security role.
- OPS-05 Request a new report or a change to one: REPORT_OWNER raises it, BI_DEV builds it in Dev, REPORT_OWNER accepts it in Test, then it is promoted to Prod.

### XAP-RPT-GOV: governance and control with Microsoft Purview

Microsoft Purview is the control layer over Fabric and the shared master data (`https://learn.microsoft.com/en-us/fabric/governance/microsoft-purview-fabric`). It adds the lane `SYS_PURVIEW` and the role `DATA_GOV` (data governance lead). Purview flows sit in this area; Fabric-side settings stay in FAB-ANA-SEC.

- GOV-01 Register and scan the Fabric workspaces in the Purview Unified Catalog, and keep lineage from source to report.
- GOV-02 Classify data and apply sensitivity labels (payroll, HR and permit-applicant personal data). Labels flow to Gold models and reports. This answers the sensitive-data part of open question 4.
- GOV-03 Apply data loss prevention policies to labelled data and handle the alerts.
- GOV-04 Govern access: approve requests for data products and master-data domains in Purview. OPS-04 routes through this flow.
- GOV-05 Monitor data quality for the golden records and the Gold models with Purview data-quality scorecards. Breaches go to the domain's data steward.
- GOV-06 Review audit logs and compliance each quarter: owner, findings and actions.

### XAP-RPT-EXM: example reports (each reads Gold only)

| L3 | Report | Gold models | Bronze sources | Audience |
|---|---|---|---|---|
| EXM-01 | Budget vs actual by department | Finance, Assets and Maintenance, Workforce | Oracle, Octave EAM, UKG | Department heads, Finance |
| EXM-02 | Asset maintenance cost and backlog | Assets and Maintenance, Finance | Octave EAM, Oracle | Asset managers |
| EXM-03 | Labour cost and overtime | Workforce, Finance | UKG, Oracle | Managers, Payroll, HR |
| EXM-04 | Permit turnaround and fee revenue | Permits and Licensing, Finance | POSSE, Oracle | Planning and permitting leads |
| EXM-05 | Service case SLA and resulting work orders | Customer and Commerce, Assets and Maintenance | Dynamics 365, Octave EAM | Customer service, Operations |
| EXM-06 | Commerce sales and store reconciliation | Customer and Commerce, Finance | Dynamics 365, Oracle | Commerce, Finance |
| EXM-07 | Procurement spend analytics | Finance | Oracle | Procurement |
| EXM-08 | Headcount, vacancies and turnover | Workforce | Oracle | HR, executives |
| EXM-09 | Accounts payable aging and cash position | Finance | Oracle | Finance, Treasury |

Each flow: REPORT_OWNER states the measures and filters, BI_DEV builds the report on the named Gold models, REPORT_OWNER validates the figures against the source (for example the Oracle trial balance for EXM-01), the report is published in a Power BI app with row-level security, and it refreshes on the OPS-02 schedule. The step notes name the measures (for example, EXM-01: budget, actual, commitments, variance and variance %, by cost centre and period).

## Open questions (in the proposal)

1. Fabric capacity size and licensing, and whether the tenant is shared with Dynamics 365.
2. How fresh each report must be (daily is the proposal; Dynamics 365 can be near real time).
3. The extract mechanism for Octave EAM, UKG and POSSE, and whether BICC is licensed and allowed for Oracle.
4. Personal and sensitive data (payroll, HR, permit applicants): masking in Silver, and who may see it in Gold.
5. How long Bronze is kept, and whether the history in Silver and Gold is kept indefinitely.
6. Location MDM inputs (TBD): which applications send locations, which attributes, the survivorship and match rules, and the data steward. Who owns the other code mappings.
7. Named report owners for the nine examples.
8. MDM: the subscribing applications per domain, the outbound mechanism, data stewards per domain, and which applications other than UKG subscribe to the Employee domain (UKG keeps its direct Oracle feed, XAP-UKG-WRK-01, owner 2026-11-07).

## Verification

- Load each new YAML file. Run `rexflow.py --check` on `fab-ana.yaml` and `xap-rpt.yaml` with the roles file: 0 errors.
- Every XAP-RPT step has a `ref`, every gateway branch has a label, and every `next` target exists.
- `python local/viewer/server.py --check` shows the FABRIC application and the XAP-RPT pillar.
- `run_source_discovery.py --application microsoft-fabric --module fab-ana` without `--download`. The existing `swp` allowlist failure (seen 2026-11-07) may block it; report it if so.
- Regenerate outputs for FAB-ANA and XAP-RPT (`regenerate-module-outputs`). Say which outputs were not opened.

## Out of scope

Questionnaires, L4 for FAB-ANA, Real-Time Intelligence and Data Science, building actual Fabric artefacts, and publishing the static site.
