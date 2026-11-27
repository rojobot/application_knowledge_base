# ERP Discovery Toolkit: IT Leadership Overview

*Written for: IT leadership and programme sponsors. Source file for separate presentations, so each section stands alone. Status as of 2026-10-07.*

**Classification:** Confidential. Parts of the toolkit hold values derived from the business's interim NetSuite design and HR/payroll material. Share accordingly.

**How this file is kept current:** update the Module status tables (section 4) and the Change log (section 9) whenever a module is added, a status changes, or scope is added or removed. Sources of truth are [sprints/ERP_SCM_HCM_Detailed_Backlog.md](sprints/ERP_SCM_HCM_Detailed_Backlog.md), [archive/ERP_SCM_Backlog.md](archive/ERP_SCM_Backlog.md), [archive/HCM_BACKLOG.md](archive/HCM_BACKLOG.md) and [HCM_TRACK_B_SPRINTS.md](HCM_TRACK_B_SPRINTS.md). The consolidated backlog in the sprints folder is the active working source; the archived files are retained for history and traceability.

---

## 1. What it is

A discovery toolkit for replacing the business's interim NetSuite Financials and legacy PeopleSoft HR with Oracle Fusion Cloud (ERP, SCM and HCM). It turns Oracle's published user guides into a structured, reviewable model of what Oracle does, then uses that model to run fit-gap workshops, gather the business's current state, and prepare test scripts.

**Oracle documentation model reviewed for each module:** Use, Implement, Configure and Extend, Analyze and Report, and Secure and Integrate. Each module is reviewed against the relevant Oracle release pages so the scope is not limited to only one guide type.

**Principle:** the business's current system is the floor, not the ceiling. Everything it does today is needed in Oracle, plus more that the business will choose. Nothing is dropped from scope until the business confirms.

**Single source of truth:** one catalog file per Oracle guide (process levels L1 to L4, every step cited to a guide page). Every output below is generated from it, so the views never disagree.

## 2. Features that exist today

| # | Feature | What it produces | Status |
|---|---|---|---|
| 1 | **Process catalog** (L1 to L4, one YAML per guide) | Machine-checked model: IDs, roles, steps, source page on every step | 87 catalogs, 9,635 L3 processes. L4 flows exist for 12 (C2C, I2P, GLG, SLA, GRM, PRJ, PMD, SCC, RPL, GHR, PYC, PCS); the other 75 are L1 to L3 skeletons built from the guide outlines |
| 2 | **Fit-gap workbooks** | Excel workbook per catalog; processes, steps, linked questions and answers | Built |
| 3 | **Process diagrams** | BPMN 2.0, ArchiMate 3.1 (Archi 5.7 import-checked), Visio, PNG previews | Built, schema-validated |
| 4 | **Review pages** | Mermaid pages for quick walk-throughs of each flow | Built |
| 5 | **Discovery questionnaires** | Business edition and analyst edition per module, linked to catalog processes; process-based question IDs | 83 questionnaires, 1,448 questions; 7,833 of 7,873 processes covered (the 40 gaps are TAX country rows for other countries). None issued; see section 4 |
| 6 | **Answer workbooks and context packs** | Capture answers, sync them back, produce a context pack for each module | Built |
| 7 | **Shared facts register** | Single confirmed value (for example chart of accounts, pay frequencies) read by many questions, with owner, status and source | 38 facts: 37 Draft, 1 Confirmed |
| 8 | **Facts confirmation packs** | Short session documents for each owner to confirm or correct their facts | Built (Finance/GL, Payroll) |
| 9 | **Policy requirements register** | Maps City policies (AP and Payment Approval Policy, Procurement By-law 20-205, others) to processes and questions | Built |
| 10 | **Role library** | Shared Oracle job roles and system actors reused by every catalog | Built |
| 11 | **Test scripts** | Application test scripts generated from flows, with a navigation taxonomy (all rows Unverified until checked on a live environment) | Built for Payroll; sample only for Receivables |
| 12 | **Prefill from current state** | Pre-answered questions from interim NetSuite documents, marked as current state with page reference and confidence | Built for Receivables and Payables; HR blocked |
| 13 | **Quality gates** | Catalog check, BPMN and ArchiMate schema validation, Archi 5.7 import check, automated tests | Run each wave. 43 of 43 tests pass (2026-10-06); workbook recalculation gate needs Excel or LibreOffice |
| 14 | **Update mode** (discovery prompt v1.2) | Checks for vendor changes since the baseline release and reports impact without changing anything until approved | Built |
| 15 | **Retrieval EXpert (REX)**, the local catalog viewer (renamed from the catalog viewer 2026-10-07) | Browse application, pillar, module, area (L2), process (L3) and step (L4) with questions, answers, process maps, Security Roles and Test scripts pages. **Scope control:** In scope checkboxes at module, area, process and step level, an *In scope only* filter, and administrator-only editing (`--admin`); flags stored in `data/collected/scope/process_flags.yaml`. Resizable hierarchy panel, REX logo, About page listing current and planned features | Built; local only, no login |
| 16 | **Uploads and custom process versions** (REX) | Administrators upload documents to a temporary inbox for later AI processing. An upload can be marked as a custom version of a catalog process; the process then lists the original and each custom version with a download link | Upload and linking built; the AI step that reads the document is planned (section 6.1) |

## 3. Uses by resource type

| Resource type | How they use it | How they benefit |
|---|---|---|
| **IT leadership and programme sponsors** | Read this overview; track module status and open decisions; use the fit-gap workbooks for scope and risk | One view of scope, progress and decisions; fewer surprises at design time |
| **Enterprise and solution architects** | ArchiMate and BPMN models; integration seams between modules (for example Payroll to Cash Management, Octave to Oracle) | Consistent models traceable to vendor pages; integration requirements captured early |
| **Integration developers and the OIC owner** | Integration requirements from process hand-offs (Questica, Octave feeds, payroll to bank) | Interfaces specified with direction, frequency and failure handling before build |
| **Business analysts and the discovery lead** | Questionnaires, answer workbooks, fit-gap workbooks, facts register | Workshops start from documented Oracle behaviour; answers stay linked to processes and are reusable |
| **Functional leads (Finance, Payroll, HR, Procurement, Inventory)** | Business-edition questionnaires, facts confirmation packs, review pages | Plain-language questions; confirm a fact once instead of answering it in many places |
| **Implementation partner** | Catalogs, flows and fit-gap as a requirements baseline | Faster onboarding; every requirement cited to Oracle documentation |
| **Test lead and testers** | Generated test scripts and navigation taxonomy | Scripts exist before configuration; coverage ties back to processes |
| **Security and compliance / privacy** | Role library, policy register, confidentiality classes | Role mapping starts early; policy requirements traced to processes |
| **Data migration team** | Process steps and prefill sources (vendors, customers, chart of accounts files) | Knows which current-state files feed which Oracle objects |
| **Change management and training** | Flows and review pages as the basis for role-based materials | Process steps and roles already defined |
| **Auditors and project assurance** | Source citations, decision logs, status in backlogs | Traceable decisions and an evidence trail |

## 4. Module status

**Legend:** *Catalog* means the process model exists. *Flows* means L4 steps built. *Questionnaire* means drafted. *Issued* means shown to the business, and IDs and wording are then frozen. No questionnaire has been issued yet.

### 4.1 Scope and status (all modules)

87 catalogs in five pillars. The full module-by-module list, with the Oracle guide behind each, is in [Module_Scope_by_Pillar.md](Module_Scope_by_Pillar.md).

Status values:
- **Flows built:** catalog with L4 steps, and every process covered by a question.
- **Skeleton, questions drafted:** L1 to L3 from the guide outline, no L4 yet; every process covered by a drafted question. Questions written from chapter titles are a BA starting point, not issue-ready.
- **Deferred:** phase 2.

"Coverage" is processes covered by at least one question, from the 2026-10-06 pipeline run.

| Pillar | Modules | Status | Coverage | Notes |
|---|---|---|---|---|
| ERP / Finance | **C2C** Receivables, **I2P** Payables, **GLG** General Ledger, **SLA** Subledger Accounting, **PRJ** Project Financial Management, **GRM** Grants | Flows built | C2C 56/56, I2P 25/25, GLG 11/11, SLA 19/19, PRJ 16/16, GRM 7/7 | GLG is the lead finance stream; close, reconciliations and vendor AI capability are business-confirmation items. PRJ is limited to the project-controls backlog and needs municipal localisation |
| ERP / Finance | **CFG** Configuration | Built (L3 plus questions by design) | 31/31 | L4s limited to true branching decisions |
| ERP / Finance | **AST** Fixed Assets | Skeleton, questions drafted | 76/76 | Depreciation walkthrough with Financial Analysts not yet held |
| ERP / Finance | **PJC** Project Costing, **PJB** Revenue and Billing, **CCT** Customer Contracts, **PEM** Project Execution, **PPR** Performance Reporting | Skeleton, questions drafted (new 2026-10-06) | 100% each | Fill the project guides that PRJ does not cover |
| ERP / Finance | Tier 2: **TAX**, **EXP**, **RVM**, **LSA**, **AHB**, **FAR**, **FPS** | Skeleton, questions drafted | 100% except TAX 51/91 | TAX's 40 uncovered rows are other countries' tax regimes, marked `review` |
| ERP / Finance | **FAM**, **JVM**, **FEM**, **FAP**, **FUS** | Skeleton, questions drafted; flagged `review` | 100% | Commercial or non-Canadian; still in scope until the business decides |
| SCM | Tier 1: **PRO** Procurement (includes Procurement Contracts), **RCG** Receiving, **IVM** Inventory, **MNT** Maintenance, **PMD**, **SCC**, **RPL** | PRO, RCG, IVM and MNT skeleton with questions; PMD, SCC and RPL flows built | 100% each | MNT is reduced scope; Octave keeps work orders. Inventory and receiving are the next SCM priority |
| SCM | Tier 3: **OMG**, **SHP**, **SLG**, **PRM**, **ESR**, **SCO**, **FOS** | Skeleton, questions drafted | 100% each | SCO and FOS new 2026-10-06. ESR's guide is only in Oracle's 26C library |
| SCM | Tier 3 flagged `review`: **SPL**, **DMG**, **SOP**, **OPR**, **BLM**, **MFG**, **PSC**, **QMG**, **PDV**, **INN**, **SCL**, **DCL**, **CCM**, **SUC**, **FDC**, **PLC**, **DNS**, **CRV**; and **PRI** Pricing | Skeleton, questions drafted | 100% each | Commercial, manufacturing or planning functions; each questionnaire opens with a scope question. PLC, DNS, CRV and PRI new 2026-10-06 |
| HCM | **GHR** Core HR, **PYC** Payroll for Canada, **PCS** Payroll Costing | Flows built | GHR 82/82, PYC 62/62, PCS 22/22 | Nothing business-validated; payroll source and requirements remain open |
| HCM | **HAP** HCM Approvals, **HDL** HCM Data Loader and Spreadsheet Loaders | Skeleton, questions drafted (added to scope by the business 2026-10-06) | 100% each | HDL is the HR data-migration tool. Its 45 rows for other countries' payroll are marked `review` |
| HCM | Tracks C to F: **BEN**, **CMP**, **REC**, **TPR**, **PRF**, **ABS**, **TLB** | Skeleton, questions drafted; **TLB out of scope** (2026-10-07, not in the SKU list); **ABS out of scope** (2026-10-17, UKG owns absence); the rest in scope | 100% each | Decision 2026-10-17: UKG owns time, scheduling and absence. The ABS, TLB and WFS catalogs are kept; their catalog `relevance` values are unchanged. The UKG-to-Oracle handoffs (time and absence to payroll and costing) are undesigned. See [UKG_Scope_Proposal.md](../docs/UKG_Scope_Proposal.md) |
| HCM | **OPI** Payroll Interface, **WFS** Workforce Scheduling, **LRN** Learning, **DSK** Dynamic Skills, **HDK** Help Desk, **WHS** Workforce Health and Safety, **WEL** Wellness, **VOL** Volunteering | Skeleton, questions drafted (new 2026-10-06); scope set 2026-10-07 from the business's Oracle SKU list | 100% each | **In scope:** OPI, DSK, WHS, WEL, VOL. **Out of scope:** WFS, LRN, HDK (not in the SKU list). WHS, WEL and VOL are assumed to fall under Work Life Solutions; confirm these assumptions. WFS is confirmed out of scope: UKG owns scheduling (2026-10-17) |
| HCM | **GOL**, **CAR**, **TSR** | Deferred (phase 2) | 100% each | Catalogs and questions exist; build flows when phase 2 is approved |
| Public Sector | **PSR** Public Sector Compliance and Regulation | Skeleton, questions drafted | 572/572 | City confirmed it applies (2026-10-05) |
| Public Sector | **CDP** Permits, **PZN** Planning and Zoning, **PFF** Financials Framework | Skeleton, questions drafted (new 2026-10-06); **scope not yet assessed** | 100% each | Probably in scope with PSR; confirm |
| Cross-cutting | **ISC** Identity and Security Controls | Skeleton, questions drafted (added to scope by the business 2026-10-06) | 482/482 | Users, roles, data security, single sign-on and identity domain across all pillars |
| Cross-cutting | **RMC** Risk Management and Compliance | Skeleton, questions drafted (new 2026-10-06); **scope not yet assessed** | 109/109 | Segregation-of-duties controls and access certification; licensed separately |

Scope rule: every module stays in scope until the business confirms otherwise. `review` flags are analyst guesses, not decisions. No questionnaire has been issued yet.

**Scope flags in REX (2026-10-07):** all 87 modules were first marked In scope in the viewer. The HCM scope was then aligned to the business's `Oracle_SKUs_Details.docx`: TLB, WFS, LRN and HDK set out of scope; the other HCM modules in scope. All other pillars remain In scope pending the business. Assumptions behind the HCM mapping (WHS, WEL, VOL under Work Life Solutions; PCS with payroll; TPR with Talent Management; HAP and HDL part of base HCM) need confirmation.

One Oracle guide has no catalog: Using EPM with Oracle Fusion Cloud Financials, which Oracle publishes as web pages only.

### 4.2 Imported module-family questionnaires

These generic v1 questionnaires were imported before the catalogs existed. They are now linked to catalog processes, but none has been shown to the business, and all need Ontario municipal localisation first.

| Module family | Questionnaire | Linked catalogs |
|---|---|---|
| Finance (Assets, SLA, configuration) | FIN, 95 questions | AST, SLA, CFG, GRM |
| Procurement and Contracts | PRC, 96 questions | PRO, RCG, CFG |
| Inventory | INV, 107 questions | IVM, RCG, RPL; check against the current inventory application |
| Project | PRJ, 37 questions | PRJ |
| Shared and cross-module | SHARED, 36 questions | CFG, PRJ; feeds all of the above |

### 4.3 Cross-cutting work

| Item | Status |
|---|---|
| Questica (budget and capital reporting) integration requirements | Questica stays; Oracle must keep supplying actuals and commitments. Requirements to specify |
| Basware replacement | Decided 2026-10-03; Basware design documents not yet in hand |
| Fixed asset depreciation walkthrough | Questions written (AST-FA-Q2 to Q19); meeting with Financial Analysts not yet arranged |
| Configuration catalog (CFG) | Wave 0 done 2026-10-04 |
| Shared facts confirmation | 38 facts: 37 Draft, 1 Confirmed |
| Identity and security controls (ISC) | Added to scope 2026-10-06. One catalog across all pillars: Securing Applications, ERP, HCM and SCM, Public Sector security and the identity domain. Needs the business's identity provider and single sign-on decision, and an owner in IT Security |
| HR data migration (HDL) | Added to scope 2026-10-06. HCM Data Loader and the spreadsheet loaders; depends on PeopleSoft and legacy payroll extracts |
| HCM approvals (HAP) | Added to scope 2026-10-06. Oracle has no standalone guide; sourced from the approvals chapters of Common Features for HCM and Implementing Applications |

## 5. Future applications

| Application | Position | Status |
|---|---|---|
| **Octave EAM** (formerly HxGN EAM, Infor EAM) | Octave keeps **work orders**; Oracle Inventory, Receiving and Procurement take over stores; Oracle Maintenance in reduced scope. Interfaces to Oracle (vendor, department-ID, project-ID, exchange-rate feeds today via NetSuite; stores, receipts, issues, cost postings to confirm) | EAM meeting questionnaire drafted (58 questions, including 8 IT and OIC questions); support documents read by keyword; meeting with the EAM Program Director not yet held. **Working assumption (2026-10-04): all Octave interfaces built on Oracle Integration Cloud (OIC)**; licensing and ownership unconfirmed |
| **UKG** | Named as a future application. Not yet scoped here. Expected touchpoints: time and labor and possibly scheduling feeding Payroll (PYC), absence and Core HR (GHR), and costing to General Ledger. Decision 2026-10-17: UKG owns time, scheduling and absence, so Oracle Absence, Time and Labor and Workforce Scheduling (HCM-12) are out of scope and become an integration | **Scope proposal written 2026-10-17** ([UKG_Scope_Proposal.md](../docs/UKG_Scope_Proposal.md)); nothing cataloged. Open: UKG product and release, a citable source, an owner, and the UKG-to-Oracle handoff design |
| **Microsoft Dynamics 365 (CRM and Commerce)** | Named as a future application. Customer relationship management and commerce; scope and integration points with Oracle (customers, orders, receivables, pricing) not yet defined | **Not started.** Shown as a placeholder in the catalog viewer; first step is a scope proposal |
| **POSSE Enterprise Platform** (Computronix) | Added 2026-10-07 as a planned application. Scope and integration points with Oracle not yet defined; what the business uses it for is to be confirmed | **Not started.** Placeholder in REX; first step is a scope proposal |

## 6. AI Agent

A software discovery agent is designed (technology-agnostic) in [ERP_Discovery_Agent_Design.md](ERP_Discovery_Agent_Design.md). It is a design, not a running service.

**What it does**
- Gathers vendor documentation, the business's current-state documents and integration documents.
- Answers questions about everything it has gathered, citing records or passages, stating release or date, separating source from judgement, and saying when the source is silent.
- Answers integration questions such as "how are these two applications integrated?" with an explanation plus the original documents, links and drawings, subject to confidentiality class. Separates documented from inferred and lists what is missing.
- Drafts enhancement documents from the vendor's documentation. Every enhancement must tie to a catalog process and the steps affected. Options rest on documented mechanisms, and web-client changes and reports are shown before any code extension.
- Runs update checks against new vendor releases and re-assesses enhancements.

**Controls agreed**
- Three confidentiality classes: 1 public vendor documents, 2 internal business documents, 3 role-limited. Unknown is treated as class 2. Only a human lowers a class.
- Read-only connectors to SharePoint and Azure DevOps, granted by the SharePoint Owner and the ADO Administrator. The Cloud Administrator creates a dedicated non-personal identity with least privilege. Source permissions apply in addition to the classes, checked at query time.
- The retrieval index is a rebuildable aid, never the system of record. The agent drafts; people review, approve, build and file.

**How different resources benefit**

| Resource | Benefit |
|---|---|
| Executives and sponsors | Fast, sourced answers on scope, status and risk |
| Analysts | Less time searching documents; draft enhancement and fit-gap text with citations |
| Architects and integration developers | Integration questions answered with originals attached |
| Functional leads | Plain answers about what Oracle does and what the business said |
| Security and compliance | Auditable access: every answer filtered by class and source permission |

**Open:** accountable role for the agent identity, credential storage and rotation, one identity or one per connector, enhancement template and approval path, who confirms the extension-documentation list.

### 6.1 AI backlog

Planned AI and analytics features for REX are tracked in [AI_BACKLOG.md](AI_BACKLOG.md); none is built. They are also listed on the REX About page.

| # | Feature |
|---|---|
| 1 | Custom business process built from an uploaded document, with the original kept alongside |
| 2 | Scope recommendation from SKU and licence documents |
| 3 | Scope and coverage analytics dashboard |
| 4 | Answer drafting and gap detection for discovery questions |
| 5 | Fit-gap and customization analysis |
| 6 | Test script generation and maintenance |
| 7 | Audit trail of scope and version changes |
| 8 | Natural-language search and Q&A over the catalog |
| 9 | Role and security conflict analytics |
| 10 | Planned-application mapping (Octave EAM, UKG, Dynamics 365, POSSE) |
| 11 | **Segregation of duties (SoD) analysis across applications**, from each application's uploaded security data and process documentation showing crossover tasks. Complements RMC (Oracle's own SoD controls) |
| 12 | **Questions and answers by application, pillar and module.** A question listed under more than one module shows the answers already recorded and can take a new one. Answers are never deleted; each is date/time stamped when received. Tying an answer to a user waits until there is a login |

Rules for all of them: a person approves every AI output, originals are never overwritten, and processing stays local unless the business approves otherwise.

## 7. Key decisions on record

| Date | Decision |
|---|---|
| 2026-10-03 | Basware is replaced by Oracle; Questica stays |
| 2026-10-03 | Inventory moves from Octave to Oracle; Octave keeps work orders; Maintenance reduced scope |
| 2026-10-03 | Oracle performs depreciation (working assumption straight-line by asset class) |
| 2026-10-03 | Target the latest Oracle release (26D or later defaults); Journeys added to Core HR; Process Automation out of scope |
| 2026-10-04 | Octave integrations assumed on OIC |
| 2026-10-04 | Questions organised by business process with process-based IDs |
| 2026-10-04 | Configuration gets its own catalog, L3 plus questions only |
| 2026-10-04 | Track B Payroll complete; Global Transfers (Payroll and Core HR) out of scope; HCM-04 Core HR flows reviewed and approved |
| 2026-10-05 | Public Sector Compliance and Regulation (PSCR) applies to the business |
| 2026-10-06 | Identity and Security Controls, HCM Approvals, and HCM Data Loader with the spreadsheet loaders added to scope |
| 2026-10-07 | HCM scope aligned to the Oracle SKU list: TLB, WFS, LRN and HDK out of scope |
| 2026-10-07 | POSSE Enterprise Platform added as a planned application |
| 2026-10-07 | Catalog viewer renamed Retrieval EXpert (REX) |

## 8. Risks and open items for leadership

- **Nothing has been issued to the business yet.** Questionnaires for HRS and PRL are ready for issue pending go-ahead; FIN, INV, PRJ and PRC need Ontario municipal localisation first.
- **Most questionnaires are first drafts.** The questions for the 67 skeleton catalogs were written from Oracle's chapter titles and link at chapter level. A BA must refine the wording and narrow the links before anything is issued.
- **6 modules still have no business scope decision** (flagged In scope in REX by default): CDP, PZN, PFF (Public Sector); RMC (cross-cutting); CRV and PRI (SCM). The HCM modules were decided on 2026-10-07 from the SKU list, with assumptions to confirm. A scope workshop should settle these alongside the 22 `review`-flagged modules.
- **37 of 38 shared facts are Draft.** Owners must confirm; they drive many questions.
- **Unverified items:** every test-script navigation row, Redwood page behaviour (HCM-14, needs a pod), retro pay payout, payroll 26C What's New not located.
- **Source gaps:** Payroll T4/T4A filing, OMERS, CRA remittance, ROE deadline; customer master configuration source; Predictive Cash Forecasting guides.
- **Dependencies on City inputs:** identity provider and single sign-on approach (ISC), Octave owner meeting, Financial Analyst meeting, Basware documents, PeopleSoft and legacy payroll extracts, OIC licensing and ownership, UKG product, source document and owner, a decision on AI assistants in HCM 26C (HCM-15) and on rehire and contingent worker Journeys handoffs (HCM-16).
- **Tooling:** the automated tests pass (43 of 43, 2026-10-06), but the script exits with an error because it cannot delete its temporary copy on Windows (a clean-up fault, not a test failure). The test run now takes over 10 minutes with 87 catalogs. The recalculation gate needs Excel or LibreOffice.

## 9. Change log

| Date | Change |
|---|---|
| 2026-10-17 | UKG scope proposal written and option A decided: UKG owns time, scheduling and absence; ABS, TLB and WFS out of Oracle scope. Three drafted questions (WFS-OVE-Q1, TLB-TIR-Q5, HDL-LES-Q2) reworded. No catalog or scope flag changed |
| 2026-10-08 | AI backlog item 12: a Questions and answers page grouped by application, pillar and module. Shared questions keep every answer, date/time stamped on receipt, and can take a new answer. Linking an answer to a user is deferred until login exists |
| 2026-10-07 | Catalog viewer renamed REX and extended: In scope checkboxes at module, area, process and step level with an In scope only filter and admin-only editing; HCM scope set from the SKU list (TLB, WFS, LRN, HDK out); POSSE added as a planned application; Uploads page with custom process versions; About page; resizable panel and REX logo. New AI backlog ([AI_BACKLOG.md](AI_BACKLOG.md), section 6.1) including cross-application SoD analysis. Features 15 and 16 added to section 2; 14 undecided scope modules reduced to 6 |
| 2026-10-06 | 26 skeleton catalogs added (87 in total), each with a drafted questionnaire and full coverage (185 questions). 23 cover Oracle guides that had no catalog; ISC, HAP and HDL were added to scope by the business. New Cross-cutting pillar (ISC, RMC). Section 4.1 rewritten by pillar with coverage figures; section 4.2 now lists the imported questionnaires with their linked catalogs. The catalog viewer now has an application level above pillars (Oracle Fusion Cloud), with placeholders for Octave EAM, UKG and Dynamics 365; Dynamics 365 added to section 5. Corrections: Procurement Contracts was already part of PRO; GHR, PYC and PCS coverage is complete (82/82, 62/62, 22/22), not zero as previously shown |
| 2026-10-05 | Consolidated backlog created in [sprints/ERP_SCM_HCM_Detailed_Backlog.md](sprints/ERP_SCM_HCM_Detailed_Backlog.md); old backlog files moved to the archive; leadership overview updated to reflect validated ERP and HCM scope, with explicit Partial status for in-flight workstreams |
| 2026-10-05 | GLG catalog skeleton created at the validated 26D source baseline; backlog and leadership status corrected to reflect actual validation data for I2P, CFG, GHR, PYC and PCS |
| 2026-10-04 | Sections 4.1 and 4.3 merged into one scope and status table (4.1); cross-cutting work renumbered 4.3 |
| 2026-10-04 | File created. Covers C2C, I2P, CFG, GHR, PYC and PCS, backlog modules, Octave EAM and UKG as future applications, and the AI Agent design |
