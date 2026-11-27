---
name: questionnaire-for-process
description: Add questions for catalog processes that have none and render the business and analyst editions. Use when processes are uncovered by questions, new processes were added, or a questionnaire needs updating.
---

# Questionnaire for a process

## Steps

1. Find uncovered processes. `run_discovery.py` prints `<GUIDE>: n/m processes covered by at least one question`. Compare the catalog's process IDs with the `*Catalog:*` links in the question YAML (`data/collected/questionnaires/<prefix>_questions.yaml`; C2C maps to RCV plus shared files).
2. Read the existing questions first. Match their ID scheme, type, `was:` tracking and catalog link style. Question IDs are stable and tied to the process they serve. Never renumber, and never change the meaning of an existing question.
3. For each uncovered process, ask what the steps and notes raise: decisions, approvals, volumes, current-state system, exceptions, and any gap recorded in `notes` or `relevance_note`. For partial flows (see "Modelling assumptions" in `local/README.md`), include a question that asks the business to supply the missing part.
4. Facts that hold across questions belong in `data/collected/facts/shared_facts.yaml`, not repeated per question.
5. Render from `local/generator`:
   `python render_questionnaire.py ../../data/collected/questionnaires/<prefix>_questions.yaml --out ../../data/collected/questionnaires`
   The business edition holds questions only. The analyst edition adds catalog links and notes.
6. Rebuild answer workbooks with the scoped `run_discovery.py` flow in `regenerate-module-outputs`. Typed answers are kept and stale ones are flagged.
7. Confirm the coverage line rose, and run `python -m pytest tests -q` from `local/`.

## Notes

- Use the rendered editions for stakeholder communication, not hand-rewritten markdown.
- Do not edit a workbook someone may have open. Edit the YAML and regenerate.
