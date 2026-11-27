---
name: generate-outputs
description: >-
  Generates the fit-gap workbook, BPMN, Visio, Mermaid review, and ArchiMate
  files for one application and module from its catalog. Accepts --fitgap,
  --visio, and --archimate, alone or together. Use when explicitly asked to
  produce, generate, or regenerate outputs for an application and module.
disable-model-invocation: true
---

# Generate Outputs

Produce one module's generated artifacts from its catalog. The catalog is the
source of truth. Never hand-edit files under `output/`.

## Required input

Require both:

- application ID, alias, or pillars name
- module ID or alias

If either is missing, ask for it. Do not pick a module.

Optional type switches, one or more:

| Switch | Generator format | File |
|---|---|---|
| `--fitgap` | `xlsx` | `<PILLAR>_<MODULE>_fit_gap.xlsx` |
| `--visio` | `vsdx` | `<PILLAR>_<MODULE>_process_flows.vsdx` |
| `--archimate` | `archimate` | `<PILLAR>_<MODULE>_archimate.xml` |
| `--bpmn` | `bpmn` | `bpmn/<process id>.bpmn` |
| `--mermaid` | `mermaid` | `<PILLAR>_<MODULE>_review.md` |

With no type switch, generate every row. With one or more, generate only those.
An unknown switch is an error; ask which of these to use.

## Resolve

1. Read `data/collected/discovery_sources.yaml`, `data/collected/discovery.yaml`,
   and `data/collected/applications.yaml`.
2. Resolve the application case-insensitively against a `discovery_sources.yaml`
   application ID or alias, or an `applications.yaml` application `id` or `name`.
   `oracle-fusion`, `oracle`, `fusion`, `OFC`, and `Oracle Fusion Cloud` are
   the same application. Its output folder is `OFC`.
3. Resolve the module case-insensitively against that application's module ID
   or aliases in `discovery_sources.yaml`. If it is not listed there, accept a
   module ID in `applications.yaml` when `data/collected/catalog/<id>.yaml` exists.
4. Stop if the application or module does not resolve, or the catalog file is
   missing. Say what is missing. Do not create a catalog to make generation succeed.
5. If `applications.yaml` lists the module under a different application than the
   one requested, stop and name the application that lists it.
6. Catalog path: the module's `catalog` field in `discovery_sources.yaml`,
   relative to `data/collected/`. Otherwise `data/collected/catalog/<module id in lower case>.yaml`.
7. Roles file: the `roles` path in `data/collected/discovery.yaml`, relative to
   `data/collected/` (`roles/oracle_roles.yaml` unless that file says otherwise).

## Generate

Work from `local/generator`. Validate first and stop if the check fails:

```powershell
python erpflow.py --catalog ../../data/collected/catalog/<module>.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check
```

Then generate only the requested formats. Join them in `--formats` (for example
`--fitgap --archimate` becomes `--formats xlsx,archimate`). Omit `--formats`
only when no type switch was given.

Add `--xsd ../../output/archi/xsd` when the selection includes `--bpmn` or
`--archimate` and that folder exists. Add `--archi-rules ../../output/archi/xsd/archi-5.7`
only for `--archimate`, and only when that folder exists. If a needed folder
is missing, generate without that flag and report the check as not run.
`--fitgap`, `--visio`, and `--mermaid` do not take those flags.

```powershell
python erpflow.py --catalog ../../data/collected/catalog/<module>.yaml --roles ../../data/collected/roles/oracle_roles.yaml --formats xlsx,vsdx,archimate --xsd ../../output/archi/xsd --archi-rules ../../output/archi/xsd/archi-5.7
```

Use the resolved catalog and roles paths. Pass `--questionnaire` only with
`--fitgap`, and only when the request names an analyst edition (a
`*_analyst.md` with `*Catalog:*` lines). Do not render questionnaires as part
of this skill.

## What this writes

Under `output/`, for guide ID `<MODULE>` and the pillars application `<APP>`,
write only the selected types:

- `--fitgap`: `by_application/<APP>/<MODULE>/<PILLAR>_<MODULE>_fit_gap.xlsx`
- `--visio`: `by_application/<APP>/<MODULE>/<PILLAR>_<MODULE>_process_flows.vsdx`
- `--mermaid`: `by_application/<APP>/<MODULE>/<PILLAR>_<MODULE>_review.md`
- `--bpmn`: `by_application/<APP>/<MODULE>/bpmn/<process id>.bpmn`
- `--archimate`: `archi/<PILLAR>_<MODULE>_archimate.xml`

The pillar comes from `data/collected/applications.yaml`. A module missing from that
file is prefixed `UNASSIGNED`; report that warning.

On `--fitgap`, the generator backs up the existing workbook and carries forward
the yellow input columns by Catalog ID. If the pillar-prefixed workbook is not
there yet, it reads `<MODULE>_fit_gap.xlsx` (or the same file under another
pillar) in that folder, then backs that earlier file up and removes it. The
same removal applies to an earlier Visio or Mermaid name.

## After the run

Report the guide ID, area and step counts from the check, each validation
result (`OK`, `FAIL`, or not run), and the paths written. Quote generator
errors. Do not treat a check that did not run as a pass.

A single-module `erpflow.py` run leaves **Linked Answers** blank. **Questionnaire
Refs** are filled only when `--questionnaire` is passed. Answer workbooks,
context packs, and linked answers come from `run_discovery.py`, which rewrites
every registered module. Do not run it unless the request explicitly asks for
the full discovery pipeline.

Test scripts are not part of this generation. Do not run
`render_test_scripts.py` unless the request asks for them.

## Safety rules

- Do not edit the catalog, questionnaires, facts, scope flags, or role library
  in order to make generation succeed.
- Do not confirm shared facts, change frozen IDs, or mark a flow `reviewed`.
- Do not fetch vendor URLs. Source collection belongs to software discovery.

## Example requests

- `Use generate-outputs for oracle-fusion AST.`
- `Use generate-outputs for oracle-fusion AST --fitgap.`
- `Use generate-outputs for oracle-fusion AST --visio --archimate.`
- `Produce the output for application Octave EAM and module EAM.`
