# rexflow — ERP process flows and discovery from Oracle user guides

> **Retrieval EXpert (REX)** is the name of this project and of its web app (the catalog viewer). The generator inside it is still called `rexflow`.

> **Classification:** this package contains values derived from the business's *Privileged & Confidential* interim NetSuite design (shared facts, prefill, answer workbooks). Share accordingly.

One catalog file per Oracle guide feeds a fit-gap workbook (Excel), BPMN 2.0, ArchiMate 3.1, and Mermaid. The catalog is the only file you edit; everything else is regenerated, which keeps the views consistent. Inquiry, report, and reference entries remain in the catalog and fit-gap workbook, but only entries with `node_type: process` generate L4 process-flow artifacts.

## Layout

See the root [README](../README.md) for the whole workspace. Paths below are from the repo root.

```
data/collected/catalog/<guide>.yaml     process catalog (L1-L4) -- the single source of truth
data/collected/roles/oracle_roles.yaml  shared actor library, reused by every guide
data/collected/discovery.yaml           pipeline config; its relative paths start at data/collected
local/generator/rexflow.py              the generator (local/generator/layout.py holds the path constants)
local/viewer/                           local catalog viewer (REX web app)
dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/   fit-gap workbook, review, BPMN, VSDX, test scripts per module
dist/web/output/archimate/<APP>_<PILLAR>_<MODULE>_archimate.xml   ArchiMate model per module
dist/web/output/archi/xsd/                      schemas used by --xsd validation
```

## Run

```
pip install pyyaml openpyxl lxml matplotlib
cd generator
python rexflow.py --catalog ../../data/collected/catalog/c2c.yaml --roles ../../data/collected/roles/oracle_roles.yaml --xsd ../../dist/web/output/archi/xsd
python rexflow.py ... --archi-rules ../../dist/web/output/archi/xsd/archi-5.7   # also run the Archi 5.7 import check
python archi_check.py ../../dist/web/output/archimate/OFC_ERP_C2C_archimate.xml --rules ../../dist/web/output/archi/xsd/archi-5.7   # standalone
python rexflow.py ... --questionnaire ../../data/collected/questionnaires/Accounts_Receivable_Assessment_v3_analyst.md   # link questions to processes
python rexflow.py ... --check                     # validate the catalog only
python rexflow.py ... --formats xlsx,mermaid      # subset; add "preview" for PNG layout previews
```

The catalog check fails (exit 2) on: duplicate IDs, IDs not nested under their parent, unknown roles or lanes, unknown process or step fields (an unquoted comma in a flow mapping splits a name and leaves the remainder as a field), dangling `next` references, unlabeled exclusive-gateway branches, steps without a source page, or steps unreachable from a start event. `--xsd` schema-validates every BPMN file and the ArchiMate model (exit 1 on failure).

## Configured source discovery

`discovery_sources.yaml` is the human-managed allowlist for vendor source checks.
Every request names a configured application and module; arbitrary vendor URLs are
not accepted. A run always compares configured remote materials with existing
local versions before catalog work begins:

```powershell
python local/generator/run_source_discovery.py --application oracle-fusion --module AST
```

The default command is read-only and reports each material as `unchanged`,
`updated`, `new`, or `unavailable`. After reviewing the report and receiving
explicit approval, repeat the request with `--download`. New versions are written
beside existing files and recorded in pipeline-managed
`data/collected/source/.discovery_state.json`; existing source files are never replaced.

The project skill `.claude/skills/software-discovery/SKILL.md` executes this
update-first workflow when explicitly requested with an application and module.
Only configured URLs and redirect destinations within the application's allowed
prefixes may be accessed. `shared_url_prefixes` in that file apply to every
application. `https://client.example/` is shared, and that apex prefix also allows
subdomains such as `www.client.example` and `my.client.example`.

## Catalog viewer

From the repo root, with the same Python packages as above:

```
python local/viewer/server.py
python local/viewer/server.py --check
```

The server listens on this machine only, at http://127.0.0.1:8765/. Among its pages:

- http://127.0.0.1:8765/ shows application, pillar, module, area, and process. A process opens its Mermaid map and the questions linked to it, including any answer already stored in the answer workbook or the consolidated questionnaire workbook. Where test scripts exist, it links to them on the Test scripts page. Under the process title, Source links the guide the process cites: the downloaded PDF in `data/collected/source/oracle_pdf/`, opened at the process's page, and Oracle's online copy. Catalog pages are printed page numbers; the server converts them to PDF pages from each guide's page footers. Guides that are not downloaded, and web-only help topics, get the Oracle link only.
- http://127.0.0.1:8765/roles groups each process under its primary Oracle job role. The process name links back to that process on the first page.
- http://127.0.0.1:8765/tests shows application, pillar, module, business process, and test script, from `dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/*_test_scripts.yaml` (today C2C, PYC and PCS). A script opens with its path, preconditions and steps, and the navigation row each step points to in `navigation_taxonomy.yaml`.
- http://127.0.0.1:8765/releases shows the release register in `local/viewer/releases.yaml`. No scope number has been assigned. In-scope processes that are not on a scope line are listed as unassigned.

Static site data (`local/viewer/export_static.py`): data/cmdb/index.json, data/cmdb/<module>.json, data/itsm.json and output/cmdb/cmdb_cis.csv, cmdb_relationships.csv hold the catalog as CMDB content and the request types of the Raise a request pop-up (ITIL-18; local/viewer/cmdb.py, itsm_requests.py). Rebuilt by full builds and UI-only refreshes. A UI-only refresh takes the CMDB from the current catalog YAML, so it can differ from the process pages the last full build published; a full build realigns the CMDB with the pages. Projects (`data/projects.json` and `data/projects/<ID>.json`: the sample projects in `local/viewer/projects.yaml` resolved against the site's tree, the Projects page, the Project filter and the Azure Boards CSV; local/viewer/projects.py) are rebuilt the same way. A UI-only refresh takes the processes from the last full build's tree and the steps from the current catalogs, so the two can differ; a full build realigns them. Project files that are no longer produced are removed.

**Raise a request form fields** (`local/viewer/itsm_requests.yaml`, checked by `itsm_requests.py`). A field's `kind` is `text`, `textarea`, `scale`, `choice` (with `options`), `date`, `yesno`, `fabric_item` (the Fabric reports, Gold semantic models and master data tables in the catalog, ITSM-SVM-REQ-03), `application` or `app_role`. An `app_role` field names its `application_field`, which must be an `application` field; it lists the roles of the application chosen there, plus "Other (describe it in Details)". `show_when: {field, equals}` shows a field only for one value of another. The Access category uses `access_application`, `access_role` and `access_need` (ITSM-SVM-REQ-04, owner 2026-11-12). The `access:` block sets what they offer: `roles` replaces an application's roles (today only Fabric, with its workspace roles and Build on a semantic model), `licences` gives the licence note shown on the ticket for the licence check before approval (today only Fabric), and `licence_default` is shown for every other application. Without a `roles` entry, an application offers the people who act in its catalog processes (primary role or step lane, system lanes left out). `data/itsm.json` carries the list as `applications` (`itsm_requests.access_applications`).

Each process (level 3) has an **In scope** checkbox, and **In scope only** in the header limits the tree to flagged processes. Start the viewer with `python local/viewer/server.py --admin` to change the flags; without `--admin` the checkboxes are read-only. Module and area rows also have an **In scope** checkbox that sets every process under them at once (it shows as partly ticked when only some are in scope). Steps (level 4) in the process detail also have **In scope** checkboxes; they follow their process unless unticked (stored under `steps_out`). Flags are stored in `local/viewer/process_flags.yaml`.

The **Maps** page (/maps) is a drillable set of diagrams: all applications, then an application (pillars and modules), a pillar (modules), and a module overview (L1 module, L2 areas, L3 processes, like the ArchiMate overview). A box is a link only when another diagram sits behind it; an L3 process with an L4 flow opens that flow. In a process flow, a step that hands over to another process opens it, in this or another module. The **Questions** page (/qa) groups questions by application, pillar and module and keeps every answer with the time it was received (data/collected/answers/answer_history.jsonl, git-ignored). Scope changes are logged to local/viewer/scope_changes.jsonl (see docs/ITIL_Decisions.md).

The **Uploads** page (/uploads) saves documents to data/uploaded/inbox/ (git-ignored) for later processing by an AI agent. Uploads need --admin; the limit is 25 MB per file and only common document, image and data types are accepted. Enter a process ID and label to mark an upload as a custom version of that process; the process detail then lists the original (catalog) process and each custom version, with a download link. Custom files are stored only; turning them into steps is planned in [docs/BACKLOG.md](../docs/BACKLOG.md) (REX features, item 1).

Each page has **Expand all** and **Collapse all** buttons for its hierarchy. The pages read catalogs, questionnaires, and answer workbooks when the server starts. **Reload** reads them again. On the Processes page, questions backed by a registered module's `<PREFIX>_answers.xlsx` workbook can be captured or edited with **Edit answer**. Saves update only BA input columns, make a timestamped copy in `data/collected/answers/.backup/`, and leave generated and pipeline-managed columns unchanged. Questions shown only from the consolidated questionnaire workbook remain read-only. The viewer does not calculate answer status or fact staleness; those are refreshed by the next `run_discovery.py` run. Keep the answer workbook closed in Excel while saving. The viewer binds to `127.0.0.1` only and is intended for local use, not deployment as a shared web service. The hierarchy is `data/collected/applications.yaml`: each application lists its pillars, and each pillar lists its module IDs. The published home page adds a computed **Configuration & Support** group as the first item under each application. Inside it, tasks shared across pillars sit in a **Common** pillar, then each real pillar, then the module, then the setup link. A repeated task inside one pillar keeps a pointer on the other modules. `python local/viewer/server.py --check` prints the counts. An application marked `status: planned` (for example ArcGIS, PPM, Azure DevOps, Entra ID, the public-site placeholder applications, Basware and PeopleSoft Financials) shows as a placeholder with its note until its first catalog is registered. A catalog listed in `data/collected/discovery.yaml` but missing from the file appears under Unassigned, and `python local/viewer/server.py --check` reports a module listed twice.

**Hiding an application on one site.** An application's entry in `local/viewer/site_visibility.yaml` (keyed by application id; the grouping itself is `data/collected/applications.yaml`) can carry `hidden_in`, a list of the sites that leave it out: `local` (this viewer), `full` (`dist/web`) and `lite` (`dist/web-lite`, the only source of the WordPress site). `hidden_in: []` shows it everywhere. On a site that hides it, its application, pillars and modules are absent from Home, Business Processes, Capabilities (its module IDs are also removed from `capabilities-data.js`), Configuration & Support, Roles, search and the counts, its module pages and downloads are not published, and a direct link returns 404. Cross-application processes stay. The `redact` block says how other content names it. Each of `terms` (default: the application's ID and name) is replaced by `as` (default `Other system`; it may not contain `' " < > &`), matched case-insensitively as whole words, longest first. An underscore counts as a word break, so `SYS_POSSE_X` becomes `SYS_Permitting_system_X`. The application's module IDs are replaced by the identifier form of the label, and each role key in `lanes` becomes its own identifier (`Permitting_system`, `Permitting_system_2`) and is shown as `as`. `allow` lists words that contain a term but are not about it (for POSSE: `possess`). The overview graphic drops the application's box and draws its connections to a box labelled `as`. Office downloads (`.xlsx`, `.vsdx`, `.docx`, `.pptx`) for other modules are rewritten with the terms replaced, and on a sheet named Roles the rows of the `lanes` role keys are removed. A rewritten file that cannot be read or still leaks is left out, and so is any other download that names a term (a PDF, an ArchiMate model, a zip, or a preview image whose BPMN names one). The build prints an `OMITTED` line for each. The leak guard fails closed and does not use the redaction rule. After the static build (`export_static.py`) writes a site, and again on the staged WordPress plugin before anything is replaced, it looks for every term, module ID and lane key of every application hidden on that site, case-insensitively and anywhere, even inside a longer word unless that word is in `allow`. It checks every file name and text file (UTF-16 with a byte-order mark, else UTF-8, else Latin-1, so cp1252 text is searched too) and the parts inside Office files and zips. A file it cannot read, or of a type it does not know, also fails. Images, fonts and video are checked by name only; PDFs are too, and the build reports how many PDFs were name-checked only. `deploy_wp.py` runs the same guard on `dist/web-lite`, `dist/rex-hub` and `dist/rex-hub.zip` and uploads nothing if either leaks. Its `--prune` option deletes remote files that the build no longer has, inside `wp-content/uploads/rex-hub` and `wp-content/plugins/rex-hub` only. The dry run lists each file, and `--apply` deletes them. Use it when an application is first hidden, so that files published while it was visible are removed. Run the guard by hand with `python local/viewer/visibility.py --site lite dist/web-lite dist/rex-hub`. `export_static.py --pillars <file>` builds from a merged pillars file instead (applications with `hidden_in` and `redact` inline, the format `pillars.yaml` had before the split). All of this is in `local/viewer/visibility.py`; no page checks for a particular application. Example:

```yaml
  - id: POSSE
    name: POSSE Enterprise Platform
    hidden_in: [lite]
    redact:
      terms: [POSSE, Computronix, POSSE PLS, POSSE Enterprise Platform]
      as: "Permitting system"
      lanes: [SYS_POSSE, POSSE_USER]
      allow: [possess]
```

Edit `site_visibility.yaml` with `local/viewer/app_visibility.py` (a Hub tool): `list` shows every application and where it is hidden, `hide APP_ID --site lite` adds the site to `hidden_in` (a new entry gets the default terms: the ID, the name and the name without its part in brackets; `--as`, `--term`, `--lane`, `--allow` and `--note` set the rest; `--dry-run` prints the entry), `unhide APP_ID --site lite` removes it and keeps the `redact` block, and `scan APP_ID DIR` counts each term's substring and whole-word hits in a built site and lists the longer words that contain it (candidates for `allow`). Only the one entry changes, and the file is restored if the rules no longer load. Owner 2026-11-21: the WordPress site publishes every application and its admin page (Hidden applications) decides which are shown, so `hidden_in` is empty everywhere; the `redact` blocks are kept so build-time hiding is one command away.

**Legacy applications (owner, 2026-11-11).** An application that is being replaced carries `legacy: {replaced_by: [<application IDs>]}` in `data/collected/applications.yaml`. Today these are NetSuite (replaced by Oracle and Octave EAM), Basware and PeopleSoft Financials (replaced by Oracle) and PeopleSoft HCM (replaced by Oracle and UKG). Legacy applications are listed after the others under a "Legacy applications (being replaced)" heading, and each is marked Legacy. On the Capabilities page their modules form a "Legacy processes (being replaced)" group. On the application map they sit in a "Legacy (being replaced)" column (`tiers` in `local/viewer/app_connections.yaml`). A legacy catalog maps its processes to the processes that replace them, with `replaced_by` on an L3 and `maps_to` on an L4 step (see Catalog schema). `rexflow.py --check` checks the form inside one catalog. `local/viewer/legacy_map.py` checks the targets across catalogs when the viewer loads and links both ways; a target in a loaded module that does not exist is an error. A legacy process page shows a banner and a "Replaced by" table: each legacy step and the replacement steps it maps to, "No equivalent", or "Not mapped yet". A replacement process shows "Replaces (legacy and interim)" and marks each step that no legacy step maps to as new. The Markdown export (`process_markdown.py`) carries both sections. Legacy catalogs: `NS-PRO` (NetSuite procurement with Basware invoice capture, mapped to the Octave EAM and Oracle procurement Options A and B in `XAP-EAM`) and the ten PeopleSoft HCM 9.2 catalogs `PS-HR`, `PS-ESS`, `PS-PAY`, `PS-BEN`, `PS-ABS`, `PS-TL`, `PS-REC`, `PS-EPF`, `PS-CMP` and `PS-LRN` (pillar `PSH`, registered 2026-11-12), mapped to Oracle HCM and, for time and absence, to UKG (decision A5), and the ten PeopleSoft FSCM 9.2 catalogs `PSF-GL`, `PSF-AP`, `PSF-AR`, `PSF-AM`, `PSF-PO`, `PSF-EP`, `PSF-IN`, `PSF-BI`, `PSF-CM` and `PSF-EX` (pillar `PSF` of PeopleSoft Financials, `PSFIN`, registered 2026-11-13), drafted from FSCM 9.2 PeopleBooks and mapped to Oracle General Ledger and Subledger Accounting (`GLG`, `SLA`), Invoice to Pay (`I2P`), Credit to Cash (`C2C`, including cash management), Fixed Assets (`AST`), Procurement and Receiving (`PRO`, `RCG`; purchasing and eProcurement map to Oracle Procurement directly, not to `XAP-EAM`), Inventory and cost management (`IVM`, `SCC`) and Expenses (`EXP`). The interim catalog `XAP-NSI` uses the same keys to map to the Oracle-era processes. Their system lanes are `SYS_NETSUITE`, `SYS_BASWARE` and `SYS_PEOPLESOFT` (PeopleSoft HCM and FSCM share it).

## Catalog schema

```yaml
guide: {id, name, product, title, target_release, source_release, source_doc, target_index, version_note}
refs:                                 # optional: web help topics used as sources
  adj_calc: {title, release, url}
areas:                                # L2 = guide chapter
  - id: C2C-BIL                       # <GUIDE>-<AREA>
    name, chapter, page
    processes:                        # L3 = chapter section
      - id: C2C-BIL-02                # <AREA>-<nn>
        name, page
        node_type: process | inquiry | report | reference
        primary_role: <role key>      # proposal for workshop validation
        relevance: standard | review  # review requires relevance_note
        status: skeleton | l4-draft | reviewed
        notes: optional
        replaced_by: [<L3 id>, ...]   # legacy or interim catalogs only: the replacement L3 processes
        steps:                        # L4, optional; full ID = <L3 id>-<step id>
          - id: S03
            name, page | ref          # every step needs a PDF page or a ref key
            type: startEvent | endEvent | userTask | serviceTask | manualTask | exclusiveGateway | parallelGateway
            lane: <role key>
            app_service: optional     # for automated steps: the Oracle capability doing the work
            notes: optional
            next: [S04]               # or [{to: S14, label: "No review"}, ...]; labels required on exclusive gateways
            maps_to: ["<L3 id>/<step id>"]   # legacy or interim: the replacement steps; [] = no equivalent; missing = not mapped yet
```

`maps_to` needs `replaced_by` on its process and may only name processes listed there. A replacement step that no legacy step maps to is new. See Legacy applications above.

## Modelling assumptions

**Incomplete source processes are modelled as far as the source goes.** When a guide section does not describe a complete business process (no clear trigger, no outcome for a failed check, or only a list of features), we still model and present what the source does give us. We do not skip the process, and we do not fill the gaps with invented steps.

- Build the steps the source supports. Cite a page or ref on every step, as for any other step.
- Show a gap honestly: end the flow at the last supported step, or use an end event whose note says the source does not state the outcome (for example `C2C-CSH-07-E04`).
- Say what is missing in the process `notes` or `relevance_note`, so a reader can tell a partial flow from a complete one.
- Leave `status` at `l4-draft`, or `skeleton` if there are no steps yet, until the gaps are closed or accepted at a workshop.
- Partial flows go through the same outputs as complete ones: diagrams, review document, fit-gap workbook and questions. Questions can ask the business to fill the missing part.

**Mermaid diagram boxes are clickable (assumption set 2026-10-13).** When a Mermaid diagram is created, each box drills down or continues, so a reader can follow the business process across diagrams instead of reading each one alone.

- A box that has more detail opens that detail: an L2 area box opens its area diagram, an L3 process box opens its L4 flow, and an L4 step box opens the step detail (notes, source page, owner).
- A box where the process continues in another process opens that process's diagram (for example the end of one flow that hands off to the next). The target must exist in a catalog; a continuation the source does not state is not invented (see the first assumption above).
- A box with nothing to open stays plain. Do not add dead links.
- Status: **implemented in the review pages**. `rexflow.py --formats mermaid` writes a module overview (L1 > L2 > L3 tree, like the ArchiMate overview) whose area and L3 boxes open the area and the L4 flow, flow steps that open their detail row, and steps whose name says "to <process ID>" that open that process's flow (in the same review page, or in another module's review page when that page exists and has the flow). `hierarchy_overview.py` writes the application page and one page per pillar (`by_application/<APP>/<APP>_overview.md`, `<PILLAR>_overview.md`) whose boxes open the module overview and each area; a box is linked only if the page it opens exists, so run the module generation first. Every page also carries plain link lists, because GitHub does not run Mermaid `click` directives. The viewer renders its flows with links too (Mermaid `antiscript` mode): a hand-over step opens the target process, in any module.
- **Text must not overlap or be clipped.** Box sizes follow their labels (in `rexflow.layout` for flows, in the ArchiMate overview and service boxes). Check with `python local/generator/diagram_check.py archimate <file.xml>` and `python local/generator/diagram_check.py mermaid <review or overview page.md>`; the Mermaid check renders the page in headless Edge or Chrome and also verifies every click target and link.

**All modules in all pillars are shown to the business.** Every module in every pillar (ERP, SCM, HCM, Public Sector, Cross-cutting) is modelled, generated and presented, whether or not the business is expected to use it. Scope is not a reason to leave a module at skeleton level or to skip building its L4 flows.

**The In Scope feature only hides sections in the web app.** It is a display filter for the viewer (`local/viewer`, changed with `--admin`). It does not decide what is cataloged, modelled, generated or asked. Do not use scope flags or `relevance` values to decide what to build or to drop content from outputs unless the user specifically instructs it. Where an earlier document gates work on scope (for example the "scope not assessed" modules or whole-module `review` flags), the work still goes ahead and scope only controls what the viewer shows.

## ID convention

`<GUIDE>-<AREA>-<nn>-<Snn>`, e.g. `C2C-BIL-02-S10`. The guide prefix keeps catalogs from different guides collision-free, so they can be merged later. Step IDs also appear as `[Snn]` in every BPMN, ArchiMate and Mermaid label, which lets you trace a workbook row to its shape.

## Notation mapping

| Catalog | BPMN 2.0 | ArchiMate 3.1 |
|---|---|---|
| L1, L2, L3 | (file = one L3) pool | BusinessProcess, nested by Composition |
| userTask / manualTask | userTask / manualTask in the actor's lane | BusinessProcess, Assignment from BusinessRole (or BusinessActor for external parties) |
| serviceTask | serviceTask in the system lane | BusinessProcess served by an ApplicationService, which the ApplicationComponent realizes |
| exclusive / parallel gateway | exclusiveGateway / parallelGateway | OrJunction / AndJunction |
| start / end event | startEvent / endEvent | BusinessEvent |
| next | sequenceFlow (with gateway branch names) | Triggering |
| lane (role) | lane | BusinessRole box with its steps nested inside |
| lane (system) | lane | Grouping box "<System> (automated steps)" |

ArchiMate L4 views use the Business Process Cooperation viewpoint. Each relationship the generator emits was checked against Archi's allowed-relationship table.

**ArchiMate file names and attributes.** Each file is `dist/web/output/archimate/<APP>_<PILLAR>_<MODULE>_archimate.xml`, for example `dist/web/output/archimate/OFC_ERP_C2C_archimate.xml`. The pillar comes from `data/collected/applications.yaml`; a module that is not listed there is prefixed `UNASSIGNED` and the run prints a warning. Running a module again removes its earlier export (the old unprefixed name, or the file under another pillar). Process elements (levels 1 to 4) carry **Pillar**, **Application**, **Module** and **In Scope**. In Scope comes from `data/collected/scope/process_flags.yaml` (`--flags` points at another file): Yes or No at levels 3 and 4, and Yes, No or Partial at levels 1 and 2. A missing flags file means nothing is in scope. Level 3 elements also carry **Primary Role**. Roles, actors and services carry none of these. The Source properties are unchanged.

Automated steps are modeled as BusinessProcess (served by an application service) rather than ApplicationProcess because ArchiMate does not allow a business process to be composed of application processes, and the L3-to-L4 composition chain matters more for fit-gap tracing.

## Tools

- **BPMN:** open `.bpmn` files in Camunda Modeler or at demo.bpmn.io. As far as I know, Visio does not import BPMN 2.0 XML natively.
- **ArchiMate (Archi 5.7):** File > Import > Open Exchange XML Model. `archi_check.py` replicates Archi 5.7's importer and model-checker rules (from the release_5.7.0 source, stored in `xsd/archi-5.7/`): known types, integer bounds and bendpoints, element-only node references, connection ends matching relationship ends, recognised viewpoint names, allowed relationships and viewpoint concepts, children inside parents. Archi 5.7 does not schema-validate on import, so passing the XSD alone is not enough; run both checks. Nested elements (steps inside a role) hide their Assignment/Composition connections under Archi's default preferences; change the nested-connection setting in Archi's Connections preferences if you want them drawn (exact label may vary by version). On the L1–L3 overview, each L3 process that has an L4 flow is a View Reference: double-click it to open that flow. Archi only imports this link from a Label node with a `viewRef`; a `viewRef` on the process element itself is dropped.
- **Mermaid:** the review `.md` renders on GitHub, in most Markdown viewers, and in Claude artifacts.
- **Excel:** see the How to Use sheet.

## Layout limits

Diagrams are auto-laid out: columns follow the longest path from the start event, lanes are ordered external > human > system, and edges are routed orthogonally around shapes. Dense flows with several loops or merges (for example, C2C-BIL-02) are legible but not publication-tidy. Treat the generated layout as a starting point. If you hand-tidy a BPMN file, note that regenerating it overwrites your changes, so tidy only after the content is final.

## Adding a new guide

0. For a guide with a usable PDF outline, `python build_guide_skeleton.py --out ../../data/collected/catalog` builds the L1 to L3 skeleton (chapters, sections, printed pages, part numbers) from the downloaded PDFs; edit its `SPECS` to add a guide. Then continue from step 4.
1. Copy `data/collected/catalog/c2c.yaml` to `data/collected/catalog/<guide>.yaml` and set the `guide:` block (pick a new 3-letter ID, e.g. P2P).
2. Build L2 from the guide's chapters and L3 from its sections. Record the printed page for each.
3. Reuse role keys from `data/collected/roles/oracle_roles.yaml` and add new roles there, not in the catalog.
4. Run with `--check` until the catalog validates, then generate.
5. Add L4 `steps:` one L3 at a time and set `status: l4-draft`. Set `reviewed` only after a review.

## Questionnaire link

Questionnaires are kept as YAML (e.g. `data/collected/questionnaires/rcv_questions.yaml`) and rendered into two editions:

```
python render_questionnaire.py ../../data/collected/questionnaires/rcv_questions.yaml --out ../../data/collected/questionnaires
```

The business edition has only the questions. The analyst edition adds catalog links, notes and ID maps (previous ID to current ID, and v2 to current where a questionnaire has one).

**Questions are organized by business process.** Each section is a process and carries `process: <code>`: a catalog process such as `C2C-PAY` or `I2P-INV-09`, or, where there is no catalog yet, a proposed guide ID plus a topic such as `PRO-REQ`. Every question ID is `<process code>-Q<n>`, for example `C2C-PAY-Q4`, and keeps its pre-reorganization ID in `was:`. `data/collected/questionnaires/id_map.yaml` lists every old and new pair. The reorganization was done once, on 2026-10-04, by `local/generator/reorganize_questionnaires.py` (HCM questionnaires still use the legacy `HRS-nn` and `PRL-nn` IDs, and the renderer accepts both formats).

A questionnaire in Markdown can be linked to the catalog. Put a `*Catalog:*` line with catalog IDs under each `- **<process code>-Qn**` question. `--questionnaire` then does two things. It adds a Questionnaire Refs column to the workbook, where L4 rows inherit their L3's questions. It also reports questions with no Catalog line, references to unknown IDs (both count as errors), and L3 processes that no question covers (reference items are excluded). The same pattern works for the other module questionnaires.

## Source traceability

Each L4 step cites either a printed page in the source PDF or a `ref` (an Oracle help topic with release and URL). The workbook shows it in Source Ref / Source URL, BPMN puts it in element documentation, and ArchiMate puts it in the Source property. Refs from a release earlier than the target release should be spot-checked.

**Citing a second PDF.** A catalog can draw on more than one guide. Define the other guide under `refs` (title, release, URL, and optionally `part_no`, `file` and `guide`), then give a step, process or area `doc: <ref key>` next to its `page`: the page is then a printed page of that PDF. A `doc` on an area or process is inherited by everything beneath it unless a step sets its own `doc` or `ref`. GHR uses this for Implementing Global Human Resources (some seniority steps) and for the Journeys guide (the whole GHR-JRN area).

**ArchiMate source properties.** Every element built from a source carries separate properties, not one combined string: Source (short citation), Source Type (PDF or Web topic), Source Guide, Source Part No, Source Release, Source Page, Source URL and Source File. Part number and file come from the catalog's `guide` section (`source_part_no`, `source_file`) or the `refs` entry, and the files are listed in `data/collected/source/oracle_pdf/MANIFEST.md`. Web-topic steps have no part number, file or page. Roles also carry Oracle Predefined, and a Source where the role library records one.

## Known source limitation (C2C)

The latest full C2C guide retrievable from Oracle in this environment is the 26D PDF, downloaded via the direct PDF endpoint (`?download=1`). The 27A URL currently resolves to the docs landing page rather than a full guide PDF. Use the 26D PDF as the current validated source baseline and re-check any newer release assumptions against Oracle's readiness notes before workshops.


## Discovery workflow (shared facts + answer capture)

`data/collected/discovery.yaml` lists any number of catalogs (`catalogs:`, one fit-gap workbook each) and questionnaire modules. Questions may reference processes in any catalog; the run report shows coverage per catalog and flags references to unknown processes. A chapter that Oracle repeats across guides is modeled once and referenced from other catalogs with `shared_with: <area ID>` (e.g. I2P-CSH → C2C-CSH).

One command runs the whole cycle:

```
cd generator
python run_discovery.py --config ../../data/collected/discovery.yaml
```

Each run does the following, and saves the fact state only after every step succeeds:

1. **Facts.** Reads `data/collected/facts/shared_facts.yaml`. Any **Confirmed** fact whose value differs from its last confirmed version gets a new version in `data/collected/facts/.fact_state.json`. People edit the YAML; only the pipeline writes the state file.
2. **Questionnaires.** Renders the business and analyst editions with current fact values. The business edition shows only *confirmed* values, and `[to be confirmed by <owner>]` for the rest. The analyst edition shows the current value with its status.
3. **Answer capture workbook** (`data/collected/answers/<PREFIX>_answers.xlsx`). Rebuilds the workbook and puts back every value a BA typed, matched by Question ID. It also:
   - stamps each new answer with the fact values it was given against;
   - marks answers **Stale** when a fact they depend on is confirmed with a different value;
   - moves rows for retired questions to the Archive sheet, answers included.
4. **Fit-gap workbook.** Rebuilds `dist/web/output/by_application/OFC/ERP/C2C/ERP_C2C_fit_gap.xlsx`, keeping every value typed into its input columns (matched by Catalog ID), and fills a **Linked Answers** column (e.g. "2 captured, 1 stale, 3 open"). Values on catalog IDs that no longer exist move to its Archive sheet. The pillar prefix matches the ArchiMate file; an earlier `<MODULE>_fit_gap.xlsx` in that folder is read once for typed values, then backed up and removed.
5. **Outputs.** Writes `data/collected/answers/run_report.md` (stale answers, disagreements grouped by fact owner, facts still unconfirmed) and `data/collected/answers/<PREFIX>_context_pack.md` (facts, questions and answers in one file to paste into an approved AI tool). Also writes `<PREFIX>_config_context.md` for every catalog (PREFIX is the catalog's guide ID, such as CFG or XAP-RPT), into `data/collected/answers/` only (it can carry interview answers, so it is never written into the published `dist/web/output/` tree). An AI uses it to interview the business and work out which configuration tasks are needed: the candidate tasks (the same rule as the viewer's Configuration & Support group), their L4 steps, linked questions and answers, and confirmed facts, plus interview rules and a result table. All modules are in scope during analysis, so it carries no scope notes and filters nothing.

Every workbook is copied to a `.backup/` folder before it is rewritten.

**Rules that keep it safe**

- **Question IDs are frozen** in the question YAML.
  - Never renumber or reuse an ID once a questionnaire has gone out.
  - To add a question, put it in the right process section and leave out its `id`; the renderer assigns the next free `<process code>-Q<n>`. Then write that ID into the YAML. To move a question to another process, give it a new ID and note the old one in `was:`.
  - To retire a question, delete it. Its answers move to the Archive sheet.
- **Only the owning module changes a fact.**
  - Confirm a fact by setting `status: Confirmed` and filling `confirmed_by` and `confirmed_date`.
  - Editing a Draft value never makes answers stale.
- **Clearing a Stale answer.** Re-check the answer with the respondent, then set **Re-stamp?** to Yes. The next run re-stamps the answer against the current facts.
- **One editor per workbook at a time.** Keep the files in a SharePoint library with versioning on, and check a file out before editing it.
- **Prefill is keyed by question ID.** Frozen IDs keep it aligned.

**Tests**

`python tests/test_discovery.py` runs the full cycle on a throwaway copy and checks:
- typed values survive regeneration;
- only confirmed changes make answers stale, and only the dependent ones;
- placeholders give way to confirmed values in the business edition;
- disagreements reach the owning module;
- re-stamping clears Stale;
- retiring a question leaves other IDs in place;
- new questions get the next free ID.


## Collecting answers with an AI agent

Answers can be collected in two ways. Both end in the same place, the consolidated questionnaire workbook, so stale-answer tracking, prefill and fact checks work the same either way. Use only an AI tool your organization has approved for this material (see the classification note at the top).

| Mode | Who asks | Who enters the answer | `Answer Source` value |
|---|---|---|---|
| **A. Agent-led** | The AI agent asks the business respondent directly | The agent records it, the respondent confirms the wording, and the BA reviews it before the next run | `AI-assisted (BA reviewed)` |
| **B. BA-led** | The BA, prompted by the agent in the interview | The BA types or approves each answer | `BA` (or `AI-assisted (BA reviewed)` if the agent drafted the wording) |

**What the agent is given.** The `<PREFIX>_context_pack.md` from the latest run: confirmed facts, the questions for the respondent's process, answers already captured, and prefill. Use the business edition wording of each question, never the analyst notes, and show only confirmed fact values. Unconfirmed facts appear as `[to be confirmed by <owner>]`, as in the business edition.

**What the agent does, one question at a time**

1. Show what is already known for the question: the earlier answer (who, when, status), its notes, the prefill value and any related shared answer or confirmed fact. Then ask the question as worded, with its ID (`<process code>-Q<n>`), as a confirmation review: confirm, correct or add. Keep the earlier wording in the notes when an answer changes.
2. Ask a follow-up only to clarify. Do not suggest answers the respondent has not given.
3. Read the answer back and get a yes before recording it. In mode B the BA decides instead.
4. Record, against the question ID: **Answer** (the respondent's words, lightly tidied), **Evidence / Interview Notes** (documents, systems or examples mentioned), **Respondent**, **Interview Date**, **Answer Source**.
5. If the respondent does not know, record "Unknown" in the notes with the name of who does, and leave the answer blank.
6. If the answer contradicts a shared fact, do not change the fact. Record the answer, flag the disagreement in the notes, and leave the fact to its owning module.

**Passing, and choosing by process.** The respondent or BA can say "pass" to move to the next question. A passed question is left exactly as it was, so it stays Unanswered, Captured or Stale, and the agent lists passed IDs at the end of the process. The BA can ask for questions by process ID ("questions for C2C-BIL-01") or by process name ("questions about Create AR Invoices"). The context pack has a "Questions by business process" table for this.

**ArchiMate links.** Set `archimate_link_base` in `data/collected/discovery.yaml` to the base URL of the published ArchiMate model (to be confirmed, for example `https://enterprisearchitecture.client.example/v1/`). The next run puts a link of the form `<base>/<process ID>`, such as `.../v1/C2C-BIL-01`, in the process table and under each question in the context pack. While the setting is empty no links are shown. The URL pattern is an assumption and must be tested against the real site before the BA relies on it.

**Hand-back.** The agent returns the answers as rows (Question ID, Answer, Evidence / Interview Notes, Respondent, Interview Date, Answer Source) for the BA to paste into the matching sheet of `data/collected/questionnaires/Finance_Procurement_Questionnaire.xlsx`. Shared questions go on the `00 Shared` sheet. The agent never edits a workbook someone else has checked out, and never edits the question YAML.

**Review.** The BA reviews every agent-recorded answer before the next run, checking that it matches the question and that nothing was added the respondent did not say. The run then stamps it against the current facts like any other answer.

### Prompt for the BA

Open the workspace in an approved AI tool that can read its files, fill in the three bracketed items, and paste the prompt below. It assumes nothing beyond the workspace files.

````text
You are helping a business analyst (BA) collect answers to ERP discovery questions
for the business's Oracle Fusion Cloud implementation. Everything you need is in this
workspace. The files are confidential: use only what is in the workspace, and do
not copy content elsewhere.

Mode: [A = you ask the respondent directly | B = you prompt me and I enter the answers]
Module: [RCV = Receivables | APY = Payables | SHARED = cross-module questions]
Process (optional): [process code, e.g. C2C-PAY, or "all"]

Step 1. Read these files before asking anything:
- data/collected/answers/<Module>_context_pack.md: confirmed facts, questions, answers already
  captured and their status (Captured, Stale, Unanswered), and interim NetSuite prefill.
  Run the pipeline first (cd local/generator; python run_discovery.py --config ../../data/collected/discovery.yaml)
  if this file is missing or older than the facts or question files.
- local/README.md, section "Collecting answers with an AI agent".
- data/collected/answers/run_report.md, for stale answers and unconfirmed facts.
Do not read the "analyst" questionnaire editions, the .backup or archive folders,
or the policy register to quote them to the respondent.

Step 2. Choose the questions: every question for the module and process above,
grouped by process, in file order. Tell me how many there are in each status
(Unanswered, Captured, Stale) and which process you will start with.
At any time I may ask for a process, by ID ("questions for C2C-BIL-01") or by name
("questions about Create AR Invoices"). Match a name against the process names in
the "Questions by business process" table, ignoring case. If several match, list
them and ask me to pick. If none match, say so and show the closest names. Then
switch to that process's questions, in any module's context pack that lists it.
When you show a process's questions, give the ArchiMate link from that table
(and the "ArchiMate:" line under each question) so I can open the process model.
If the link column shows "-", no link is configured: say so and do not make one up.

Step 3. Ask one question at a time, using the wording and ID from the file
(<process code>-Q<n>). If the question shows a fact, state it only when it is
confirmed; otherwise say "[to be confirmed by <owner>]". Before asking, gather
everything already known for that question and show it to the respondent:
- the earlier answer, with who gave it, when, and its status;
- the evidence or interview notes recorded with it;
- the prefill (interim NetSuite) answer, saying it is from the current interim system;
- for a shared question, the answer on the shared sheet, and for a question that
  cites facts, the confirmed fact values.
Then run a confirmation review. Ask whether the earlier information is still
correct and complete:
- Unanswered: ask the question, offering the prefill to confirm or correct.
- Captured: ask the respondent to confirm, correct or add to the earlier answer.
- Stale: say which fact changed (from the Stale Reason) and ask whether the answer still holds.
If the respondent confirms with no change, keep the answer as it is and add to the
notes "Reviewed <date>: confirmed by <respondent>". If they change or add to it,
record the new answer and put the earlier wording in the notes ("Previously: ...").
Never discard earlier information silently.
- Ask a follow-up only to clarify. Never suggest an answer the respondent has not given.
- Mode A: read the answer back and get a clear yes before recording it.
- Mode B: wait for me to give or approve the wording.
- If I say "pass" (or "skip", "next"), move straight to the next question. Record
  nothing for the passed one: no answer, no note, no change of status. At the end of
  the process, list the passed question IDs and offer to return to them.
- If the respondent does not know, record "Unknown" in the notes with who does,
  and leave the answer blank. This differs from "pass", which leaves the question as it was.
- If an answer contradicts a shared fact, do not change the fact. Record the
  answer and flag the disagreement in the notes.

Step 4. After each process, or when I say "export", output a Markdown table with
one row per answered question and these columns, exactly:
Question ID | Answer | Evidence / Interview Notes | Respondent | Interview Date | Answer Source
- Respondent: name and role as stated to you. Ask once at the start.
- Interview Date: today's date, YYYY-MM-DD.
- Answer Source: "AI-assisted (BA reviewed)" in Mode A, or "BA" in Mode B
  (use "AI-assisted (BA reviewed)" there too if you drafted the wording).
- Answer: the respondent's own words, lightly tidied. Add nothing they did not say.

Step 5. Do not edit any workbook, YAML or catalog file. I will paste the rows into
data/collected/questionnaires/Finance_Procurement_Questionnaire.xlsx (shared questions on the
"00 Shared" sheet), review them, and run the pipeline.

Start with Step 1 and report back what you found.
````

After a session, the BA pastes the rows into the workbook and runs `run_discovery.py`. See the Review paragraph above.

## Consolidated questionnaire workbook

`run_discovery.py` also regenerates `data/collected/questionnaires/Finance_Procurement_Questionnaire.xlsx`, in the team's original layout: one sheet per module (ID | Category | Question | Answer / Notes) plus volume sheets. The question text is the business edition from the question YAML files.

- **Shared questions are answered once.** They appear on every module sheet that references them, but the Answer cell there is a formula reading the **00 Shared** sheet.
- **Typed answers and volumes are carried forward** by sheet and ID on every regeneration, and the previous file is backed up first.
- **An answer typed over a shared formula** on a module sheet moves to 00 Shared if that answer is empty. Otherwise the difference is listed in the run report.
- **The workbook is the BA's capture point.** Each run copies answers typed there into the module answer workbooks (`RCV_answers.xlsx`, `APY_answers.xlsx`, `SHARED_answers.xlsx`), where stale-answer tracking, prefill and fact checks live. If an answer workbook held a different answer, the workbook value wins, the earlier text is kept in **Superseded Answer**, and the run report notes it.
- **Answers that exist only in an answer workbook** (typed there before the workbook was used) still fill empty workbook cells.
- **Values typed against retired questions or volume rows** move to an **Orphaned Answers** sheet and stay there.

`import_questionnaire.py` converts a questionnaire in the original Markdown format into pipeline YAML, keeping the wording and giving every question a process-based ID (`<process code>-Q<n>`, with the source ID kept in `was:`). Every section needs a process code, either as a suffix on its heading in the source (`## Requisitions [PRO-REQ]`) or in a `--process-map` file; a worksheet needs `--worksheet-code`. A section with no code is an error and the import lists all of them. The renderer enforces the same rule: every questionnaire except the HCM ones (`LEGACY_PREFIXES` in `render_questionnaire.py`) must give every section a `process:`.


## Policy register and fact confirmation packs

- `data/collected/policy/policy_requirements.yaml` holds requirements from business policy documents (AP and Payment Approval Policy, Procurement By-law 20-205, quick reference guide). Each has its clause, linked questions, catalog processes, related fact and a fit hypothesis. The run renders `output/Policy_Requirements_Register.xlsx` and reports unknown references and requirements no question covers.
- Questions can declare `confirms_facts: [key]`. `session_packs` in `data/collected/discovery.yaml` generates a confirmation pack per group of fact owners (e.g. Finance/GL) listing each fact's current value, source, the questions that confirm it and the questions that show it to the business.
- Policy facts (approval limits, minimum approvals, payment terms, payment method, procurement thresholds and authority) are in `data/collected/facts/shared_facts.yaml` as Draft.


## Payables questionnaire v2 (APY)

`data/collected/questionnaires/apy_questions.yaml` replaces the imported PAY v1 (archived in `data/collected/questionnaires/archive/`). The prefix changed from PAY to APY with the same numbers, so question IDs can't be confused with catalog IDs such as I2P-PAY-01. v2 adds shared-fact and policy placeholders, rewrites the US-only 1099 question for CRA information returns, and adds APY-118 to APY-123 from policy and interim findings. `local/prefill/netsuite_prefill_APY.yaml` holds the interim NetSuite prefill (confidential).


## Visio drawings

`rexflow.py` also writes `<PILLAR>_<GUIDE>_process_flows.vsdx`: a contents page plus one page per L4 flow, from the same layout as the BPMN files. The Mermaid review is `<PILLAR>_<GUIDE>_review.md` in the same folder. The pillar comes from `data/collected/applications.yaml`, as it does for the ArchiMate file.
- **Built on a Visio-created template** (`local/generator/templates/visio_base.vsdx`, from the BSD-licensed vsdx Python package). Its document, style, master and window parts are reused, so the package has the structure Visio itself writes. Visio for the web rejects minimal hand-built packages; the first version failed this way.
- **Shapes:** swimlanes, rounded tasks (automated steps shaded), decision diamonds, and start/end circles. No BPMN stencils are used.
- **Shape Data:** each step carries its Catalog ID, step type, lane, source, application service and notes.
- **Connectors are Visio Dynamic connectors glued to their shapes,** so they follow when shapes move. Branch labels are connector text.
- **Verification:** automated checks cover package structure, connections and triggers, and rendering through LibreOffice's Visio importer. They haven't been opened in Microsoft Visio here.
