# UKG and Oracle HCM, and Dynamics 365 cases and Octave EAM service requests (proposal)

Prepared 2026-10-19. **Proposal only.** These are the two cross-application entries that followed the subledger proposal ([D365_EAM_Subledger_Close.md](./D365_EAM_Subledger_Close.md)), written because the owner stated two more integrations. They are catalog entries `XAP-UKG` and `XAP-SVC`; both are unreviewed design proposals. Neither is a feed to the General Ledger.

## 1. Direction these rest on

- **UKG integrates with Oracle HCM (stated 2026-10-19).** Together with decision **A5** (2026-10-17): UKG owns time, scheduling and absence; Oracle keeps Core HR, payroll and costing as the receiving side.
- **UKG is the source of truth, and Oracle Absence Management may be used for the integration (stated 2026-10-19).** This amends A5, which took ABS out of Oracle scope: ABS is now a candidate receiving-side module. UKG still owns the request, the approval and the balance; Oracle holds a copy so that payroll can pay the absence and the books can carry the liability. Nothing is edited by hand in Oracle. Section 5 of [UKG_Scope_Proposal.md](./UKG_Scope_Proposal.md) already named the hand-offs; this entry draws them.
- **Dynamics 365 sends cases to the Octave EAM Service Request interface (stated 2026-10-19).** Octave EAM keeps work orders (A2).

## 2. UKG and Oracle HCM and payroll (`XAP-UKG`, pillar `HRP`)

| Hand-off | Direction | Flow | Oracle rows used |
|---|---|---|---|
| Worker, assignment and organization data | Oracle to UKG | `XAP-UKG-WRK-01` | `GHR-LCY-03`, `-05`, `-09`, `-15`, `GHR-EMP-04`, `-06`; `HDL-RED-02`, `-03` |
| Approved time to payroll | UKG to Oracle | `XAP-UKG-PAY-01` | `PYC-CAL-01` element entries, `PYC-RUN-02`, `PYC-RES-01`, the `PCS` costing rows, `PJC-LAD-06` |
| Approved absence and balances | UKG to Oracle Absence Management and payroll | `XAP-UKG-PAY-02` | `HDL-LAO-04`, `HDL-LPT-05` (absence from a third-party application), `ABS-IWL-02`, `ABS-ABM-02`, `ABS-EAM-01` and `-02`, `ABS-ABE-01` and `ABS-ABA-01` (Canada), `ABS-ABP-05`, `ABS-AAP-12`, `PYC-PPE-04` |
| Control between the two | both | `XAP-UKG-PAY-03` | `PYC-RES-01`, `ABS-HEA-03` (Absences and Payroll Info for Reconciliation) |
| Cancelled or changed absence | UKG to Oracle | `XAP-UKG-PAY-04` | `HDL-LPT-06` (roll back payroll absence records), `ABS-ABR-03`, `ABS-ABP-06`, `ABS-APR-06` |

What is documented: the Oracle side only, from the catalog rows above. UKG publishes no administrator guide, so every UKG step is a proposal; the UKG rows cited (`UKG-WFM-TKP-10`, `-14`, `-18`, `-19`, `-21`, `UKG-WFM-TOR-02`, `-03`, `-05` to `-07`, `UKG-WFM-SCH-05`, `-08`, `UKG-WFM-DVW-04`) are titles only.

Payroll costing already reaches the General Ledger from Oracle, so UKG is not a subledger for pay and needs no entry in the Month End Close beyond the payroll cut-off.

## 3. Dynamics 365 cases and Octave EAM service requests (`XAP-SVC`, pillar `SRQ`)

| Step | System | Source |
|---|---|---|
| Create the case | Dynamics 365 Customer Service | `D365-SVC-CMU-01` (Learn) |
| Send it to the Service Request interface | Integration layer | Stated by the owner; not documented on disk |
| Find or create the caller, create the service request | Octave EAM | `ATN-EAM-WRK-17`; callers and properties set up per `ATN-EAM-WRK-16` |
| Assign personnel, generate the work order, book hours and parts, close | Octave EAM | `ATN-EAM-WRK-17` |
| Return the status and resolve the case | Dynamics 365 | `D365-SVC-CMU-04` (Learn); the returned statuses are a proposal |

Flows: `XAP-SVC-CAS-01` (create), `-02` (work it and return the status), `-03` (cancel or reassign a case that was already sent).

The books on disk (Rest Web Services 12.2, Connector Grid Services 12.1.1, Web Services Toolkit 12.1.1) do not document a Service Request interface; they mention service requests only in passing (a grid for booking hours). The channel, the fields and the statuses that return are therefore all open.

## 4. Open questions

**UKG**
1. Which UKG product, edition and modules does the company run, and when does it go live relative to Oracle HCM and payroll? (UKG scope proposal, section 6)
2. How does UKG import and export (files, an API, scheduled jobs), and who owns that setup?
3. Which Oracle extract carries worker, assignment and organization data to UKG? The predefined HCM Data Loader extracts do not look sufficient.
4. Which UKG pay codes are in use, how do they map to Oracle payroll elements, and who maintains the mapping?
5. With Oracle Time and Labor out of scope, are element entries the path for hours, or are Time and Labor events loaded?
6. Which UKG absence types map to which Oracle absence types and entry types (time based, elapsed, maternity, advanced), and which key identifies a UKG request in Oracle so a later change or cancellation finds the same entry?
7. Who calculates the accrual: does Oracle run its own accrual plan, or only take UKG's balance? If only UKG's balance, how is it loaded (balance adjustments are documented; a bulk load is not in the rows read), and how often?
8. Which UKG report is compared with the Oracle `ABS-HEA-03` extract and `PYC-RES-01`, and what is the payroll cut-off?

**Service requests**
1. What is the Service Request interface (channel, fields, authentication) and who owns it? Does it cover the status back to Dynamics 365? (A1)
2. Does the rep mark a case for maintenance, or is every case of a type sent?
3. How do the case subject and priority map to the Octave service code, system and priority?
4. Do service requests need an approval before a work order is generated? Approval is documented for work requests, not service requests.
5. Which Dynamics 365 apps and release are licensed? (D365-02)

## 5. What this does not do

It does not change any UKG, Oracle, Dynamics 365 or Octave catalog row. It does not configure or build an interface. It does not add a questionnaire. Nothing is reviewed.

## Update 2026-11-12: legacy PeopleSoft time and absence mapped to UKG

The legacy PeopleSoft HCM 9.2 catalogs were added on 2026-11-12, with each process mapped step by step to the process that replaces it. Owner decision 2026-11-12: PeopleSoft time (`PS-TL`) and absence (`PS-ABS`) map to UKG, per decision **A5**, and not to Oracle Time and Labor or Oracle Absence Management.

- **UKG is the source of truth** for schedules, reported time, time off, approvals and accruals (`UKG-WFM`, areas TKP, TOR and SCH).
- **Oracle receives the result** through the `XAP-UKG` flows: approved time as element entries (`XAP-UKG-PAY-01`), approved absence (`XAP-UKG-PAY-02`) and cancellations (`XAP-UKG-PAY-04`), with Oracle payroll (`PYC`) on the payroll side. Worker data to UKG is `XAP-UKG-WRK-01`.
- **Oracle Absence Management is not a replacement process.** Where Oracle receives the absence, that is a step of `XAP-UKG-PAY-02`. An earlier draft of `PS-ABS` that mapped absence to Oracle `ABS` was superseded.
- **Gap.** The `UKG-WFM` processes are titles only and have no steps, so a PeopleSoft step whose only equivalent is a UKG process has an empty `maps_to` and names that process in its notes. The `XAP-UKG` steps are design proposals.

This does not change section 2 or the open questions above.
