---
name: l4-coverage-report
description: Report L3 and L4 counts per module and pillar, with status and node_type breakdowns and a ranked queue of processes still needing L4 flows. Use when asked how much L4 exists, what is left to build, or to size backlog items.
---

# L4 coverage report

Counts only. Writes nothing to the repo.

## Steps

1. Read the module list per pillar from `data/collected/applications.yaml` (`applications[].pillars[].modules`). Read each `data/collected/catalog/<id>.yaml` (lowercase file name). Skip a module whose catalog is missing and list it.
2. For each module count:
   - L3 total, and L3 with non-empty `steps`
   - L4 step total
   - `status` counts (`skeleton`, `l4-draft`, `reviewed`, missing)
   - `node_type` counts (`process`, `inquiry`, `report`, `reference`)
   - **buildable remaining** = L3 whose `node_type` is `process`, `inquiry` or `report` and which have no `steps`. `reference` rows (setup tables, field lists, security references) are not business processes and are not counted as buildable.
3. Present a table per pillar, then a pillar total, then a ranked queue (smallest buildable remaining first, so small modules finish quickly) with the primary guide and page count if known from `source/oracle_pdf/MANIFEST.md`.
4. L3 rows with `relevance: review` are still counted, because every module and process is shown to the business (see "Modelling assumptions" in `local/README.md`).

## Do not

- Do not run `local/generator/l4_scope_audit.py --apply`. It marks processes without L4 as out of scope in the viewer flags, which this project does not do unless the user specifically asks. Its read-only output is not needed here.
- Do not change `status`, `relevance` or any viewer flag.

## Report

Lead with the totals and the largest gaps. Mention modules with no catalog. Keep the table compact.
