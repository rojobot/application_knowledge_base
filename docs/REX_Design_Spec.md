# REX design spec

Status: draft for review. Date: 2026-10-08. Updated 2026-10-17 for the applications and pillars now registered, the pages the viewer serves, the answer history and scope change log, and cross-application processes. Updated 2026-11-12 for legacy applications and the interim Octave EAM and NetSuite entry.

REX (Retrieval EXpert) turns vendor guides into a cited process catalog, then keeps the scope, answers, roles, and test evidence for an ERP release. This spec describes the product as it works on the local viewer and the rules already decided for releases and configuration items. It does not replace the generator manual in [local/README.md](../local/README.md) or the server phase designs under `server/docs/superpowers/specs/`.

## 1. Goal

Give the discovery team one place to see what an application does, what the business has taken into the program, which job role owns each process, and what evidence exists for a release. Every process claim cites a vendor source. REX records which modules and functionality are in production and which are on a future release. It does not install software, and it does not run incident, problem, or request management.

## 2. Decisions already made

| Topic | Choice | Where |
|---|---|---|
| Compliance target | ITIL 4 practices in the ITIL backlog. ISO/IEC 20000 is out of scope | [ITIL_Decisions.md](./ITIL_Decisions.md) ITIL-01 |
| Practice owners | RACI approved. Owner names are not assigned yet | ITIL-02 |
| Release identity | A release is one or more scope lines: `{application}-{pillar}-{module}-{vendor release}-{scope number}`, for example `OFC-HCM-PYC-26D-1` | ITIL-03. The register file exists and is empty. Exit criteria are not accepted |
| Configuration items | Application, pillar, module, business process, release, and job role have identifiers in REX. Environment and licence entitlement do not. Integrations get an identifier from `app_connections.yaml` (ITIL-18) | ITIL-04, accepted; amended by ITIL-18 |
| CMDB and ITSM | REX exports the catalog as CMDB content (CIs and relationships) for a separate ITSM tool, and the Hub shows a sample ITIL ticket raised from a process or step. REX runs no CMDB and no ITSM workflow | ITIL-18, direction 2026-11-08; [spec](./superpowers/specs/2026-11-08-itsm-cmdb-design.md) |
| Service catalogue | The catalogs are the structure. A service uses the existing application, pillar, module, area, and process ids. A service that crosses modules is a named list of those process ids | Discussed for ITIL-05. The task is not closed |
| Scope flag | `in_scope` means the process is in the program. It does not assign the process to a release | ITIL-03 |
| Answers | A save on the module workbook overwrites the answer row. The Questions and answers page (`/qa`) shows every answer received in the order received and adds a new one. A user id waits until sign-in exists | [REX_BACKLOG.md](./archive/REX_BACKLOG.md) item 12, closed 2026-10-14 |
| Application scope | Recorded as decisions A4 (POSSE is the system of record for planning, permitting, licensing and bylaw), A5 (UKG owns time, scheduling and absence) and A6 (Oracle performs procurement and payables; Octave keeps work orders) | [BACKLOG.md](./BACKLOG.md) |
| Legacy applications | An application being replaced is marked `legacy` in `pillars.yaml`, and its processes are mapped step by step to the processes that replace them (`replaced_by`, `maps_to`) | Owner, 2026-11-11; section 4.1 |
| Local access | The viewer binds to `127.0.0.1`. `--admin` may change scope and upload files. The server design adds `viewer`, `editor`, and `admin` | [server migration overview](../server/docs/superpowers/specs/2026-10-07-server-migration-overview.md) |
| Confidential data | Answers, facts, prefill, source files, policy, reviews, uploads, and generated office documents stay off git | Root [README.md](../README.md) |

## 3. Users

| Person | What they do in REX |
|---|---|
| Discovery analyst | Reads processes, maps, sources, questions, and roles. Captures answers where the module workbook allows it |
| Scope owner | With `--admin`, sets in-scope at module, area, process, and step |
| Release owner | Will assign scope lines and mark the production version. Not built |
| Reader | Sees the same pages without changing scope or uploading |

No login exists on the local viewer. "Who" is not recorded on a scope change.

## 4. Information model

### 4.1 Catalog hierarchy

The catalog YAML is the source of truth for what the vendor documents. `local/viewer/pillars.yaml` places modules under an application and a pillar.

| Level | Id example | Store |
|---|---|---|
| Application | `OFC`, `EAM`, `UKG`, `D365`, `POSSE`, `XAP` (cross-application), `REX` | `pillars.yaml` |
| Pillar | Oracle: `ERP`, `SCM`, `HCM`, `PSR`, `XCT`. Others: `AMO` (EAM), `WFM` (UKG), `CRM` and `COM` (D365), `PPLB` (POSSE), `PEP` (XAP), `BPR` (REX) | `pillars.yaml` |
| Module | `I2P` | `data/collected/catalog/<id>.yaml`, registered in `data/collected/discovery.yaml` |
| Area (L2) | `I2P-INV` | That catalog |
| Process (L3) | `I2P-BAL-01` | That catalog |
| Step (L4) | Step id under the process | That catalog, when the process has steps |

A module in `discovery.yaml` but missing from `pillars.yaml` appears as Unassigned. An application with `status: planned` and no catalogs is a placeholder (today, for example, ArcGIS, PPM, Azure DevOps, Entra ID, the public-site placeholder applications, Basware and PeopleSoft Financials). Octave EAM has the `ATN-EAM` catalog, UKG a skeleton (`UKG-WFM`, from public help titles), POSSE `POS-PLS`, and Dynamics 365 skeleton catalogs for its CRM and Commerce modules. A module is not given a second home to hide a pillar conflict.

A catalog that is not an Oracle guide takes an application prefix (`ATN-EAM`, `POS-PLS`, `UKG-WFM`, `XAP-EAM`); Oracle catalog ids are not changed.

#### Cross-application processes

The `XAP` application holds business processes that run across more than one application. Its first catalog, `XAP-EAM` (pillar `PEP`), models two options for Octave EAM work-order procurement and payables with Oracle (`XAP-EAM-OPA-01`, `XAP-EAM-OPB-01`). Lanes name each application's system (`SYS_EAM`, `SYS_IT` for Oracle Integration Cloud, `SYS_PO`, `SYS_AP`) beside the human roles, and each step cites the catalog ids of the functions it calls. These flows are design proposals, not vendor documentation. They are the first work toward DGM-06; showing hand-overs on the overview diagrams (DGM-07) is not built.

`XAP-NSI` (pillar `INT`, 2026-11-11) is an interim entry: Octave EAM goes live before Oracle and is integrated with the legacy NetSuite through Azure Integration Services. Decided by the owner: NetSuite is the master of the blanket purchase order and its controls; Octave sends the release to the vendor and NetSuite does not record it; a copy of the paid voucher is loaded into Octave for the work order cost (2026-11-11). Journals go to the NetSuite general ledger, and the GL control values they need (business unit, GL account, department and the other segments) are integrated or mapped in the EAM Data Warehouse; each application has its own data warehouse in Microsoft Fabric, with the MDM values shared (owner, 2026-11-12). Each interim process names the Oracle-era process that replaces it, as a legacy process does. Project `PRJ-27-006` "Interim EAM–NetSuite integration" covers `XAP-NSI` and `NS-PRO`.

#### Legacy applications

An application being replaced carries `legacy: {replaced_by: [...]}` in `pillars.yaml` (owner, 2026-11-11): NetSuite, Basware, PeopleSoft Financials and PeopleSoft HCM. Its processes are cataloged as they run today and mapped to the processes that replace them: `replaced_by` on an L3 names the replacement L3s, and `maps_to` on an L4 step names the replacement steps (`<process ID>/<step ID>`; an empty list means no equivalent, a missing key means not mapped yet). The viewer lists legacy applications last, marks them Legacy, and shows the step map on both the legacy and the replacement process. Catalogs: `NS-PRO` (NetSuite procurement with Basware, mapped to `XAP-EAM` Options A and B) and ten PeopleSoft HCM 9.2 catalogs (`PS-HR`, `PS-ESS`, `PS-PAY`, `PS-BEN`, `PS-ABS`, `PS-TL`, `PS-REC`, `PS-EPF`, `PS-CMP`, `PS-LRN`; pillar `PSH`, 2026-11-12). The PeopleSoft catalogs are drafted from the public PeopleSoft HCM 9.2 PeopleBooks, not from the business's configuration, and map to Oracle HCM (`GHR`, `PYC`, `PCS`, `BEN`, `REC`, `PRF`, `CMP`, `LRN`); time and absence map to UKG (`UKG-WFM`, `XAP-UKG`) under decision A5 (owner, 2026-11-12). Basware has no catalog of its own (its steps are in `NS-PRO-INV-01`), and PeopleSoft Financials is not mapped yet.

Only entries with `node_type: process` generate L4 flow artifacts. Inquiry, report, and reference entries stay in the catalog and the fit-gap workbook.

### 4.2 Program scope

`local/viewer/process_flags.yaml` holds level-3 flags `in_scope` and `admin_only`, and `steps_out` for level-4 steps taken out of scope. A process with no flag is out of scope. A step is in scope when its process is in scope and the step is not in `steps_out`. Module and area checkboxes set every process underneath them.

`admin_only` hides a process from a non-administrator. The In scope only control is shared by the Processes and Roles pages (`localStorage` key `scopeOnly`).

### 4.3 Release

The register file is `local/viewer/releases.yaml`. It is empty: no scope number has been assigned, and the viewer does not create lines. The rule is decided.

- A **scope line** is `{application}-{pillar}-{module}-{vendor release}-{scope number}`. Example: `OFC-HCM-PYC-26D-1`.
- REX assigns the scope number. It is the next integer for that application, pillar, module, and vendor release, starting at 1. People do not type it.
- A **release** is one or more scope lines. Lines from different modules may share a release (`OFC-HCM-PYC-26D-1` and `OFC-HCM-GHR-26D-1`).
- Each scope line lists the level-3 processes in that wave, and the level-4 steps that are not in `steps_out`.
- Each application has one **production version**: the release whose scope lines are in production. A scope line that appears only on another release is a future release. For one module and vendor release, a higher scope number than the production line is future functionality; the production number and any lower number stay in production.
- Moving the production version to a later release is how the next modules and functionality are recorded as live. REX does not deploy the application.
- Oracle's baseline is Fusion Cloud 26D. No scope number has been assigned. In-scope processes that are not on a scope line are unassigned, not in production.

### 4.4 Roles, questions, tests

| Record | Rule |
|---|---|
| Job role | Key and name in `data/collected/roles/oracle_roles.yaml`. A process names one `primary_role`. `kind: role` is a job role. The Roles page groups by application, then role |
| Question | Lives in a questionnaire YAML. It links to one or more catalog processes or areas. The same question may show under more than one module |
| Answer | Today, one row per question in `data/collected/answers/<PREFIX>_answers.xlsx`. A viewer save overwrites BA input columns and keeps a timestamped backup. Planned: append a new answer, never delete, stamp the time received |
| Shared fact | `data/collected/facts/shared_facts.yaml`. A confirmed change marks dependent answers Stale on the next pipeline run. The viewer does not compute staleness |
| Test script | `dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/*_test_scripts.yaml`. A drafted script is not evidence that a test ran |

### 4.5 Sources

Each process cites the guide and page it came from. The viewer opens the downloaded PDF at that page when the file exists, and links to the vendor page either way. Source discovery compares configured vendor URLs with local files and does not replace a file unless someone approves a download.

## 5. What is built

### 5.1 Generator (`rexflow`)

From a catalog and the shared role file, `local/generator/rexflow.py` checks ids, roles, and flow structure, then writes the fit-gap workbook, BPMN, ArchiMate, Mermaid review, and Visio output. `local/generator/run_discovery.py` runs facts, questionnaires, answer workbooks, and reports from `data/collected/discovery.yaml`.

### 5.2 Local viewer

`python local/viewer/server.py` serves this machine only, at `http://127.0.0.1:8765/`.

| Page | Behaviour |
|---|---|
| Processes (`/`) | Application, pillar, module, area, process. The detail shows the map, steps, sources, questions, and answers. In-scope checkboxes at module, area, process, and step. Administrators edit them |
| Roles (`/roles`) | Application, then role. The role opens a table: Process ID (fixed 25 characters, link to that process), Description, Pillar. Rows sort by process id. A role that spans pillars is one row in the tree; the pillar is a column. In scope only hides out-of-scope processes and hides a role that has none left |
| Test scripts (`/tests`) | Application, pillar, module, process, script |
| Releases (`/releases`) | The release register. Shows each application's production version (unset until one release is marked), any scope lines, and in-scope processes that are on no line. Does not assign a scope number |
| Questions and answers (`/qa`) | Questions grouped by application, pillar and module. Shows every answer received for a question, in the order received |
| Maps (`/maps`) and Tiles (`/tiles`) | Served by the viewer; not described in this spec yet |
| Uploads (`/uploads`) | Administrators store a file in `data/uploaded/inbox/` (25 MB, allowed types only). A file may name a process and a label. The process then lists that file as a custom version. The file is not turned into steps |
| About (`/about`) | What REX is for |

Reload re-reads catalogs, questionnaires, answers, flags, and test scripts.

### 5.3 Server

`server/` is the multi-user design: FastAPI, Postgres, sign-in, catalog sync from YAML, answers and facts in the database with a history row on change. It is not the system of record yet. Excel and YAML remain the stores the local viewer and the generator use.

## 6. Specified, not built

These follow the decisions in section 2. They are not authorized by this spec until the matching backlog item is accepted.

| Item | Behaviour |
|---|---|
| Release register | The empty register and the Releases page are built. Still to do: create a release as one or more scope lines, assign the next scope number, and mark one release per application as the production version. Exit criteria are not accepted |
| Evidence pack | For one release, list its scope lines, production or future, processes with no test script, unanswered questions, processes with no primary role, and the source citation where one exists. List in-scope processes that are on no scope line as unassigned |
| Service list | Named services for a release, each citing existing process ids. No new hierarchy |
| Change record | Partly built: a scope edit appends the previous value, the new value, when, and why to `local/viewer/scope_changes.jsonl`, with `approved_by` set to the signed-in user in hosted mode (`ERP_VIEWER_AUTH=proxy`), otherwise to the name sent with the change or "unknown". Administrators can read the log through `/api/scope-changes`. Not built: a viewer page for the log |
| Test status | Separate drafted, reviewed, and executed. A drafted script is not a passed test |

## 7. Out of scope

- Installing or configuring Oracle, Octave, UKG, Dynamics 365, or POSSE.
- Running a CMDB, an SLA engine, or incident, problem, request, and event workflows. REX supplies CMDB content and a sample ticket only (ITIL-18).
- ISO/IEC 20000 certification.
- Inventing integration ids, environment names, licence entitlements, or practice-owner names.
- Replacing an original catalog process, an original answer, or a vendor source file when a new version or a custom version is accepted.

## 8. Integrity rules

- Catalog ids, once issued, stay stable. Question ids follow the same rule after a questionnaire has been shown to the business.
- A statement about vendor behaviour cites a guide, a page, or another recorded source. Silence in the source stays a gap.
- Generated files are rebuilt from the catalog. Hand edits to generated workbooks are not the source of truth.
- Privileged answer and fact content stays on the machine and out of git.
