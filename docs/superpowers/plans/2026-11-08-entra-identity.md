# Microsoft Entra ID Sign-in and Access (XAP-IAM), and the Oracle Employee and Organization Feed to Octave EAM, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Microsoft Entra ID the identity provider of every application in the Hub's model: a planned `ENTRA` application, an `identity:` register per application, the XAP-IAM catalog of sign-in, joiner-mover-leaver, access and external-user flows, a sign-in band on the Map, a "Sign-in: ..." fact pill, the CMDB relationship `authenticated_by`, the IDENTITY support group, the Entra employee cross-reference in the MDM model, and the XAP-EAM-WRK-01 feed of employees and organizations from Oracle HCM to Octave EAM.

**Architecture:**
- **Register.** `local/viewer/app_connections.yaml` gets an `identity:` section, one `{app, protocol, provisioning, note}` per application. A new module, `local/viewer/identity.py`, checks it against `pillars.yaml` and builds `data/identity.json` for one site, with the pill text worked out in Python. A site that hides an application drops its entry.
- **Map.** `app_overview.py` never draws ENTRA as a box. It draws one band across the top of the graphic ("Identity and sign-in: Microsoft Entra ID") whose title lists each drawn application's sign-in and provisioning, and the payload carries the same rows for a "Sign-in as a list" table in `static/appoverview.js`.
- **Pill.** `data.js` reads `data/identity.json`; `app.js` adds the pill to the process page facts and `capabilities.js` adds it to a module's title.
- **CMDB and ITSM.** `cmdb.py` adds `authenticated_by` (application to `APP:ENTRA`) from the register, `itsm.js` counts it in the impact analysis, and `itsm_requests.yaml` adds the IDENTITY group, its defaults and the routing of access requests.
- **Catalogs.** XAP-IAM is plain YAML checked by `rexflow.py --check`; XAP-EAM gains the area XAP-EAM-WRK. Both are registered like XAP-PPM.
- **MDM.** `mdm_model.yaml` gains the Entra cross-reference, an Identity attribute group in `employee_360`, and a new `consumers` list that `mdm_model.py` checks and filters and `mdm.js` shows.

**Tech Stack:**
- Python 3.11, using PyYAML and unittest run by pytest
- Plain JavaScript, run under `node` for its tests
- YAML and Markdown

**Spec:** `docs/superpowers/specs/2026-11-08-entra-identity-design.md`. Read it first. It runs after `docs/superpowers/plans/2026-11-08-projects-ppm.md`, whose work is committed (HEAD `edb740f`).

## Plan notes (spec and code conflicts, and how this plan resolves them)

1. **Run order.** The MDM, ITSM/CMDB and Projects work is committed (HEAD `edb740f`, "Projects built"). Every anchor in this plan was read from that code. Task 0 checks 110 anchors and stops if one has moved.
2. **`SYS_IDM` is the Oracle Security Console, not Entra ID.** The spec says "`SYS_IDM` (its note becomes 'Microsoft Entra ID')". `SYS_IDM` is named "Oracle Identity and Security Console" and is the lane of 18 Oracle guide steps (GHR 13, REC 4, LRN 1), such as "Create the account and generate the user name". Renaming it would put Entra ID into Oracle's documented flows. So:
   - `SYS_IDM` keeps its key and name. Its note now names Microsoft Entra ID and ISC-01 and says that Oracle users are provisioned from Entra ID by SCIM.
   - A new system lane, `SYS_ENTRA` "Microsoft Entra ID", carries the Entra steps.
   - XAP-IAM still uses `SYS_IDM`, for the Oracle side of SCIM provisioning (JML-01 S08, JML-02 S06, JML-03 S07).
3. **No lane for "the application".** SSO-01, ACC-01 and EXT-01 have steps done by whichever application the user signs in to. No role fits, so a second new system lane, `SYS_APPS` "Application signed in to", is added.
4. **The manager and security roles, named.** From `oracle_roles.yaml`:
   - `LINE_MGR` "Line Manager" is the manager (approvals, handover, mover review).
   - `SECURITY_ADMIN` "Security Administrator" ("owns role design, SoD controls, and security assignments") is the role owner.
   - `IT_SEC_MGR` "IT Security Manager" ("owns role provisioning rules and the Security Console") owns the IDENTITY group, works the sign-in incidents and owns the access reviews.
   - The flows also need lanes the spec does not list: `HR_SPEC` (corrects a rejected worker record), `SYS_IT` (the OIC transport, as in XAP-SVC and XAP-PPM), `CUSTOMER` (the customer or permit applicant) and `PROCESS_OWNER` (a guest's sponsor).
5. **Oracle HCM is not a built-in HR-driven provisioning source.** Microsoft Learn ("What is HR-driven provisioning?", "API-driven inbound provisioning concepts", read 2026-11-08) names Workday and SuccessFactors as the built-in cloud HR sources. Any other system of record uses API-driven inbound provisioning: an automation tool posts a SCIM bulk request to the `/bulkUpload` endpoint. So in JML-01 to 03, Oracle HCM's change reaches Entra ID through OIC (Oracle is at one end, by the `app_connections.yaml` rule). Those three steps are in lane `SYS_IT` and their notes start `Transport: OIC`. No ORACLE to ENTRA connection is drawn: ENTRA is the band, not a box, and `overview_data` drops a line whose end is not drawn.
6. **"Guest account" for customers and permit applicants.** Microsoft Learn ("Introduction to Microsoft Entra External ID") offers two configurations: B2B guests in the workforce tenant, and consumer accounts in a separate external tenant. The spec's word "guest account" is kept in the flow names. The catalog's `version_note` says the tenant configuration is not chosen.
7. **There is no "Identity and security controls" capability.** `capabilities-data.js` has no such entry. The ISC module ("Identity and Security Controls") is in capability `grc`, "Governance, Risk and Security". XAP-IAM is added to `grc.modules`, which places all four of its areas there. An `areas` claim is only for the parts of a module that sits in another capability, and `test_capabilities.py` requires each module in exactly one capability. The `grc` text gains "Identity and access through Microsoft Entra ID".
8. **"Every application except XAP and REX has an `identity:` entry".** ENTRA, the provider itself, has none either. PURVIEW (the PUR-GOV module, drawn as its own box) has one, as in the spec table. `identity.validate_identity` allows PURVIEW and rejects XAP, REX and ENTRA entries.
9. **"SSO-02 and ACC-01 route there".** Two things make that true:
   - The module default `XAP-IAM: IDENTITY` puts every XAP-IAM process, SSO-02's incident among them, in the IDENTITY group.
   - The service request type gets a second `when`: category Access is assigned to IDENTITY and routed through ITSM-SVM-REQ-01, with a stage that names XAP-IAM-ACC-01. This changes an access request raised on any process, which went to the Service Desk before. That follows ISC-01: access is requested, approved and reviewed in Entra ID.

   The group's owner role is `IT_SEC_MGR`.
10. **`test_xap_eam` does not exist.** No test covers XAP-EAM yet. Task 6 creates `local/tests/test_xap_eam_catalog.py`.
11. **The MDM model has no consumer field, no "identity group" and no `source` field on an xref.**
    - A domain table gets an optional `consumers: [{system, channel, note}]`. `channel` is `OIC`, `AIS` or `MDS`. `mdm_model.py` checks it and drops a hidden application's consumers, like `xrefs`. The MDM page shows it as a "Consumers" register.
    - "Source ENTRA with key `object_id`" becomes an employee xref row, `{system: Microsoft Entra ID, key: "Object ID (source_system ENTRA, source_key_type object_id)"}`, plus a sample row `ENTRA` in `mdm.source_system`.
    - `employee_360` gets an attribute group "Identity", owner "Microsoft Entra ID", with `user_principal_name`, `entra_object_id`, `entra_source_key` and `entra_as_of`. The sample user principal names are `@example.com`.
12. **`authenticated_by` and the sites' trees.** The relationship is kept only when both ends are CIs of the site, like every other relationship. PURVIEW maps to `MOD:PUR-GOV`, as in the integrations. `APP:ENTRA` is a CI only when the site's tree holds ENTRA, so a UI-only refresh of a site built before ENTRA existed has no `authenticated_by` rows until the next full build. `cmdb.py` gets a `RELATIONSHIPS` tuple of the eight types. `test_cmdb.py` pins it and replaces the pinned set of seven.
13. **`data/identity.json` holds no build id.** It does not depend on the tree either, so full builds and UI-only refreshes write the same bytes. The UI-only test's "no other data file is touched" assertion still holds. The admin-only check reads it too. It names no process today, but the build should catch one if it ever does.
14. **The band lists what the site draws.** Its rows are the register entries of the applications drawn on that site. A hidden application is left out, as the spec asks, and so is one absent from the site's tree on a UI-only refresh.
15. **Spec status.** The spec's status line still says "awaiting spec review"; the owner approved it. Task 8 updates the line.

## Global Constraints

Copied from the spec. Every task's requirements include this section.

- `local/viewer/pillars.yaml`: a new application `ENTRA`, "Microsoft Entra ID (Active Directory)", with `status: planned`. It has no catalog of its own; its flows are in XAP-IAM (§2).
- `local/viewer/app_connections.yaml` gets a new section, `identity:`. It has one entry per application: `{app, protocol, provisioning, note}`. `protocol` is `native`, `saml` or `oidc`, or `open` (open question). `provisioning` is `scim`, `native`, `none` or `open`.

  | App | protocol | provisioning | note |
  | --- | --- | --- | --- |
  | D365, FABRIC, PURVIEW, ADO | native | native | Microsoft products use Entra ID directly |
  | ORACLE | saml | scim | Oracle Fusion single sign-on federated with Entra ID; users provisioned from Entra ID (role assignment: open question 1) |
  | UKG, EAM, POSSE, PPM, ITSM | saml | scim | The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded. |
- Every application is SaaS, and there is no on-premises Active Directory. "Active Directory" here means the cloud directory, Microsoft Entra ID. There is no Entra Connect or Cloud Sync. Oracle HCM is the source of truth for the workforce. The `open` values stay valid in the schema for future applications.
- On the Map, sign-in is drawn as one band across the top of the drawing: "Identity and sign-in: Microsoft Entra ID". It is not drawn as a line to every application. Hovering the band, or reading the list view, gives each application with its protocol and provisioning. Applications hidden on a site are left out of the band's list.
- `data/collected/catalog/xap-iam.yaml` is module `XAP-IAM` under application XAP, pillar `IAM` "Identity, sign-on and access". Every process has `status: l4-draft` and `relevance: review`, as in XAP-RPT. It must pass `rexflow.py --check`. `refs` describe Microsoft Entra capabilities: single sign-on, Conditional Access, MFA, HR-driven provisioning, SCIM app provisioning, entitlement management access packages, access reviews and self-service password reset. Each points to its Microsoft Learn page.
- The L3 IDs are XAP-IAM-SSO-01, SSO-02, JML-01, JML-02, JML-03, ACC-01, ACC-02, EXT-01 and EXT-02, with the flows of the spec's §2 table.
- Lanes: `SYS_IDM`, `SYS_HCM`, `EMPLOYEE`, the existing manager and security roles, `SYS_ITSM` and `SERVICE_DESK` (Plan notes 2 to 4). New lane pool `IAM`. Registered in discovery.yaml.
- **Capabilities panel and process page:** each shows a fact pill, "Sign-in: Microsoft Entra ID (SAML)". The protocol is the application's `identity:` entry; an application with `open` shows "Sign-in: to confirm". The data comes from a small export, `data/identity.json`, written in full, lite and UI-only builds.
- **XAP-IAM** appears in Business Processes and Capabilities like the other XAP modules (Plan note 7).
- **CMDB:** adds `APP:ENTRA`, and an eighth relationship type, `authenticated_by` (application → `APP:ENTRA`), for every application whose protocol is not `open`. This amends the ITSM plan's "exactly seven" rule. The CSV export and the Raise a request impact analysis include the new relationship.
- **ITSM:** adds support group `IDENTITY` "Identity and access (Entra ID)". ENTRA and XAP-IAM default to it. SSO-02 and ACC-01 route there (Plan note 9).
- **MDM:** mdm.employee_xref gains source `ENTRA`, with key `object_id`. The employee_360 identity group notes the Entra user principal name as an attribute owned by Entra ID. Sample rows stay fictional.
- **Decision record:** a new decision, ISC-01 "Microsoft Entra ID is the identity provider for every application", in docs/ITIL_Decisions.md. The BACKLOG ISC row says the identity provider is decided. The ISC catalog is not rewritten; its header note points to XAP-IAM and ISC-01.
- **New process:** XAP-EAM-WRK-01 "Send employee and organization changes from Oracle HCM to Octave EAM", in a new area `XAP-EAM-WRK`, "Workforce and organization data for work orders", in data/collected/catalog/xap-eam.yaml, modelled on XAP-UKG-WRK-01: a change in Oracle HCM is extracted on a schedule or by event; OIC maps it to Octave employee and department records; a gateway checks for create, update or end-date; Octave updates the records; errors go to the integration support queue; a terminated employee is end-dated, never deleted.
- **app_connections.yaml:** gets `{from: ORACLE, to: EAM, via: OIC, what: "Employees and organizations (departments, cost centres) for work orders", catalog: XAP-EAM}`.
- **MDM:** in docs/Fabric_MDM_Canonical_Model.md and mdm_model.yaml, Octave EAM is listed as a consumer of the employee and cost_centre golden records. The feed stays a direct OIC interface, as UKG's does, until the MDS publication is decided (open question 2).
- **Lite site:** POSSE's `identity:` entry is dropped on lite, and the leak guard covers data/identity.json. The lite site must never show POSSE.
- **Out of scope:** sign-in to the Business Process Hub site itself; a real Entra tenant or configuration; editing existing L4 flows to add a sign-in step.
- **Release:** XAP-IAM and the XAP-EAM change reach the sites only after a full build (about 50 minutes). A WordPress deploy needs Wordfence turned off by the owner first.
- **ID rule:** pillar and module IDs must be unique across all applications, and a catalog ID must not equal an application or pillar ID (`local/generator/id_check.py`). `IAM`, `XAP-IAM`, `ENTRA` and the area IDs `XAP-IAM-SSO`, `-JML`, `-ACC`, `-EXT` and `XAP-EAM-WRK` collide with nothing (checked 2026-11-08: `id_check.py` reports 0 errors, and no catalog, pillar or questionnaire prefix is `IAM` or `ENTRA`).
- **Working rules:**
  - Edit existing files with the Edit tool, so mixed CRLF and LF line endings are kept. These files are CRLF: `pillars.yaml`, `lane_pools.yaml`, `discovery.yaml`, `mdm_model.yaml`, `export_static.py`, `export_checks.py`, `capabilities-data.js`, `capabilities.js`, `mdm.js`, `data.js` and `docs/Fabric_MDM_Canonical_Model.md`. New files are LF.
  - Hooks may ask you to state facts before Bash, Write or Edit. State them briefly and retry.
  - Commit after each task, adding the named files only (never `-am`). End every commit message with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. The two `-m` arguments below do that.
  - Do not push, and do not deploy to WordPress. A WordPress deploy needs the owner to switch Wordfence off first.
  - Never start a full build (about 50 minutes) without asking the owner.
  - `$SCRATCH` in a command means the session scratchpad directory. Write temporary files there, never in the repository.
  - Tests run from `local/`: `cd local && python -m pytest tests/<file> -q`. Do not run the full suite inside a task (about 20 minutes); Task 8 does.
  - Another agent may be running tests or reviewing. Touch only the files a task names.

## Notes from planning (measured 2026-11-08)

- **Prototype.** Planning wrote these in the scratchpad and ran them against the repository's data:
  - `xap-iam.yaml`, the XAP-EAM additions, `identity.py`, and the edits to `app_overview.py`, `appoverview.js`, `cmdb.py`, `capabilities.js`, `mdm.js`, `mdm_model.py` and `mdm_model.yaml`
  - `test_iam_catalog.py`, `test_identity.py`, `test_xap_eam_catalog.py`, and the new `test_app_overview.py` classes
- **Results.**
  - `rexflow.py --check` on `xap-iam.yaml`, with the two new roles in a copy of the roles file: `catalog OK: XAP-IAM — 4 areas, 9 L3 entries, 97 L4 process steps`.
  - `rexflow.py --check` on the extended `xap-eam.yaml`: `catalog OK: XAP-EAM — 3 areas, 3 L3 entries, 80 L4 process steps` (69 before).
  - `test_iam_catalog.py`: the 11 `CatalogTests` passed; the 7 `RegistrationTests` need the repository edits of Task 2.
  - `test_identity.py`: the register, payload and capabilities script tests passed (13); the 3 `PageTests` need Task 5.
  - `test_xap_eam_catalog.py`: 8 passed.
  - The new `test_app_overview.py` classes: 6 passed. The band moves the tiers down by 38 px (tier boxes at `y="52"`); without an `identity:` section they stay at `y="14"`.
  - `cmdb.build_cmdb` on the `test_cmdb.py` fixture with ENTRA added: `authenticated_by` from `APP:AAA`, `APP:BEE` and `MOD:PUR-GOV` (full), `APP:AAA` and `MOD:PUR-GOV` (lite); the open protocol gave none.
  - `data/identity.json`: 3,382 bytes on full, 10 applications; 9 on lite (no POSSE), 0 leak guard hits.
  - The MDM page under node: Employee and Cost centre show a "Consumers" register; Employee 360 shows 32 columns (28 before).
- **Microsoft Learn** (read 2026-11-08 with the Learn search tool): the URLs in `xap-iam.yaml` `refs` are the pages the search returned, under `https://learn.microsoft.com/en-us/entra/`. "Configure Oracle Fusion ERP for automatic user provisioning with Microsoft Entra ID" says Oracle roles are mapped to Entra groups named after them, which bears on open question 1.
- **UI-only refresh.** XAP-IAM is a new catalog, ENTRA a new application and XAP-EAM-WRK-01 a new process. These reach the sites only after a full build (about 50 minutes): the catalogs in the trees, `APP:ENTRA` and its `authenticated_by` rows in the CMDB, and the band's rows for applications the old tree lacks. A UI-only refresh still publishes `data/identity.json`, the pill, the band (for the applications the site's tree holds), the MDM changes and the scripts.

## File map

| File | Action | Task |
|---|---|---|
| `local/viewer/identity.py`, `local/tests/test_identity.py` | Create | 1 (`test_identity.py` extended in 5) |
| `local/viewer/pillars.yaml`, `local/viewer/app_connections.yaml`, `local/viewer/itsm_requests.yaml`, `local/viewer/app_overview.py`, `local/tests/test_app_overview.py`, `local/tests/test_itsm_requests.py` | Modify: ENTRA, register, IDENTITY group, ENTRA not a box | 1 |
| `data/collected/catalog/xap-iam.yaml`, `local/tests/test_iam_catalog.py` | Create | 2 |
| `data/collected/roles/oracle_roles.yaml`, `data/collected/roles/lane_pools.yaml`, `data/collected/discovery.yaml`, `local/viewer/pillars.yaml`, `local/viewer/web/static/capabilities-data.js`, `docs/ITIL_Decisions.md`, `docs/BACKLOG.md`, `data/collected/catalog/isc.yaml` | Modify: lanes, pool, registration, ISC-01 | 2 |
| `local/viewer/app_overview.py`, `local/viewer/static/appoverview.js`, `local/tests/test_app_overview.py` | Modify: the band and the list | 3 |
| `local/viewer/cmdb.py`, `local/viewer/web/static/itsm.js`, `local/tests/test_cmdb.py`, `local/tests/test_itsm_page.py`, `docs/ITIL_Decisions.md` | Modify: `authenticated_by` | 4 |
| `local/viewer/export_static.py`, `local/viewer/export_checks.py`, `local/viewer/web/static/data.js`, `app.js`, `capabilities.js`, `capabilities.css`, `local/tests/test_viewer_static.py`, `local/tests/test_identity.py` | Modify: `data/identity.json` and the pill | 5 |
| `data/collected/catalog/xap-eam.yaml`, `local/viewer/app_connections.yaml`, `local/tests/test_xap_eam_catalog.py` | Modify, Create: XAP-EAM-WRK-01 | 6 |
| `local/viewer/mdm_model.yaml`, `local/viewer/mdm_model.py`, `local/viewer/web/static/mdm.js`, `docs/Fabric_MDM_Canonical_Model.md`, `local/tests/test_mdm_page.py` | Modify: Entra xref, Identity group, consumers | 7 |
| `docs/superpowers/specs/2026-11-08-entra-identity-design.md` | Modify: status line only | 8 |

---

### Task 0: Pre-flight (the controller runs this, not a subagent)

**Files:** none changed.

**Interfaces:**
- **Consumes:** the committed MDM, ITSM/CMDB and Projects work (HEAD `edb740f` or later).
- **Produces:** a go or no-go decision, and the baseline test result.

- [ ] **Step 1: Check that the earlier work is committed.** Run from the repository root:

```bash
for f in local/viewer/mdm_model.py local/viewer/cmdb.py local/viewer/itsm_requests.py local/viewer/projects.py \
         local/viewer/web/static/itsm.js local/viewer/web/static/projectfilter.js data/collected/catalog/xap-ppm.yaml \
         local/tests/test_cmdb.py local/tests/test_itsm_page.py local/tests/test_mdm_page.py local/tests/test_ppm_catalog.py; do
  git ls-files --error-unmatch "$f" > /dev/null 2>&1 || echo "NOT COMMITTED: $f"; done
git status --porcelain --untracked-files=no -- local/viewer data/collected/roles data/collected/discovery.yaml data/collected/catalog local/tests docs/ITIL_Decisions.md docs/BACKLOG.md docs/Fabric_MDM_Canonical_Model.md
```

Expected: no `NOT COMMITTED` line, and no output from `git status`. Untracked working files (such as `local/viewer/process_flags-*.yaml`) are not listed. If either check prints a line, **stop** and report it.

- [ ] **Step 2: Check every anchor this plan edits.** Write this script to `$SCRATCH/preflight_identity.py` and run `python "$SCRATCH/preflight_identity.py"` from the repository root.

```python
"""Pre-flight for the Entra identity plan: each anchor text the plan edits must appear the given number of times."""
import sys
from pathlib import Path

ANCHORS = {
    "local/viewer/pillars.yaml": [
        ("  - id: XAP\n", 1), ("        modules: [XAP-PPM]\n", 1),
        ("      Added 2026-11-08 are projects from Oracle to the portfolio tool (PPM) and Azure DevOps (see docs/superpowers/specs/2026-11-08-projects-ppm-design.md).\n", 1),
        ("  - id: ENTRA\n", 0), ("      - id: IAM\n", 0)],
    "local/viewer/app_connections.yaml": [
        ("connections:\n", 1), ("identity:", 0),
        ('  - {from: ORACLE, to: EAM, via: OIC, what: "Requisition rejections, purchase order number and status, receipts (Option A), paid invoice or voucher lines", catalog: XAP-EAM}\n', 1)],
    "local/viewer/app_overview.py": [
        ("import yaml\n", 1), ('every remaining text is redacted."""\n', 1),
        ('NOT_DRAWN = frozenset({"REX", "XAP"})   # REX is the product itself; XAP holds the cross-application processes, each drawn as a line\n', 1),
        ("TOP, GAP_Y, MARGIN = 70, 18, 14\n", 1),
        ('    data = {"nodes": nodes, "connections": conns, "hubs": config.get("hubs") or [], "tiers": _tiers(config, nodes)}\n', 1),
        (".ao-hub .ao-box{fill-opacity:.55}\n", 1), ('html[data-theme="dark"] .ao-hub-ais .ao-box{stroke:var(--accent,#9ec5e6)}\n', 1),
        ("    tiers = []\n    bottom = TOP\n", 1), ("        left = x + 10 + gutter + 12\n        y = TOP\n", 1),
        ("                line = TOP - 14 - over * LANE\n", 1),
        ('        out.append(f\'<g class="ao-tier"><rect class="ao-band" x="{tier["x"]:.1f}" y="14" width="{tier["w"]:.1f}" \'\n', 1),
        ('            "applications": [n["id"] for n in nodes.values() if n["kind"] == "app"]}', 1)],
    "local/viewer/static/appoverview.js": [
        ("  // load() resolves to the payload;", 1), ("    target.replaceChildren(holder, note, list(payload, href));", 1)],
    "local/viewer/cmdb.py": [
        ('HUBS = ("OIC", "AIS")\n', 1), ('    if f"APP:{FABRIC}" in cis and f"MOD:{PURVIEW_MODULE}" in cis:\n', 1),
        ("INT:<catalog>/<from>-<to>-<n>, SVC:<hub>, ROLE:<role key>, GRP:<group>. Relationships: contains, performed_by,\n"
         "integrates_with, runs_through, modelled_in, governed_by, supported_by.\n", 1)],
    "local/viewer/web/static/itsm.js": [
        ('  const IMPACT = ["integrates_with", "runs_through", "modelled_in", "performed_by"];\n', 1),
        ("  // CIs one hop from the affected CI and from its parents (process, module, capability, application) by integrates_with,\n"
         "  // runs_through, modelled_in and performed_by, in either direction.", 1)],
    "local/viewer/itsm_requests.yaml": [
        ('  - {id: PMO, name: "Project management office (PPM)", owner_role: PMO_ANALYST}\n', 1),
        ("                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION, PPM: PMO, ADO: DEVOPS}\n", 1),
        ("  modules: {XAP-RPT: DATA_PLATFORM, XAP-PPM: PMO}\n", 1),
        ('          - {stage: "The requester confirms and the ticket is closed", process: ITSM-SVM-REQ-02}\n', 1),
        ("#   when: a different assignment and routing when a field has a value (questions go to the process owner).\n", 1)],
    "local/viewer/mdm_model.yaml": [
        ("# [{system, key, note}], sample_rows (three FICTIONAL rows), ddl (Spark SQL, the doc's style) and, for the domain and\n", 1),
        ("      - {system: Dynamics 365, key: Business unit, note: to confirm}\n    sample_rows:\n", 1),
        ("      - {system: POSSE, key: Staff user, note: to confirm}\n    sample_rows:\n", 1),
        ("      - {group: Service, owner: Dynamics 365, columns: [d365_user_id, queue_memberships, d365_source_key, d365_as_of]}\n", 1),
        ("      - {name: d365_as_of, type: TIMESTAMP, source: When the service attributes were read}\n", 1),
        ("      - {system: Dynamics 365, key: System user, note: Through mdm.employee_xref}\n    sample_rows:\n", 1),
        ("crew: CREW-SAMPLE-1, d365_user_id: null, is_current: true}\n", 1),
        ("crew: null, d365_user_id: USR-SAMPLE-002, is_current: true}\n", 1),
        ("crew: CREW-SAMPLE-2, d365_user_id: USR-SAMPLE-003, is_current: true}\n", 1),
        ("        d365_user_id STRING, queue_memberships STRING, d365_source_key STRING, d365_as_of TIMESTAMP,\n", 1),
        ("      - {source_system: D365, name: Sample Dynamics source, integration_platform: Dataverse link, is_authoring_for: customer, is_active: true}\n", 1)],
    "local/viewer/mdm_model.py": [
        ("not redacted: its attribute groups with their columns, columns it supplies (owner), candidate inputs, cross-references, the\n", 1),
        ('DOMAIN_GROUPS = ("domain", "procurement")   # golden tables: shared pattern columns, authoring system, xref table\n', 1),
        ('        rows = t.get("sample_rows") or []\n        if len(rows) < 3:\n', 1),
        ('    if "inputs" in t:\n        t["inputs"] = [x for x in t["inputs"] if not _hidden(vis, x.get("system"))]\n', 1)],
    "local/viewer/web/static/mdm.js": [
        ('      table.xref_table ? table.xref_table.location : ""));\n  }\n  mainEl.append(sampleBox(table), sqlBox(table));\n', 1)],
    "local/viewer/export_static.py": [
        ("from mdm_model import mdm_payload  # noqa: E402\n", 1), ("def site_visibility(site: str) -> Visibility:\n", 1),
        ('        write_json(stage / "data" / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page\n', 1),
        ('    write_json(data / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page\n', 1)],
    "local/viewer/export_checks.py": [
        ('        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json", "projects.json"):\n', 1)],
    "local/viewer/web/static/data.js": [('    mdm: () => getJson("data/mdm.json"),\n', 1)],
    "local/viewer/web/static/app.js": [("  detailEl.append(crumb, title, facts);\n", 1)],
    "local/viewer/web/static/capabilities.js": [
        ("let mdmDoc = null;\n", 1),
        ('  title.append(el("span", "cap-badge", nProc(countOf(procsOf(mod ? [mod] : cap ? cap.modules : [...model.modules.values()])))));\n', 1),
        ("    mdmDoc = rexData.mdm ? await rexData.mdm().catch(() => null) : null;\n", 1)],
    "local/viewer/web/static/capabilities.css": [
        (".cap-pill.skeleton, .cap-pill.ref { background: var(--navy-soft); color: var(--muted); }\n", 1)],
    "local/viewer/web/static/capabilities-data.js": [
        ('  { id: "grc", name: "Governance, Risk and Security", about: "Identity and security, risk, compliance and release evidence.",\n'
         '    modules: ["ISC", "RMC", "EVD", "PUR-GOV"] },\n', 1)],
    "data/collected/roles/oracle_roles.yaml": [
        ('    note: "User account creation, role provisioning and deprovisioning"\n', 1),
        ('    note: "The project portfolio tool, called PPM until a product is chosen: portfolio entries, scope baselines, status roll-up (Projects spec, 2026-11-08)"\n', 1),
        ("  SYS_ENTRA:", 0), ("  SYS_APPS:", 0), ("  LINE_MGR:", 1), ("  IT_SEC_MGR:", 1), ("  SECURITY_ADMIN:", 1),
        ("  EMPLOYEE:", 1), ("  HR_SPEC:", 1), ("  SERVICE_DESK:", 1), ("  SYS_ITSM:", 1), ("  SYS_HCM:", 1), ("  CUSTOMER:", 1),
        ("  PROCESS_OWNER:", 1), ("  SUPPORT_ANALYST:", 1), ("  SYS_EAM:", 1), ("  SYS_IT:", 1)],
    "data/collected/roles/lane_pools.yaml": [("  RPT: [FABRIC_ADMIN,", 1), ("  IAM:", 0)],
    "data/collected/discovery.yaml": [
        ("    fit_gap: ../../dist/web/output/by_application/XAP/PJD/XAP-PPM/PJD_XAP-PPM_fit_gap.xlsx\n", 1)],
    "data/collected/catalog/xap-eam.yaml": [
        ("    url: https://docs.oracle.com/en/cloud/saas/financials/index.html\n", 1), ("XAP-EAM-WRK", 0),
        ("# A6 and the 2026-10-17 follow-ups are recorded in docs/BACKLOG.md.\n", 1)],
    "data/collected/catalog/isc.yaml": [
        ("# Same schema as catalog/c2c.yaml; see README. Do not renumber IDs once questions point at them.\n", 1)],
    "docs/ITIL_Decisions.md": [
        ("Relationships: contains, performed_by, integrates_with, runs_through, modelled_in, governed_by, supported_by. Outputs:", 1),
        ("## ISC-01", 0)],
    "docs/BACKLOG.md": [("ISC and RMC (identity provider decision)", 1), ("ISC (identity provider and single sign-on, IT Security)", 1)],
    "docs/Fabric_MDM_Canonical_Model.md": [
        ("Cross-references: cost centre codes used in UKG labour levels, Octave EAM departments and Dynamics 365 business units (*to confirm*).\n", 1),
        ("UKG keeps its direct Oracle feed (XAP-UKG-WRK-01) and is not an MDS-03 subscriber. Personal data: labelled in Purview (GOV-02).\n", 1),
        ("Cross-references: UKG person number (UKG-WFM-TKP-01 employee summary), Octave EAM employee or labour record, Dynamics 365 system user, POSSE staff user (*to confirm*).\n", 1),
        ("**Service** (Dynamics 365): user, queue membership |\n", 1),
        ("12. Whether the procurement domains get MDS publication flows in `XAP-RPT`, and to which subscribers (recorded in Purview).", 1)],
    "docs/superpowers/specs/2026-11-08-entra-identity-design.md": [
        ('Status: design approved in conversation ("proceed"), awaiting spec review.', 1)],
    "local/tests/test_app_overview.py": [
        ("import re\nimport sys\n", 1), ("import export_static  # noqa: E402\n", 1),
        ('DRAWN = APP_IDS - {"REX", "XAP"}   # XAP is drawn as the lines, not a box\n', 1),
        ("class EscapingTests(unittest.TestCase):\n", 1), ("class WiringTests(unittest.TestCase):\n", 1)],
    "local/tests/test_cmdb.py": [
        ('        case.assertIn(r["type"], {"contains", "performed_by", "integrates_with", "runs_through", "modelled_in",\n'
         '                                  "governed_by", "supported_by"}, r)\n', 1),
        ("class SiteTests(unittest.TestCase):\n", 1), ("    def test_every_support_group_named_exists(self):\n", 1)],
    "local/tests/test_itsm_page.py": [
        ('    CI("ROLE:R1", "role", "Accountant"), CI("ROLE:R2", "role", "Clerk"),\n', 1),
        ('        {"type": "supported_by", "from": "APP:A1", "to": "GRP:APP1_SUPPORT"}]}\n', 1),
        ('            "business_application": ["APP:A2"], "integration": ["INT:XAP-X/A1-A2-1"],\n', 1)],
    "local/tests/test_itsm_requests.py": [("class PayloadTests(unittest.TestCase):\n", 1)],
    "local/tests/test_mdm_page.py": [("class PageTests(unittest.TestCase):\n", 1), ('if __name__ == "__main__":\n', 1)],
    "local/tests/test_viewer_static.py": [
        ("    def test_admin_only_process_in_a_project_work_items_file_is_found(self):\n", 1),
        ("    def test_nothing_confidential_is_published(self):\n", 1)],
}

problems = []
for rel, items in ANCHORS.items():
    if not Path(rel).is_file():
        problems.append(f"{rel} is missing")
        continue
    text = Path(rel).read_text(encoding="utf-8").replace("\r\n", "\n")
    for anchor, count in items:
        if text.count(anchor) != count:
            problems.append(f"{rel}: expected {count}, found {text.count(anchor)}: {anchor[:90]!r}")
for new in ("local/viewer/identity.py", "data/collected/catalog/xap-iam.yaml", "local/tests/test_identity.py",
            "local/tests/test_iam_catalog.py", "local/tests/test_xap_eam_catalog.py"):
    if Path(new).exists():
        problems.append(f"{new} already exists")
print("\n".join(problems) or f"preflight: {sum(len(v) for v in ANCHORS.values())} anchors found")
sys.exit(1 if problems else 0)
```

Expected: `preflight: 110 anchors found`, and exit code 0. An anchor with count 0 is text that must not exist yet. If any line is reported, **stop**: each anchor is the text a task replaces, so the plan would not apply as written. Report the lines and wait for the owner.

- [ ] **Step 3: Record the baseline.** Run:

`cd local && python -m pytest tests/test_app_overview.py tests/test_cmdb.py tests/test_itsm_requests.py tests/test_itsm_page.py tests/test_itsm_catalog.py tests/test_mdm_page.py tests/test_capabilities.py tests/test_id_check.py tests/test_hide_application.py tests/test_viewer_static.py tests/test_projects.py -q`

Expected: all pass. It takes about 15 minutes. Write the totals in the task report. A failure here existed before this plan. Report it, and do not fix it inside this plan.

---

### Task 1: The ENTRA application, the identity register and the IDENTITY support group

**Files:**
- Create:
  - `local/viewer/identity.py`
  - `local/tests/test_identity.py`
- Modify:
  - `local/viewer/pillars.yaml`
  - `local/viewer/app_connections.yaml`
  - `local/viewer/itsm_requests.yaml`
  - `local/viewer/app_overview.py` (ENTRA is not a box)
  - `local/tests/test_app_overview.py`
  - `local/tests/test_itsm_requests.py`

**Interfaces:**
- **Consumes:** `visibility.Visibility` (`hidden_apps`, `active`, `redact_value`, `guard_hits`, `Visibility.load(site)`), and `itsm_requests.validate_requests`.
- **Produces:**
  - `identity.py`: constants `PROVIDER = "ENTRA"`, `PROVIDER_LABEL = "Microsoft Entra ID"`, `BAND_TEXT = "Identity and sign-in: Microsoft Entra ID"`, `NOT_LISTED`, `PROTOCOLS`, `PROVISIONING`; class `IdentityError(ValueError)`; functions `load_identity(path=CONNECTIONS) -> list`, `validate_identity(entries: list, pillar_apps: list) -> list[str]`, `protocol_label(protocol: str) -> str`, `provisioning_label(provisioning: str) -> str`, `pill_text(entry: dict) -> str`, `identity_payload(pillar_apps: list, entries: list, visibility=None) -> dict`, `site_identity(visibility=None, pillars_path=None, connections_path=None) -> dict`, `main() -> int`.
  - The payload shape (`data/identity.json` in Task 5): `{provider: {id, name, label}, band, order: [app IDs], applications: {app ID: {name, protocol, provisioning, sign_in, provisioning_label, note, pill}}}`.
  - The application `ENTRA` (`status: planned`, `pillars: []`), the support group `GRP:IDENTITY`, `support.applications.ENTRA` and `support.modules.XAP-IAM` = `IDENTITY`, and a request `when` for category Access.
  - `app_overview.NOT_DRAWN` now holds `identity.PROVIDER`.
  - CMDB: `cmdb.build_cmdb` exports `APP:ENTRA` (support group `GRP:IDENTITY`) by its normal rules. That needs no code change.

- [ ] **Step 1: Write the failing tests.**
  - **Create `local/tests/test_identity.py`:**

```python
"""The identity register (app_connections.yaml identity; decision ISC-01; Entra identity spec, 2026-11-08): sign-in and
account provisioning per application, checked by local/viewer/identity.py, published as data/identity.json (an
application the site hides is dropped), and shown as the "Sign-in: ..." pill on the Capabilities panel and the process
page."""
import copy
import json
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_checks  # noqa: E402
import identity  # noqa: E402
from visibility import Visibility  # noqa: E402

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
APPS = yaml.safe_load((VIEWER / "pillars.yaml").read_text(encoding="utf-8"))["applications"]
ENTRIES = identity.load_identity()
SAML = ("saml", "scim")
NATIVE = ("native", "native")
EXPECTED = {"D365": NATIVE, "FABRIC": NATIVE, "PURVIEW": NATIVE, "ADO": NATIVE, "ORACLE": SAML, "UKG": SAML, "EAM": SAML,
            "POSSE": SAML, "PPM": SAML, "ITSM": SAML}


def entry(app: str, entries=ENTRIES) -> dict:
    return next(e for e in entries if e["app"] == app)


class RegisterTests(unittest.TestCase):
    def test_the_register_is_sound(self):
        self.assertEqual(identity.validate_identity(ENTRIES, APPS), [])
        self.assertEqual(identity.main(), 0)

    def test_every_application_but_xap_rex_and_the_provider_has_one_entry(self):
        apps = [e["app"] for e in ENTRIES]
        self.assertEqual(len(apps), len(set(apps)))
        self.assertEqual(set(apps), ({a["id"] for a in APPS} - {"XAP", "REX", "ENTRA"}) | {"PURVIEW"})

    def test_values_follow_the_spec_table(self):
        self.assertEqual({e["app"]: (e["protocol"], e["provisioning"]) for e in ENTRIES}, EXPECTED)
        self.assertIn("role assignment: open question 1", entry("ORACLE")["note"])
        for app in ("UKG", "EAM", "POSSE", "PPM", "ITSM"):
            self.assertIn("SAML is recorded", entry(app)["note"], app)
        for app in ("D365", "FABRIC", "PURVIEW", "ADO"):
            self.assertEqual(entry(app)["note"], "Microsoft products use Entra ID directly", app)

    def test_entra_is_a_planned_application_without_a_catalog(self):
        entra = next(a for a in APPS if a["id"] == "ENTRA")
        self.assertEqual((entra["name"], entra["status"], entra["pillars"]), ("Microsoft Entra ID (Active Directory)", "planned", []))
        self.assertIn("ISC-01", entra["note"])
        self.assertIn("XAP-IAM", entra["note"])

    def test_the_validator_reports_each_kind_of_problem(self):
        bad = copy.deepcopy([e for e in ENTRIES if e["app"] != "UKG"])
        entry("ORACLE", bad)["protocol"] = "kerberos"
        entry("EAM", bad)["provisioning"] = "manual"
        entry("PPM", bad)["note"] = " "
        bad += [{"app": "XAP", "protocol": "saml", "provisioning": "scim", "note": "n"},
                {"app": "NOPE", "protocol": "saml", "provisioning": "scim", "note": "n"},
                copy.deepcopy(entry("ITSM", bad)), {"app": "D365", "protocol": "native"}]
        problems = "\n".join(identity.validate_identity(bad, APPS))
        for part in ("identity entry ORACLE: protocol must be one of native, saml, oidc, open",
                     "identity entry EAM: provisioning must be one of scim, native, none, open", "identity entry PPM: no note",
                     "identity entry XAP: XAP has no entry of its own", "identity entry NOPE: not an application in pillars.yaml",
                     "identity entry ITSM: listed twice", "identity entry D365: fields must be app, protocol, provisioning, note",
                     "application UKG has no identity entry"):
            self.assertIn(part, problems)
        no_provider = [a for a in APPS if a["id"] != "ENTRA"]
        self.assertIn("the identity provider ENTRA is not an application in pillars.yaml",
                      identity.validate_identity(ENTRIES, no_provider))

    def test_the_pill_names_the_protocol_or_says_to_confirm(self):
        self.assertEqual(identity.pill_text({"protocol": "saml"}), "Sign-in: Microsoft Entra ID (SAML)")
        self.assertEqual(identity.pill_text({"protocol": "oidc"}), "Sign-in: Microsoft Entra ID (OIDC)")
        self.assertEqual(identity.pill_text({"protocol": "native"}), "Sign-in: Microsoft Entra ID (native)")
        self.assertEqual(identity.pill_text({"protocol": "open"}), "Sign-in: to confirm")


class PayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = identity.site_identity(Visibility.load("full"))
        cls.lite_vis = Visibility.load("lite")
        cls.lite = identity.site_identity(cls.lite_vis)

    def test_full_lists_every_entry_with_its_pill(self):
        self.assertEqual(self.full["order"], [e["app"] for e in ENTRIES])
        self.assertEqual(self.full["provider"], {"id": "ENTRA", "name": "Microsoft Entra ID (Active Directory)",
                                                 "label": "Microsoft Entra ID"})
        self.assertEqual(self.full["band"], "Identity and sign-in: Microsoft Entra ID")
        self.assertEqual(self.full["applications"]["ORACLE"], {
            "name": "Oracle Fusion Cloud", "protocol": "saml", "provisioning": "scim", "sign_in": "SAML",
            "provisioning_label": "SCIM", "note": entry("ORACLE")["note"], "pill": "Sign-in: Microsoft Entra ID (SAML)"})
        self.assertEqual(self.full["applications"]["PURVIEW"]["name"], "Microsoft Purview")
        self.assertEqual(self.full["applications"]["D365"]["pill"], "Sign-in: Microsoft Entra ID (native)")

    def test_lite_drops_the_hidden_application_and_names_none(self):
        self.assertTrue(self.lite_vis.active)
        for app in self.lite_vis.hidden_apps:
            self.assertNotIn(app, self.lite["applications"])
            self.assertNotIn(app, self.lite["order"])
        self.assertNotIn("POSSE", self.lite["applications"])
        self.assertEqual(len(self.lite["order"]), len(self.full["order"]) - 1)
        self.assertEqual(self.lite_vis.guard_hits(json.dumps(self.lite)), [])

    def test_no_build_id_and_no_forbidden_keys(self):
        for doc in (self.full, self.lite):
            self.assertNotIn("build", doc)                  # a UI-only refresh writes the same bytes
            found = set()
            export_checks._walk_keys(doc, found)
            self.assertEqual(found & export_checks.FORBIDDEN_KEYS, set())

    def test_a_broken_register_stops_the_build(self):
        with self.assertRaises(identity.IdentityError):
            identity.identity_payload(APPS, [e for e in ENTRIES if e["app"] != "ORACLE"])


if __name__ == "__main__":
    unittest.main()
```

  - **`local/tests/test_itsm_requests.py`:** insert this class directly before the line `class PayloadTests(unittest.TestCase):`. It ends with two empty lines.

```python
class IdentityRoutingTests(unittest.TestCase):
    """ISC-01 (Entra identity spec, 2026-11-08): the Identity and access (Entra ID) group supports ENTRA and XAP-IAM, and
    every access request goes to it."""

    def test_the_identity_group_and_its_defaults(self):
        self.assertIn({"id": "IDENTITY", "name": "Identity and access (Entra ID)", "owner_role": "IT_SEC_MGR"}, DOC["groups"])
        self.assertEqual(DOC["support"]["applications"]["ENTRA"], "IDENTITY")
        self.assertEqual(DOC["support"]["modules"]["XAP-IAM"], "IDENTITY")

    def test_an_access_request_goes_to_identity_and_access(self):
        request = next(t for t in DOC["types"] if t["id"] == "request")
        self.assertEqual([w["equals"] for w in request["when"]], ["Information", "Access"])
        access = request["when"][1]
        self.assertEqual((access["field"], access["assign"]), ("category", "IDENTITY"))
        self.assertIn("XAP-IAM-ACC-01", " ".join(s["stage"] for s in access["routing"]))
        self.assertEqual({s["process"] for s in access["routing"]}, {"ITSM-SVM-REQ-01"})


```

  - **`local/tests/test_app_overview.py`:** replace

```python
DRAWN = APP_IDS - {"REX", "XAP"}   # XAP is drawn as the lines, not a box
```

  with

```python
DRAWN = APP_IDS - {"REX", "XAP", "ENTRA"}   # XAP is drawn as the lines and ENTRA as the identity band; neither is a box
```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_identity.py tests/test_itsm_requests.py tests/test_app_overview.py -q`
Expected:
- `test_identity.py` errors at collection with `ModuleNotFoundError: No module named 'identity'`.
- The 2 `IdentityRoutingTests` fail with `AssertionError` (no IDENTITY group) and `AssertionError` (`['Information'] != ['Information', 'Access']`).
- `test_app_overview.py` passes: no ENTRA application exists yet, so `DRAWN` is unchanged in effect.

- [ ] **Step 3: Create `local/viewer/identity.py`:**

```python
"""Sign-in and account provisioning per application through Microsoft Entra ID (ISC-01, docs/ITIL_Decisions.md; spec
docs/superpowers/specs/2026-11-08-entra-identity-design.md).

The register is the `identity:` section of app_connections.yaml, one entry per application: {app, protocol, provisioning,
note}. load_identity() reads it, validate_identity() checks it against pillars.yaml, and identity_payload() is what a site
publishes as data/identity.json: each application's sign-in and provisioning, and the fact pill text ("Sign-in:
Microsoft Entra ID (SAML)") that the Capabilities panel and the process page show. A site that hides an application
(pillars.yaml hidden_in) drops its entry, and the leak guard checks what is left. The Map draws the same register as one
band across the top of the overview graphic (app_overview.py).
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CONNECTIONS = HERE / "app_connections.yaml"
PILLARS = HERE / "pillars.yaml"

PROVIDER = "ENTRA"                       # the pillars.yaml application that is the identity provider
PROVIDER_LABEL = "Microsoft Entra ID"    # the short name used on the band and in the fact pill
BAND_TEXT = "Identity and sign-in: Microsoft Entra ID"
PURVIEW = "PURVIEW"                      # the PUR-GOV module inside FABRIC, an entry of its own as on the Map
NOT_LISTED = frozenset({"XAP", "REX", PROVIDER})   # cross-application processes, the product itself, the provider itself
FIELDS = ("app", "protocol", "provisioning", "note")
PROTOCOLS = {"native": "native", "saml": "SAML", "oidc": "OIDC", "open": "to confirm"}
PROVISIONING = {"scim": "SCIM", "native": "native", "none": "no", "open": "to confirm"}


class IdentityError(ValueError):
    pass


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def load_identity(path: Path = CONNECTIONS) -> list:
    """The `identity:` entries of app_connections.yaml, in file order."""
    return list(load_yaml(path).get("identity") or [])


def validate_identity(entries: list, pillar_apps: list) -> list:
    """Problems with the register, as text lines ([] when it is sound)."""
    problems = []
    app_ids = [a["id"] for a in pillar_apps]
    if PROVIDER not in app_ids:
        problems.append(f"the identity provider {PROVIDER} is not an application in pillars.yaml")
    seen = []
    for entry in entries:
        app = entry.get("app")
        if set(entry) != set(FIELDS):
            problems.append(f"identity entry {app}: fields must be {', '.join(FIELDS)}")
        if app in NOT_LISTED:
            problems.append(f"identity entry {app}: {app} has no entry of its own")
        elif app not in app_ids and app != PURVIEW:
            problems.append(f"identity entry {app}: not an application in pillars.yaml")
        if app in seen:
            problems.append(f"identity entry {app}: listed twice")
        seen.append(app)
        if entry.get("protocol") not in PROTOCOLS:
            problems.append(f"identity entry {app}: protocol must be one of {', '.join(PROTOCOLS)}")
        if entry.get("provisioning") not in PROVISIONING:
            problems.append(f"identity entry {app}: provisioning must be one of {', '.join(PROVISIONING)}")
        if not str(entry.get("note") or "").strip():
            problems.append(f"identity entry {app}: no note")
    for app_id in app_ids:
        if app_id not in NOT_LISTED and app_id not in seen:
            problems.append(f"application {app_id} has no identity entry")
    return problems


def protocol_label(protocol: str) -> str:
    return PROTOCOLS.get(protocol, "to confirm")


def provisioning_label(provisioning: str) -> str:
    return PROVISIONING.get(provisioning, "to confirm")


def pill_text(entry: dict) -> str:
    """The fact pill: "Sign-in: Microsoft Entra ID (SAML)", or "Sign-in: to confirm" while the protocol is open."""
    if entry.get("protocol") not in PROTOCOLS or entry["protocol"] == "open":
        return "Sign-in: to confirm"
    return f"Sign-in: {PROVIDER_LABEL} ({protocol_label(entry['protocol'])})"


def identity_payload(pillar_apps: list, entries: list, visibility=None) -> dict:
    """data/identity.json for one site. Entries of applications the site hides are dropped, the rest is redacted, and any
    hidden term left is an error. Holds no build id, so a UI-only refresh writes the same bytes."""
    problems = validate_identity(entries, pillar_apps)
    if problems:
        raise IdentityError("; ".join(problems))
    names = {a["id"]: a.get("name") or a["id"] for a in pillar_apps}
    names[PURVIEW] = "Microsoft Purview"
    hidden = set(visibility.hidden_apps) if visibility is not None else set()
    apps = {}
    for entry in entries:
        if entry["app"] in hidden:
            continue
        apps[entry["app"]] = {"name": names.get(entry["app"], entry["app"]), "protocol": entry["protocol"],
                              "provisioning": entry["provisioning"], "sign_in": protocol_label(entry["protocol"]),
                              "provisioning_label": provisioning_label(entry["provisioning"]), "note": entry["note"],
                              "pill": pill_text(entry)}
    doc = {"provider": {"id": PROVIDER, "name": names[PROVIDER], "label": PROVIDER_LABEL}, "band": BAND_TEXT,
           "order": list(apps), "applications": apps}
    if visibility is not None and visibility.active:
        doc = visibility.redact_value(doc)
        hits = visibility.guard_hits(json.dumps(doc, ensure_ascii=False))
        if hits:
            raise IdentityError(f"data/identity.json still names a hidden application: {hits}")
    return doc


def site_identity(visibility=None, pillars_path: Path | None = None, connections_path: Path | None = None) -> dict:
    """identity_payload for one site, read from pillars.yaml and app_connections.yaml."""
    apps = load_yaml(pillars_path or PILLARS).get("applications") or []
    return identity_payload(apps, load_identity(connections_path or CONNECTIONS), visibility)


def main() -> int:
    apps = load_yaml(PILLARS).get("applications") or []
    problems = validate_identity(load_identity(), apps)
    for line in problems:
        print(line)
    print(f"identity register: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Add the application.** In `local/viewer/pillars.yaml`, insert this block directly before the line `  - id: XAP`. It then follows the ADO application.

```yaml
  - id: ENTRA
    name: Microsoft Entra ID (Active Directory)
    status: planned
    note: "Decision ISC-01 (2026-11-08, docs/ITIL_Decisions.md) - Microsoft Entra ID, formerly Azure Active Directory, is the
      identity provider for every application. Users sign in to each application through Entra ID; accounts follow the
      employee's joiner, mover and leaver events in Oracle HCM; access is requested, approved and reviewed in Entra ID.
      Every application is SaaS and the directory is cloud-only (no on-premises Active Directory, Entra Connect or Cloud
      Sync). No catalog of its own; the flows are XAP-IAM. Sign-in per application: app_connections.yaml identity."
    pillars: []
```

- [ ] **Step 5: Add the register.** In `local/viewer/app_connections.yaml`, insert this block directly before the line `connections:`:

```yaml
# identity (ISC-01, 2026-11-08): how each application signs its users in through Microsoft Entra ID and how its accounts
# are created. Every pillars.yaml application except XAP, REX and ENTRA (the provider itself) has one entry, and so does
# PURVIEW, drawn as its own box. protocol: native (a Microsoft product that uses Entra ID directly), saml, oidc, or open
# (to confirm). provisioning: scim, native, none or open. note: the hover and list text. The Map draws one band across the
# top of the drawing, not a line per application. Owner, 2026-11-08: every application is SaaS and supports single sign-on
# and automatic account creation, the directory is cloud-only, and Oracle HCM is the source of truth for the workforce.
identity:
  - {app: D365, protocol: native, provisioning: native, note: "Microsoft products use Entra ID directly"}
  - {app: FABRIC, protocol: native, provisioning: native, note: "Microsoft products use Entra ID directly"}
  - {app: PURVIEW, protocol: native, provisioning: native, note: "Microsoft products use Entra ID directly"}
  - {app: ADO, protocol: native, provisioning: native, note: "Microsoft products use Entra ID directly"}
  - {app: ORACLE, protocol: saml, provisioning: scim, note: "Oracle Fusion single sign-on federated with Entra ID; users provisioned from Entra ID (role assignment: open question 1)"}
  - {app: UKG, protocol: saml, provisioning: scim, note: "The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded."}
  - {app: EAM, protocol: saml, provisioning: scim, note: "The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded."}
  - {app: POSSE, protocol: saml, provisioning: scim, note: "The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded."}
  - {app: PPM, protocol: saml, provisioning: scim, note: "The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded."}
  - {app: ITSM, protocol: saml, provisioning: scim, note: "The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded."}
```

- [ ] **Step 6: Add the support group, its defaults and the access routing.** In `local/viewer/itsm_requests.yaml`, make five edits.
  1. After `  - {id: PMO, name: "Project management office (PPM)", owner_role: PMO_ANALYST}`, add:

```yaml
  - {id: IDENTITY, name: "Identity and access (Entra ID)", owner_role: IT_SEC_MGR}
```

  2. Replace `                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION, PPM: PMO, ADO: DEVOPS}` with `                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION, PPM: PMO, ADO: DEVOPS, ENTRA: IDENTITY}`.
  3. Replace `  modules: {XAP-RPT: DATA_PLATFORM, XAP-PPM: PMO}` with `  modules: {XAP-RPT: DATA_PLATFORM, XAP-PPM: PMO, XAP-IAM: IDENTITY}`.
  4. Replace the header comment line `#   when: a different assignment and routing when a field has a value (questions go to the process owner).` with:

```yaml
#   when: a different assignment and routing when a field has a value (questions go to the process owner; access requests
#   go to Identity and access, IDENTITY, because access is requested and approved in Microsoft Entra ID, ISC-01).
```

  5. After the last line of the file, `          - {stage: "The requester confirms and the ticket is closed", process: ITSM-SVM-REQ-02}`, append:

```yaml
      - field: category
        equals: Access
        assign: IDENTITY
        routing:
          - {stage: "Assigned to Identity and access (Entra ID), which requests the Entra access package (XAP-IAM-ACC-01)", process: ITSM-SVM-REQ-01}
          - {stage: "The manager and the role owner approve in Entra ID", process: ITSM-SVM-REQ-01}
          - {stage: "The requester confirms and the ticket is closed", process: ITSM-SVM-REQ-01}
```

- [ ] **Step 7: Keep ENTRA out of the boxes.** In `local/viewer/app_overview.py`, make two edits.
  1. Replace `import yaml` (the last import line) with:

```python
import yaml

import identity
```

  2. Replace

```python
NOT_DRAWN = frozenset({"REX", "XAP"})   # REX is the product itself; XAP holds the cross-application processes, each drawn as a line
```

  with

```python
NOT_DRAWN = frozenset({"REX", "XAP", identity.PROVIDER})   # REX is the product itself; XAP holds the cross-application processes,
# each drawn as a line; ENTRA, the identity provider, is the band across the top (ISC-01), not a box
```

- [ ] **Step 8: Run the tests and the viewer check.**

Run: `cd local && python -m pytest tests/test_identity.py tests/test_itsm_requests.py tests/test_app_overview.py tests/test_cmdb.py tests/test_hide_application.py tests/test_business_processes_hierarchy.py -q`
Expected: all pass. `test_identity.py` has 10 tests. Two more things to know:
- `test_cmdb.py` `RepoDataTests` now also finds `APP:ENTRA`, with support group `GRP:IDENTITY`, because it checks every application.
- `test_app_overview.py` still draws no ENTRA box, and the drawing is otherwise unchanged until Task 3.

Run: `python local/viewer/identity.py`
Expected: `identity register: 0 problem(s)`, and exit code 0.

Run: `python local/viewer/server.py --check`
Expected: the line `Microsoft Entra ID (Active Directory): planned, no catalogs yet`, no `ERROR` line, and exit code 0. It takes a few minutes.

- [ ] **Step 9: Commit.**

```bash
git add local/viewer/identity.py local/tests/test_identity.py local/viewer/pillars.yaml local/viewer/app_connections.yaml local/viewer/itsm_requests.yaml local/viewer/app_overview.py local/tests/test_app_overview.py local/tests/test_itsm_requests.py
git commit -m "Identity: ENTRA application (planned), the identity register per application (app_connections.yaml identity, identity.py), IDENTITY support group, access requests routed to it" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: The XAP-IAM catalog, its lanes, registration and the ISC-01 decision

**Files:**
- Create:
  - `data/collected/catalog/xap-iam.yaml`
  - `local/tests/test_iam_catalog.py`
- Modify:
  - `data/collected/roles/oracle_roles.yaml`
  - `data/collected/roles/lane_pools.yaml`
  - `data/collected/discovery.yaml`
  - `local/viewer/pillars.yaml`
  - `local/viewer/web/static/capabilities-data.js`
  - `docs/ITIL_Decisions.md`
  - `docs/BACKLOG.md`
  - `data/collected/catalog/isc.yaml` (the header comment only)

**Interfaces:**
- **Consumes:**
  - `rexflow.py --check`
  - `id_check.check_repository() -> (errors, warnings)`
  - `test_capabilities.capabilities()`
  - The IDENTITY group and `support.modules.XAP-IAM` (Task 1)
- **Produces:**
  - The L3 IDs `XAP-IAM-SSO-01`, `-SSO-02`, `-JML-01`, `-JML-02`, `-JML-03`, `-ACC-01`, `-ACC-02`, `-EXT-01` and `-EXT-02`
  - The role keys `SYS_ENTRA` and `SYS_APPS` (kind system)
  - The XAP pillar `IAM`, the lane pool `IAM`, and the fit-gap path `XAP/IAM/XAP-IAM/IAM_XAP-IAM_fit_gap.xlsx`
  - The decision heading `## ISC-01 Microsoft Entra ID is the identity provider for every application`

- [ ] **Step 1: Write the failing test.** Create `local/tests/test_iam_catalog.py`:

```python
"""Catalog XAP-IAM (Entra identity spec, 2026-11-08; decision ISC-01): sign-in, joiner, mover and leaver, access and external
users through Microsoft Entra ID, its new lanes and lane pool, its registration in pillars.yaml, discovery.yaml,
capabilities-data.js and itsm_requests.yaml, and the decision record that points to it."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import id_check  # noqa: E402
from test_capabilities import capabilities  # noqa: E402

CAT = REPO / "data" / "collected" / "catalog" / "xap-iam.yaml"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
POOLS = REPO / "data" / "collected" / "roles" / "lane_pools.yaml"
DISCOVERY = REPO / "data" / "collected" / "discovery.yaml"
PILLARS = REPO / "local" / "viewer" / "pillars.yaml"
REQUESTS = REPO / "local" / "viewer" / "itsm_requests.yaml"
DOCS = REPO / "docs"
AREAS = {"XAP-IAM-SSO": 2, "XAP-IAM-JML": 3, "XAP-IAM-ACC": 2, "XAP-IAM-EXT": 2}
NEW_ROLES = {"SYS_ENTRA": "system", "SYS_APPS": "system"}
REUSED = ["SYS_IDM", "SYS_HCM", "EMPLOYEE", "HR_SPEC", "LINE_MGR", "IT_SEC_MGR", "SECURITY_ADMIN", "SYS_ITSM", "SERVICE_DESK",
          "SYS_IT", "CUSTOMER", "PROCESS_OWNER"]
# The Entra capabilities the spec names, each with its Microsoft Learn page.
LEARN = {"entra_sso", "entra_ca", "entra_mfa", "entra_hr", "entra_inbound", "entra_scim", "entra_em", "entra_ar", "entra_sspr",
         "entra_extid", "entra_guests", "entra_lcw", "entra_revoke", "entra_oracle"}
# The only integration steps: Oracle HCM to the Entra inbound provisioning API, over OIC.
TRANSPORT = {("XAP-IAM-JML-01", "S02"), ("XAP-IAM-JML-02", "S02"), ("XAP-IAM-JML-03", "S02")}


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load(CAT)
        cls.roles = load(ROLES)["roles"]
        cls.procs = {p["id"]: p for a in cls.cat["areas"] for p in a["processes"]}

    def step(self, pid: str, sid: str) -> dict:
        return next(s for s in self.procs[pid]["steps"] if s["id"] == sid)

    def test_rexflow_check_passes(self):
        run = subprocess.run([sys.executable, "rexflow.py", "--catalog", str(CAT), "--roles", str(ROLES), "--check"],
                             cwd=REPO / "local" / "generator", capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("catalog OK: XAP-IAM", run.stdout)
        self.assertIn("4 areas, 9 L3 entries, 97 L4 process steps", run.stdout)

    def test_four_areas_in_order(self):
        self.assertEqual(self.cat["guide"]["id"], "XAP-IAM")
        self.assertEqual([a["id"] for a in self.cat["areas"]], list(AREAS))
        self.assertEqual({a["id"]: len(a["processes"]) for a in self.cat["areas"]}, AREAS)

    def test_every_process_is_a_reviewable_draft(self):
        for p in self.procs.values():
            self.assertEqual((p["node_type"], p["status"], p["relevance"]), ("process", "l4-draft", "review"), p["id"])
            self.assertTrue(p["relevance_note"], p["id"])
            self.assertTrue(p["steps"], p["id"])
            self.assertIn(p["primary_role"], self.roles, p["id"])

    def test_refs_point_to_microsoft_learn(self):
        refs = self.cat["refs"]
        self.assertLessEqual(LEARN, set(refs))
        for key in LEARN:
            self.assertTrue(refs[key]["url"].startswith("https://learn.microsoft.com/en-us/entra/"), key)
        for p in self.procs.values():
            for s in p["steps"]:
                self.assertIn(s.get("ref"), refs, (p["id"], s["id"]))

    def test_sign_in_applies_conditional_access(self):
        gate = self.step("XAP-IAM-SSO-01", "S05")
        self.assertEqual(gate["type"], "exclusiveGateway")
        self.assertEqual([(n["label"], n["to"]) for n in gate["next"]], [("Allow", "S07"), ("Require MFA", "S06"), ("Block", "E02")])
        self.assertEqual(self.step("XAP-IAM-SSO-01", "S04")["ref"], "entra_ca")

    def test_sso_02_and_acc_01_name_their_itsm_processes_and_the_identity_group(self):
        self.assertIn("ITSM-SVM-INC-01", self.step("XAP-IAM-SSO-02", "S06")["name"])
        self.assertIn("IDENTITY", self.step("XAP-IAM-SSO-02", "S08")["notes"])
        self.assertEqual(self.step("XAP-IAM-SSO-02", "S03")["ref"], "entra_sspr")   # self-service first
        self.assertIn("ITSM-SVM-REQ-01", self.step("XAP-IAM-ACC-01", "S04")["name"])
        self.assertIn("IDENTITY", self.step("XAP-IAM-ACC-01", "S05")["notes"])
        for pid, ref in (("XAP-IAM-SSO-02", "ITSM-SVM-INC-01"), ("XAP-IAM-ACC-01", "ITSM-SVM-REQ-01")):
            self.assertIn(ref, self.procs[pid]["notes"])
            self.assertIn("IDENTITY", self.procs[pid]["notes"])

    def test_jml_flows_start_in_the_hcm_lane(self):
        for pid in ("XAP-IAM-JML-01", "XAP-IAM-JML-02", "XAP-IAM-JML-03"):
            starts = [s for s in self.procs[pid]["steps"] if s["type"] == "startEvent"]
            self.assertEqual([s["lane"] for s in starts], ["SYS_HCM"], pid)
        self.assertIn("XAP-EAM-WRK-01", self.step("XAP-IAM-JML-01", "E01")["name"])   # the Octave employee record follows
        self.assertEqual(self.step("XAP-IAM-JML-03", "S04")["ref"], "entra_revoke")

    def test_integration_steps_use_oic(self):
        found = {(p["id"], s["id"]) for p in self.procs.values() for s in p["steps"] if s["lane"] == "SYS_IT"}
        self.assertEqual(found, TRANSPORT)
        for pid, sid in TRANSPORT:
            self.assertTrue(self.step(pid, sid)["notes"].startswith("Transport: OIC"), (pid, sid))
            self.assertEqual(self.step(pid, sid)["ref"], "oic")

    def test_a_guest_who_exists_is_linked_not_created_twice(self):
        gate = self.step("XAP-IAM-EXT-01", "S03")
        self.assertEqual([(n["label"], n["to"]) for n in gate["next"]], [("Yes", "S04"), ("No", "S05")])
        self.assertIn("Link", self.step("XAP-IAM-EXT-01", "S04")["name"])
        self.assertEqual(self.step("XAP-IAM-EXT-02", "S04")["lane"], "PROCESS_OWNER")   # the sponsor

    def test_roles_and_lanes(self):
        lanes = {s["lane"] for p in self.procs.values() for s in p["steps"]}
        for key, kind in NEW_ROLES.items():
            self.assertEqual(self.roles[key]["kind"], kind, key)
            self.assertIn(key, lanes, key)
        for key in REUSED:
            self.assertIn(key, self.roles, key)
            self.assertIn(key, lanes, key)
        self.assertEqual(self.roles["SYS_ENTRA"]["name"], "Microsoft Entra ID")
        idm = self.roles["SYS_IDM"]
        self.assertEqual(idm["name"], "Oracle Identity and Security Console")   # the Oracle side of SCIM provisioning
        self.assertIn("Microsoft Entra ID", idm["note"])
        self.assertIn("ISC-01", idm["note"])

    def test_no_hidden_application_is_named(self):
        # The catalog is published on the lite site, which never shows POSSE: the flows say "the permitting system".
        self.assertNotIn("posse", CAT.read_text(encoding="utf-8").lower().replace("possess", ""))


class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apps = {a["id"]: a for a in load(PILLARS)["applications"]}

    def test_xap_holds_the_identity_pillar(self):
        pillar = next(p for p in self.apps["XAP"]["pillars"] if p["id"] == "IAM")
        self.assertEqual(pillar, {"id": "IAM", "name": "Identity, sign-on and access", "modules": ["XAP-IAM"]})
        self.assertIn("2026-11-08-entra-identity-design.md", self.apps["XAP"]["note"])

    def test_discovery_registers_the_catalog(self):
        entry = next(e for e in load(DISCOVERY)["catalogs"] if e["catalog"] == "catalog/xap-iam.yaml")
        self.assertEqual(entry["fit_gap"], "../../dist/web/output/by_application/XAP/IAM/XAP-IAM/IAM_XAP-IAM_fit_gap.xlsx")

    def test_lane_pool_offers_every_lane(self):
        pool = load(POOLS)["pillars"]["IAM"]
        for key in list(NEW_ROLES) + REUSED:
            self.assertIn(key, pool)

    def test_governance_capability_lists_the_module(self):
        grc = next(c for c in capabilities() if c["id"] == "grc")
        self.assertIn("XAP-IAM", grc["modules"])
        self.assertIn("Microsoft Entra ID", grc["about"])

    def test_the_identity_group_supports_the_module(self):
        self.assertEqual(load(REQUESTS)["support"]["modules"]["XAP-IAM"], "IDENTITY")

    def test_ids_stay_unique(self):
        errors, _ = id_check.check_repository()
        self.assertEqual(errors, [])

    def test_the_decision_is_recorded(self):
        decisions = (DOCS / "ITIL_Decisions.md").read_text(encoding="utf-8")
        self.assertIn("## ISC-01 Microsoft Entra ID is the identity provider for every application", decisions)
        self.assertIn("authenticated_by", decisions)
        backlog = (DOCS / "BACKLOG.md").read_text(encoding="utf-8")
        self.assertIn("identity provider decided 2026-11-08: Microsoft Entra ID, ISC-01", backlog)
        self.assertNotIn("ISC and RMC (identity provider decision)", backlog)
        header = "".join((REPO / "data" / "collected" / "catalog" / "isc.yaml").read_text(encoding="utf-8").splitlines(True)[:6])
        self.assertIn("ISC-01", header)
        self.assertIn("XAP-IAM", header)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it.**

Run: `cd local && python -m pytest tests/test_iam_catalog.py -q`
Expected: 11 errors, 5 failures and 2 passed:
- The 11 `CatalogTests` error in `setUpClass` with `FileNotFoundError` for `xap-iam.yaml`.
- 5 `RegistrationTests` fail: `StopIteration` (no pillar IAM, no discovery entry), `KeyError: 'IAM'` (no lane pool), and `AssertionError` (grc lacks XAP-IAM; no ISC-01).
- `test_the_identity_group_supports_the_module` (Task 1) and `test_ids_stay_unique` already pass.

- [ ] **Step 3: Add the lanes.** In `data/collected/roles/oracle_roles.yaml`, make two edits.
  1. In the `SYS_IDM` entry, replace `    note: "User account creation, role provisioning and deprovisioning"` with:

```yaml
    note: "User account creation, role provisioning and deprovisioning in Oracle Fusion (the Security Console). Microsoft Entra ID is the identity provider (ISC-01, 2026-11-08): Oracle sign-in is federated with Entra ID (SYS_ENTRA) and Oracle users are provisioned from it by SCIM; whether roles come from Entra groups is open (Entra identity spec, open question 1)"
```

  2. After the last line of the file, the `SYS_PPM` note `    note: "The project portfolio tool, called PPM until a product is chosen: portfolio entries, scope baselines, status roll-up (Projects spec, 2026-11-08)"`, append:

```yaml
  SYS_ENTRA:
    name: Microsoft Entra ID
    kind: system
    note: "The identity provider for every application (ISC-01, 2026-11-08): users, groups, sign-in, Conditional Access, MFA, provisioning to applications, access packages, access reviews and External ID guests. Cloud-only; formerly Azure Active Directory"
  SYS_APPS:
    name: Application signed in to
    kind: system
    note: "Whichever application the user signs in to through Entra ID (XAP-IAM): it redirects to Entra ID, accepts the token and maps the user to its own roles (Entra identity spec, 2026-11-08)"
```

- [ ] **Step 4: Add the lane pool.** In `data/collected/roles/lane_pools.yaml`, under `pillars:`, insert this line directly before the line that starts `  RPT: [FABRIC_ADMIN,`. It then follows the `PJD` line.

```yaml
  IAM: [SYS_ENTRA, SYS_APPS, SYS_IDM, SYS_HCM, SYS_IT, SYS_ITSM, EMPLOYEE, HR_SPEC, LINE_MGR, IT_SEC_MGR, SECURITY_ADMIN, SERVICE_DESK, PROCESS_OWNER, CUSTOMER]
```

- [ ] **Step 5: Create the catalog** `data/collected/catalog/xap-iam.yaml`:

```yaml
# Process catalog -- cross-application flows, identity, sign-on and access through Microsoft Entra ID (XAP-IAM).
# Decision ISC-01 (docs/ITIL_Decisions.md; spec docs/superpowers/specs/2026-11-08-entra-identity-design.md): Microsoft Entra
# ID, formerly Azure Active Directory, is the identity provider for every application. Every application is SaaS and the
# directory is cloud-only: no on-premises Active Directory, no Entra Connect or Cloud Sync (owner, 2026-11-08). Oracle HCM
# is the source of truth for the workforce. Oracle HCM is not a built-in HR-driven provisioning source, so workers reach
# Entra ID by API-driven inbound provisioning; OIC carries that feed because Oracle is at one end (app_connections.yaml
# rule). Integration steps use the SYS_IT lane, as in XAP-SVC and XAP-PPM, and their notes start "Transport: OIC".
# Lanes: SYS_ENTRA is Microsoft Entra ID; SYS_IDM stays the Oracle Identity and Security Console (the Oracle side of SCIM
# provisioning); SYS_APPS stands for whichever application the user signs in to.
# Not a vendor guide: every step is a design proposal; refs point to the Microsoft Learn page of each Entra capability.
# Levels: L1 guide > L2 area > L3 process > L4 step

guide:
  id: XAP-IAM
  name: Identity, sign-on and access
  product: Cross-application (Microsoft Entra ID, Oracle Fusion Cloud HCM and every application that signs in through Entra ID)
  title: Sign-in, joiner, mover and leaver, access requests and reviews, and external users through Microsoft Entra ID
  target_release: unrecorded
  source_release: unrecorded
  source_doc: docs/superpowers/specs/2026-11-08-entra-identity-design.md
  source_part_no: not-applicable
  source_file: none (design proposal)
  target_index: docs/superpowers/specs/2026-11-08-entra-identity-design.md
  version_note: >-
    Design, 2026-11-08 (ISC-01). No Entra tenant is configured. SAML is recorded for every non-Microsoft application;
    SAML or OIDC is set per product at set-up. Open: whether Oracle Fusion role assignments come from Entra ID groups or
    stay in the Oracle Security Console (spec open question 1). For customers and permit applicants Microsoft Learn
    describes an external tenant (External ID for customers) as well as B2B guests in the workforce tenant; the flows
    call these accounts guest accounts and the tenant configuration is not chosen. Unreviewed.

refs:
  spec:
    title: "Microsoft Entra ID for sign-in and access, and employee and organization data for Octave EAM (design spec)"
    release: not-applicable
    url: docs/superpowers/specs/2026-11-08-entra-identity-design.md
  isc_01:
    title: "ISC-01 Microsoft Entra ID is the identity provider for every application"
    release: not-applicable
    url: docs/ITIL_Decisions.md
  isc:
    title: "Identity and Security Controls (catalog ISC)"
    release: 26D
    url: data/collected/catalog/isc.yaml
  oracle_ghr:
    title: "Using Global Human Resources, Oracle Fusion Cloud HCM"
    release: unversioned
    url: https://docs.oracle.com/en/cloud/saas/human-resources/fawhr/using-global-human-resources.pdf
  oic:
    title: "Oracle Integration Cloud: integrations and adapters (documented capability)"
    release: unrecorded
    url: https://docs.oracle.com/en/cloud/paas/application-integration/index.html
  itsm_inc:
    title: "ITSM-SVM-INC-01 Diagnose and resolve an incident (catalog ITSM-SVM)"
    release: not-applicable
    url: data/collected/catalog/itsm-svm.yaml
  itsm_req:
    title: "ITSM-SVM-REQ-01 Fulfil an access, training or data request (catalog ITSM-SVM)"
    release: not-applicable
    url: data/collected/catalog/itsm-svm.yaml
  entra_sso:
    title: "What is single sign-on in Microsoft Entra ID?"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/what-is-single-sign-on
  entra_ca:
    title: "What is Conditional Access?"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/conditional-access/overview
  entra_mfa:
    title: "How it works: Microsoft Entra multifactor authentication"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/authentication/concept-mfa-howitworks
  entra_sspr:
    title: "How it works: Microsoft Entra self-service password reset"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/authentication/concept-sspr-howitworks
  entra_hr:
    title: "What is HR-driven provisioning?"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/what-is-hr-driven-provisioning
  entra_inbound:
    title: "API-driven inbound provisioning concepts"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/inbound-provisioning-api-concepts
  entra_lcw:
    title: "What are lifecycle workflows? (joiner, mover and leaver)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/id-governance/what-are-lifecycle-workflows
  entra_scim:
    title: "Automate user provisioning and deprovisioning to SaaS applications with Microsoft Entra ID (SCIM)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/user-provisioning
  entra_oracle:
    title: "Configure Oracle Fusion ERP for automatic user provisioning with Microsoft Entra ID"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/saas-apps/oracle-fusion-erp-provisioning-tutorial
  entra_revoke:
    title: "Revoke user access in Microsoft Entra ID"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access
  entra_em:
    title: "What is entitlement management? (access packages)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/id-governance/entitlement-management-overview
  entra_ar:
    title: "What are access reviews?"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/id-governance/access-reviews-overview
  entra_extid:
    title: "Introduction to Microsoft Entra External ID"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/external-id/external-identities-overview
  entra_guests:
    title: "Monitor and clean up stale guest accounts using access reviews"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/entra/identity/users/clean-up-stale-guest-accounts

areas:
- id: XAP-IAM-SSO
  name: Sign-in
  chapter: 1
  processes:
  - id: XAP-IAM-SSO-01
    name: "Sign in to an application through Entra ID"
    node_type: process
    primary_role: EMPLOYEE
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). No Entra tenant is configured; the policies are samples."
    status: l4-draft
    notes: >-
      The application redirects the user to Entra ID, which checks the password or passkey, applies the Conditional
      Access policy (allow, require MFA or block) and returns a token. The application maps the user to its own roles.
      Microsoft products use Entra ID natively; the others are recorded as SAML (app_connections.yaml identity).
      Unreviewed.
    steps:
      - {id: S01, name: "The user opens an application", type: startEvent, lane: EMPLOYEE, ref: entra_sso, next: [S02]}
      - {id: S02, name: "Redirect the user to Entra ID with a sign-in request (SAML, OIDC or native)", type: serviceTask, lane: SYS_APPS, ref: entra_sso, next: [S03]}
      - {id: S03, name: "Check the password or passkey", type: serviceTask, lane: SYS_ENTRA, ref: entra_mfa, next: [S04]}
      - {id: S04, name: "Evaluate the Conditional Access policy for the user, application, device and location", type: serviceTask, lane: SYS_ENTRA, ref: entra_ca, next: [S05]}
      - {id: S05, name: "What does the Conditional Access policy decide?", type: exclusiveGateway, lane: SYS_ENTRA, ref: entra_ca, next: [{to: S07, label: "Allow"}, {to: S06, label: "Require MFA"}, {to: E02, label: "Block"}]}
      - {id: S06, name: "Complete multifactor authentication", type: userTask, lane: EMPLOYEE, ref: entra_mfa, next: [S07]}
      - {id: S07, name: "Issue the token to the application", type: serviceTask, lane: SYS_ENTRA, ref: entra_sso, notes: "A SAML assertion or an OIDC ID token, by the protocol set for the application.", next: [S08]}
      - {id: S08, name: "Accept the token and map the user to the application's own roles", type: serviceTask, lane: SYS_APPS, ref: entra_sso, next: [E01]}
      - {id: E01, name: "The user is signed in with the application's roles", type: endEvent, lane: SYS_APPS, ref: entra_sso}
      - {id: E02, name: "Sign-in is blocked; the user can resolve it (XAP-IAM-SSO-02)", type: endEvent, lane: SYS_ENTRA, ref: entra_ca}
  - id: XAP-IAM-SSO-02
    name: "Resolve a blocked or failing sign-in"
    node_type: process
    primary_role: EMPLOYEE
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). No Entra tenant is configured; the policies are samples."
    status: l4-draft
    notes: >-
      Self-service password reset comes first. If that does not resolve the sign-in, the user raises an ITSM incident
      (ITSM-SVM-INC-01), which is routed to the Identity and access (Entra ID) support group, IDENTITY. Unreviewed.
    steps:
      - {id: S01, name: "The user cannot sign in", type: startEvent, lane: EMPLOYEE, ref: spec, next: [S02]}
      - {id: S02, name: "Is it a forgotten password or a locked account?", type: exclusiveGateway, lane: EMPLOYEE, ref: entra_sspr, next: [{to: S03, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S03, name: "Reset the password or unlock the account through self-service password reset", type: userTask, lane: EMPLOYEE, ref: entra_sspr, next: [S04]}
      - {id: S04, name: "Verify the registered methods and apply the reset", type: serviceTask, lane: SYS_ENTRA, ref: entra_sspr, next: [S05]}
      - {id: S05, name: "Is the sign-in resolved?", type: exclusiveGateway, lane: EMPLOYEE, ref: entra_sspr, next: [{to: E01, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S06, name: "Raise an incident for the sign-in (ITSM-SVM-INC-01)", type: userTask, lane: EMPLOYEE, ref: itsm_inc, next: [S07]}
      - {id: S07, name: "Log and classify the sign-in incident", type: userTask, lane: SERVICE_DESK, ref: itsm_inc, notes: "ITSM-SVM-INT-02 Classify and prioritise a ticket.", next: [S08]}
      - {id: S08, name: "Route the incident to the Identity and access (Entra ID) support group", type: serviceTask, lane: SYS_ITSM, ref: itsm_inc, notes: "Support group IDENTITY (itsm_requests.yaml), the default for ENTRA and XAP-IAM.", next: [S09]}
      - {id: S09, name: "Diagnose the failure from the Entra sign-in log and the Conditional Access result", type: userTask, lane: IT_SEC_MGR, ref: entra_ca, next: [S10]}
      - {id: S10, name: "Fix the account, the method registration, the policy or the application assignment", type: userTask, lane: IT_SEC_MGR, ref: entra_ca, next: [E02]}
      - {id: E01, name: "The user signs in after self-service", type: endEvent, lane: EMPLOYEE, ref: entra_sspr}
      - {id: E02, name: "The incident is resolved and closed (ITSM-SVM-INC-01)", type: endEvent, lane: SYS_ITSM, ref: itsm_inc}
- id: XAP-IAM-JML
  name: Joiner, mover, leaver
  chapter: 2
  processes:
  - id: XAP-IAM-JML-01
    name: "Joiner"
    node_type: process
    primary_role: HR_SPEC
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). Oracle HCM is the source of truth for the workforce; no Entra tenant is configured."
    status: l4-draft
    notes: >-
      A hire in Oracle HCM reaches Entra ID through HR-driven provisioning, here API-driven inbound provisioning fed by
      OIC. Entra ID creates the user, adds it to groups by job and department and provisions the application accounts
      (SCIM or native). The Octave EAM employee record follows through XAP-EAM-WRK-01. Unreviewed.
    steps:
      - {id: S01, name: "A hire is completed in Oracle HCM", type: startEvent, lane: SYS_HCM, ref: oracle_ghr, notes: "Oracle: GHR-LCY-03 Hire an Employee.", next: [S02]}
      - {id: S02, name: "Send the new worker to the Entra inbound provisioning API", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end). Oracle HCM is not a built-in HR-driven provisioning source, so OIC posts a SCIM bulk request (API-driven inbound provisioning).", next: [S03]}
      - {id: S03, name: "Is the worker record accepted?", type: exclusiveGateway, lane: SYS_ENTRA, ref: entra_inbound, next: [{to: S05, label: "Yes"}, {to: S04, label: "No"}]}
      - {id: S04, name: "Correct the worker record in Oracle HCM", type: userTask, lane: HR_SPEC, ref: oracle_ghr, next: [S02]}
      - {id: S05, name: "Create the Entra user with its user principal name, employee ID, job, department and manager", type: serviceTask, lane: SYS_ENTRA, ref: entra_hr, next: [S06]}
      - {id: S06, name: "Add the user to the groups for its job and department", type: serviceTask, lane: SYS_ENTRA, ref: entra_lcw, next: [S07]}
      - {id: S07, name: "Provision the application accounts the groups grant (SCIM or native)", type: serviceTask, lane: SYS_ENTRA, ref: entra_scim, next: [S08]}
      - {id: S08, name: "Create the Oracle user account from the SCIM request", type: serviceTask, lane: SYS_IDM, ref: entra_oracle, notes: "Role assignment from Entra groups or in the Security Console is spec open question 1.", next: [S09]}
      - {id: S09, name: "Send the manager a Temporary Access Pass for the first sign-in", type: serviceTask, lane: SYS_ENTRA, ref: entra_lcw, next: [S10]}
      - {id: S10, name: "Give the new employee the Temporary Access Pass", type: userTask, lane: LINE_MGR, ref: entra_lcw, next: [S11]}
      - {id: S11, name: "Sign in for the first time and register MFA and a passkey", type: userTask, lane: EMPLOYEE, ref: entra_mfa, next: [E01]}
      - {id: E01, name: "The new employee can sign in; the Octave EAM employee record follows (XAP-EAM-WRK-01)", type: endEvent, lane: EMPLOYEE, ref: spec}
  - id: XAP-IAM-JML-02
    name: "Mover"
    node_type: process
    primary_role: HR_SPEC
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). Oracle HCM is the source of truth for the workforce; no Entra tenant is configured."
    status: l4-draft
    notes: >-
      An assignment change in Oracle HCM changes the user's Entra group membership. Application roles follow, and access
      the new job does not need is removed after the manager has had the chance to keep it. Unreviewed.
    steps:
      - {id: S01, name: "An assignment change is completed in Oracle HCM", type: startEvent, lane: SYS_HCM, ref: oracle_ghr, notes: "Oracle: GHR-EMP-04 Manage Assignments, GHR-LCY-09 Transfer a Worker Locally.", next: [S02]}
      - {id: S02, name: "Send the changed job, department and manager to the Entra inbound provisioning API", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end).", next: [S03]}
      - {id: S03, name: "Update the user's job, department and manager", type: serviceTask, lane: SYS_ENTRA, ref: entra_inbound, next: [S04]}
      - {id: S04, name: "Recalculate the group membership from the new job and department", type: serviceTask, lane: SYS_ENTRA, ref: entra_lcw, next: [S05]}
      - {id: S05, name: "Provision the roles of the new groups in each application", type: serviceTask, lane: SYS_ENTRA, ref: entra_scim, next: [S06]}
      - {id: S06, name: "Update the Oracle user's roles", type: serviceTask, lane: SYS_IDM, ref: entra_oracle, notes: "Spec open question 1.", next: [S07]}
      - {id: S07, name: "Does the user still hold access the new job does not grant?", type: exclusiveGateway, lane: SYS_ENTRA, ref: entra_ar, next: [{to: S08, label: "Yes"}, {to: E01, label: "No"}]}
      - {id: S08, name: "Confirm or remove the access the new job does not grant", type: userTask, lane: LINE_MGR, ref: entra_ar, next: [S09]}
      - {id: S09, name: "Remove the access the manager did not confirm", type: serviceTask, lane: SYS_ENTRA, ref: entra_scim, next: [E01]}
      - {id: E01, name: "Access matches the new assignment", type: endEvent, lane: SYS_ENTRA, ref: entra_lcw}
  - id: XAP-IAM-JML-03
    name: "Leaver"
    node_type: process
    primary_role: HR_SPEC
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). Oracle HCM is the source of truth for the workforce; no Entra tenant is configured."
    status: l4-draft
    notes: >-
      A termination in Oracle HCM disables the Entra account and revokes its sessions. Application accounts are disabled
      or deprovisioned, and the manager confirms the handover. Unreviewed.
    steps:
      - {id: S01, name: "A termination is completed in Oracle HCM", type: startEvent, lane: SYS_HCM, ref: oracle_ghr, notes: "Oracle: GHR-LCY-15 Terminate a Work Relationship.", next: [S02]}
      - {id: S02, name: "Send the termination and the last day to the Entra inbound provisioning API", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end).", next: [S03]}
      - {id: S03, name: "Disable the Entra account at the end of the last day", type: serviceTask, lane: SYS_ENTRA, ref: entra_lcw, next: [S04]}
      - {id: S04, name: "Revoke the user's sessions and refresh tokens", type: serviceTask, lane: SYS_ENTRA, ref: entra_revoke, next: [S05]}
      - {id: S05, name: "Remove the group memberships and access package assignments", type: serviceTask, lane: SYS_ENTRA, ref: entra_lcw, next: [S06]}
      - {id: S06, name: "Disable or deprovision the application accounts (SCIM or native)", type: serviceTask, lane: SYS_ENTRA, ref: entra_scim, next: [S07]}
      - {id: S07, name: "Inactivate the Oracle user account", type: serviceTask, lane: SYS_IDM, ref: entra_oracle, next: [S08]}
      - {id: S08, name: "Confirm the handover of the leaver's work, files and open items", type: userTask, lane: LINE_MGR, ref: spec, next: [S09]}
      - {id: S09, name: "Is the handover complete?", type: exclusiveGateway, lane: LINE_MGR, ref: spec, next: [{to: E01, label: "Yes"}, {to: S10, label: "No"}]}
      - {id: S10, name: "Reassign the remaining items", type: userTask, lane: LINE_MGR, ref: spec, next: [S08]}
      - {id: E01, name: "The leaver has no access and the work is handed over", type: endEvent, lane: SYS_ENTRA, ref: entra_revoke}
- id: XAP-IAM-ACC
  name: Access
  chapter: 3
  processes:
  - id: XAP-IAM-ACC-01
    name: "Request access to an application role"
    node_type: process
    primary_role: EMPLOYEE
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). No access packages are configured; the approvers are samples."
    status: l4-draft
    notes: >-
      The request comes through an Entra access package in My Access or through an ITSM service request
      (ITSM-SVM-REQ-01), routed to the Identity and access (Entra ID) support group, IDENTITY. The manager and then the
      role owner approve. Entra ID assigns the role, and the access expires on its end date. Unreviewed.
    steps:
      - {id: S01, name: "A user needs a role in an application", type: startEvent, lane: EMPLOYEE, ref: entra_em, next: [S02]}
      - {id: S02, name: "How is the access requested?", type: exclusiveGateway, lane: EMPLOYEE, ref: entra_em, next: [{to: S03, label: "Access package"}, {to: S04, label: "ITSM service request"}]}
      - {id: S03, name: "Request the access package for the role in My Access", type: userTask, lane: EMPLOYEE, ref: entra_em, next: [S06]}
      - {id: S04, name: "Raise a service request for access (ITSM-SVM-REQ-01)", type: userTask, lane: EMPLOYEE, ref: itsm_req, next: [S05]}
      - {id: S05, name: "Route the request to the Identity and access (Entra ID) support group, which requests the access package", type: serviceTask, lane: SYS_ITSM, ref: itsm_req, notes: "Support group IDENTITY (itsm_requests.yaml).", next: [S06]}
      - {id: S06, name: "Review the request as the user's manager", type: userTask, lane: LINE_MGR, ref: entra_em, next: [S07]}
      - {id: S07, name: "Does the manager approve?", type: exclusiveGateway, lane: LINE_MGR, ref: entra_em, next: [{to: S08, label: "Approved"}, {to: E02, label: "Rejected"}]}
      - {id: S08, name: "Review the request as the role owner", type: userTask, lane: SECURITY_ADMIN, ref: entra_em, next: [S09]}
      - {id: S09, name: "Does the role owner approve?", type: exclusiveGateway, lane: SECURITY_ADMIN, ref: entra_em, next: [{to: S10, label: "Approved"}, {to: E02, label: "Rejected"}]}
      - {id: S10, name: "Assign the role with its end date", type: serviceTask, lane: SYS_ENTRA, ref: entra_em, next: [S11]}
      - {id: S11, name: "Provision the role in the application", type: serviceTask, lane: SYS_APPS, ref: entra_scim, next: [S12]}
      - {id: S12, name: "Remove the role on its end date unless it is extended", type: serviceTask, lane: SYS_ENTRA, ref: entra_em, next: [E01]}
      - {id: E01, name: "The access ran until its end date", type: endEvent, lane: SYS_ENTRA, ref: entra_em}
      - {id: E02, name: "The request is rejected and the requester is told why", type: endEvent, lane: EMPLOYEE, ref: entra_em}
  - id: XAP-IAM-ACC-02
    name: "Review access periodically"
    node_type: process
    primary_role: IT_SEC_MGR
    relevance: review
    relevance_note: "Design (ISC-01, owner 2026-11-08). No access reviews are configured; the schedule is not set."
    status: l4-draft
    notes: >-
      An Entra access review is assigned to managers and role owners, and covers guest accounts too. Access that is not
      confirmed is removed. The results are kept as audit evidence for the ISC controls. Unreviewed.
    steps:
      - {id: S01, name: "The scheduled access review starts", type: startEvent, lane: SYS_ENTRA, ref: entra_ar, next: [S02]}
      - {id: S02, name: "Assign the review to managers and role owners, guest accounts included", type: serviceTask, lane: SYS_ENTRA, ref: entra_ar, next: [S03]}
      - {id: S03, name: "Review the access of each direct report", type: userTask, lane: LINE_MGR, ref: entra_ar, next: [S04]}
      - {id: S04, name: "Review the members of each role, guests included", type: userTask, lane: SECURITY_ADMIN, ref: entra_ar, next: [S05]}
      - {id: S05, name: "Is every assignment confirmed?", type: exclusiveGateway, lane: SYS_ENTRA, ref: entra_ar, next: [{to: S07, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S06, name: "Remove the access that was denied or not reviewed", type: serviceTask, lane: SYS_ENTRA, ref: entra_ar, next: [S07]}
      - {id: S07, name: "Keep the review decisions and results", type: serviceTask, lane: SYS_ENTRA, ref: entra_ar, next: [S08]}
      - {id: S08, name: "File the results as audit evidence for the ISC controls", type: userTask, lane: IT_SEC_MGR, ref: isc, next: [E01]}
      - {id: E01, name: "Access is confirmed and the evidence is kept", type: endEvent, lane: IT_SEC_MGR, ref: isc}
- id: XAP-IAM-EXT
  name: External users
  chapter: 4
  processes:
  - id: XAP-IAM-EXT-01
    name: "Give a customer or permit applicant a guest account"
    node_type: process
    primary_role: CUSTOMER
    relevance: review
    relevance_note: "Design (owner 2026-11-08: customers and permit applicants get guest accounts). The External ID tenant configuration is not chosen."
    status: l4-draft
    notes: >-
      The customer or applicant registers through the customer portal (Dynamics 365) or the permitting system. Entra
      External ID creates a guest account, or links the registration to the guest account that already exists, and the
      user verifies the email address. An access package limits the guest to the external-facing application. Unreviewed.
    steps:
      - {id: S01, name: "A customer or permit applicant wants to use an online service", type: startEvent, lane: CUSTOMER, ref: spec, next: [S02]}
      - {id: S02, name: "Register through the customer portal (Dynamics 365) or the permitting system", type: userTask, lane: CUSTOMER, ref: entra_extid, next: [S03]}
      - {id: S03, name: "Does a guest account already exist for this email address?", type: exclusiveGateway, lane: SYS_ENTRA, ref: entra_extid, next: [{to: S04, label: "Yes"}, {to: S05, label: "No"}]}
      - {id: S04, name: "Link the registration to the existing guest account", type: serviceTask, lane: SYS_ENTRA, ref: entra_extid, next: [S08]}
      - {id: S05, name: "Create the guest account in Entra External ID", type: serviceTask, lane: SYS_ENTRA, ref: entra_extid, next: [S06]}
      - {id: S06, name: "Send the email verification code", type: serviceTask, lane: SYS_ENTRA, ref: entra_extid, next: [S07]}
      - {id: S07, name: "Verify the email address", type: userTask, lane: CUSTOMER, ref: entra_extid, next: [S08]}
      - {id: S08, name: "Assign the access package for the external-facing application only", type: serviceTask, lane: SYS_ENTRA, ref: entra_em, next: [S09]}
      - {id: S09, name: "Sign the guest in to the external-facing application", type: serviceTask, lane: SYS_APPS, ref: entra_sso, next: [E01]}
      - {id: E01, name: "The guest uses the external-facing application only", type: endEvent, lane: CUSTOMER, ref: entra_em}
  - id: XAP-IAM-EXT-02
    name: "Remove inactive or ended guest accounts"
    node_type: process
    primary_role: PROCESS_OWNER
    relevance: review
    relevance_note: "Design (owner 2026-11-08: customers and permit applicants get guest accounts). The inactivity period is not set."
    status: l4-draft
    notes: >-
      The guest access review flags guests with no sign-in for the inactivity period, and guests whose case or permit
      has closed. The sponsor, the process owner of the external-facing application, confirms or removes each one.
      Removed guests are blocked and then deleted from Entra ID. Unreviewed.
    steps:
      - {id: S01, name: "The scheduled guest access review starts", type: startEvent, lane: SYS_ENTRA, ref: entra_guests, next: [S02]}
      - {id: S02, name: "Flag the guests with no sign-in for the inactivity period", type: serviceTask, lane: SYS_ENTRA, ref: entra_guests, next: [S03]}
      - {id: S03, name: "Flag the guests whose case or permit has closed", type: serviceTask, lane: SYS_ENTRA, ref: spec, notes: "The closed cases and permits come from the external-facing applications; the mechanism is not designed.", next: [S04]}
      - {id: S04, name: "Review each flagged guest as its sponsor", type: userTask, lane: PROCESS_OWNER, ref: entra_guests, next: [S05]}
      - {id: S05, name: "Does the sponsor keep the guest?", type: exclusiveGateway, lane: PROCESS_OWNER, ref: entra_guests, next: [{to: E01, label: "Keep"}, {to: S06, label: "Remove"}]}
      - {id: S06, name: "Block the guest's sign-in", type: serviceTask, lane: SYS_ENTRA, ref: entra_guests, next: [S07]}
      - {id: S07, name: "Delete the guest from Entra ID after the grace period", type: serviceTask, lane: SYS_ENTRA, ref: entra_guests, next: [E02]}
      - {id: E01, name: "The guest keeps access until the next review", type: endEvent, lane: SYS_ENTRA, ref: entra_guests}
      - {id: E02, name: "The guest account is deleted", type: endEvent, lane: SYS_ENTRA, ref: entra_guests}
```

- [ ] **Step 6: Validate the catalog.**

Run: `cd local/generator && python rexflow.py --catalog ../../data/collected/catalog/xap-iam.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`
Expected: `catalog OK: XAP-IAM — 4 areas, 9 L3 entries, 97 L4 process steps`

- [ ] **Step 7: Register the module.**
  - **`local/viewer/pillars.yaml`:** make two edits.
    1. In the XAP note, directly after the line that ends `(see docs/superpowers/specs/2026-11-08-projects-ppm-design.md).`, add this line at the same indentation (six spaces):

```yaml
      Added 2026-11-08 is identity, sign-on and access through Microsoft Entra ID (see docs/superpowers/specs/2026-11-08-entra-identity-design.md).
```

    2. Replace

```yaml
        modules: [XAP-PPM]
```

    with

```yaml
        modules: [XAP-PPM]
      - id: IAM
        name: Identity, sign-on and access
        modules: [XAP-IAM]
```

  - **`data/collected/discovery.yaml`:** insert these three lines directly after the line `    fit_gap: ../../dist/web/output/by_application/XAP/PJD/XAP-PPM/PJD_XAP-PPM_fit_gap.xlsx`:

```yaml
  # Identity, sign-on and access through Microsoft Entra ID (ISC-01). Design registered 2026-11-08. No questionnaire.
  - catalog: catalog/xap-iam.yaml
    fit_gap: ../../dist/web/output/by_application/XAP/IAM/XAP-IAM/IAM_XAP-IAM_fit_gap.xlsx
```

  - **`local/viewer/web/static/capabilities-data.js`:** replace the two lines

```js
  { id: "grc", name: "Governance, Risk and Security", about: "Identity and security, risk, compliance and release evidence.",
    modules: ["ISC", "RMC", "EVD", "PUR-GOV"] },
```

  with

```js
  { id: "grc", name: "Governance, Risk and Security", about: "Identity and access through Microsoft Entra ID, security, risk, compliance and release evidence.",
    modules: ["ISC", "XAP-IAM", "RMC", "EVD", "PUR-GOV"] },
```

- [ ] **Step 8: Record the decision.**
  - **`docs/ITIL_Decisions.md`:** append this section at the end of the file, after one empty line:

```markdown
## ISC-01 Microsoft Entra ID is the identity provider for every application

**Status:** Decided by the owner, 2026-11-08. Design: [superpowers/specs/2026-11-08-entra-identity-design.md](./superpowers/specs/2026-11-08-entra-identity-design.md). This settles the open "identity provider and single sign-on" item of the ISC catalog in [BACKLOG.md](./BACKLOG.md).

Microsoft Entra ID, formerly Azure Active Directory, is the identity provider for every business process and workflow. Every application is SaaS and nothing runs on site, so the directory is cloud-only: there is no on-premises Active Directory, Entra Connect or Cloud Sync. Oracle HCM is the source of truth for the workforce. Its joiner, mover and leaver events reach Entra ID through API-driven inbound provisioning over OIC, because Oracle HCM is not one of Entra's built-in HR sources.

- **Sign-in.** Every application signs in through Entra ID. Microsoft products (Dynamics 365, Fabric, Purview, Azure DevOps) use it natively. The others are recorded as SAML, which is set per product at set-up (`local/viewer/app_connections.yaml` `identity:`).
- **Accounts and access.** Entra ID provisions each application's accounts (SCIM or native). Access is requested through an access package or an ITSM service request, approved by the manager and the role owner, and reviewed periodically.
- **External users.** Customers and permit applicants get guest accounts through Entra External ID, limited to the external-facing application, and removed when they are inactive or their case or permit has closed.
- **CMDB.** `APP:ENTRA`, and an eighth relationship type, `authenticated_by` (application to `APP:ENTRA`), for each application whose protocol is decided. This amends the seven relationship types of ITIL-18. Support group `IDENTITY`, "Identity and access (Entra ID)", supports ENTRA and XAP-IAM, and every access request goes to it.
- **Flows.** Catalog XAP-IAM: sign-in, joiner, mover and leaver, access, and external users. The ISC catalog (Oracle's Securing Applications guide) is not rewritten.

**Open:** whether Oracle Fusion role assignments are provisioned from Entra ID groups or kept in the Oracle Security Console (spec open question 1). Microsoft Learn's Oracle Fusion ERP provisioning tutorial maps Oracle roles to Entra groups named after them.
```

  - **`docs/BACKLOG.md`:** make two replacements.
    1. Replace `ISC and RMC (identity provider decision)` with `ISC and RMC (identity provider decided 2026-11-08: Microsoft Entra ID, ISC-01; flows in XAP-IAM)`.
    2. Replace `ISC (identity provider and single sign-on, IT Security)` with `ISC (identity provider decided: Microsoft Entra ID, ISC-01; owners still to name, IT Security)`.
  - **`data/collected/catalog/isc.yaml`:** after the second line, `# Same schema as catalog/c2c.yaml; see README. Do not renumber IDs once questions point at them.`, add:

```yaml
# 2026-11-08: the identity provider is decided: Microsoft Entra ID for every application (ISC-01, docs/ITIL_Decisions.md).
# The cross-application sign-in, joiner-mover-leaver, access and external-user flows are XAP-IAM
# (data/collected/catalog/xap-iam.yaml). This Oracle catalog is not rewritten.
```

- [ ] **Step 9: Run the tests and the viewer check.**

Run: `cd local && python -m pytest tests/test_iam_catalog.py tests/test_capabilities.py tests/test_id_check.py tests/test_itsm_requests.py tests/test_cmdb.py tests/test_app_overview.py tests/test_unquoted_comma.py tests/test_no_client_city_wording.py tests/test_variants.py -q`
Expected: all pass. `test_iam_catalog.py` has 18 tests. `test_cmdb.py` `RepoDataTests` now also exports `MOD:XAP-IAM`, its processes and steps, and `ROLE:SYS_ENTRA` and `ROLE:SYS_APPS`.

Run: `python local/viewer/server.py --check`
Expected:
- the line `Cross-application processes / Identity, sign-on and access: 1 modules, 9 processes`
- no `ERROR` line
- exit code 0

- [ ] **Step 10: Commit.**

```bash
git add data/collected/catalog/xap-iam.yaml local/tests/test_iam_catalog.py data/collected/roles/oracle_roles.yaml data/collected/roles/lane_pools.yaml data/collected/discovery.yaml local/viewer/pillars.yaml local/viewer/web/static/capabilities-data.js docs/ITIL_Decisions.md docs/BACKLOG.md data/collected/catalog/isc.yaml
git commit -m "XAP-IAM catalog: Entra ID sign-in, joiner-mover-leaver, access and external users (9 L3, 97 steps); SYS_ENTRA and SYS_APPS lanes, lane pool and registration; decision ISC-01" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: The Map: one sign-in band across the top, and "Sign-in as a list"

**Files:**
- Modify:
  - `local/viewer/app_overview.py`
  - `local/viewer/static/appoverview.js`
  - `local/tests/test_app_overview.py`

**Interfaces:**
- **Consumes:** `identity.PROVIDER`, `identity.BAND_TEXT`, `identity.protocol_label`, `identity.provisioning_label` (Task 1), and the `identity:` section of `app_connections.yaml`.
- **Produces:**
  - `app_overview.overview_data(...)["identity"]` and `app_overview_payload(...)["identity"]`: `[{app, name, sign_in, provisioning, note}]`, the register entries of the drawn applications, in file order. `name` is the box title (the pillars.yaml name; Purview's long title).
  - Constants `ID_BAND_H = 28` and `ID_BAND_GAP = 10`; helpers `_identity_rows(config, nodes) -> list` and `_offset(data) -> int` (38 with a band, else 0).
  - SVG: `<g class="ao-identity" data-identity="ENTRA">` with a `rect.ao-idband`, a `text.ao-idname` "Identity and sign-in: Microsoft Entra ID" and a `<title>` "Identity and sign-in: Microsoft Entra ID. <name>: <sign-in> sign-in, <provisioning> provisioning; ...".
  - `appoverview.js`: `identityList(payload)`, a `details.ao-list.ao-identity-list` "Sign-in as a list (n)" with the columns Application, Sign-in, Provisioning, Note. It is left out when the payload has no `identity` rows.

- [ ] **Step 1: Write the failing tests.** In `local/tests/test_app_overview.py`, make three edits.
  1. Replace `import re\nimport sys\n` (the two lines `import re` and `import sys`) with:

```python
import re
import shutil
import subprocess
import sys
```

  2. Replace `import export_static  # noqa: E402` with:

```python
import export_static  # noqa: E402
from visibility import Visibility  # noqa: E402
```

  3. Insert this block directly before the line `class EscapingTests(unittest.TestCase):`. It ends with two empty lines.

```python
class IdentityBandTests(unittest.TestCase):
    """ISC-01 (Entra identity spec, 2026-11-08): sign-in is one band across the top of the drawing, not a line per application."""

    def setUp(self):
        self.payload = app_overview.app_overview_payload(APPS)
        self.svg = self.payload["svg"]

    def test_the_register_names_every_drawn_application(self):
        self.assertEqual({e["app"] for e in CONFIG["identity"]}, DRAWN | {"PURVIEW"})
        self.assertEqual([r["app"] for r in self.payload["identity"]], [e["app"] for e in CONFIG["identity"]])
        oracle = next(r for r in self.payload["identity"] if r["app"] == "ORACLE")
        self.assertEqual((oracle["name"], oracle["sign_in"], oracle["provisioning"]), ("Oracle Fusion Cloud", "SAML", "SCIM"))

    def test_one_band_above_the_tiers_with_each_application_in_its_title(self):
        band = re.search(r'<g class="ao-identity" data-identity="ENTRA"><rect class="ao-idband" x="[\d.]+" y="(\d+)"', self.svg)
        self.assertIsNotNone(band)
        tier_y = [float(y) for y in re.findall(r'<rect class="ao-band" x="[\d.]+" y="([\d.]+)"', self.svg)]
        self.assertTrue(tier_y and all(float(band.group(1)) < y for y in tier_y))
        self.assertIn(">Identity and sign-in: Microsoft Entra ID</text>", self.svg)
        tip = next(t for t in titles(self.svg) if t.startswith("Identity and sign-in: Microsoft Entra ID."))
        self.assertIn("Oracle Fusion Cloud: SAML sign-in, SCIM provisioning", tip)
        self.assertIn("Microsoft Fabric: native sign-in, native provisioning", tip)
        self.assertNotIn('data-node="ENTRA"', self.svg)                                        # not a box
        self.assertFalse(any("ENTRA" in (c["from"], c["to"]) for c in self.payload["connections"]))   # and no lines

    def test_no_register_no_band(self):
        config = {k: v for k, v in CONFIG.items() if k != "identity"}
        payload = app_overview.app_overview_payload(APPS, config=config)
        self.assertEqual(payload["identity"], [])
        self.assertNotIn("ao-identity", payload["svg"])
        self.assertIn('<rect class="ao-band" x="14.0" y="14"', payload["svg"])                   # the tiers keep their place

    def test_lite_leaves_the_hidden_application_out_of_the_band(self):
        vis = Visibility.load("lite")
        payload = app_overview.app_overview_payload(APPS, visibility=vis)
        self.assertNotIn("POSSE", [r["app"] for r in payload["identity"]])
        self.assertEqual(vis.find_terms(json.dumps(payload)), [])


# appoverview.js under node with a small stand-in for the page: the lists under the drawing.
AO_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
class El {
  constructor(tag) { this.tagName = tag; this.children = []; this.className = ""; this._text = ""; this.style = {}; this.hidden = false;
    this.attrs = {}; this.dataset = {}; this._html = ""; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  set innerHTML(v) { this._html = String(v); }
  get innerHTML() { return this._html; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = []; this._text = ""; this.append(...nodes); }
  querySelectorAll() { return []; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  walk() { return [this, ...this.children.flatMap((c) => c.walk())]; }
}
const ctx = { console, document: { createElement: (t) => new El(t) } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.rexAppOverview = rexAppOverview;", ctx);
const payload = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  const target = new El("div");
  await ctx.rexAppOverview.mount(target, { load: async () => payload, href: () => "" });
  const all = target.walk();
  const id = all.find((n) => n.className === "ao-list ao-identity-list");
  console.log(JSON.stringify({
    summaries: all.filter((n) => n.tagName === "summary").map((n) => n.textContent),
    identity: id ? id.walk().filter((n) => n.tagName === "tr").slice(1).map((tr) => tr.children.map((td) => td.textContent)) : null,
  }));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class IdentityListScriptTests(unittest.TestCase):
    def mount(self, payload: dict) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            harness, data = Path(tmp) / "harness.js", Path(tmp) / "payload.json"
            harness.write_text(AO_HARNESS, encoding="utf-8")
            data.write_text(json.dumps(payload), encoding="utf-8")
            run = subprocess.run(["node", str(harness), str(VIEWER / "static" / "appoverview.js"), str(data)],
                                 capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        return json.loads(run.stdout)

    def test_the_list_view_gives_each_application_its_sign_in_and_provisioning(self):
        payload = app_overview.app_overview_payload(APPS)
        out = self.mount(payload)
        self.assertEqual(out["summaries"], [f"Connections as a list ({len(payload['connections'])})",
                                            f"Sign-in as a list ({len(payload['identity'])})"])
        self.assertIn(["Oracle Fusion Cloud", "SAML", "SCIM",
                       "Oracle Fusion single sign-on federated with Entra ID; users provisioned from Entra ID (role assignment: open question 1)"],
                      out["identity"])
        self.assertEqual(len(out["identity"]), len(payload["identity"]))

    def test_an_older_payload_has_no_sign_in_list(self):
        payload = {k: v for k, v in app_overview.app_overview_payload(APPS).items() if k != "identity"}
        out = self.mount(payload)
        self.assertEqual(len(out["summaries"]), 1)
        self.assertIsNone(out["identity"])


```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_app_overview.py -q`
Expected: 5 failed or errored, all for the missing band:
- `test_the_register_names_every_drawn_application`, `test_no_register_no_band`, `test_lite_leaves_the_hidden_application_out_of_the_band` and `test_the_list_view_gives_each_application_its_sign_in_and_provisioning` with `KeyError: 'identity'`
- `test_one_band_above_the_tiers_with_each_application_in_its_title` with `AssertionError: unexpectedly None`

`test_an_older_payload_has_no_sign_in_list` already passes.

- [ ] **Step 3: Draw the band.** In `local/viewer/app_overview.py`, make ten edits.
  1. In the module docstring, replace `every remaining text is redacted."""` with:

```python
every remaining text is redacted.

Sign-in is not a line per application: the identity register (app_connections.yaml identity, ISC-01) is drawn as one band
across the top, "Identity and sign-in: Microsoft Entra ID", whose title lists each drawn application's sign-in and
provisioning, and the payload carries the same rows for the list under the drawing."""
```

  2. Replace `TOP, GAP_Y, MARGIN = 70, 18, 14` with:

```python
TOP, GAP_Y, MARGIN = 70, 18, 14
ID_BAND_H, ID_BAND_GAP = 28, 10   # the identity band across the top of the drawing, and the space under it
```

  3. Replace

```python
    data = {"nodes": nodes, "connections": conns, "hubs": config.get("hubs") or [], "tiers": _tiers(config, nodes)}
    return visibility.redact_value(data) if visibility else data
```

  with

```python
    data = {"nodes": nodes, "connections": conns, "hubs": config.get("hubs") or [], "tiers": _tiers(config, nodes),
            "identity": _identity_rows(config, nodes)}
    return visibility.redact_value(data) if visibility else data


def _identity_rows(config: dict, nodes: dict) -> list:
    """[{app, name, sign_in, provisioning, note}] for the band: the identity entries (app_connections.yaml identity, ISC-01)
    of the applications drawn, in file order. A hidden or absent application is not drawn, so it is left out."""
    rows = []
    for entry in config.get("identity") or []:
        node = nodes.get(entry.get("app"))
        if node and node["kind"] == "app":
            rows.append({"app": entry["app"], "name": node["title"], "sign_in": identity.protocol_label(entry.get("protocol")),
                         "provisioning": identity.provisioning_label(entry.get("provisioning")), "note": entry.get("note") or ""})
    return rows


def _offset(data: dict) -> int:
    """How far the tiers move down to make room for the identity band (0 without one)."""
    return ID_BAND_H + ID_BAND_GAP if data.get("identity") else 0
```

  4. In `STYLE`, replace the line `.ao-hub .ao-box{fill-opacity:.55}` with:

```text
.ao-hub .ao-box{fill-opacity:.55}
.ao-idband{fill:var(--navy-soft,#e7eef5);stroke:var(--navy,#0b3a5b);stroke-width:1.5}
.ao-idname{font-size:13px;font-weight:700;text-anchor:middle}
```

  5. In `STYLE`, replace the line `html[data-theme="dark"] .ao-hub-ais .ao-box{stroke:var(--accent,#9ec5e6)}` with:

```text
html[data-theme="dark"] .ao-hub-ais .ao-box{stroke:var(--accent,#9ec5e6)}
html[data-theme="dark"] .ao-idband{stroke:var(--accent,#9ec5e6)}
```

  6. In `_layout`, replace

```python
    tiers = []
    bottom = TOP
```

  with

```python
    tiers = []
    top = TOP + _offset(data)
    bottom = top
```

  7. In `_layout`, replace

```python
        left = x + 10 + gutter + 12
        y = TOP
```

  with

```python
        left = x + 10 + gutter + 12
        y = top
```

  8. In `_layout`, replace `                line = TOP - 14 - over * LANE` with `                line = top - 14 - over * LANE`.
  9. In `render_svg`, replace

```python
    for tier in tiers:
        out.append(f'<g class="ao-tier"><rect class="ao-band" x="{tier["x"]:.1f}" y="14" width="{tier["w"]:.1f}" '
                   f'height="{band_bottom - 14:.1f}" rx="8"/><text class="ao-tiername" x="{tier["x"] + 12:.1f}" y="36">'
                   f'{escape(tier["name"])}</text></g>')
```

  with

```python
    off = _offset(data)
    if data.get("identity"):
        # Sign-in is one band across the top (ISC-01), not a line to every application; its title lists each application.
        tip = "; ".join(f"{r['name']}: {r['sign_in']} sign-in, {r['provisioning']} provisioning" for r in data["identity"])
        out.append(f'<g class="ao-identity" data-identity="{attr(identity.PROVIDER)}"><rect class="ao-idband" x="{MARGIN}" '
                   f'y="14" width="{width - 2 * MARGIN:.1f}" height="{ID_BAND_H}" rx="6"/><text class="ao-idname" '
                   f'x="{width / 2:.1f}" y="{14 + ID_BAND_H / 2 + 5:.1f}">{escape(identity.BAND_TEXT)}</text>'
                   f'<title>{escape(identity.BAND_TEXT + ". " + tip)}</title></g>')
    for tier in tiers:
        out.append(f'<g class="ao-tier"><rect class="ao-band" x="{tier["x"]:.1f}" y="{14 + off}" width="{tier["w"]:.1f}" '
                   f'height="{band_bottom - 14 - off:.1f}" rx="8"/><text class="ao-tiername" x="{tier["x"] + 12:.1f}" '
                   f'y="{36 + off}">{escape(tier["name"])}</text></g>')
```

  10. At the end of `app_overview_payload`, replace

```python
            "applications": [n["id"] for n in nodes.values() if n["kind"] == "app"]}
```

  with

```python
            "applications": [n["id"] for n in nodes.values() if n["kind"] == "app"],
            "identity": data["identity"]}
```

- [ ] **Step 4: Add the list.** In `local/viewer/static/appoverview.js`, make two edits.
  1. Replace the line `  // load() resolves to the payload; href(link) gives the URL of a module from {path, process}, or "" for none.` with:

```js
  // Sign-in through Microsoft Entra ID (ISC-01): the band across the top of the drawing, as a table of each application's
  // sign-in and provisioning. Payloads without an identity register (an older site) get no table.
  function identityList(payload) {
    const rows = payload.identity || [];
    const details = el("details", "ao-list ao-identity-list");
    details.append(el("summary", "", "Sign-in as a list (" + rows.length + ")"));
    const wrap = el("div", "ao-table-wrap");
    wrap.style.overflowX = "auto";
    const table = el("table", "ao-table");
    const head = el("tr");
    ["Application", "Sign-in", "Provisioning", "Note"].forEach((label) => head.append(el("th", "", label)));
    const thead = el("thead");
    thead.append(head);
    table.append(thead);
    const body = el("tbody");
    for (const row of rows) {
      const tr = el("tr");
      tr.append(el("td", "", row.name), el("td", "", row.sign_in), el("td", "", row.provisioning), el("td", "", row.note));
      body.append(tr);
    }
    table.append(body);
    wrap.append(table);
    details.append(wrap);
    return details;
  }

  // load() resolves to the payload; href(link) gives the URL of a module from {path, process}, or "" for none.
```

  2. Replace `    target.replaceChildren(holder, note, list(payload, href));` with:

```js
    const lists = [list(payload, href)];
    if (payload.identity && payload.identity.length) lists.push(identityList(payload));
    target.replaceChildren(holder, note, ...lists);
```

- [ ] **Step 5: Run the tests.**

Run: `cd local && python -m pytest tests/test_app_overview.py tests/test_hide_application.py tests/test_map_page.py tests/test_wp_package.py -q`
Expected: all pass. `test_hide_application.py` builds its own config without `identity:`, so its drawings keep their old geometry.

- [ ] **Step 6: Look at the drawing once.** This writes to the scratchpad only. Run from the repository root:

```bash
python -c "import sys,yaml;sys.path.insert(0,'local/viewer');import app_overview as a;apps=yaml.safe_load(open('local/viewer/pillars.yaml',encoding='utf-8'))['applications'];p=a.app_overview_payload(apps);open(sys.argv[1],'w',encoding='utf-8').write('<html><body style=\"background:#fff\">'+p['svg']+'</body></html>');print(len(p['connections']),'connections,',len(p['identity']),'sign-in rows')" "$SCRATCH/overview.html"
```

Expected: `22 connections, 10 sign-in rows`. Open `$SCRATCH/overview.html` in Edge. Check that one band, "Identity and sign-in: Microsoft Entra ID", runs across the top above the four tier columns, that hovering it lists the ten applications, and that no box or line is drawn for Entra ID. Note what you see in the task report.

- [ ] **Step 7: Commit.**

```bash
git add local/viewer/app_overview.py local/viewer/static/appoverview.js local/tests/test_app_overview.py
git commit -m "Map: one sign-in band across the top (Identity and sign-in: Microsoft Entra ID) with each application's sign-in and provisioning on hover, and Sign-in as a list" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: The CMDB relationship `authenticated_by` and the impact analysis

**Files:**
- Modify:
  - `local/viewer/cmdb.py`
  - `local/viewer/web/static/itsm.js`
  - `local/tests/test_cmdb.py`
  - `local/tests/test_itsm_page.py`
  - `docs/ITIL_Decisions.md` (the ITIL-18 relationships line)

**Interfaces:**
- **Consumes:** the `identity:` register (Task 1) through `cmdb.load_yaml(cmdb.CONNECTIONS)`, which `site_cmdb` already passes to `build_cmdb` as `connections`.
- **Produces:**
  - `cmdb.IDENTITY_PROVIDER = "ENTRA"` and `cmdb.RELATIONSHIPS`, the eight types in this order: `contains`, `performed_by`, `integrates_with`, `runs_through`, `modelled_in`, `governed_by`, `supported_by`, `authenticated_by`.
  - Relationships `{"type": "authenticated_by", "from": "APP:<app>" or "MOD:PUR-GOV", "to": "APP:ENTRA"}` for each register entry whose protocol is not `open`, kept only when both ends are CIs of the site. They reach `data/cmdb/index.json` and `output/cmdb/cmdb_relationships.csv` by the existing writer.
  - `itsm.js` `IMPACT` includes `authenticated_by`, so a ticket's impact lists `APP:ENTRA` under Applications.

- [ ] **Step 1: Write the failing tests.**
  - **`local/tests/test_cmdb.py`:** make three edits.
    1. In `assert_sound`, replace

```python
        case.assertIn(r["type"], {"contains", "performed_by", "integrates_with", "runs_through", "modelled_in",
                                  "governed_by", "supported_by"}, r)
```

    with

```python
        case.assertIn(r["type"], set(cmdb.RELATIONSHIPS), r)
```

    2. Insert this block directly before the line `class SiteTests(unittest.TestCase):`. It ends with two empty lines.

```python
class RelationshipTypeTests(unittest.TestCase):
    def test_eight_relationship_types(self):
        # ITIL-18 had seven; ISC-01 (Entra identity spec, 2026-11-08) adds authenticated_by.
        self.assertEqual(cmdb.RELATIONSHIPS, ("contains", "performed_by", "integrates_with", "runs_through", "modelled_in",
                                              "governed_by", "supported_by", "authenticated_by"))


class IdentityTests(unittest.TestCase):
    """ISC-01: authenticated_by runs from each application whose sign-in is decided (app_connections.yaml identity,
    protocol not open) to APP:ENTRA, is dropped with a hidden application, and reaches the CSV export."""
    APPS = APPS + [{"id": "ENTRA", "name": "Microsoft Entra ID (Active Directory)", "status": "planned", "pillars": []}]
    CONNECTIONS = {**CONNECTIONS, "identity": [
        {"app": "AAA", "protocol": "saml", "provisioning": "scim", "note": "n"},
        {"app": "BEE", "protocol": "saml", "provisioning": "scim", "note": "n"},
        {"app": "FABRIC", "protocol": "open", "provisioning": "open", "note": "n"},
        {"app": "PURVIEW", "protocol": "native", "provisioning": "native", "note": "n"}]}

    def build(self, site: str) -> dict:
        vis = Visibility.from_pillars({"applications": self.APPS}, site)
        return cmdb.build_cmdb(self.APPS, CATALOGS, ROLES, self.CONNECTIONS, ROUTING, vis, shown_processes=SHOWN,
                               lane_pools=LANE_POOLS)

    @staticmethod
    def authenticated(doc: dict) -> set:
        return {(r["from"], r["to"]) for r in doc["relationships"] if r["type"] == "authenticated_by"}

    def test_each_decided_application_is_authenticated_by_entra(self):
        full = self.build("full")
        assert_sound(self, full)
        self.assertIn("APP:ENTRA", {c["ci_id"] for c in full["cis"]})
        self.assertEqual(self.authenticated(full),
                         {("APP:AAA", "APP:ENTRA"), ("APP:BEE", "APP:ENTRA"), ("MOD:PUR-GOV", "APP:ENTRA")})   # FABRIC is open

    def test_lite_drops_the_hidden_application(self):
        lite = self.build("lite")
        assert_sound(self, lite)
        self.assertEqual(self.authenticated(lite), {("APP:AAA", "APP:ENTRA"), ("MOD:PUR-GOV", "APP:ENTRA")})

    def test_the_csv_export_carries_the_relationship(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmdb.write_cmdb(self.build("full"), Path(tmp), "b1")
            rows = (Path(tmp) / "output" / "cmdb" / "cmdb_relationships.csv").read_text(encoding="utf-8").splitlines()
        self.assertIn("authenticated_by,APP:AAA,APP:ENTRA", rows)


```

    3. Insert this method into `RepoDataTests`, directly before the line `    def test_every_support_group_named_exists(self):`:

```python
    def test_entra_authenticates_every_application_whose_sign_in_is_decided(self):
        rels = {(r["from"], r["to"]) for r in self.full["relationships"] if r["type"] == "authenticated_by"}
        expected = {("MOD:PUR-GOV" if e["app"] == "PURVIEW" else f"APP:{e['app']}", "APP:ENTRA")
                    for e in cmdb.load_yaml(cmdb.CONNECTIONS)["identity"] if e["protocol"] != "open"}
        self.assertEqual(rels, expected)
        self.assertIn(("APP:ORACLE", "APP:ENTRA"), rels)
        entra = next(c for c in self.full["cis"] if c["ci_id"] == "APP:ENTRA")
        self.assertEqual((entra["class"], entra["support_group"]), ("business_application", "GRP:IDENTITY"))
        lite = {(r["from"], r["to"]) for r in self.lite["relationships"] if r["type"] == "authenticated_by"}
        self.assertNotIn(("APP:POSSE", "APP:ENTRA"), lite)
        self.assertEqual(len(lite), len(rels) - 1)

```

  - **`local/tests/test_itsm_page.py`:** make three edits to the fixture and its test.
    1. Replace `    CI("ROLE:R1", "role", "Accountant"), CI("ROLE:R2", "role", "Clerk"),` with:

```python
    CI("ROLE:R1", "role", "Accountant"), CI("ROLE:R2", "role", "Clerk"),
    CI("APP:IDP", "business_application", "Identity provider"),
```

    2. Replace `        {"type": "supported_by", "from": "APP:A1", "to": "GRP:APP1_SUPPORT"}]}` with:

```python
        {"type": "supported_by", "from": "APP:A1", "to": "GRP:APP1_SUPPORT"},
        {"type": "authenticated_by", "from": "APP:A1", "to": "APP:IDP"}]}   # ISC-01: the application signs in through IDP
```

    3. In `test_impact_is_one_hop_from_the_ci_and_its_parents`, replace `            "business_application": ["APP:A2"], "integration": ["INT:XAP-X/A1-A2-1"],` with `            "business_application": ["APP:A2", "APP:IDP"], "integration": ["INT:XAP-X/A1-A2-1"],`.

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_cmdb.py tests/test_itsm_page.py -q`
Expected:
- In `test_cmdb.py`, every test that calls `assert_sound` and `test_eight_relationship_types` fail with `AttributeError: module 'cmdb' has no attribute 'RELATIONSHIPS'`. `test_the_csv_export_carries_the_relationship` and `test_entra_authenticates_every_application_whose_sign_in_is_decided` fail with `AssertionError` (no `authenticated_by` row).
- In `test_itsm_page.py`, `test_impact_is_one_hop_from_the_ci_and_its_parents` fails: `['APP:A2'] != ['APP:A2', 'APP:IDP']`.

- [ ] **Step 3: Add the relationship.** In `local/viewer/cmdb.py`, make three edits.
  1. In the module docstring, replace

```text
INT:<catalog>/<from>-<to>-<n>, SVC:<hub>, ROLE:<role key>, GRP:<group>. Relationships: contains, performed_by,
integrates_with, runs_through, modelled_in, governed_by, supported_by.
```

  with

```text
INT:<catalog>/<from>-<to>-<n>, SVC:<hub>, ROLE:<role key>, GRP:<group>. Relationships (RELATIONSHIPS): contains,
performed_by, integrates_with, runs_through, modelled_in, governed_by, supported_by, and authenticated_by (ISC-01: an
application whose sign-in is decided in app_connections.yaml identity, to APP:ENTRA).
```

  2. Replace `HUBS = ("OIC", "AIS")` with:

```python
HUBS = ("OIC", "AIS")
IDENTITY_PROVIDER = "ENTRA"            # ISC-01: Microsoft Entra ID authenticates every application
RELATIONSHIPS = ("contains", "performed_by", "integrates_with", "runs_through", "modelled_in", "governed_by", "supported_by",
                 "authenticated_by")
```

  3. Replace `    if f"APP:{FABRIC}" in cis and f"MOD:{PURVIEW_MODULE}" in cis:` with:

```python
    # ISC-01: each application whose sign-in is decided (app_connections.yaml identity, protocol not open) is
    # authenticated by the identity provider. Kept below only when both ends are CIs of this site.
    for entry in (connections or {}).get("identity") or []:
        if entry.get("protocol") and entry["protocol"] != "open":
            rel("authenticated_by", end(entry["app"]), f"APP:{IDENTITY_PROVIDER}")

    if f"APP:{FABRIC}" in cis and f"MOD:{PURVIEW_MODULE}" in cis:
```

- [ ] **Step 4: Count it in the impact analysis.** In `local/viewer/web/static/itsm.js`, make two edits.
  1. Replace `  const IMPACT = ["integrates_with", "runs_through", "modelled_in", "performed_by"];` with `  const IMPACT = ["integrates_with", "runs_through", "modelled_in", "performed_by", "authenticated_by"];`.
  2. Replace the comment lines

```js
  // CIs one hop from the affected CI and from its parents (process, module, capability, application) by integrates_with,
  // runs_through, modelled_in and performed_by, in either direction.
```

  with

```js
  // CIs one hop from the affected CI and from its parents (process, module, capability, application) by integrates_with,
  // runs_through, modelled_in, performed_by and authenticated_by (the identity provider, ISC-01), in either direction.
```

- [ ] **Step 5: Update the ITIL-18 record.** In `docs/ITIL_Decisions.md`, replace `Relationships: contains, performed_by, integrates_with, runs_through, modelled_in, governed_by, supported_by. Outputs:` with `Relationships: contains, performed_by, integrates_with, runs_through, modelled_in, governed_by, supported_by, and authenticated_by (added by ISC-01). Outputs:`.

- [ ] **Step 6: Run the tests.**

Run: `cd local && python -m pytest tests/test_cmdb.py tests/test_itsm_page.py tests/test_itsm_catalog.py tests/test_projects.py -q`
Expected: all pass. `test_cmdb.py` has 5 new tests.

- [ ] **Step 7: Commit.**

```bash
git add local/viewer/cmdb.py local/viewer/web/static/itsm.js local/tests/test_cmdb.py local/tests/test_itsm_page.py docs/ITIL_Decisions.md
git commit -m "CMDB: eighth relationship type authenticated_by (application to APP:ENTRA) from the identity register; the Raise a request impact analysis counts it" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `data/identity.json` in every build, and the "Sign-in: ..." pill

**Files:**
- Modify:
  - `local/viewer/export_static.py`
  - `local/viewer/export_checks.py`
  - `local/viewer/web/static/data.js`
  - `local/viewer/web/static/app.js`
  - `local/viewer/web/static/capabilities.js`
  - `local/viewer/web/static/capabilities.css`
  - `local/tests/test_viewer_static.py`
  - `local/tests/test_identity.py`

**Interfaces:**
- **Consumes:** `identity.site_identity(visibility, pillars_path)` and `identity.IdentityError` (Task 1); `export_static.PILLARS`, `BuildError`, `write_json`.
- **Produces:**
  - `export_static.write_identity(out: Path, visibility: Visibility | None = None) -> None`, which writes `<out>/data/identity.json`. Full builds call it on `out`, UI-only refreshes on the stage, on both sites.
  - `export_checks.check_admin_only` also reads `data/identity.json`.
  - `rexData.identity()` reads `data/identity.json`.
  - The process page facts get `<li class="signin">` with the application's `pill`. A Capabilities module title gets `<span class="cap-pill signin">`. Neither shows for XAP or REX modules, which have no entry.

- [ ] **Step 1: Write the failing tests.**
  - **`local/tests/test_viewer_static.py`:** make two edits.
    1. Insert this method into `CheckTests`, directly before the line `    def test_admin_only_process_in_a_project_work_items_file_is_found(self):`:

```python
    def test_admin_only_process_in_identity_json_is_found(self):
        write(self.site / "data" / "identity.json", '{"applications":{"T-3":{}}}')
        self.assertEqual(checks.check_admin_only(self.site, {"T-3"}), ["admin-only process T-3 appears in data/identity.json"])

```

    2. Insert these methods into `BuildTests`, directly before the line `    def test_nothing_confidential_is_published(self):`:

```python
    def test_site_has_the_identity_register(self):
        out, _ = self.build()
        doc = json.loads((out / "data" / "identity.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["applications"]["ORACLE"]["pill"], "Sign-in: Microsoft Entra ID (SAML)")
        self.assertNotIn("build", doc)

    def test_lite_identity_register_drops_the_hidden_application(self):
        from visibility import Visibility
        vis = Visibility.load("lite")
        with tempfile.TemporaryDirectory() as tmp:
            exporter.write_identity(Path(tmp), vis)
            doc = json.loads((Path(tmp) / "data" / "identity.json").read_text(encoding="utf-8"))
            self.assertEqual(vis.check_site(Path(tmp)), [])
        self.assertNotIn("POSSE", doc["applications"])

    def test_ui_only_refresh_writes_the_identity_register(self):
        out, summary = self.build()
        exporter.write_manifest(out, summary)
        (out / "data" / "identity.json").unlink()
        exporter.update_ui(out)
        doc = json.loads((out / "data" / "identity.json").read_text(encoding="utf-8"))
        self.assertIn("ORACLE", doc["order"])

```

  - **`local/tests/test_identity.py`:** make four edits.
    1. Replace `import json\nimport sys\n` (the lines `import json` and `import sys`) with:

```python
import json
import shutil
import sys
```

    2. Replace `import identity  # noqa: E402` with:

```python
import identity  # noqa: E402
from test_mdm_page import DOM, run_node  # noqa: E402
```

    3. Replace `VIEWER = Path(__file__).resolve().parents[1] / "viewer"` with:

```python
VIEWER = Path(__file__).resolve().parents[1] / "viewer"
STATIC = VIEWER / "web" / "static"
```

    4. Insert this block directly before the line `if __name__ == "__main__":`. It ends with two empty lines.

```python
class PageTests(unittest.TestCase):
    def test_data_js_reads_identity_json(self):
        self.assertIn('identity: () => getJson("data/identity.json"),', (STATIC / "data.js").read_text(encoding="utf-8"))

    def test_the_process_page_adds_the_sign_in_fact(self):
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("rexData.identity().then((doc) => {", app)
        self.assertIn("doc.applications[proc.application_id]", app)
        self.assertIn('li.className = "signin";', app)
        self.assertIn("li.textContent = entry.pill;", app)

    def test_the_capabilities_pill_is_styled(self):
        self.assertIn(".cap-pill.signin", (STATIC / "capabilities.css").read_text(encoding="utf-8"))


CAP_HARNESS = DOM + r"""
const [script, idJson, hashArg] = [process.argv[2], process.argv[3], process.argv[4]];
const doc = JSON.parse(fs.readFileSync(idJson, "utf8"));
hash = hashArg;
const layout = [
  { id: "fin", name: "Finance", about: "", modules: [{ id: "GLG", name: "General Ledger", appId: "ORACLE",
    areas: [{ id: "GLG-JNL", name: "Journals", processes: [{ id: "GLG-JNL-01", name: "Post a journal", status: "skeleton", in_scope: true }] }] }] },
  { id: "grc", name: "Governance", about: "", modules: [{ id: "XAP-IAM", name: "Identity, sign-on and access", appId: "XAP",
    areas: [{ id: "XAP-IAM-SSO", name: "Sign-in", processes: [{ id: "XAP-IAM-SSO-01", name: "Sign in", status: "l4-draft", in_scope: true }] }] }] }];
const ctx = context({ rexData: { tree: async () => ({}), capabilityLayout: () => layout, variants: async () => null,
  mdm: async () => { throw new Error("404"); }, identity: async () => doc, moduleLabel: (m) => m.name, appPrefix: () => "" } });
vm.runInContext(fs.readFileSync(script, "utf8"), ctx);
(async () => {
  await new Promise((r) => setTimeout(r, 0));
  const title = ids["cap-main"].walk().find((n) => n.className === "cap-title");
  console.log(JSON.stringify(title.children.map((c) => [c.className, c._text])));
})();
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class CapabilitiesScriptTests(unittest.TestCase):
    def pills(self, doc: dict, where: str) -> list:
        return [text for cls, text in run_node(CAP_HARNESS, STATIC / "capabilities.js", doc, where) if cls == "cap-pill signin"]

    def test_a_module_shows_its_application_sign_in(self):
        doc = identity.identity_payload(APPS, ENTRIES)
        self.assertEqual(self.pills(doc, "#mod:GLG"), ["Sign-in: Microsoft Entra ID (SAML)"])

    def test_a_cross_application_module_and_a_capability_show_none(self):
        doc = identity.identity_payload(APPS, ENTRIES)
        self.assertEqual(self.pills(doc, "#mod:XAP-IAM"), [])
        self.assertEqual(self.pills(doc, "#cap:fin"), [])

    def test_an_open_protocol_says_to_confirm(self):
        entries = copy.deepcopy(ENTRIES)
        entry("ORACLE", entries)["protocol"] = "open"
        self.assertEqual(self.pills(identity.identity_payload(APPS, entries), "#mod:GLG"), ["Sign-in: to confirm"])


```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_viewer_static.py tests/test_identity.py -q`
Expected:
- `test_viewer_static.py`: 4 failures. `test_site_has_the_identity_register` and `test_ui_only_refresh_writes_the_identity_register` fail with `FileNotFoundError` for `data/identity.json`, `test_lite_identity_register_drops_the_hidden_application` with `AttributeError` (no `write_identity`), and `test_admin_only_process_in_identity_json_is_found` with `AssertionError` (`[]`).
- `test_identity.py`: the 3 `PageTests` fail, and `test_a_module_shows_its_application_sign_in` and `test_an_open_protocol_says_to_confirm` fail with `[] != [...]`. `test_a_cross_application_module_and_a_capability_show_none` already passes.

- [ ] **Step 3: Write the file in every build.** In `local/viewer/export_static.py`, make four edits.
  1. Replace `from mdm_model import mdm_payload  # noqa: E402` with:

```python
from identity import IdentityError, site_identity  # noqa: E402
from mdm_model import mdm_payload  # noqa: E402
```

  2. Insert this function directly before the line `def site_visibility(site: str) -> Visibility:`. It ends with two empty lines.

```python
def write_identity(out: Path, visibility: Visibility | None = None) -> None:
    """data/identity.json: sign-in and provisioning per application (app_connections.yaml identity, ISC-01), read by the
    "Sign-in: ..." pill on the Capabilities panel and the process page. Full builds and UI-only refreshes write the same
    file: it does not depend on the tree and holds no build id. A site that hides an application drops its entry, and the
    leak guard checks the file with the rest of the site."""
    try:
        doc = site_identity(visibility or Visibility(), PILLARS)
    except IdentityError as error:
        raise BuildError(str(error)) from error
    write_json(out / "data" / "identity.json", doc)


```

  3. In `update_ui`, replace

```python
        write_json(stage / "data" / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page
```

  with

```python
        write_json(stage / "data" / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page
        write_identity(stage, vis)   # sign-in per application (identity register, ISC-01): the Sign-in pill
```

  4. In `build_site`, replace

```python
    write_json(data / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page
```

  with

```python
    write_json(data / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page
    write_identity(out, vis)   # sign-in per application (identity register, ISC-01): the Sign-in pill
```

- [ ] **Step 4: Check it for admin-only processes.** In `local/viewer/export_checks.py`, replace `        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json", "projects.json"):` with `        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json", "projects.json", "identity.json"):`.

- [ ] **Step 5: Show the pill.**
  - **`local/viewer/web/static/data.js`:** replace `    mdm: () => getJson("data/mdm.json"),` with:

```js
    mdm: () => getJson("data/mdm.json"),
    // Sign-in per application (identity.py, ISC-01): the "Sign-in: ..." pill on the Capabilities panel and the process page.
    identity: () => getJson("data/identity.json"),
```

  - **`local/viewer/web/static/app.js`:** replace `  detailEl.append(crumb, title, facts);` with:

```js
  detailEl.append(crumb, title, facts);
  // Sign-in (data/identity.json, ISC-01): "Sign-in: Microsoft Entra ID (SAML)" for the process's application; none for XAP.
  if (!proc.overview && proc.application_id && rexData.identity) {
    rexData.identity().then((doc) => {
      const entry = doc && doc.applications ? doc.applications[proc.application_id] : null;
      if (!entry) return;
      const li = document.createElement("li");
      li.className = "signin";
      li.textContent = entry.pill;
      facts.append(li);
    }).catch(() => {});
  }
```

  - **`local/viewer/web/static/capabilities.js`:** make three edits.
    1. Replace `let mdmDoc = null;` with:

```js
let mdmDoc = null;
// Sign-in per application (data/identity.json, ISC-01): the "Sign-in: ..." pill on a module; null when the build has none.
let identityDoc = null;
```

    2. In `render`, replace

```js
  title.append(el("span", "cap-badge", nProc(countOf(procsOf(mod ? [mod] : cap ? cap.modules : [...model.modules.values()])))));
```

    with

```js
  title.append(el("span", "cap-badge", nProc(countOf(procsOf(mod ? [mod] : cap ? cap.modules : [...model.modules.values()])))));
  const signIn = mod && identityDoc && identityDoc.applications ? identityDoc.applications[mod.app] : null;
  if (signIn) title.append(pill("signin", signIn.pill));
```

    3. In `start`, replace

```js
    mdmDoc = rexData.mdm ? await rexData.mdm().catch(() => null) : null;
```

    with

```js
    mdmDoc = rexData.mdm ? await rexData.mdm().catch(() => null) : null;
    identityDoc = rexData.identity ? await rexData.identity().catch(() => null) : null;
```

  - **`local/viewer/web/static/capabilities.css`:** replace `.cap-pill.skeleton, .cap-pill.ref { background: var(--navy-soft); color: var(--muted); }` with:

```css
.cap-pill.skeleton, .cap-pill.ref { background: var(--navy-soft); color: var(--muted); }
.cap-pill.signin { background: var(--navy-soft); color: var(--ink); font-weight: 600; }
```

- [ ] **Step 6: Run the tests.**

Run: `cd local && python -m pytest tests/test_viewer_static.py tests/test_identity.py tests/test_mdm_page.py tests/test_projects_page.py tests/test_itsm_page.py tests/test_wp_views.py -q`
Expected: all pass. `test_identity.py` has 16 tests. `test_viewer_static.py`'s UI-only test still finds every data file other than `app_overview.json`, the ITSM files and `projects.json` untouched: `identity.json` is rewritten with the same bytes. Expect about 10 minutes.

Run: `node --test local/tests/js`
Expected: `fail 0`.

- [ ] **Step 7: Commit.**

```bash
git add local/viewer/export_static.py local/viewer/export_checks.py local/viewer/web/static/data.js local/viewer/web/static/app.js local/viewer/web/static/capabilities.js local/viewer/web/static/capabilities.css local/tests/test_viewer_static.py local/tests/test_identity.py
git commit -m "Export: data/identity.json in full, lite and UI-only builds (POSSE dropped on lite, admin-only check reads it); Sign-in: Microsoft Entra ID pill on the process page and on a Capabilities module" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: XAP-EAM-WRK-01, employees and organizations from Oracle HCM to Octave EAM

**Files:**
- Create:
  - `local/tests/test_xap_eam_catalog.py`
- Modify:
  - `data/collected/catalog/xap-eam.yaml`
  - `local/viewer/app_connections.yaml`

**Interfaces:**
- **Consumes:** `rexflow.py --check`, `cmdb.integration_ids(connections)`, and the existing roles `HR_SPEC`, `SYS_IT`, `SYS_EAM` and `SUPPORT_ANALYST`.
- **Produces:**
  - The area `XAP-EAM-WRK` (chapter 3) with the L3 `XAP-EAM-WRK-01` (11 steps)
  - The refs `oracle_ghr`, `oic`, `octave_catalog` and `xap_ukg` in `xap-eam.yaml`
  - The connection ORACLE to EAM via OIC, catalog XAP-EAM, which becomes the CMDB integration `INT:XAP-EAM/ORACLE-EAM-2`. The existing lines keep their IDs, because the new line follows the first ORACLE to EAM line.

- [ ] **Step 1: Write the failing test.** Create `local/tests/test_xap_eam_catalog.py`:

```python
"""Catalog XAP-EAM: the Octave EAM and Oracle procurement options (A and B), and the employee and organization feed from
Oracle HCM to Octave EAM for work orders (XAP-EAM-WRK-01, Entra identity spec section 6, 2026-11-08), with its OIC
connection in app_connections.yaml."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))

import cmdb  # noqa: E402

CAT = REPO / "data" / "collected" / "catalog" / "xap-eam.yaml"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
CONNECTIONS = REPO / "local" / "viewer" / "app_connections.yaml"
FEED = {"from": "ORACLE", "to": "EAM", "via": "OIC", "what": "Employees and organizations (departments, cost centres) for work orders",
        "catalog": "XAP-EAM"}


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load(CAT)
        cls.procs = {p["id"]: p for a in cls.cat["areas"] for p in a["processes"]}
        cls.wrk = cls.procs["XAP-EAM-WRK-01"]

    def step(self, sid: str) -> dict:
        return next(s for s in self.wrk["steps"] if s["id"] == sid)

    def test_rexflow_check_passes(self):
        run = subprocess.run([sys.executable, "rexflow.py", "--catalog", str(CAT), "--roles", str(ROLES), "--check"],
                             cwd=REPO / "local" / "generator", capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("catalog OK: XAP-EAM", run.stdout)
        self.assertIn("3 areas, 3 L3 entries, 80 L4 process steps", run.stdout)

    def test_the_workforce_area_follows_the_two_options(self):
        self.assertEqual([a["id"] for a in self.cat["areas"]], ["XAP-EAM-OPA", "XAP-EAM-OPB", "XAP-EAM-WRK"])
        area = self.cat["areas"][2]
        self.assertEqual((area["name"], area["chapter"]), ("Workforce and organization data for work orders", 3))
        self.assertEqual([p["id"] for p in area["processes"]], ["XAP-EAM-WRK-01"])

    def test_the_feed_is_a_reviewable_draft_modelled_on_the_ukg_feed(self):
        p = self.wrk
        self.assertEqual(p["name"], "Send employee and organization changes from Oracle HCM to Octave EAM")
        self.assertEqual((p["node_type"], p["status"], p["relevance"], p["primary_role"]), ("process", "l4-draft", "review", "HR_SPEC"))
        self.assertIn("XAP-UKG-WRK-01", p["relevance_note"])
        self.assertIn("open question 2", p["notes"])
        for s in p["steps"]:
            self.assertIn(s["ref"], self.cat["refs"], s["id"])

    def test_a_gateway_picks_create_update_or_end_date(self):
        gate = self.step("S05")
        self.assertEqual(gate["type"], "exclusiveGateway")
        self.assertEqual([(n["label"], n["to"]) for n in gate["next"]], [("Create", "S06"), ("Update", "S07"), ("End-date", "S08")])

    def test_a_leaver_is_end_dated_never_deleted(self):
        self.assertIn("never delete", self.step("S08")["name"])
        self.assertIn("history", self.step("S08")["notes"])
        self.assertIn("never deleted", self.wrk["notes"])

    def test_extract_runs_on_oic_and_errors_go_to_integration_support(self):
        for sid in ("S03", "S04"):
            self.assertEqual(self.step(sid)["lane"], "SYS_IT")
            self.assertTrue(self.step(sid)["notes"].startswith("Transport: OIC"), sid)
        self.assertIn("schedule or by event", self.step("S03")["name"])
        rejected = self.step("S10")
        self.assertEqual((rejected["lane"], rejected["next"]), ("SUPPORT_ANALYST", ["S04"]))
        self.assertIn("GRP:INTEGRATION", rejected["notes"])

    def test_options_a_and_b_are_unchanged(self):
        self.assertEqual(len(self.procs["XAP-EAM-OPA-01"]["steps"]) + len(self.procs["XAP-EAM-OPB-01"]["steps"]), 69)


class ConnectionTests(unittest.TestCase):
    def test_oracle_sends_employees_and_organizations_to_octave_over_oic(self):
        conns = load(CONNECTIONS)["connections"]
        self.assertIn(FEED, conns)
        ids = dict(zip(map(lambda c: (c["from"], c["to"], c["what"]), conns), cmdb.integration_ids(conns)))
        self.assertEqual(ids[("ORACLE", "EAM", FEED["what"])], "INT:XAP-EAM/ORACLE-EAM-2")
        self.assertEqual(ids[("EAM", "ORACLE", "Requisitions from Octave to the Oracle requisition import; receipts too in Option B")],
                         "INT:XAP-EAM/EAM-ORACLE-1")    # the existing lines keep their IDs


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it.**

Run: `cd local && python -m pytest tests/test_xap_eam_catalog.py -q`
Expected: 8 failed or errored:
- The 7 `CatalogTests` error in `setUpClass` with `KeyError: 'XAP-EAM-WRK-01'`.
- `test_oracle_sends_employees_and_organizations_to_octave_over_oic` fails with `AssertionError` (the connection is not in the list).

- [ ] **Step 3: Add the refs and the area.** In `data/collected/catalog/xap-eam.yaml`, make three edits.
  1. After the line `    url: https://docs.oracle.com/en/cloud/saas/financials/index.html` (the last line of `refs`), add:

```yaml
  oracle_ghr:
    title: Using Global Human Resources, Oracle Fusion Cloud HCM
    release: unversioned
    url: https://docs.oracle.com/en/cloud/saas/human-resources/fawhr/using-global-human-resources.pdf
  oic:
    title: "Oracle Integration Cloud: integrations and adapters (documented capability)"
    release: unrecorded
    url: https://docs.oracle.com/en/cloud/paas/application-integration/index.html
  octave_catalog:
    title: Octave EAM catalog ATN-EAM (employees and departments are not cataloged there; to confirm)
    release: "12.4"
    url: data/collected/catalog/atn-eam.yaml
  xap_ukg:
    title: XAP-UKG-WRK-01, the Oracle HCM to UKG worker feed this flow is modelled on
    release: not-applicable
    url: data/collected/catalog/xap-ukg.yaml
```

  2. After the last line of the file (`      - {id: E02, name: "Requisition not fulfilled", type: endEvent, lane: SYS_IT, ref: proposal}`, the end of XAP-EAM-OPB-01), append this block. It starts with an empty line.

```yaml

- id: XAP-EAM-WRK
  name: Workforce and organization data for work orders
  chapter: 3
  processes:
  - id: XAP-EAM-WRK-01
    name: "Send employee and organization changes from Oracle HCM to Octave EAM"
    node_type: process
    primary_role: HR_SPEC
    relevance: review
    relevance_note: "Proposal (owner, 2026-11-08: Octave EAM work orders need employees and organizations from Oracle). Design only; modelled on XAP-UKG-WRK-01."
    status: l4-draft
    notes: >-
      Octave EAM work orders name employees (labour, assigned to, requested by) and organizations (department, cost
      centre), taken from Oracle HCM, the system of record. OIC extracts the changes on a schedule or by event and maps
      them to Octave employee and department records. A terminated employee is end-dated, never deleted, so closed work
      orders keep their history. A direct OIC feed, like UKG's, until the MDS publication is decided (Entra spec open
      question 2). Unreviewed.
    steps:
      - {id: S01, name: "A worker, assignment or organization changes in Oracle HCM", type: startEvent, lane: HR_SPEC, ref: oracle_ghr, notes: "Oracle: GHR-LCY-03 Hire an Employee, GHR-EMP-04 Manage Assignments, GHR-LCY-09 Transfer a Worker Locally, GHR-LCY-15 Terminate a Work Relationship, GHR-ORG-03 departments, GHR-ORG-04 departments and cost centres.", next: [S02]}
      - {id: S02, name: "Complete the employment or organization transaction in Oracle HCM", type: userTask, lane: HR_SPEC, ref: oracle_ghr, notes: "Oracle HCM stays the system of record for workers and organizations.", next: [S03]}
      - {id: S03, name: "Extract the changed workers, assignments, departments and cost centres, on a schedule or by event", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end). The schedule or event is not decided.", next: [S04]}
      - {id: S04, name: "Map them to Octave employee and department records", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC. The Octave interface (web services or Databridge) is not chosen; modelled on XAP-UKG-WRK-01.", next: [S05]}
      - {id: S05, name: "Is the record a create, an update or an end-date?", type: exclusiveGateway, lane: SYS_IT, ref: xap_ukg, next: [{to: S06, label: "Create"}, {to: S07, label: "Update"}, {to: S08, label: "End-date"}]}
      - {id: S06, name: "Create the employee or department record in Octave", type: serviceTask, lane: SYS_EAM, ref: octave_catalog, next: [S09]}
      - {id: S07, name: "Update the employee or department record in Octave", type: serviceTask, lane: SYS_EAM, ref: octave_catalog, next: [S09]}
      - {id: S08, name: "End-date the employee or department in Octave, never delete it", type: serviceTask, lane: SYS_EAM, ref: octave_catalog, notes: "Closed work orders keep their labour, assigned-to and requested-by history.", next: [S09]}
      - {id: S09, name: "Did Octave reject the record?", type: exclusiveGateway, lane: SYS_EAM, ref: octave_catalog, next: [{to: S10, label: "Yes"}, {to: E01, label: "No"}]}
      - {id: S10, name: "Work the rejected record from the integration support queue and resend it", type: userTask, lane: SUPPORT_ANALYST, ref: proposal, notes: "The queue of the Integration support group (GRP:INTEGRATION, itsm_requests.yaml).", next: [S04]}
      - {id: E01, name: "Octave holds the current employees and departments for work orders", type: endEvent, lane: SYS_EAM, ref: octave_catalog}
```

  3. In the header comment, replace `# A6 and the 2026-10-17 follow-ups are recorded in docs/BACKLOG.md.` with:

```yaml
# A6 and the 2026-10-17 follow-ups are recorded in docs/BACKLOG.md. Added 2026-11-08 (Entra identity spec, section 6):
# XAP-EAM-WRK-01, the employees and organizations Octave work orders need, sent from Oracle HCM over OIC.
```

- [ ] **Step 4: Validate the catalog.**

Run: `cd local/generator && python rexflow.py --catalog ../../data/collected/catalog/xap-eam.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`
Expected: `catalog OK: XAP-EAM — 3 areas, 3 L3 entries, 80 L4 process steps`

- [ ] **Step 5: Add the connection.** In `local/viewer/app_connections.yaml`, insert these two lines directly after the line `  - {from: ORACLE, to: EAM, via: OIC, what: "Requisition rejections, purchase order number and status, receipts (Option A), paid invoice or voucher lines", catalog: XAP-EAM}`:

```yaml
  # XAP-EAM-WRK-01 (Entra identity spec, 2026-11-08): Octave work orders name employees and organizations taken from Oracle.
  - {from: ORACLE, to: EAM, via: OIC, what: "Employees and organizations (departments, cost centres) for work orders", catalog: XAP-EAM}
```

- [ ] **Step 6: Run the tests.**

Run: `cd local && python -m pytest tests/test_xap_eam_catalog.py tests/test_app_overview.py tests/test_cmdb.py tests/test_iam_catalog.py tests/test_unquoted_comma.py tests/test_no_client_city_wording.py tests/test_projects.py -q`
Expected: all pass. `test_app_overview.py` now draws 23 lines (the integration rule holds: Oracle is at one end, so OIC), and `test_iam_catalog.py` `test_jml_flows_start_in_the_hcm_lane` names XAP-EAM-WRK-01, which now exists.

Run: `python local/viewer/server.py --check`
Expected: the line `Cross-application processes / Procurement and payables for Octave EAM: 1 modules, 3 processes`, no `ERROR` line, and exit code 0.

- [ ] **Step 7: Commit.**

```bash
git add data/collected/catalog/xap-eam.yaml local/viewer/app_connections.yaml local/tests/test_xap_eam_catalog.py
git commit -m "XAP-EAM-WRK-01: employee and organization changes from Oracle HCM to Octave EAM over OIC (create, update, end-date, never delete); the ORACLE to EAM connection" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: MDM: the Entra employee cross-reference, the Identity group and Octave EAM as a consumer

**Files:**
- Modify:
  - `local/viewer/mdm_model.yaml`
  - `local/viewer/mdm_model.py`
  - `local/viewer/web/static/mdm.js`
  - `docs/Fabric_MDM_Canonical_Model.md`
  - `local/tests/test_mdm_page.py`

**Interfaces:**
- **Consumes:** `mdm_model.check`, `_table`, `_hidden`; `MDM_HARNESS` and `run_node` in `test_mdm_page.py`.
- **Produces:**
  - `mdm_model.CHANNELS = ("OIC", "AIS", "MDS")`.
  - An optional table key `consumers: [{system, channel, note}]`. `check()` requires all three, with `channel` in `CHANNELS`. `_table()` drops a hidden application's consumers.
  - The employee xref `Microsoft Entra ID`; the `mdm.source_system` sample row `ENTRA`; the `employee_360` group "Identity" (owner "Microsoft Entra ID") with `user_principal_name`, `entra_object_id`, `entra_source_key` and `entra_as_of`.
  - The MDM page's "Consumers" register (columns Application, Channel, Note).
  - MDM model open question 13.

- [ ] **Step 1: Write the failing tests.** In `local/tests/test_mdm_page.py`, insert this block directly before the line `if __name__ == "__main__":`. It ends with two empty lines.

```python
class IdentityAndConsumerTests(unittest.TestCase):
    """Entra identity spec (2026-11-08): the employee cross-reference from Microsoft Entra ID (source ENTRA, key object_id),
    the Identity group of employee_360, and Octave EAM as a consumer of the employee and cost centre golden records,
    over its direct OIC feed (XAP-EAM-WRK-01) until the MDS publication is decided."""

    @classmethod
    def setUpClass(cls):
        cls.model = mdm_model.load_model()
        cls.tables = {t["id"]: t for t in cls.model["tables"]}

    def test_the_employee_xref_takes_the_entra_object_id(self):
        x = next(x for x in self.tables["employee"]["xrefs"] if x["system"] == "Microsoft Entra ID")
        self.assertIn("source_system ENTRA", x["key"])
        self.assertIn("object_id", x["key"])
        self.assertIn("XAP-IAM-JML-01", x["note"])
        self.assertIn("ENTRA", [r["source_system"] for r in self.tables["source_system"]["sample_rows"]])

    def test_employee_360_has_an_identity_group_owned_by_entra(self):
        t = self.tables["employee_360"]
        group = next(g for g in t["attribute_groups"] if g["group"] == "Identity")
        self.assertEqual((group["owner"], group["columns"]),
                         ("Microsoft Entra ID", ["user_principal_name", "entra_object_id", "entra_source_key", "entra_as_of"]))
        self.assertIn("-- Identity (Microsoft Entra ID)", t["ddl"])
        self.assertIn("Microsoft Entra ID", [x["system"] for x in t["xrefs"]])
        self.assertTrue(all(row["user_principal_name"].endswith("@example.com") for row in t["sample_rows"]))

    def test_octave_eam_consumes_the_employee_and_cost_centre_records_over_oic(self):
        for tid in ("employee", "cost_centre"):
            consumers = self.tables[tid]["consumers"]
            self.assertEqual([(c["system"], c["channel"]) for c in consumers], [("Octave EAM", "OIC")], tid)
            self.assertIn("XAP-EAM-WRK-01", consumers[0]["note"])

    def test_a_consumer_needs_a_known_channel(self):
        bad = copy.deepcopy(self.model)
        next(t for t in bad["tables"] if t["id"] == "employee")["consumers"][0]["channel"] = "FTP"
        with self.assertRaises(mdm_model.ModelError):
            mdm_model.check(bad)

    def test_lite_keeps_the_consumers_and_the_entra_xref(self):
        lite = {t["id"]: t for t in mdm_model.mdm_payload(Visibility.load("lite"))["tables"]}
        self.assertEqual(lite["employee"]["consumers"][0]["system"], "Octave EAM")
        self.assertIn("Microsoft Entra ID", [x["system"] for x in lite["employee"]["xrefs"]])

    def test_the_doc_says_the_same(self):
        doc = read(REPO / "docs" / "Fabric_MDM_Canonical_Model.md")
        self.assertIn("the Microsoft Entra ID object ID", doc)
        self.assertIn("**Identity** (Microsoft Entra ID, ISC-01)", doc)
        self.assertEqual(doc.count("Consumers: Octave EAM"), 2)
        self.assertIn("\n13. ", doc)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ConsumersScriptTests(unittest.TestCase):
    def test_a_domain_table_lists_its_consumers(self):
        employee, employee_360 = run_node(MDM_HARNESS, WEB / "static" / "mdm.js", mdm_model.mdm_payload(Visibility.load("full")),
                                          json.dumps(["#employee", "#employee_360"]))
        self.assertIn("Consumers", employee["sections"])
        self.assertLess(employee["sections"].index("Cross-references"), employee["sections"].index("Consumers"))
        self.assertNotIn("Consumers", employee_360["sections"])
        self.assertEqual(employee_360["columns"], 32)


```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_mdm_page.py -q`
Expected: 7 failed or errored: `StopIteration` (no Entra xref, no Identity group), `KeyError: 'consumers'`, `ModelError` not raised, the doc assertions, and `ConsumersScriptTests` (`'Consumers' not found`). The existing tests still pass.

- [ ] **Step 3: Edit the model.** In `local/viewer/mdm_model.yaml`, make seven edits.
  1. In `cost_centre`, replace

```yaml
      - {system: Dynamics 365, key: Business unit, note: to confirm}
    sample_rows:
```

  with

```yaml
      - {system: Dynamics 365, key: Business unit, note: to confirm}
    consumers:
      - {system: Octave EAM, channel: OIC, note: "Departments and cost centres on work orders: a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-02 publication is decided"}
    sample_rows:
```

  2. In `employee`, replace

```yaml
      - {system: POSSE, key: Staff user, note: to confirm}
    sample_rows:
```

  with

```yaml
      - {system: POSSE, key: Staff user, note: to confirm}
      - {system: Microsoft Entra ID, key: "Object ID (source_system ENTRA, source_key_type object_id)", note: "The Entra user created from the worker (XAP-IAM-JML-01, ISC-01)"}
    consumers:
      - {system: Octave EAM, channel: OIC, note: "Labour, assigned to and requested by on work orders: a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-03 publication is decided"}
    sample_rows:
```

  3. In `employee_360`, replace

```yaml
      - {group: Service, owner: Dynamics 365, columns: [d365_user_id, queue_memberships, d365_source_key, d365_as_of]}
```

  with

```yaml
      - {group: Service, owner: Dynamics 365, columns: [d365_user_id, queue_memberships, d365_source_key, d365_as_of]}
      - {group: Identity, owner: Microsoft Entra ID, note: ISC-01, columns: [user_principal_name, entra_object_id, entra_source_key, entra_as_of]}
```

  4. In `employee_360`, replace

```yaml
      - {name: d365_as_of, type: TIMESTAMP, source: When the service attributes were read}
```

  with

```yaml
      - {name: d365_as_of, type: TIMESTAMP, source: When the service attributes were read}
      - {name: user_principal_name, type: STRING, source: Entra user principal name (sign-in name)}
      - {name: entra_object_id, type: STRING, source: Entra user object ID}
      - {name: entra_source_key, type: STRING, source: Source key of the identity attributes}
      - {name: entra_as_of, type: TIMESTAMP, source: When the identity attributes were read}
```

  5. In `employee_360`, replace the cross-reference line and the three sample rows

```yaml
      - {system: Dynamics 365, key: System user, note: Through mdm.employee_xref}
    sample_rows:
      - {employee_key: 1, employee_id: EMP-SAMPLE-001, job_code: JOB-SAMPLE-A, department_name: Sample Operations Dept, pay_rule: SAMPLE-HOURLY, vacation_balance_hours: "40.00", trade: Sample Mechanic, crew: CREW-SAMPLE-1, d365_user_id: null, is_current: true}
      - {employee_key: 2, employee_id: EMP-SAMPLE-002, job_code: JOB-SAMPLE-B, department_name: Sample Finance Dept, pay_rule: SAMPLE-SALARY, vacation_balance_hours: "72.50", trade: null, crew: null, d365_user_id: USR-SAMPLE-002, is_current: true}
      - {employee_key: 3, employee_id: EMP-SAMPLE-003, job_code: JOB-SAMPLE-C, department_name: Sample Fleet Dept, pay_rule: SAMPLE-HOURLY, vacation_balance_hours: "8.00", trade: Sample Electrician, crew: CREW-SAMPLE-2, d365_user_id: USR-SAMPLE-003, is_current: true}
```

  with

```yaml
      - {system: Dynamics 365, key: System user, note: Through mdm.employee_xref}
      - {system: Microsoft Entra ID, key: Object ID, note: Through mdm.employee_xref}
    sample_rows:
      - {employee_key: 1, employee_id: EMP-SAMPLE-001, job_code: JOB-SAMPLE-A, department_name: Sample Operations Dept, pay_rule: SAMPLE-HOURLY, vacation_balance_hours: "40.00", trade: Sample Mechanic, crew: CREW-SAMPLE-1, d365_user_id: null, user_principal_name: alex.example@example.com, is_current: true}
      - {employee_key: 2, employee_id: EMP-SAMPLE-002, job_code: JOB-SAMPLE-B, department_name: Sample Finance Dept, pay_rule: SAMPLE-SALARY, vacation_balance_hours: "72.50", trade: null, crew: null, d365_user_id: USR-SAMPLE-002, user_principal_name: sam.sample@example.com, is_current: true}
      - {employee_key: 3, employee_id: EMP-SAMPLE-003, job_code: JOB-SAMPLE-C, department_name: Sample Fleet Dept, pay_rule: SAMPLE-HOURLY, vacation_balance_hours: "8.00", trade: Sample Electrician, crew: CREW-SAMPLE-2, d365_user_id: USR-SAMPLE-003, user_principal_name: jordan.test@example.com, is_current: true}
```

  6. In the `employee_360` DDL, replace

```yaml
        d365_user_id STRING, queue_memberships STRING, d365_source_key STRING, d365_as_of TIMESTAMP,
```

  with

```yaml
        d365_user_id STRING, queue_memberships STRING, d365_source_key STRING, d365_as_of TIMESTAMP,
        -- Identity (Microsoft Entra ID)
        user_principal_name STRING, entra_object_id STRING, entra_source_key STRING, entra_as_of TIMESTAMP,
```

  7. In `source_system`, after the sample row `      - {source_system: D365, name: Sample Dynamics source, integration_platform: Dataverse link, is_authoring_for: customer, is_active: true}`, add:

```yaml
      - {source_system: ENTRA, name: Sample Entra ID source, integration_platform: AIS, is_authoring_for: none, is_active: true}
```

  Also extend the file's header comment: replace `# [{system, key, note}], sample_rows (three FICTIONAL rows), ddl (Spark SQL, the doc's style) and, for the domain and` with `# [{system, key, note}], optional consumers [{system, channel (OIC, AIS or MDS), note}], sample_rows (three FICTIONAL rows), ddl (Spark SQL, the doc's style) and, for the domain and`.

- [ ] **Step 4: Check and filter the consumers.** In `local/viewer/mdm_model.py`, make three edits.
  1. Replace `DOMAIN_GROUPS = ("domain", "procurement")   # golden tables: shared pattern columns, authoring system, xref table` with:

```python
DOMAIN_GROUPS = ("domain", "procurement")   # golden tables: shared pattern columns, authoring system, xref table
CHANNELS = ("OIC", "AIS", "MDS")             # how a consumer receives a golden record: a direct feed (OIC, AIS) or the MDS flow
```

  2. In `check`, replace

```python
        rows = t.get("sample_rows") or []
        if len(rows) < 3:
```

  with

```python
        for x in t.get("consumers") or []:
            if not x.get("system") or x.get("channel") not in CHANNELS or not x.get("note"):
                raise ModelError(f"{tid}: a consumer needs system, channel ({', '.join(CHANNELS)}) and note")
        rows = t.get("sample_rows") or []
        if len(rows) < 3:
```

  3. In `_table`, replace

```python
    if "inputs" in t:
        t["inputs"] = [x for x in t["inputs"] if not _hidden(vis, x.get("system"))]
```

  with

```python
    if "inputs" in t:
        t["inputs"] = [x for x in t["inputs"] if not _hidden(vis, x.get("system"))]
    if "consumers" in t:
        t["consumers"] = [x for x in t["consumers"] if not _hidden(vis, x.get("system"))]
```

  In the module docstring, replace `not redacted: its attribute groups with their columns, columns it supplies (owner), candidate inputs, cross-references, the` with `not redacted: its attribute groups with their columns, columns it supplies (owner), candidate inputs, consumers, cross-references, the`.

- [ ] **Step 5: Show them.** In `local/viewer/web/static/mdm.js`, replace

```js
      table.xref_table ? table.xref_table.location : ""));
  }
  mainEl.append(sampleBox(table), sqlBox(table));
```

with

```js
      table.xref_table ? table.xref_table.location : ""));
  }
  // Applications that use the golden record without authoring it, and how they receive it (a direct feed or MDS).
  if (table.consumers && table.consumers.length) {
    mainEl.append(register("Consumers", ["Application", "Channel", "Note"], table.consumers.map((x) => [x.system, x.channel, x.note])));
  }
  mainEl.append(sampleBox(table), sqlBox(table));
```

- [ ] **Step 6: Update the canonical model document.** In `docs/Fabric_MDM_Canonical_Model.md`, make five edits.
  1. After the line `Cross-references: cost centre codes used in UKG labour levels, Octave EAM departments and Dynamics 365 business units (*to confirm*).`, add an empty line and:

```markdown
Consumers: Octave EAM, for the departments and cost centres on work orders, through a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-02 publication is decided (MDM model open question 13).
```

  2. Replace `Cross-references: UKG person number (UKG-WFM-TKP-01 employee summary), Octave EAM employee or labour record, Dynamics 365 system user, POSSE staff user (*to confirm*).` with:

```markdown
Cross-references: UKG person number (UKG-WFM-TKP-01 employee summary), Octave EAM employee or labour record, Dynamics 365 system user, POSSE staff user (*to confirm*), and the Microsoft Entra ID object ID (`source_system` ENTRA, `source_key_type` object_id) of the Entra user created from the worker (XAP-IAM-JML-01, ISC-01).

Consumers: Octave EAM, for labour, assigned-to and requested-by on work orders, through a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-03 publication is decided (MDM model open question 13).
```

  3. In the `mdm.employee_360` row of the composites table, replace `**Service** (Dynamics 365): user, queue membership |` with `**Service** (Dynamics 365): user, queue membership. **Identity** (Microsoft Entra ID, ISC-01): user principal name, object ID |`.
  4. After the line that starts `12. Whether the procurement domains get MDS publication flows in `, add:

```markdown
13. Whether Octave EAM takes employees and organizations from the MDS-03 and MDS-02 publications instead of its direct OIC feed from Oracle HCM (XAP-EAM-WRK-01; Entra identity spec, open question 2).
```

  5. In the `mdm.source_system` row of the control tables, no change is needed: `source_system` already holds the source code, and ENTRA is one of its values.

- [ ] **Step 7: Run the tests.**

Run: `cd local && python -m pytest tests/test_mdm_page.py tests/test_projects.py tests/test_projects_page.py -q`
Expected: all pass. `test_mdm_page.py` has 7 new tests. `test_projects.py` is unchanged: no sample project's applications match "Microsoft Entra ID" in `projects.MDM_SYSTEMS`.

Run: `python local/viewer/mdm_model.py`
Expected: two lines, `full 24 tables ...` and `lite 24 tables ...`, and no error.

- [ ] **Step 8: Commit.**

```bash
git add local/viewer/mdm_model.yaml local/viewer/mdm_model.py local/viewer/web/static/mdm.js docs/Fabric_MDM_Canonical_Model.md local/tests/test_mdm_page.py
git commit -m "MDM: Entra ID object ID on the employee cross-reference (source ENTRA), Identity group in employee_360, Octave EAM as a consumer of the employee and cost centre records (direct OIC feed, open question 13)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Release and verification (the controller runs this, not a subagent)

**Files:**
- Modify:
  - `docs/superpowers/specs/2026-11-08-entra-identity-design.md` (the status line only)
- Not committed (git-ignored build output):
  - `dist/web`
  - `dist/web-lite`
  - `dist/rex-hub`
  - `dist/rex-hub.zip`

**Interfaces:**
- **Consumes:**
  - `publish_static.py --ui-only` and `export_static.py --profile lite --ui-only`
  - `visibility.py --site lite`
  - `wp_package.stage_plugin` and `wp_package.write_plugin_zip`
- **Produces:**
  - Refreshed sites and plugin
  - The release report

- [ ] **Step 1: Run the full test suite.**

Run: `cd local && python -m pytest tests -q`, then `node --test local/tests/js`
Expected: every test passes, and `fail 0`.

The run must include the test files this plan adds or changes:
- `test_identity.py` (16), `test_iam_catalog.py` (18) and `test_xap_eam_catalog.py` (8)
- `test_app_overview.py`, `test_cmdb.py`, `test_itsm_page.py`, `test_itsm_requests.py`, `test_mdm_page.py` and `test_viewer_static.py`

Confirm the three counts with `cd local && python -m pytest tests/test_identity.py tests/test_iam_catalog.py tests/test_xap_eam_catalog.py -q`. Expected: `42 passed`. If a test fails, compare it with the baseline from Task 0, Step 3. Expect about 20 minutes.

- [ ] **Step 2: Refresh the full site, UI only.** Follow the publish-static-site skill:
  - This plan asks for a UI-only refresh. Never start a full build without asking the owner.
  - Check that no other export is running. A `dist/web.build-*` folder, or a `python` process running `export_static.py`, means one is.

Run, in the background: `python local/viewer/publish_static.py --ui-only`
Expected:
- A line starting `ui-only: updated`.
- Exit code 0.
- A new line in `dist/publish_log.md`.
- `dist/web/data/identity.json` exists.

- [ ] **Step 3: Refresh the lite (WordPress) site, UI only.**

Run: `python local/viewer/export_static.py --out dist/web-lite --profile lite --ui-only`
Expected: a line starting `ui-only: updated`, and exit code 0. The refresh runs the leak guard on everything it writes, `data/identity.json` included.

- [ ] **Step 4: Check for leaks.**

Run: `python local/viewer/visibility.py --site lite dist/web-lite`
Expected: `leak guard (lite): 0 leak(s) in dist/web-lite for POSSE`.

Then run this check of the new file and the band from the repository root:

```bash
python -c "import json,sys;sys.path.insert(0,'local/viewer');from visibility import Visibility;vis=Visibility.load('lite');[print(site, len(d['order']), 'sign-in entries,', 'POSSE' in d['applications'], '| band rows:', len(o.get('identity') or []), '| hidden terms:', vis.guard_hits(json.dumps(d)) + vis.guard_hits(json.dumps(o))) for site in ('dist/web','dist/web-lite') for d in [json.load(open(site+'/data/identity.json',encoding='utf-8'))] for o in [json.load(open(site+'/data/app_overview.json',encoding='utf-8'))]]"
```

Expected:
- `dist/web 10 sign-in entries, True | band rows: <n> | hidden terms: [...]`. On the full site the guard of the lite visibility finds POSSE; that is expected there.
- `dist/web-lite 9 sign-in entries, False | band rows: <n> | hidden terms: []`. If the lite line lists any term, stop and report it.
- `<n>` is the number of the site's tree applications with an entry, plus Purview: 7 on full and 6 on lite while the trees are those of build `20261107`, which predates ITSM, PPM and ADO.

- [ ] **Step 5: Restage the WordPress plugin.** Do not deploy. Run from the repository root:

```bash
python -c "import json,shutil,sys;from pathlib import Path;sys.path.insert(0,'local/viewer');import wp_package;from visibility import Visibility;site,dest,staged=Path('dist/web-lite'),Path('dist/rex-hub'),Path('dist/rex-hub.staging');shutil.rmtree(staged,ignore_errors=True);build=json.loads((site/'build.json').read_text(encoding='utf-8'))['build'];m=wp_package.stage_plugin(site,staged,build);leaks=Visibility.load('lite').check_site(staged);print('\n'.join(leaks) or 'plugin leak guard: clean');sys.exit(1) if leaks else None;shutil.rmtree(dest,ignore_errors=True);shutil.move(str(staged),str(dest));wp_package.write_plugin_zip(dest,Path('dist/rex-hub.zip'));caps=next(dest.rglob('capabilities.js')).read_text(encoding='utf-8');ao=next(dest.rglob('appoverview.js')).read_text(encoding='utf-8');print('pill in capabilities.js:','identityDoc' in caps,'| sign-in list in appoverview.js:','Sign-in as a list' in ao)"
```

Expected:
- `plugin leak guard: clean`
- `pill in capabilities.js: True | sign-in list in appoverview.js: True`
- `dist/rex-hub.zip` rewritten

- [ ] **Step 6: Mark the spec as built, and commit.** In `docs/superpowers/specs/2026-11-08-entra-identity-design.md`, replace `Status: design approved in conversation ("proceed"), awaiting spec review.` with `Status: approved; built 2026-11-08 (plan docs/superpowers/plans/2026-11-08-entra-identity.md). UI-only refresh done; XAP-IAM, ENTRA and XAP-EAM-WRK-01 reach the sites' trees with the next full build.`

```bash
git add docs/superpowers/specs/2026-11-08-entra-identity-design.md
git commit -m "Entra identity built: identity register and sign-in band, XAP-IAM catalog, authenticated_by, IDENTITY group, Entra MDM xref, XAP-EAM-WRK-01; UI-only refresh of both sites, plugin restaged" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 7: Stop before deploying.** Do not run `deploy_wp.py`, and do not push. Report the following:
  - The result line of each step, and the counts from Step 4.
  - That a full build (about 50 minutes) is needed before several things appear on the sites. That build is the owner's call. The things that wait for it:
    - XAP-IAM and XAP-EAM-WRK-01 in the trees, the Business Processes and Capabilities pages, and the CMDB module parts
    - the ENTRA placeholder, `APP:ENTRA` and its `authenticated_by` rows in the CMDB
    - the band's rows for ITSM, PPM and Azure DevOps
  - That the WordPress deploy needs the owner to switch Wordfence off first. Then run `python local/wordpress/deploy_wp.py --plugin --data --settings` as a dry run, then again with `--apply`. `--data` carries `data/identity.json`. No new page is needed.

---

## Self-review (against the spec)

**1. Spec coverage.**

| Spec | Task |
|---|---|
| §1 application `ENTRA` "Microsoft Entra ID (Active Directory)", `status: planned`, no catalog | 1 |
| §1 `identity:` section `{app, protocol, provisioning, note}`, the value sets, the table of ten entries, `open` kept valid | 1 (`identity.py` validates; `test_identity.py` pins the table) |
| §1 SaaS only, cloud-only directory, Oracle HCM the workforce source | 1 (ENTRA note, register header), 2 (ISC-01, catalog header) |
| §1 one band on the Map, hover and list view, hidden applications left out | 3 (Plan note 14) |
| §2 XAP-IAM under XAP, pillar IAM, `l4-draft`/`review`, `rexflow --check`, Learn refs for the eight capabilities | 2 (Plan note 5 on HR-driven provisioning) |
| §2 the nine L3 flows with their gateways (allow / require MFA / block; resolved?; approvals; guest exists?) | 2 |
| §2 lanes `SYS_IDM`, `SYS_HCM`, `EMPLOYEE`, manager and security roles, `SYS_ITSM`, `SERVICE_DESK`; pool IAM; discovery.yaml | 2 (Plan notes 2 to 4) |
| §3 the "Sign-in: Microsoft Entra ID (SAML)" pill, "Sign-in: to confirm" for `open`, on the Capabilities panel and the process page | 1 (`pill_text`), 5 |
| §3 `data/identity.json` in full, lite and UI-only builds | 5 |
| §3 XAP-IAM in Business Processes and Capabilities; the ISC capability takes XAP-IAM | 2 (Plan note 7) |
| §4 `APP:ENTRA`; the eighth type `authenticated_by` for every application not `open`; the "exactly seven" tests updated; CSV export; impact analysis | 1 (`APP:ENTRA` by the normal rules), 4 |
| §4 group `IDENTITY` "Identity and access (Entra ID)"; ENTRA and XAP-IAM default to it; SSO-02 and ACC-01 route there | 1, 2 (flow steps name it; Plan note 9) |
| §4 employee_xref source ENTRA, key `object_id`; employee_360 identity group with the user principal name; sample rows fictional | 7 (Plan note 11) |
| §5 ISC-01 in docs/ITIL_Decisions.md; BACKLOG ISC row; ISC catalog header points to XAP-IAM and ISC-01 | 2, 4 (the ITIL-18 relationships line) |
| §6 XAP-EAM-WRK-01 in area XAP-EAM-WRK, modelled on XAP-UKG-WRK-01, the six flow points | 6 |
| §6 the ORACLE to EAM OIC connection | 6 |
| §6 Octave EAM a consumer of employee and cost_centre in the doc and the model; direct OIC until MDS is decided | 7 |
| §7 lite drops POSSE's entry; the leak guard covers `data/identity.json` | 1 (`identity_payload`), 5 (export and test), 8 (Step 4) |
| §7 `test_iam_catalog.py`, `test_identity.py`, the overview, cmdb, itsm_requests and mdm additions, the XAP-EAM test | 2, 1 and 5, 3, 4, 1, 7, 6 (Plan note 10) |
| §7 full build needed; Wordfence before a WordPress deploy | Notes from planning, 8 |
| Open questions 1 and 2 | 2 (catalog `version_note`, `SYS_IDM` note, ISC-01 "Open"), 6 (the WRK-01 notes), 7 (open question 13) |
| ID uniqueness (`id_check.py`) | Global Constraints, 2 (`test_ids_stay_unique`) |

No spec requirement is without a task. Plan notes 1 to 15 record the departures and the decisions they needed.

**2. Placeholder scan.**
- No step says "TBD", "TODO", "implement later" or "similar to Task N".
- Every code step carries its full code or an exact replacement, and every new file is given in full.
- Every test step lists the expected failures, and every run step its expected output.

**3. Type and name consistency.**
- `identity.PROVIDER`, `BAND_TEXT`, `protocol_label`, `provisioning_label`, `pill_text`, `identity_payload`, `site_identity` and `IdentityError` are defined in Task 1. Task 3 (`app_overview.py`) and Task 5 (`export_static.write_identity`) use them by those names.
- The payload keys `provider`, `band`, `order` and `applications[app].{name, protocol, provisioning, sign_in, provisioning_label, note, pill}` (Task 1) are what `app.js` and `capabilities.js` read (`applications[...]`, `.pill`) in Task 5 and what `test_viewer_static.py` checks.
- The band rows `{app, name, sign_in, provisioning, note}` (Task 3) are what `appoverview.js` `identityList` reads.
- `cmdb.RELATIONSHIPS` and `cmdb.IDENTITY_PROVIDER` (Task 4) are what `test_cmdb.py` reads. The register key `identity` is the same in `app_overview.py`, `cmdb.py` and `identity.py`.
- The roles `SYS_ENTRA` and `SYS_APPS` (Task 2) are the lanes of `xap-iam.yaml`, the `IAM` pool and `test_iam_catalog.py`. The owner role `IT_SEC_MGR` of `GRP:IDENTITY` (Task 1) exists in `oracle_roles.yaml`.
- The XAP pillar `IAM` gives the fit-gap path `XAP/IAM/XAP-IAM/IAM_XAP-IAM_fit_gap.xlsx` in `discovery.yaml` and `test_iam_catalog.py`.
- `mdm_model.CHANNELS` and the `consumers` key (Task 7) are what `check`, `_table`, `mdm.js` and `test_mdm_page.py` use.
