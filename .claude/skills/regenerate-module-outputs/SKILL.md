---
name: regenerate-module-outputs
description: Regenerate the outputs for one module (diagrams, review document, fit-gap workbook, ArchiMate, answer workbooks) with validation. Use when asked to regenerate output or the ArchiMate file for a module such as Oracle C2C.
---

# Regenerate module outputs

Work from `local/generator`. Use the module's own catalog and `data/collected/roles/oracle_roles.yaml`.

## Which command makes what

| Want | Command |
|---|---|
| BPMN, VSDX, review document, fit-gap workbook | `python rexflow.py --catalog ../../data/collected/catalog/<id>.yaml --roles ../../data/collected/roles/oracle_roles.yaml` |
| ArchiMate only, validated | same command plus `--formats archimate --xsd ../../dist/web/output/archi/xsd --archi-rules ../../dist/web/output/archi/xsd/archi-5.7` |
| Questionnaires, answer workbooks, fit-gap with linked answers, context packs | `run_discovery.py --config ...` (see below) |
| Every Oracle ERP module | `powershell -File local\generator\regenerate_oracle_erp.ps1` |

Outputs land in `dist/web/output/by_application/<APP>/<PILLAR>/<ID>/`. ArchiMate goes in `dist/web/output/archimate/<APP>_<PILLAR>_<ID>_archimate.xml`.

## Steps

1. Run `rexflow.py ... --check`. Stop on errors.
2. Run the generation command. For a full regenerate add `--xsd ../../dist/web/output/archi/xsd --archi-rules ../../dist/web/output/archi/xsd/archi-5.7`. Confirm `archi 5.7 OK ... (0 errors, 0 warnings)` and `schema OK`.
3. For answer and questionnaire outputs, `run_discovery.py` has no module filter. To scope it, write a temporary config in `data/collected/` (relative paths resolve from its location). Keep only the module's `catalogs:` entry and its questionnaire `modules:` prefix, and set `report:` to a separate file so `answers/run_report.md` is not overwritten. Run it, then delete the temp config.
   - A scoped run prints "policy register references unknown process" lines for catalogs left out. That is expected, not a failure of the module.
   - It also rebuilds the shared questionnaire workbook and policy register, and keeps typed answers (the previous fit-gap workbook goes to `.backup`).
4. Check results with `ls -la --time-style=full-iso` and grep the new process IDs in the ArchiMate file.
5. Run `python -m pytest tests -q` in `local/` when generator code or catalog structure changed.
6. Report what was written, the validation results, and anything not opened or imported (diagrams are not opened in a modeller).

## Notes

- Hand-tidied BPMN is overwritten on regeneration.
- Other modules' fit-gap files can change from test runs. Say so rather than attributing them to a scoped run.
