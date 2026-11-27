# Microsoft Entra ID (Active Directory) for sign-in and access, and employee and organization data for Octave EAM

Date: 2026-11-08. Status: approved; built 2026-11-09 (plan docs/superpowers/plans/2026-11-08-entra-identity.md). UI-only refresh done; XAP-IAM, ENTRA and XAP-EAM-WRK-01 reach the sites' trees with the next full build. Runs after the Projects plan
(docs/superpowers/plans/2026-11-08-projects-ppm.md). Both change app_connections.yaml, the catalogs registry, the CMDB and the
ITSM routing.

## Purpose

Microsoft Entra ID, formerly Azure Active Directory, becomes the identity provider for every business process and
workflow. Users sign in to each application through Entra ID. Accounts follow the employee's life in Oracle HCM: joiner,
mover and leaver. Access is requested, approved and reviewed in one place. This settles the open "identity provider and
single sign-on" decision of the ISC catalog (docs/BACKLOG.md).

The owner also noted that Octave EAM needs employee and organization details from Oracle for its work orders (§6).

Out of scope:
- sign-in to the Business Process Hub site itself;
- a real Entra tenant or configuration;
- editing existing L4 flows to add a sign-in step.

## 1. Application and the Map

- `local/viewer/pillars.yaml`: a new application `ENTRA`, "Microsoft Entra ID (Active Directory)", with `status: planned`.
  It has no catalog of its own; its flows are in XAP-IAM (§2).
- `local/viewer/app_connections.yaml` gets a new section, `identity:`. It has one entry per application:
  - `{app, protocol, provisioning, note}`
  - `protocol` is `native`, `saml` or `oidc`, or `open` (open question).
  - `provisioning` is `scim`, `native`, `none` or `open`.

| App | protocol | provisioning | note |
| --- | --- | --- | --- |
| D365, FABRIC, PURVIEW, ADO | native | native | Microsoft products use Entra ID directly |
| ORACLE | saml | scim | Oracle Fusion single sign-on federated with Entra ID; users provisioned from Entra ID (role assignment: open question 1) |
| UKG, EAM, POSSE, PPM, ITSM | saml | scim | The owner confirmed (2026-11-08) that every application supports single sign-on and automatic account creation. SAML or OIDC is set per product at set-up; SAML is recorded. |

Every application is SaaS, and there is no on-premises Active Directory, according to the owner on 2026-11-08. "Active
Directory" here means the cloud directory, Microsoft Entra ID. There is no Entra Connect or Cloud Sync. Oracle HCM is the
source of truth for the workforce, also confirmed by the owner on 2026-11-08. The `open` values stay valid in the schema
for future applications.

- On the Map, sign-in is drawn as one band across the top of the drawing: "Identity and sign-in: Microsoft Entra ID". It
  is not drawn as a line to every application. Hovering the band, or reading the list view, gives each application with
  its protocol and provisioning. Applications hidden on a site are left out of the band's list.

## 2. Sample flows: catalog XAP-IAM

`data/collected/catalog/xap-iam.yaml` is module `XAP-IAM` under application XAP, pillar `IAM` "Identity, sign-on and access".
- Every process has `status: l4-draft` and `relevance: review`, as in XAP-RPT.
- It must pass `rexflow.py --check`.
- `refs` describe Microsoft Entra capabilities: single sign-on, Conditional Access, MFA, HR-driven provisioning, SCIM app
  provisioning, entitlement management access packages, access reviews and self-service password reset. Each points to
  its Microsoft Learn page.

| Area | L3 | Flow (L4 summary) |
| --- | --- | --- |
| SSO Sign-in | XAP-IAM-SSO-01 Sign in to an application through Entra ID | The user opens the application, which redirects to Entra ID. Entra ID checks the password or passkey, MFA and the Conditional Access policy (gateway: allow, require MFA, block), then returns a token. The application maps the user to its own roles. |
| SSO | XAP-IAM-SSO-02 Resolve a blocked or failing sign-in | Self-service password reset first (gateway: resolved?). If not resolved, an ITSM incident (ITSM-SVM-INC-01) is routed to the Identity support group. |
| JML Joiner, mover, leaver | XAP-IAM-JML-01 Joiner | A hire in Oracle HCM is read by Entra HR-driven provisioning. The Entra user is created, with groups by job and department. Application accounts are provisioned (SCIM or native). The EAM employee record follows through §6. |
| JML | XAP-IAM-JML-02 Mover | An assignment change in Oracle HCM changes Entra group membership. Application roles follow, and access the new job does not need is removed. |
| JML | XAP-IAM-JML-03 Leaver | A termination in Oracle HCM disables the Entra account and revokes sessions. Application accounts are disabled or deprovisioned, and the manager confirms the handover. |
| ACC Access | XAP-IAM-ACC-01 Request access to an application role | The request comes through an Entra access package or an ITSM service request (ITSM-SVM-REQ-01). The manager and the role owner approve (gateway). Entra assigns the role, and the access expires on its end date. |
| ACC | XAP-IAM-ACC-02 Review access periodically | An Entra access review is assigned to managers and role owners, and covers guest accounts too. Access that is not confirmed is removed. Results are kept as audit evidence for the ISC controls. |
| EXT External users | XAP-IAM-EXT-01 Give a customer or permit applicant a guest account | The customer or applicant registers through the customer portal (Dynamics 365) or the permitting system. Entra External ID creates a guest account, which the user verifies by email. Access is limited to the external-facing application by an access package. A gateway checks whether the guest already exists and links to that account if so. |
| EXT | XAP-IAM-EXT-02 Remove inactive or ended guest accounts | Guests with no sign-in for the inactivity period, or whose case or permit has closed, are flagged by the access review. The sponsor confirms or removes them, and removed guests are deleted from Entra ID. |

- Lanes: `SYS_IDM` (its note becomes "Microsoft Entra ID"), `SYS_HCM`, `EMPLOYEE`, the existing manager and security
  roles (named in the plan from oracle_roles.yaml), `SYS_ITSM` and `SERVICE_DESK`.
- New lane pool `IAM`. Registered in discovery.yaml.

## 3. Viewer

- **Capabilities panel and process page:** each shows a fact pill, "Sign-in: Microsoft Entra ID (SAML)". The protocol is
  the application's `identity:` entry; an application with `open` shows "Sign-in: to confirm". The data
  comes from a small export, `data/identity.json`, written in full, lite and UI-only builds.
- **Map:** gets the band (§1).
- **XAP-IAM:** appears in Business Processes and Capabilities like the other XAP modules. The existing "Identity and
  security controls" capability also claims area XAP-IAM-*.

## 4. CMDB, ITSM and MDM

- **CMDB:**
  - Adds `APP:ENTRA`.
  - Adds an eighth relationship type, `authenticated_by` (application → `APP:ENTRA`), for every application whose
    protocol is not `open`. This amends the ITSM plan's "exactly seven" rule.
  - The CSV export and the Raise a request impact analysis include the new relationship.
- **ITSM:**
  - Adds support group `IDENTITY` "Identity and access (Entra ID)".
  - ENTRA and XAP-IAM default to it.
  - SSO-02 and ACC-01 route there.
- **MDM:**
  - mdm.employee_xref gains source `ENTRA`, with key `object_id`.
  - The employee_360 identity group notes the Entra user principal name as an attribute owned by Entra ID.
  - Sample rows stay fictional.

## 5. Decision record and documentation

- **Decision record:** a new decision, ISC-01 "Microsoft Entra ID is the identity provider for every application", in
  docs/ITIL_Decisions.md. The ITIL decisions file already holds the operating decisions. The BACKLOG ISC row says the
  identity provider is decided.
- **ISC catalog:** it is not rewritten. Its header note points to XAP-IAM and ISC-01.

## 6. Employee and organization details from Oracle to Octave EAM

Octave EAM work orders need employees (labour, assigned-to, requested-by) and organizations (department, cost centre),
taken from Oracle.

- **New process:** XAP-EAM-WRK-01 "Send employee and organization changes from Oracle HCM to Octave EAM". It goes in a new
  area `XAP-EAM-WRK`, "Workforce and organization data for work orders", in data/collected/catalog/xap-eam.yaml. It is
  modelled on XAP-UKG-WRK-01:
  1. A worker, assignment or organization change in Oracle HCM is extracted on a schedule or by event.
  2. OIC maps it to Octave employee and department records.
  3. A gateway checks for create, update or end-date.
  4. Octave updates the records.
  5. Errors go to the integration support queue.
  6. A terminated employee is end-dated, never deleted, so closed work orders keep their history.
- **app_connections.yaml:** gets `{from: ORACLE, to: EAM, via: OIC, what: "Employees and organizations (departments, cost
  centres) for work orders", catalog: XAP-EAM}`.
- **MDM:** in docs/Fabric_MDM_Canonical_Model.md and mdm_model.yaml, Octave EAM is listed as a consumer of the employee
  and cost_centre golden records. The feed stays a direct OIC interface, as UKG's does, until the MDS publication is
  decided (open question 2).

## 7. Lite site and tests

- **Lite site:** POSSE's `identity:` entry is dropped on lite, and the leak guard covers data/identity.json.
- **Tests:**
  - test_iam_catalog.py: catalog check, reviewable drafts, SSO-02 and ACC-01 name their ITSM processes, JML flows start in
    the SYS_HCM lane.
  - test_identity.py: every pillars.yaml application except XAP and REX has an `identity:` entry, the values are valid,
    and lite drops hidden applications.
  - Additions to the overview (band), cmdb (`authenticated_by`), itsm_requests (IDENTITY group) and mdm tests.
  - test_xap_eam updates for WRK-01 and the new connection.
- **Release:** XAP-IAM and the XAP-EAM change reach the sites only after a full build (about 50 minutes). A WordPress
  deploy needs Wordfence turned off by the owner first.

## Answered by the owner (2026-11-08)

- **Directory:** everything is SaaS, nothing is on site, and the directory is cloud-only (Entra ID).
- **Single sign-on:** every application supports it, with automatic account creation.
- **External users:** customers and permit applicants get guest accounts (XAP-IAM-EXT-01 and EXT-02).
- **Workforce source:** Oracle HCM is the source of truth.

## Answered by the owner (2026-11-10)

- **Oracle roles (was open question 1):** Oracle Fusion role assignments stay in the Oracle Security Console. They are
  shared so other applications can link functionality and reporting to them.
- **Octave EAM workforce data (was open question 2):** taking employee and organization data from the Fabric MDM golden
  records is listed as an option. The direct OIC feed (XAP-EAM-WRK-01) stays the design until the option is chosen.

## Open questions

None. Both are answered above (2026-11-10).
