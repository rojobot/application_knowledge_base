---
name: add-process-to-catalog
description: Add or extend an L3 process and its L4 step flow in a catalog YAML from guide text, following the catalog rules and the "model what the source gives" assumption. Use when adding processes, step flows or changes found in a new guide release.
---

# Add a process to a catalog

Edit only `data/collected/catalog/<id>.yaml`. It is the single source of truth and every output is generated from it.

## Before editing

1. Read the guide text for the section from the PDF page, not from memory. Read neighbouring catalog entries for style, lane keys and ID order.
2. Read "Catalog schema" and "Modelling assumptions" in `local/README.md`.

## Rules

- IDs are frozen. New L3 IDs continue the area's sequence (for example `C2C-CSH-10`). Never renumber or reuse an ID. L4 step IDs are `Snn` and `Enn` inside their L3.
- Every L4 step needs `page` (printed page in the source PDF) or `ref` (a key in `refs`).
- Lanes and `primary_role` must exist in `data/collected/roles/oracle_roles.yaml`. Add new roles there, not in the catalog.
- Exclusive gateways need a label on every branch. Every `next` target must exist.
- If the source is not a complete business process, model what it gives. End at the last supported step, or use an end event whose note says the source does not state the outcome. Say what is missing in `notes` or `relevance_note`. Never invent steps.
- New or release-specific content: `status: l4-draft`, and `relevance: review` with a `relevance_note` (for example "New in 26D, applies only to Japan"). Use `reviewed` only after a human review.
- Do not silently change the meaning of an existing step. Say what changed.

## After editing

1. Parse: `python -c "import yaml;yaml.safe_load(open('<catalog>',encoding='utf8'))"`.
2. From `local/generator`: `python rexflow.py --catalog ../../data/collected/catalog/<id>.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`. Fix every error before generating.
3. Preserve line endings when editing with Python.
4. Hand off to `regenerate-module-outputs`. List the new processes so `questionnaire-for-process` can add questions.
5. `python local/viewer/server.py --check` reports Configuration & Support. A new setup, configuration or support task appears in that group on the next check. Do not edit a catalog to place it there.
