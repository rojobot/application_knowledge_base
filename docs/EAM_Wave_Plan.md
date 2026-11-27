# Octave Attune EAM: Cataloging Wave Plan (EAM-10)

Prepared 2026-10-13. A proposal only. Nothing in the catalogs, questionnaires, configuration or outputs has been changed. Each wave needs your approval before EAM-11 starts, and stops for review afterwards.

## Decisions recorded (2026-10-13)

| Decision | Answer |
|---|---|
| Stop 1 scope (EAM-09) | Approved: Attune EAM Help 12.4 as one catalog with five L2 chapters (169 L3), later waves for other chapters |
| Catalog ID format | Application prefix: **ATN-EAM**. Process IDs follow as `ATN-EAM-<area>-NN`. Existing Oracle IDs are not renamed by this decision; see DGM-09 |
| Questionnaire prefix | Rename to match the catalog, at EAM-13 (nothing has been issued). Needs approval at EAM-13 and an `id_map` entry for the 58 question IDs |
| Pillar, roles, business questions | Not yet decided; not needed for wave 1 |

**Open point for wave 1.** The ID format `ATN-EAM` makes L2 IDs three-part (`ATN-EAM-PUR`), and the tooling expects `<GUIDE>-<AREA>`. Before wave 1 is authored I need to confirm that the generators, validators and viewer accept a guide ID containing a hyphen (DGM-09). If they do not, wave 1 first needs that tooling change or a different format such as `EAMATN`. This is the first acceptance check below.

## Waves

| Wave | Scope | L3 | Source | Why this order |
|---|---|---:|---|---|
| 0 | Skeleton: new catalog `ATN-EAM` with L1 and the five L2 chapters, registered nowhere else. Includes the ID-format check above | 0 | Attune Help 12.4 contents | Proves the ID format with no process content at risk |
| 1 | Purchasing management (`ATN-EAM-PUR`) | 8 (4 process, 3 setup, 1 inquiry) | Attune Help 12.4 Purchasing topics (64); HxGN Help 12.3 only where Attune is thin; Swagger 12.2.1 Purchase Order and Invoice Voucher entities as field evidence | Smallest chapter; Oracle Procurement is its counterpart; the EAM Procurement hand-over case (DGM-06) lives here |
| 2 | Materials Management (`ATN-EAM-MAT`) **built 2026-10-14, awaiting review** | 35 | Attune Help 12.4 (184 topics); Swagger Part, Store, Requisition, PO Receipt, Store-to-Store entities | Largest overlap with Oracle Inventory (decision: inventory moves to Oracle) |
| 3 | Asset Management (`ATN-EAM-AST`) **built 2026-10-15, awaiting review** | 70 | Attune Help 12.4 (252 topics); Swagger Asset, Department, Position, System | Largest chapter; depreciation overlap with Oracle Assets needs the business answer first |
| 4 | Work management (`ATN-EAM-WRK`) and Interface configuration (`ATN-EAM-INT`) **built 2026-10-15, awaiting review** | 39 + 17 | Attune Help 12.4 (349 + 77 topics); Swagger Work Order entities | Work orders stay in Octave; most L4 content |
| 5 | Call Center, Project management, Inspection management, Calibration management, Fleet management, Microsoft Project interface, Asset management services, Budgets, Contracts (`ATN-EAM-CLC`, `-PRJ`, `-INS`, `-CAL`, `-FLT`, `-MSP`, `-ASV`, `-BUD`, `-CTR`, `-BAS`) **built 2026-10-15 on user approval of the later chapters, awaiting review** | 66 | Attune Help 12.4, retrieved 2026-10-15 | Named in the plan as the "later" chapters; Asset management services, Microsoft Project interface and Basics were the "and others", Basics (`ATN-EAM-BAS`, 11 L3, added the same day because test scripts use it) |
| Later | System administrator chapters other than Interface configuration, reports books, GIS, context help, glossary | - | Retrieve first | Not approved |

## Acceptance checks for every wave

1. Every L3 and L4 entry carries the topic title and URL; no invented page numbers; user-supplied Swagger content cites PDF page numbers.
2. Types (process, setup, inquiry, report, concept) are confirmed from topic text, not title wording alone; the Medium-low confidence in Stop 1 is resolved for that wave.
3. Existing IDs, statuses and other catalogs are untouched; the repository's catalog validation passes for the new catalog.
4. L4 flows only where the text supports them (project assumption: model what the source gives), drafted with status `l4-draft`.
5. Coverage report for the wave (`l4-coverage-report`), and the real results of the checks reported, including failures.
6. Nothing generated for EAM and nothing registered in `discovery.yaml`, `pillars.yaml` or `discovery_sources.yaml` unless the wave approval names it. The tenant host `ca1.eam.hxgnsmartcloud.com` is added to `allowed_url_prefixes` only if the wave needs it.

## Approval requested

Approve wave 0 and wave 1 together? They are the smallest change and test the ID format. If not, say which wave to start with or what to change.
