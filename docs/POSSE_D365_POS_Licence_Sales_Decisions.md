# Licence sales: POSSE and the Dynamics 365 Commerce POS — summary and open decisions

Date: 2026-12-02. Catalog `XAP-POS` (pillar `LIC`), [xap-pos.yaml](../data/collected/catalog/xap-pos.yaml). Design:
[2026-12-01-posse-d365-pos-licence-sales-design.md](superpowers/specs/2026-12-01-posse-d365-pos-licence-sales-design.md),
approved by the owner on 2026-12-01.

Every process here is `l4-draft` and has not been reviewed. The recommendations in section 5 are proposals for the
owner to decide on. They are not documented behaviour of POSSE or Dynamics 365 Commerce.

## 1. What the integration does

1. POSSE assesses the licence fees for an application. The applicant selects the licence products in the public
   portal, or staff select them at the counter.
2. The Dynamics 365 Commerce Store Commerce app sells the matching products and takes the payment.
3. A payment confirmation for each licence item goes back to POSSE, which marks the fees paid and continues the licence.
4. The sale reaches the Oracle General Ledger through the Commerce subledger (`XAP-FIN-COM-01`, decision A7).

Azure Integration Services (AIS) connects the two systems. The rule in `local/viewer/app_connections.yaml` uses AIS when
a Microsoft product is at one end and Oracle is at neither end.

### Context diagram

```mermaid
flowchart LR
    APP([Applicant]) -->|selects licence products| POSSE
    STAFF([POSSE counter staff]) -->|selects licence products| POSSE
    POSSE[POSSE<br/>fee schedule, assessment,<br/>licence issuance]
    AIS{{Azure Integration Services}}
    HQ[Commerce headquarters<br/>products, prices, assortment]
    CSU[Store Commerce POS<br/>+ Commerce Scale Unit]
    CASH([Store cashier])
    GL[(Oracle General Ledger)]

    POSSE -->|fee types: XAP-POS-PRD-01| AIS
    AIS -->|released products| HQ
    HQ -->|CDX download job| CSU
    POSSE -->|fee lines + reference: XAP-POS-SAL-01| AIS
    AIS -->|customer order for pick-up| CSU
    CASH -->|recall, take payment| CSU
    CSU -->|P-job upload| HQ
    CSU -.->|confirmation per fee line| AIS
    AIS -.->|fees paid| POSSE
    POSSE -->|cancellation: XAP-POS-SAL-02| AIS
    HQ -->|statement posting: XAP-FIN-COM-01| GL
```

### Decisions already taken (owner, 2026-12-01)

| Question | Decision |
|---|---|
| Which Microsoft POS | Dynamics 365 Commerce, Store Commerce app |
| Where licence products are selected | Both: the POSSE public portal and the counter |
| What goes back to POSSE | A payment confirmation for each licence item: receipt, amount, tender, date |
| Which system masters the licence products | POSSE masters the fee schedule; Commerce headquarters holds a matching product for each fee code |

Out of scope: refunds and voids, licence sales that don't start in POSSE, and the fee-to-account mapping, which belongs
to `XAP-FIN`.

### What each system does

| Concern | System |
|---|---|
| Licence application, fee schedule, fee assessment, licence issuance | POSSE (system of record for licensing) |
| A product for each fee code, its price, and its assortment to the counter store | Commerce headquarters |
| Customer order, payment and receipt | Store Commerce app on the Commerce Scale Unit |
| Payment confirmation back to POSSE | AIS (proposal) |
| Posting to the General Ledger | Commerce subledger (`XAP-FIN-COM-01`), then `XAP-FIN-INT-01`. Fees paid at the POS are left out of the POSSE subledger summary (`XAP-FIN-POS-01`) so they aren't counted twice |

## 2. Processes

| ID | Process | Primary role | Steps |
|---|---|---|---|
| `XAP-POS-PRD-01` | Publish POSSE licence fee types as Commerce products | Data steward | 8 |
| `XAP-POS-SAL-01` | Pay for licence products selected in POSSE at the POS | Store cashier | 19 |
| `XAP-POS-SAL-02` | Cancel an unpaid licence order | POSSE user | 7 |

**Documented and proposed steps.** Steps that cite Microsoft Learn describe documented Commerce behaviour:
- order pick-up
- omnichannel payments
- the Commerce Data Exchange download jobs and the P-job
- product release and assortments
- cancelling an order at the POS

Every POSSE step and every AIS step is a proposal. `POS-PLS-LIC-01` (licence issuance) has no published steps.

**Other records the build added:**
- a monthly attestation for each process in `XAP-ATT`
- roles `STORE_CASHIER` and `SYS_POS`, and lane pool `LIC`
- connections on the Map
- backlog row `XAP-10`

## 3. Process diagrams

The diagrams below are drawn from the step flows in `xap-pos.yaml`; step IDs are shown in brackets. In each diagram,
shapes and lines show which steps are documented and which are proposals:
- a **solid box** is a step whose note cites Microsoft Learn (documented behaviour)
- a **dashed box** is a proposal
- a rounded box is a start or end event
- a diamond is a decision

The generated BPMN and Visio diagrams for the same flows are listed in section 3.4.

### 3.1 `XAP-POS-PRD-01` Publish POSSE licence fee types as Commerce products

```mermaid
flowchart TD
    subgraph POSSE_LANE[POSSE]
        S01([S01 Fee type added, repriced or retired<br/>in the POSSE fee schedule])
        S02[S02 POSSE publishes fee code, name, price,<br/>tax treatment, effective dates]
    end
    subgraph AIS_LANE[Azure Integration Services]
        S03[S03 Look up fee code in the<br/>fee-to-product mapping]
        S04{S04 Fee code mapped to<br/>a Commerce product?}
    end
    subgraph STEW[Data steward]
        S07[S07 Add the mapping, or confirm<br/>a new product is needed]
    end
    subgraph D365[Commerce headquarters]
        S05[S05 Create/update released service product,<br/>price and assortment to counter store]
        S06[S06 CDX download job sends product<br/>and price to the channel database]
    end
    E01([E01 Licence product can be sold at the POS])

    S01 --> S02 --> S03 --> S04
    S04 -- Yes --> S05 --> S06 --> E01
    S04 -- No --> S07 --> S03

    classDef proposal stroke-dasharray: 5 5
    classDef documented stroke-width:2px
    class S02,S03,S04,S07 proposal
    class S05,S06 documented
```

### 3.2 `XAP-POS-SAL-01` Pay for licence products selected in POSSE at the POS

```mermaid
flowchart TD
    subgraph POSSE_LANE[POSSE]
        S01([S01 Fees assessed; products selected<br/>in portal or at counter])
        S02[S02 Send fee lines, applicant,<br/>POSSE application reference]
        S13[S13 Match confirmation to<br/>the application's fee lines]
        S14{S14 Every line<br/>matched?}
        S15[S15 Mark fees paid;<br/>licence continues]
        S16[S16 POSSE user corrects application<br/>or mapping from the exception]
        S17[S17 POSSE user reconciles<br/>unmatched lines by hand]
        E01([E01 Fees paid at the POS<br/>and recorded in POSSE])
    end
    subgraph AIS_LANE[Azure Integration Services]
        S03[S03 Map fee codes to products,<br/>applicant to Commerce customer]
        S04{S04 Every line mapped and<br/>customer found or created?}
        S05[S05 Create pick-up customer order via<br/>Scale Unit headless APIs, with POSSE reference]
        S12[S12 Send POSSE a confirmation per fee line:<br/>receipt, amount, tender, date, store]
    end
    subgraph COUNTER[Counter]
        S06[S06 Applicant arrives<br/>with the POSSE reference]
        S07[S07 Cashier recalls order;<br/>Pickup & checkout]
        S08[S08 Cashier takes payment:<br/>card, cash or other tender]
        S09{S09 Payment<br/>approved?}
        E02([E02 Fees unpaid; order stays open<br/>-> SAL-02 if it expires])
    end
    subgraph D365[Store Commerce POS / Commerce headquarters]
        S10[S10 Complete transaction, invoice lines,<br/>print or email receipt]
        S11[S11 P-job uploads transaction; posts in<br/>statement -> XAP-FIN-COM-01]
    end

    S01 --> S02 --> S03 --> S04
    S04 -- No --> S16 --> S02
    S04 -- Yes --> S05 --> S06 --> S07 --> S08 --> S09
    S09 -- No --> E02
    S09 -- Yes --> S10 --> S11 --> S12 --> S13 --> S14
    S14 -- Yes --> S15 --> E01
    S14 -- No --> S17 --> S15

    classDef proposal stroke-dasharray: 5 5
    classDef documented stroke-width:2px
    class S02,S03,S04,S06,S12,S13,S14,S15,S16,S17 proposal
    class S05,S07,S08,S09,S10,S11 documented
```

S05 uses an API path that Microsoft documents. Using it for licence fees is a proposal and depends on Q2.

### 3.3 `XAP-POS-SAL-02` Cancel an unpaid licence order

```mermaid
flowchart TD
    S01([S01 Order unpaid past POSSE expiry,<br/>or application withdrawn])
    S02[S02 POSSE sends the cancellation<br/>with the POSSE reference]
    S03[S03 AIS cancels the order via Scale Unit API,<br/>or cashier uses Recall order > Cancel]
    S04{S04 Deposit taken<br/>on the order?}
    S05[S05 AIS confirms the<br/>cancellation to POSSE]
    E01([E01 Fee stays unpaid in POSSE;<br/>no Commerce order open])
    E02([E02 Deposit refund not modelled:<br/>recorded as a gap -> Q4])

    S01 --> S02 --> S03 --> S04
    S04 -- No --> S05 --> E01
    S04 -- Yes --> E02

    classDef proposal stroke-dasharray: 5 5
    classDef documented stroke-width:2px
    classDef gap stroke:#c00,stroke-width:2px
    class S02,S05 proposal
    class S03,S04 documented
    class E02 gap
```

Cancelling at the POS is documented. Cancelling through the API is a proposal and depends on Q2.

### 3.4 Generated diagrams

These are build outputs from `regenerate-module-outputs`. They are in the git-ignored `dist/` folder and are not committed:

| Diagram | Path |
|---|---|
| BPMN, one per process | `dist/web/output/by_application/XAP/LIC/XAP-POS/bpmn/XAP-POS-PRD-01.bpmn`, `XAP-POS-SAL-01.bpmn`, `XAP-POS-SAL-02.bpmn` |
| Visio process flows | `dist/web/output/by_application/XAP/LIC/XAP-POS/LIC_XAP-POS_process_flows.vsdx` |
| ArchiMate model | `dist/web/output/archimate/XAP_LIC_XAP-POS_archimate.xml` |
| Review document | `dist/web/output/by_application/XAP/LIC/XAP-POS/LIC_XAP-POS_review.md` |
| Fit-gap workbook | `dist/web/output/by_application/XAP/LIC/XAP-POS/LIC_XAP-POS_fit_gap.xlsx` |

## 4. Open questions at a glance

| # | Question | Recommended option | Blocks |
|---|---|---|---|
| 1 | Who owns the fee-to-product mapping, and where is it kept? | Use the POSSE fee code as the Commerce product number. The POSSE fee schedule owner is the data steward | `XAP-POS-PRD-01`, `SAL-01` step S03 |
| 2 | Is the order created through the Scale Unit API, or sold directly at the POS? | Create it as a customer order through the Scale Unit API | `SAL-01`, `SAL-02`, questions 3 and 4 |
| 3 | When does the confirmation reach POSSE? | As soon as the sale completes on the Scale Unit, with a daily reconciliation against headquarters | `SAL-01` step S12, counter wait time |
| 4 | How are refunds, voids and deposits handled? | No deposits. Voids stay inside the POS. Refunds are approved in POSSE and processed as POS returns | Go-live |
| 5 | Which store, register and hardware profile, and is cash accepted? | A dedicated licence-counter store with its own register. Accept card and cash | Commerce setup, cash controls |
| 6 | Which Commerce licence and release, and are non-stocked service products set up? | Confirm the release (D365-02) first. Set fees up as non-stocked service products | `PRD-01` step S05 |
| 7 | How is tax applied to licence fees? | An exempt (or Finance-approved) item sales tax group on every licence product. POSSE publishes the tax treatment, and a mismatch stops the publish | `SAL-01` matching, GL |

### Decision dependencies

```mermaid
flowchart LR
    Q2[Q2 Order path<br/>vs direct sale] --> Q3[Q3 Confirmation<br/>timing]
    Q2 --> Q4[Q4 Refunds, voids,<br/>deposits]
    Q2 --> SAL02[SAL-02 cancel flow<br/>needed?]
    Q6[Q6 Release and<br/>service products] --> Q1[Q1 Mapping owner<br/>and location]
    Q6 --> Q7[Q7 Tax treatment]
    Q1 --> PRD[PRD-01 build]
    Q7 --> PRD
    Q5[Q5 Store, register,<br/>cash] --> SAL01[SAL-01 build]
    Q3 --> SAL01
    Q4 --> GOLIVE([Go-live])
    PRD --> GOLIVE
    SAL01 --> GOLIVE
```

**Suggested order:**
1. Decide Q2 first, because it shapes Q3, Q4 and whether `SAL-02` is needed.
2. Confirm Q6, because the release fixes the product number format (Q1) and the tax setup (Q7).
3. Settle Q5 alongside the Commerce store setup.

## 5. Open questions in detail

### Q1. Who owns the fee-to-product mapping, and where is it kept?

| Option | Impact |
|---|---|
| **A. The fee code is the Commerce product number. The POSSE fee schedule owner is the data steward (recommended)** | No mapping table to keep: the mapping is a naming rule. A new fee type becomes a new product with the same code, so step S04 of `PRD-01` ("is the fee code mapped?") only fails when Commerce rejects the code. This depends on the Commerce product number format accepting POSSE fee codes, which must be checked against the release the company runs (Q6) |
| B. A mapping table in POSSE (a Commerce product number held on each fee type) | Business users can see and maintain it in the system that masters fees. It does mean a two-step setup: the Commerce product must exist before POSSE can reference it |
| C. A mapping table in AIS | Quick to build. But it hides a business rule in middleware with no business screen, needs IT for every fee change, and audit has to look in a third place |
| D. A mapping held in Commerce headquarters (an attribute or external code on the product) | The mapping sits next to the product, but every POSSE fee change waits on Commerce maintenance. This splits ownership of a POSSE-mastered schedule |

**Why A.** POSSE already masters the fee schedule (decision of 2026-12-01). Making the fee code the product key removes
the only data that could drift between the two systems, and leaves one owner in charge of the whole schedule. If the
code format rules A out, choose B: it keeps the mapping with the fee schedule's owner.

### Q2. Customer order through the Scale Unit API, or direct sale at the POS?

| Option | Impact |
|---|---|
| **A. AIS creates a customer order for pick-up through the Scale Unit APIs (recommended)** | POSSE stays the source of what is sold and the amount charged, so the cashier can't key the wrong fee. Portal and counter selections both arrive in the same way. It needs an AIS build against the Scale Unit APIs, a Commerce customer for each applicant (or a shared "licence applicant" customer, to decide when building), and the cancel flow `SAL-02` |
| B. The cashier sells the products directly and keys the POSSE reference | No AIS call before the counter, and `SAL-02` becomes unnecessary because no order is left open. But the cashier re-keys the fee lines, so wrong items, amounts or references become exceptions at POSSE matching (`SAL-01` step S14), and applicants who selected fees in the portal must have them re-entered |

**Why A.** The owner decided that products can be selected in the portal, which means the selection already exists
before the applicant reaches the counter. Re-keying it in the POS throws that work away and moves errors into manual
reconciliation. The API path is documented by Microsoft (Headless Commerce integration, Scale Unit customer and
consumer APIs). Its use for licence fees is the proposal to confirm.

### Q3. When does the payment confirmation reach POSSE?

| Option | Impact |
|---|---|
| **A. As soon as the transaction completes on the Scale Unit, with a daily reconciliation against headquarters (recommended)** | POSSE marks fees paid within seconds or minutes, so staff can continue the licence while the applicant is still at the counter. It needs a Scale Unit extension or polling. The mechanism must be confirmed against Microsoft Learn before building. The daily reconciliation catches anything missed, and it supplies the run report the `XAP-ATT` attestation needs |
| B. After the P-job uploads the transaction to headquarters | Simpler and reads data that is already posted. But the delay depends on the P-job schedule, so the applicant may leave before POSSE shows the fees paid. Staff then need a workaround, such as a paper receipt or a manual override |

**Why A.** Taking the payment exists to let the licence continue. A confirmation that arrives after the applicant has
left creates manual workarounds at the counter. The reconciliation keeps B's completeness as a safety net.

```mermaid
sequenceDiagram
    participant C as Cashier / Store Commerce
    participant CSU as Commerce Scale Unit
    participant HQ as Commerce headquarters
    participant AIS as Azure Integration Services
    participant P as POSSE
    C->>CSU: Complete transaction (S10)
    alt Option A (recommended): from the Scale Unit
        CSU-->>AIS: Completed order (seconds to minutes)
        AIS->>P: Confirmation per fee line (S12)
        Note over P: Fees paid while applicant is at the counter
        HQ-->>AIS: Daily reconciliation of posted transactions
    else Option B: after the P-job
        CSU->>HQ: P-job upload (on its schedule)
        HQ-->>AIS: Completed order
        AIS->>P: Confirmation per fee line (S12)
        Note over P: Delay = P-job interval
    end
```

### Q4. Refunds, voids and deposits

| Option | Impact |
|---|---|
| **A. No deposits on licence orders. Voids stay inside the POS. Refunds are approved in POSSE and processed as POS returns, with a confirmation back to POSSE (recommended)** | The `SAL-02` deposit branch is removed: the order is paid in full at pick-up or not at all. A void before the transaction completes never reaches POSSE, because no confirmation is sent. A refund is a licensing decision (is the applicant entitled to the money back?), so POSSE decides and the POS returns the money in the original tender. Adds one new process (refund) and a negative confirmation that POSSE must match. The reversal posts through the Commerce subledger like the sale |
| B. Refunds are decided and processed in the POS alone | Faster at the counter, but POSSE still shows the fees as paid, so the licence and the money disagree. Every refund needs a manual fix in POSSE |
| C. Refunds are paid outside Commerce (for example by cheque from Oracle Payables) | Keeps the POS simple, but the refund bypasses the Commerce subledger. The sale and its reversal then post through different subledgers, which complicates `XAP-FIN` reconciliation |

**Why A.** It keeps each decision with the system that owns it: entitlement in POSSE, cash in the POS, accounting in the
Commerce subledger. Removing deposits also deletes an unmodelled gap rather than designing around it. This must be
modelled before go-live (backlog `XAP-10`).

The refund flow below is the proposal for Option A. It is not in the catalog yet:

```mermaid
flowchart LR
    R1([Refund requested]) --> R2{POSSE: applicant<br/>entitled?}
    R2 -- No --> R9([Refund refused in POSSE])
    R2 -- Yes --> R3[POSSE sends refund<br/>with reference via AIS]
    R3 --> R4[Cashier processes return<br/>in Store Commerce,<br/>original tender]
    R4 --> R5[Negative confirmation<br/>to POSSE via AIS]
    R5 --> R6[POSSE reverses fee paid]
    R4 --> R7[Reversal posts through<br/>Commerce subledger]
    classDef proposal stroke-dasharray: 5 5
    class R2,R3,R4,R5,R6,R7 proposal
```

### Q5. Store, register, hardware profile and cash

| Option | Impact |
|---|---|
| **A. A dedicated licence-counter store (channel) with its own register and hardware profile. Accept card and cash (recommended)** | Licence sales land in their own store statement, so they are easy to see in `XAP-FIN-COM-01` and in reconciliation. The assortment holds only licence products. Accepting cash brings cash management: float, tender declaration, bank deposits and the matching controls |
| B. Use an existing retail store and register | No new store setup, but licence revenue is mixed into retail statements, and cashiers see both assortments |
| C. A dedicated store that accepts card only | Removes cash handling and its controls, but turns away applicants who can only pay cash. Whether that is acceptable for a public licensing service is a policy question |

**Why A.** A separate channel is the simplest way to keep licence fees separate from other sales all the way to the
General Ledger. Accepting cash is recommended because a public licensing counter should not exclude applicants without a
card. If the counter does not take cash today, choose C.

### Q6. Commerce licence and release; non-stocked service products

| Option | Impact |
|---|---|
| **A. Confirm the release the company runs (D365-02) before building. Set up licence fees as non-stocked service products (recommended)** | No inventory transactions, counts or costing for something that isn't a physical item. The sale posts revenue only. Confirming the release first fixes which Learn articles apply and which Scale Unit API version AIS builds against |
| B. Stocked products | Every sale creates inventory movements that have to be cleared or written off, which adds noise to the subledger and to month-end close (`XAP-FIN-MEC-01`) |

**Why A.** A licence fee isn't a physical item, and modelling it as stock creates reconciliation work with no benefit.
Until the release is confirmed, every Learn citation in `XAP-POS` keeps `release: unrecorded`.

### Q7. Tax treatment of licence fees

| Option | Impact |
|---|---|
| **A. Every licence product carries an exempt item sales tax group, or one Finance approves. POSSE publishes the tax treatment with each fee, and `PRD-01` stops the publish when Commerce and POSSE disagree (recommended)** | The POS charges exactly what POSSE assessed, so confirmations match (`SAL-01` step S14). The tax decision is made once, by Finance or the tax adviser, and checked on every fee change |
| B. Let Commerce apply the store's default tax setup | Taxable defaults may add sales tax to an exempt fee. The amount paid then differs from the amount assessed, every sale fails matching, and incorrect tax has to be reversed |

**Why A.** Matching in POSSE depends on the POS charging the assessed amount. A tax mismatch would break every
transaction, not just one, so it belongs in the product master check rather than in exception handling.
