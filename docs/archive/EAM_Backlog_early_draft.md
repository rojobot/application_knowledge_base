# Octave Attune EAM Review Backlog

**Purpose:** Track the work in [EAM_Plan.md](../EAM_Plan.md) to review and catalog the features and functions represented by the Hexagon documentation search.

**Status key:** `Not started` | `In progress` | `Waiting for approval` | `Done` | `Blocked`

**Working rules**

- Start with read-only review and source inventory. Do not change catalogs, questionnaires, pipeline configuration, or generated outputs before the relevant approval.
- Use the public Hexagon documentation pages when a PDF is unavailable. Record source titles and URLs for web topics; do not invent page references.
- Keep Attune EAM, HxGN EAM, and Databridge Pro sources distinguishable, including their product/version context.
- Preserve existing IDs and recorded decisions. Surface conflicts before proposing changes.
- A task after an approval gate does not begin until the user explicitly approves proceeding.

## Backlog

| ID | Task | Priority | Depends on | Status | Completion evidence |
|---|---|---:|---|---|---|
| EAM-01 | Review existing EAM discovery artifacts, relevant catalogs, `discovery.yaml`, and backlog decisions. Record what is already covered and identify conflicts or missing pieces. | P0 | — | Not started | Prior-discovery findings, including the current status of the EAM questionnaire and whether it has been issued to the business. |
| EAM-02 | Enumerate the search results across pages and capture the distinct publications/topics matching the selected products and categories. Record title, product, version, category, document type, URL, date when available, and PDF/HTML availability. | P0 | — | Not started | Deduplicated source inventory with retrieval date and any result-count or pagination limitations. |
| EAM-03 | Normalize the inventory into product/version groups; identify duplicate topics, older versions, companion material, and results outside the intended scope. | P0 | EAM-02 | Not started | Inventory includes explicit inclusion/exclusion notes and version relationships. |
| EAM-04 | Retrieve and review the relevant source material, preferring official PDFs and otherwise using readable public web pages. Record unavailable, blocked, or incomplete sources without inferring their contents. | P0 | EAM-03 | Not started | Retrieval log and source notes with exact document/topic titles and links. |
| EAM-05 | Map reviewed source topics to functional areas and distinguish processes, inquiries, reports, reference data, administration/configuration, customization/programming, installation/upgrade, and integrations where supported by the sources. | P1 | EAM-04 | Not started | Source-to-functional-area map with citations and unresolved classification questions. |
| EAM-06 | Crosswalk the source map against existing Maintenance, Inventory, Procurement, asset, and EAM discovery artifacts. Identify overlaps, potential gaps, and relevance judgments separately from vendor-documented facts. | P1 | EAM-01, EAM-05 | Not started | Crosswalk that names affected existing catalog/question IDs and flags items needing a business decision. |
| EAM-07 | Resolve a unique catalog ID and any product/system/navigation keys against existing catalog IDs, questionnaire prefixes, and shared role/taxonomy conventions. | P1 | EAM-01, EAM-06 | Not started | Proposed keys with collision checks and rationale; no IDs are changed. |
| EAM-08 | Prepare the read-only Stop 1 proposal: resolved product/version scope, source inventory, prior-discovery findings, proposed catalog structure and ID, gaps, confidence, and retrieval limitations. | P1 | EAM-02, EAM-03, EAM-04, EAM-06, EAM-07 | Not started | Complete proposal for user review; no implementation files changed. |
| EAM-09 | Obtain user corrections and explicit approval of the Stop 1 scope and proposed next step. | P0 | EAM-08 | Waiting for approval | Recorded decision identifying approved scope and whether to proceed. |
| EAM-10 | If approved, propose cataloging waves of one to three source chapters or functional areas, with scope, source set, and acceptance checks for each wave. | P1 | EAM-09 | Blocked | Wave proposal reviewed and approved before catalog authoring starts. |
| EAM-11 | For each approved wave, add or update only the agreed catalog source data, preserving source citations, existing IDs, statuses, and project conventions. Stop after each wave for review. | P1 | EAM-10 | Blocked | Approved wave deliverable and review checkpoint; repeat only for individually approved waves. |
| EAM-12 | Run the applicable catalog checks and generation/coverage checks for each approved wave; report actual results and any limitations. | P1 | EAM-11 | Blocked | Validation output and resolved or explicitly accepted failures for that wave. |
| EAM-13 | Reconcile the existing EAM questionnaire with approved catalog coverage only after confirming whether it has been shown to the business and receiving approval for any questionnaire/workflow changes. | P2 | EAM-01, EAM-06, EAM-09 | Blocked | Decision on questionnaire treatment; if approved, a traceable question-to-catalog crosswalk that preserves frozen IDs and wording where required. |

## Approval gates

1. **Stop 1:** Review EAM-08 and correct scope/source assumptions. Do not start EAM-10 until the user explicitly approves proceeding.
2. **Each wave:** Obtain approval for the wave scope before EAM-11. Stop and report results after that wave; do not roll into the next wave without approval.
3. **Questionnaire changes:** EAM-13 is a separate decision. Approval to review/categorize vendor documentation does not itself authorize changing or registering the questionnaire.

## Scope boundary

This backlog covers the read-only discovery, source review, crosswalk, and the gated cataloging/validation described in [EAM_Plan.md](../EAM_Plan.md). It does not authorize broad generation, questionnaire registration, test-script creation, or edits to unrelated project outputs.
