# Octave Attune EAM: Retrieval Log and Source Notes (EAM-04)

Retrieved 2026-10-13 from the public Hexagon documentation site (docs.hexagonppm.com) through its documentation API. No PDF was found for these publications (the `/content` endpoint returned 404), so the HTML topics are the source. Raw text is stored locally under `data/collected/source/hexagon_web/` (git-ignored). Topic titles and URLs are cited; no page numbers exist or are invented.

Scope decisions (user, 2026-10-13): Help and Feature Briefs are in; baseline is the latest version plus one prior; Attune EAM Help 12.4 is the primary source; Feature Briefs are limited to those touching assets, work, inventory, purchasing and integration.

## Retrieved

### Octave Attune EAM Help 12.4

URL: https://docs.hexagonppm.com/r/en-US/Octave-Attune-EAM-Help/12.4/1526683. Table of contents retrieved in full (2,797 entries); 936 topics retrieved from five parts. One topic returned no text (a container with no body).

| Part (TOC path) | Topics in TOC | Retrieved |
|---|---|---|
| Attune EAM user tasks / Asset Management | 256 | Yes |
| Attune EAM user tasks / Materials Management | 186 | Yes |
| Attune EAM user tasks / Purchasing management | 65 | Yes |
| Attune EAM user tasks / Work management | 351 | Yes |
| Attune EAM system administrator tasks / Interface configuration | 78 | Yes |
| Attune EAM user tasks / Call Center | 57 | Yes (2026-10-15) |
| Attune EAM user tasks / Project management | 49 | Yes (2026-10-15) |
| Attune EAM user tasks / Inspection management | 30 | Yes (2026-10-15) |
| Attune EAM user tasks / Asset management services | 22 | Yes (2026-10-15) |
| Attune EAM user tasks / Budgets | 22 | Yes (2026-10-15) |
| Attune EAM user tasks / Fleet management | 14 | Yes (2026-10-15) |
| Attune EAM user tasks / Octave Attune EAM Microsoft Project interface | 12 | Yes (2026-10-15) |
| Attune EAM user tasks / Calibration management | 11 | Yes (2026-10-15) |
| Attune EAM user tasks / Contracts | 7 | Yes (2026-10-15) |

**Update 2026-10-15 (integration books).** On the user's instruction the integration books were downloaded and cataloged: 566 topics, no failures, one folder per book under `source/hexagon_web/integration/` with `_toc.json`, `_urls.tsv` (the site's own topic URLs) and `_manifest.tsv`. Latest version of each: Octave Attune EAM Databridge System Administrator 12.3.1, Octave Databridge Pro Help 26.3, Octave Databridge Pro Cloud Connector Help 26.2, Octave Attune EAM Import Utility 12.3.1, Octave Attune EAM Upload Utility 12.3.1, and the HxGN EAM books HxGN EAM Databridge Remote Agent 12.1.1, Rest Web Services 12.2.1, Web Services Toolkit 12.2.1, Web Services Toolkit Programmer 12.2.1 and Connector Grid Services 12.1.1. Hexagon published no Attune edition of the HxGN EAM web services and remote agent books, so they are flagged `review` in the catalog (applicability to Attune 12.4 not confirmed); Databridge Pro is flagged as a separately licensed product. Not cataloged: Barcoding help, the integration feature briefs (ION, Infor HMS, EcoSys, Dataflow Studio, SDx, Python framework) and the Reference Data books (login required). Each book's TOC is registered as a material for the `atn-eam` module in `discovery_sources.yaml`; the source check reports all 11 unchanged.

**Update 2026-10-15 (all remaining Help books).** On the user's instruction the rest of the Help 12.4 table of contents was downloaded: 1,596 topics, no failures, so the folder now holds 2,793 of the 2,797 TOC entries (the four legal and copyright pages were skipped). Added: the system administrator books (System configuration 115, System security 65, Basic module data creation 16, Data collection 21, Data management 13, Fleet management configuration 20, Archiving management 4, Web service prompt execution 4, Installation parameters 11, Organization options 8, Default screen locations 8), the reports user-task books (284), both GIS books (72), Context-sensitive Help (666) and the Glossary (142).

Cataloged as skeletons (typed from title wording and the opening text; steps not read): the system administrator parts, the reports books (each report is a `report` L3) and the GIS books. Context-sensitive Help and the Glossary are kept as source only: they describe pages, fields and terms, not tasks, and are available to the question generator.

**Update 2026-10-15.** The user approved the later chapters. The nine user-task parts above (224 topics) were retrieved through the same documentation API (`/api/khub/maps/xStgM35VWCbe~CrIJWq8YQ/toc` and `/topics/<id>/content`); the TOC is saved as `_toc.json`, and `_urls.tsv` maps every TOC entry (2,797) to the topic URL the site itself assigns (`prettyUrl`). Those URLs replace the book-level link in every catalog ref, including those for waves 1 to 4. The site answers HTTP 200 for any `/r/` path, so a URL cannot be checked by status code; they come from the site's own TOC. **Basics added 2026-10-15** (37 topics, 11 tasks) after the user said test scripts use it; it is now `ATN-EAM-BAS`. Everything else in the TOC was retrieved later the same day (see the next update above).

### HxGN EAM Feature Briefs

45 titles, 55 maps (latest version and one prior where two exist), all fetched in full: Advanced Maintenance Planning, Alert Management, Approval Workflows, Asset Inventory, Asset Management Policy, Asset Performance Management, Calibrations, Case Management, Checklists, Compatible Units, Contract Management, Core Repair, Digital Work for Transactions, Dispatch Feedback Notification, Equipment Configuration, Equipment Evaluations, Equipment Hierarchy, Equipment Overview 360, Equipment Rankings, Held Items, Import Utility, Integrating with Infor ION, Integration Configuration, Inventory Kitting, Investment Planning, ION API Swagger, Key Management, Linear Equipment, Mechanic's Workbench, Mobile Asset Move, Mobile Clone Work Orders, Nonconformities, OData: Open Data Protocol, Optimized WO Sequence, Part Conditions, Rapid Request, Reservation Calendar, RFQs, Safety Management, Service Request Portal, Supervisor Dispatch Overview, Vehicle Rental, Warranties, Web Service Prompts, Workspaces. URLs are in `docs/EAM_Source_Inventory.csv`.

### Integration publications (second retrieval, 2026-10-13)

| Publication | Version | Topics | Note |
|---|---|---|---|
| Octave Attune EAM Databridge System Administrator | 12.3.1 | 80 | Full text. HxGN 12.3 and 12.3.0.2 editions also fetched for comparison. |
| Octave Databridge Pro Help | 26.3 | 140 | Full text |
| Octave Databridge Pro Cloud Connector Help | 26.2 | 41 | Full text |
| Octave Attune EAM Upload Utility, Import Utility, Barcoding user help | 12.3.1 | 10, 14, 43 | Full text |
| HxGN EAM Rest Web Services | 12.2, 12.2.1 | 55 | Full text |
| HxGN EAM Web Services Toolkit Programmer | 12.1.1, 12.2.1 | 119 | Full text |
| HxGN EAM Connector Grid Services | 12.1, 12.1.1 | 54 | Full text |

**Reference Data is not published.** Attune EAM Inbound and Outbound BOD Mapping, Inbound and Outbound JSON Mapping, Swagger Entity Reference and Technical Reference (12.3.1 and 12.4), the HxGN equivalents, and grid.xml are each a single page that says the document is "not published here for security reasons" and is available only to licensed users from Octave Community (Attune) or Smart Community (HxGN). The project constraint is public sources only, so these cannot be cataloged. Action: if the business holds Community access, the company can supply them (a decision for the user). Until then the interface entity list is unknown.

**What the public integration documents do say** (Databridge System Administrator 12.3.1, read at topic level for the sections below):

- Databridge is the integration hub: partners, partner subscriptions, scheduled partner jobs, file and HTTP exchange, an endpoint catalog, outbound events, message management with retry and redelivery, and a Databridge Remote Agent.
- A **general ledger feed** exists. The "Journal Entry Post" batch XML transaction lets an external ERP import Attune transactions. GL process definitions and references supply the expense and offset accounts, built with dynamic SQL ("Flex SQL"), per transaction set. The guide says Attune keeps ownership of different transaction types depending on what is implemented, and that inventory processes may need one per storeroom because a storeroom often maps to its own holding account.
- The guide has a section "Defining account detail requirements for Oracle General Ledger": every segment of the ERP chart of accounts needs a matching segment value in Attune, defined during a Financial Interface Scope Task, and the vendor recommends a qualified technical services consultant for it.
- Integration partners are predefined, including a default integration partner and an INFOR-IMS partner. No Oracle Fusion partner appears in the topics read.
- The REST web services guide describes record-level create, read, update and delete for main records (record views) and child records (tabs), plus a CSV grid service, with Swagger documentation. The entity list itself sits in the unpublished Swagger reference.

These statements answer questions in the EAM questionnaire's IT and integration section (EAM-IT): the documented feed to a general ledger is a journal batch built from Attune transactions, not a document-by-document Oracle Procurement or Payables interface. Whether the company uses the feed is for the business.

### Web Services reference on the SmartCloud tenant (retrieved 2026-10-13)

Source: https://ca1.eam.hxgnsmartcloud.com/web/swagger/index.html, supplied by the user. It opens without a login and is titled "Attune EAM - Web Services". It lists 384 entity topics (Work 95, Equipment 93, Administration 85, Materials 63, Operations 24, Purchasing 20, plus a few others), and each topic loads an OpenAPI 3.0.1 file from `api/<Entity>.json`. All 384 were downloaded (1,190 paths in total) to `data/collected/source/hexagon_web/attune_eam_swagger_ca1/`.

- **It can stand in for part of the unpublished Swagger Entity Reference**: entity names, REST paths and field definitions. Entities relevant to the Oracle boundary include Requisition, Purchase Order (with parts, services, account details), PO Receipt, Invoice Vouchers (with costs and lines), Part, Part Stock, Store, Store Bin, Supplier, Department, Organization, Currency, Cost Codes and Work Order Part.
- **It is not the BOD or JSON mapping.** Those documents map inbound and outbound message fields to Attune fields; the spec describes the REST interface only. The Reference Data gap for message mapping remains.
- **No GL or journal entity appears in the topic list.** The general ledger feed described in the Databridge guide is therefore not a REST entity.
- **Version and ownership are unknown.** The specs report API version "1" and do not state the Attune release. The host is a SmartCloud region ("ca1"); it is not the documentation site named in `allowed_url_prefixes` for this source. Whether the company's own tenant is behind it is not stated. Use it only after the user confirms it is acceptable as a source, and cite it as tenant-hosted, release unconfirmed.

## Not retrieved (by scope, or still open)

- Attune Help 12.4: Basics, Inspection, Calibration, Project and Fleet management, Microsoft Project interface, Asset management services, Budgets, Contracts, Call Center, Glossary, System administrator tasks other than Interface configuration, Reports user tasks (284), GIS (72), Context-sensitive Help (666 page and report help topics).
- Attune Help 12.3.1 and HxGN EAM Help 12.3 and 12.2.1: not retrieved. HxGN 12.3 is held back as a cross-check for areas where Attune looks thin.
- Reference Data: retrieved, but every publication is a placeholder (see below). The files themselves are not public.
- The other roughly 70 Feature Briefs (mobile, security, single sign-on, user interface and similar), as out of scope for the crosswalk.

## Source notes

Findings are what the vendor text says; relevance to this business is a separate judgment (EAM-06).

1. **Structure.** Attune Help has three user-facing chapters beyond the core ones: Inspection, Calibration and Project management, plus Fleet, Budgets, Contracts and Call Center. Entities with no Oracle Maintenance equivalent in the catalogs may exist here (for example inspections, calibrations and fleet); to be checked in EAM-05.
2. **Asset Management** documents equipment definition and hierarchy, warranties and claims, meters, linear equipment, configurations, change notices, rankings, nonconformities, keys, workspaces, safety and lockout/tagout, and **asset depreciation** (straight line, sum of years digits, double declining balance, units of output; periodic expense and book value calculated in Attune). This overlaps the Oracle Assets depreciation in the recorded business decision.
3. **Materials Management** documents stores, parts, manufacturers and suppliers, stock, bin transfers, requisitions with approval, automatic purchase order generation, receiving, issues and returns, kits, store-to-store transfers, pick tickets, physical inventory, ABC analysis, and iProcure items.
4. **Purchasing management** documents purchase orders, blanket orders, requests for quotations, credit cards, and **invoice vouchers** (headers, lines, costs, unmatched costs, utility bills, invoice allocation to work orders). Recording supplier invoices in Attune is a possible overlap with Oracle Payables and needs a business decision.
5. **Work management** is the largest part: work requests, standard, regular and preventive maintenance work orders, PM forecasting and work packages, scheduling, completion, and customer contracts with customer invoicing.
6. **Interface configuration** in the Help means screen and UI configuration (Start Center, screen designer, grids, imports and exports of configuration, approval workflows, AI Assistant). It does not describe system-to-system integration. Integration detail sits in Feature Briefs (Integration Configuration, Integrating with Infor ION, ION API Swagger, OData, Web Service Prompts, Import Utility) and the Reference Data publications.
7. **Product naming.** The Feature Briefs exist only under the HxGN EAM name (versions 11.7.1 to 12.3); there are no Attune-titled Feature Briefs. They are treated as HxGN-documented capability until Attune Help confirms the same behaviour.

## Assumptions

- **Web services applicability.** The HxGN EAM web services, connector and remote agent books (12.1 to 12.2.1) are assumed to apply to Attune EAM 12.4. Hexagon publishes no Attune edition; this is unconfirmed.

## Limitations

- HTML topics only; no PDF, no page numbers.
- Topic text was stripped of formatting. Screenshots, tables rendered as images and attachments were not captured.
- Only the opening sentence of each topic has been read closely so far (for the digest); the notes above rest on titles, structure and those sentences, not on full reading. Full topic reading is done per area in EAM-05.

## User-supplied source: HxGN EAM Swagger API Reference 12.2.1 (received 2026-10-13)

File `data/uploaded/inbox/12.2.1 HxGN EAM Swagger API Reference.pdf`, 642 pages, May 2025, PDF metadata title "HxGN EAM Swagger API Reference 12.2.1". Entity list with PDF pages in [EAM_Swagger_Entities.csv](./EAM_Swagger_Entities.csv).

- **What it is.** A field-level reference: for each REST web service entity it lists the JSON tag and a short description, aligned with the UI fields. It states it is not comprehensive of all delivered Swagger APIs. It has no process descriptions or steps.
- **Coverage.** 45 entities in five sections: Administration (Document, Organization, Unit Of Measure), Equipment (Asset, Department, Position, System), Materials (parts, stores, lots, requisitions, pick tickets, store-to-store issue and receipt, PO receipt, suppliers), Purchasing (invoice vouchers and lines, purchase order, PO part and service lines), and Work (work order and its activity, parts, labour and cost entities; crew, employee, trade, material list). Section names follow the contents page; "Purchasing" in a page scan runs on into the Work entities from PDF page 467.
- **Version.** HxGN EAM 12.2.1, the prior version in the baseline for HxGN EAM; not an Attune EAM document. Attune 12.4 and 12.3.1 equivalents are not supplied.
- **Effect on limitations.** This supplies part of the "Swagger Entity Reference" that EAM-04 recorded as unavailable. The BOD and JSON mappings, Technical Reference and grid.xml remain unavailable.
- **Use.** Evidence for integration and data-entity questions (what fields an entity carries), not for process cataloging. Not yet cross-checked against the Help topics or the crosswalk.
