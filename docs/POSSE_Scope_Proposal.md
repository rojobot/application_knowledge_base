# POSSE: Scope Proposal

Prepared 2026-10-17. Wave 0 started the same day, on the keys and boundary in sections 2 and 4: catalog `POS-PLS`, pillar `PPLB`. The portal flow is cataloged. The other areas have no steps. A questionnaire was not written. Oracle catalogs were not reclassified.

**Decision, recorded here (2026-10-17).** POSSE is the system of record for planning, permitting, licensing and bylaw. Oracle Public Sector permitting, planning, licensing and code enforcement is not the operational system. Oracle remains the financial system of record; how POSSE fees, refunds and deposits reach it is not yet defined.

## 1. What this proposal covers

The product the company procured is **POSSE PLS** (Permitting and Licensing Software), on the Computronix POSSE Enterprise Platform, hosted as POSSE Cloud. The application id in `local/viewer/pillars.yaml` is already `POSSE`. The placeholder note that scope is undefined is out of date for the operational system; the integration points are still undefined.

Public record of the selection and the live service:

| Source | What it establishes |
|---|---|
| Client RFP, awarded 2025-05-02 to Computronix (Canada) Ltd. | A cloud Planning, Permitting, Licensing and Bylaw (PPLB) solution, using out-of-the-box templates, as a core platform for regulatory services. |
| Computronix announcement | CLIENT_NAME selected POSSE PLS for permitting, planning, licensing, inspections, code enforcement, ePlans and business intelligence, with a public portal, configurable workflow, Esri GIS, a financial-system integration, external agency review, drawing markup, mobile field work, and reporting. [CLIENT_NAME Selects POSSE PLS](https://www.computronix.com/client-selects-posse-pls-system/). |
| Computronix, 2026-07-16 | Phase 1 of the public launch is described as residential building permit applications. [EIN Presswire](https://www.einpresswire.com/article/926902004/). |

Which workflows are in production, and which are still Phase 2, is a business confirmation. It does not change the system of record.

**Not in this proposal.** Other uses of the POSSE Enterprise Platform outside PPLB. Computronix sells the platform for case and workflow work generally; CLIENT_NAME's procurement is the PPLB solution. Those other uses are out of scope until the business names them.

## 2. What I propose to catalog, after a source exists

Computronix does not publish a process guide. The public pages are product marketing. The POSSE user site (https://posse.computronix.com/Login.aspx) is login-only and is for the company's POSSE support, configuration and business analysts. There is no PDF library comparable to the Oracle 26D books or the Attune Help table of contents.

A catalog is not built from the marketing pages. The first cataloging step is to obtain a citable source: the licensed POSSE PLS user or configuration guide for the release CLIENT_NAME runs, or the company's own PPLB process list with an owner and a date. Until one of those is on disk, the structure below is a proposed boundary, not a counted catalog.

Proposed catalog id **POS-PLS** (see section 4). One catalog for the PPLB solution. Level 2 follows the modules Computronix publishes for POSSE PLS, limited to what the company's public service page and the award describe. Level 3 and level 4 are not counted.

| Proposed L2 | Vendor module | Why it is in the boundary |
|---|---|---|
| POS-PLN | Planning | Client category Planning and Growth Management; vendor Planning module |
| POS-PMT | Permitting and Inspections | Client category Permitting and Inspections; Phase 1 residential building permits |
| POS-LIC | Business and professional licensing | Client category Business Licensing, including mobile signs, lottery and liquor |
| POS-CE | Code enforcement | Client category Complaints (law enforcement and building complaints); vendor Code Enforcement |
| POS-EPN | ePlans | Named in the award as drawing and markup |
| POS-PRT | Public portal (WebUI) | Public account, apply, pay, track |
| POS-GIS | GIS | Real-time Esri integration named in the award |
| POS-MOB | Mobile and Inspection Manager | Field work for inspectors and bylaw officers, named in the award |
| POS-FIN | Financial interface | Fees taken in the portal; Oracle stays the financial record |
| POS-RPT | Reporting | Named in the award; the ThoughtSpot product name is not confirmed as licensed |

Later, and only if the business says they are in the subscription: POSSE Assistant, and system-administration or configuration-technician material. Those are not in the first catalog.

Per the project's modelling assumption, a POSSE catalog describes what POSSE does even where an Oracle guide exists for the same business. Scope does not decide what is written down. It does decide that the Oracle public-sector using guides are not the operational source.

## 3. Oracle catalogs that are not the system of record

Discovery recorded on 2026-10-05 that Public Sector Compliance and Regulation applies, and downloaded the 26D permitting, licensing, planning and code-enforcement guides. That produced four catalogs. Counts are from `data/collected/reference/Module_Scope_by_Pillar.md`.

| Catalog | Guide | What it describes | Treatment under this decision |
|---|---|---|---|
| CDP | Using Community Development Permits | Permits, inspections, plan review, contractors, payments | Not the system of record. 158 L3, not assessed. |
| PZN | Using Community Development Planning and Zoning | Planning applications | Not the system of record. 139 L3, not assessed. |
| PSR | Implementing Permitting and Licensing, plus Using Business Licenses and Using Community Development Code Enforcement | Setup for permits, planning, business licences and code enforcement | Not the operational system. Still marked in scope from 2026-10-05. |
| PFF | Implementing Your Financials Framework | Fee, billing, payment and deposit setup, and the native integration to Oracle Receivables | Not the fee engine of record. The Receivables side of a POSSE interface may still be configured in Oracle. 37 L3, not assessed. |

No catalog row was reclassified for this proposal. `relevance` flags and the viewer scope checkboxes are unchanged. Reclassification is a separate approval (section 6).

The financial boundary, as a working rule rather than a new decision: the case, the inspection, the licence and the bylaw complaint live in POSSE. The receivable, the cash and the general-ledger posting live in Oracle. PFF's native path from Oracle Permitting and Licensing into Receivables does not apply to fees that originate in POSSE. The interface itself is undesigned. The vendor announcement lists a financial-system integration as a capability of the selected product; the company's Phase 2 note says stronger connections between systems come later. Whether that interface is live is unconfirmed.

Identity is a separate open item (ISC and RMC). The public portal uses its own public account. That does not decide the workforce identity provider.

## 4. Proposed keys

Checked against `local/viewer/pillars.yaml` and `data/collected/discovery.yaml`. None of these ids are in use.

| Key | Proposal | Alternatives |
|---|---|---|
| Application | `POSSE` (already registered, `status: planned`) | none |
| Catalog | `POS-PLS` | `POSSE-PLS` |
| Pillar | `PPLB`, Planning, Permitting, Licensing and Bylaw, under `POSSE` | none proposed |
| Questionnaire prefix | `POS` | `PLS` |

`POS-PLS` follows the rule in DGM-09: a catalog that is not an existing Oracle guide takes an application prefix, as `ATN-EAM` does. Oracle catalog ids are not changed. The hyphenated id is the same pattern as `ATN-EAM`, which is already registered.

The application stays `status: planned` until the first catalog is registered. This proposal does not register it. (Superseded 2026-10-17: `POS-PLS` was registered the same day under `POSSE` / `PPLB`, and `POSSE` is no longer `status: planned`.)

## 5. Gaps and confidence

| Area | Confidence | Why |
|---|---|---|
| System of record | High | Stated for this proposal on 2026-10-17 |
| Product (POSSE PLS on the Enterprise Platform) | High | Client award and the vendor announcement |
| Which workflows are live | High | Decided 2026-10-17: all four portal categories are live. Procedures inside them are still unpublished |
| Module list as a future L2 structure | Medium | Taken from the vendor's published POSSE PLS modules, not from a contents list |
| Process steps | None | No public guide; no client process list in this repository |
| Financial interface | Low | Named as a capability; not evidenced as built |
| Release CLIENT_NAME runs | None | Not recorded |

## 6. Decisions requested

1. **Catalog boundary.** Approve the ten L2 areas in section 2 as the boundary for a future POSSE catalog, with anything outside PPLB excluded until named.
2. **Catalog id.** `POS-PLS`, or `POSSE-PLS`.
3. **Oracle public sector.** Decided 2026-10-17: CDP, PZN, PSR and PFF are not adopted as the operational system. The catalogs stay. PFF-INR stays as the Oracle Receivables pattern for a POSSE fee interface.
4. **Source.** Name the document that may be cataloged (licensed POSSE guide, or a client PPLB process list) and where it will be filed. Cataloging does not start without it.
5. **Live scope.** Decided 2026-10-17: all four categories are in production. That does not add steps. A citable process source is still required.
6. **Financial interface.** Confirm whether permit, licence and penalty fees already post to Oracle, and by what mechanism. Oracle stays the financial record either way.

## 7. What approval does not authorise

It does not authorise a catalog, a questionnaire, or edits to `discovery.yaml`. It does not authorise changing Oracle process ids, relevance flags, or generated outputs. It does not authorise installing or configuring POSSE. Those wait for an approved wave and a citable source.

## 8. Proposed waves, after the source and the decisions

- Wave 0. File the source, record the release, and inventory its contents. Stop.
- Wave 1. The categories the business confirms are in production. Smallest confirmed set if they do not want all four at once; residential building permits are the only category a vendor release has named as launched.
- Wave 2. The remaining in-boundary modules (licensing, planning, complaints, ePlans, GIS, mobile).
- Wave 3. The financial interface, once the mechanism is known, crosswalked to Oracle Receivables and General Ledger. Not a copy of PFF.
