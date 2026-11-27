# Split REX and the Business Process Hub into two repositories

Date: 2026-11-18. Status: design agreed with the owner; inventory, admin tool, scope-change flow, `content/`
layout and rollback added 2026-11-18, for review.

## Goal

Separate the REX tools and the content they produce from the Business Process Hub (BPH), which reads that content and
publishes it. Today both live in `rojobot/business-process-discovery`.

| Repository | Purpose |
|---|---|
| `rojobot/application_knowledge_base` | REX: collection tools, the knowledge base and its working papers |
| `rojobot/business-process-hub` | BPH: the viewer, the static and lite sites, the WordPress plugin and the Hub features |

Decisions (owner, 2026-11-18):

- Two repositories, each starting from **one fresh commit** of today's files. History stays in
  `business-process-discovery`, which is archived (read-only) once both new repositories work.
- BPH reads REX content through a **checked-in snapshot** (`content/`), written by a REX export and copied in by a BPH
  sync script. BPH never reads a REX checkout and never runs REX code.
- The local viewer's **admin mode is split out** to REX; BPH keeps only the read-only viewer.
- Oracle catalogs gain **FSCR codes alongside the Hub IDs**; Hub IDs stay frozen (separate sub-project, step 5).
- `rex_archivalist/` stays separate and is not moved. It is an older clone of this same repository (same remote,
  newest commit `839487c`), not a separate tool; deleting it is the owner's call.
- The promo clips and loose media (`dist/promo_clips`, `MapView.png`, `REX_saying_hi.mp4`, `rex-trying-hard.mp4`,
  `Images/`) go with BPH.

## Ownership

### REX (`application_knowledge_base`)

- **Tools:** `local/generator/` (rexflow, run_discovery, questionnaires, L4 tooling, source discovery and download, test
  scripts, training links, policy register, facts), `local/prefill/`, `run_discovery.py`, `regenerate_archimate.py`.
- **Content:** `data/collected/` — catalogs, roles, discovery config and sources (sources stay git-ignored),
  questionnaires, answers, facts, policy, reviews, reference, prefill, configuration.
- **Generated outputs:** BPMN, VSDX, ArchiMate, review documents, fit-gap and answer workbooks, test scripts.
- **Admin tool:** today's laptop app, `local/viewer/server.py` with `local/viewer/static/` — questionnaires and
  answers, uploads and the inbox, L4 review, scope flags (see "Admin tool" below). Scope flags (`process_flags.yaml`, `scope_changes.jsonl`) move to REX. The discovery
  server in `server/` moves to REX.
- **FSCR knowledge:** the offering map and the reviewed setup-task links (today `data/collected/fscr/`), as REX
  content; from step 5 they live in the catalogs as keys.
- **New: `rex export --out <folder>`** writes the publishable content only: catalogs, roles, scope flags, generated
  outputs, FSCR keys and links, and `manifest.json` (REX commit, export date, path and SHA-256 of every file). Working
  papers are never exported.
- **Skills and docs:** add-process-to-catalog, build-l4-flows-for-module, compare-guide-releases, extract-guide-section,
  l4-coverage-report, new-guide-skeleton, process-inbox, questionnaire-for-process, refresh-module-sources,
  regenerate-module-outputs, review-l4-flow, verify-discovery-change; docs about collection, modelling and the catalog
  schema.

### BPH (`business-process-hub`)

- **Code:** the read-only viewer, `local/viewer/web/`, `export_static.py`, `publish_static.py`, the leak guard
  (`visibility.py`), `wp_package.py`, `wp_views.py`, `wordpress/` and `local/wordpress/deploy_wp.py`.
- **Hub configuration and features:** `pillars.yaml` (grouping, `hidden_in`, redaction), projects, use cases,
  glossary, ITSM requests, CMDB, MDM, identity, app connections, releases, home and app overview, legacy maps,
  variants; the Hub use of FSCR (`fscr_project` on a project, phases, the "Oracle setup tasks" sections).
- **`content/`:** a committed copy of one REX export, refreshed by `python sync_content.py --from <export folder>`.
- **Media:** promo clips, `Images/`, the loose screenshots and videos, the promo shot recorder.
- **Skills and docs:** publish-static-site; the hosting guide, the Hub specs and the backlog.

### Inventory of tracked paths

Every tracked path has one owner. The plan's split manifest (`tools/split/manifest.yaml`) carries this table as rules,
and a test fails on any tracked file that no rule assigns.

| Path | Owner | Note |
|---|---|---|
| `data/collected/**` (catalog, roles, configuration, reference, questionnaires, discovery config) | REX | |
| `data/collected/fscr/` | REX | Not yet tracked; becomes catalog keys in step 5 |
| `data/uploaded/` | REX | Working papers; never exported |
| `local/generator/`, `local/prefill/`, `run_discovery.py`, `regenerate_archimate.py` | REX | |
| `server/` (discovery server, Dockerfile, migrations, IIS) | REX | |
| `.github/workflows/ci.yml` | REX | It runs `server/` API tests only. BPH gets a new CI file that runs its own suite |
| `.github/instructions/*` | REX | Discovery instructions |
| `local/build_dist.py` (laptop app bundle) | REX | It packages the generator and the admin tool |
| `local/viewer/server.py`, `local/viewer/static/` (the laptop app UI: uploads, Q&A, interview, tests) | REX | Becomes the admin tool, see "Admin tool" below |
| `local/viewer/interview_answers.py`, `apply_scope_changes.py`, `sync_rex_reference.ps1` | REX | Answers, applying scope changes, mirroring to the REX reference folder |
| `local/viewer/export_static.py`, `publish_static.py`, `visibility.py`, `export_checks.py`, `export_fit_gap.py`, `audit_links.py` | BPH | Building and guarding the site. `export_fit_gap.py` strips answer columns from the published workbook copy |
| `local/viewer/` Hub modules: `app_overview`, `cmdb`, `glossary`, `identity`, `itsm_requests`, `legacy_map`, `mdm_model`, `process_markdown`, `projects`, `releases`, `use_cases`, `variants`, `viewer_maps`, `training_links_store`, `config_support`, `fscr_map`, `fscr_tasks` (payload half), and their YAML | BPH | |
| `local/viewer/web/` including `web/static/admin.js`, `admin.css`, `admin-config.js` | BPH | The static site's admin mode stays with the site, see "Scope changes" below |
| `local/viewer/pillars.yaml` | Split | Grouping goes to REX `data/collected/applications.yaml`; `hidden_in` and `redact` go to BPH `site_visibility.yaml` |
| `local/viewer/process_flags.yaml`, `scope_changes.jsonl` | REX | Moved to `data/collected/scope/`; only `process_flags.yaml` is exported |
| `local/viewer/*-LTAO25069408SBE.*` | Not carried | Git-ignored sync-conflict copies. The owner merges any differing lines into the originals before step 1 |
| `local/wordpress/`, `wordpress/` | BPH | |
| `oracle_erp_process_documentation.html`, `local/REX.png`, media listed above | BPH | |
| `.claude/skills/publish-static-site` | BPH | |
| `.claude/skills/*` (all others, including `generate-outputs` and `software-discovery`) | REX | |
| `docs/Hosting_Guide.md`, `docs/BACKLOG.md`, `docs/superpowers/`, `docs/promo/` | BPH | |
| `docs/*` (all others: scope proposals, EAM, D365, UKG, Fabric, POSSE, PRDs, sprints, archive) | REX | Collection and modelling papers |
| `reports/`, `README.md`, `local/README.md` | REX | BPH gets its own README |
| `temp_modules.txt` | Drop | |
| `local/tests/` | By subject | A test goes with the code it imports, which the boundary test enforces. `test_no_client_city_wording.py` goes to both |

Shared helpers are **copied, not shared**. A module that both the admin tool and the Hub import goes to both
repositories at split time, and the copies may then diverge. These modules are `content_root`, `catalog_index` (the
`CatalogIndex` extracted from `server.py`), `visibility`, `site_visibility.yaml`, `app_overview`, `identity`,
`config_support`, `training_links_store`, `viewer_maps`, `legacy_map` and `process_markdown`. They are listed among
the Hub modules above, and they are the only `local/viewer/` files REX receives besides its own. REX's generator gets
its own `config_support.py`, so it never reads `local/viewer/`. The catalog reader and diagram renderer (`local/generator/rexflow.py`, `diagram_check.py`,
`layout.py`) are shared the same way (owner, 2026-11-18): the Hub needs them to load catalogs and draw process diagrams.

### Admin tool

The laptop app (`server.py` serving `local/viewer/static/`) is the admin tool. It moves to REX. BPH's read-only viewer
is the static site in `local/viewer/web/`, built by `export_static.py`. BPH does not run `server.py`. The catalog loader
that `export_static.py` uses today (`CatalogIndex` in `server.py`) is extracted to BPH's `catalog_index.py` first, and
REX keeps its own copy. The hosted server mode in the Hosting Guide (`ERP_VIEWER_AUTH=proxy`) goes with REX, and BPH's
hosting guide keeps only the static and WordPress sections.

### Scope changes: the one flow from BPH back to REX

The static site's admin mode (`web/static/admin.js`) lets an administrator tick processes in or out of scope and
download a scope-changes file. Nothing is saved to the site. The owner applies that file in REX with
`apply_scope_changes.py`, which updates `data/collected/scope/`. The next `rex export` and BPH sync then publish the
change. The file is the interface between the two repositories; neither side reads the other's folders.

### Layout of `content/`

`rex export` writes, and BPH reads, this layout. `content_root.py` maps each loader to it.

```text
content/
  manifest.json            rex_commit, exported (UTC), files[path, bytes, sha256]
  applications.yaml        application, pillar and module grouping
  catalog/*.yaml           catalogs (with FSCR keys from step 5)
  roles/*.yaml
  scope/process_flags.yaml (not scope_changes.jsonl: the change log names people and stays in REX)
  fscr/                    offering map and reviewed task links (until step 5)
  reference/training_links.yaml
  output/by_application/<APP>/<PILLAR>/<MODULE>/...   generated outputs, answer-free
```

`reference/training_links.yaml` is the only exported file under `reference/`.

## Behaviour changes

- BPH builds read only `content/` and never import from `local/generator/`. "Regenerate the changed modules" moves out
  of `publish_static.py` into REX, run before `rex export`.
- Two guards in sequence: the REX export guard keeps working papers out of the export; the BPH leak guard still checks
  every built site for hidden applications, as today.
- The client-wording test runs in both repositories over the text each one publishes.
- The FSCR task-link script (`fscr_tasks.py --project`) moves to REX; BPH's `setup_tasks_payload` reads the links from
  `content/`.

## Migration, in order

1. **Prepare in the current repository**, on a branch:
   - add `rex export` and its guard;
   - give the BPH code a single content root (`content/`, or `data/collected` until the split) and remove every import
     of `local/generator/` from BPH code (move shared helpers to the side that owns them, or copy small ones);
   - split admin mode out of `server.py` into a REX admin tool;
   - prove both halves build and pass their tests while still in one repository.
2. **Create `application_knowledge_base`** from one commit of the REX files, with its own README, CLAUDE.md, skills,
   tests and `.gitignore` (sources, answers exports, `.env*`, scratch stay ignored), and a test that no BPH code is
   present.
3. **Create `business-process-hub`** from one commit of the BPH files plus `content/` filled from a REX export. Run its
   tests and a full build; compare with the current `dist/web`: only the build ID and source commit may differ.
4. **Switch over:** the owner moves `.env.local` by hand (never committed, never read by an agent); point the WordPress
   deploy at BPH; archive `business-process-discovery`.
5. **FSCR codes in the catalogs** (own spec, in REX): `fscr_offering` and `fscr_area` on module and area,
   `fscr_tasks: [TASK_CODE, ...]` on a process or step; the offering map and `task_links_reviewed.yaml` move into those
   keys; the catalog checker (`rexflow.py --check`) validates them; the export carries them; BPH reads them instead of
   its own snapshot. Hub IDs do not change.

## Checks and failure handling

- **Export guard (REX):** an allowlist of folders and file types. A path under a working-paper folder (answers,
  questionnaires, facts, policy, reviews, uploads, prefill), or an output file that carries answer columns, fails the
  export and writes nothing.
- **Sync (BPH):** refuses an export whose manifest hashes do not match its files, or whose REX commit is older than the
  one recorded in `content/`, unless `--force`. It replaces `content/` as a whole and commits with a message naming the
  REX commit.
- **Equivalence (acceptance test of the split):** the full build from BPH matches today's build file for file, except
  the build stamps.
- **Tests:** each repository runs its own suite; the wording and leak tests stay with their sources.
- **Catalog validity in BPH:** BPH trusts the export. The REX export runs `rexflow.py --check` and refuses to write
  if it fails. BPH's sync checks only the manifest.
- **The lite site:** it is part of the equivalence test. `export_static.py --profile lite` from BPH must match today's
  lite build in the same way.
- **Cost:** the equivalence test is a one-off acceptance check for the split, because a full build takes about 50
  minutes. Later syncs run BPH's own tests and a lite build.
- **Rollback:** nothing is archived or redirected until step 3 passes. If step 3 fails, the fix goes into the
  current repository's branch and both new repositories are rebuilt from it. Nothing is pushed until step 3 passes,
  and nothing is ever force-pushed. `business-process-discovery` remains the working repository until step 4.

## Out of scope

- Rewriting history or moving `rex_archivalist/`.
- Changing Hub IDs or the catalog schema beyond the FSCR keys in step 5.
- A vector or SQLite index of the content (discussed 2026-11-18; a later REX feature).
