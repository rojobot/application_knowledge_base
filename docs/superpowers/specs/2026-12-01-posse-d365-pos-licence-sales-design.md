# Licence sales: POSSE and the Dynamics 365 Commerce POS (XAP-POS)

Date: 2026-12-01. Status: approved by the owner 2026-12-01 (design presented and accepted as proposed). Catalog `XAP-POS`,
pillar `LIC` under the Cross-application application. Builds on the POSSE scope proposal
([POSSE_Scope_Proposal.md](../../POSSE_Scope_Proposal.md)), the Dynamics 365 skeleton
([D365_Scope_Proposal.md](../../D365_Scope_Proposal.md)) and the subledger design
([D365_EAM_Subledger_Close.md](../../D365_EAM_Subledger_Close.md), decision A7).

## Purpose

A licence applicant selects licence products in POSSE, in the public portal or with staff at the counter. POSSE assesses
the fees. The Dynamics 365 Commerce point of sale (the Store Commerce app) processes those products as a sale and takes
the payment. The payment confirmation returns to POSSE, which marks the fees paid and continues the licence. The sale
reaches the Oracle General Ledger through the Commerce subledger, as decision A7 already provides.

Decisions taken with the owner on 2026-12-01:

| Question | Decision |
|---|---|
| Which Microsoft POS | Dynamics 365 Commerce, Store Commerce app (application `D365`, pillar `COM`, catalog `D365-COM`) |
| Where the licence products are selected | Both: the applicant in the POSSE public portal, or POSSE staff at the counter |
| What returns to POSSE | A payment confirmation per licence item (receipt, amount, tender, date). Refunds and voids are not modelled |
| Who masters the licence products | POSSE masters the fee schedule; Commerce headquarters holds a matching product per fee code |

Out of scope: refunds and voids at the POS, licence sales that do not start in POSSE, the fee-to-account mapping (it
belongs to `XAP-FIN`), and any change to Oracle catalogs or to the POSSE and Commerce product catalogs beyond notes.

## 1. Placement

A new cross-application catalog, following `XAP-SVC`, `XAP-NSI` and `XAP-PPM`:

- `data/collected/catalog/xap-pos.yaml`, guide id `XAP-POS`, name "Licence sales: POSSE and Dynamics 365 Commerce POS".
- Application `XAP`, new pillar `LIC` "Licence fees paid at the Dynamics 365 POS" in `data/collected/applications.yaml`.
  Neither `XAP-POS` nor `LIC` is in use as a module or pillar id (checked 2026-12-01).
- The hub is Azure Integration Services (`SYS_AIS`), by the rule in `local/viewer/app_connections.yaml`: Oracle at one
  end uses Oracle Integration Cloud, a Microsoft product at one end with no Oracle end uses AIS.
- `guide.source_doc` and `refs.proposal` point at this document. No guide PDF is downloaded, as for the other XAP catalogs.
- Every process is `node_type: process`, `status: l4-draft`, `relevance: review`, with a `relevance_note` saying it is a
  proposal of 2026-12-01. A step is documented behaviour only where its note cites a Microsoft Learn article or a catalog
  row; every other step is a proposal.

Rejected: a new area in `XAP-FIN` (that catalog is subledger feeds and close, not an operational sale) and rows inside
`POS-PLS` or `D365-COM` (product catalogs describe the product, not an integration).

## 2. Boundary

| Concern | System | Note |
|---|---|---|
| Licence application, fee schedule, fee assessment, licence issuance | POSSE | System of record for licensing (decision 2026-10-17). `POS-PLS-LIC-01` has no published steps |
| Product per fee code, price, assortment to the counter store | Commerce headquarters | Mirrors the POSSE fee schedule; mapping owner is open (question 1) |
| Customer order, payment, receipt | Store Commerce app on the Commerce Scale Unit | Documented POS behaviour (customer orders, pick-up, omnichannel payments) |
| Payment confirmation back to POSSE | AIS | Proposal |
| Posting to the General Ledger | Commerce subledger, `XAP-FIN-COM-01`, then `XAP-FIN-INT-01` | Already designed (A7). POS-paid fees must be left out of the POSSE subledger summary (`XAP-FIN-POS-01`) to avoid a double count |

## 3. Areas and flows

### 3.1 `XAP-POS-PRD` Product master

**`XAP-POS-PRD-01` Publish POSSE licence fee types as Commerce products.** Primary role `DATA_STEWARD`.

1. Start: a licence fee type is added, repriced or retired in the POSSE fee schedule (`POSSE_USER`, ref `posse_scope`).
2. POSSE publishes the fee code, name, price, tax treatment and effective dates (`SYS_POSSE`, proposal).
3. AIS looks up the fee code in the fee-to-product mapping (`SYS_AIS`, proposal).
4. Gateway: is the fee code mapped? No: the data steward adds the mapping, or confirms a new product is needed, then the
   flow resumes. Yes: continue.
5. Commerce headquarters creates or updates the released product (a service, non-stocked product), its price and its
   assortment to the counter store (`SYS_D365`, ref `learn_products`; `D365-COM-MPS-01` is the catalog row).
6. Commerce Data Exchange sends the product and price to the channel database with the next download job (`SYS_D365`,
   ref `learn_cdx`; documented).
7. End: the licence product can be sold at the POS.

### 3.2 `XAP-POS-SAL` Licence sale

**`XAP-POS-SAL-01` Pay for licence products selected in POSSE at the POS.** Primary role `STORE_CASHIER`.

1. Start: a licence application has its fees assessed in POSSE, selected by the applicant in the public portal or by staff
   at the counter (`POSSE_USER`, refs `posse_scope`; `POS-PLS-PRT-01`, `POS-PLS-LIC-01`).
2. POSSE sends the fee lines (fee code, quantity, amount), the applicant and the POSSE application reference (`SYS_POSSE`,
   proposal).
3. AIS maps each fee code to its Commerce product and the applicant to a Commerce customer (`SYS_AIS`, proposal).
4. Gateway: every line mapped and the customer found or created? No: the exception goes to the POSSE user, who corrects
   the application or the mapping, back to step 2. Yes: continue.
5. AIS creates a customer order for pick-up at the counter store through the Commerce Scale Unit headless APIs (cart, lines,
   customer, pick-up at store, checkout), carrying the POSSE reference (`SYS_AIS`, ref `learn_headless`, `learn_csu_api`;
   the API path is documented, its use here is a proposal).
6. The applicant comes to the counter with the POSSE reference (`CUSTOMER`, proposal).
7. The cashier recalls the order in Store Commerce by reference or customer and selects Pickup & checkout
   (`STORE_CASHIER`, ref `learn_pickup`; documented).
8. The cashier takes the payment: card on the payment terminal, cash, or another tender set up for the store
   (`STORE_CASHIER`, ref `learn_payments`; documented).
9. Gateway: payment approved? No: the order stays open and unpaid; the applicant may pay later (end event "licence fees
   unpaid; the order stays open", and `XAP-POS-SAL-02` applies if it expires). Yes: continue.
10. Store Commerce completes the transaction, invoices the picked-up lines and prints or emails the receipt (`SYS_POS`, ref
    `learn_pickup`, `learn_store_commerce`; documented).
11. The transaction is uploaded to Commerce headquarters by the P-job (`SYS_D365`, ref `learn_cdx`; documented) and posts
    in the statement, "to XAP-FIN-COM-01".
12. AIS reads the completed order and sends POSSE a confirmation per fee line: receipt number, amount, tender, date, store
    (`SYS_AIS`, proposal; whether this is event-driven from the Scale Unit or read after the P-job is question 3).
13. POSSE matches the confirmation to the application's fee lines (`SYS_POSSE`, proposal).
14. Gateway: every line matched? No: exception to the POSSE user, who reconciles by hand. Yes: continue.
15. POSSE marks the fees paid and the licence continues in POSSE (`SYS_POSSE`, proposal; `POS-PLS-LIC-01`).
16. End: licence fees paid at the POS and recorded in POSSE.

**`XAP-POS-SAL-02` Cancel an unpaid licence order.** Primary role `POSSE_USER`.

1. Start: a licence order is unpaid past the POSSE expiry, or the application is withdrawn in POSSE (`POSSE_USER`, proposal).
2. POSSE sends the cancellation with the POSSE reference (`SYS_POSSE`, proposal).
3. AIS cancels the Commerce customer order through the Scale Unit API, or a cashier cancels it with Recall order and
   Cancel when the API path is not used (`SYS_AIS`, ref `learn_cust_orders`; the POS cancel is documented).
4. Gateway: was a deposit taken? No: continue. Yes: the deposit refund is out of scope here and is recorded as a gap
   (end event whose note says refunds are not modelled).
5. AIS confirms the cancellation to POSSE (`SYS_AIS`, proposal).
6. End: the fee stays unpaid in POSSE and no Commerce order remains open.

## 4. Roles and lanes

- Reused from `data/collected/roles/oracle_roles.yaml`: `CUSTOMER`, `POSSE_USER`, `SYS_POSSE`, `D365_USER`, `SYS_D365`,
  `SYS_AIS`, `DATA_STEWARD`.
- New: `STORE_CASHIER` (role, "Store Commerce cashier", named in the Learn Store Commerce article; `D365_USER` stays the
  generic signed-in user) and `SYS_POS` (system, "Dynamics 365 Store Commerce POS and Commerce Scale Unit", so the POS and
  the Scale Unit appear as their own component in the ArchiMate views).
- New lane pool `LIC` in `data/collected/roles/lane_pools.yaml`: `[CUSTOMER, POSSE_USER, STORE_CASHIER, DATA_STEWARD,
  D365_USER, SYS_POSSE, SYS_AIS, SYS_POS, SYS_D365]`.
- `SYS_AIS` gets one sentence added to its note naming `XAP-POS`.

## 5. Sources (`refs`)

| Key | Source |
|---|---|
| `proposal` | This document |
| `posse_scope` | `docs/POSSE_Scope_Proposal.md` |
| `learn_store_commerce` | Microsoft Learn, Store Commerce app (`dynamics365/commerce/dev-itpro/store-commerce`) |
| `learn_headless` | Microsoft Learn, Get started with Headless Commerce Integration (`dynamics365/commerce/dev-itpro/headless-commerce-integration`) |
| `learn_csu_api` | Microsoft Learn, Commerce Scale Unit customer and consumer APIs (`dynamics365/commerce/dev-itpro/retail-server-customer-consumer-api`) |
| `learn_cust_orders` | Microsoft Learn, Customer orders in point of sale (`dynamics365/commerce/customer-orders-overview`) |
| `learn_pickup` | Microsoft Learn, Process customer order pickups in POS (`dynamics365/commerce/process-order-pickup-pos`) |
| `learn_payments` | Microsoft Learn, Omnichannel payments overview (`dynamics365/commerce/omni-channel-payments`) |
| `learn_cdx` | Microsoft Learn, Commerce Data Exchange and channel communications (`dynamics365/commerce/dev-itpro/define-retail-channel-communications-cdx`) |
| `learn_products` | Microsoft Learn, products and assortments in Commerce (the article behind `D365-COM-MPS-01`; the exact URL is confirmed at build time) |
| `ais` | Microsoft Learn, Azure Integration Services (same URL as in `xap-nsi.yaml`) |

Release is `unrecorded` for every Learn article, as in `xap-fin.yaml`. The release the company runs is unconfirmed (D365-02).

## 6. Registration and side effects

- `data/collected/applications.yaml`: pillar `LIC` under `XAP` after `ATT`, and one line in the XAP note ("Added 2026-12-01
  are licence sales between POSSE and the Dynamics 365 Commerce POS, see this spec").
- `data/collected/discovery.yaml`: `catalog/xap-pos.yaml` with fit-gap path
  `../../dist/web/output/by_application/XAP/LIC/XAP-POS/LIC_XAP-POS_fit_gap.xlsx`, comment "No questionnaire".
- `local/viewer/app_connections.yaml`, both `catalog: XAP-POS`:
  - `POSSE → D365 via AIS`: "Licence products selected in POSSE as a Commerce customer order; licence fee types as products".
  - `D365 → POSSE via AIS`: "Payment confirmation per licence item from the POS".
- `data/collected/catalog/xap-att.yaml` regenerated with `python local/generator/gen_attestations.py` (one attestation per
  new process; a test checks the file matches the generator).
- `data/collected/catalog/xap-fin.yaml`: a sentence added to the `notes` of `XAP-FIN-POS-01` that licence fees paid at the
  Dynamics 365 POS post through the Commerce subledger (`XAP-POS-SAL-01`) and are left out of the POSSE summary. No step
  changes.
- `docs/BACKLOG.md`: row `XAP-10` in section 11 with the counts and the open questions.
- Outputs for `XAP-POS` through the `regenerate-module-outputs` skill. The static site is not rebuilt.

## 7. Open questions

1. Who owns the fee-to-product mapping, and is it kept in AIS, in POSSE or in Commerce headquarters?
2. Is the Scale Unit customer-order path used, or does the cashier sell the products directly and key the POSSE reference?
   The order path keeps POSSE as the source of what is sold; the direct path needs no AIS call before the counter.
3. How does the confirmation reach POSSE: from the Scale Unit when the transaction completes, or after the P-job uploads it
   to headquarters? This sets the latency the counter staff see.
4. Refunds, voids and deposits on cancelled orders: not modelled; needed before go-live.
5. Which store, register and hardware profile the licence counter uses, and whether cash is accepted there.
6. The Commerce licence and release the company runs (D365-02), and whether non-stocked service products are set up.
7. Tax treatment of licence fees in Commerce, so the POS does not add sales tax to an exempt fee.

## 8. Verification

1. `python -c "import yaml;yaml.safe_load(open('data/collected/catalog/xap-pos.yaml',encoding='utf8'))"`.
2. From `local/generator`: `python rexflow.py --catalog ../../data/collected/catalog/xap-pos.yaml --roles
   ../../data/collected/roles/oracle_roles.yaml --check` with no errors.
3. `python local/generator/gen_attestations.py --check` passes after regeneration.
4. `python -m pytest local/tests/test_attestations_and_tree_order_rex.py local/tests/test_applications_split.py
   local/tests/test_integrations_page_rex.py local/tests/test_process_ids.py -q` passes.
5. `regenerate-module-outputs` for `XAP-POS` completes with its validation.
