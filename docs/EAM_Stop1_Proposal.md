# Octave Attune EAM: Stop 1 Proposal (EAM-08)

> **Superseded 2026-10-13.** The user decided to prefix catalog IDs with the application: the Attune catalog ID is **ATN-EAM**, not the three-letter `ATN` proposed in sections 4 and 6, and the questionnaire prefix is to be renamed to match at EAM-13. Whether the hyphenated guide ID works with the tooling is checked in wave 0 (EAM_Wave_Plan.md). The analysis in sections 4 and 6 is kept as the record of the options.

Prepared 2026-10-13 for review. This is the read-only proposal that the plan calls Stop 1. **Nothing has been built**: no catalog, questionnaire, configuration or generated output was changed for EAM. Approving this proposal (EAM-09) is the gate before any cataloging starts.

Supporting documents: [EAM_Source_Inventory.csv](./EAM_Source_Inventory.csv), [EAM_Source_Notes.md](./EAM_Source_Notes.md), [EAM_Functional_Area_Map.md](./EAM_Functional_Area_Map.md) with [EAM_Source_Map.csv](./EAM_Source_Map.csv), [EAM_Crosswalk.md](./EAM_Crosswalk.md) with [EAM_Crosswalk.csv](./EAM_Crosswalk.csv), [EAM_Proposed_Keys.md](./EAM_Proposed_Keys.md).

## 1. What I propose to catalog

**Source.** *Octave Attune EAM Help*, version **12.4** (the current Attune documentation; the 12.3.1 edition is the prior version), at https://docs.hexagonppm.com/r/en-US/Octave-Attune-EAM-Help/12.4/1526683. It is HTML only; Hexagon publishes no PDF for it, so every cataloged item cites the topic title and URL, not a page number.

**Version baseline** (your decision): latest available plus one prior, per product. Attune EAM (12.3.1 and 12.4) and HxGN EAM (to 12.3) stay separate. HxGN EAM Help 12.3 is a cross-check only where Attune is thin; the HxGN Feature Briefs are supporting references, not catalog entries, because they exist only under the HxGN name.

**Proposed catalog.** One catalog for the Attune Help guide, ID **ATN** (see section 4), with the project's standard levels:

| Level | Proposed content | Count |
|---|---|---:|
| L1 | Octave Attune EAM Help 12.4 | 1 |
| L2 | Help chapters in scope (below) | 5 |
| L3 | Tasks, meaning the topics directly under a chapter | 169 |
| L4 | Steps, only for L3 entries that are processes and where the topic text supports them | not yet counted |

| Proposed L2 | Help chapter | L3 tasks | Topics | Types by title (process / setup / inquiry / report / concept) |
|---|---|---:|---:|---|
| ATN-AST | Asset Management | 70 | 252 | 31 / 21 / 9 / 6 / 3 |
| ATN-MAT | Materials Management | 35 | 184 | 26 / 5 / 1 / 2 / 1 |
| ATN-PUR | Purchasing management | 8 | 64 | 4 / 3 / 1 / 0 / 0 |
| ATN-WRK | Work management | 39 | 349 | 27 / 3 / 6 / 0 / 3 |
| ATN-INT | Interface configuration (administration) | 17 | 77 | 6 / 9 / 2 / 0 / 0 |

The types are proposals from title wording only. The five L2 codes are placeholders; the 169 L3 entries are grouped by 23 functional areas in the map so a reviewer can see the business view, and the Help chapter remains the structural L2 so the catalog follows the source. Per the project's modelling assumption, every L3 is modelled even where Oracle will not be used (for example work orders, which stay in Octave): scope does not decide what is built.

**Not in the first catalog.** Chapters not yet retrieved (Basics, Inspection, Calibration, Project management, Fleet management, Microsoft Project interface, Asset management services, Budgets, Contracts, Call Center, system administrator tasks other than Interface configuration, Reports, GIS, Glossary, Context-sensitive Help). They are known from the table of contents only. I propose to add them as later waves once the first four user chapters are reviewed.

## 2. Source inventory

| Item | Result |
|---|---|
| Publications inventoried (HxGN EAM, Attune EAM, Databridge Pro; Admin & Configuration, Customization & Programming, Installation & Upgrade, Reference Data, Help, Feature Briefs; English) | 338 rows, 13 exact duplicates removed |
| Within the version baseline | 254 include, 80 exclude (older), 4 need review (no version metadata) |
| Retrieved for the proposal | Attune Help 12.4: full table of contents (2,797 entries) and 936 topics from five parts; 45 Feature Briefs (55 maps); Databridge, Databridge Pro, web services guides; 384 web service entity specifications from the tenant host |

Details and the retrieval log are in the source notes.

## 3. Prior discovery and the crosswalk

The existing EAM questionnaire is a draft: 58 questions in 9 sections, prefix `EAM`, **not shown to the business** (confirmed by you), not registered in `discovery.yaml`. The recorded business position is that Octave keeps work orders; Oracle serves maintenance stores, asset links and depreciation (2026-10-03); inventory moves from Octave to Oracle.

The crosswalk compares 24 areas with the Maintenance, Inventory, Procurement, Assets, Payables and other catalogs. In short: 8 areas have an Oracle equivalent that moves or is shared, 5 have one that is not adopted, 5 have none, 3 need a business answer, and 3 are interface candidates. **15 of the 24 rows need a business decision**; the 10 consolidated questions are listed in the crosswalk. The ones that most change the catalog's value are: which system holds the asset record of reference, whether Octave depreciation and invoice voucher entry are used, who owns the item master, whether requisitions and purchase orders move to Oracle, and whether the Databridge general ledger feed is in use.

## 4. Proposed keys

Catalog ID **ATN** (alternatives ATE, AEH). `EAM` cannot be the catalog ID because it is the questionnaire prefix and its process codes (for example `EAM-AST`) would collide with catalog L2 IDs. Application ID and questionnaire prefix stay `EAM` for now. Collision checks and the optional pillar ID are in the proposed-keys document.

## 5. Gaps, confidence and limitations

| Area | Confidence | Why |
|---|---|---|
| Structure of the Help (chapters, tasks) | High | Taken directly from the published table of contents |
| Functional-area grouping | Medium | Rules on titles plus manual corrections; the topic text has not been read in full |
| Task types (process, setup, inquiry, report, concept) | Medium-low | From title wording only |
| Overlap with Oracle catalogs | Medium | From catalog names and structure, not from comparing step flows |
| Databridge general ledger feed | Medium | Read at topic level; whether the company uses it is unknown |
| Interface entity list | Medium-low | The tenant's web service specifications are available, but their release is unconfirmed and the BOD and JSON mapping documents are not public |

Retrieval limitations:
- **Reference Data is not published.** The BOD and JSON mappings, Swagger Entity Reference, Technical Reference and grid.xml are placeholder pages that point to the licensed Octave or Smart Community. They are not cataloged and not inferred.
- **No PDFs.** All sources are HTML topics; screenshots, image tables and attachments were not captured.
- **Tenant host.** `ca1.eam.hxgnsmartcloud.com` is accepted as a source (your decision). It is not yet in `allowed_url_prefixes`; that is a configuration change for after approval.
- The 1,563 search hits in the original brief are topics inside publications and were not enumerated one by one.

## 6. Decisions requested (EAM-09)

1. **Scope:** approve cataloging the Attune Help 12.4 as one catalog with the five L2 chapters above (169 L3 entries), and the later-wave approach for the other chapters.
2. **Catalog ID:** `ATN`, or `ATE` or `AEH`.
3. **Questionnaire prefix:** keep `EAM` for now (my recommendation), or rename to `ATN` at EAM-13.
4. **Pillar and roles:** a pillar ID for Octave (proposed `AMO`) and how Octave roles are held (the shared roles file is Oracle-specific). These can wait until the first wave is reviewed.
5. **Business questions:** which of the 10 crosswalk decisions to take to the Octave owner, and when. They do not block cataloging the Help, but they decide which areas the crosswalk marks as "moves to Oracle".
6. **Next step:** if approved, I propose the waves in EAM-10 as: wave 1 Purchasing management (8 tasks, the smallest chapter, with Oracle Procurement as its counterpart); wave 2 Materials Management; wave 3 Asset Management; wave 4 Work management and Interface configuration. Each wave stops for review before the next.

## 7. What approval does not authorise

It does not authorise changing or registering the questionnaire (EAM-13 is a separate decision), editing configuration (`discovery.yaml`, `pillars.yaml`, `discovery_sources.yaml`), or generating outputs for EAM. Those happen only in an approved wave.
