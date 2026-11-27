# Microsoft Fabric reporting platform, MDM hub and Purview control (proposal)

Date: 2026-11-07. This is a proposal stated by the owner. Nothing has been built. The feed mechanisms, the Fabric capacity and tenant, how fresh the data must be, and the report owners are not decided.

## Assumption

Every application in scope sends reporting data to Microsoft Fabric, where reports, dashboards and analytics are built. The sources are Oracle Fusion Cloud, Octave EAM, UKG, Dynamics 365 (CRM and Commerce) and POSSE. Fabric is also the master data management (MDM) hub for sharing master data between applications. It holds the golden record and the cross-references for six shared domains (GL account, cost centre, employee, asset, customer, location) and publishes them to the applications that subscribe. Each domain keeps its authoring system: Oracle for GL account, cost centre and employee; Octave EAM for asset; Dynamics 365 for customer. Location is authored in Fabric (inputs TBD). The source systems stay the systems of record for transactions. Fabric sends only master data to applications, never transactions or report data. Microsoft Purview is the control layer: catalog and lineage, sensitivity labels, data loss prevention, access governance, data quality and audit (XAP-RPT-GOV). Fabric is organised as a medallion lakehouse: Bronze (raw), Silver (cleansed and conformed) and Gold (business-ready).

## Layers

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

| Layer | Holds | Form | Owner | Kept (proposal) |
|---|---|---|---|---|
| Bronze | Source extracts as delivered, append-only, with load timestamp and source batch ID | Delta tables or files in one lakehouse per source | DATA_ENG | 90 days of batches, then purged (open question 5) |
| Silver | Cleansed, deduplicated, typed records; shared dimensions; source-to-shared code mappings; history kept where needed | Delta tables in a shared Silver lakehouse | DATA_ENG | Full history (open question 5) |
| Gold | Star schemas by subject | Delta tables, plus a Direct Lake semantic model per subject | BI_DEV | Full history (open question 5) |

Layer rules:

- Only Bronze receives data from source applications.
- Only the master-data sharing flows (XAP-RPT-MDS) send data to applications, and they send certified golden master records only.
- Nothing reads Bronze except the Silver jobs.
- Reports, dashboards and analytics use only certified Gold semantic models.
- Owners: Bronze and Silver belong to `DATA_ENG`, Gold models to `BI_DEV`, and report content and sign-off to `REPORT_OWNER`. `FABRIC_ADMIN` owns capacity, workspaces and access.

Per-application data warehouses (owner, 2026-11-12). Each application will have its own data warehouse in Microsoft Fabric, for example the EAM Data Warehouse, with the appropriate MDM values shared between them. The first use is the interim Octave EAM and NetSuite integration (`XAP-NSI`): the GL control values that its journals need (business unit, GL account, department and the other segments) are integrated or mapped in the EAM Data Warehouse. Access to an application's warehouse is approved by that application's data steward, and access to the shared MDM values by the MDM data steward of their domain (`ITSM-SVM-REQ-03`). How these warehouses sit beside the Bronze, Silver and Gold layers above is not decided (open question 9).

## Roles

- `SYS_FABRIC`: the Fabric system lane.
- `SYS_PURVIEW`: the Microsoft Purview system lane.
- `FABRIC_ADMIN`: owns capacity, workspaces and access.
- `DATA_ENG`: owns Bronze and Silver.
- `BI_DEV`: builds and owns Gold models and reports.
- `REPORT_OWNER`: the business owner of a report's content, who validates and signs it off.
- `DATA_STEWARD`: owns the quality of a master-data domain and reviews new records, conflicts and rejections.
- `DATA_GOV`: the data governance lead, who runs the Purview flows.

## Feeds

Each source lands in Bronze through the mechanism below. The integration platform per connection is set by the rule below; the extract mechanisms are still candidates.

| L3 | Source | Candidate mechanism | Example content | Proposed frequency |
|---|---|---|---|---|
| BRZ-01 | Oracle Fusion Cloud | BICC extract to object storage, orchestrated by OIC and picked up by a Fabric pipeline (guide `biacc_26d`, FAR material `far-bicc`) | GL balances and journals, AP and AR invoices, purchase orders, assets, workers, payroll costing | Daily, incremental |
| BRZ-02 | Octave EAM | Database or REST extract, moved through AIS to a Fabric pipeline | Work orders, assets, maintenance history, labour and material cost, service requests | Daily |
| BRZ-03 | UKG | UKG reporting or export files, moved through AIS to a Fabric pipeline | Approved timecards, schedules, absences, labour cost allocations | Each pay period, plus daily for schedules |
| BRZ-04 | Dynamics 365 | Link to Microsoft Fabric from Dataverse (`https://learn.microsoft.com/en-us/power-apps/maker/data-platform/azure-synapse-link-view-in-fabric`) | Cases, accounts, opportunities, Commerce store transactions and statements | Near real time, as provided by the link |
| BRZ-05 | POSSE | Database extract or scheduled file export, moved through AIS to a Fabric pipeline | Permits, licences, inspections, bylaw cases, fees | Daily |

Each flow: the schedule fires, the extract runs in the source, it lands in the Bronze lakehouse with batch metadata, and row counts are checked against the source control total. On a mismatch or failure, the run is marked failed, DATA_ENG is alerted, and the gateway loops back to a rerun.

Microsoft product integrations use Azure Integration Services (AIS: API Management, Logic Apps, Service Bus, Event Grid, Data Factory). Oracle integrations use Oracle Integration Cloud (OIC). Where a connection has Oracle at one end, it uses OIC; every other connection to a Microsoft product (Fabric, Dynamics 365, Purview) uses AIS (owner, 2026-11-07). For the feeds above: Oracle to Fabric goes through BICC orchestrated by OIC; Octave EAM, UKG and POSSE to Fabric go through AIS; Dynamics 365 to Fabric uses the direct Dataverse link. For master data sent from Fabric (XAP-RPT-MDS), OIC carries it to Oracle subscribers and AIS to every other subscriber.

## Master data management

Fabric is the MDM hub. The golden records come from the Silver shared dimensions (SLV-02, with Location from SLV-06) and their cross-references (SLV-03). Sample canonical tables for the six domains, placed in the Silver lakehouse (`lh_silver`, schema `mdm`), are in [Fabric_MDM_Canonical_Model.md](./Fabric_MDM_Canonical_Model.md). There is one L3 per domain (XAP-RPT-MDS):

| L3 | Domain | Authoring system | Subscribers |
|---|---|---|---|
| MDS-01 | GL account | Oracle | TBD |
| MDS-02 | Cost centre | Oracle | TBD |
| MDS-03 | Employee | Oracle | TBD. UKG is not a subscriber: it keeps receiving workers directly from Oracle through OIC (XAP-UKG-WRK-01) (owner, 2026-11-07) |
| MDS-04 | Asset | Octave EAM | TBD |
| MDS-05 | Customer | Dynamics 365 | TBD |
| MDS-06 | Location | Fabric (SLV-06) | TBD |

Each flow: the golden record changes in Silver, the record and its cross-references are certified, a gateway checks whether any subscriber is registered, and if so the change is published through each subscriber's outbound feed. The mechanism is TBD (an API, files or a shortcut into the subscriber). Each subscriber acknowledges receipt, and a rejected record is routed to the domain's data steward.

Location (SLV-06). Fabric holds the golden Location record, the one exception to "sources are the systems of record". It is a single shared Location table in Silver: every Gold model and every report uses it, and every source's location codes are mapped to it (SLV-03). Inputs are TBD: which applications contribute locations, which attributes each one supplies, the survivorship rules and the data steward are open questions. Steps: candidate locations arrive from the inputs (TBD), they are matched to existing Location records, the data steward reviews new records and conflicts, the golden record is published to the shared table, and source-code cross-references are updated.

Candidate Location inputs, to confirm (owner, 2026-11-07): Octave EAM locations (sites, buildings, functional locations), POSSE addresses and parcels, Oracle locations (HCM work locations, ship-to and bill-to, asset locations) and Dynamics 365 store and service locations. The final inputs stay TBD (open question 6).

## Governance and control (Microsoft Purview)

Microsoft Purview is the control layer over Fabric and the shared master data (`https://learn.microsoft.com/en-us/fabric/governance/microsoft-purview-fabric`). It adds the lane `SYS_PURVIEW` and the role `DATA_GOV` (data governance lead). Purview flows sit in XAP-RPT-GOV; Fabric-side settings stay in FAB-ANA-SEC.

- GOV-01 Register and scan the Fabric workspaces in the Purview Unified Catalog, and keep lineage from source to report.
- GOV-02 Classify data and apply sensitivity labels (payroll, HR and permit-applicant personal data). Labels flow to Gold models and reports. This answers the sensitive-data part of open question 4.
- GOV-03 Apply data loss prevention policies to labelled data and handle the alerts.
- GOV-04 Govern access: approve requests for data products and master-data domains in Purview. OPS-04 routes through this flow.
- GOV-05 Monitor data quality for the golden records and the Gold models with Purview data-quality scorecards. Breaches go to the domain's data steward.
- GOV-06 Review audit logs and compliance each quarter: owner, findings and actions.

## Example reports

Each example reads Gold only.

| L3 | Report | Gold models | Bronze sources | Audience | Measures |
|---|---|---|---|---|---|
| EXM-01 | Budget vs actual by department | Finance, Assets and Maintenance, Workforce | Oracle, Octave EAM, UKG | Department heads, Finance | Budget, actual, commitments, variance and variance % by cost centre and period |
| EXM-02 | Asset maintenance cost and backlog | Assets and Maintenance, Finance | Octave EAM, Oracle | Asset managers | Maintenance cost by asset class, open work orders by age |
| EXM-03 | Labour cost and overtime | Workforce, Finance | UKG, Oracle | Managers, Payroll, HR | Hours and cost by pay code, overtime % by department |
| EXM-04 | Permit turnaround and fee revenue | Permits and Licensing, Finance | POSSE, Oracle | Planning and permitting leads | Days from application to decision, fees invoiced and collected |
| EXM-05 | Service case SLA and resulting work orders | Customer and Commerce, Assets and Maintenance | Dynamics 365, Octave EAM | Customer service, Operations | Cases within SLA %, cases that created work orders, time to close |
| EXM-06 | Commerce sales and store reconciliation | Customer and Commerce, Finance | Dynamics 365, Oracle | Commerce, Finance | Sales by store and day, statement variances |
| EXM-07 | Procurement spend analytics | Finance | Oracle | Procurement | Spend by supplier and category, contract coverage % |
| EXM-08 | Headcount, vacancies and turnover | Workforce | Oracle | HR, executives | Headcount, vacancies, turnover % |
| EXM-09 | Accounts payable aging and cash position | Finance | Oracle | Finance, Treasury | AP by aging bucket, cash balance by bank account |

Each flow: REPORT_OWNER states the measures and filters, BI_DEV builds the report on the named Gold models, REPORT_OWNER validates the figures against the source (for example the Oracle trial balance for EXM-01), the report is published in a Power BI app with row-level security, and it refreshes on the OPS-02 schedule.

## Open questions

1. Fabric capacity size and licensing, and whether the tenant is shared with Dynamics 365.
2. How fresh each report must be (daily is the proposal; Dynamics 365 can be near real time).
3. The extract mechanism for Octave EAM, UKG and POSSE, and whether BICC is licensed and allowed for Oracle.
4. Personal and sensitive data (payroll, HR, permit applicants): masking in Silver, and who may see it in Gold. Sensitivity labels and DLP in Purview (GOV-02, GOV-03) are the proposed control; the label taxonomy is open.
5. How long Bronze is kept, and whether the history in Silver and Gold is kept indefinitely.
6. Location MDM inputs (addresses decided 2026-11-10: Esri ArcGIS Address Manager owns addresses; the rest TBD): which applications send locations, which attributes, the survivorship and match rules, and the data steward. Who owns the other code mappings.
7. Named report owners for the nine examples.
8. MDM (stewards and subscribers are maintained in Microsoft Purview, owner assumption 2026-11-08; the names themselves are still to record there): the subscribing applications per domain, the outbound mechanism, data stewards per domain, and which applications other than UKG subscribe to the Employee domain (UKG keeps its direct Oracle feed, XAP-UKG-WRK-01, owner 2026-11-07).
9. Per-application data warehouses (owner, 2026-11-12): how each application's warehouse relates to the Bronze, Silver and Gold layers, which applications get one after the EAM Data Warehouse, and how the shared MDM values reach each warehouse.
