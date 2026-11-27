# Module Scope by Pillar

**As of:** 2026-10-06
**Sources:** `discovery.yaml` (registered catalogs), `viewer/pillars.yaml` (pillar grouping), `sprints/ERP_SCM_HCM_Detailed_Backlog.md` and `IT_Leadership_Overview.md` (scope status), and the Oracle Help Center "All Books" pages (checked 2026-10-06, listed at the end).

**Scope rule:** every module stays in scope until the business confirms otherwise. A `review` flag is an analyst proposal, not a decision. No questionnaire has been shown to the business yet.

**In scope values**

| Value | Meaning |
|---|---|
| **Yes** | In scope, no flag |
| **Yes (review)** | In scope, but flagged as possibly not applicable to the business (commercial, non-Canadian or manufacturing). The workshop decides |
| **Yes (reduced)** | In scope with a narrower boundary already agreed |
| **Deferred** | In scope for phase 2 only |
| **Not assessed** | Catalog built from the Oracle guide on 2026-10-06, but the project has not yet made a scope decision. The workshop decides |
| **Not adopted** | Catalog stays. The business does this work in another system. Not the operational system. |

## Summary

| Pillar | Catalogs | Yes | Yes (review) | Yes (reduced) | Deferred | Not assessed | Not adopted |
|---|---|---|---|---|---|---|---|
| ERP / Finance | 25 | 20 | 5 | 0 | 0 | 0 | 0 |
| SCM | 33 | 13 | 17 | 1 | 0 | 2 | 0 |
| HCM | 23 | 12 | 0 | 0 | 3 | 8 | 0 |
| Public Sector | 4 | 0 | 0 | 0 | 0 | 0 | 4 |
| Cross-cutting (Security and Controls) | 2 | 1 | 0 | 0 | 0 | 1 | 0 |
| **Total** | **87** | **46** | **22** | **1** | **3** | **11** | **4** |

## What changed on 2026-10-06

- **26 catalogs added**, all skeletons (L1 to L3 from the guide outlines, no L4 steps, no questions yet):
  - 23 cover Oracle guides that had no catalog.
  - 3 cover areas the business added to scope: **ISC** Identity and Security Controls, **HAP** HCM Approvals, and **HDL** HCM Data Loader and Spreadsheet Loaders.
- **A new pillar, Cross-cutting (Security and Controls),** holds ISC and RMC because both apply to every pillar.
- **Using Procurement Contracts was never a gap.** It is already a source for the PRO catalog (areas PRO-CCR, CTM, CAP, CMN, CST and CFU; 58 processes). The earlier version of this document listed it as missing.
- **Every catalog passes `rexflow.py --check`,** and the discovery pipeline runs cleanly with all 87 registered.
- **Each new catalog has a drafted questionnaire** (185 questions in total) that covers every process. The questions were written from the guide chapter titles and are a BA starting point, not issue-ready. In modules with no scope decision, the first question asks whether the business needs the module at all.

## Oracle check result

All 87 catalogs match a guide in Oracle's current documentation library, with two exceptions:

- **ESR, E-Signatures and E-Records:** listed in the SCM 26C library but no longer in the 26D library. Confirm whether Oracle has retired or renamed the guide.
- **PRJ, Project Financial Management:** the source guide is not in the 26D Project Management book list. Oracle now publishes the content as separate guides, which are now cataloged as PJC, PJB, CCT, PEM and PPR. PRJ remains limited to the business's project-controls backlog.

Only one Oracle module-level guide still has no catalog:

| Oracle guide | Library | In scope | Notes |
|---|---|---|---|
| Using EPM with Oracle Fusion Cloud Financials | Financials 26D | Not assessed | Published as HTML only, with no PDF, so the skeleton builder cannot read it. It covers the link to the separate EPM (budgeting and planning) product, whose own guides sit outside the libraries checked here. Decided 2026-10-15: left out of scope, not cataloged; revisit if SHARED-BUD-Q5 is answered yes |

Shared guides (Common Features, Functional Setup Manager, OTBI, Visual Builder Studio, Oracle Me, Digital Assistant, Fast Formulas, Autocomplete Rules) and payroll guides for countries other than Canada are not modules, so they are left out. The approvals chapters of Common Features for HCM and Implementing Applications are the exception: HAP uses them as its sources.

---

## ERP / Finance

| ID | Module | Oracle guide (source) | In Oracle 26D library | In scope | Notes |
|---|---|---|---|---|---|
| GLG | General Ledger | Using General Ledger | Yes | Yes | Tier 1, built and validated |
| CFG | Configuration | Implementing Enterprise Structures and General Ledger | Yes | Yes | Shared setup across modules; also draws on Implementing Tax, Procurement and Payables |
| SLA | Subledger Accounting | Using Subledger Accounting | Yes | Yes | Tier 1 |
| C2C | Receivables (Credit to Cash) | Using Receivables Credit to Cash | Yes | Yes | Built and validated |
| I2P | Payables (Invoice to Pay) | Using Payables Invoice to Pay | Yes | Yes | Built and validated |
| AST | Fixed Assets | Using Assets | Yes | Yes | Tier 1; depreciation to confirm |
| PRJ | Project Financial Management | Using Project Financial Management | No (see above) | Yes | Limited to the project-controls backlog |
| PJC | Project Costing | Using Project Costing; Implementing Project Financial Management and Grants Management | Yes | Yes | **New.** 288 L3 |
| PJB | Project Revenue and Billing | Using Project Revenue and Billing | Yes | Yes | **New.** 32 L3 |
| CCT | Customer Contracts | Using Customer Contracts | Yes | Yes | **New.** 44 L3 |
| PEM | Project Execution Management | Using and Implementing Project Execution Management | Yes | Yes | **New.** 116 L3 |
| PPR | Project Performance Reporting | Using Project Performance Reporting | Yes | Yes | **New.** 33 L3 |
| GRM | Grants Management | Using Grants Management | Yes | Yes | Tier 1 |
| TAX | Tax | Using Tax | Yes | Yes | 40 rows for other countries flagged `review` |
| EXP | Expenses | Using Expenses | Yes | Yes | Tier 2 |
| RVM | Revenue Management | Using Revenue Management | Yes | Yes | Tier 2 |
| LSA | Lease Accounting | Using Lease Accounting | Yes | Yes | Tier 2 |
| AHB | Accounting Hub | Implementing Accounting Hub | Yes | Yes | Tier 2 |
| FAR | Analytics and Reports for Financials | Using Analytics and Reports for Financials | Yes | Yes | Tier 2 |
| FPS | Financials for the Public Sector | Using Financials for the Public Sector | Yes | Yes | Tier 2 |
| FAM | Financials for the Americas | Using Financials for the Americas | Yes | Yes (review) | Mostly localizations for other countries |
| JVM | Joint Venture Management | Using Joint Venture Management | Yes | Yes (review) | Commercial; unlikely to apply |
| FEM | Financials for EMEA | Using Financials for EMEA | Yes | Yes (review) | Not Canadian |
| FAP | Financials for Asia Pacific | Using Financials for Asia/Pacific | Yes | Yes (review) | Not Canadian |
| FUS | U.S. Federal Financials | Implementing U.S. Federal Financials | Yes | Yes (review) | Not Canadian |

---

## SCM

| ID | Module | Oracle guide (source) | In Oracle 26D library | In scope | Notes |
|---|---|---|---|---|---|
| PRO | Procurement | Using Procurement; Using Procurement Contracts | Yes | Yes | Tier 1. Includes procurement contracts |
| RCG | Receiving | Using Receiving | Yes | Yes | Tier 1 |
| IVM | Inventory Management | Using Inventory Management | Yes | Yes | Tier 1; inventory moves from Octave to Oracle |
| MNT | Maintenance | Using Maintenance | Yes | Yes (reduced) | Octave keeps work orders |
| PMD | Product Master Data Management | Using Product Master Data Management | Yes | Yes | Limited to item definition and governance |
| SCC | Supply Chain Cost Management | Using Supply Chain Cost Management | Yes | Yes | Limited to inventory costing and valuation |
| RPL | Replenishment Planning | Using Replenishment Planning | Yes | Yes | Limited to inventory replenishment |
| OMG | Order Management | Using Order Management | Yes | Yes | Tier 3 |
| SHP | Shipping | Using Shipping | Yes | Yes | Tier 3 |
| SLG | Service Logistics | Using Service Logistics | Yes | Yes | Tier 3 |
| PRM | Product Recall Management | Using Product Recall Management | Yes | Yes | Tier 3 |
| ESR | E-Signatures and E-Records | Using E-Signatures and E-Records | 26C only (see above) | Yes | Tier 3 |
| SCO | Supply Chain Orchestration | Using Supply Chain Orchestration | Yes | Yes | **New.** 29 L3. Tier 3 |
| FOS | Supply Chain Financial Orchestration | Using Supply Chain Financial Orchestration | Yes | Yes | **New.** 18 L3. Tier 3 |
| PLC | Planning Central | Using Planning Central | 26C only | Yes (review) | **New.** 150 L3, whole module flagged `review`. Oracle's 26D library links to the 26C guide |
| SPL | Supply Planning | Using Supply Planning | Yes | Yes (review) | Tier 3 |
| DMG | Demand Management | Using Demand Management | Yes | Yes (review) | Tier 3 |
| SOP | Sales and Operations Planning | Using Sales and Operations Planning | Yes | Yes (review) | Tier 3 |
| OPR | Order Promising | Using Order Promising | Yes | Yes (review) | Tier 3 |
| BLM | Backlog Management | Using Backlog Management | Yes | Yes (review) | Tier 3 |
| MFG | Manufacturing | Using Manufacturing | Yes | Yes (review) | Tier 3 |
| PSC | Production Scheduling | Using Production Scheduling | Yes | Yes (review) | Tier 3 |
| QMG | Quality Management | Using Quality Management | Yes | Yes (review) | Tier 3 |
| PDV | Product Development | Using Product Development | Yes | Yes (review) | Tier 3 |
| INN | Innovation Management | Using Innovation Management | Yes | Yes (review) | Tier 3 |
| SCL | Supply Chain Collaboration | Using Supply Chain Collaboration | Yes | Yes (review) | Tier 3 |
| DCL | Demand Collaboration | Using Demand Collaboration | Yes | Yes (review) | Tier 3 |
| CCM | Customer Channel Management | Using Customer Channel Management | Yes | Yes (review) | Tier 3 |
| SUC | Supplier Channel Management | Using Supplier Channel Management | Yes | Yes (review) | Tier 3 |
| DNS | Deductions and Settlement | Using Deductions and Settlement | Yes | Yes (review) | **New.** 25 L3, whole module flagged `review` (commercial channel) |
| FDC | Fiscal Document Capture | Using Fiscal Document Capture | Yes | Yes (review) | Tier 3; Brazil-specific |
| CRV | Channel Revenue Management | Implementing Channel Revenue Management | Yes | Not assessed | **New.** 85 L3, whole module flagged `review`. Setup for CCM, SUC and DNS |
| PRI | Pricing | Administering Pricing | Yes | Not assessed | **New.** 45 L3. Pricing for Order Management |

---

## HCM

| ID | Module | Oracle guide (source) | In Oracle library (unversioned) | In scope | Notes |
|---|---|---|---|---|---|
| GHR | Global Human Resources (Core HR) | Using Global Human Resources | Yes | Yes | Track A |
| HAP | HCM Approvals | Using Common Features for HCM (Workflow Notifications and Approvals); Implementing Applications 26D (Workflow Approvals and Notifications) | Yes | Yes | **New, added by the business.** 46 L3. Oracle has no standalone HCM approvals guide; these two chapters are the setup source |
| HDL | HCM Data Loader and Spreadsheet Loaders | HCM Data Loader; HCM Data Loading Business Objects | Yes | Yes | **New, added by the business.** 508 L3. HCM Data Loader includes the HCM Spreadsheet Data Loader chapters |
| PYC | Payroll for Canada | Administering Payroll for Canada | Yes | Yes | Track B |
| PCS | Global Payroll Costing | Administering Global Payroll Costing | Yes | Yes | Track B |
| OPI | Payroll Interface | Administering Oracle Payroll Interface | Yes | Not assessed | **New.** 83 L3. Only relevant if payroll runs outside Oracle |
| BEN | Benefits | Implementing Benefits | Yes | Yes | Track C |
| CMP | Compensation | Implementing Compensation | Yes | Yes | Track C |
| REC | Recruiting | Implementing Recruiting | Yes | Yes | Track D |
| TPR | Enhanced Talent Profiles | Using Enhanced Talent Profiles | Yes | Yes | Track E |
| PRF | Performance Management | Implementing Performance Management | Yes | Yes | Track E |
| ABS | Absence Management | Implementing Absence Management | Yes | Yes | Track F; overlap with UKG is an open decision |
| TLB | Time and Labor | Implementing Time and Labor | Yes | Yes | Track F; overlap with UKG is an open decision |
| WFS | Workforce Scheduling | Implementing and Administering Workforce Scheduling | Yes | Not assessed | **New.** 19 L3. May overlap with UKG |
| LRN | Learning | Implementing and Using Learning | Yes | Not assessed | **New.** 152 L3 |
| DSK | Dynamic Skills | Implementing and Using Dynamic Skills | Yes | Not assessed | **New.** 43 L3 (2 AI rows flagged `review`). Related to Enhanced Talent Profiles |
| HDK | Help Desk | Implementing and Using Help Desk | Yes | Not assessed | **New.** 143 L3. HR service desk |
| WHS | Workforce Health and Safety | Using Workforce Health and Safety | Yes | Not assessed | **New.** 30 L3. May overlap with existing City systems |
| WEL | Wellness | Using Wellness | Yes | Not assessed | **New.** 22 L3 |
| VOL | Volunteering | Using Volunteering | Yes | Not assessed | **New.** 21 L3 |
| GOL | Goal Management | Implementing Goal Management | Yes | Deferred | Phase 2 |
| CAR | Career Development | Implementing Career Development | Yes ("Using" guide listed) | Deferred | Phase 2 |
| TSR | Talent Review and Succession Management | Implementing Talent Review and Succession Management | Yes | Deferred | Phase 2 |

---

## Public Sector

| ID | Module | Oracle guide (source) | In Oracle 26D library | In scope | Notes |
|---|---|---|---|---|---|
| PSR | Public Sector Compliance and Regulation | Implementing Permitting and Licensing (plus Implementing Your Agency, Using Business Licenses, Using Community Development Code Enforcement, Implementing Your Cloud Integrations, Configuring User Experience) | Yes | Not adopted | The business does this work. POSSE is the operational system (2026-10-17, POS-04). Catalog kept. |
| CDP | Community Development Permits | Using Community Development Permits | Yes | Not adopted | 158 L3. POSSE permitting is live (POS-03). Not the operational system. |
| PZN | Community Development Planning and Zoning | Using Community Development Planning and Zoning | Yes | Not adopted | 139 L3. POSSE planning is live (POS-03). Not the operational system. |
| PFF | Public Sector Financials Framework | Implementing Your Financials Framework | Yes | Not adopted | 37 L3. Not the fee engine. PFF-INR stays as the Oracle Receivables pattern for a future POSSE fee interface. |

---

## Cross-cutting (Security and Controls)

| ID | Module | Oracle guide (source) | In Oracle library | In scope | Notes |
|---|---|---|---|---|---|
| ISC | Identity and Security Controls | Securing Applications 26D; Securing ERP 26D; Securing HCM; Securing SCM 26D; PSCR Implementing Security 26D; Configuring and Extending Applications 26D (Identity Domain chapter) | Yes | Yes | **New, added by the business.** 589 L3. Users, roles, data security, single sign-on, the identity domain and security setup export |
| RMC | Risk Management and Compliance | Implementing Risk Management; Using Advanced Controls; Using Access Certifications (all 26C) | Yes (26C) | Not assessed | **New.** 125 L3. Segregation-of-duties controls and access reviews; licensed separately from the core pillars |

---

## Oracle sources checked (2026-10-06)

- Applications Common 26D: https://docs.oracle.com/en/cloud/saas/applications-common/26d/books.html
- Financials 26D: https://docs.oracle.com/en/cloud/saas/financials/26d/books.html
- Procurement 26D: https://docs.oracle.com/en/cloud/saas/procurement/26d/books.html
- Supply Chain and Manufacturing 26D: https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26d/books.html
- Supply Chain and Manufacturing 26C (ESR): https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26c/books.html
- Project Management 26D: https://docs.oracle.com/en/cloud/saas/project-management/26d/books.html
- Human Resources (unversioned): https://docs.oracle.com/en/cloud/saas/human-resources/books.html
- Talent Management (unversioned): https://docs.oracle.com/en/cloud/saas/talent-management/books.html
- Public Sector Compliance and Regulation 26D: https://docs.oracle.com/en/cloud/saas/public-sector-compliance-regulation-common/26d/books.html
- HCM approvals topic: https://docs.oracle.com/en/cloud/saas/human-resources/faucf/how-you-define-approvals-for-human-capital-management.html
