# Octave Attune EAM: Crosswalk to Existing Discovery (EAM-06)

Built 2026-10-13. Row-level detail is in [EAM_Crosswalk.csv](./EAM_Crosswalk.csv): 24 rows, one per functional area from [EAM_Functional_Area_Map.md](./EAM_Functional_Area_Map.md), plus three integration rows from the Databridge guide. Each row keeps three things apart: what the vendor documents, what the business has recorded, and my relevance judgment. The judgment column is a proposal, not a finding.

Compared against: catalogs MNT (Maintenance), IVM (Inventory), PRO (Procurement), AST (Assets), I2P (Payables), C2C, PJB, PJC, PMD, GLG, CFG; the EAM questionnaire; and the recorded decisions in `Module_Scope_by_Pillar.md`, `pillars.yaml` and the catalog relevance notes. No existing content was changed.

## Recorded decisions the crosswalk rests on

- Octave keeps work orders; Oracle serves maintenance stores, asset links and depreciation (2026-10-03). Inventory moves from Octave to Oracle (Tier 1). MNT is marked reduced scope, and AST-RET-14 and AST-RET-15 carry a note to decide together with MNT.
- Interfaces between Octave and Oracle are assumed to run on Oracle Integration Cloud (2026-10-04). That is an assumption, not a confirmed fact.
- Open in the archived backlog: whether requisitions, purchase orders and blanket orders move to Oracle Procurement; where asset records of reference live; how work-order costs reach the ledger.

## Summary

| Overlap | Rows | Areas |
|---|---:|---|
| Oracle equivalent exists and the function moves or is shared | 8 | equipment definition, depreciation (duplicate), warranties, stores and parts, issue/receive/transfer, requisitions, purchase orders, supplier setup |
| Oracle equivalent exists but not adopted (work stays in Octave) | 5 | work orders, PM, scheduling, work setup, requests |
| No Oracle equivalent in the catalogs | 5 | linear/fleet/spaces, reliability, safety and permits, energy, interface configuration |
| Possible overlap needing a business answer | 3 | RFQs, invoice vouchers, customer contracts and invoicing |
| Interface candidates | 3 | ledger feed, department account segment, web services |

15 of the 24 rows need a business decision (listed below).

## Findings

1. **Depreciation is duplicated.** Attune calculates depreciation with four methods; Oracle Assets (AST-TRX-08, AST-BOK, AST-DEP) is the stated register. The questionnaire has no question on whether Octave depreciation is used.
2. **Invoice vouchers may duplicate Payables.** Attune records supplier invoices against purchase orders and receipts and can allocate their costs to work orders. Oracle Payables (I2P-INV) would normally own that. No decision is recorded.
3. **The ledger link is a journal batch.** The Databridge guide documents a Journal Entry Post feed to an external ERP. While work orders stay in Octave, this feed (or an equivalent built on OIC) would carry the costs that Oracle Maintenance would otherwise transfer natively to costing (MNT-EXE-26).
4. **Department coding ties the systems together.** Octave's department record stores a general ledger account segment. The business already loads department and project IDs from NetSuite and Questica; they will have to follow the Oracle chart of accounts.
5. **Warranties, RFQs, meters, inspections and calibration, customer contracts and kits are not asked about in the questionnaire.** Keyword search of the question text found none of them (warranty, depreciation, quotation/RFQ, meter, inspection, calibration, customer contract, billing, kit, credit card). Whether any is needed depends on the decisions below.
6. **Five areas have no counterpart in the Oracle catalogs** (linear equipment, fleet and spaces, reliability, safety and permits, energy). They stay in Octave under the current decision and need no Oracle mapping.

## Decisions needed from the business

1. Which system holds the asset record of reference for maintainable assets, and what key links it to the Oracle financial asset.
2. Is Octave depreciation switched off or unused?
3. Who owns the item (parts) master?
4. Do requisitions, purchase orders and blanket orders move to Oracle Procurement?
5. Is Octave invoice voucher entry used, and for what (matching, cost allocation, payment)?
6. Is the Databridge general ledger feed in use today? How do work-order costs reach the ledger?
7. Direction and frequency of the issue, receipt and vendor feeds; which system is the supplier master.
8. Are warranties, RFQs, customer contracts and invoicing, and the energy and environment functions used?
9. Do Octave department codes and account segments follow a mapping to the Oracle chart of accounts?
10. Does Octave expose APIs, file drops or both for OIC?

Items 6 and 10 can be partly answered by the company's own Octave administrators (the install parameters and Databridge partner configuration show whether the feed is set up).

## Questionnaire implications (for EAM-13, not actioned)

- The questionnaire has not been shown to the business, so its IDs are not frozen. Adding questions would not break any issued ID.
- Candidate additions follow the decisions above: depreciation, warranties, RFQs, invoice vouchers, customer billing, meters. Nothing has been added.

## Limits

- Oracle matches come from catalog names and structure, not from reading both sides' step flows. Overlap labels are judgments.
- The Help topics were mapped by title; contents were read only where noted in the source notes.
- The Help chapters not retrieved (Inspection, Calibration, Project, Fleet, Budgets, Contracts, Call Center and others) are not in the crosswalk. Several, such as Inspection, Calibration and Contracts, are likely to add rows.
