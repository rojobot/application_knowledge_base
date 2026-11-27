# ITSM use case: the catalog as CMDB content for ITIL requests

Date: 2026-11-08. Status: approved; built 2026-11-08 (plan docs/superpowers/plans/2026-11-08-itsm-cmdb.md). Decision record: ITIL-18 in [ITIL_Decisions.md](../../ITIL_Decisions.md), which amends ITIL-04 (integration identifiers) and ITIL-16 (the ITSM boundary).

## Purpose

Show how the Business Process Hub's catalog data can serve as CMDB content that ITIL requests use. The Hub exports its
applications, modules, processes, steps, integrations and roles as configuration items (CIs) with relationships, and a
"Raise a request" pop-up on the viewer demonstrates an ITIL ticket that names the affected CI, works out its impact from
the relationships, and routes the request by type. "ITSM" stands in for the ticketing system until one is chosen.

Out of scope: a real ticketing system, storing or sending tickets, authentication, and editing CMDB data in the viewer.

## 1. CMDB export (main deliverable)

### CI classes

| Class | Source | CI ID | Example |
| --- | --- | --- | --- |
| business_application | local/viewer/pillars.yaml applications (not REX, not XAP) | `APP:<app id>` | `APP:ORACLE` Oracle Fusion Cloud |
| business_capability | pillars.yaml pillars | `CAP:<app id>/<pillar id>` | `CAP:ORACLE/ERP` |
| application_module | pillars.yaml modules registered in discovery | `MOD:<module id>` | `MOD:GLG` |
| business_process | catalog L3 processes (node_type process) | `PRC:<process id>` | `PRC:GLG-JRN-01` |
| process_step | catalog L4 steps | `STP:<process id>/<step id>` | `STP:GLG-JRN-01/S03` |
| integration | local/viewer/app_connections.yaml connections | `INT:<catalog>/<from>-<to>-<n>` | `INT:XAP-EAM/EAM-ORACLE-1` |
| integration_service | app_connections.yaml hubs | `SVC:<hub id>` | `SVC:OIC` |
| role | data/collected/roles/oracle_roles.yaml and lane_pools.yaml | `ROLE:<role id>` | `ROLE:AR_SPEC` |
| support_group | local/viewer/itsm_requests.yaml assignment groups | `GRP:<group id>` | `GRP:DEVOPS` |

IDs are a class prefix plus the ITIL-04 identifier (or the catalog's frozen ID for steps), so a CI keeps its ID across publishes. The cross-application processes
(XAP modules) are exported as application_module and business_process CIs like any other module.

### CI attributes

Every CI: `ci_id`, `class`, `name`, `parent` (CI ID or empty), `status` (catalog status for processes, otherwise
`active`), `owner_role` (process primary_role, step lane, else empty), `support_group` (GRP ID from the module's or
application's routing in itsm_requests.yaml), `source` (catalog file and page reference where one exists), `url` (the
Hub page for the CI).

### Relationships

| Type | From → To |
| --- | --- |
| contains | application → capability → module → process → step |
| performed_by | process → role (primary_role), step → role (lane) |
| integrates_with | application → integration → application (integration `to: ALL` ends at the integration) |
| runs_through | integration → integration_service (OIC or AIS; none for `direct`) |
| modelled_in | integration → business_process CIs of its XAP catalog module |
| governed_by | FABRIC application → PURVIEW (as in the overview graphic) |
| supported_by | application → support_group |

### Outputs

- `data/cmdb/index.json` (every CI that is not a process or step, and the relationships between them; `{build, modules: {<module>: {file, cis}}, cis, relationships}`) and `data/cmdb/<module>.json` (`{build, module, cis, relationships}`) in both sites. A single data/cmdb.json measured 39.7 MB at planning (87,491 CIs, 174,877 relationships), so the pop-up loads the index and one module part (Risks).
- `cmdb_cis.csv` and `cmdb_relationships.csv` (same columns as above, UTF-8 with header) in `dist/web/output/cmdb/` and
  `dist/web-lite/output/cmdb/`, ready for a generic CMDB import.
- Hidden applications follow the site's Visibility (pillars.yaml `hidden_in`): on the lite site POSSE and every CI that
  descends from it, its integrations and their relationships are left out, and the leak guard covers the new files.

### Builder

`local/viewer/cmdb.py`, pure functions: `build_cmdb(pillar_apps, catalogs, roles, connections, routing, visibility)
-> {cis, relationships}` and `write_cmdb(cmdb, out_dir)`. Called by export_static.py in full builds; a UI-only refresh
rebuilds it from the site's own tree.json plus the YAML sources, like app_overview.json.

## 2. "Raise a request" pop-up (the use case)

### Entry points

- A "Raise a request" button on each process (processes.html / process.html), which sets the affected CI to `PRC:<id>`.
- A small request icon on each step row, which sets the affected CI to `STP:<process id>/<step id>`.

### Form

1. Location (filled in, read-only): application, capability, module, area, process ID and name, step (when chosen), Hub
   link, build.
2. Request type: Incident, Problem, Change, Service request / question.
3. Fields by type (all defined in itsm_requests.yaml):
   - Incident: short description, impact (1 High, 2 Medium, 3 Low), urgency (same scale), what happened, error text,
     environment (Production, Test, Development).
   - Problem: short description, related incident numbers, frequency, workaround in place (yes / no + text).
   - Change: short description, change type (Standard, Normal, Emergency), reason, risk (Low, Medium, High), test plan,
     rollback plan, requested date.
   - Service request: short description, category (Access, Training, Data, Information), details.
4. "Create sample ticket".

### Sample ticket (preview only)

- Number `ITSM-<INC|PRB|CHG|REQ>-<7 digits>` (random, labelled "sample").
- Type, state New, priority from the impact × urgency matrix (P1 to P4; change and service request default to P3 unless
  the change type is Emergency, which is P1).
- Affected CI with its path, and **impact analysis**: CIs reached from the affected CI by integrates_with, runs_through,
  modelled_in and performed_by (one hop from the process or step and from its module), grouped by class.
- Assignment group from the CI's support_group and the request type's routing.
- Routing path by type:
  - Incident: ITSM Service Desk → application support group → resolve → close.
  - Problem: Problem Management → root cause → known error → change if needed.
  - Change: Change Enablement → Azure Boards work item → branch and pull request (review) → pipeline build and test →
    release approval gate (CAB for Normal, ECAB for Emergency, pre-approved for Standard) → deploy → post-implementation
    review → close.
  - Service request: Service Desk fulfilment queue, or the process owner (owner_role) for questions.
- Captured fields, requester (left blank: "signed-in user" in a real system), created time.
- Buttons: Copy (text), Download JSON, Close. Nothing is stored or sent.

### Files

- `local/viewer/itsm_requests.yaml`: request types, fields, priority matrix, support groups, routing per type, and
  module/application to support-group mapping (default group per application).
- `data/itsm.json` (exported from the YAML) and `data/cmdb/index.json` plus `data/cmdb/<module>.json`.
- `local/viewer/web/static/itsm.js` (pop-up and ticket), loaded by processes.html and process.html; styles reuse the
  existing card, pill and form styles.
- The WordPress plugin carries itsm.js like the other static scripts.

## 3. ITSM application catalog

- pillars.yaml: new application `ITSM` (name "ITSM (ticketing system)"), pillar `SVM` Service Management, module
  `ITSM-SVM`, registered in discovery.yaml, lane_pools.yaml and capabilities-data.js like other modules.
- `data/collected/catalog/itsm-svm.yaml`, L3 processes with L4 step flows, areas:
  - INT Request intake and triage (raise from the Hub, classify, prioritise, assign).
  - INC Incident and problem (diagnose, workaround, resolve, close; problem: root cause, known error).
  - CHG Change enablement with Azure DevOps (Boards work item, assessment by change type, pull request, pipeline,
    release gate, deploy, review, close).
  - REQ Service request fulfilment (access, training, data, questions to the process owner).
  - CMDB CMDB maintenance (the catalog is the source; export on publish; import into the ITSM; reconcile).
- New roles in lane_pools.yaml: SERVICE_DESK, SUPPORT_ANALYST, PROBLEM_MGR, CHANGE_MGR, DEVOPS_ENG, PROCESS_OWNER.
- app_connections.yaml: ITSM in the back office tier; connection ITSM → ALL via AIS ("Tickets reference CMDB CIs",
  catalog ITSM-SVM). Azure DevOps appears only in the Change routing text, not as an application box.

## Testing

- cmdb.py: CI IDs unique and stable; every relationship's ends exist; contains forms a tree; every step has a parent
  process; lite build has no CI under a hidden application and no hidden term in the CSV/JSON (leak guard).
- itsm_requests.yaml: every request type has fields and routing; the priority matrix covers all 9 impact × urgency
  pairs; every support group referenced exists; every application has a default group.
- itsm-svm.yaml passes `rexflow.py --check`; each request type's routing names an L3 process in itsm-svm.yaml.
- itsm.js: node test with a fake page (as in test_map_page.py): process and step entry points set the right CI, the
  form shows the type's fields, the ticket shows priority, assignment group, routing and impact CIs.
- Export: data/cmdb/index.json, data/cmdb/<module>.json, data/itsm.json and the two CSVs exist in both sites; UI-only refresh writes them too.

## Risks

- Size: about 13,000 processes and their steps would make one cmdb.json 39.7 MB (measured). Resolved by the split: the
  pop-up loads data/cmdb/index.json and one data/cmdb/<module>.json when it opens.
- Owner and support-group data are thin today (roles are process lanes, not people); groups are defaults per
  application until owners are assigned.
