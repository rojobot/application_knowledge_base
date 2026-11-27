# Plan: Review and Catalog Octave Attune EAM Documentation

## Draft PRD

### Problem

The supplied Hexagon search page is a broad set of documentation results, not a single guide. It showed 1,563 results in the browser. The visible results span different document types, products, and versions—for example Attune EAM, HxGN EAM, and Databridge Pro, with results including upload/import utilities, barcoding, mappings, API references, and administration material. Treating every result as one guide would mix distinct product scopes and duplicate topics.

### Success criteria

- Produce a source inventory of relevant documents and topics, with product, version, category, source URL, available format, and retrieval date recorded.
- Propose a traceable catalog structure for the in-scope features and functions, distinguishing documented capability from business relevance or assumptions.
- Identify overlaps with existing discovery work and questionnaire content before proposing new or changed catalog entries.
- Use public HTML pages when a PDF is unavailable; record inaccessible or incomplete material as a limitation rather than filling gaps by inference.

### Scope

- Start with the products and categories selected in the [Hexagon documentation search](https://docs.hexagonppm.com/search/all?query=Octave+Attune+EAM&value-filters=PPMCategory_custom~%2522Administration+%2526+Configuration%2522_%2522Customization+%2526+Programming%2522_%2522Installation+%2526+Upgrade%2522_%2522Reference+Data%2522*PPMProduct~%2522Attune+EAM%2522_%2522Databridge+Pro%2522_%2522HxGN+EAM%2522&content-lang=en-US): Attune EAM, Databridge Pro, and HxGN EAM; Administration & Configuration, Customization & Programming, Installation & Upgrade, and Reference Data.
- Review and catalog documented functions, processes, and reference material within that boundary.
- Compare findings with existing Maintenance, Inventory, Procurement, and EAM discovery artifacts.

### Out of scope for the initial pass

- Treating all 1,563 search hits as distinct features or processes.
- Assuming HxGN EAM, Attune EAM, and Databridge Pro materials describe interchangeable capabilities.
- Making catalog, questionnaire, pipeline, or generated-output changes before the proposed scope and first source inventory are reviewed.

### Constraints

- Use public sources only. Prefer an official PDF when available; otherwise use readable documentation pages.
- Every cataloged item must point to its source. For HTML sources, preserve the topic title and URL; do not invent PDF page numbers.
- Keep existing IDs, decisions, and generated-output rules intact.

## Execution plan

1. **Check existing discovery first.** Review the relevant catalogs, questionnaire, workflow registration, and backlog before proposing new work. The workspace already has an EAM meeting questionnaire, including rendered editions, while the backlog describes it as not registered in `discovery.yaml`. Check whether it has been issued to the business before recommending questionnaire edits or ID changes. Relevant starting points: [README.md](./README.md), [eam_questions.yaml](./questionnaires/eam_questions.yaml), and [discovery.yaml](./discovery.yaml).

2. **Inventory the search results.** Enumerate result pages and normalize results into distinct publications and topics. Record title, product, version, category, document type, URL, date, and whether a PDF is available. Separate current Attune documentation from HxGN/legacy material and Databridge Pro material; identify duplicates, version variants, and companion documents.

3. **Build a source map.** For each relevant publication, inspect its contents or topic structure and group topics by functional area. Use PDFs where available; otherwise read the web topics and cite their exact titles and URLs. Flag missing, blocked, or version-uncertain sources.

4. **Propose the catalog structure.** Map source material into the project's existing hierarchy—guide/product, chapter or functional area, feature/process, and detailed steps where the source supports them. Classify entries as process, inquiry, report, or reference where appropriate. Keep administrative setup, installation, customization, integrations, and end-user functions distinguishable.

5. **Crosswalk with business discovery.** Compare proposed entries with existing Maintenance, Inventory, Procurement, and asset-related catalogs and questions. Identify duplicates, uncovered processes, and possible overlaps, but do not silently change existing content. Flag relevance to this business as a judgment, separate from what Hexagon documents.

6. **Present a Stop 1 proposal.** Show the resolved product/version scope, source inventory, prior-discovery findings, proposed catalog ID and structure, gaps, confidence, and retrieval limitations. Resolve the catalog ID against existing IDs and the EAM questionnaire prefix before choosing it; the current EAM prefix may make a same-ID catalog invalid under the prompt's conventions. Ask for approval or corrections before building.

7. **After approval, work in small waves.** Propose waves of one to three source chapters or functional areas. For each approved wave, catalog only supported detail, preserve source citations, and stop for review before starting the next wave.

8. **Validate only the approved deliverables.** Run the repository's catalog checks and relevant generation/coverage checks for the work performed. Do not regenerate unrelated outputs or register the questionnaire in the discovery workflow without an explicit scope decision.

## Immediate recommendation

Proceed first with the **read-only prior-discovery check and source inventory**. The search page is a useful discovery entry point, but its large result count and mixed products/versions make it unsuitable as a direct catalog source without filtering, deduplication, and scope confirmation.
