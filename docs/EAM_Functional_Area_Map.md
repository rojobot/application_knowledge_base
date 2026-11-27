# Octave Attune EAM: Functional Area Map (EAM-05)

Built 2026-10-13 from the Attune EAM Help 12.4 table of contents (https://docs.hexagonppm.com/r/en-US/Octave-Attune-EAM-Help/12.4/1526683). Row-level detail, with the table-of-contents path for each task, is in [EAM_Source_Map.csv](./EAM_Source_Map.csv).

**Unit of mapping.** One row per task, meaning each topic directly under a Help chapter: 169 tasks covering 926 topics in Asset Management, Materials Management, Purchasing management, Work management and Interface configuration (Interface configuration sits under the system administrator tasks). The other 10 retrieved topics are the chapter-level topics themselves.

**How areas and types were assigned.** Functional areas are grouped by rules on the task title, with explicit corrections for tasks the rules misplaced. The type comes from the title wording only: "Understanding" is a concept, "Viewing" an inquiry, "Printing" or "Generating" a report or chart, "Defining", "Setting up" and "Configuring" setup or reference data, and anything else a process. This is a first classification; the topic text has not been read in full, so it is a proposal for review, not a finding about the vendor.

## Areas

| Functional area | Tasks | Topics | Words |
|---|---:|---:|---:|
| Asset: depreciation and financial | 2 | 13 | 3,958 |
| Asset: energy and environment | 4 | 10 | 2,823 |
| Asset: equipment definition and hierarchy | 28 | 110 | 27,687 |
| Asset: linear, facilities, fleet and spaces | 12 | 37 | 7,315 |
| Asset: nonconformities and safety | 11 | 47 | 9,658 |
| Asset: reliability, RCM and rankings | 12 | 43 | 9,240 |
| Asset: warranties | 4 | 18 | 3,916 |
| Interface: configuration migration | 6 | 22 | 2,684 |
| Interface: screens and personalization | 7 | 37 | 6,260 |
| Interface: web service prompts and workflows | 4 | 18 | 5,152 |
| Materials: issue, receive, return | 13 | 46 | 24,359 |
| Materials: stores, parts and catalog | 13 | 95 | 24,018 |
| Purchasing: RFQs | 1 | 17 | 2,656 |
| Purchasing: invoices and vouchers | 1 | 10 | 3,016 |
| Purchasing: purchase orders and blanket orders | 6 | 30 | 9,094 |
| Purchasing: requisitions | 4 | 20 | 8,177 |
| Purchasing: setup | 3 | 24 | 4,010 |
| Work: contracts and customer invoicing | 1 | 28 | 8,003 |
| Work: preventive maintenance and planning | 5 | 30 | 10,004 |
| Work: requests and approvals | 6 | 35 | 7,996 |
| Work: scheduling and dispatch | 6 | 51 | 10,519 |
| Work: setup | 1 | 59 | 14,600 |
| Work: work orders | 19 | 126 | 41,055 |

Types across the 169 tasks: process (transaction or maintenance of records) 94, setup or reference data 41, inquiry 19, report or chart 8, concept (explanatory) 7.

## Observations

- Purchasing is split across two Help chapters. Requisitions, purchase orders created from requisitions, and supplier information are documented under **Materials Management**, while purchase orders, blanket orders, quotations and invoice vouchers are under **Purchasing management**. The map groups them by function, not by chapter.
- The Materials chapter mixes stores and parts maintenance with the movement transactions (receive, issue, return, transfer, pick, physical inventory). The map separates them, since the movement transactions are the ones that touch Oracle Inventory.
- Work management is the largest area (about 329 topics). "Defining initial work information" alone has 59 topics. Its contents have not been read yet; from its title it is the setup for work, so it is probably a dependency for most work flows.
- Interface configuration is user interface and tooling (screens, grids, workflows, configuration migration), not integration.
- A full-text search of the 926 retrieved topics for "general ledger", "journal entry", "Oracle" and "Databridge" found four hits and no ledger feed or Oracle Fusion interface. Two refer to the Oracle database ("available for Oracle installations only"), one to Oracle Forms, and one is a department field, "Account Segment Value", that holds the general ledger account segment for the department (under "Setting up departments"). The ledger feed is documented in the Databridge guide (see [EAM_Source_Notes.md](./EAM_Source_Notes.md)). The department account segment is a link to the Oracle chart of accounts worth raising in EAM-06.

## Not mapped yet

- Help chapters not retrieved: Basics, Inspection, Calibration, Project and Fleet management, Microsoft Project interface, Asset management services, Budgets, Contracts, Call Center, system administrator tasks other than Interface configuration, Reports, GIS, Glossary and Context-sensitive Help. They are known from the table of contents only.
- Feature Briefs (45 titles) and the Databridge and web service guides: grouped in the source notes but not yet tied to these areas.
- The tenant Web Services reference (384 entities): not yet tied to areas. The entity categories (Work, Materials, Equipment, Purchasing, Operations, Administration) line up with the areas above.

## Unresolved classification questions

1. Are customer contracts and customer invoicing (Work management) in scope? They are billing functions, which Oracle Receivables would normally own.
2. Is "Associating ERP resources to equipment" an integration function or a downtime-impact note? The topic says it records which ERP resources are affected when equipment is down; it needs reading.
3. Should the energy, environment (greenhouse gas, CO2e) and Energy Star topics be treated as asset functions or as sustainability reporting that sits outside this scope?
4. Healthcare and hospitality work orders, production requests and capital planning requests are industry editions. Are any in use? The questionnaire does not say.
5. iProcure items, part catalog requests and warranty claims for parts cross Materials and Purchasing. Which area owns them?
