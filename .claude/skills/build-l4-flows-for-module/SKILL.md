---
name: build-l4-flows-for-module
description: Build L4 step flows for the skeleton L3 processes of one module, area by area, with source extraction, validation and an optional one-subagent-per-area split. Use when asked to build, expand or complete L4 for a module such as REC, CMP, BEN, ABS or TLB.
---

# Build L4 flows for a module

Batch driver. Per-process rules come from `add-process-to-catalog`, source text from `extract-guide-section`, and counts from `l4-coverage-report`.

## Ground rules

- Every module in every pillar is built for the business. Do not skip a module or row because of scope or `relevance` (see "Modelling assumptions" in `local/README.md`).
- Build only `process`, `inquiry` and `report` L3 rows without `steps`. Leave `reference` rows (setup tables, field lists, security references) without steps and say so.
- Model what the source gives. If a section is not a complete business process, build the supported steps, end honestly, and note the gap. Never invent steps, and never pad a feature list into a fake process.
- Every step has `page` or `ref`. IDs are frozen: L4 IDs are `Snn` and `Enn` inside their L3, and existing IDs never change.
- New flows are `status: l4-draft`. Add `relevance: review` with a note only when the source flags a release, country or configuration condition. Never mark `reviewed`.

## Steps

1. Apply the `l4-coverage-report` logic for the module to get the buildable list. State the count and the areas.
2. Copy the catalog to the scratchpad as a backup before editing.
3. Work area by area. For each area:
   1. Extract the area's sections with `extract-guide-section`.
   2. For each buildable L3, draft `steps` in the catalog's style (read two neighbouring flows from a built module such as `ghr.yaml`, `pyc.yaml` or `c2c.yaml` first). Lanes and `primary_role` must exist in `data/collected/roles/oracle_roles.yaml`.
   3. Insert the steps into the catalog, set `status: l4-draft`, and parse the YAML.
   4. From `local/generator` run `python rexflow.py --catalog ../../data/collected/catalog/<id>.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check` and fix errors before the next area.
4. Optional split for a large module: one subagent per area, each given the area's extracted text and these rules, writing a YAML fragment of `steps` keyed by L3 ID into the scratchpad. The main session merges the fragments into the catalog one area at a time (a single writer, no concurrent edits) and runs `--check`. Subagents must not edit the catalog.
5. Preserve the catalog's line endings. Write with `newline=''`.
6. When every area passes `--check`, hand off to `regenerate-module-outputs`, and list the new processes for `questionnaire-for-process`.

## When other agents are working too

Follow "Working with multiple agents" in `docs/sprints/L4_Build_Backlog.md`. In short:
- Take work only through a claim: `run_l4_task.py` does it for you, or call `l4_coord.claim(task_id, "<your agent name>")` and `l4_coord.release(...)` yourself. Skip any task someone else holds.
- Write progress with `l4_coord.write_state(task_id, {...})`, one file per task. Never edit the shared task list or another agent's state.
- Never edit a catalog by hand. Write a fragment and merge it with `merge_l4_fragment.py`, which locks the catalog while it writes.
- Work whole modules from the agent plan (`python l4_coord.py plan --agents N`), not scattered tasks, so you rarely wait on another agent's catalog lock.

## Report

For each area: L3 built, L3 left as reference, flows with noted gaps, step totals, and anything needing a human decision. Say that all new flows are draft and unreviewed. Offer `review-l4-flow` on a sample.

## Notes

- Do not edit the viewer flags or run `l4_scope_audit.py --apply`.
- A draft must be reproducible from the cited page. If a step cannot be tied to a page or ref, remove it.
