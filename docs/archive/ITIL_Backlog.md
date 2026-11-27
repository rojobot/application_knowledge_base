# ITIL backlog

**Purpose:** Make the ERP discovery and release evidence in REX usable under ITIL 4. This is a practice backlog for the program, not a plan to turn REX into an IT service-management tool.

**Status key:** `Not started` | `In progress` | `Waiting for approval` | `Done` | `Blocked`

**Date:** 2026-10-08

## Recommendation

Do not treat "ITIL compliant" as a product certification. ITIL 4 is a set of practices. The certifiable management-system standard is ISO/IEC 20000, and adopting it is a separate decision (ITIL-01). REX should supply the records those practices need for this ERP release. Incident, problem, request, and event management stay in the business's ITSM tool.

What already lines up:

- **Knowledge and service configuration, in part.** 87 catalogs, source page citations, questionnaires, and shared facts. The catalog is a process model (application, pillar, module, area, process, step), not a configuration-management database.
- **Change, in part.** In-scope flags exist at module, area, process, and step level, and an administrator must set them. The local viewer has no login, so a scope change has no author. Answer saves overwrite the previous answer.
- **Release and testing, in part.** The product is release evidence: fit-gap workbooks, test scripts linked to processes, and an update check that reports vendor-release impact without changing catalogs until someone approves. Most test-script navigation rows are still unverified drafts, and there is no release record with exit criteria.
- **Information security, in part.** Primary job roles are listed per process. Segregation of duties, including across applications, is proposed in [REX_BACKLOG.md](./REX_BACKLOG.md) item 11 and is not built. The local viewer is bound to this machine; the multi-user server (sign-in, audit) is designed and not deployed.

What to add first: a named release, a change record for scope and catalog acceptance, an evidence pack drawn from data REX already has, and an explicit statement of which practices REX will not implement.

## Backlog

| ID | Task | ITIL 4 practice | Priority | Depends on | Status | Completion evidence |
|---|---|---|---:|---|---|---|
| ITIL-01 | Decide the compliance target. Confirm this backlog adopts ITIL 4 practices for the ERP program, and record whether ISO/IEC 20000 is in or out of scope. | Governance | P0 | — | Done | [ITIL_Decisions.md](../ITIL_Decisions.md): ITIL 4 practices in this backlog are in scope. ISO/IEC 20000 is out of scope. |
| ITIL-02 | Name an owner for change, release, configuration, knowledge, information security, and service validation. One person may hold more than one practice. | Governance | P0 | ITIL-01 | Done | RACI approved 2026-10-08 in [ITIL_Decisions.md](../ITIL_Decisions.md). Every owner is still "Not named"; names can be filled in later. |
| ITIL-03 | Define the release record. A release is one or more scope lines, `{application}-{pillar}-{module}-{vendor release}-{scope number}`. A production version shows which lines are in production and which are on a future release, so modules and functionality deploy over time. | Release management | P0 | ITIL-01 | Waiting for approval | Identifier rule decided in [ITIL_Decisions.md](../ITIL_Decisions.md). Example line: `ORACLE-HCM-PYC-26D-1`. No scope number has been assigned. Exit criteria are not accepted. The register is not built. |
| ITIL-04 | Map REX objects to configuration items. Proposed types: application, module, business process, integration, environment, and licence entitlement. For each type, name the system of record (REX catalog, `pillars.yaml`, a CMDB, or a contract register). Do not build a CMDB in REX. | Service configuration management | P0 | ITIL-02 | Done | CI table accepted 2026-10-08 in [ITIL_Decisions.md](../ITIL_Decisions.md). Integration, environment, and licence entitlement have no identifier. Job role is included. No CMDB was built. |
| ITIL-05 | Define a service catalogue overlay. A business service (for example, pay a supplier) lists the in-scope catalog processes that perform it. Keep Oracle modules as the process hierarchy; do not replace them. | Service catalogue management | P1 | ITIL-03, ITIL-04 | Not started | An approved service list for the first release, each service citing process IDs. |
| ITIL-06 | Treat scope changes as changes. Every change to in-scope at module, area, process, or step level records the previous value, the new value, when, why, and who approved it. The local viewer cannot record who; use the server audit planned in the migration overview, or an interim log until that exists. Ties to [REX_BACKLOG.md](./REX_BACKLOG.md) item 7. | Change enablement | P1 | ITIL-02 | In progress | Change log built 2026-10-14 and rule written in [ITIL_Decisions.md](../ITIL_Decisions.md); `test_scope_log.py` passes. Open: the viewer checkboxes send no reason or approver, and no traced example from a real scope edit exists (no real flag was changed). Past edits stay unknown. |
| ITIL-07 | Treat catalog acceptance and custom process versions as changes. The original catalog process is never overwritten. Accepting a custom version is an approved change. Ties to [REX_BACKLOG.md](./REX_BACKLOG.md) item 1. | Change enablement | P1 | ITIL-06 | Not started | A change state model: proposed, accepted, rejected. Original and custom version both remain addressable. |
| ITIL-08 | Generate a release evidence pack for one release from ITIL-03. List each scope line on that release, whether the release is the production version or a future release, processes with no test script, unanswered questions, processes with no primary role, and the source citation (guide and page) where one exists. In-scope processes not assigned to any scope line are listed as unassigned. | Release management | P1 | ITIL-03 | Not started | A pack for one release, with gaps listed rather than filled in. |
| ITIL-09 | Define what "tested" means for service validation. Separate three states that are collapsed today: script drafted, script reviewed, script executed. Do not mark a drafted script as evidence of a passed test. | Service validation and testing | P1 | ITIL-08 | Not started | A status definition used on the Test scripts view, and a count of in-scope processes in each state. |
| ITIL-10 | Adopt the existing vendor update check as the continual-improvement practice for Oracle releases. A newer guide is an impact report until a change under ITIL-07 accepts catalog edits. Extend the same baseline record to Octave EAM, UKG, Dynamics 365, and POSSE when their sources exist. | Continual improvement; Supplier management | P1 | ITIL-03, ITIL-07 | Not started | A procedure: who runs the check, where the impact report is filed, and the rule that catalogs do not change until the change is accepted. |
| ITIL-11 | Keep knowledge from being destroyed. Answers on a shared question are added, not overwritten, and each answer is date/time stamped when received. This is [REX_BACKLOG.md](./REX_BACKLOG.md) item 12. Linking an answer to a user waits until sign-in exists. | Knowledge management | P1 | ITIL-02 | Done | Item 12's success criteria met 2026-10-14: answers are appended to `answer_history.jsonl` with received time, shared questions show every answer under each module, `/qa` groups by application, pillar and module. `test_answer_history.py` passes. Linking an answer to a user waits for sign-in. |
| ITIL-12 | Set the information-security controls for REX itself and for the ERP access it describes. REX: viewer, editor, and admin on the server; confidential answers stay out of git; no external AI until the business approves one. ERP access: primary role per process is the starting control; segregation-of-duties analysis is [REX_BACKLOG.md](./REX_BACKLOG.md) item 11 and stays analysis only. | Information security management | P1 | ITIL-02 | Not started | A control note covering REX access, data classification, and the SoD handoff. No access is changed in Oracle or the other applications. |
| ITIL-13 | Link known program risks to in-scope processes where the risk is about a process, module, or integration. Start from the open items already in [reports/IT_Leadership_Overview.md](../../reports/IT_Leadership_Overview.md), including modules with no scope decision. | Risk management | P1 | ITIL-03 | Not started | A risk list where each item cites a process, module, or integration ID, or states that it is program-wide. |
| ITIL-14 | Record deployment targets without building deployment tooling. Name the environments (at least non-production and production), which release evidence applies to each, and who authorizes a move between them. | Deployment management | P2 | ITIL-03, ITIL-08 | Not started | An environment list and an authorization rule. REX does not deploy software. |
| ITIL-15 | Use the Roles view as an input to organizational change, not as a training system. For an approved release, list in-scope processes by primary role so training needs can be grouped. | Organizational change management | P2 | ITIL-08 | Not started | A role-to-process extract for one release, with roles that have no in-scope work called out. |
| ITIL-16 | Decide the ITSM boundary. Incident, problem, service request, and event management are out of REX. Record which business tool owns them, and whether a later link from an incident to a catalog process ID is wanted. | Incident, problem, request, and monitoring | P2 | ITIL-01 | Waiting for approval | Boundary recorded in [ITIL_Decisions.md](../ITIL_Decisions.md). The business tool that owns those practices is not named in the project record. |
| ITIL-17 | For operational readiness, capture a service owner, run frequency, and support contact on in-scope services from ITIL-05. Store them as confirmed facts or answers, not as an SLA engine. | Service level management | P2 | ITIL-05 | Not started | Owner, frequency, and support contact recorded for each service in the first release, or an explicit gap where the business has not confirmed them. |

## Working rules

- A task does not start a tool change until the decision it depends on is recorded.
- Do not invent owners, CAB membership, SLA targets, or environment names. Where the project record is silent, the task's evidence is the gap.
- REX does not change access in Oracle, Octave, UKG, Dynamics 365, or POSSE.
- Original catalogs, original answers, and vendor sources are kept. Acceptance of a change adds a record; it does not erase the previous one.

## Out of scope

- Building incident, problem, request, event, or SLA management inside REX.
- Certifying the program or the software against ISO/IEC 20000, unless ITIL-01 says otherwise.
- Replacing the business's CMDB or ITSM tool.
