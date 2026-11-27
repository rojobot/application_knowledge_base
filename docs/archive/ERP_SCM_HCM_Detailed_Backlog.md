# ERP, SCM, HCM, Public Sector, Fusion AI and Common Books Backlog

Status date: 2026-10-07

## Scope and sources

This backlog consolidates the current Oracle Fusion documentation and the existing repository backlog records:
- Oracle Cloud SaaS landing page: https://docs.oracle.com/en/cloud/saas/index.html
- Oracle AI for Fusion Applications: https://docs.oracle.com/en/cloud/saas/fusion-ai/
- Oracle ERP AI features: https://docs.oracle.com/en/cloud/saas/fusion-ai/aiafl/ai-erp.html
- Repository backlog archive: archive/ERP_SCM_Backlog.md and archive/HCM_BACKLOG.md

Documentation families to review for every module family:
- Use pages: task and user workflow guidance
- Implement pages: implementation and setup guidance
- Configure and Extend pages: configuration, extension, and parameterization guidance
- Analyze and Report pages: reporting, analytics, and financial control guidance
- Secure and Integrate pages: security, IAM, integration, and connectivity guidance

**Discovery source control (2026-10-07):** New discovery is requested by
application and module through the explicit-load project skill
`.cursor/skills/software-discovery/SKILL.md`. `discovery_sources.yaml` is the
human-managed URL allowlist. Every run checks existing materials for updates
before new discovery, and no unconfigured source or redirect may be used.

Status legend:
- Done = completed and verified by repository output against the current acceptance criteria
- Partial = built or generated, but still missing required coverage or validation
- In progress = active and under development
- Planned = known requirement, not yet started
- Review = pending business confirmation or release review

Reading "Done": no questionnaire has been shown to the business yet and every answer workbook is empty. "Done" on a module means its catalog and questionnaire are built and every process is covered by a question. It does not mean the business has validated anything. Discovery effectively starts from scratch with the business.

---

## 1. Executive summary

| Workstream | Status | Summary |
|---|---|---|
| ERP / Finance | In progress | GLG, C2C, I2P, SLA, PRJ and GRM have L4 flows and full question coverage; CFG is 31 of 31 and AST 76 of 76. All Tier 2 finance modules have skeleton catalogs and drafted questions, fully covered except the 40 non-Canadian TAX country rows. 2026-10-06: separate catalogs added for Project Costing, Revenue and Billing, Customer Contracts, Project Execution and Project Performance Reporting (PJC, PJB, CCT, PEM, PPR; section 2.7) |
| SCM / Procurement / Inventory | In progress | Procurement, receiving, inventory and maintenance were rebuilt from the guides 2026-10-05 and fully covered 2026-10-06 (sections 2.4, 2.6). All planned SCM modules have skeleton catalogs and drafted questions. 2026-10-06: Planning Central and Deductions and Settlement guides found and cataloged, plus Supply Chain Orchestration, Financial Orchestration, Channel Revenue Management and Pricing (PLC, DNS, SCO, FOS, CRV, PRI; section 2.7) |
| HCM | In progress | GHR 82/82, PYC 62/62 and PCS 22/22 are covered by questions; nothing is business-validated. Tracks C to F and Phase 2 have skeleton catalogs and drafted questions. 2026-10-06: the business added HCM Approvals (HAP) and HCM Data Loader with the spreadsheet loaders (HDL) to scope; eight more Oracle HCM guides were cataloged with no scope decision yet (OPI, WFS, LRN, DSK, HDK, WHS, WEL, VOL; section 2.7) |
| Public Sector | In progress | PSCR applies to the business; the PSR catalog (572 rows) is fully covered. 2026-10-06: Using Community Development Permits, Planning and Zoning, and Implementing Your Financials Framework are now published as PDFs and cataloged (CDP, PZN, PFF), scope not yet confirmed |
| Cross-cutting: security and controls | In progress | New pillar 2026-10-06. Identity and Security Controls (ISC) added to scope by the business: one catalog across Securing Applications, ERP, HCM and SCM, PSCR security and the identity domain. Risk Management and Compliance (RMC) cataloged, scope not yet assessed |
| Fusion AI | In progress | Oracle AI and ERP agent capabilities are documented and should be tracked as a vendor AI question set |
| Common Books / Common docs | In progress | Securing Applications, the identity domain chapter of Configuring and Extending Applications, and the approvals chapter of Implementing Applications are now catalog sources (ISC, HAP). The rest of the common books are not cataloged |
| Future applications | Planned | Octave EAM, UKG and Microsoft Dynamics 365 (CRM and Commerce) appear as placeholders at the top level of the catalog viewer; none has a catalog or scope proposal yet |

Verified repo statistics from the latest generator run (2026-10-06, 0 unknown question references):
- Flows built: C2C 56/56, I2P 25/25, GLG 11/11, SLA 19/19, PRJ 16/16, GRM 7/7, PMD 2/2, SCC 1/1, RPL 1/1, GHR 82/82, PYC 62/62, PCS 22/22; CFG 31/31 (L3 plus questions by design)
- Rebuilt skeletons: AST 76/76, PRO 147/147, RCG 72/72, IVM 138/138, MNT 164/164
- 41 pilot-wave skeleton catalogs, covered 100% except the 40 non-Canadian TAX country rows (section 2.5)
- 26 gap-close and scope-addition catalogs, each with a drafted questionnaire (185 questions), covered 100% (section 2.7)
- Overall: 87 catalogs, 9,635 L3 rows; 7,833 of 7,873 question-bearing processes covered (the 40 uncovered are the non-Canadian TAX country rows); 1,448 unique question IDs in 83 questionnaires
- Questionnaire workbook includes Finance, GL, Inventory, Project, Receivables, Procurement and Payables sections
- Policy register: 45 requirements
- Test suite (`tests/test_discovery.py`): 43 passed, 0 failed on 2026-10-06; the run now takes over 10 minutes and still exits 1 only because of the Windows temp-folder cleanup error

---

## 1.5 Discovery and output sequencing

Apply this scope gate before reviewing a module:

- Every module family listed in this backlog is in scope for source retrieval and documentation. Do not gate guide downloads, module documentation, cataloging, or questionnaire linkage on prior confirmation of City adoption.
- Assess City usage and Canadian applicability separately; record confirmed processes, gaps, and jurisdiction-specific limitations in the module's questionnaire and catalog.
- Defer country-specific functionality targeting a non-Canadian jurisdiction only as a feature-level fit-gap decision, recording the target jurisdiction and reason.
- Do not defer globally applicable capabilities solely because Oracle documentation is not Canada-specific; assess their Canadian configuration and applicability.
- Reassess feature-level deferrals only when the business's scope or requirements change.

For in-scope modules, work in this order:

1. Gather the current-state information from the source guides, fact pack, and relevant business owners.
2. Review the module-specific decisions, policy constraints, and required controls before coding the catalog detail.
3. Expand the module catalog with L4 flows and business-process decisions where the process truly branches.
4. Regenerate the fit-gap workbooks, review pages, and output artifacts after the module information and catalog updates are complete.

This scope gate ensures all listed modules are documented while keeping City adoption and Canadian applicability explicit in the assessment rather than using them to block source work.

## 2. ERP backlog

### 2.1 ERP completed and validated

#### ERP-01. C2C Receivables — Done
- Status: Done
- Statistics:
  - 56/56 processes covered by at least one question
  - 68 unanswered questions in the RCV section
- Notes:
  - The backlog confirms the receivables workstream reached a validated state.
  - This is a good benchmark for any future ERP module completion.

#### ERP-02. I2P Payables — Done
- Status: Done
- Statistics:
  - 25 L3 rows
  - 25/25 process coverage in the current repo validation
- Notes:
  - The I2P questionnaire and registration gap was fixed, and the current run now covers all 25 processes.
  - Final L4 detail and review-tagged entries are still tracked as work items, but the module meets the current completion threshold.

#### ERP-03. GLG General Ledger — Done
- Status: Done
- Statistics:
  - 4 areas
  - 11 L3 rows
  - 11/11 process coverage
  - 14 GL questions
- Notes:
  - New General Ledger catalog is registered and validated.
  - This is the current finance lead module.

#### ERP-04. CFG Configuration catalog — Done
- Status: Done
- Statistics:
  - 36 L3 rows
  - 31 process rows and 5 reference rows
  - 71 questions linked
  - 5 added questions
  - 31/31 coverage in the current repo validation (corrected to 30/31 on 2026-10-05; CFG-APR-04 Configure Sourcing Approvals closed 2026-10-06 with a question in PRO-SRC)
- Notes:
  - The missing module registration issue was fixed by registering FIN and PRC under modules in the discovery config.
  - Configuration is separated from the transactional catalogs and is now a verified standing workstream.

### 2.2 ERP active work

| Module | Proposed ID | Oracle guide area | Status | Priority | Notes |
|---|---|---|---|---|---|
| Subledger Accounting | SLA | Financials | In progress | High | 26D Using and Implementing guides verified (G59668-01 / G59667-01); 19 L3s and 159 L4 steps drafted; 15 questions cover 19/19 processes and artifacts are generated. Non-Canadian jurisdiction reporting obligations and EBS/PeopleSoft GL targets are deferred; business fit review remains |
| Fixed Assets | AST | Assets | In progress | High | 2026-10-05: catalog rebuilt as a guide-based skeleton (11 L2, 111 L3, no L4) from Using Assets G59674-01 and Implementing Assets G59671-01; the earlier questionnaire-shaped draft is archived. Coverage 76/76; 29 rows marked `review`; 15 questions added (AST-FA-Q20..34). Next active finance item: confirm municipal asset classes, useful lives, first-year convention, and capitalization threshold against the business’s real asset register |
| Procurement | PRO | Procurement | In progress | High | 2026-10-05: rebuilt as a guide-based skeleton (22 L2, 183 L3, no L4) from Using Procurement G59679-01 and Using Procurement Contracts F77974-11. Coverage 147/147; 27 rows marked `review`; 25 questions added. Next procurement focus: confirm the business’s centralized/federated model, by-law thresholds, sourcing approval rules, and supplier qualification controls |
| Receiving | RCG | SCM / receiving | In progress | High | Feeds inventory and procurement. 2026-10-05: rebuilt as a skeleton (21 L2, 92 L3) from Using Receiving G59724-01 plus the Receiving chapter of Implementing Manufacturing and Supply Chain Materials Management G59774-01. Coverage 72/72; 15 rows marked `review`; 13 questions added (RCG-RCV-Q7..19) |
| Inventory Management | IVM | Inventory | In progress | High | City business process sits in Octave EAM today. 2026-10-05: rebuilt as a skeleton (25 L2, 197 L3) from Using Inventory Management 26C G56319-02 (no 26D PDF), the Inventory Management chapter of G59774-01 and Advanced Inventory Management G59714-01. Coverage 138/138; 53 rows marked `review`; 27 questions added |
| Maintenance | MNT | Maintenance | In progress | High | Reduced scope only; not a full work-order replacement. 2026-10-05: rebuilt as a skeleton (22 L2, 184 L3) from Using Maintenance G59772-01 and Getting Started with Your Maintenance Implementation G59760-01. Coverage 164/164; 129 rows marked `review` (Octave keeps work orders); 18 questions added |
| Product Master Data Management | PMD | Product master | Done | Medium | Item model work and validation complete |
| Supply Chain Cost Management | SCC | SC cost mgmt | Done | Medium | Costing and valuation completed and validated |
| Replenishment Planning | RPL | Planning | Done | Medium | Inventory planning validated in the repo |
| Financial Projects | PFP | Project financials | Done | High | Covered by the integrated PRJ catalog; discovery coverage validated at 16/16 processes. PRJ uses Oracle product codes as area IDs (PFP-*, PEM-*, PJC-*, PJB-*); since 2026-10-06 the builder keeps the new PEM and PJC catalogs from reusing them |
| Project Costing | PJC | Project costing | In progress | High | Reduced-scope processes validated in PRJ. 2026-10-06: full skeleton catalog from Using Project Costing G59697-01 and Implementing Project Financial Management and Grants Management G59699-01 (51 L2, 288 L3); 26 drafted questions, 189/189 |
| Project Revenue and Billing | PJB | Project billing | In progress | High | Billing and revenue questions linked to PRJ. 2026-10-06: skeleton from Using Project Revenue and Billing G59698-01 (32 L3); 5 drafted questions, 22/22 |
| Project Execution Management | PEM | Project execution | In progress | High | Structures, budgets and resources validated in PRJ. 2026-10-06: skeleton from Using and Implementing Project Execution Management (G59691-01, G59700-01; 116 L3); 9 drafted questions, 80/80 |
| Customer Contracts | CCT | Project contracts | In progress | Medium | 2026-10-06: skeleton from Using Customer Contracts F77856-12 (44 L3); 4 drafted questions, 35/35 |
| Project Performance Reporting | PPR | Project reporting | In progress | Medium | 2026-10-06: skeleton from Using Project Performance Reporting G59701-01 (33 L3); 4 drafted questions, 11/11 |
| Grants Management | GRM | Grants | Done | Medium | 26D guide G59702-01 cataloged and integrated; 7/7 processes covered. City confirms GRM use; grantor/recipient workflows and Canadian sponsor reporting remain to be confirmed. The US Federal Financial Report remains Review |

### 2.3 ERP tiered backlog

#### Tier 1 ERP modules
- General Ledger (GLG) — Done
- Subledger Accounting (SLA) — In progress
- Fixed Assets (AST) — In progress
- Procurement (PRO) — In progress
- Receiving (RCG) — In progress
- Inventory Management (IVM) — In progress
- Maintenance (MNT) — In progress
- Project financial modules (PFP, PJC, PJB, PEM) — Done in the reduced-scope PRJ catalog; since 2026-10-06 PJC, PJB, PEM, CCT and PPR also have full guide-based skeleton catalogs with drafted questions (section 2.7). GRM is separately integrated; grantor/recipient workflows and Canadian reporting remain to be confirmed.

#### Tier 2 ERP modules
- Tax (TAX)
- Expenses (EXP)
- Revenue Management (RVM)
- Lease Accounting (LSA)
- Financials for the Americas (FAM)
- Financials for the Public Sector (FPS)
- Joint Venture Management (JVM)
- Financials for EMEA (FEM)
- Financials for Asia Pacific (FAP)
- U.S. Federal Financials (FUS)
- Accounting Hub (AHB)
- Analytics and Reports for Financials (FAR)

Source guides: 26D PDFs were downloaded 2026-10-05 for TAX (Using Tax, G59643-01), EXP, RVM, LSA, JVM, FPS, FAM, FEM, FAP and AHB (Implementing Accounting Hub). All of them, plus FUS and FAR (located later the same day), now have skeleton catalogs built by `generator/build_guide_skeleton.py` and drafted questions (section 2.5). Full list in section 10.

### 2.4 Skeleton rebuild of AST, PRO, RCG, IVM and MNT (2026-10-05)

- The earlier catalogs for these five modules were drafted from the questionnaire sections, not from the guides: placeholder part numbers (`GXXXX-01`), source files that were never downloaded, and unchecked page numbers. They are archived in `archive/catalog_legacy_2026-10-05/`.
- The new catalogs come from `generator/build_guide_skeleton.py` (L2 = guide chapter, L3 = section, printed pages from the PDF footers, no L4). All five pass `erpflow.py --check`.
- Configuring and Extending Applications (26D, G59634-01) is ref `cfx` in every catalog and cited from one reference row in each.
- **Questions re-pointed (2026-10-05):** the 85 broken question-to-process links were fixed by editing each question's `catalog:` list only. Question IDs and section `process:` codes are unchanged, so no `was:` entries or answer-workbook changes were needed. Originals are in `archive/questionnaires_pre_repoint_2026-10-05/`. Questions with no matching guide section now carry `catalog_note: "none - ..."` (for example budgetary control, tax, period close). The run report shows 0 unknown references.
- **Consistency rebuild (2026-10-05):** all five catalogs were rebuilt after the rule that treats FAQ-style titles ending in "?" as reference rows. IDs are unchanged; reference rows rose for PRO (29 to 36) and IVM (22 to 59), so their covered-of-total figures changed (PRO 90 of 147, IVM 90 of 138).
- **Coverage at the end of the 2026-10-05 pass (superseded by section 2.6):** AST 42/76, PRO 90/147, RCG 37/72, IVM 90/138, MNT 49/164. The extra source guides were Using Receiving G59724-01, Using Procurement Contracts F77974-11 and Advanced Inventory Management G59714-01. The rows still uncovered are mostly screen-level and setup detail; the `review` rows wait on the scope workshop. Next: hold that workshop, then draft L4 only for rows that branch.
- **Test note:** `tests/test_discovery.py` reported 43 passed, 0 failed on 2026-10-05 against the state before the duplicate-ID fix and the IVM/MNT changes. A rerun on the current files was started at the end of the session; its result is recorded in the line below if it finished. The script also exits 1 after the checks because it fails to delete its temporary copy on Windows (`PermissionError` on a read-only `.github` folder); that is a cleanup problem, not a test failure, and is not fixed yet.
- **Test rerun result (2026-10-05):** 43 passed, 0 failed on the final files, after the duplicate-ID fix, the parser fix and the 41 new pilot-wave catalogs and questionnaires. FUS, FAR and the Career Development extension were added after that run and are covered by the pipeline run (0 problems), not the test suite. The script still exits 1 only because of the Windows temp-folder cleanup error described above.
- **AST scope triage (2026-10-05):** 29 of 111 AST rows are now `relevance: review` with a note: asset-level leases (overlap the Lease Accounting module), revaluation, annuity depreciation, tax books, cash-generating units, price indexes, Installed Base retirement sync, and the US reports. The triage lives in `TRIAGE` in `generator/build_guide_skeleton.py`, so a rebuild keeps it. These are proposals for the workshop, not decisions.
- **AST questions:** AST-FA-Q20 to Q34 added for in-scope sections nobody had asked about (approvals, tagging and custody, construction in progress, physical verification, write-downs, revaluation, partial retirement, mass disposal, asset attributes, location structure, calendar, separation of duties, leases, impairment groups, Octave retirement sync). AST-FA-Q4 now also covers annuity depreciation. The 34 rows still uncovered are setup and reference detail (flexfield setup, report lists, lookups), better handled in CFG or at L4.
- **PRO and RCG scope triage and questions (2026-10-05):** 27 PRO rows are `relevance: review` (automated spend classification, bulk item/supplier replacement, external price imports, contract clause-library setup depth) and 15 RCG rows (Brazil, drop ship, back-to-back, outside processing). 25 PRO questions were added across PRO-SUP-Q5..Q12, PRO-REQ-Q5..Q7, PRO-PO-Q5..Q8, PRO-SRC-Q6..Q8, PCN-CON-Q5..Q10 and PRO-CAT-Q5, and 13 RCG questions as RCG-RCV-Q7..Q19. Coverage: PRO 90/147, RCG 37/72. The uncovered rows are mostly screen-level and setup detail. Triage is a proposal for the workshop.
- **Duplicate question IDs fixed (2026-10-05):** 22 IDs were used in two question files (left over from the 2026-10-04 reorganization). The 18 INV copies of the item-governance and costing questions (PMD-ITM-Q1..9, PMD-GOV-Q1..4, SCC-VAL-Q1..5) were retired; PMD and SCC own those IDs. The 4 GL questions GLG-JNL-Q1..3 and GLG-CLS-Q1 became GLG-JNL-Q6..8 and GLG-CLS-Q4 (`was:` set); FIN keeps its originals. No answers were typed against any of them. `run_discovery.py` now stops with an error if a question ID appears in more than one registered questionnaire. Originals: `archive/questionnaires_pre_dedup_2026-10-05/`.
- **IVM and MNT scope triage and questions (2026-10-05):** IVM has 53 of 197 rows `relevance: review` (Advanced Inventory Management features that need the Supply Chain Execution subscription, back-to-back, project-specific stock, manufacturing-sourced transactions, country of origin, outbound shipments). MNT has 129 of 184 rows `review`: Oracle's work-management chapters (work requests, standard operations, work definitions, programs, meters, warranties, asset groups, supervision, execution, My Maintenance Work), per the business decision recorded 2026-10-03 that Octave EAM keeps work orders. Maintenance stores, asset links, material issue and pick rows, setup and cost accounting stay in scope. 27 IVM questions were added (IVM-TRX-Q7..15, RPL-REP-Q5..9, IVM-CNT-Q6..9, IVM-CON-Q4..5, IVM-LOC-Q7..11, IVM-INT-Q2..3) and 18 MNT questions (MNT-STR-Q4..12, MNT-WRK-Q4..6, MNT-PM-Q4..7, MNT-INT-Q4..5). One MNT-PM question asks which Oracle work features the business might want later, to test the Octave decision. Coverage: IVM 90/138, MNT 49/164.
- Correction found on the same run: CFG covers 30 of 31 processes, not 31 of 31 as stated in ERP-04.

### 2.5 Pilot-wave skeleton catalogs (2026-10-05)

All modules are required for the pilot wave, so skeleton catalogs (L1 to L3 from the guide outlines, no L4) were built for every module that had a downloaded guide: 41 new catalogs, 5,250 L3 rows, all registered in `discovery.yaml` with a fit-gap workbook each. All pass `erpflow.py --check`, every source URL was checked and returns a PDF, and the pipeline runs with 0 problems (61 catalogs in total after FUS and FAR).

| Group | Catalogs (ID: L3 rows) |
|---|---|
| Finance | TAX: 96, EXP: 47, RVM: 33, LSA: 68, JVM: 77, AHB: 41, FPS: 32, FAM: 33, FEM: 21, FAP: 9 |
| SCM | OMG: 39, SHP: 30, SLG: 71, SPL: 172, DMG: 149, SOP: 124, OPR: 20, BLM: 52, MFG: 98, PSC (Production Scheduling): 20, QMG: 78, PDV: 277, INN: 80, PRM: 4, SCL: 19, DCL: 27, CCM: 33, SUC: 34, FDC: 22, ESR: 2 |
| Public sector | PSR (Public Sector Compliance and Regulation): 572 |
| HCM | BEN: 315, CMP: 412, REC: 562, TPR: 61, PRF: 133, ABS: 131, TLB: 279, GOL: 87, CAR: 38, TSR: 97 |

Notes:
- Area codes are generated from chapter titles (`auto_code` in `generator/build_guide_skeleton.py`), so they are readable but not hand-tuned. They are frozen once questions point at them.
- FEM, FAP and FAM (all but their shared reference row) are marked `review` as non-Canadian localization; the other modules carry no scope triage yet. 57 rows are `review` from jurisdiction names alone. Scope triage for these modules is still to do and goes to the scope workshop with the rest.
- **Questions added (2026-10-05):** 358 draft questions across the 41 catalogs, one questionnaire file each (`questionnaires/<id>_questions.yaml`, prefix = catalog ID), all registered in `discovery.yaml` with an answer workbook each. Every non-reference process is linked to at least one question except the 40 non-Canadian TAX country rows (marked `review`). Each module also has a closing question on screens, fields and navigation that cites Configuring and Extending Applications (ref `cfx`). The pipeline runs with 0 problems (1,177 unique question IDs at that point; the current total is in section 1).
- **Quality caveat:** these questions were drafted from the guide chapter and section titles, and most link at chapter level (one question covers every section of a chapter). They are a BA starting point, not issue-ready: wording must be refined against the guide, chapter-level links narrowed, and the scope triage done. The `note` on each says so.
- **Checks found while drafting:** Oracle's tax registration number validation list has no Canadian entry (GST/HST checks may need custom validation); Financials for the Americas, EMEA and Asia Pacific contain no Canadian content and are marked wholly `review`; Financials for the Public Sector flags GASB 34 as a US standard.
- **Added later the same day:** FUS (U.S. Federal Financials, 65 L3, 64 of them `review` as non-Canadian) and FAR (Analytics and Reports for Financials, 158 L3, 21 localization rows `review`) were located by web search, downloaded, catalogued and given questions (2 and 10). Career Development (CAR) gained Using Career Development (G34434-01) as a second source, growing from 45 to 77 L3 with 3 more questions. All three are covered 100%.
- Deductions and Settlement and Planning Central had no catalog here because no guide was found. Both guides were located on 2026-10-06 and cataloged as DNS and PLC (section 2.7).

### 2.6 Question refinement and gap closing (2026-10-06)

**Gap closing (#6).** Every row in AST, PRO, RCG, IVM, MNT and CFG is now linked to a question: AST 76/76, PRO 147/147, RCG 72/72, IVM 138/138, MNT 164/164, CFG 31/31. 42 questions were added to the existing questionnaires (for example AST-FA-Q35..41, RCG-RCV-Q20..24, IVM-TRX-Q16..18, PRO-SUP-Q13..15, PCN-CON-Q11..14, MNT-STR-Q13..16), including one sourcing approval question in PRO-SRC (PRO-SRC-Q9) for CFG-APR-04. Rows marked `review` are covered by scope-confirmation questions whose note says so (for example "Octave keeps work orders. Confirm that Oracle asset groups, meters and supplier warranties are not needed, or name the ones the business wants"). Their answers feed the scope workshop; none of those rows is decided. Backup of the earlier files: `archive/questionnaires_pre_gapclose_2026-10-06/`.

**Refinement (#5), first pass.**
- *Scope triage for the 41 newer modules.* The generator now marks whole modules `review` when they are unlikely to apply to a municipality, so the module's opening question ("does the business do this at all?") decides scope: MFG, PSC, QMG, PDV, INN, SCL, DCL, CCM, SUC, SPL, DMG, SOP, OPR, BLM, FDC and JVM. It also flags AI features (pending the HCM-15 decision), LinkedIn profile import (privacy), and US-only HCM terms. Review rows: BLM 70, CCM 34, DCL 28, DMG 165, FDC 27, INN 93, JVM 102, MFG 115, OPR 27, PDV 330, PSC 27, QMG 85, SCL 19, SOP 143, SPL 191, SUC 44, plus PSR 13 (AI), REC 11, CAR 6, TSR 6, TPR 2. Proposals only; the workshop decides. All IDs are unchanged.
- *Wording.* 14 drafted questions had technical terms replaced with plain wording (for example "flexfields" became "custom fields", "profile options" became "system settings", "lookups" became "value lists").
- *Narrowing.* 13 of the broadest questions (44 to 97 rows each) were split by guide chapter into 43 topic-level questions (30 net new): PDV-ITD-Q1, PDV-CHM-Q1, PSR-SCE-Q1, PSR-SBL-Q1, PSR-CIF-Q2, PSR-IBR-Q1, PSR-SAG-Q1, CMP-WOB-Q1, REC-JRT-Q1, REC-CCJ-Q1, REC-JOL-Q1, TLB-TEC-Q1 and TLB-TIR-Q1. The linked rows were partitioned, not changed, so coverage is identical. The first part of each keeps the original ID. Backup: `archive/questionnaires_pre_split_2026-10-06/`.
- *Not done.* 113 of the 403 questions in the 43 pilot-wave questionnaires still link more than 15 rows at chapter level (for example REC-CAS-Q1, QMG-QIQ-Q1, CMP-BPO-Q2, TLB-TPC-Q1, SOP-TGA-Q1). Wording was not checked against the guide text for each module, only linted for form and jargon, and FUS-OUS-Q1 was left as one question because it asks a single jurisdiction question. A BA still needs to read each question against its guide before issue.

Test suite after this pass: 43 passed, 0 failed on the final files (the script still exits 1 only because of the Windows temp-folder cleanup error).

Totals after this pass: 61 catalogs, 5,530 of 5,570 processes covered (the 40 exceptions are non-Canadian TAX country rows), 1,264 unique question IDs, 0 pipeline problems.

### 2.7 Gap-close wave and business scope additions (2026-10-06)

Covers all pillars; recorded here once and referenced from the SCM, HCM, Public Sector and Common Books sections.

**Oracle library check.** Every module-level guide in Oracle's current libraries (Financials, Procurement, SCM and Project Management 26D; Human Resources and Talent Management, unversioned; PSCR 26D; Applications Common 26D) was compared with the catalogs. Results, with the full table, are in [Module_Scope_by_Pillar.md](../Module_Scope_by_Pillar.md):
- All 61 existing catalogs match a guide. Two notes: ESR's guide is listed only in the 26C library, and PRJ's source guide (Using Project Financial Management) is no longer in the 26D Project Management list, where Oracle publishes the content as separate guides.
- Using Procurement Contracts was already a PRO source (areas PRO-CCR, CTM, CAP, CMN, CST, CFU; 58 L3), so it was not a gap.
- Using EPM with Oracle Fusion Cloud Financials is published as HTML only, so the skeleton builder cannot read it. It is the one guide still without a catalog.

**Catalogs added.** 26 skeleton catalogs (L1 to L3 from the guide outlines, no L4), built by `generator/build_guide_skeleton.py`, registered in `discovery.yaml` with a fit-gap workbook each, all passing `erpflow.py --check`:

| Pillar | Catalogs (ID: L3 rows) | Scope |
|---|---|---|
| ERP / Finance | PJC: 288, PJB: 32, CCT: 44, PEM: 116, PPR: 33 | In scope (already named in the Tier 1 project scope) |
| SCM | SCO: 29, FOS: 18 | In scope (Tier 3) |
| SCM | PLC: 150, DNS: 25 | In scope, whole module `review` |
| SCM | CRV: 85 (whole module `review`), PRI: 45 | Not assessed |
| HCM | HAP: 46, HDL: 508 | In scope, added by the business |
| HCM | OPI: 83, WFS: 19, LRN: 152, DSK: 43, HDK: 143, WHS: 30, WEL: 22, VOL: 21 | Not assessed |
| Public Sector | CDP: 158, PZN: 139, PFF: 37 | Not assessed (probably in scope with PSR) |
| Cross-cutting | ISC: 589 | In scope, added by the business |
| Cross-cutting | RMC: 125 | Not assessed |

Sources for the business additions:
- **ISC Identity and Security Controls:** Securing Applications 26D, Securing ERP 26D, Securing HCM, Securing SCM 26D, PSCR Implementing Security 26D, and the identity domain chapter of Configuring and Extending Applications.
- **HAP HCM Approvals:** Oracle has no standalone HCM approvals guide. Sourced from the Workflow Notifications and Approvals chapter of Using Common Features for HCM and the Workflow Approvals and Notifications chapter of Implementing Applications 26D.
- **HDL HCM Data Loader and Spreadsheet Loaders:** HCM Data Loader (which includes HCM Spreadsheet Data Loader) and HCM Data Loading Business Objects. Its 45 payroll-loading rows for countries other than Canada are marked `review`.

**Questions.** One drafted questionnaire per new catalog (`questionnaires/<id>_questions.yaml`, 185 questions), registered in `discovery.yaml`, each process covered. Same caveat as section 2.6: drafted from chapter titles and linked at chapter level, so a BA must refine them before issue. In the not-assessed and whole-module `review` catalogs the first question asks whether the business needs the module at all; its note says the answer decides whether the rest of the questionnaire is used.

**Builder changes** (`generator/build_guide_skeleton.py`):
- 26 new `AUTO_SPECS` entries and three whole-module `review` notes (PLC, DNS, CRV); a triage rule for the HDL country rows.
- Generated area codes now skip codes another catalog already uses under the same prefix. Without this, PEM and PJC reused PRJ's PEM-RES and PJC-PRO areas, so two IDs existed in two catalogs and PRJ questions resolved into the new catalogs. Rebuilt; 0 duplicate IDs across catalogs; PRJ back to 16/16. The pipeline checks duplicate guide IDs but not duplicate process IDs, which is why this was not caught automatically.
- The "replaces the legacy catalog, see crosswalk" sentence in `version_note` is now written only when a crosswalk file exists (AST, PRO, RCG, IVM, MNT). Existing pilot-wave catalogs keep the old sentence until they are rebuilt.

**Viewer.** `viewer/pillars.yaml` now has an application level above pillars: Oracle Fusion Cloud holds ERP / Finance, SCM, HCM, Public Sector and the new Cross-cutting (Security and Controls) pillar. Octave EAM, UKG and Microsoft Dynamics 365 (CRM and Commerce) are `status: planned` placeholders with notes. `python viewer/server.py --check` reports a module listed under two pillars. The server no longer allows address reuse: on Windows several copies could listen on port 8765 at once, and a copy running older code then served pages that did not render. A second copy now exits with "Port 8765 is already in use".

**Sources.** 37 PDFs downloaded and recorded in `source/oracle_pdf/MANIFEST.md` (ninth batch).

Totals after this pass: 87 catalogs, 7,833 of 7,873 processes covered (the 40 exceptions are non-Canadian TAX country rows), 1,448 unique question IDs, 0 pipeline problems. Tests: 43 passed, 0 failed.

---

## 3. SCM backlog

### 3.1 SCM completed items

#### SCM-01. Cash management and banking — Done
- Status: Done
- Notes:
  - Included in C2C / cash-management wave work.
  - Shared_with item with I2P-CSH remains valid.

#### SCM-02. Payables / vendor process support — Done
- Status: Done
- Notes:
  - I2P is the main SCM transactional workflow completed in the repo.

### 3.2 SCM active and planned

| Module | Proposed ID | Oracle area | Status | Priority | Notes |
|---|---|---|---|---|---|
| Order Management | OMG | Supply chain | In progress | Low | Skeleton and drafted questions; review for municipal order patterns |
| Shipping | SHP | Logistics | In progress | Low | Skeleton and drafted questions |
| Service Logistics | SLG | Service logistics | In progress | Low | Skeleton and drafted questions |
| Supply Chain Orchestration | SCO | Supply chain | In progress | Low | New 2026-10-06; skeleton and 4 drafted questions |
| Supply Chain Financial Orchestration | FOS | Supply chain | In progress | Low | New 2026-10-06; skeleton and 3 drafted questions |
| Pricing | PRI | Order management | In progress | Low | New 2026-10-06 (Administering Pricing); scope not assessed |
| Planning Central | PLC | Planning | In progress | Medium | Guide found 2026-10-06 (26C, G56324-02); skeleton and 5 drafted questions; whole module `review` |
| Supply Planning | SPL | Planning | In progress | Medium | Whole module `review` |
| Demand Management | DMG | Planning | In progress | Medium | Whole module `review` |
| Sales and Operations Planning | SOP | Planning | In progress | Medium | Whole module `review` |
| Order Promising | OPR | Planning | In progress | Medium | Whole module `review` |
| Backlog Management | BLM | Planning | In progress | Medium | Whole module `review` |
| Manufacturing | MFG | Manufacturing | In progress | Low | Whole module `review`; commercial feature |
| Production Scheduling | PSC | Manufacturing | In progress | Low | Whole module `review` |
| Quality Management | QMG | Quality | In progress | Medium | Whole module `review`; depends on manufacturing |
| Product Development | PDV | Product lifecycle | In progress | Low | Whole module `review` |
| Innovation Management | INN | Product lifecycle | In progress | Low | Whole module `review` |
| Product Recall Management | PRM | Product lifecycle | In progress | Low | Skeleton and drafted questions |
| Supply Chain Collaboration | SCL | SCM | In progress | Low | Whole module `review` |
| Demand Collaboration | DCL | SCM | In progress | Low | Whole module `review` |
| Customer Channel Management | CCM | SCM | In progress | Low | Whole module `review` |
| Supplier Channel Management | SUC | SCM | In progress | Low | Whole module `review` |
| Deductions and Settlement | DNS | SCM | In progress | Low | Guide found 2026-10-06 (G59731-01); skeleton and 3 drafted questions; whole module `review`. ID is DNS, not the earlier proposed DDS |
| Channel Revenue Management | CRV | SCM | In progress | Low | New 2026-10-06 (Implementing Channel Revenue Management, setup for CCM, SUC and DNS); whole module `review`; scope not assessed |
| Fiscal Document Capture | FDC | Localisation | In progress | Medium | Whole module `review`; country-specific |
| E-Signatures and E-Records | ESR | Cross-cutting | In progress | Medium | Guide only in the 26C library; confirm whether Oracle retired or renamed it |

Source guides: PDFs were downloaded 2026-10-05 for the original rows, and on 2026-10-06 for Planning Central, Deductions and Settlement, Supply Chain Orchestration, Financial Orchestration, Channel Revenue Management and Pricing. Most are 26D; Supply Planning, Production Scheduling and Planning Central are 26C, and E-Signatures and E-Records is 26C because no 26D PDF is published. Every row now has a skeleton catalog and drafted questions (sections 2.5 and 2.7). Full list in section 10.

### 3.3 SCM priority order
1. Inventory and receiving
2. Procurement and supplier processes
3. Maintenance stores and assets
4. Product master / costing / replenishment
5. Order fulfilment and logistics

---

## 4. HCM backlog

### 4.1 HCM completed items

#### HCM-01. Resolve GHR-SEN-01 skeleton status — Partial
- Status: Partial
- Statistics:
  - Flow grew from 12 steps to 16 steps
  - Status updated to l4-draft and regenerated
- Notes:
  - The flow is improved. GHR coverage is 82 of 82 processes (corrected 2026-10-05; the earlier "0 of 82" was a parser bug, see section 4.3).
  - This item stays Partial until the flow is reviewed with the business; nothing has been shown to them yet.

#### HCM-02. Regenerate run report with HRS and GHR — Partial
- Status: Partial
- Statistics:
  - run_discovery.py completed successfully
  - HRS and GHR coverage now appear in the generated run report
- Notes:
  - GHR coverage is 82 of 82 and PYC 62 of 62 and PCS 22 of 22 after the parser fix of 2026-10-05 (section 4.3). Still Partial because the business has not seen any HCM questionnaire.

#### HCM-03. Create HRS workbook and context pack — Partial
- Status: Partial
- Statistics:
  - HRS workbook created
  - HRS context pack created
  - HRS appears in workbook and module set
- Notes:
  - The artifact exists. All 85 HRS questions link to GHR processes, and GHR coverage is 82 of 82 (section 4.3).
  - The module is in progress rather than complete: no current-state input exists and the questionnaire has not been issued.

#### HCM-07. 26C delta review against HCM What's New — Done
- Status: Done
- Notes:
  - 26C, 26D and Redwood assumptions were tracked and applied in GHR/HRS notes.

#### HCM-08. Track B Payroll for Canada and PCS — Partial
- Status: Partial
- Statistics:
  - PYC: skeleton catalog, 62 of 62 processes covered by PRL questions
  - PCS: skeleton catalog, 22 of 22 processes covered by PRL questions
  - The earlier zero coverage was the parser bug in section 4.3, not missing links
- Notes:
  - This workstream is under active build, not complete.
  - The archived backlog description is outdated relative to the current validation standard.

### 4.2 HCM active work

| Item | Status | Priority | Notes |
|---|---|---|---|
| HCM-04. Review GHR 72 l4-draft flows | Review / approved at summary level | P2 | Need owner assignment by area |
| HCM-05. Show HRS questionnaire to business | Review complete, not issued | P2 | Wording still open until issue |
| HCM-06. PeopleSoft prefill for HRS | Blocked | P2 | Waiting on extracts |
| HCM-14. Redwood re-check of three flows | Blocked | P3 | Needs pod access |
| HCM-15. AI assistants in scope decision | Review | P3 | Needs business policy review |
| HCM-16. Journeys handoff decisions | Pending decision | P3 | Rehire / contingent worker decisions pending |
| HCM-17. Scope decision for eight newly cataloged HCM modules (OPI, WFS, LRN, DSK, HDK, WHS, WEL, VOL) | Planned | P2 | Catalogs and drafted questions built 2026-10-06; each questionnaire opens with a scope question. WFS overlaps UKG scheduling; WHS may overlap existing City safety systems; OPI only applies if any payroll runs outside Oracle |
| HCM-18. HR data migration approach (HDL) | Planned | P2 | Added to scope 2026-10-06. Depends on PeopleSoft and legacy payroll extracts (same blocker as HCM-06) |
| HCM-19. HCM approval rules (HAP) | Planned | P2 | Added to scope 2026-10-06. Confirm which HR transactions need approval and by whom; links to the GHR flows reviewed under HCM-04 |

### 4.3 HCM coverage parser fix (2026-10-05)

`load_questionnaire` in `generator/erpflow.py` only recognised question IDs ending in `-Q<n>`. The HRS and PRL questionnaires still use the legacy `HRS-nn` and `PRL-nn` IDs (the README says the renderer accepts both), so the coverage parser skipped all 161 questions and reported GHR, PYC and PCS as 0 covered. The regular expression now accepts both formats. After the fix: GHR 82/82, PYC 62/62, PCS 22/22, 0 unknown references, and no other module's coverage changed. The HCM links were already in place in the question files; nothing was re-pointed.

### 4.4 HCM future tracks
- Track C: Benefits and Compensation (BEN, CMP)
- Track D: Recruiting (REC)
- Track E: Talent Profiles and Performance (TPR, PRF)
- Track F: Absence and Time and Labor (ABS, TLB)
- Phase 2: GOL, CAR, TSR
- Added 2026-10-06, in scope: HCM Approvals (HAP), HCM Data Loader and Spreadsheet Loaders (HDL)
- Added 2026-10-06, scope not assessed (HCM-17): Payroll Interface (OPI), Workforce Scheduling (WFS), Learning (LRN), Dynamic Skills (DSK), Help Desk (HDK), Workforce Health and Safety (WHS), Wellness (WEL), Volunteering (VOL)

Source guides downloaded 2026-10-05 (HCM guides are unversioned): Implementing Benefits (G34710-01), Implementing Compensation (G34711-06), Implementing Recruiting (G34431-12), Implementing Performance Management (G34430-04), Using and Implementing Goal Management, Implementing Career Development, Using and Implementing Talent Review and Succession Management, Using Common Features for HCM, the HCM Security Reference and Configure Data Roles and Security Profiles. Using Career Development (G34434-01) was found later and is part of the CAR catalog. Implementing Enhanced Talent Profiles was not found. Guides for Absence, Time and Labor and Talent Profiles were already local.

---

## 5. Public Sector industry backlog

### 5.1 Public sector / localisation workstreams

| Workstream | Status | Priority | Notes |
|---|---|---|---|
| Financials for the Public Sector | In progress | High | FPS skeleton catalog and 8 drafted questions built; confirm municipal fit (budgetary control, encumbrances, year-end carry-forward) with Finance |
| Public Sector Compliance and Regulation Common | In progress | High | City confirmed it applies (2026-10-05); PSR skeleton catalog built, 572/572 covered |
| Community Development Permits | In progress | High | New 2026-10-06 (Using Community Development Permits G61428-01, now a PDF); CDP skeleton (158 L3) and 9 drafted questions; scope not yet confirmed, probably in scope with PSR |
| Community Development Planning and Zoning | In progress | High | New 2026-10-06 (G61434-01); PZN skeleton (139 L3) and 8 drafted questions; scope not yet confirmed |
| PSCR Financials Framework | In progress | Medium | New 2026-10-06 (Implementing Your Financials Framework G61430-01); PFF skeleton (37 L3) and 5 drafted questions covering fees, payments, deposits and Receivables integration |
| Financials for the Americas | In progress | Medium | Skeleton built. The guide covers Mexico, Brazil and other Latin American localizations only, with no Canadian content; marked `review` |
| Fiscal Document Capture | In progress | Medium | Skeleton and 2 drafted questions built; country-specific capture, confirm the jurisdiction |
| U.S. Federal Financials | In progress | Low | Skeleton built, 64 of 65 rows `review` as non-Canadian |
| Financials for EMEA | In progress | Low | Skeleton built, marked `review` as non-Canadian |
| Financials for Asia Pacific | In progress | Low | Skeleton built, marked `review` as non-Canadian |

Source guides: 26D PDFs downloaded 2026-10-05 for Financials for the Public Sector, the Americas, EMEA and Asia Pacific, and Fiscal Document Capture. U.S. Federal Financials (G59659-01) was located later and has a catalog, with 64 of its 65 rows marked `review` as non-Canadian (the other is the shared Configuring and Extending reference).

**Decision (2026-10-05): Public Sector Compliance and Regulation Common (PSCR) applies to the business.** Oracle's permitting, licensing, planning and code enforcement guides were downloaded the same day (26D unless noted): Implementing Permitting and Licensing G61427-01 (510 pp), Implementing Your Agency G61429-01, Using Business Licenses G61436-01, Using Community Development Code Enforcement G61435-01, Implementing Your Cloud Integrations G61432-01, Configuring User Experience G61431-01, File-Based Data Import (22B), plus the older Implementing Compliance and Regulation (21C) and Security Reference (21C). Oracle publishes most permit, planning and inspection setup as help topics with no PDF, so those need the web help as the source (`refs` entries) when the catalog is built. Next step: build the PSCR skeleton catalog (proposed ID PSR) with `generator/build_guide_skeleton.py`, then triage and question it as for the other modules. Details in `source/oracle_pdf/MANIFEST.md`. **Done:** PSR built 2026-10-05. On 2026-10-06 Oracle's 26D PSCR library listed PDFs for Using Community Development Permits, Using Community Development Planning and Zoning, and Implementing Your Financials Framework, so permit and planning content no longer depends on help topics alone; these are cataloged as CDP, PZN and PFF (section 2.7). PSCR security (Implementing Security G61433-01) is a source for ISC.

### 5.2 Public sector requirement assumptions
- Municipal financial policy and PSAB alignment are likely relevant.
- Public sector modules should be localised for Ontario municipal requirements.
- Funding, grants, tax and procurement controls should be explicitly reviewed.

---

## 6. Fusion AI backlog

### 6.1 Oracle AI and ERP AI status

| AI item | Status | Notes |
|---|---|---|
| Oracle AI for Fusion Applications | Done | Oracle docs explicitly list AI capabilities |
| AI Agent Studio | Done | Oracle-supported agent tooling is documented |
| ERP AI features | Done | ERP feature catalog is documented |
| Ledger Agent | Done | Explicitly listed as AI agent / agentic app |
| Partner-built agents | Planned | Marketplace-based ecosystem review |

Source material retrieved 2026-10-05: "How do I use AI Agent Studio?" (26D, G59779-01, 192 pages) and the ERP AI features page saved as HTML (`source/oracle_pdf/aiafl_ai-erp.html`; it has no PDF). The "Done" statuses above mean the documentation was located, not that the business has reviewed or enabled anything.

### 6.2 AI workstream questions to capture
- Is Oracle AI enabled in the business’s Fusion deployment?
- Is the Ledger Agent or equivalent functionality active or under review?
- Are vendor AI agents used for close, journal review, cash handling or financial reporting?
- Are there contractual, privacy or security limitations to AI tools?

### 6.3 Oracle AI backlog priority
1. Ledger Agent / General Ledger AI capability review
2. AI support for close, reconciliations and journal review
3. AI support for payables/payments and cash processing
4. HCM AI support and assistant scope review
5. Governance, security and partner-agent review

---

## 7. Common Books and Common documentation backlog

| Workstream | Status | Notes |
|---|---|---|
| Common books | In progress | 26D PDFs downloaded 2026-10-05: Using Common Features, Implementing Applications, Securing Applications, Configuring and Extending Applications (G59634-01, cited as ref `cfx` in every skeleton catalog), Security Reference for Common Features, and Implementing Common Features for SCM and for Financials and Project Management. Since 2026-10-06, Securing Applications and the identity domain chapter of Configuring and Extending Applications are ISC sources, and the Workflow Approvals and Notifications chapter of Implementing Applications is a HAP source. The rest is not cataloged |
| Identity and security controls (ISC) | In progress | Added to scope by the business 2026-10-06; one cross-pillar catalog (589 L3) and 15 drafted questions. Needs the business's identity provider and single sign-on decision and an owner in IT Security |
| Risk Management and Compliance (RMC) | In progress | New 2026-10-06 from Implementing Risk Management, Using Advanced Controls and Using Access Certifications (26C); 125 L3, 7 drafted questions; scope not assessed (licensed separately) |
| Common applications readiness | Planned | Needed for version tracking and delta management |
| Redwood adoption | Planned | Affects user experience and release assumptions |
| AI readiness | In progress | Important due to Oracle AI / agent roadmap |
| Cloud release-note tracking | Planned | Needed before changing source baselines |

---

## 8. Recommended next priorities

Updated 2026-10-06. Nothing has been issued to the business, so the first gate for every module is the shared-fact confirmation.

Decisions recorded 2026-10-05:
- **Pilot wave:** all modules are required for the pilot wave. There is no narrower first wave, so every catalog and questionnaire has to be ready, and every shared fact confirmed, before the first issue. The questionnaires may still go out in stages.
- **Scope workshop:** the `review` rows (AST 29, PRO 27, RCG 15, IVM 53, MNT 129) go to a scope workshop; none is decided or removed until then.
- **PSCR:** Public Sector Compliance and Regulation Common applies to the business and is in scope (section 5).

Decisions recorded 2026-10-06:
- **Scope additions:** Identity and Security Controls (ISC), HCM Approvals (HAP), and HCM Data Loader with the spreadsheet loaders (HDL) are in scope.
- **Future applications:** Octave EAM, UKG and Microsoft Dynamics 365 (CRM and Commerce) will be added as applications alongside Oracle Fusion Cloud; the catalog viewer shows them as placeholders.

### Priority 1
- Confirm the Draft shared facts with their owners (Finance/GL confirmation pack first) and dry-run the agent-led collection on one process. With all modules in the pilot wave, no module can be left out of the fact confirmation
- Catalogs for the pilot wave are built (PSR, Tier 2 ERP, planned SCM, HCM Tracks C to F, section 2.5), and every module-level guide in Oracle's current libraries now has a catalog except the HTML-only EPM integration guide (section 2.7)
- Hold the scope workshop for the `review` rows in the five rebuilt modules (AST, PRO, RCG, IVM, MNT) and the whole-module `review` catalogs, and decide scope for the 14 not-assessed modules (OPI, WFS, LRN, DSK, HDK, WHS, WEL, VOL, CDP, PZN, PFF, RMC, CRV, PRI); then draft L4 flows only for rows that truly branch. **Workshop pack ready (2026-10-06):** `dist/Scope_Workshop_Pack.xlsx`, built by `generator/scope_workshop_pack.py`, lists 36 module decisions (the 14 not-assessed modules and the 23 whole-module `review` catalogs, CRV being both) and 446 row decisions (`review` rows in modules otherwise in scope; DSK's two AI rows fall under its module decision), each with its reason and linked or opening scope question. Decisions typed into the yellow columns are kept when the pack is regenerated
- **Workshop briefing packs (2026-10-06):** one per pillar plus a cross-cutting security session, `dist/briefings/Workshop_Briefing_ERP`, `_SCM`, `_HCM`, `_PSR` and `_XCT` (.md and .docx), built by `generator/workshop_briefing.py` from the catalogs, questionnaires, shared facts and the scope workshop pack, with the Word copy from `generator/briefing_docx.js`. Each pack gives attendees, the module and feature scope decisions (grouped by reason, showing any decision typed into the scope pack), open issues and cross-pillar dependencies, the shared facts to confirm, questionnaire readiness, and its security (ISC) questions: pillar-specific ones in each pillar pack, the 17 general ones (sign-on, accounts, integrations, certificates) in the cross-cutting pack. Open issues, attendees and fact owners are kept by hand in `sprints/workshop_briefings.yaml`; update it when this backlog changes and rerun. Module / feature decisions, issues, facts, questionnaires (questions): ERP 5 / 103, 12, 13, 24 (550); SCM 19 / 229, 8, 2, 31 (432); HCM 8 / 101, 14, 22, 22 (503); Public Sector 3 / 13, 8, 0, 4 (93); cross-cutting 1 / 0, 6, 0, 2 (54)
- Name owners and start the three business scope additions: ISC (identity provider and single sign-on decision, IT Security owner), HAP (HCM-19) and HDL (HCM-18)
- Resolve HCM-04, HCM-05, HCM-15 and HCM-16 (decisions and owners); HCM-06 and HCM-14 stay blocked on extracts and pod access. The HCM question links are done (GHR 82/82, PYC 62/62, PCS 22/22, section 4.3)
- Finish refining the drafted pilot-wave questions (section 2.6): a first pass is done (scope triage, plain wording, 13 broad questions split), but 113 of the 403 pilot-wave questions still link more than 15 guide rows and every question's wording still needs a check against its guide by a BA. The 185 questions drafted 2026-10-06 for the 26 new catalogs (section 2.7) need the same pass. **Refinement batch 1 done 2026-10-06 (the three business scope additions):** HAP 3 to 9 questions, HDL 14 to 47, ISC 15 to 47. Each question is written from the guide section titles and text, not the chapter title, and links at most 15 rows (one documented exception, HDL-LPS-Q6, a single yes-or-no scope question for 45 non-Canadian payroll rows). Checking against the guide text corrected one draft claim: Oracle sets no approval expiry by default and withdraws open requests after 180 days, rather than the 30-weekday figure in a guide example. Coverage is unchanged (HAP 40/40, HDL 299/299, ISC 482/482); v1 files are in `archive/questionnaires_pre_refine_2026-10-06/`. **Batch 2 done 2026-10-06 (PSR):** the 19 broad PSR questions were split by guide section into 56 (PSR 34 to 71 questions, widest 15 rows); each split partitions the original links exactly, so coverage is unchanged (572/572). Checking against Implementing Your Cloud Integrations corrected a v1 question: Oracle Permitting and Licensing runs its workflows and fee calculations on OCI Process Automation, so the question is who designs them, not whether to use it. **Batch 3 done 2026-10-06 (all remaining in-scope modules):** REC 25 to 58 questions, BEN 21 to 36, CMP 21 to 45, TLB 20 to 34, PJC 26 to 36, and FAR, MNT, PEM, PRF, ABS, RVM, SLG, AHB, CCT, IVM (INV questionnaire), LSA, SCO and TAX. Each broad question was split by guide section into chunks of at most 15 rows that partition its links exactly, so coverage is unchanged in every module; first parts keep the original IDs. US-only sections (ACA, FSA, HSA in BEN; state and county fields in TLB) and AI or third-party-profile features (REC, PRF) carry a note for the workshop. Total now 1,689 questions. **Status:** no question in an in-scope module links more than 15 rows except HDL-LPS-Q6 (documented). 67 over-broad questions remain only in the 36 modules awaiting the scope workshop and the phase 2 modules (GOL, CAR, TSR); refine those once the workshop rules. Still open for every module: a BA read of each question against its guide text before issue. **Guide check of the first-issue questionnaires done 2026-10-06 (GL, RCV, APY, PRC; 245 questions):** few questions assert Oracle behaviour, and those that do are correct, so the check concentrated on links. Fixed: 3 wrong GL links (journal approval linked to invoice approval, calendars on the entity question, approvals on the journal-types question); 6 RCV questions linked to catalogs built since (RVM, CFG intercompany and enterprise); 21 APY questions re-linked (supplier master to PRO, expenses to EXP, budget checks to FPS, grants and project charging moved off 'Transfer to Assets' to GRM and PJC, segregation of duties to ISC); 24 PRC questions re-linked from overview-only rows to specific sections (qualification, sourcing awards, requisition approval, PO change and dispatch) and to FPS, TAX, ISC and CFG. Localisation fixes: revenue section now PS 3400 Revenue (not IFRS 15 / ASC 606), PRC tax question asks about GST/HST and self-assessment (not VAT), audit question names the Auditor General (not SOX). Coverage unchanged (C2C 56/56, I2P 25/25, CFG 31/31, GLG 11/11, PRO 147/147). ~~**Gap found:** no catalog covers construction holdbacks under Ontario's Construction Act (I2P-INV-Q18); needs a design decision.~~ **Corrected 2026-10-06:** Oracle supports holdbacks as retainage in Complex Work Procurement (Using Procurement 26D, inside the Create Purchase Order chapter that PRO-PO-02 covers): retainage rates and caps on purchase order lines, progress payment schedules and work confirmations, with retainage withheld from matched invoices and released later. I2P-INV-Q18 and SHARED-FAP-Q2 now link PRO-PO-02 and I2P-INV-01; fit with the Act's holdback and prompt payment rules needs a BA review. **Second round done 2026-10-06 (FIN and INV, covering SLA, AST, RCG and IVM):** SLA and AST links were already section-accurate. FIN: 30 imported general ledger questions marked 'not yet linked' now link to GLG, CFG, PRJ, FPS and FAR; allocations (GLG-ALC-Q1..Q3) stay unlinked because the 11-row GLG catalog has no allocations section (gap). INV: 27 questions re-linked, mainly three blocks that each pointed at one catch-all row (RCG-RCV-Q1..Q6 at Receiving Parameters, IVM-TRX-Q1..Q6 at Subinventory Transfers, IVM-CNT-Q1..Q3 at Cycle Counting), plus fulfilment questions to the new Shipping catalog, cost books to SCC and roles to ISC. **Localisation scan of all 83 questionnaires** for US and international terms: 15 hits, 4 corrected (APY 1096/1099 now asks about Regulation 105 non-resident withholding; PRC OFAC now sanctions screening, WSIB and insurance; PRJ use tax/reverse charge/VAT now self-assessed GST/HST and HST rebates; SHARED IFRS vs GAAP now PSAS full accrual vs budget-basis and FIR reporting); the rest are intended (FUS) or already Canadian. Coverage unchanged in every touched module; pipeline 0 problems. **Third round done 2026-10-06 (PRJ and MNT):** PRJ links were right but each pointed only at its one-row summary area in the 16-row PRJ catalog; 33 questions now also link the specific sections of PJC, PEM, PJB, PPR, GRM, ISC, TLB, EXP and FPS, so their answers reach those fit-gap workbooks. Fixed: PPR-RPT-Q1 (reports and dashboards) pointed at the catch-all 'additional requirements' row and now links Project Performance Reporting. MNT links were already section-accurate except MNT-PM-Q1..Q3 (overview only) and MNT-WRK-Q3; 5 questions relinked. Coverage unchanged, 0 problems. **Fourth round done 2026-10-06 (HRS and PRL):** both were built against the GHR, PYC and PCS flows and every link matched its question; no wrong links. 15 questions gained a specific section in a newer catalog: approvals in HAP (HRS-17, -28, -47), user provisioning and person security in ISC (HRS-35, -44, -51, -63), loaders in HDL (HRS-16, PRL-56, -57), vacation accrual in ABS (PRL-36, -37, -74), time card resubmission in TLB (PRL-17) and payroll encumbrance in FPS (PRL-64). PRL-10 now notes that Global Transfers were ruled out of scope on 2026-10-04, so the question confirms that ruling. Coverage unchanged (GHR 82/82, PYC 62/62, PCS 22/22), 0 problems. **The link check now covers the ten questionnaires most likely to be issued first: GL, RCV, APY, PRC, FIN, INV, PRJ, MNT, HRS, PRL**. **Guide-text check of the remaining in-scope questionnaires done 2026-10-06 (33 modules, 602 questions):** every factual statement about Oracle was verified (HAP, PSR and TAX-TRN-Q1; Oracle's tax registration validation chapter covers 40 countries and not Canada). A topic-match test flagged 48 questions, 45 of them only plain-language wording. Corrected: BEN-BEE-Q2 (links the Excel integrated workbooks for all benefits data, not just enrollments), and five ISC questions (SAS-Q1, -Q2, -Q4 linked the 'Setting Up Application Security' chapters, which cover user names, passwords and notifications, but asked about data access; data scope is now asked in SAS-Q3 and INT-Q9, which link the Data Assignments and Role-Provisioning data access sections, and SAS-Q5 and -Q7 now name the directory sync processes they link). HDL and HAP checked chapter by chapter: consistent. Links unchanged; coverage unchanged; 0 problems. **SHARED checked 2026-10-06 (36 cross-module questions, missed by the earlier rounds):** 30 questions now link specific sections in CFG, GLG, FPS, I2P, PRO, AST, PJC, GRM, FAR, SLA, ISC and RMC (only 8 had links before, all to CFG). Checked against the guides: budgetary control levels are absolute, advisory and track, and control budgets can allow overrides of insufficient-funds and closed-period failures (Using Financials for the Public Sector); two questions reworded (control levels; the garbled close question). Six stay unlinked as recorded gaps: GL revaluation and translation (SHARED-FX-Q4, same gap as allocations; Implementing Accounting Hub's period close chapter documents both), and ERP and SCM integration and data conversion tools (SHARED-INT-Q1, -Q2, SHARED-MIG-Q1 to Q3; no catalog covers REST, file-based data import or Oracle Integration Cloud outside HCM). Coverage unchanged, 0 problems. Every in-scope questionnaire has now had a link or guide-text check
- The uncovered rows in the five rebuilt modules and CFG are closed (section 2.6); the `review` rows are covered by scope-confirmation questions for the workshop

### Priority 2
- Confirm public sector municipal fit and tax / grant controls
- Review Oracle AI and vendor AI coverage
- Get the missing guides: Implementing Enhanced Talent Profiles, and the PSCR help topics that still have no PDF (Deductions and Settlement was found 2026-10-06). Decide how to catalog the HTML-only Using EPM with Oracle Fusion Cloud Financials guide
- Write a scope proposal for each future application (Octave EAM, UKG, Dynamics 365) before building its catalogs; UKG first, because it decides whether ABS, TLB and WFS stay in Oracle scope
- ~~Add a duplicate process-ID check across catalogs to `run_discovery.py` (section 2.7)~~ **Done 2026-10-06:** the run now stops with `duplicate area or process IDs across catalogs: <ID> in <catalog>, <catalog>` before writing anything. Tested against a deliberate PEM-RES clash; the full pipeline passes with all 87 catalogs

### Priority 3
- Expand planning, distribution, manufacturing and lifecycle modules to L4
- Catalog the Common books
- Keep the Oracle AI and Common Books workstreams aligned with release updates; re-check the 27A guides when Oracle publishes full PDFs

---

## 9. Summary recommendation

The repository is now in a stronger position than the original backlog records suggested:
- Receivables, Payables and General Ledger are built with full question coverage; none has been validated by the business yet.
- Configuration is 31 of 31.
- Fixed Assets, Procurement, Receiving, Inventory and Maintenance were rebuilt from the guides on 2026-10-05, scope-triaged and given new questions; they now await the scope workshop.
- HCM track A and payroll are still active workstreams rather than completed work.
- As of 2026-10-06 every module-level guide in Oracle's current libraries has a catalog with drafted questions (87 catalogs), except one HTML-only guide; Identity and Security Controls, HCM Approvals and HCM Data Loader were added to scope.
- Oracle’s official documentation confirms a real AI and agent roadmap across Fusion Applications.

The remaining work is dominated by process completion, municipality-specific localisation, and AI/governance review. This consolidated backlog should serve as the active working document going forward, with explicit Partial status for items that are built but not yet complete under the repo’s validation criteria.

---

## 10. Source guides retrieved 2026-10-05 and 2026-10-06

All files are in `source/oracle_pdf/`; `MANIFEST.md` there records release, part number, pages, hash and URL for each. Release is the latest available: the 27A URLs return the docs landing page, so 26D was used, falling back to 26C where no 26D PDF is published. HCM guides are unversioned.

| Area | Modules and guides |
|---|---|
| Financials (26D) | AST: Using Assets, Implementing Assets. TAX: Using Tax. EXP: Using Expenses. RVM: Using Revenue Management. LSA: Using Lease Accounting. JVM: Using Joint Venture Management. AHB: Implementing Accounting Hub. FPS, FAM, FEM, FAP: Using Financials for the Public Sector, the Americas, EMEA and Asia Pacific |
| Procurement and SCM (26D unless noted) | PRO: Using Procurement, Using Procurement Contracts (unversioned). RCG: Using Receiving. IVM: Using Inventory Management (26C), Advanced Inventory Management, plus the Inventory chapter of Implementing Manufacturing and Supply Chain Materials Management. MNT: Using Maintenance, Getting Started with Your Maintenance Implementation. PMD, SCC, RPL: Using Product Master Data Management, Supply Chain Cost Management, Replenishment Planning |
| Planned SCM (26D unless noted) | Order Management, Shipping, Service Logistics, Demand Management, Sales and Operations Planning, Order Promising, Backlog Management, Supply Planning (26C), Manufacturing, Production Scheduling (26C), Quality Management, Product Development and Implementing Product Management, Innovation Management, Product Recall Management, Supply Chain Collaboration, Demand Collaboration, Customer Channel Management, Supplier Channel Management, Fiscal Document Capture, E-Signatures and E-Records (26C) |
| Common books (26D) | Using Common Features, Implementing Applications, Securing Applications, Configuring and Extending Applications, Security Reference for Common Features, Implementing Common Features for SCM and for Financials and Project Management |
| Fusion AI (26D) | How do I use AI Agent Studio?; ERP AI features page saved as HTML |
| HCM (unversioned) | Implementing Benefits, Compensation, Recruiting, Performance Management; Using and Implementing Goal Management; Implementing Career Development; Using and Implementing Talent Review and Succession Management; Using Common Features for HCM; Security Reference for HCM; Configure Data Roles and Security Profiles |
| Retrieved 2026-10-06 (ninth batch) | Project Management 26D: Using Project Costing, Project Revenue and Billing, Project Execution Management, Project Performance Reporting; Implementing Project Execution Management; Implementing Project Financial Management and Grants Management. Using Customer Contracts (unversioned). SCM: Using Planning Central (26C), Using Deductions and Settlement, Using Supply Chain Orchestration, Using Supply Chain Financial Orchestration, Implementing Channel Revenue Management, Administering Pricing, Securing SCM (26D). HCM (unversioned): Using and Implementing Learning, Using and Implementing Dynamic Skills, Using and Implementing Help Desk, Using Workforce Health and Safety, Using Wellness, Using Volunteering, Implementing and Administering Workforce Scheduling, Administering Oracle Payroll Interface, Securing HCM, HCM Data Loader, HCM Data Loading Business Objects, Using Common Features for HCM. Risk Management and Compliance (26C): Implementing Risk Management, Using Advanced Controls, Using Access Certifications. Applications Common (26D): Securing ERP. PSCR (26D): Using Community Development Permits, Using Community Development Planning and Zoning, Implementing Your Financials Framework, Implementing Security |
| Public Sector Compliance and Regulation Common (26D unless noted) | Implementing Permitting and Licensing, Implementing Your Agency, Using Business Licenses, Using Community Development Code Enforcement, Implementing Your Cloud Integrations, Configuring User Experience; File-Based Data Import (22B); Implementing Compliance and Regulation (21C); Security Reference (21C). Permit, planning and inspection setup exists only as help topics |

Not found or not fetched: Implementing Enhanced Talent Profiles, and the PSCR help-topic-only content. Deductions and Settlement and Planning Central were found 2026-10-06. Using EPM with Oracle Fusion Cloud Financials exists as HTML only. Located later on 2026-10-05: U.S. Federal Financials, Analytics and Reports for Financials (Using and Creating and Administering) and Using Career Development.
