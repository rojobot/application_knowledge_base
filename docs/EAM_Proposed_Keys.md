# Octave Attune EAM: Proposed Catalog ID and Keys (EAM-07)

> **Superseded 2026-10-13.** The user decided to prefix catalog IDs with the application: the Attune catalog ID is **ATN-EAM**, not the three-letter `ATN` proposed below, and the questionnaire prefix is to be renamed to match at EAM-13. Whether the hyphenated guide ID works with the tooling is checked in wave 0 (EAM_Wave_Plan.md). The analysis below is kept as the record of the options.

Prepared 2026-10-13. These are proposals only. No ID, file, configuration or questionnaire has been changed.

## Rules applied

From `ERP_Module_Discovery_Prompt_v2.md`: the guide ID is three letters taken from the guide's own name; it must be unique across catalogs; and it must not equal a questionnaire prefix (the prompt's wording). From `pillars.yaml`: pillar and module IDs must be unique across all applications. From the questionnaire header: question IDs are `<process code>-Q<n>`, where the process code is the catalog's L2 ID.

## The problem with `EAM`

`EAM` is already used in four places:

| Use | Where |
|---|---|
| Questionnaire prefix, and the process codes `EAM-SCP`, `EAM-AST`, `EAM-INV`, `EAM-PUR`, `EAM-CST`, `EAM-BND`, `EAM-INT`, `EAM-IT`, `EAM-SUP` | `questionnaires/eam_questions.yaml` |
| Application ID (planned placeholder) | `local/viewer/pillars.yaml` |
| Alias for the source block `octave-eam` | `discovery_sources.yaml` |
| Part of an unrelated Oracle ID: `ABS-EAM` (Elements for Absence Management) | `catalog/abs.yaml` |

A catalog with ID `EAM` would give L2 IDs such as `EAM-AST`, the same string as an existing questionnaire process code with a different meaning, and it would match the prompt's "must not equal a questionnaire prefix" rule. `ABS-EAM` does not clash (it sits inside the ABS namespace) but is a confusing near-match in searches.

Note that the workspace practice differs from the prompt's wording: 74 of the 88 catalog IDs equal a questionnaire prefix (for example ABS and ABS). The rule is therefore read as "must not equal another module's prefix". `EAM` is a different case: the questionnaire spans the Octave application, not a guide.

## Proposal

| Key | Proposed value | Reading | Collision check (catalog files, questionnaire prefixes, application and pillar IDs, `discovery.yaml`, `discovery_sources.yaml`, roles, `ATN-` strings in data and local) |
|---|---|---|---|
| Catalog (guide) ID for Octave Attune EAM Help | **ATN** | ATtuNe | No match anywhere |
| Application ID | **EAM** (unchanged) | Octave EAM, already in `pillars.yaml` | In use only for the application, as intended |
| Questionnaire prefix | **EAM** (unchanged for now) | The meeting questionnaire spans Octave and the Oracle boundary | See decision 2 |
| Source block | `octave-eam` (unchanged) | Already in `discovery_sources.yaml` | n/a |

Alternative readings of the guide name, in case ATN is not liked: `ATE` (Attune EAM), `AEH` (Attune EAM Help). Both are also free. `OCT` (Octave) is free too but names the vendor brand, which Hexagon also uses for other products (for example j5 and SDx in the same library), so it would not identify this guide.

Further guides from the same application would take their own IDs when they are cataloged (for example Databridge); I have not reserved any.

## Decisions for the user

1. Catalog ID: **ATN**? (Alternatives ATE or AEH.)
2. Questionnaire prefix: the questionnaire has not been shown to the business, so its IDs are not frozen. Two options:
   - **A. Keep `EAM`** for the questionnaire and use `ATN` for the catalog. Questionnaire process codes (`EAM-AST`) will not equal the catalog's L2 IDs (`ATN-AST`), so the question-to-catalog link needs an explicit crosswalk (the questionnaire already carries a `catalog_note` per question).
   - **B. Rename the prefix to `ATN`** at EAM-13, so process codes equal catalog L2 IDs as in the Oracle modules. This changes 58 question IDs and needs an `id_map` entry; it is allowed only because nothing has been issued, and it needs your approval.
   My recommendation is A until the catalog structure is approved (EAM-09), then reconsider B at EAM-13. The questionnaire also asks about the Oracle boundary, which is wider than one guide.
3. Pillar: the Octave application has `pillars: []`. A single pillar would hold the cataloged modules. If you want one, I would propose `AMO` (Asset and Maintenance Operations), which is also free; otherwise the modules can sit unassigned until a grouping is needed.
4. Roles: `roles/oracle_roles.yaml` is Oracle-specific (the file name and `oracle_predefined` flag say so). Octave roles (for example administrator, planner, storekeeper, buyer) would need either a new file or an extension agreed with the owners of the shared actor library. Not proposed further here.

## Not done

- Nothing registered in `discovery.yaml`, `pillars.yaml` or `discovery_sources.yaml`. The approved host `ca1.eam.hxgnsmartcloud.com` is not yet in `allowed_url_prefixes`; adding it is part of the post-approval configuration step.
