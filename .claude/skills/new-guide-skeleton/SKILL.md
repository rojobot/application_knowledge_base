---
name: new-guide-skeleton
description: Add a new Oracle guide to the project: build the L1-L3 catalog skeleton from the PDF outline and register it in discovery config, sources and pillars. Use when onboarding a new module or guide.
---

# New guide skeleton

Follows "Adding a new guide" in `local/README.md`.

## Steps

1. Put the PDF in `data/collected/source/oracle_pdf/` and add a row to its `MANIFEST.md` (file, part number, release, pages, source URL).
2. Add a spec to `SPECS` in `local/generator/build_guide_skeleton.py` (name, product, default role, extras). Pick a new 3-letter ID that is not in `data/collected/catalog/` and not reserved in the `discovery.yaml` comments.
3. From `local/generator`: `python build_guide_skeleton.py --out ../../data/collected/catalog --only <ID>`. The output is L1 to L3 only, `skeleton` status, with printed pages taken from the PDF outline.
4. If the PDF has no usable outline, copy `catalog/c2c.yaml`, set the `guide:` block, and build L2/L3 by hand from the chapters, recording the printed page for each.
5. Reuse role keys from `data/collected/roles/oracle_roles.yaml`. Add new roles there.
6. Register the module:
   - `data/collected/discovery.yaml`: a `catalogs:` entry with `fit_gap:` at `../../dist/web/output/by_application/OFC/<PILLAR>/<ID>/<PILLAR>_<ID>_fit_gap.xlsx`.
   - `data/collected/discovery_sources.yaml`: a `modules.<id>` block with aliases, `catalog:` and materials (use `refresh-module-sources`).
   - `data/collected/applications.yaml`: pillar membership, which sets the output file prefix.
   - `run_all_oracle_discovery.py` reads `discovery_sources.yaml`, so the new module is included on the next full or filtered run. There is no separate module list to edit.
7. Validate with `rexflow.py ... --check`, then generate (`regenerate-module-outputs`).
8. Add L4 flows one L3 at a time with `add-process-to-catalog`.

## Notes

- Skeletons are not complete processes. Keep `status: skeleton` until steps exist.
- Questionnaire modules are registered separately under `modules:` in `discovery.yaml` and need their question YAML to exist first.
