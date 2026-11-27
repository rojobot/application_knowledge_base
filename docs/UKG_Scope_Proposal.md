# UKG: Scope Proposal

Prepared 2026-10-17. This is a read-only proposal. **Nothing has been built**: no catalog, questionnaire, configuration, scope flag or generated output was changed for UKG. Approving the decisions in section 7 is the gate before any cataloging or rescoping starts.

**Decision, recorded here (2026-10-17).** Option A: UKG owns time, scheduling and absence, so ABS goes out of Oracle scope along with TLB and WFS. Oracle keeps Core HR, payroll and costing as the receiving side. Correction, same day: the viewer's `process_flags.yaml` holds no In-scope flag for any ABS, TLB or WFS process (only one test toggle on ABS-EAM-01, set and unset on 2026-10-16), so all three already show out of scope in the viewer; the "In scope" shown for ABS in section 2 reflects the leadership overview, not the viewer. Catalog `relevance` values are unchanged. The three drafted UKG questions were reworded to match the decision. Also decided 2026-10-17: the source for a `UKG-WFM` catalog is the licensed UKG administrator or implementation guide for the company's product and release (section 4, first source). The owner who supplies it and answers the section 6 questions is the company's UKG system administrator. That person is not yet named, so the guide is not yet filed and cataloging has not started. Assumption (2026-10-17, same pattern as A1 for Attune EAM): the company runs the latest generally available UKG release. This is unconfirmed and no version number is recorded; the release, and the product edition (Pro WFM, Ready or another), must be confirmed by the administrator before a catalog cites a guide. The sections below were written before these decisions and still list B as the working assumption.

**Why UKG comes first.** The backlog (section 5, Priority 2) says UKG decides whether Oracle Absence Management (ABS), Time and Labor (TLB) and Workforce Scheduling (WFS) stay in Oracle scope. Together they are the largest block of HCM work whose scope depends on another application.

## 1. What this repository knows about UKG

Almost nothing is established. Everything below is the full record, found by searching the repository.

| Fact | Source | Strength |
|---|---|---|
| UKG is a planned application, id `UKG`, `status: planned`, no pillars, no catalogs | `local/viewer/pillars.yaml` | Registered placeholder |
| Expected touchpoints: time and labor, scheduling, absence, costing to the general ledger | `pillars.yaml` note | Expectation, not evidence |
| Added as a future application alongside Octave EAM and Dynamics 365 | Backlog decision 2026-10-06 | Business direction |
| TLB and WFS set out of scope on 2026-10-07 because they are not in the Oracle SKU list | `reports/IT_Leadership_Overview.md` lines 86, 87, 96 | Business input, from `Oracle_SKUs_Details.docx` |
| ABS stays in scope; "UKG overlap remains an open decision" | Same | Open |
| Draft questions already name UKG: WFS-OVE-Q1, TLB-TIR-Q5, HDL-LES-Q2 | `data/collected/questionnaires/` | Drafted, unasked |

**What is not known:** which UKG product and edition the company runs (UKG Pro WFM, UKG Ready, UKG Pro, or a Kronos-era product), which modules are licensed, whether it is live or planned, who owns it, and where it sits relative to the Oracle HCM and Payroll go-live. The Oracle SKU list tells us what Oracle does not cover. It does not tell us what UKG does. No UKG document is on disk. I did not search outside the repository or assume anything about the company's UKG deployment.

## 2. The decision this proposal is built to support

For each of three Oracle modules, either Oracle is the operational system or UKG is.

| Module | Guide | L3 | Of which process | L4 steps | Scope flag today | Questions |
|---|---|---|---|---|---|---|
| ABS Absence Management | Implementing Absence Management | 159 | 132 | 1,053 | In scope | Drafted |
| TLB Time and Labor | Implementing Time and Labor | 317 | 272 | 1,975 | **Out** (SKU list) | Drafted |
| WFS Workforce Scheduling | Implementing and Administering Workforce Scheduling | 20 | 16 | 141 | **Out** (SKU list) | Drafted |

Counts are from the catalogs in `data/collected/catalog/` on 2026-10-17. TLB and WFS are cataloged and have flows even though they are flagged out, per the project assumption that a catalog models what the guide gives and scope does not decide what is written down.

Two inconsistencies in the current state need a ruling, whatever else is decided:

1. **ABS in, TLB out.** In Oracle the two are tightly coupled. TLB has dedicated integration areas with Absence (TLB-TLI, 6 L3), Global Payroll (TLB-TIL, 4) and Project Costing (TLB-TLA, 6), and approved time feeds payroll (PYC) and costing (PCS). If UKG owns time, then absence recorded in Oracle and time recorded in UKG meet at payroll, and that handoff is undesigned.
2. **WFS status differs by document.** `Module_Scope_by_Pillar.md` lists WFS as "Not assessed" and "may overlap with UKG". The leadership overview lists it as out of scope. The viewer flag follows the leadership overview.

## 3. Options

| Option | UKG owns | Oracle owns | Effect on catalogs | Main risk |
|---|---|---|---|---|
| **A. UKG owns time, scheduling and absence** | Time, scheduling, absence | Core HR, payroll, costing | ABS also goes out of scope. TLB, WFS stay out. Oracle keeps only the receiving side | Absence accruals and leave balances must then feed Oracle Payroll from outside; ABS is the largest of the three modules and the one with the most work already done |
| **B. UKG owns time and scheduling; Oracle owns absence** (matches today's flags) | Time, scheduling | Absence, Core HR, payroll, costing | No change to flags. UKG supplies time to Oracle; ABS must accept time-derived absence from UKG | Time and absence overlap in practice (absence on the time card, accrual from hours worked). The split line has to be drawn by transaction type |
| **C. Oracle owns all three; UKG is not used for these** | Nothing in these areas | Time, scheduling, absence | TLB and WFS come back into scope: about 337 L3 and 2,116 L4 steps to review, question and issue | Contradicts the SKU list unless the SKUs are changed |

**Recommendation: B as the working assumption, held until the questions in section 6 are answered.** It is the only option that matches the flags already set (TLB, WFS out, ABS in), so it changes nothing today and costs nothing if wrong. It is a working assumption, not a finding: nothing in the repository says the company uses UKG for time or scheduling. Option A becomes the better fit if the business answers that UKG already manages leave. Option C only if UKG is not in fact in use for these functions.

## 4. What I propose to catalog, after a source exists

Same rule as POSSE and Octave: a catalog is not built from marketing pages. The first step is a citable source, one of:

- the licensed UKG administrator or implementation guide for the company's product and release, or
- the company's own time, scheduling and leave process list, with an owner and a date.

UKG's public help is largely behind customer login. Without a source, the structure below is a proposed boundary, not a counted catalog.

| Item | Proposal | Alternatives |
|---|---|---|
| Application | `UKG` (registered, `status: planned`) | none |
| Pillar | `WFM`, Workforce Management, under `UKG` | none proposed |
| Catalog id | `UKG-WFM`, one catalog per licensed product | `UKG-TLM`, or a split by capability |
| Questionnaire prefix | `UKW` | `UKG` |

The `UKG-` prefix follows DGM-09 (a catalog that is not an existing Oracle guide takes an application prefix, as `ATN-EAM` does). I checked `pillars.yaml` and found none of these ids in use; I did not check `discovery.yaml` for them. Proposed L2 areas are deliberately not listed: with no source, they would be invented. The first wave inventories the source and proposes them from its contents.

### Skeleton catalog, 2026-10-17

At the user's request a skeleton `UKG-WFM` was built from these public sources: [catalog/ukg-wfm.yaml](../data/collected/catalog/ukg-wfm.yaml), 8 areas, 69 L3, no L4 steps, registered under UKG / `WFM` in `discovery.yaml` and `pillars.yaml`. Only 15 L3 (Attendance and the timekeeping reference topics) come from UKG's own help; about 50 are generic job-aid titles from another employer's knowledge base (Core-CT) and need confirming against the company's tenant. Everything is typed from titles. This is a stop-gap: the licensed administrator guide (source option 1) is still the intended source, and the catalog should be rebuilt against it. No questionnaire exists for it. With the catalog registered, `UKG` is no longer `status: planned` in `pillars.yaml`; the "planned" entries in sections 1 and 4 describe the state when this proposal was written.

### Web check, 2026-10-17 (unverified, from search snippets only)

- UKG documents Pro Workforce Management (Pro WFM) on a public help site with release notes at [ReleaseNotesLanding](https://sso-hlp01.mykronos.com/help/en_US/Content/ReleaseNotesLanding.htm). The pages the search returned reference Release 9 and showed no 2026 release, so they may be outdated. No current release number was found, and none is recorded here.
- UKG Pro (HCM) runs scheduled feature releases; one was announced for 6 August 2026 ([PlanSource notice](https://hcmclient.plansource.com/augustfeaturerelease/)). That is a different product line from Pro WFM, and it is not evidence of what the company runs.
- Some public help topics exist for the timecard, attendance and scheduling ([timekeeping reference](https://dcus11-hlp01.gss.mykronos.com/help/HCM/oxy_ex-2/_shared/common_topics/timekeeping_reference.html), [attendance page](https://hlp02.gss.mykronos.com/help/HCM/time/Attendance/map_attendance_page_10547/attendance_page_10547.html)). They are end-user topics. No complete administrator or implementation guide was found publicly; that material appears to sit behind customer login.
- Implication: source option 1 depends on the administrator exporting the guide for the company's tenant. The public help is not a substitute, and I did not read the pages in full.

## 5. The integration boundary that matters regardless of option

Under A or B, the work with the highest value is not cataloging UKG. It is describing what crosses between UKG and Oracle. These Oracle-side areas already exist and are the receiving end:

| Handoff | Oracle-side area | L3 |
|---|---|---|
| Approved time to payroll | PYC Payroll Processing, PYC-PPE Personal and Payroll Entries, TLB-TIL | 11, 4, 4 |
| Time and absence to the general ledger | PCS Costing (cost allocation, distribution, accounting) | 33 across PCS |
| Worker, assignment and organisation data to UKG | GHR Employment, Jobs, Organizations; HDL for loads | 12, 11, 10 |
| Absence balances, if Oracle owns absence (option B) | ABS accrual plans, ABS-IWL integrated workbooks, ABS-HEA extracts | 16, 6, 3 |
| Project time, if used | TLB-TLA | 6 |

DGM-06 (cross-application processes, not started) is where this is modelled. Feature 10 (integration and planned-application mapping) is the REX feature it would exercise. Nothing here is built.

## 6. Questions for the business

These produce the answer to section 7. The first three are not new; the drafted questions WFS-OVE-Q1, TLB-TIR-Q5 and HDL-LES-Q2 already ask parts of them, and none has been issued.

1. Which UKG product and edition does the company run, and which modules are licensed (timekeeping, scheduling, leave or absence, accruals, payroll)?
2. Is UKG live today for any of these, or planned? If planned, what is the go-live relative to Oracle HCM and Payroll?
3. For each of time entry, shift scheduling, and leave or accrual, which system is the record: Oracle, UKG, or neither yet?
4. How does approved time reach payroll today, and who owns that interface? Is Oracle Integration Cloud the intended channel (as assumed for Octave EAM)?
5. Are there collective-agreement rules (overtime, premiums, banked time, shift differentials) that the system of record for time must enforce? Does the company's agreement set the line between UKG and Oracle?
6. Who is the UKG owner, so section 4's source can be named?

## 7. Decisions requested

1. **Ownership option.** A, B or C in section 3. Recommendation: B as a working assumption until questions 1 to 3 are answered.
2. **ABS flag.** Keep ABS in scope (A is not chosen) or move it out (A is chosen). No flag was changed for this proposal.
3. **Source.** Name the UKG document that may be cataloged and where it will be filed, or confirm no UKG catalog is wanted and UKG stays an integration counterparty only.
4. **Application and pillar keys.** Approve `UKG` / `WFM` / `UKG-WFM` / `UKW`, or choose the alternatives.
5. **Issue the three drafted UKG questions** (WFS-OVE-Q1, TLB-TIR-Q5, HDL-LES-Q2) plus section 6, to a named owner.

## 8. What approval does not authorise

It does not authorise a catalog, a questionnaire, or edits to `discovery.yaml` or `pillars.yaml`. It does not change any `relevance` or In-scope flag on ABS, TLB or WFS, or any Oracle process id. It does not authorise installing or configuring UKG. Those wait for an approved wave and a citable source.

## 9. Proposed waves, after decisions 1 to 3

- Wave 0. Ask the questions in section 6. File the source, record the product and release, inventory its contents. Stop.
- Wave 1. Describe the UKG-to-Oracle handoffs (time to payroll, costing to the ledger, worker data to UKG) as cross-application flows against PYC, PCS and GHR. This is useful under A and B even with no UKG catalog.
- Wave 2. Catalog the UKG capabilities the business confirms it uses, as `UKG-WFM`.
- Wave 3. If option A or C is chosen, reflag ABS, TLB and WFS and review the affected questionnaires.

## 10. Gaps and confidence

| Area | Confidence | Why |
|---|---|---|
| UKG is expected to touch time, scheduling, absence and costing | Medium | Stated in `pillars.yaml` and the leadership overview; no UKG evidence on disk |
| Current scope flags (ABS in; TLB, WFS out) | High | Recorded 2026-10-07 from the SKU list |
| Catalog counts for ABS, TLB, WFS | High | Counted from the catalog files today |
| Whether UKG is live, and which product | None | Not recorded anywhere |
| Which option is right | Low | Depends on questions 1 to 3 |
| Recommendation B | Low to medium | Chosen because it preserves current flags, not because the facts favour it |

## Update 2026-10-19

The owner stated that UKG is the source of truth for time, scheduling and absence, and that if Oracle Absence Management is needed for the integration, that is acceptable. This amends the effect of option A above: ABS no longer has to go out of Oracle scope, and may stay as the receiving side for absence loaded from UKG. The decision text above is unchanged; the amendment is recorded as A5 in `docs/BACKLOG.md` and the flows are `XAP-UKG` in [XAP_UKG_and_Service_Requests.md](./XAP_UKG_and_Service_Requests.md). No ABS flag or catalog row was changed.

## Update 2026-11-12

The legacy PeopleSoft HCM 9.2 time (`PS-TL`) and absence (`PS-ABS`) processes are mapped to UKG, not to Oracle Time and Labor or Oracle Absence Management (owner, 2026-11-12, per A5). UKG (`UKG-WFM`) is the source of truth for time off, approvals and accruals, and Oracle receives approved time and absence through `XAP-UKG`. The `UKG-WFM` time-off, timekeeping and scheduling processes are still titles only, with no steps, so those PeopleSoft steps map to them only in their notes. Details: [XAP_UKG_and_Service_Requests.md](./XAP_UKG_and_Service_Requests.md), update 2026-11-12. No UKG catalog row or scope flag was changed.
