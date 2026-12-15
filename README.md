# Retrieval EXpert (REX)

REX, the Retrieval EXpert, is an evidence archivist for enterprise software discovery. It collects what vendors document about their products, keeps every finding tied to the page or topic it came from, and structures the result so a project team can review it, question it and sign it off. It does not assume, extrapolate or invent: a capability, process or step is recorded only when a source supports it, and a gap in the source is shown as a gap.

This repository holds the knowledge base and its tools. The read-only site that presents it, the Business Process Hub, is a separate repository that reads a REX export (see Publishing below).


## Focus: data collection

Collection is the product. Everything else reads from what is collected.

The same collected data serves several uses, none of which changes it:

| Use | What reads the data |
|---|---|
| Review and sign-off | The Business Process Hub (static site and WordPress), including the Map of applications and integrations |
| Reporting and master data | Microsoft Fabric: reporting feeds and the MDM hub designed in catalog `XAP-RPT` ([Fabric_Scope_Proposal.md](docs/Fabric_Scope_Proposal.md)) |
| Service management | CMDB content (configuration items and relationships) for an ITSM tool, and ITIL requests raised against a process or step (decision ITIL-18 in [ITIL_Decisions.md](docs/ITIL_Decisions.md); [design](docs/superpowers/specs/2026-11-08-itsm-cmdb-design.md)) |
| Architecture and process modelling | BPMN, Visio and ArchiMate exports |

| Collected | Where it is kept | How it is gathered |
|---|---|---|
| **Vendor sources**: user guides (PDF), help topics, release notes | `data/collected/source/` (git-ignored) | Configured source discovery checks an allowlist of vendor URLs, reports what is `unchanged`, `updated`, `new` or `unavailable`, and with approval downloads new versions beside the old ones. Existing files are never replaced. |
| **Process catalogs**: one YAML per guide, levels 1 to 4 (module, area, process, step) | `data/collected/catalog/` | Built from the guide's outline, then L4 step flows are drafted one process at a time. Every step cites a source page or help topic. |
| **Roles**: the actors who perform steps | `data/collected/roles/` | A shared library reused by every guide. |
| **Questions and answers** from the business | `data/collected/questionnaires/`, `answers/` | Questionnaires are generated from the catalogs. Answers are captured by a business analyst, or by an approved AI agent with the analyst reviewing. |
| **Shared facts**: values several answers depend on | `data/collected/facts/` | Owned by one module. Confirming a changed fact marks dependent answers Stale. |
| **Policy requirements and reviews** | `data/collected/policy/`, `reviews/` | Clauses from business policy documents, linked to questions and processes. |
| **Training links and navigation taxonomy** | `data/collected/reference/` | Registered against processes. |

Applications are grouped by **pillar** (for Oracle Fusion Cloud: ERP, SCM, HCM, Public Sector, Cross-cutting) in `data/collected/applications.yaml`. Catalogs exist for Oracle Fusion Cloud, Octave EAM, Microsoft Dynamics 365 and POSSE; UKG is a placeholder until its catalog exists. The pipeline configuration, shared by the laptop and server versions, is `data/collected/discovery.yaml`.

### Evidence rules

- **Cite or omit.** Each L4 step names a printed page of a guide or a help topic with its release and URL. The citation travels into every output.
- **Model what the source gives.** An incomplete process is built as far as the source goes and ends with a note saying what is missing. Status shows how far it has been checked: `skeleton` (listed, no steps), `l4-draft` (built from the source, not reviewed), `reviewed` (checked against the source).
- **Nothing is dropped for scope.** Every module in every pillar is collected and presented. Scope flags only filter what the web app shows.
- **Human sign-off.** Facts, requirements, scope changes and review status change only by a person's decision.
- **Releases are versioned.** Prior releases are kept so differences can be compared and checked against the catalog.

### Confidential data

Answers, facts, prefill, source, policy, reviews, rendered questionnaires and workbooks, `data/uploaded/`, `output/`, every `.xlsx`, `.xlsm`, `.docx` and `.pdf`, and `.env` files are git-ignored. They are working papers and stay here: no export carries them.


## Publishing

```bash
python local/generator/rex_export.py --out <folder>
```

`rex export` writes a checked copy of what the Hub publishes (catalogs, roles, applications, scope flags, FSCR knowledge, the generated outputs the Hub reads, the docs the site publishes and the guide PDFs the catalogs cite) with a `manifest.json` that records the REX commit, the export time and the size and SHA-256 of every file. It never includes answers, questionnaires, facts, policy, reviews, prefill or uploads, and it checks every text file against the disallowed wording. A full export takes about 25 minutes.

Published IDs (areas, processes, steps) are frozen. The export compares them with the Hub's `content/manifest.json` (the checkout beside this one) and refuses when an ID is gone without an entry in `data/collected/retired_ids.yaml`, or when a retired ID is used again. Pass `--previous <manifest.json>` to compare with another export; without a Hub checkout it uses `<folder>/manifest.json`, and it says so when there is nothing to compare.

The Business Process Hub syncs the export into its `content/` folder with its `sync_content.py` and builds its site from there.
