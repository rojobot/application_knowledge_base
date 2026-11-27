---
name: extract-guide-section
description: Extract the source text for one catalog L3 process (or a whole area) from its Oracle guide PDF, mapping printed page numbers to PDF pages. Use before drafting L4 flows or reviewing a flow against its source.
---

# Extract guide section

Catalog `page` values are PRINTED pages. The PDF page index is different (front matter shifts it), so map before slicing.

## Steps

1. Read the catalog (`data/collected/catalog/<id>.yaml`): `guide.source_file` (in `data/collected/source/oracle_pdf/`) and the L3's `page`. A step may cite a `ref` to another document instead. Refs carry their own `title`, `url` and sometimes a file in `source/oracle_pdf/` or `source/oracle_web/`. Use that file for such steps.
2. Build the printed to PDF page map once per PDF and cache it in the scratchpad as JSON:
   - extract each page's text with `pypdf` (`PYTHONIOENCODING=utf-8` on Windows);
   - the printed number is the lone integer line at the start or end of the page (footer or header number). Pages without one, such as front matter, are unmapped;
   - sanity check: the mapped numbers should increase, so report any break.
3. Choose the slice for an L3: from its `page` to the page of the next L3 in the same guide order (or the next L2 start). Include the last page, because the next section often starts partway down it. State that boundary in the output.
4. Save the slice text in the scratchpad (never the repo), named `<L3 id>.txt`. For an area, write one file per L3 plus an index of IDs, titles and printed page ranges.
5. Strip running headers and footers (product name, `Chapter N`, chapter title, guide title). Keep numbered steps, bullets, notes, tables and tips, because the flow comes from these.
6. Report the slice path, printed page range, PDF page range, character count, and any warnings (map breaks, an L3 with no `page`, a slice longer than about 40 pages).

## Notes

- A section the guide describes only as a feature list is still extracted. Whatever it contains is what `add-process-to-catalog` models (see "Modelling assumptions").
- Tables of field definitions often follow the steps. Keep them; they mark decisions and prerequisites.
- Do not guess pages. If the map fails for a PDF, say so and stop for that guide.
