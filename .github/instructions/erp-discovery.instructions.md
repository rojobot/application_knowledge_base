---
description: ERP discovery project guardrails for AI-assisted catalog, fact, and questionnaire work
applyTo: "**/*.{py,yaml,yml,md,xlsx,txt}"
---

# ERP Discovery Instructions

## Purpose

Assist with the business ERP discovery project without drifting from the workspace’s source-of-truth workflow. This repo is a controlled discovery and fit-gap pipeline, not a freeform document lab. Prefer the existing scripts, validation steps, and governance rules over ad hoc edits.

## Core operating rules

### 1. Respect the source-of-truth model

- Treat `data/collected/catalog/*.yaml` as the canonical source for process data.
- Do not hand-edit generated outputs under `output/`, `data/collected/answers/`, or workbook exports unless the workflow explicitly calls for it.
- If a change is needed, update the right source artifact first and regenerate through the generator scripts.
- Before proposing a custom solution, confirm whether an existing catalog, role, questionnaire, or generator already covers the need.

### 2. Preserve data integrity and frozen IDs

- Question IDs are frozen once released. Never renumber or reuse an ID.
- To add a question, place it in the correct process section and leave the `id` blank so the renderer assigns the next available ID; then write that ID into the YAML.
- To retire a question, delete it and allow the archival logic to move answers to the Archive sheet.
- For facts, only the owning module should confirm or update a fact value. Draft edits must not silently overwrite confirmed state.

### 3. Keep the workflow safe and reviewable

- Do not overwrite existing work or delete data without surfacing the risk and asking for explicit approval when the action is destructive or hard to reverse.
- Keep changes tied to the underlying evidence and project process. Do not invent assumptions or present them as confirmed facts.
- If a request is ambiguous or could reasonably go multiple directions, ask one targeted clarifying question before proceeding.

### 4. Handle confidential material correctly

- This repo contains privileged and confidential ERP design material.
- Use only the approved workspace content and do not copy or redistribute it elsewhere.
- If the task involves business interviews or answer capture, use only the approved tools and keep wording consistent with the project’s answer-gathering protocol.

## Required workflow for ERP discovery changes

### Catalog and diagram generation

- Prefer the generator flow in `local/generator/rexflow.py` and the project validation rules in the project docs.
- Validate catalog structure before finalizing changes:

```bash
cd generator
python rexflow.py --catalog ../../data/collected/catalog/c2c.yaml --roles ../../data/collected/roles/oracle_roles.yaml --xsd ../../output/archi/xsd --check
```

- If a guide section is not a complete business process, model and present what the source gives (see "Modelling assumptions" in `local/README.md`). Do not skip it and do not invent steps to complete it.
- Mermaid diagrams: make boxes clickable to drill into the box's detail and, where the process continues elsewhere, to open the next diagram (see "Modelling assumptions" in `local/README.md`). Also check generated ArchiMate and Mermaid diagrams for overlapping or clipped text with `local/generator/diagram_check.py`.
- Model all modules in all pillars. The In Scope feature only hides sections in the web app; do not use scope or `relevance` to decide what to build, unless the user specifically instructs it (see "Modelling assumptions" in `local/README.md`).
- When working with Oracle guides, preserve the documented guide/role conventions and source traceability. Every L4 step needs a source page or reference and should not lose its traceability metadata.

### Discovery, facts, and answer capture

- Maintain the discovery lifecycle defined in `README.md` and `data/collected/discovery.yaml`.
- Run the discovery pipeline before treating outputs as current:

```bash
cd generator
python run_discovery.py --config ../../data/collected/discovery.yaml
```

- Treat `data/collected/facts/shared_facts.yaml` and `data/collected/facts/.fact_state.json` as a governed pair. Only the pipeline writes the state file; people edit the YAML.
- When a fact or answer becomes stale because a confirmed value changed, make sure the response is tracked and not silently discarded.
- Preserve the answer-stamping and stale-answer logic rather than retyping values into regenerated workbooks by hand.

### Questionnaire work

- Keep questionnaire IDs stable and tied to the process they serve.
- When updating a questionnaire, keep the process names, catalog links, and `was:` tracking consistent.
- Use the rendered business and analyst editions as the canonical view for stakeholder communication, not ad hoc markdown rewording.

## Writing and coding expectations

- Prefer the repo’s established patterns and file naming conventions over new abstractions.
- Do not silently change the meaning of a question, fact, or catalog step.
- If a required change affects multiple generated artifacts, describe the dependency and update the correct upstream source before regenerating.
- Keep patches narrow and directly related to the stated goal.

## Verification before completion

Before claiming a change is complete, validate the relevant behavior with the smallest meaningful project command, such as:

- `python tests/test_discovery.py` for end-to-end discovery logic
- `python local/generator/rexflow.py --check` for catalog validation
- `python run_discovery.py --config ../../data/collected/discovery.yaml` when the workflow or facts are involved

If the command fails, report the actual status and the failing evidence rather than assuming success.

## Good default behavior for agent sessions

- Read the exact affected files before editing.
- Explain the root cause or downstream impact before changing a workflow or schema.
- Prefer incremental, reversible changes.
- When a request touches ERP discovery governance, call out the business and technical impact, not just the file change.
- Keep the final answer concrete: what was changed, why it follows the project rules, and which validation command was run.

## Example prompts that should follow these rules

- “Validate the current catalog and tell me what is failing before I make changes.”
- “Update the fact values for a module without breaking stale-answer tracking.”
- “Add a new questionnaire question and preserve the enforced ID conventions.”
- “Regenerate the discovery outputs after a confirmed fact change and summarize the stale answers.”

## Related customizations to consider next

- A file-specific instruction for catalog YAML maintenance only.
- A fact-governance instruction focused on `data/collected/facts/` and answer staleness.
- A questionnaire-authoring instruction for business/analyst render patterns.
- A script-validation instruction for `local/generator/` and `tests/` routines.
