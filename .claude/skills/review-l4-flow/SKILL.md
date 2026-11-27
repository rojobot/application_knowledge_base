---
name: review-l4-flow
description: Check a drafted L4 flow (or a sample from a module) against its source guide text and the catalog rules, and report findings. Use when asked to review, QA or sample-check L4 flows, or to prepare a review plan for l4-draft processes.
---

# Review an L4 flow

Read-only. Reports findings. Does not edit the catalog or change `status` unless the user asks.

## Steps

1. Get the flow: the L3 entry from `data/collected/catalog/<id>.yaml`. For a module review, sample: all processes if there are 10 or fewer, otherwise the largest 3, the smallest 3, and 4 more spread across areas. Say how the sample was chosen.
2. Get the source with `extract-guide-section` for the L3's page range (and any `ref` file a step cites).
3. Check the structure (`rexflow.py --check` covers most of it):
   - one start event and at least one end event; every step reachable; no dead ends;
   - every exclusive gateway has labelled branches, and each label matches an option in the source;
   - every `next` target exists, and there are no orphan steps;
   - lanes fit who does each step (human, system, external);
   - `page` or `ref` is present on every step.
4. Check against the source, step by step:
   - the cited page contains the described action or decision;
   - nothing is invented: anything not in the cited text is flagged as unsupported;
   - nothing material is missing: prerequisites, approvals, error paths, notes and tips that change the flow;
   - a section that is not a complete process is modelled as far as the source goes, with the gap stated in `notes` (see "Modelling assumptions"), and not padded.
5. Rate the flow: **sound**, **minor fixes** (wording, a missing page, a label) or **rework** (invented steps, missing branches, wrong order). List every finding with the step ID and cited page.
6. Present a table (process, rating, findings) and the exact fixes proposed. Offer to apply them under the `add-process-to-catalog` rules.

## Review plan mode

When asked for a review plan (as for the GHR flows in HCM-04): group the `l4-draft` flows by area, give each area the checklist from steps 3 and 4, and propose a tracking sheet with columns process ID, area, reviewer, rating, change notes and reviewed date. Do not create the sheet unless asked.

## Notes

- Never set `status: reviewed`. That needs a human reviewer's confirmation.
- A clean automated review is not business validation. Say so.
