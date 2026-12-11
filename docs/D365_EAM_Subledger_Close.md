# Dynamics 365 Commerce, Octave EAM and POSSE as subledgers of the Oracle General Ledger (proposal)

Prepared 2026-10-19. **Proposal only.** Nothing here is built or decided beyond A7 below. The flows are catalog entries in `data/collected/catalog/xap-fin.yaml` (module `XAP-FIN`, pillar `FCL`). They are design proposals, not documented behaviour of any one product, except where a step cites a Microsoft Learn article or an Octave book.

## 1. Direction this rests on

- **A7 (2026-10-19, from the owner):** Dynamics 365 operates like a subledger. It reconciles, closes and posts to the Oracle General Ledger the way the other subledgers do. The Month End Close process is amended to include Dynamics 365 and Octave EAM. POSSE will also integrate with the Oracle General Ledger, so it is treated the same way. This settles the Commerce-to-Oracle financial boundary asked for in D365-03: Oracle stays the financial system of record, and Commerce, EAM and POSSE each feed it as a subledger.
- **Not in this entry (2026-10-19, from the owner):** UKG will integrate with Oracle HCM. That is time, absence and scheduling data going to HR and payroll (A5), not a subledger feed to the General Ledger, so it is a separate cross-application entry, `XAP-UKG` (XAP-02), described in [XAP_UKG_and_Service_Requests.md](./XAP_UKG_and_Service_Requests.md). Payroll costing already reaches the General Ledger from Oracle.
- **Also not in this entry (2026-10-19, from the owner):** Dynamics 365 sends cases to the Octave EAM Service Request interface. That is a service flow between Customer Service and EAM work management, not a financial feed, and no book in the repo documents the interface, so it is also a separate entry, `XAP-SVC` (XAP-06), in the same document.
- **A6 (2026-10-17), following the direction in A2 (2026-10-15):** Oracle performs procurement and payables; Octave EAM keeps work orders. Supplier invoices therefore reach the ledger through Oracle Payables, not through Octave.

## 2. Boundary

| Step in the life of a period | Dynamics 365 Commerce | Octave EAM | POSSE | Oracle |
|---|---|---|---|---|
| Transactions arise | Store and online sales, returns, tenders | Booked labor, parts issued and returned, work order costs | Permit, licence and penalty fees, payments, refunds, deposits | Payables, Receivables, Cash, Assets, Projects |
| Subledger records them | Statements posted in Commerce headquarters (sales orders, invoices, payment journals) | Account detail codes and GL values on each transaction | Fee and payment records; no guide is published | Subledger Accounting |
| Reconcile and close the subledger | `XAP-FIN-COM-02` (proposal) | `XAP-FIN-EAM-02` (proposal) | `XAP-FIN-POS-01` (proposal) | AP, AR, cash and other period closes (existing catalog rows) |
| Reach the General Ledger | `XAP-FIN-INT-01` (proposal) | `XAP-FIN-EAM-01` produces the journals, then `XAP-FIN-INT-01` | `XAP-FIN-INT-01` | Transfer and post (existing) |
| Month end | `XAP-FIN-MEC-01` brings all of it together, ending in General Ledger close | | | `GLG-CLS-02`, `-04`, `-08` |

## 3. What the products document

**Dynamics 365 Commerce** (Microsoft Learn, cached in `data/collected/source/d365_web/articles/d365-com/`, catalog rows `D365-COM-MFD-01` to `-16`):
- Statement posting accounts for the Store Commerce transactions. The distribution schedule pulls the POS transactions into Commerce headquarters; a statement is created and calculated per store, using the tender declarations as the counted amount; it is posted only if the difference is under the store's maximum posting difference.
- Posting creates sales orders and invoices (cash-and-carry sales aggregate on one order for the store's default customer; each named customer gets its own), creates payment journals, and updates store inventory.
- Online sales and payments are a two-stage process: pull the data (P-job), then synchronize orders to create sales orders and payments.
- Financial reconciliation can be done in POS from version 10.0.11 (store managers adjust and finalize shift totals) and needs trickle-feed order creation.
- These steps run in Commerce headquarters, which sits on the Finance and Operations platform. Which D365 finance licence the company holds is unconfirmed (D365-02).

**Octave EAM** (Databridge System Administrator 12.3.1, `data/collected/source/hexagon_web/attune_eam_reference/`, catalog rows `ATN-EAM-DBA-15` to `-18`, `SYC-20`, `SYC-33`):
- GL process definitions and references build journal entries from EAM transactions, with the expense account from account detail and the offset account from the reference, and a journal entry category, source and ledger.
- The Journal Entry Post batch transaction passes them to the ERP, and a schedule on the Integration Server runs the process. References start at status New and the journal import updates the status if an error occurs.
- The book's examples name Oracle General Ledger tables (the interface table). Whether the same feed works against Oracle Fusion Cloud General Ledger is not stated (assumption A1 applies).

**POSSE** (`docs/POSSE_Scope_Proposal.md`, catalog `POS-PLS`): the Computronix announcement lists a financial-system integration and the public portal takes fee payments, but no interface procedure, fee setup or period close is published (`POS-PLS-FIN-01`). The scope proposal's working rule was that the receivable, the cash and the General Ledger posting live in Oracle. A7 adds that POSSE feeds the General Ledger; whether POSSE also holds the receivable, or Oracle Receivables does (the `PFF-INR` pattern), is open. Everything in `XAP-FIN-POS-01` is therefore a proposal.

**Oracle** (catalog rows named in the flows):
- Oracle Fusion Accounting Hub takes transactions from non-Oracle systems, creates accounting and posts to the General Ledger (`AHB-IAH-04`, `AHB-SUA-02` Upload Transaction Data, `AHB-SUA-04`, `AHB-SUA-07`). Whether the company licenses it is unconfirmed.
- The close of the other subledgers and of the ledger is in `I2P-BAL-07`, `-11`, `-12`, `C2C-ARB-04`, `-06`, `-08`, `C2C-CSH-31`, `GLG-CLS-02`, `-04`, `-08`, `GLG-INT-04`, `-06` and `FAR-SAR-07`. `GLG-CLS-04` states that all subledgers must be closed before the ledger period is closed.

## 4. How the feeds could reach Oracle (not decided)

| Option | How | Catalog support | Open |
|---|---|---|---|
| 1. Oracle Accounting Hub | Upload the subledger entries as accounting transactions, create accounting, transfer and post | `AHB-SUA-02`, `AHB-SUA-04`, `AHB-IAH-04`, `SLA-ACC-03` | Licence; whether the Octave journal feed can target it |
| 2. General Ledger journal import | Load the journals through the General Ledger import interface and post | Only spreadsheet entry (`GLG-JNL-09`) is cataloged; the import interface is not | Subledger control, drill-down and audit are weaker than option 1 |

`XAP-FIN-INT-01` is drawn on option 1 because it is the documented Oracle route for a non-Oracle subledger, and says so in its notes.

## 5. Month End Close, amended

The existing close rows (`GLG-CLS-08`, `GLG-CLS-04`) are Oracle Navigator click-path guides that add nothing beyond the guide, so they are not edited. `XAP-FIN-MEC-01` is the amended close: each Oracle subledger closes as today, Commerce, EAM and POSSE reconcile and close, their entries are brought into the General Ledger, the Subledger Period Close Exceptions Report is run with their sources in scope, the ledger is reconciled to every subledger, and then the period closes. `GLG-CLS-08` and `GLG-CLS-04` carry a note pointing to it.

## 6. Open questions

1. Where do Commerce statements post (which D365 Finance company and ledger), and is a D365 finance licence held? (D365-02)
2. Which reports or queries support the subledger reconciliation, and what closes a period, in Commerce, Octave and POSSE? Neither is described in the Commerce articles or the Octave books read, and POSSE publishes no guide.
3. Which chart-of-accounts segments do Commerce, EAM and POSSE transactions map to, and who owns the mapping?
4. Does the Octave journal feed work against Oracle Fusion Cloud General Ledger, or does it need an integration layer that writes the Accounting Hub file? (A1)
5. To avoid counting a purchase twice, which EAM transaction types are exported? Supplier invoices already reach the ledger through Oracle Payables (A6), so the EAM feed should carry only what Oracle does not already post (for example labor and storeroom activity), or post to clearing accounts.
6. What is the cut-off rule when a store day crosses midnight (Commerce can post by business day) and when a statement posts after the Oracle period is closed?
7. How are corrections handled after a Commerce or EAM period is transferred: reversal in the same source, or an adjustment in the next period?
8. Who in finance owns the Commerce, EAM and POSSE subledger close, and what is the close calendar?
9. For POSSE: are fees held as receivables in POSSE, or invoiced in Oracle Receivables with POSSE feeding only payments and deposits? This decides what the General Ledger feed contains and whether the Oracle Receivables close also covers POSSE fees.

## 7. What this does not do

It does not change any Oracle, Dynamics 365 or Octave catalog row except a pointer note on `GLG-CLS-08` and `GLG-CLS-04`. It does not configure or build an interface. It does not add a questionnaire. Nothing is reviewed.
