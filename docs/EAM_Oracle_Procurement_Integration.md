# Octave EAM and Oracle: procurement and payables integration (proposal)

Prepared 2026-10-17. **Proposal only.** Nothing here is built, registered in `discovery.yaml`, or added to a catalog. The cross-application processes below are candidate content for DGM-06 and need review before they become catalog entries.

## 1. Decisions this rests on

- **A2 (2026-10-15):** do as much as possible in Oracle ERP/SCM; Octave EAM keeps work orders.
- **A6 (2026-10-17):** Oracle performs procurement and payables. Boundary given: Octave still raises requisitions from work orders and hands them to Oracle; a work order's parts go through Oracle.
- **Applied 2026-10-17:** the Octave Purchasing area (`ATN-EAM-PUR-01` to `-08`) and Purchasing reports (`ATN-EAM-RPU-01` to `-13`) are `relevance: review`, each with a note naming the Oracle function. No other Octave rows were reclassified (see section 5).

## 2. Boundary

| Step in the life of a work-order part | System | Octave row | Oracle function |
|---|---|---|---|
| Work order needs a part | Octave | WRK (planned parts) | none |
| Low stock triggers replenishment | Octave | MAT-13 Generate requisitions from low stock | none |
| Requisition raised | Octave | MAT-14 Create requisitions | PRO-REQ-07 Create Requisitions is the Oracle equivalent; not used for this path |
| **Hand-over of the requisition** | Interface | none | PRO-REQ-08 Import Requisitions |
| Requisition approved | Oracle (decided) | MAT-15 (reclassified) | PRO-REQ-14 Approve Requisitions |
| Purchase order created, approved, sent | Oracle | PUR-03 (reclassified) | PRO-PO-02, PRO-PO-03, PRO-PO-04, PRO-PO-05 |
| Quotes sought and awarded | Oracle | PUR-08 (reclassified) | PRO-SRC-01, 02, 05, 06, 08 |
| Repeat-buy agreements | Oracle | PUR-06 (reclassified) | PRO-AGR-02 to 06 |
| Goods received | Oracle only, pushed to Octave near real time (decided; 4.2) | MAT-19 Receive parts | RCG-EXP-01 Receipt Creation; RCG-DLV-01 Receipt Deliveries |
| Supplier invoice entered, matched, approved, paid | Oracle | PUR-07 (reclassified) | I2P-INV-01, 08, 14, 15; I2P-PAY-01 |
| Invoice cost reaches the work order | Interface, option A: selected paid invoice lines pushed to Octave (decided, 4.3) | PUR-07 allocation step | I2P-INV-11 Transfer Invoice Data to Assets, Projects and Costing |

## 3. Proposed cross-application business processes

Each is a candidate for the cross-application layer (DGM-06). IDs are placeholders, not registered.

**X-01 Replenish stock for a work order (requisition hand-over).** Octave raises a requisition from a work order or low stock (MAT-13, MAT-14) and hands it to Oracle. Oracle imports it (PRO-REQ-08), the requisition is approved (PRO-REQ-14) and processed into a purchase order (PRO-REQ-18, PRO-PO-02). Octave is told the order and its expected date. Oracle: PRO-REQ-08, PRO-REQ-14, PRO-REQ-18, PRO-PO-02, PRO-PO-03.

**X-02 Buy a part against an agreement.** Where a supplier agreement exists, the Oracle purchase order draws on it. Oracle: PRO-AGR-02 to 06, then PRO-PO-02. Octave's purchasing contracts (CTR-01) are the nearest Octave row and are already `review`.

**X-03 Buy a part or service by quotation.** Oracle runs the negotiation and awards it (PRO-SRC-01, 02, 05, 08); the award becomes a purchase order (PRO-PO-02). Octave PUR-08 is replaced.

**X-04 Receive a purchased part into an Octave store.** Oracle records the receipt (RCG-EXP-01, RCG-DLV-01); the receipt is pushed to Octave to update stock and the work order part, near real time (4.2). Receiving happens only in Oracle.

**X-05 Buy contractor or external service for a work order.** Octave has service lines and a contractor portal (WRK-27). Decided 2026-10-17: the Octave work order is referenced on the Oracle PO line, for parts and for services. Oracle: PRO-PO-02. Which Oracle PO line field holds the reference (a descriptive flexfield, a requisition line attribute carried through PRO-REQ-08, or the line description) was not checked and needs the Oracle procurement lead; it also has to survive amendments (PRO-PO-05).

**X-06 Pay the supplier and cost the work order (option A).** The supplier invoice is entered and matched (I2P-INV-01), validated (I2P-INV-08), approved (I2P-INV-14), accounted (I2P-INV-15) and paid (I2P-PAY-01). Once paid, only the invoice lines whose purchase order line carries an Octave work order and activity are pushed to Octave as invoice allocations (the booking Octave PUR-07 did itself); a void or reissue (I2P-PAY-03) must reverse the allocation. Oracle: I2P-INV-11 is the nearest function; it covers assets, projects and costing, not an Octave work order.

**X-07 Keep suppliers in step.** Supplier master data must agree in both systems. Octave: MAT-05 Define and manage supplier information. Oracle: the supplier maintenance rows in PRO (area PRO-SUP). Which system owns the master is not stated.

## 4. Open decisions

1. **Requisition approval. Decided 2026-10-17:** approve once, in Oracle (PRO-REQ-14). The Octave requisition is a request; MAT-15 is reclassified.
2. **Receiving. Decided 2026-10-17 (changed):** purchased parts are received only in Oracle (RCG-EXP-01 Receipt Creation, RCG-DLV-01 Receipt Deliveries); there is no receipt in Octave for them. Each Oracle receipt is pushed to Octave, near real time, to update store stock and the work order part (MAT-19 is replaced). Matching and payment (I2P-INV-01) use the Oracle receipt directly. The design must answer: (a) a key linking the Oracle receipt to the Octave order line and work order, so a receipt is not applied twice; (b) returns and corrections (RCG-RET-01, RCG-EXC-01) pushed to Octave as well; (c) what happens when the interface is down, since receipts keep being made and Octave stock would be stale; (d) storeroom staff receive using Oracle self-service receiving (decided 2026-10-17: RCG-SSR-02 Receive Item, RCG-RSR-07 Responsive Self-Service Receiving), so they need Oracle roles and security (ISC), which is still to be decided (EAM-22). "Near real time" has no number yet, and the achievable delay was not checked. Store-to-store and internal repair receipts (MAT-27, MAT-28) are not purchases and stay in Octave.
3. **Work order cost. Decided 2026-10-17: option A.** How the invoiced amount returns to the work order. Oracle has no catalog row for an Octave work order, so this is integration design, not configuration. Options:

   | Option | What happens | For | Against |
   |---|---|---|---|
   | A. Push selected paid invoice lines to Octave (recommended) | After Oracle approves and pays a supplier invoice (I2P-INV-14, I2P-PAY-01), only the lines whose purchase order line carries an Octave work order and activity are sent to Octave as invoice allocations (the booking Octave PUR-07 did itself) | Actual cost, not estimate. Only work-order cost crosses, so volume is small. Matches the example you gave | Needs the work order reference on the Oracle PO line. Credits, voids and reissues (I2P-PAY-03) must reverse the allocation |
   | B. Cost at receipt | The received value is posted to the work order when the part is received; invoice differences stay in Oracle | Fast; no wait for the invoice | The work order never shows the invoiced price, and price and tax variances are lost to Octave |
   | C. Octave pulls | Octave reads paid invoice lines by work order reference on a schedule | Octave controls the timing | Needs read access to Oracle; polling and duplicate handling to design |
   | D. Cost stays in Oracle | Work order cost is reported from Oracle projects and costing (I2P-INV-11 Transfer Invoice Data to Assets, Projects and Costing); Octave shows no actual invoice cost | Simplest interface | Octave work order history is incomplete; a second place to look |

   Chosen: A. It depends on the work order reference decision in X-05, and on the integration channel (item 4).
4. **Channel. Decided 2026-10-17:** Octave REST web services, Connector Grid Services and Databridge on the Octave side, against Oracle's requisition and receipt interfaces (PRO-REQ-08 Import Requisitions; RCG-INT-01 to 03 External System Receipt Integration), through Oracle Integration Cloud (OIC). Still open: OIC licensing and ownership (a dependency in the leadership overview), and A1, which assumes the HxGN web services books apply to Attune EAM 12.4 and is unconfirmed. Which Octave interface carries which flow (requisitions out, receipts in, paid invoice lines in) is not yet assigned. The Oracle-to-Octave receipt push and the paid-invoice push (X-06) are outbound from Oracle, so the Oracle side needs an event or schedule to start them; that was not checked.
5. **Credit cards, utility bills, PO terms and delivery addresses.** Procurement cards (PUR-02): the Using Procurement 26D guide shows a purchase order header can reference a procurement card, so Oracle has a function, but the PRO catalog has no row for it (section 7). No Oracle function was found for utility bill audit (PUR-07). PO terms and delivery addresses are only loosely matched.

## 5. Octave rows outside the area, reclassified 2026-10-17

These touch the same Oracle functions. They were set to `relevance: review` with an Oracle function in `relevance_note` once the boundary was decided. The report rows are those that deal with purchases, requisitions, receipts and contracts; the other RMT and RCT reports were not changed.

| Row | Name | Likely Oracle function |
|---|---|---|
| MAT-16 | Understand automatic purchase order generation | PRO-REQ-18 Process Requisition Lines |
| MAT-17 | Create a purchase order from requisition line items | PRO-PO-02 |
| MAT-18 | Add requisition line items to an existing purchase order | PRO-PO-05 |
| MAT-19 | Receive parts | RCG-EXP-01, RCG-DLV-01 (received only in Oracle, 4.2) |
| MAT-15 | Approve and reject purchasing requisitions | PRO-REQ-14 (approved once, in Oracle, 4.1) |
| CTR-01 | Defining purchasing contracts | PRO-AGR-02 to 06 (note rewritten) |
| RMT-03, 04, 09, 20, 21, 22 | Goods received and return notes, outstanding requisitions, print requisition, purchase history, return summary | Oracle procurement and receiving reports |
| RCT-01, 03, 04, 05, 06 | Contract classes, contract lists, purchases under contract, print contract, discount request | Oracle contract and agreement reporting |

## 6. What I did not verify

- The Oracle row names were taken from the catalog titles. I did not read the Oracle guide text to confirm each function does what the title suggests.
- No Octave or Oracle interface documentation was read for this proposal.
- No flows or diagrams were drawn; the processes above are descriptions.
- The generated outputs and answer files for ATN-EAM were not regenerated after the reclassification.

## 7. Documentation check, 2026-10-17

Can Oracle perform the procurement functions for EAM? Checked by extracting the text of three 26D guides (Using Procurement, Using Receiving, Using Payables Invoice to Pay) and searching it for the points the design depends on. Keyword searches only; the guides were not read end to end, and the FBDI, REST and integration guides were not read.

| Need | Finding | Supports |
|---|---|---|
| Take in requisitions raised outside Oracle | Import Requisitions accepts requisitions "from other Oracle applications or other external applications", loaded through file-based data import templates; only a buyer runs the import. | X-01 |
| Carry the work order reference to the PO line | Profile options copy descriptive flexfields from requisition headers, lines and distributions to the purchase order (PO_COPY_REQ_HDR_DFF_TO_PO, PO_COPY_REQ_LINE_DFF_TO_PO, PO_COPY_REQ_DFF_TO_PO). | X-05, Q1 |
| Quotes, agreements, orders | Catalog flows for negotiations (RFI, RFQ, auctions), supplier agreements and purchase orders (PRO-SRC, PRO-AGR, PRO-PO). | X-02, X-03 |
| Self-service receiving | Responsive receiving app: Receive Now, Receive with Details. | X-04 |
| Invoice matching and payment | Matching to PO and receipt, holds, approval, payment runs (I2P-INV, I2P-PAY). | X-06 |
| Procurement cards | A PO header can reference a procurement card; supplier sites have a Procurement Card purpose. | PUR-02 |

Gaps and unverified points:

1. **Oracle's work order link is to Oracle Maintenance Cloud.** The guide describes a Work Order destination type tied to that product, not to an external system's work order. The flexfield approach is more likely to work, but it was not tested.
2. **Pushing to Octave is the weakest part.** Receiving documents inbound receipts by REST and file import. Its outbound receipt advice and receipt confirmation target an external warehouse system; none of it confirms that a completed receipt can be pushed out near real time. No event or API for payment completed was found in the payables guide (the Invoices REST resource covers validation and holds). Business events are documented for supplier master updates, not found for receipts or payments.
3. **No Oracle equivalent found** for utility bill audit (PUR-07) or for allocating an invoice line to a work order held in another system.

### 7.1 Web check of the integration documentation, 2026-10-17

The procurement FBDI, REST and OIC adapter guides are not on disk, and web searches found HTML help pages for releases 23D to 26A, not 26D PDFs. Nothing was downloaded or added to `discovery_sources.yaml`. Findings are from search snippets and two fetched pages; the exact event lists were not retrieved.

| Question | Finding | Source |
|---|---|---|
| Can OIC subscribe to Oracle events? | Yes. The Oracle ERP Cloud Adapter supports declarative event subscriptions for Procurement, Inventory Management (where receiving events sit), Maintenance, Payables, Payments and others. Events not enabled by default must be enabled first. | [Oracle ERP Cloud Adapter capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html); [Overview of public business events](https://docs.oracle.com/en/cloud/saas/financials/26a/faipp/overview-of-public-business-events.html) |
| Receipt events | Receiving events appear under Inventory Management: Create Receiving Receipt Event, Create Inbound ASN, ASN Creation Event, Receipt Advice Event Notification. A completed-receipt event (Create Receiving Receipt Event) is therefore documented as subscribable. Payload and timing not checked. | Adapter capabilities page |
| Payment events | The Payables business events include Payables Invoice Approved, Payables Invoice Validated, Payables Payment Created and Payables Payment Voided (24A page). The AP profile option Enable Business Events must be on at site level. Whether Payment Created means the payment is issued, and not merely created in a payment process, was not checked. | [Business events for Payables](https://docs.oracle.com/en/cloud/saas/financials/24a/faipp/business-events-for-payables.html) |
| Purchase order events | A procurement walkthrough shows a business event raised when a requisition converts to a purchase order, and an enrichment call to fetch PO details. Event names were not retrieved. | [End-to-end integration](https://docs.oracle.com/en/cloud/saas/procurement/25b/fainp/ss-end-to-end-integration.html) |
| REST and file import from OIC | The adapter invokes Oracle REST resources and FBDI jobs; an FBDI job can raise a completion callback (ErpImportBulkDataEvent). Procurement REST resources include requisitions and draft purchase orders, a Procurement Cards list of values and Purchase Order Acknowledgments (25C release notes). | Adapter capabilities page; [25C release notes](https://docs.oracle.com/en/cloud/saas/readiness/scm/25c/ssproc25c/25C-ssproc-wn-f38245.htm) |
| FBDI limit | File-based import does not support purchasing documents with more than 10,000 distributions (25C). | [How you import purchasing documents](https://docs.oracle.com/en/cloud/saas/procurement/25c/oaprc/Chunk1174314158.html) |

What this changes: gap 2 in section 7 is partly answered. Event-driven pushes from Oracle to Octave through OIC are documented as possible for receipts and for payables. Still unconfirmed for the organization: that the events are enabled in the company's pod, their payload fields (in particular whether the PO line flexfield carrying the Octave work order reaches the event or needs a REST call), and the delay between an Oracle receipt and the event. The Octave side of the push (REST or Connector Grid, A1) is separate and unchanged.

## 8. Option B: receive in Octave against a pushed PO (proposed 2026-10-17, not decided)

Proposed alternative to the receiving and payment-cost design in sections 2 to 4, which stay in force until one option is chosen. Option A is the current design: receive only in Oracle, push each receipt and selected paid invoice lines to Octave.

**Option B flow**

1. Oracle creates and approves the purchase order (PRO-PO-02, PRO-PO-03, PRO-PO-04), carrying the Octave work order on the PO line (decision 1).
2. Oracle pushes the PO to Octave as a purchase order to receive against.
3. Storeroom staff receive against the PO in Octave (MAT-19 stays).
4. Octave pushes each receipt to Oracle, which takes it in through its inbound receiving paths (the Receiving Receipt Requests REST API, receiving file import or the receiving transaction interface, RCG-INT-03).
5. Oracle completes matching and payment (I2P-INV-01, I2P-INV-08, I2P-INV-14, I2P-PAY-01).
6. Oracle pushes the invoice vouchers to Octave (PUR-07 as a read-only record).
7. Octave allocates the cost to the work order using its own invoice allocation, and marks the voucher paid.

**Comparison**

| | Option A (current) | Option B |
|---|---|---|
| Where staff receive | Oracle self-service receiving (RCG-SSR-02, RCG-RSR-07) | Octave (MAT-19) |
| Direction of the receipt push | Oracle to Octave, outbound events (documented as subscribable; payload and timing unconfirmed) | Octave to Oracle, inbound REST, file import or interface (documented) |
| Latency that matters | Receipt must reach Octave before stock is usable | Receipt must reach Oracle before matching; minutes are acceptable |
| Storeroom Oracle access (EAM-22) | Needed | Not needed |
| Receipt key | To be designed (4.2) | The Oracle PO number and line on the Octave PO |
| PO in Octave | Not needed | Required: a copy of every Oracle PO, with amendments, cancellations and closes kept in step |
| Work order cost | Selected paid invoice lines pushed to Octave (X-06) | Invoice voucher pushed; Octave allocates to the work order (PUR-07) |
| Depends on Octave web services accepting created POs, receipts and vouchers | Receipts and invoice lines in only | Yes, all three (A1 unconfirmed) |
| Fits stock held in Oracle Inventory | Yes | No: the receipt must be made in the system holding stock |
| Decisions it reverses | None | Receiving only in Oracle; PUR-07 reclassified as replaced |

**Open points specific to Option B**

- **Stock ownership decides it.** The questionnaire introduction states "Oracle Inventory will serve maintenance stores". If Oracle owns stock, Option B does not work, because the receipt is what puts stock on hand. ATN-EAM-BND-Q1 asks which functions stay in Octave; a direct question on stock ownership has been added to the procurement hand-over section (ATN-EAM-PRX-Q13).
- **Paid status.** The voucher statuses read in the Octave help were Unfinished, Cancelled and approved. No Paid status was seen, so a status or field on the Octave side may be needed. Not confirmed.
- **Octave accepting the pushes.** Whether Octave's web services can create purchase orders, receipts and invoice vouchers was not checked.
- **Master data.** Suppliers and parts would need to exist in Octave for the PO to be received (Q9, X-07).
- **PO changes.** Oracle change orders (PRO-PO-05) and cancellations must update the Octave copy, and Octave must not edit it.

**Recommendation.** Decide stock ownership first. If Octave keeps its own storerooms, adopt Option B; if Oracle Inventory is the stock record, keep Option A.

## 9. Cross-application flows (modelled 2026-10-17)

Both options are modelled as step flows in catalog `data/collected/catalog/xap-eam.yaml` (application XAP, pillar PEP, module XAP-EAM): `XAP-EAM-OPA-01` (Option A, 32 steps) and `XAP-EAM-OPB-01` (Option B, 37 steps). Lanes: Octave (`SYS_EAM`), Oracle Integration Cloud (`SYS_IT`, the nearest existing role), Oracle Purchasing (`SYS_PO`), Oracle Payables (`SYS_AP`) and the human roles. Each step cites the Octave or Oracle catalog ids it replaces or calls. The flows are design proposals drawn from this document, not vendor documentation, and are unreviewed. Outputs are in `output/by_application/XAP/`. The seven processes X-01 to X-07 in section 3 are not modelled separately; the two flows cover them end to end.

