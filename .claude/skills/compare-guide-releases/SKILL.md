---
name: compare-guide-releases
description: Compare the latest Oracle guide PDF with prior releases and check which differences the catalog does not cover. Use when asked to find missing process content, compare 26D with 26C or 26B, or check a catalog against a new release.
---

# Compare guide releases

Finds substantive changes between releases of one guide and checks each against `data/collected/catalog/<id>.yaml`.

## Steps

1. Locate the PDFs in `data/collected/source/oracle_pdf/` (MANIFEST.md lists release, part number and file). Run `refresh-module-sources` first if a prior release is missing.
2. Extract text per page with `pypdf` into the scratchpad, never into the repo. Run Python with `PYTHONIOENCODING=utf-8` on Windows.
3. Normalize before diffing: drop blank lines, TOC dot-leader lines, bare page numbers and running headers (product name, `Chapter N`, chapter name, guide title, release and part number). Treat `program`/`programs` as `process`.
4. Diff adjacent releases with `difflib.SequenceMatcher(autojunk=False)` (latest vs previous, previous vs the one before). Show only changes longer than about 160 characters. The raw diff is mostly noise from moved running headers.
5. Classify each change: new feature or process, changed procedure, removed content, or rename/wording only. Ignore the last kind.
6. For each real change, grep the catalog for distinctive terms (feature names, lookup codes, process names). Report covered, partly covered or missing.
7. Get the latest-release printed page number for each missing item: find the PDF page index, then read the printed number from the page text (it differs from the index).
8. Present a table: change, release it appeared in, printed page, catalog status, relevance (for example country-specific).

## Notes

- Existing catalog pages are often based on an older release. New entries use latest-release pages. Say so.
- Do not edit the catalog here. Hand the gap list to `add-process-to-catalog`.
