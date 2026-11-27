# ITIL decisions

Records for [ITIL_Backlog.md](./archive/ITIL_Backlog.md) (open items in [BACKLOG.md](./BACKLOG.md)). A row here is the completion evidence for that task. Nothing in this file changes catalogs, scope flags, or access.

## ITIL-01 Compliance target

**Status:** Decided, 2026-10-08, by starting this backlog.

The ERP program uses the ITIL 4 practices named in the backlog: governance of this work, release management, service configuration management, service catalogue management, change enablement, service validation and testing, continual improvement, supplier management, knowledge management, information security management, risk management, deployment management, organizational change management, and service level management.

Incident management, problem management, service request management, and monitoring and event management are acknowledged and then limited by ITIL-16. They are not practices REX will implement.

ISO/IEC 20000 is out of scope. Certification of the program or of REX is not a goal. Re-open this only by an explicit later decision.

## ITIL-02 Practice owners

**Status:** Approved, 2026-10-08. The RACI below is the assignment. No person is named in the project record, so the owner column stays "Not named" until the business assigns someone. Those names can be filled in later without reopening this decision.

| Practice | Accountable owner | Responsible for the REX record |
|---|---|---|
| Change enablement | Not named | Scope flags and, later, the change log |
| Release management | Not named | The release record below and the evidence pack |
| Service configuration management | Not named | The CI-type table below |
| Knowledge management | Not named | Questionnaires, answers, shared facts, source citations |
| Information security management | Not named | REX access, classification, and the SoD handoff in REX backlog item 11 |
| Service validation and testing | Not named | Test scripts and the tested / reviewed / executed distinction |

One person may hold more than one row. ITIL-04, ITIL-06, ITIL-11, and ITIL-12 may proceed against this RACI. The owner of each practice is whoever later fills that row.

## ITIL-03 Release record

**Status:** In progress, 2026-10-15. The identifier rule was decided on 2026-10-08. The register file is `local/viewer/releases.yaml` and the Releases page reads it. The file is empty: no scope number has been assigned, and the exit criteria below are not accepted. The page does not create scope lines.

A release exists so modules and functionality can be deployed over time. REX records which scope is in each wave. It does not install software.

**Identifier.** A release is one or more scope lines. A scope line is `{application}-{pillar}-{module}-{vendor release}-{scope number}`.

| Part | Who sets it | Example |
|---|---|---|
| Application | The application id in `pillars.yaml` | `OFC` |
| Pillar | The pillar id that contains the module | `HCM` |
| Module | The catalog module id | `PYC` |
| Vendor release | The release number of that application | `26D` |
| Scope number | The next integer REX assigns for that application, pillar, module, and vendor release, starting at 1 | `1` |

Example scope line: `OFC-HCM-PYC-26D-1`. The scope number is not chosen by hand. Another wave of functionality for Payroll on 26D is `OFC-HCM-PYC-26D-2`. The same module on a later vendor release starts again at 1 (`OFC-HCM-PYC-27A-1`). A release can combine lines from more than one module, for example `OFC-HCM-PYC-26D-1` and `OFC-HCM-GHR-26D-1`. There is no single id of the form `OFC-26D-1`.

Pillar and module ids come from `pillars.yaml`. A module listed under the wrong pillar is not given a second scope line to hide the conflict.

**Scope of a release.** Each scope line carries that module's functionality for that wave (level-3 processes, and level-4 steps that are not listed in `steps_out`). The existing `in_scope` flag stays the program decision, "this process is in the program." It does not by itself put a process on a scope line. Assignment to a scope line is separate.

**Production version.** Each application has one production version: the release whose scope lines are in production. Any scope line that is only on another release is a future release. For one module and vendor release, a higher scope number than the one in the production version is future functionality; the production scope number and lower ones stay in production.

Moving the production version to a later release is how the next modules and functionality go live.

**Not assigned yet.** Oracle's current baseline is Fusion Cloud 26D (decision of 2026-10-03). No scope number has been issued, so there is no production version and no future release populated from the flags file. Six modules remain flagged in scope without a business decision: CDP, PZN, PFF, RMC, CRV, PRI. They are not placed in a release by this decision.

**Exit criteria.** Still proposed, not accepted.

1. A release is one or more scope lines, each matching `{application}-{pillar}-{module}-{vendor release}-{scope number}`, and each line lists the process ids in that wave.
2. The production version for each application is either unset or one existing release of that application. Scope lines on that release are in production. Scope lines only on another release are future.
3. The evidence pack from ITIL-08 is for one release id and lists gaps rather than hiding them.
4. In-scope processes that are not assigned to any release are reported as unassigned, not treated as in production.

## ITIL-04 Configuration items

**Status:** Accepted, 2026-10-08. No CMDB is created. Integration, environment, and licence entitlement stay without an identifier until a later task supplies one. Job role is included as a CI. **Amended 2026-11-08 by ITIL-18:** the catalog is exported as CMDB content (CIs and relationships) for a separate ITSM tool; integrations get an identifier derived from the owner-approved connections in `local/viewer/app_connections.yaml`; environment and licence entitlement still have none.

| CI type | Identifier | System of record | Notes |
|---|---|---|---|
| Application | `pillars.yaml` `applications[].id` (`OFC`, `EAM`, `UKG`, `D365`, `POSSE`) | `local/viewer/pillars.yaml` | Planned applications have no catalogs |
| Pillar | `pillars.yaml` `pillars[].id` (`ERP`, `SCM`, `HCM`, `PSR`, `XCT`) | `local/viewer/pillars.yaml` | Not in the original proposed list. It is a real grouping, so it is included |
| Module | Catalog guide id, for example `C2C` | Catalog YAML in `data/collected/catalog/`, registered in `data/collected/discovery.yaml`, placed under a pillar in `pillars.yaml` | A module in `discovery.yaml` but missing from `pillars.yaml` is unassigned in the viewer. That is a conflict to resolve, not a second identifier |
| Business process | Level-3 process id, for example `I2P-BAL-01` | The module catalog | Area (level 2) is a grouping inside the catalog, not a separate CI type in this table |
| Integration | None | None in REX | Octave interfaces are assumed on Oracle Integration Cloud (decision of 2026-10-04). No integration id exists. Do not invent one |
| Environment | None | None in the project record | Left blank for ITIL-14. The production version in ITIL-03 is which release is live, not a named environment. Do not invent environment names |
| Release | One or more scope lines: `{application}-{pillar}-{module}-{vendor release}-{scope number}`, for example `OFC-HCM-PYC-26D-1` | `local/viewer/releases.yaml` (empty; ITIL-03) | One production version per application. A scope line only on another release is a future release |
| Licence entitlement | None | Not a register. SKU detail has been used as an input to HCM scope | Mapping entitlements to modules is REX backlog item 2 and is not built |
| Job role | Role key in `data/collected/roles/oracle_roles.yaml` | That file, referenced as `primary_role` on a process | Not one of the six proposed types. Included so the owner can accept or exclude it. A role is not a process CI |

## ITIL-06 Scope change rule

**Status:** Rule written and the change log built (2026-10-14). The task is not done: the viewer's checkboxes do not yet ask for a reason or an approver, and there is no traced example from a real scope edit.

**What counts as a change.** Any change to `in_scope` or `admin_only` at module, area, process, or step level made through the viewer. Saving a value that is already set is not a change and is not logged.

**What is recorded.** One line per process or step that really changed, appended to `local/viewer/scope_changes.jsonl`. The file is never rewritten.

| Field | Meaning |
|---|---|
| `ts` | When, local time to the second with the UTC offset, for example `2026-10-14T09:30:12-04:00` |
| `level` | `module`, `area`, `process`, or `step`: the level the administrator acted on |
| `id`, `process` | What changed (`C2C-BIL-01` or `C2C-BIL-01/S02`) and its process |
| `field` | `in_scope` or `admin_only` |
| `previous`, `new` | The value before and after |
| `reason` | Why, free text up to 300 characters. Empty when none was given |
| `approved_by` | Who approved it, free text up to 300 characters. `unknown` when none was given |
| `batch` | Shared by every line written by one module or area action |

**Who.** The local viewer has no sign-in, so `approved_by` is whatever the administrator supplies. It is not verified. The multi-user server audit (REX backlog item 7) replaces it when sign-in exists.

**Past edits.** Everything before the log started, including every flag now in `process_flags.yaml`, has no record. Those edits stay marked as unknown. The log does not back-fill them.

**How to supply a reason and an approver.** Add `reason` and `approved_by` to the body of `POST /api/flags/<process>`, `/api/area-flags/<area>` or `/api/module-flags/<module>`. Read the log with `GET /api/scope-changes?process=<id>&limit=<n>` (administrator view only).

**If the log cannot be written.** The flags file is saved first, then the log. If the log write fails, the response says the scope was changed but not logged. Nothing is hidden.

**Open.** The scope checkboxes in the viewer send no reason or approver yet, so a change made there is logged with `approved_by: unknown` and no reason. Decide whether to prompt for both on every change, or only on module and area changes.

## ITIL-16 ITSM boundary

**Status:** Boundary decided by the backlog's out-of-scope section. The business tool name is still a gap, so the task is not done.

Incident, problem, service request, and event management are not built in REX. The project record does not name the business system that owns them. A later link from an incident to a catalog process id is not requested. No ITSM workflow is added unless a later decision says so.

**Amended 2026-11-08 by ITIL-18:** the owner asked for that link as a use case. REX still runs no incident, problem, request or event workflow; it supplies CMDB content and a sample ticket that references a catalog CI. The ticketing system is called "ITSM" until it is named.

## ITIL-18 Catalog as CMDB content for ITIL requests

**Status:** Direction from the owner, 2026-11-08 ("This is essentially a use case for how the data could be used, as content in CMDB used by ITIL requests"). Design: [superpowers/specs/2026-11-08-itsm-cmdb-design.md](./superpowers/specs/2026-11-08-itsm-cmdb-design.md). Built 2026-11-08: local/viewer/cmdb.py and itsm_requests.py, web/static/itsm.js, catalog ITSM-SVM. One data/cmdb.json measured 39.7 MB, so the CMDB is published as data/cmdb/index.json plus one data/cmdb/<module>.json per module (largest about 2.3 MB); the CSV files hold everything.

The collected catalog is the source for configuration items (CIs) in a CMDB that a separate ITSM tool owns. REX exports the CIs and their relationships on every publish; it does not run the CMDB or any ITSM workflow.

| CI class | Identifier (prefix + existing id) | Source |
|---|---|---|
| Business application | `APP:` + `pillars.yaml` application id | `local/viewer/pillars.yaml` |
| Business capability | `CAP:` + application id / pillar id | `pillars.yaml` |
| Application module | `MOD:` + catalog guide id | catalog YAML, `discovery.yaml` |
| Business process | `PRC:` + level-3 process id (ITIL-04 identifier) | module catalog |
| Process step | `STP:` + process id / step id | module catalog (L4) |
| Integration | `INT:` + XAP catalog / from-to-sequence | `local/viewer/app_connections.yaml` (owner-approved connections, 2026-11-07) |
| Integration service | `SVC:OIC`, `SVC:AIS` | `app_connections.yaml` hubs |
| Job role | `ROLE:` + role key (ITIL-04) | `data/collected/roles/` |
| Support group | `GRP:` + group id | `local/viewer/itsm_requests.yaml` (defaults until owners are named) |

Relationships: contains, performed_by, integrates_with, runs_through, modelled_in, governed_by, supported_by, and authenticated_by (added by ISC-01). Outputs: `data/cmdb/index.json`, `data/cmdb/<module>.json`, `data/itsm.json` and `output/cmdb/cmdb_cis.csv` and `cmdb_relationships.csv` for import. A hidden application (pillars.yaml `hidden_in`) is left out of that site's CMDB, like everywhere else.

The use case shown in the Hub: "Raise a request" on a process or step opens a sample ITIL ticket (Incident, Problem, Change, Service request) that names the affected CI, lists the impacted CIs from the relationships, sets priority from impact and urgency, and shows the routing: support for incidents and problems, Azure DevOps practices (Boards work item, pull request, pipeline, release gate) for changes, the fulfilment queue or process owner for requests. The ticket is a preview only: nothing is stored or sent. The ITIL processes themselves are cataloged as application ITSM, module ITSM-SVM.

**Access requests (owner, 2026-11-11 and 2026-11-12).** Two service request processes were added to ITSM-SVM, both design only and unreviewed:

- **ITSM-SVM-REQ-03 Request access to data or reports in Microsoft Fabric** (2026-11-11). The manager confirms the business need, then the data owner approves: the report owner, or the domain's data steward as recorded in Purview. Access is granted only by adding the user to an Entra security group mapped to the Fabric role; nothing is granted directly in Fabric. Data labelled Confidential or higher gets an end date and a periodic access review. Each application has its own data warehouse in Fabric (for example the EAM Data Warehouse), with the MDM values shared between warehouses (owner, 2026-11-12). A request for an application's warehouse goes to that application's data steward, and a request for shared MDM values to the MDM data steward of their domain.
- **ITSM-SVM-REQ-04 Request access to an application** (2026-11-12). The requester picks the application and the access needed from that application's roles. Before the manager approves, Identity and access (Entra ID) decides whether a new application licence is needed and records its type and cost on the request, so the approver sees the impact. A licence is assigned through the Entra group that carries it. The role owner's approval and provisioning then continue in XAP-IAM-ACC-01, and Fabric data or reports continue in ITSM-SVM-REQ-03. XAP-IAM-ACC-01 now hands over to REQ-04 for the request (step S04).

In the Hub, the Raise a request form's Access category asks for the application, the role and the business need, and the sample ticket shows the licence to check before approval (`itsm_requests.yaml` `access:`). Licence rules are recorded only for Fabric; for every other application the ticket says the licence is to be checked with the application owner. This does not create a licence entitlement CI (ITIL-04).

## ISC-01 Microsoft Entra ID is the identity provider for every application

**Status:** Decided by the owner, 2026-11-08. Design: [superpowers/specs/2026-11-08-entra-identity-design.md](./superpowers/specs/2026-11-08-entra-identity-design.md). This settles the open "identity provider and single sign-on" item of the ISC catalog in [BACKLOG.md](./BACKLOG.md).

Microsoft Entra ID, formerly Azure Active Directory, is the identity provider for every business process and workflow. Every application is SaaS and nothing runs on site, so the directory is cloud-only: there is no on-premises Active Directory, Entra Connect or Cloud Sync. Oracle HCM is the source of truth for the workforce. Its joiner, mover and leaver events reach Entra ID through API-driven inbound provisioning over OIC, because Oracle HCM is not one of Entra's built-in HR sources.

- **Sign-in.** Every application signs in through Entra ID. Microsoft products (Dynamics 365, Fabric, Purview, Azure DevOps) use it natively. The others are recorded as SAML, which is set per product at set-up (`local/viewer/app_connections.yaml` `identity:`).
- **Accounts and access.** Entra ID provisions each application's accounts (SCIM or native). Access is requested through an access package or an ITSM service request, approved by the manager and the role owner, and reviewed periodically.
- **External users.** Customers and permit applicants get guest accounts through Entra External ID, limited to the external-facing application, and removed when they are inactive or their case or permit has closed.
- **CMDB.** `APP:ENTRA`, and an eighth relationship type, `authenticated_by` (application to `APP:ENTRA`), for each application whose protocol is decided. This amends the seven relationship types of ITIL-18. Support group `IDENTITY`, "Identity and access (Entra ID)", supports ENTRA and XAP-IAM, and every access request goes to it.
- **Flows.** Catalog XAP-IAM: sign-in, joiner, mover and leaver, access, and external users. The ISC catalog (Oracle's Securing Applications guide) is not rewritten.

**Open:** whether Oracle Fusion role assignments are provisioned from Entra ID groups or kept in the Oracle Security Console (spec open question 1). Microsoft Learn's Oracle Fusion ERP provisioning tutorial maps Oracle roles to Entra groups named after them.
