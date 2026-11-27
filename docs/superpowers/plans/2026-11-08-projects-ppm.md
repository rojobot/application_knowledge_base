# Projects: PPM Scope as a Viewer Filter, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add sample projects, kept in a portfolio tool called "PPM", whose business process scope is a list of the Hub's frozen catalog IDs, and use a project as a filter on every viewer page. Add the PPM and Azure DevOps applications, the XAP-PPM catalog of sample Oracle → PPM → Azure DevOps flows, and a Projects page.

**Architecture:**
- **Data.** `local/viewer/projects.yaml` is a fictional PPM extract. `local/viewer/projects.py` checks it against the registered catalogs and resolves each project's scope against the site's own `data/tree.json`.
- **Export.** `export_static.py` writes `data/projects.json` in full builds and in UI-only refreshes, like `app_overview.json` and the ITSM files. On the lite site the IDs of hidden modules are dropped before resolving. The existing leak guard checks the file with the rest of the site.
- **Filter.** A dependency-free script, `web/static/projectfilter.js`, defines `window.rexProjects`. It adds a "Project" select to the header Menu through `rexFilters.add`. `rolefilter.js` asks `rexProjects.has(id)`, so every page that already honours the Role filter also honours the project, as an AND.
- **Pages.** The Map, MDM page, breadcrumbs and the ITSM pop-up read `rexProjects` directly. `projects.html` and `projects.js` use the Capabilities two-panel layout (`cap-*` classes).
- **Details (Task 8, owner additions).** Each project also carries the roles it affects, the integrations it touches (CMDB integration IDs) and, for an implementation, its likely conversion objects (MDM tables). The Projects page builds a sample Azure Boards import CSV in the browser from `data/projects/<ID>.json`, a file per project that only the download button reads.
- **Catalog.** XAP-PPM is plain YAML, checked by `rexflow.py --check`. PPM and ADO are `status: planned` applications with no catalog of their own. They join ITSM in a new "Change and delivery" tier of the overview graphic, with four XAP-PPM connections.

**Tech Stack:**
- Python 3.11, using PyYAML (with the C loader) and unittest run by pytest
- Plain JavaScript, run under `node` for its tests
- YAML
- PHP, one constant only in the WordPress plugin

**Spec:** `docs/superpowers/specs/2026-11-08-projects-ppm-design.md`. Read it first. It builds on `docs/superpowers/specs/2026-11-08-itsm-cmdb-design.md` and on the plan `docs/superpowers/plans/2026-11-08-itsm-cmdb.md`.

## Plan notes (spec and code conflicts, and how this plan resolves them)

1. **Run order.** This plan assumes that two pieces of work are committed before Task 1 starts:
   - the MDM page and capability (commit `125cd91`)
   - the whole ITSM/CMDB plan (`docs/superpowers/plans/2026-11-08-itsm-cmdb.md`, Tasks 1 to 6)

   Every anchor below was taken from the committed code or from the ITSM plan's text. Task 0 checks this and stops if the anchors are not there.
2. **`NAV_PAGES` is in `export_static.py`, not in `publish_static.py`.** `publish_static.py` only wraps the export. The menu item is added in `export_static.NAV_PAGES`.
3. **The spec's new role `PROJECT_MGR`.** `oracle_roles.yaml` already has `PROJ_MANAGER`, "Project Manager", which is Oracle-predefined. That is the person who creates the project in Oracle Project Management (XAP-PPM-PRJ-01). A second key for the same job role would split the Roles page, so the plan reuses `PROJ_MANAGER`. The new roles are `PMO_ANALYST` and `SYS_PPM`. `test_ppm_catalog.py` asserts that `PROJECT_MGR` does not exist.
4. **"Oracle↔PPM steps use OIC and PPM↔ADO steps use AIS".** The role library has no OIC or AIS lane. XAP-SVC, for example, runs its AIS steps in `SYS_IT`. XAP-PPM follows that precedent:
   - Integration steps use lane `SYS_IT`.
   - The step's `ref` (`oic` or `ais`) names the transport, and its notes start with `Transport: OIC` or `Transport: AIS`.
   - The test checks every `SYS_IT` step against an explicit table.
5. **PPM and ADO need ITSM support groups.** The ITSM plan's `validate_requests` requires a default group in `itsm_requests.yaml` `support.applications` for every application in `pillars.yaml`. The spec does not mention this. The plan makes three additions in the same commit that adds the applications:
   - a group `PMO` "Project management office (PPM)", owner `PMO_ANALYST`
   - `PPM: PMO` and `ADO: DEVOPS`
   - the module override `XAP-PPM: PMO`
6. **The ITSM plan's test `test_itsm_is_in_the_back_office_with_one_connection`** asserts that ITSM is in the back office and that no connection starts at ADO. Spec §1 supersedes both, so Task 2 replaces that test. These texts also change:
   - The ITSM plan's text "Azure DevOps is not drawn" in `app_connections.yaml`.
   - The `SYS_ADO` note "Not drawn as an application".
7. **The loader "rejects IDs that are not in the tree".** The tree differs per site:
   - The lite tree has no POSSE.
   - A UI-only refresh keeps the last full build's tree, which has no XAP-PPM yet.

   So `load_projects` checks IDs against the registered catalogs (`discovery.yaml`). `resolve_scope` then resolves against the site's own tree, and what that site does not publish simply resolves to nothing. The spec's signatures are kept. `resolve_scope(project, tree)` returns the tuple `(process IDs, step exclusions)`.
8. **MDM by project.** The MDM tables name their source applications in free text: `authoring_system`, attribute group `owner`, `xrefs[].system` and `inputs[].system`. Examples are "Oracle Procurement", "Octave EAM" and "Dynamics 365". `projects.py` maps these names to application IDs with a short table (`MDM_SYSTEMS`), and each project carries `mdm_tables`. The control tables name no source application. They serve every table, so they are always kept.
9. **Step exclusions.** A step exclusion (`STP:<process>/<step>`) leaves the process in scope. It is taken off the project's step count and listed in `exclude_steps`. The viewer filters at process level, as the Role filter does. The process page still lists every step. The spec asks for no more than this.
10. **Breadcrumbs.** The spec names Capabilities, Business Processes, Map and MDM. The Tiles view (`tiles.html`) is the Business Processes tile view, so it gets the "Project: <name>" crumb too.
11. **Pillar `PRJ` under XAP.** It has the same ID as the Oracle module `PRJ`. Pillar and module IDs are separate namespaces in the viewer: Oracle already has a pillar `PSR` and a module `PSR`. The lane pool key is the pillar ID `PRJ`. The fit-gap path is `XAP/PRJ/XAP-PPM/PRJ_XAP-PPM_fit_gap.xlsx`.
    Erratum: the pillar was renamed `PJD` at release, because id_check requires pillar IDs to differ from module IDs. The lane pool key and the fit-gap path now use `PJD`.
12. **The Map.** "Applications with nothing in scope are dimmed" covers two things:
    - the application tiles on the Map root, as tiles with class `dimmed` and no link
    - the boxes in the overview graphic (`ao-dim`)

    The drill-down already leaves out branches with no matching process while a filter is on, and `rexRoleFilter.active()` now includes the project.
13. **Owner additions (2026-11-08), Task 8.** These are not in the spec: roles affected, integrations touched, likely conversion objects, and the "Download work items (CSV)" button. The owner approved them after the spec. Notes 14 to 20 record the decisions they needed.
14. **The Azure Boards CSV follows Microsoft Learn.** The page is "Export, update, and import bulk work items with CSV files": https://learn.microsoft.com/en-us/azure/devops/boards/queries/import-work-items-from-csv (read 2026-11-08). These rules apply:
    - **Parent and child.** The FAQ "Can I import a CSV file that has parent-child links?" adds children by indenting title columns: `ID,Work Item Type,Title 1,Title 2,...`. A child row leaves `Title 1` empty and puts its title in `Title 2`, under its parent's row.
    - **ID.** New work items leave `ID` empty ("Leave the ID field empty for any new work items"). The page's "Import new work items" section says to leave the ID column out, but its hierarchy example needs it, so the file keeps it, empty.
    - **Columns.** The requested columns `Work Item Type, Title, Area Path, Tags, Description` therefore become `ID,Work Item Type,Title 1,Title 2,Area Path,Tags,Description`. The Epic's title is in `Title 1`, and its User Stories' titles are in `Title 2`.
    - **Area paths.** The import does not create them. The Area Path value `<ado_project>\<module ID>` must exist in the ADO project first, and the page says so.
15. **At most 1,000 work items per import.** The Learn page says so. Large projects are split into parts, and a process's Epic and its User Stories always stay in the same file. On the published trees the counts of Epics plus User Stories are:

    | Project | Work items | Files |
    |---|---|---|
    | PRJ-27-001 | 5,791 | 6 |
    | PRJ-27-002 | 4,525 | 5 |
    | PRJ-27-003 | 5,700 | 6 |
    | PRJ-27-004 | 7,816 | 8 |
    | PRJ-27-005 | 7,639 | 8 |

    With one file, the button saves it at once. With more, it shows one button per part.
16. **User Story is the Agile process type.** The Scrum process calls it Product Backlog Item, and CMMI calls it Requirement (Learn, "Process template differences"). The file says "Agile process". The ADO process template is not chosen.
17. **Where the step names live.** The requirement allowed this choice. With every step's ID and name, `data/projects.json` would grow by about 2.1 MB, and every page loads that file for the Project filter. So the step lists go in one file per project, `data/projects/<ID>.json`, which only the button reads. Measured on the published trees of build `20261107`:
    - Work items files: 242 KB, 322 KB, 382 KB, 534 KB and 731 KB, about 2.2 MB per site.
    - `data/projects.json`: 75.7 KB before Task 8, and 91.1 KB with the roles, integrations and conversion objects (90.3 KB on lite).
    - The leak guard found 0 hits on lite in all six files.
    - The first site takes about 26 s, because the catalogs are read once into `catalog_detail`. The second site takes 4 s.
18. **Roles affected.** A role counts a process when it is the process's `primary_role`, or the lane of one of its steps that is not excluded. It also counts each such step. These are left out:
    - lanes of kind `system`, or with a key starting `SYS_`. That drops `REX` too, which is a system.
    - the lanes of a hidden application on lite (for example `POSSE_USER`)

    External parties (Customer, Supplier) stay, because they act in the flows.
19. **Integrations touched.** A line counts when its `catalog` module is in scope, or when one of its ends is an application that owns a module in scope. `PURVIEW` stands for the PUR-GOV module. A `to: ALL` line counts through its catalog or its `from`. The IDs come from `cmdb.integration_ids`, numbered before any site filtering, so they match `data/cmdb` on both sites. On lite, lines to or from POSSE are dropped, and the IDs of the others do not shift.
20. **Likely conversion objects, and one catalog read.** Conversion objects are `projects.mdm_tables(apps, mdm_doc)` (Task 3, the MDM page's filter in Task 5) limited to the domain, procurement and composite groups (`mdm_model.DOMAIN_GROUPS` plus `"composite"`). They are shown only for `type: implementation`. `catalog_steps` (Task 3) is now derived from the new `catalog_detail`, so the step counts and the new details come from one read of each catalog.

## Global Constraints

- **Placeholder name.** "PPM" stands for the portfolio tool until one is chosen. Both new applications go in `local/viewer/pillars.yaml` with `status: planned` and no catalog of their own (`pillars: []`). Their flows are in XAP-PPM. The applications are:
  - `PPM`, named "PPM (project portfolio tool)", with a note that says the product is not chosen
  - `ADO`, named "Azure DevOps"
- **Catalog.** The catalog file is `data/collected/catalog/xap-ppm.yaml`, module `XAP-PPM`, under application `XAP`, pillar `PRJ` "Projects, portfolio scope and delivery".
  - Every process is `status: l4-draft` and `relevance: review`, as in XAP-RPT.
  - It is checked by `rexflow.py --check`.
  - `refs` are short descriptions of each system's documented capability. No guide PDF is downloaded.
  - The L3 IDs are:
    - `XAP-PPM-PRJ-01`
    - `XAP-PPM-SCP-01` and `XAP-PPM-SCP-02`
    - `XAP-PPM-ADO-01` and `XAP-PPM-ADO-02`
    - `XAP-PPM-CLS-01`
- **Map tier.** `local/viewer/app_connections.yaml` gets the tier `{id: delivery, name: Change and delivery, apps: [PPM, ADO, ITSM]}` after `reporting`. ITSM moves there from the back office. The new nodes are `PPM: {label: PPM}` and `ADO: {label: Azure DevOps}`.
- **Connections.** There are four, all `catalog: XAP-PPM`:
  - ORACLE → PPM via OIC: "Project created in Oracle Project Management"
  - PPM → ADO via AIS: "Business process scope published as Azure Boards work items"
  - ADO → PPM via AIS: "Work item status and progress"
  - PPM → ORACLE via OIC: "Percent complete and milestone status for the Oracle project"
- **Roles and lanes.**
  - New: `PMO_ANALYST` and `SYS_PPM`.
  - Reused: `PROJ_MANAGER` (Plan note 3), `PROCESS_OWNER`, `CHANGE_MGR`, `DEVOPS_ENG` and `SYS_ADO` (from the ITSM plan), and `SYS_PROJ` and `SYS_IT`.
  - New lane pool `PRJ`.
  - Registered in `discovery.yaml` like XAP-RPT.
- **Sample projects** (`local/viewer/projects.yaml`, fictional):

  | ID | Name | Type |
  |---|---|---|
  | `PRJ-27-001` | ERP Phase 1 implementation | implementation |
  | `PRJ-27-002` | HCM implementation with UKG | implementation |
  | `PRJ-27-003` | Oracle 26D quarterly upgrade | upgrade |
  | `PRJ-27-004` | EAM–Oracle procurement integration | integration |
  | `PRJ-27-005` | Customer service integrations | integration |

  - The types are implementation, upgrade and integration. The statuses are proposed, active and closed.
  - The fields are `id`, `name`, `type`, `status`, `sponsor_role`, `start`, `end`, `oracle_project`, `ado_project` and `scope: {modules, processes, exclude}`.
  - Sample projects never change `in_scope` in `process_flags.yaml`.
- **Scope resolution.** A project's scope is all processes of each listed module, plus each listed process, minus each exclusion. A step exclusion (`STP:<process>/<step>`) removes only that step.
- **Export.** `data/projects.json` is `{build, sample, note, types, flows, projects: [{..., processes: [...], counts}]}`.
  - Full builds write it in both sites, from the site's own tree.
  - UI-only refreshes rebuild it from the site's own `data/tree.json`, like `app_overview.json`.
- **Project filter.** A "Project" select in the header Menu, under Filters, added with `rexFilters.add`.
  - It is saved like the other filters (`rexStore` key `project`), set by `?project=<id>`, and cleared by "Clear all".
  - It combines with Role and "In scope only" as an AND.
  - When a project is selected:
    - Trees and tiles show only the project's processes, and empty modules and pillars are hidden.
    - The Map dims applications with nothing in scope.
    - The MDM page shows only the tables the project's applications feed.
    - Breadcrumbs start with "Project: <name>".
- **Projects page.** `projects.html` and `projects.js`, with the menu item "Projects" after Map.
  - It uses the two-panel `cap-*` layout. Projects are grouped by type on the left.
  - It is labelled "Sample projects", and the data is fictional.
  - The right panel holds:
    - ID, name, type, status, sponsor and dates
    - the Oracle and ADO project names
    - scope counts (modules, processes, steps)
    - ADO area paths, one per module
    - a link to the XAP-PPM flows
    - an "Apply as filter" button
- **ITSM pop-up.** When a project is active, the sample ticket's location block adds "Project: <id> <name>", and change routing names the project's ADO project. Change routing always names the ADO application.
- **WordPress.** Add the view `projects` in `wp_views.py`, in `settings.php` `REX_HUB_VIEWS`, and in the plugin header and readme. `deploy_wp.py` `PAGE_TITLES` gets `"projects": "Projects"`.
- **Projects page details (owner additions, Task 8).**
  - **"Roles affected (training audience)".** The distinct people roles in the in-scope processes (`primary_role`) and steps (lanes), with process and step counts. System lanes (`SYS_*`) are left out.
  - **"Integrations touched".** The `app_connections.yaml` lines whose catalog module is in scope, or whose end application owns a module in scope. They are shown as CMDB IDs `INT:<catalog>/<from>-<to>-<n>` from `cmdb.integration_ids`, with their `via` and `what`.
  - **"Likely conversion objects".** Implementations only. The MDM domain and procurement tables and their 360 composites that the in-scope applications feed, from `mdm_model.py` through the Task 5 filter (`projects.mdm_tables`).
  - **"Download work items (CSV)".** Labelled "Sample import file". It builds an Azure Boards import file in the browser, and nothing is sent.
    - Columns: `ID,Work Item Type,Title 1,Title 2,Area Path,Tags,Description` (Plan note 14).
    - One Epic per in-scope process: title `<process ID> <name>`, tag `PRC:<id>`.
    - One User Story per in-scope step, without the excluded steps: tag `STP:<pid>/<sid>`.
    - Area Path `<ado_project>\<module ID>`.
    - At most 1,000 work items per file.
- **Lite site.** The lite site must never contain POSSE. Scope IDs from hidden applications are dropped before export, and project names and notes must not name a hidden application. The leak guard (`visibility.py --site lite`) covers `data/projects.json`, `data/projects/<ID>.json` and the projects page. Hidden applications' roles, integrations and tables are dropped.
- **Out of scope.** No real PPM or Azure DevOps connection, no editing of projects in the viewer, and no change to the real scope flags.
- **Working rules:**
  - Edit existing files with the Edit tool, so mixed CRLF and LF line endings are kept. The one exception is the script that adds a script tag to ten pages (Task 5). It reads and writes bytes and keeps each file's own line ending.
  - Hooks may ask you to state facts before Bash, Write or Edit. State them briefly and retry.
  - Commit after each task, adding the named files only (never `-am`). End every commit message with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. The two `-m` arguments below do that.
  - Do not push, and do not deploy to WordPress. A WordPress deploy needs the owner to switch Wordfence off first.
  - Never start a full build (about 50 minutes) without asking the owner.
  - `$SCRATCH` in a command means the session scratchpad directory. Write temporary files there, never in the repository.
  - Tests run from `local/`: `cd local && python -m pytest tests/<file> -q`.

## Notes from planning (measured 2026-11-08)

- **Prototype.** Planning wrote these files in the scratchpad and ran them there against the repository's data:
  - `xap-ppm.yaml`, `projects.yaml`, `projects.py`, `projectfilter.js` and `projects.js`
  - the `map.js` and `mdm.js` edits
  - `test_ppm_catalog.py` and `test_projects.py`

  The results:
  - `rexflow.py --check` on the catalog, with the two new roles added to a copy of the roles file: `catalog OK: XAP-PPM — 4 areas, 6 L3 entries, 54 L4 process steps`.
  - `test_ppm_catalog.py`: the 9 `CatalogTests` passed. The 6 `RegistrationTests` need the repository edits of Task 1.
  - `test_projects.py`: 16 passed.
  - The node runs of `projectfilter.js`, `projects.js` and the edited `map.js` and `mdm.js` gave the results asserted in Tasks 5 and 6.
- **Size and time.** `projects_payload` ran on the published trees of build `20261107` (`dist/web/data/tree.json` and `dist/web-lite/data/tree.json`).
  - `data/projects.json` is about 75.7 KB per site. The leak guard found 0 hits on lite.
  - The first run takes about 12 s, because it loads the catalogs of about 25 modules for the step counts. The second site takes 1.5 s, because the catalogs are cached.

  | Project | Modules | Processes | Steps | Applications |
  |---|---|---|---|---|
  | PRJ-27-001 | 7 | 490 | 5,301 | ORACLE, XAP |
  | PRJ-27-002 | 5 | 582 | 3,943 | ORACLE, XAP |
  | PRJ-27-003 | 4 | 444 | 5,256 | ORACLE |
  | PRJ-27-004 | 4 | 1,074 | 6,742 | ORACLE, EAM, XAP |
  | PRJ-27-005 | 8 | 1,423 | 6,216 | D365, XAP |

  The lite figures are the same: no sample project names POSSE, and the XAP-FIN POSSE feed processes stay, redacted.
- **Task 8 prototype.** These were applied to scratch copies and run there:
  - the `projects.py` and `projects.js` edits
  - the new `test_projects.py` block: 23 passed with the 16 of Task 3
  - `ProjectDetailScriptTests`: 3 passed under node
  - Task 6's `ProjectsScriptTests` with the two changed lines

  `cmdb.py` did not exist yet, so a stub with the ITSM plan's `integration_ids` and `safe_name` stood in for it. Sizes and times are in Plan note 17.
- **UI-only refresh.** XAP-PPM is a new catalog, and PPM and ADO are new applications. The following reach the sites only after a full build (about 50 minutes):
  - the catalog in the trees
  - the PPM, ADO and ITSM boxes in the graphic
  - `APP:PPM` and `APP:ADO` in the CMDB
  - the Projects page link to the flows

  Until that build, `flows.path` is `""` and the page says so. The UI-only refresh in Task 9 still publishes the page, the filter and `data/projects.json`.

## File map

| File | Action | Task |
|---|---|---|
| `data/collected/catalog/xap-ppm.yaml`, `local/tests/test_ppm_catalog.py` | Create | 1 |
| `data/collected/roles/oracle_roles.yaml`, `data/collected/roles/lane_pools.yaml`, `data/collected/discovery.yaml`, `local/viewer/pillars.yaml`, `local/viewer/web/static/capabilities-data.js`, `local/viewer/itsm_requests.yaml` | Modify: roles, pool, registration, applications, support groups | 1 |
| `local/viewer/app_connections.yaml`, `local/tests/test_app_overview.py`, `local/tests/test_itsm_catalog.py`, `local/tests/test_cmdb.py` | Modify: delivery tier, four connections, tests | 2 |
| `local/viewer/projects.yaml`, `local/viewer/projects.py`, `local/tests/test_projects.py` | Create | 3 |
| `local/viewer/export_static.py`, `local/viewer/export_checks.py`, `local/tests/test_viewer_static.py` | Modify: export wiring | 4 |
| `local/tests/test_projects_page.py` | Create (Task 4), extend (Tasks 5, 6 and 8) | 4, 5, 6, 8 |
| `local/viewer/web/static/projectfilter.js` | Create | 5 |
| `local/viewer/web/static/rolefilter.js`, `data.js`, `app.js`, `capabilities.js`, `tiles.js`, `map.js`, `mdm.js`, `app.css`, ten page templates | Modify: filter and breadcrumbs | 5 |
| `local/viewer/web/projects.html`, `local/viewer/web/static/projects.js` | Create | 6 |
| `local/viewer/wp_views.py`, `wordpress/rex-hub/includes/settings.php`, `wordpress/rex-hub/rex-hub.php`, `wordpress/rex-hub/readme.txt`, `local/wordpress/deploy_wp.py`, `local/tests/test_deploy_wp.py`, `local/tests/js/no_page_literals.test.mjs` | Modify: menu and WordPress view | 6 |
| `local/viewer/web/static/itsm.js`, `local/tests/test_itsm_page.py` | Modify: project line and ADO routing | 7 |
| `local/viewer/projects.py`, `local/viewer/web/static/projects.js`, `local/viewer/web/static/data.js` | Modify: roles, integrations, conversion objects, work items, CSV | 8 |
| `local/viewer/export_static.py`, `local/viewer/export_checks.py` | Modify: `data/projects/<ID>.json`, admin-only check | 8 |
| `local/tests/test_projects.py`, `local/tests/test_projects_page.py`, `local/tests/test_viewer_static.py` | Modify: Task 8 tests | 8 |
| `docs/superpowers/specs/2026-11-08-projects-ppm-design.md` | Modify: status line only | 9 |

---

### Task 0: Pre-flight (the controller runs this, not a subagent)

**Files:** none changed.

**Interfaces:**
- **Consumes:** the committed MDM work, and the committed results of the ITSM/CMDB plan. The anchors are listed in the script below.
- **Produces:** a go or no-go decision, and the baseline test result.

- [ ] **Step 1: Check that the MDM and ITSM work is committed.** Run from the repository root:

```bash
for f in local/viewer/mdm_model.py local/viewer/web/mdm.html local/viewer/web/static/mdm.js local/tests/test_mdm_page.py \
         local/viewer/cmdb.py local/viewer/itsm_requests.py local/viewer/itsm_requests.yaml local/viewer/web/static/itsm.js \
         data/collected/catalog/itsm-svm.yaml local/tests/test_cmdb.py local/tests/test_itsm_page.py local/tests/test_itsm_requests.py \
         local/tests/test_itsm_catalog.py; do git ls-files --error-unmatch "$f" > /dev/null 2>&1 || echo "NOT COMMITTED: $f"; done
git status --porcelain -- local/viewer data/collected/roles data/collected/discovery.yaml data/collected/catalog local/tests wordpress local/wordpress
```

Expected: no `NOT COMMITTED` line, and no output from `git status`. If either appears, **stop**. Report which work is missing and do not start Task 1.

- [ ] **Step 2: Check every anchor this plan edits.** Write this script to `$SCRATCH/preflight_projects.py` and run `python "$SCRATCH/preflight_projects.py"` from the repository root.

```python
"""Pre-flight for the Projects plan: each anchor text the plan edits must appear the given number of times."""
import sys
from pathlib import Path

ANCHORS = {
    "data/collected/roles/oracle_roles.yaml": [
        ('    note: "Azure Boards, Repos and Pipelines used for changes (ITIL-18, 2026-11-08). Not drawn as an application"', 1),
        ("  PROJ_MANAGER:", 1), ("  PROCESS_OWNER:", 1), ("  CHANGE_MGR:", 1), ("  DEVOPS_ENG:", 1), ("  SYS_PROJ:", 1), ("  SYS_IT:", 1)],
    "data/collected/roles/lane_pools.yaml": [("  RPT: [FABRIC_ADMIN,", 1), ("  SVM: [", 1)],
    "data/collected/discovery.yaml": [("    fit_gap: ../../dist/web/output/by_application/XAP/RPT/XAP-RPT/RPT_XAP-RPT_fit_gap.xlsx", 1)],
    "local/viewer/pillars.yaml": [("  - id: XAP\n", 1), ("        modules: [XAP-RPT]", 1),
                                  ("for every application (see docs/Fabric_Scope_Proposal.md).", 1)],
    "local/viewer/web/static/capabilities-data.js": [('    modules: ["PRJ", "PJC", "PEM", "PPR", "PJB", "GRM"] },', 1)],
    "local/viewer/itsm_requests.yaml": [
        ('  - {id: ITSM_ADMIN, name: "ITSM administration", owner_role: SUPPORT_ANALYST}', 1),
        ("                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION}", 1),
        ("  modules: {XAP-RPT: DATA_PLATFORM}", 1),
        ('      - {stage: "An Azure Boards work item is linked to the ticket", process: ITSM-SVM-CHG-01}', 1)],
    "local/viewer/app_connections.yaml": [
        ("  - {id: back, name: Back office, apps: [ORACLE, EAM, UKG, ITSM]}", 1),
        ("  - {id: reporting, name: Reporting and analytics, apps: [FABRIC, PURVIEW]}", 1), ("  ITSM: {label: ITSM}", 1),
        ("the ITSM imports the CMDB export. Azure DevOps is not drawn.", 1),
        ('  - {from: ITSM, to: ALL, via: AIS, what: "Tickets reference CMDB CIs (the catalog export)", catalog: ITSM-SVM}', 1)],
    "local/tests/test_itsm_catalog.py": [("    def test_itsm_is_in_the_back_office_with_one_connection(self):", 1)],
    "local/tests/test_app_overview.py": [
        ('        self.assertEqual(tiers, ["Front office", "Back office", "Reporting and analytics", "Integration"])', 1),
        ('            self.assertIn(conn["catalog"], registered, conn)', 1)],
    "local/tests/test_cmdb.py": [("    def test_every_support_group_named_exists(self):", 1)],
    "local/viewer/export_static.py": [
        ("from mdm_model import mdm_payload  # noqa: E402", 1), ("def site_visibility(site: str) -> Visibility:", 1),
        ('        write_json(stage / "data" / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page', 1),
        ('    write_json(data / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page', 1),
        ('NAV_PAGES = [("Home", "index.html"), ("Map", "map.html"), ("Capabilities", "capabilities.html"), ("MDM", "mdm.html"), ("Processes", "processes.html"),', 1),
        ("write_service_from_site(stage, out, build_id, vis)", 1)],
    "local/viewer/export_checks.py": [
        ('        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json"):', 1),
        ("        # The CMDB files (cmdb.py) name a process as PRC:<id> and a step as STP:<id>/<step>.", 1)],
    "local/viewer/cmdb.py": [("def integration_ids(connections: list) -> list:", 1), ("def safe_name(identifier: str) -> str:", 1)],
    "local/viewer/mdm_model.py": [('DOMAIN_GROUPS = ("domain", "procurement")', 1)],
    "local/tests/test_viewer_static.py": [
        ('        rebuilt = [k for k in data_after if k in ("data/app_overview.json", "data/itsm.json") or k.startswith("data/cmdb/")]', 1),
        ('        self.assertEqual(sorted(rebuilt), ["data/app_overview.json", "data/cmdb/index.json", "data/itsm.json"])', 1),
        ("    def test_nothing_confidential_is_published(self):", 1),
        ("        self.site = Path(self.tmp.name)\n\n    def test_extensions_reject_python_and_yaml(self):", 1)],
    "local/viewer/web/static/data.js": [('    mdm: () => getJson("data/mdm.json"),', 1)],
    "local/viewer/web/static/rolefilter.js": [
        ("    has: (id) => (!ids || ids.has(id)) && (!window.rexFacets || window.rexFacets.has(id)),", 1),
        ("    active: () => Boolean(ids) || Boolean(window.rexFacets && window.rexFacets.active()),", 1)],
    "local/viewer/web/static/app.js": [
        ('  } else crumb.textContent = "Business processes";', 1),
        ("  crumb.textContent = [proc.application, proc.pillar, `${proc.module_id} ${proc.module_name}`, proc.area_name].filter(Boolean).join(\" / \");", 1)],
    "local/viewer/web/static/capabilities.js": [
        ('  mainEl.append(el("div", "cap-crumb", ["Business capabilities", cap && cap.name, mod && modLabel(mod)].filter(Boolean).join(" › ")));', 1)],
    "local/viewer/web/static/tiles.js": [("  crumbsEl.replaceChildren();\n", 3), ('const crumbsEl = document.getElementById("crumbs");', 1)],
    "local/viewer/web/static/map.js": [
        ('  nav.setAttribute("aria-label", "Breadcrumb");\n  const trail = [{ name: "Map", ids: [] }];', 1),
        ("function mapFiltering() {\n  return scopeOnlyEl.checked || l4OnlyEl.checked || rexRoleFilter.active();\n}", 1),
        ("  }).then(() => { if (body.hidden) section.hidden = true; });", 1),
        ("    const pillars = shownPillars(a);\n    if (mapFiltering() && !pillars.length) continue;", 1),
        ("    if (!overviewEl) overviewEl = overview();\n", 1)],
    "local/viewer/web/static/mdm.js": [
        ("const tablesIn = (group) => doc.tables.filter((t) => t.group === group.id);", 1),
        ('  totalEl.textContent = plural(doc.tables.length, "table");', 1),
        ('  nav.setAttribute("aria-label", "Breadcrumb");\n  const trail = [{ name: "MDM", hash: "#" }];', 1),
        ('plural(at.group ? tablesIn(at.group).length : doc.tables.length, "table")', 1),
        ('    for (const group of doc.groups) {\n      const box = el("section", "cap-section");', 1),
        ('window.addEventListener("popstate", () => { if (!location.hash) render(); });\nstart();', 1)],
    "local/viewer/web/static/app.css": [('html[data-theme="dark"] .itsm-dialog .facts li { color: var(--ink); }', 1)],
    "local/viewer/web/static/itsm.js": [
        ('  function locationOf(proc, step) {\n    const href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));\n'
         '    return { application: proc.application || "",', 1), ("      location: ctx.location || {},", 1),
        ('      routing: routingOf(type, values).map((s) => s.stage + (s.process ? ` (${s.process})` : "")),', 1),
        ("      name: step ? step.name : proc.name, location: locationOf(proc, step) };", 1)],
    "local/tests/test_itsm_page.py": [('window: { REX_BUILD: "b-test" },', 1), ('if __name__ == "__main__":', 1)],
    "local/viewer/wp_views.py": [('         "mdm": "mdm.html",', 1)],
    "wordpress/rex-hub/includes/settings.php": [
        ("const REX_HUB_VIEWS = array('home', 'map', 'processes', 'process', 'capabilities', 'mdm', 'roles', 'training', 'tiles', 'help', 'about');", 1)],
    "wordpress/rex-hub/rex-hub.php": [("(views: home, map, processes, process, capabilities, mdm,", 1)],
    "wordpress/rex-hub/readme.txt": [("   Views: home, map, processes, process, capabilities, mdm,", 1)],
    "local/wordpress/deploy_wp.py": [('               "capabilities": "Capabilities", "mdm": "Master Data Management",', 1)],
    "local/tests/test_deploy_wp.py": [
        ('                         {"home", "map", "processes", "process", "capabilities", "mdm", "roles", "training", "tiles", "help", "about"})', 1)],
    "local/tests/js/no_page_literals.test.mjs": [('const FILES = ["app", "bp", "capabilities", "home", "roles", "site", "tiles", "training"];', 1)],
}
PAGES = ["bp", "capabilities", "index", "map", "mdm", "process", "processes", "roles", "tiles", "training"]
for page in PAGES:
    ANCHORS[f"local/viewer/web/{page}.html"] = [('<script src="static/filters.js"></script>', 1)]

problems = []
for rel, items in ANCHORS.items():
    if not Path(rel).is_file():
        problems.append(f"{rel} is missing")
        continue
    text = Path(rel).read_text(encoding="utf-8").replace("\r\n", "\n")
    for anchor, count in items:
        if text.count(anchor) != count:
            problems.append(f"{rel}: expected {count}, found {text.count(anchor)}: {anchor[:90]!r}")
for new in ("local/viewer/projects.py", "local/viewer/web/projects.html", "local/viewer/web/static/projectfilter.js",
            "data/collected/catalog/xap-ppm.yaml"):
    if Path(new).exists():
        problems.append(f"{new} already exists")
print("\n".join(problems) or f"preflight: {sum(len(v) for v in ANCHORS.values())} anchors found")
sys.exit(1 if problems else 0)
```

Expected: `preflight: 85 anchors found`, and exit code 0. If any line is reported, **stop**. Each reported anchor is the text one task replaces, so the plan would not apply as written. Report the lines and wait for the owner. One exception: if only the two `rebuilt` lines of `test_viewer_static.py` differ, and they differ only because `"data/mdm.json"` was added, go on. Task 4, Step 1 says how to handle that case.

- [ ] **Step 3: Record the baseline.** Run:

`cd local && python -m pytest tests/test_app_overview.py tests/test_itsm_catalog.py tests/test_itsm_requests.py tests/test_cmdb.py tests/test_itsm_page.py tests/test_mdm_page.py tests/test_map_page.py tests/test_viewer_static.py tests/test_capabilities.py tests/test_deploy_wp.py tests/test_wp_views.py -q`

Expected: all pass. It takes about 15 minutes. Write the totals in the task report. A failure here existed before this plan. Report it, and do not fix it inside this plan.

---

### Task 1: PPM and ADO applications, XAP-PPM catalog, roles and registration

**Files:**
- Create:
  - `data/collected/catalog/xap-ppm.yaml`
  - `local/tests/test_ppm_catalog.py`
- Modify:
  - `data/collected/roles/oracle_roles.yaml`
  - `data/collected/roles/lane_pools.yaml`
  - `local/viewer/pillars.yaml`
  - `data/collected/discovery.yaml`
  - `local/viewer/web/static/capabilities-data.js`
  - `local/viewer/itsm_requests.yaml`

**Interfaces:**
- **Consumes:**
  - `rexflow.py --check`
  - The ITSM plan's roles `PROCESS_OWNER`, `CHANGE_MGR`, `DEVOPS_ENG`, `SYS_ITSM` and `SYS_ADO`
  - The ITSM plan's group `DEVOPS` and `validate_requests` in `itsm_requests.py`
- **Produces:**
  - The L3 IDs `XAP-PPM-PRJ-01`, `XAP-PPM-SCP-01`, `XAP-PPM-SCP-02`, `XAP-PPM-ADO-01`, `XAP-PPM-ADO-02` and `XAP-PPM-CLS-01`
  - The role keys `PMO_ANALYST` (kind role) and `SYS_PPM` (kind system)
  - The applications `PPM` and `ADO` (`status: planned`, `pillars: []`), and the XAP pillar `PRJ`
  - The support group `GRP:PMO`
  - CMDB CIs: `cmdb.build_cmdb` now exports `APP:PPM` and `APP:ADO` by its normal rules. That needs no code change.

- [ ] **Step 1: Write the failing test.** Create `local/tests/test_ppm_catalog.py`:

```python
"""Catalog XAP-PPM (Projects spec, 2026-11-08): projects from Oracle to the portfolio tool (PPM) and Azure DevOps, the PPM
and ADO applications, their roles and lane pool, and their registration in pillars.yaml, discovery.yaml,
capabilities-data.js and itsm_requests.yaml."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CAT = REPO / "data" / "collected" / "catalog" / "xap-ppm.yaml"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
POOLS = REPO / "data" / "collected" / "roles" / "lane_pools.yaml"
DISCOVERY = REPO / "data" / "collected" / "discovery.yaml"
PILLARS = REPO / "local" / "viewer" / "pillars.yaml"
CAPABILITIES = REPO / "local" / "viewer" / "web" / "static" / "capabilities-data.js"
REQUESTS = REPO / "local" / "viewer" / "itsm_requests.yaml"
AREAS = {"XAP-PPM-PRJ": 1, "XAP-PPM-SCP": 2, "XAP-PPM-ADO": 2, "XAP-PPM-CLS": 1}
NEW_ROLES = {"PMO_ANALYST": "role", "SYS_PPM": "system"}
REUSED = ["PROJ_MANAGER", "PROCESS_OWNER", "CHANGE_MGR", "DEVOPS_ENG", "SYS_ADO", "SYS_PROJ"]
# Every integration step (lane SYS_IT) and its transport: OIC with Oracle at one end, AIS between PPM and Azure DevOps.
TRANSPORT = {("XAP-PPM-PRJ-01", "S04"): "oic", ("XAP-PPM-PRJ-01", "S08"): "oic", ("XAP-PPM-SCP-02", "S07"): "ais",
             ("XAP-PPM-ADO-01", "S02"): "ais", ("XAP-PPM-ADO-01", "S03"): "ais", ("XAP-PPM-ADO-02", "S02"): "ais",
             ("XAP-PPM-ADO-02", "S06"): "oic", ("XAP-PPM-CLS-01", "S03"): "ais", ("XAP-PPM-CLS-01", "S07"): "oic",
             ("XAP-PPM-CLS-01", "S09"): "ais"}


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load(CAT)
        cls.roles = load(ROLES)["roles"]
        cls.procs = {p["id"]: p for a in cls.cat["areas"] for p in a["processes"]}

    def step(self, pid: str, sid: str) -> dict:
        return next(s for s in self.procs[pid]["steps"] if s["id"] == sid)

    def test_rexflow_check_passes(self):
        run = subprocess.run([sys.executable, "rexflow.py", "--catalog", str(CAT), "--roles", str(ROLES), "--check"],
                             cwd=REPO / "local" / "generator", capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("catalog OK: XAP-PPM", run.stdout)
        self.assertIn("4 areas, 6 L3 entries, 54 L4 process steps", run.stdout)

    def test_four_areas_in_order(self):
        self.assertEqual(self.cat["guide"]["id"], "XAP-PPM")
        self.assertEqual([a["id"] for a in self.cat["areas"]], list(AREAS))
        self.assertEqual({a["id"]: len(a["processes"]) for a in self.cat["areas"]}, AREAS)

    def test_every_process_is_a_reviewable_draft(self):
        for p in self.procs.values():
            self.assertEqual((p["node_type"], p["status"], p["relevance"]), ("process", "l4-draft", "review"), p["id"])
            self.assertTrue(p["relevance_note"], p["id"])
            self.assertTrue(p["steps"], p["id"])
            self.assertIn(p["primary_role"], self.roles, p["id"])

    def test_every_step_has_a_known_ref(self):
        for p in self.procs.values():
            for s in p["steps"]:
                self.assertIn(s.get("ref"), self.cat["refs"], (p["id"], s["id"]))

    def test_oracle_ppm_steps_use_oic_and_ppm_ado_steps_use_ais(self):
        found = {(p["id"], s["id"]): s["ref"] for p in self.procs.values() for s in p["steps"] if s["lane"] == "SYS_IT"}
        self.assertEqual(found, TRANSPORT)
        for (pid, sid), hub in TRANSPORT.items():
            self.assertTrue(self.step(pid, sid)["notes"].startswith(f"Transport: {hub.upper()}"), (pid, sid))

    def test_a_scope_change_is_an_itsm_change(self):
        p = self.procs["XAP-PPM-SCP-02"]
        self.assertIn("ITSM-SVM-CHG-01", p["notes"])
        self.assertIn("ITSM-SVM-CHG-01", self.step("XAP-PPM-SCP-02", "S02")["name"])
        self.assertEqual([n["label"] for n in self.step("XAP-PPM-SCP-02", "S05")["next"]], ["Approved", "Rejected"])
        self.assertEqual(self.step("XAP-PPM-SCP-02", "S05")["next"][1]["to"], "E02")    # a rejection leaves the baseline as it was

    def test_publish_maps_modules_to_area_paths_processes_to_epics_and_steps_to_user_stories(self):
        p = self.procs["XAP-PPM-ADO-01"]
        mapping = self.step("XAP-PPM-ADO-01", "S03")
        for part in ("project to ADO project", "module to area path", "process to Epic", "step to User story"):
            self.assertIn(part, mapping["name"])
            self.assertIn(part, p["notes"])
        self.assertIn("PRC:", mapping["notes"])
        self.assertIn("STP:", mapping["notes"])

    def test_close_waits_until_no_work_item_is_open(self):
        gate = self.step("XAP-PPM-CLS-01", "S04")
        self.assertEqual(gate["type"], "exclusiveGateway")
        self.assertEqual([(n["label"], n["to"]) for n in gate["next"]], [("Yes", "S05"), ("No", "S06")])
        self.assertEqual(self.step("XAP-PPM-CLS-01", "S10")["name"], "Set the ADO project read-only")

    def test_roles_and_lanes(self):
        lanes = {s["lane"] for p in self.procs.values() for s in p["steps"]}
        for key, kind in NEW_ROLES.items():
            self.assertEqual(self.roles[key]["kind"], kind, key)
            self.assertIn(key, lanes, key)
        for key in REUSED:
            self.assertIn(key, self.roles, key)
            self.assertIn(key, lanes, key)
        self.assertNotIn("PROJECT_MGR", self.roles)       # the Oracle Project Manager role PROJ_MANAGER is reused
        self.assertNotIn("Not drawn", self.roles["SYS_ADO"]["note"])


class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apps = {a["id"]: a for a in load(PILLARS)["applications"]}

    def test_ppm_and_ado_are_planned_applications_without_a_catalog(self):
        ppm, ado = self.apps["PPM"], self.apps["ADO"]
        self.assertEqual((ppm["name"], ppm["status"], ppm["pillars"]), ("PPM (project portfolio tool)", "planned", []))
        self.assertEqual((ado["name"], ado["status"], ado["pillars"]), ("Azure DevOps", "planned", []))
        self.assertIn("not chosen", ppm["note"])
        self.assertIn("XAP-PPM", ado["note"])

    def test_xap_holds_the_projects_pillar(self):
        pillar = next(p for p in self.apps["XAP"]["pillars"] if p["id"] == "PRJ")
        self.assertEqual(pillar, {"id": "PRJ", "name": "Projects, portfolio scope and delivery", "modules": ["XAP-PPM"]})

    def test_discovery_registers_the_catalog(self):
        self.assertIn("catalog/xap-ppm.yaml", [e["catalog"] for e in load(DISCOVERY)["catalogs"]])

    def test_lane_pool_offers_the_roles(self):
        pool = load(POOLS)["pillars"]["PRJ"]
        for key in list(NEW_ROLES) + REUSED:
            self.assertIn(key, pool)

    def test_projects_and_grants_capability_lists_the_module(self):
        self.assertIn('modules: ["PRJ", "PJC", "PEM", "PPR", "PJB", "GRM", "XAP-PPM"] }', CAPABILITIES.read_text(encoding="utf-8"))

    def test_itsm_support_groups_cover_ppm_and_ado(self):
        doc = load(REQUESTS)
        self.assertIn({"id": "PMO", "name": "Project management office (PPM)", "owner_role": "PMO_ANALYST"}, doc["groups"])
        self.assertEqual((doc["support"]["applications"]["PPM"], doc["support"]["applications"]["ADO"]), ("PMO", "DEVOPS"))
        self.assertEqual(doc["support"]["modules"]["XAP-PPM"], "PMO")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it.**

Run: `cd local && python -m pytest tests/test_ppm_catalog.py -q`
Expected: 15 failed or errored:
- The 9 `CatalogTests` error in `setUpClass` with `FileNotFoundError` for `xap-ppm.yaml`.
- The 6 `RegistrationTests` fail with `KeyError: 'PPM'`, `StopIteration`, `AssertionError` or `KeyError: 'PRJ'`.

- [ ] **Step 3: Add the roles.** In `data/collected/roles/oracle_roles.yaml`, replace the `SYS_ADO` entry, the last in the file:

```yaml
  SYS_ADO:
    name: Azure DevOps
    kind: system
    note: "Azure Boards, Repos and Pipelines used for changes (ITIL-18, 2026-11-08). Not drawn as an application"
```

with:

```yaml
  SYS_ADO:
    name: Azure DevOps
    kind: system
    note: "Azure Boards, Repos and Pipelines: changes (ITIL-18) and each project's scope as work items; the ADO application (Projects spec, 2026-11-08)"
  PMO_ANALYST:
    name: PMO analyst
    kind: role
    oracle_predefined: false
    note: "Keeps each project's business process scope in the portfolio tool (PPM) as Hub catalog IDs; rolls up delivery status (Projects spec, 2026-11-08). Not yet named"
  SYS_PPM:
    name: PPM (project portfolio tool)
    kind: system
    note: "The project portfolio tool, called PPM until a product is chosen: portfolio entries, scope baselines, status roll-up (Projects spec, 2026-11-08)"
```

- [ ] **Step 4: Add the lane pool.** In `data/collected/roles/lane_pools.yaml`, under `pillars:`, insert this line directly before the line that starts `  RPT: [FABRIC_ADMIN,`. It then follows the ITSM plan's `SVM` line.

```yaml
  PRJ: [PROJ_MANAGER, PMO_ANALYST, PROCESS_OWNER, CHANGE_MGR, DEVOPS_ENG, SYS_PROJ, SYS_PPM, SYS_ADO, SYS_IT, SYS_ITSM]
```

- [ ] **Step 5: Create the catalog** `data/collected/catalog/xap-ppm.yaml`:

```yaml
# Process catalog -- cross-application flows, projects from Oracle to the portfolio tool (PPM) and Azure DevOps (XAP-PPM).
# Sample use from the owner, 2026-11-08 (docs/superpowers/specs/2026-11-08-projects-ppm-design.md): a project is created in
# Oracle Project Management and published to PPM, where its business process scope is kept as the Hub's frozen catalog IDs;
# the scope is published to Azure DevOps as work items. "PPM" stands in for the portfolio tool until one is chosen.
# Integration rule (app_connections.yaml): a connection with Oracle at one end uses Oracle Integration Cloud (OIC); a
# connection between PPM and Azure DevOps uses Azure Integration Services (AIS). Integration steps use the SYS_IT lane, as in
# XAP-SVC, and their ref (oic or ais) names the transport. Not a vendor guide: every step is a design proposal.
# Levels: L1 guide > L2 area > L3 process > L4 step

guide:
  id: XAP-PPM
  name: Projects, portfolio scope and delivery
  product: Cross-application (Oracle Fusion Cloud Project Management, PPM (portfolio tool, not chosen) and Azure DevOps)
  title: Projects from Oracle to the portfolio tool, with their business process scope delivered in Azure DevOps
  target_release: unrecorded
  source_release: unrecorded
  source_doc: docs/superpowers/specs/2026-11-08-projects-ppm-design.md
  source_part_no: not-applicable
  source_file: none (design proposal)
  target_index: docs/superpowers/specs/2026-11-08-projects-ppm-design.md
  version_note: >-
    Sample use, 2026-11-08. The portfolio tool is not chosen, so it is called PPM. The Oracle to PPM field mapping is a
    sample, to confirm with Oracle Project Management fields once a product is chosen. Sample projects are fictional and
    never change in_scope. Unreviewed.

refs:
  spec:
    title: "Projects: PPM scope as a viewer filter, with sample Oracle, PPM and Azure DevOps flows (design spec)"
    release: not-applicable
    url: docs/superpowers/specs/2026-11-08-projects-ppm-design.md
  oracle_ppm:
    title: "Oracle Fusion Cloud Project Management: projects, tasks, progress and closing (documented capability)"
    release: unrecorded
    url: https://docs.oracle.com/en/cloud/saas/project-management/index.html
  ppm:
    title: "PPM (portfolio tool, not chosen): portfolio entries, scope baselines, status roll-up (generic capability)"
    release: not-applicable
    url: docs/superpowers/specs/2026-11-08-projects-ppm-design.md
  hub_cmdb:
    title: "Hub catalog as CMDB content: frozen CI IDs MOD:, PRC: and STP: (ITIL-18)"
    release: not-applicable
    url: docs/ITIL_Decisions.md
  itsm_chg:
    title: "ITSM-SVM-CHG-01 Record and assess a change (catalog ITSM-SVM)"
    release: not-applicable
    url: data/collected/catalog/itsm-svm.yaml
  oic:
    title: "Oracle Integration Cloud: integrations and adapters (documented capability)"
    release: unrecorded
    url: https://docs.oracle.com/en/cloud/paas/application-integration/index.html
  ais:
    title: "Azure Integration Services: Logic Apps and API Management (documented capability)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-overview
  ado_boards:
    title: "Azure Boards: work items, Epics and User stories (documented capability)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/azure/devops/boards/
  ado_areas:
    title: "Azure DevOps: define area paths for a project (documented capability)"
    release: unrecorded
    url: https://learn.microsoft.com/en-us/azure/devops/organizations/settings/set-area-paths

areas:
- id: XAP-PPM-PRJ
  name: Project set-up
  chapter: 1
  processes:
  - id: XAP-PPM-PRJ-01
    name: "Create the project in Oracle and publish it to PPM"
    node_type: process
    primary_role: PROJ_MANAGER
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      The project manager creates the project in Oracle Project Management. OIC publishes the project ID, name, type,
      dates and organization to PPM, which creates the portfolio entry; the PPM ID is written back to the Oracle project.
      The field mapping is a sample. Unreviewed.
    steps:
      - {id: S01, name: "A project is approved for set-up", type: startEvent, lane: PROJ_MANAGER, ref: spec, next: [S02]}
      - {id: S02, name: "Create the project in Oracle Project Management", type: userTask, lane: PROJ_MANAGER, ref: oracle_ppm, next: [S03]}
      - {id: S03, name: "Save the project with its number, name, type, dates and organization", type: serviceTask, lane: SYS_PROJ, ref: oracle_ppm, next: [S04]}
      - {id: S04, name: "Publish the project ID, name, type, dates and organization to PPM", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end). The field mapping is a sample.", next: [S05]}
      - {id: S05, name: "Create the portfolio entry for the project", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [S06]}
      - {id: S06, name: "Was the portfolio entry created?", type: exclusiveGateway, lane: SYS_PPM, ref: ppm, next: [{to: S08, label: "Yes"}, {to: S07, label: "No, rejected"}]}
      - {id: S07, name: "Correct the rejected fields and publish again", type: userTask, lane: PMO_ANALYST, ref: ppm, next: [S04]}
      - {id: S08, name: "Write the PPM ID back to the Oracle project", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end).", next: [E01]}
      - {id: E01, name: "The Oracle project carries its PPM ID; scope can be set (XAP-PPM-SCP-01)", type: endEvent, lane: SYS_PROJ, ref: oracle_ppm}
- id: XAP-PPM-SCP
  name: Scope
  chapter: 2
  processes:
  - id: XAP-PPM-SCP-01
    name: "Maintain business process scope in PPM"
    node_type: process
    primary_role: PMO_ANALYST
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      The PMO analyst picks modules, processes and steps from the Hub catalog by their frozen IDs (the CMDB export) and
      marks exclusions; the process owner approves the scope baseline. A step exclusion leaves out that step only.
      Unreviewed.
    steps:
      - {id: S01, name: "The project needs its business process scope", type: startEvent, lane: PMO_ANALYST, ref: spec, next: [S02]}
      - {id: S02, name: "Pick the modules, processes and steps from the Hub catalog", type: userTask, lane: PMO_ANALYST, ref: hub_cmdb, notes: "Frozen IDs from the CMDB export: MOD:, PRC: and STP:.", next: [S03]}
      - {id: S03, name: "Mark the exclusions: processes or single steps left out", type: userTask, lane: PMO_ANALYST, ref: hub_cmdb, next: [S04]}
      - {id: S04, name: "Save the scope as a draft baseline", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [S05]}
      - {id: S05, name: "Review the draft scope", type: userTask, lane: PROCESS_OWNER, ref: ppm, next: [S06]}
      - {id: S06, name: "Does the process owner approve the scope?", type: exclusiveGateway, lane: PROCESS_OWNER, ref: ppm, next: [{to: S07, label: "Yes"}, {to: S03, label: "No, with changes"}]}
      - {id: S07, name: "Lock the approved scope baseline", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [E01]}
      - {id: E01, name: "The scope baseline is approved and ready to publish (XAP-PPM-ADO-01)", type: endEvent, lane: SYS_PPM, ref: ppm}
  - id: XAP-PPM-SCP-02
    name: "Control a scope change"
    node_type: process
    primary_role: PMO_ANALYST
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      A change to an approved scope baseline is raised as an ITSM Change (ITSM-SVM-CHG-01). The CAB decision updates the
      PPM baseline; a rejection leaves it unchanged. Unreviewed.
    steps:
      - {id: S01, name: "A change to the approved scope baseline is requested", type: startEvent, lane: PMO_ANALYST, ref: spec, next: [S02]}
      - {id: S02, name: "Raise an ITSM Change for the scope change (ITSM-SVM-CHG-01)", type: userTask, lane: PMO_ANALYST, ref: itsm_chg, next: [S03]}
      - {id: S03, name: "Record the change against the project and the affected CIs", type: serviceTask, lane: SYS_ITSM, ref: itsm_chg, next: [S04]}
      - {id: S04, name: "Assess the change at the CAB", type: userTask, lane: CHANGE_MGR, ref: itsm_chg, next: [S05]}
      - {id: S05, name: "Does the CAB approve the change?", type: exclusiveGateway, lane: CHANGE_MGR, ref: itsm_chg, next: [{to: S06, label: "Approved"}, {to: E02, label: "Rejected"}]}
      - {id: S06, name: "Update the scope baseline in PPM from the approved change", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [S07]}
      - {id: S07, name: "Publish the changed scope to Azure DevOps (XAP-PPM-ADO-01)", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps).", next: [E01]}
      - {id: E01, name: "The baseline carries the approved change", type: endEvent, lane: SYS_PPM, ref: ppm}
      - {id: E02, name: "The baseline is unchanged and the requester is told why", type: endEvent, lane: CHANGE_MGR, ref: itsm_chg}
- id: XAP-PPM-ADO
  name: Delivery in Azure DevOps
  chapter: 3
  processes:
  - id: XAP-PPM-ADO-01
    name: "Publish scope to Azure DevOps"
    node_type: process
    primary_role: DEVOPS_ENG
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      AIS maps the scope to Azure DevOps: project to ADO project, module to area path, process to Epic, step to User
      story. Each work item carries its CI ID (PRC: for an Epic, STP: for a User story). Excluded processes and steps get
      no open work item. Unreviewed.
    steps:
      - {id: S01, name: "A scope baseline is approved or changed", type: startEvent, lane: SYS_PPM, ref: ppm, next: [S02]}
      - {id: S02, name: "Read the scope baseline from PPM", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps).", next: [S03]}
      - {id: S03, name: "Map the scope: project to ADO project, module to area path, process to Epic, step to User story", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps). Each work item carries its CI ID: PRC: on an Epic, STP: on a User story.", next: [S04]}
      - {id: S04, name: "Does the ADO project exist?", type: exclusiveGateway, lane: SYS_ADO, ref: ado_boards, next: [{to: S06, label: "Yes"}, {to: S05, label: "No"}]}
      - {id: S05, name: "Create the ADO project and one area path per module", type: serviceTask, lane: SYS_ADO, ref: ado_areas, next: [S06]}
      - {id: S06, name: "Create or update the Epics and User stories with their CI IDs", type: serviceTask, lane: SYS_ADO, ref: ado_boards, next: [S07]}
      - {id: S07, name: "Close the work items of excluded processes and steps", type: serviceTask, lane: SYS_ADO, ref: ado_boards, next: [S08]}
      - {id: S08, name: "Check the backlog against the scope baseline", type: userTask, lane: DEVOPS_ENG, ref: ado_boards, next: [E01]}
      - {id: E01, name: "The Azure Boards backlog matches the PPM scope", type: endEvent, lane: SYS_ADO, ref: ado_boards}
  - id: XAP-PPM-ADO-02
    name: "Roll up delivery status"
    node_type: process
    primary_role: PMO_ANALYST
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      Azure DevOps work item states roll up to PPM per process. PPM sends percent complete and milestone status to the
      Oracle project through OIC. Unreviewed.
    steps:
      - {id: S01, name: "The scheduled status run starts", type: startEvent, lane: SYS_PPM, ref: ppm, next: [S02]}
      - {id: S02, name: "Read the work item states per Epic from Azure DevOps", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps).", next: [S03]}
      - {id: S03, name: "Roll the states up to percent complete per process and milestone", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [S04]}
      - {id: S04, name: "Is a milestone late?", type: exclusiveGateway, lane: SYS_PPM, ref: ppm, next: [{to: S05, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S05, name: "Flag the late milestone to the project manager", type: userTask, lane: PMO_ANALYST, ref: ppm, next: [S06]}
      - {id: S06, name: "Send percent complete and milestone status to the Oracle project", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end).", next: [S07]}
      - {id: S07, name: "Record the progress on the Oracle project", type: serviceTask, lane: SYS_PROJ, ref: oracle_ppm, next: [E01]}
      - {id: E01, name: "Oracle, PPM and Azure DevOps show the same progress", type: endEvent, lane: SYS_PROJ, ref: oracle_ppm}
- id: XAP-PPM-CLS
  name: Close
  chapter: 4
  processes:
  - id: XAP-PPM-CLS-01
    name: "Accept scope and close the project"
    node_type: process
    primary_role: PROCESS_OWNER
    relevance: review
    relevance_note: "Sample use (owner, 2026-11-08). Design only; the portfolio tool is not chosen."
    status: l4-draft
    notes: >-
      The process owner accepts each in-scope process. While open work items remain the project stays open; when none
      remain, PPM closes the project, Oracle closes it, and the ADO project is set read-only. Unreviewed.
    steps:
      - {id: S01, name: "The project's delivery is complete", type: startEvent, lane: PROJ_MANAGER, ref: spec, next: [S02]}
      - {id: S02, name: "Accept each in-scope process", type: userTask, lane: PROCESS_OWNER, ref: ppm, next: [S03]}
      - {id: S03, name: "Count the open work items in the ADO project", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps).", next: [S04]}
      - {id: S04, name: "Do open work items remain?", type: exclusiveGateway, lane: SYS_PPM, ref: ppm, next: [{to: S05, label: "Yes"}, {to: S06, label: "No"}]}
      - {id: S05, name: "Resolve or move the open work items", type: userTask, lane: PROJ_MANAGER, ref: ado_boards, next: [S03]}
      - {id: S06, name: "Close the project in PPM", type: serviceTask, lane: SYS_PPM, ref: ppm, next: [S07]}
      - {id: S07, name: "Send the close to the Oracle project", type: serviceTask, lane: SYS_IT, ref: oic, notes: "Transport: OIC (Oracle is at one end).", next: [S08]}
      - {id: S08, name: "Close the Oracle project", type: serviceTask, lane: SYS_PROJ, ref: oracle_ppm, next: [S09]}
      - {id: S09, name: "Ask Azure DevOps to set the project read-only", type: serviceTask, lane: SYS_IT, ref: ais, notes: "Transport: AIS (PPM and Azure DevOps).", next: [S10]}
      - {id: S10, name: "Set the ADO project read-only", type: serviceTask, lane: SYS_ADO, ref: ado_boards, next: [E01]}
      - {id: E01, name: "The project is closed in PPM, Oracle and Azure DevOps", type: endEvent, lane: SYS_PPM, ref: ppm}
```

- [ ] **Step 6: Validate the catalog.**

Run: `cd local/generator && python rexflow.py --catalog ../../data/collected/catalog/xap-ppm.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`
Expected: `catalog OK: XAP-PPM — 4 areas, 6 L3 entries, 54 L4 process steps`

- [ ] **Step 7: Register the applications and the module.**
  - **`local/viewer/pillars.yaml`:** make three edits.
    1. Insert this block directly before the line `  - id: XAP`. It then follows the ITSM application.

```yaml
  - id: PPM
    name: PPM (project portfolio tool)
    status: planned
    note: "Sample use 2026-11-08 (docs/superpowers/specs/2026-11-08-projects-ppm-design.md) - the project portfolio tool,
      called PPM because the product is not chosen. A project created in Oracle Project Management is published to PPM,
      which keeps its business process scope as Hub catalog IDs and publishes it to Azure DevOps as work items. No
      catalog of its own; the flows are XAP-PPM. The sample projects (local/viewer/projects.yaml) are fictional."
    pillars: []
  - id: ADO
    name: Azure DevOps
    status: planned
    note: "Sample use 2026-11-08 (docs/superpowers/specs/2026-11-08-projects-ppm-design.md) - Azure Boards receives each
      project's scope from PPM as work items (module to area path, process to Epic, step to User story) and reports
      their status back. Changes also run through Azure DevOps (ITSM-SVM). No catalog of its own; the flows are
      XAP-PPM."
    pillars: []
```

    2. In the XAP note, directly after the line that ends `for every application (see docs/Fabric_Scope_Proposal.md).`, add this line at the same indentation (six spaces):

```yaml
      Added 2026-11-08 are projects from Oracle to the portfolio tool (PPM) and Azure DevOps (see docs/superpowers/specs/2026-11-08-projects-ppm-design.md).
```

    3. Replace:

```yaml
        modules: [XAP-RPT]
```

    with:

```yaml
        modules: [XAP-RPT]
      - id: PRJ
        name: Projects, portfolio scope and delivery
        modules: [XAP-PPM]
```

  - **`data/collected/discovery.yaml`:** insert these three lines directly after the line `    fit_gap: ../../dist/web/output/by_application/XAP/RPT/XAP-RPT/RPT_XAP-RPT_fit_gap.xlsx`:

```yaml
  # Projects from Oracle to the portfolio tool (PPM) and Azure DevOps. Sample use registered 2026-11-08. No questionnaire.
  - catalog: catalog/xap-ppm.yaml
    fit_gap: ../../dist/web/output/by_application/XAP/PRJ/XAP-PPM/PRJ_XAP-PPM_fit_gap.xlsx
```

  - **`local/viewer/web/static/capabilities-data.js`:** replace `    modules: ["PRJ", "PJC", "PEM", "PPR", "PJB", "GRM"] },` with `    modules: ["PRJ", "PJC", "PEM", "PPR", "PJB", "GRM", "XAP-PPM"] },`.
  - **`local/viewer/itsm_requests.yaml`:** make three edits, so that the new applications and the module have a support group. The ITSM plan's validator requires that.
    1. After `  - {id: ITSM_ADMIN, name: "ITSM administration", owner_role: SUPPORT_ANALYST}`, add:

```yaml
  - {id: PMO, name: "Project management office (PPM)", owner_role: PMO_ANALYST}
```

    2. Replace `                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION}` with `                 FABRIC: DATA_PLATFORM, ITSM: ITSM_ADMIN, XAP: INTEGRATION, PPM: PMO, ADO: DEVOPS}`.
    3. Replace `  modules: {XAP-RPT: DATA_PLATFORM}` with `  modules: {XAP-RPT: DATA_PLATFORM, XAP-PPM: PMO}`.

- [ ] **Step 8: Run the tests and the viewer check.**

Run: `cd local && python -m pytest tests/test_ppm_catalog.py tests/test_capabilities.py tests/test_itsm_requests.py tests/test_cmdb.py tests/test_app_overview.py tests/test_itsm_catalog.py -q`
Expected: all pass. `test_ppm_catalog.py` has 15 tests. There are three more things to know:
- The ITSM plan's `test_cmdb.py` `RepoDataTests` now also finds `APP:PPM` and `APP:ADO`, because it checks every application.
- PPM and ADO have no tier yet, so the overview graphic draws them in the back office. Task 2 adds the tier.
- The ITSM test `test_itsm_is_in_the_back_office_with_one_connection` still passes here, because Task 1 adds no connection.

Run: `python local/viewer/server.py --check`
Expected:
- the lines `PPM (project portfolio tool): planned, no catalogs yet` and `Azure DevOps: planned, no catalogs yet`
- the line `Cross-application processes / Projects, portfolio scope and delivery: 1 modules, 6 processes`
- no `ERROR` line
- exit code 0

It takes a few minutes.

- [ ] **Step 9: Commit.**

```bash
git add data/collected/catalog/xap-ppm.yaml local/tests/test_ppm_catalog.py data/collected/roles/oracle_roles.yaml data/collected/roles/lane_pools.yaml local/viewer/pillars.yaml data/collected/discovery.yaml local/viewer/web/static/capabilities-data.js local/viewer/itsm_requests.yaml
git commit -m "Projects: PPM and Azure DevOps applications (planned), XAP-PPM catalog (Oracle to PPM to Azure DevOps flows), PMO analyst and PPM lanes, lane pool and registration" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Map: the Change and delivery tier and the four XAP-PPM connections

**Files:**
- Modify:
  - `local/viewer/app_connections.yaml`
  - `local/tests/test_app_overview.py`
  - `local/tests/test_itsm_catalog.py`
  - `local/tests/test_cmdb.py`

**Interfaces:**
- **Consumes:**
  - The applications `PPM` and `ADO` and the module `XAP-PPM` (Task 1)
  - `app_overview.app_overview_payload(apps, ...)`
  - `cmdb.build_cmdb` and `cmdb.integration_ids` from the ITSM plan
- **Produces:**
  - The tier `delivery`
  - The connections, which become the CMDB integrations `INT:XAP-PPM/ORACLE-PPM-1`, `INT:XAP-PPM/PPM-ADO-1`, `INT:XAP-PPM/ADO-PPM-1` and `INT:XAP-PPM/PPM-ORACLE-1`

- [ ] **Step 1: Write the failing tests.**
  - **`local/tests/test_app_overview.py`:** make two edits.
    1. Insert this method at the end of `DataTests`, directly after the last line of `test_every_catalog_is_registered_in_discovery`, which is `            self.assertIn(conn["catalog"], registered, conn)`. The block starts with an empty line.

```python

    def test_projects_flows_connect_oracle_ppm_and_azure_devops(self):
        # Projects spec (2026-11-08): PPM, Azure DevOps and ITSM form the Change and delivery tier; the flows are XAP-PPM.
        delivery = next(t for t in CONFIG["tiers"] if t["id"] == "delivery")
        self.assertEqual(delivery, {"id": "delivery", "name": "Change and delivery", "apps": ["PPM", "ADO", "ITSM"]})
        self.assertEqual([t["id"] for t in CONFIG["tiers"]], ["front", "back", "reporting", "delivery"])
        self.assertNotIn("ITSM", next(t for t in CONFIG["tiers"] if t["id"] == "back")["apps"])
        mine = [(c["from"], c["to"], c["via"], c["what"]) for c in CONFIG["connections"] if c["catalog"] == "XAP-PPM"]
        self.assertEqual(mine, [
            ("ORACLE", "PPM", "OIC", "Project created in Oracle Project Management"),
            ("PPM", "ADO", "AIS", "Business process scope published as Azure Boards work items"),
            ("ADO", "PPM", "AIS", "Work item status and progress"),
            ("PPM", "ORACLE", "OIC", "Percent complete and milestone status for the Oracle project")])
        self.assertEqual((CONFIG["nodes"]["PPM"], CONFIG["nodes"]["ADO"]), ({"label": "PPM"}, {"label": "Azure DevOps"}))
```

    2. Replace:

```python
        self.assertEqual(tiers, ["Front office", "Back office", "Reporting and analytics", "Integration"])
```

    with:

```python
        self.assertEqual(tiers, ["Front office", "Back office", "Reporting and analytics", "Change and delivery", "Integration"])
```

  - **`local/tests/test_itsm_catalog.py`:** replace the whole method `test_itsm_is_in_the_back_office_with_one_connection`:

```python
    def test_itsm_is_in_the_back_office_with_one_connection(self):
        doc = load(CONNECTIONS)
        back = next(t for t in doc["tiers"] if t["id"] == "back")
        self.assertIn("ITSM", back["apps"])
        mine = [c for c in doc["connections"] if "ITSM" in (c["from"], c["to"])]
        self.assertEqual(mine, [{"from": "ITSM", "to": "ALL", "via": "AIS", "what": "Tickets reference CMDB CIs (the catalog export)",
                                 "catalog": "ITSM-SVM"}])
        self.assertFalse(any("DevOps" in c["what"] or c["from"] == "ADO" for c in doc["connections"]))
```

  with:

```python
    def test_itsm_is_in_the_delivery_tier_with_one_connection(self):
        # Projects spec (2026-11-08): ITSM moved from the back office to the Change and delivery tier, and Azure DevOps is
        # now the ADO application, connected to PPM only (catalog XAP-PPM).
        doc = load(CONNECTIONS)
        delivery = next(t for t in doc["tiers"] if t["id"] == "delivery")
        self.assertIn("ITSM", delivery["apps"])
        self.assertNotIn("ITSM", next(t for t in doc["tiers"] if t["id"] == "back")["apps"])
        mine = [c for c in doc["connections"] if "ITSM" in (c["from"], c["to"])]
        self.assertEqual(mine, [{"from": "ITSM", "to": "ALL", "via": "AIS", "what": "Tickets reference CMDB CIs (the catalog export)",
                                 "catalog": "ITSM-SVM"}])
        ado = [c for c in doc["connections"] if "ADO" in (c["from"], c["to"])]
        self.assertEqual({c["catalog"] for c in ado}, {"XAP-PPM"})
        self.assertTrue(all("PPM" in (c["from"], c["to"]) for c in ado))
```

  - **`local/tests/test_cmdb.py`:** insert this method into `RepoDataTests`, directly before the line `    def test_every_support_group_named_exists(self):`:

```python
    def test_ppm_and_ado_are_applications_with_the_xap_ppm_integrations(self):
        # Projects spec (2026-11-08): with PPM and ADO in pillars.yaml, the normal rules export them and their four lines.
        ids = {c["ci_id"] for c in self.full["cis"]}
        for ci_id in ("APP:PPM", "APP:ADO", "MOD:XAP-PPM", "PRC:XAP-PPM-ADO-01", "STP:XAP-PPM-ADO-01/S03", "INT:XAP-PPM/ORACLE-PPM-1",
                      "INT:XAP-PPM/PPM-ADO-1", "INT:XAP-PPM/ADO-PPM-1", "INT:XAP-PPM/PPM-ORACLE-1", "ROLE:PMO_ANALYST", "ROLE:SYS_PPM",
                      "GRP:PMO"):
            self.assertIn(ci_id, ids)
        rels = {(r["type"], r["from"], r["to"]) for r in self.full["relationships"]}
        for rel in (("supported_by", "APP:PPM", "GRP:PMO"), ("supported_by", "APP:ADO", "GRP:DEVOPS"),
                    ("integrates_with", "APP:PPM", "INT:XAP-PPM/PPM-ADO-1"), ("integrates_with", "INT:XAP-PPM/PPM-ADO-1", "APP:ADO"),
                    ("runs_through", "INT:XAP-PPM/PPM-ADO-1", "SVC:AIS"), ("runs_through", "INT:XAP-PPM/ORACLE-PPM-1", "SVC:OIC"),
                    ("modelled_in", "INT:XAP-PPM/PPM-ADO-1", "PRC:XAP-PPM-ADO-01")):
            self.assertIn(rel, rels)
        self.assertFalse(any(c["ci_id"].startswith("CAP:PPM/") or c["ci_id"].startswith("CAP:ADO/") for c in self.full["cis"]))

```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_app_overview.py tests/test_itsm_catalog.py tests/test_cmdb.py -q`
Expected: 4 failures:
- `test_projects_flows_connect_oracle_ppm_and_azure_devops` (`StopIteration`, no `delivery` tier)
- `test_front_office_back_office_reporting_over_the_integration_bars` (the tier names)
- `test_itsm_is_in_the_delivery_tier_with_one_connection` (`StopIteration`)
- `test_ppm_and_ado_are_applications_with_the_xap_ppm_integrations` (`INT:XAP-PPM/ORACLE-PPM-1` is not found)

- [ ] **Step 3: Edit `local/viewer/app_connections.yaml`.** Make five edits.
  1. Replace `  - {id: back, name: Back office, apps: [ORACLE, EAM, UKG, ITSM]}` with `  - {id: back, name: Back office, apps: [ORACLE, EAM, UKG]}`.
  2. After `  - {id: reporting, name: Reporting and analytics, apps: [FABRIC, PURVIEW]}`, add `  - {id: delivery, name: Change and delivery, apps: [PPM, ADO, ITSM]}`.
  3. After `  ITSM: {label: ITSM}`, add these two lines:

```yaml
  PPM: {label: PPM}
  ADO: {label: Azure DevOps}
```

  4. In the comment line above the ITSM connection, replace `the ITSM imports the CMDB export. Azure DevOps is not drawn.` with `the ITSM imports the CMDB export.`
  5. After the last line, `  - {from: ITSM, to: ALL, via: AIS, what: "Tickets reference CMDB CIs (the catalog export)", catalog: ITSM-SVM}`, append:

```yaml
  # XAP-PPM (Projects spec, 2026-11-08): projects from Oracle to the portfolio tool (PPM), their scope to Azure DevOps (ADO).
  - {from: ORACLE, to: PPM, via: OIC, what: "Project created in Oracle Project Management", catalog: XAP-PPM}
  - {from: PPM, to: ADO, via: AIS, what: "Business process scope published as Azure Boards work items", catalog: XAP-PPM}
  - {from: ADO, to: PPM, via: AIS, what: "Work item status and progress", catalog: XAP-PPM}
  - {from: PPM, to: ORACLE, via: OIC, what: "Percent complete and milestone status for the Oracle project", catalog: XAP-PPM}
```

- [ ] **Step 4: Run the tests.**

Run: `cd local && python -m pytest tests/test_app_overview.py tests/test_itsm_catalog.py tests/test_cmdb.py tests/test_map_page.py tests/test_hide_application.py -q`
Expected: all pass. That includes the integration rule: Oracle at one end means OIC, and the other Microsoft connections use AIS.

- [ ] **Step 5: Look at the drawing once.** This writes to the scratchpad only. Run from the repository root:

```bash
python -c "import sys,yaml;sys.path.insert(0,'local/viewer');import app_overview as a;apps=yaml.safe_load(open('local/viewer/pillars.yaml',encoding='utf-8'))['applications'];p=a.app_overview_payload(apps);open(sys.argv[1],'w',encoding='utf-8').write('<html><body style=\"background:#fff\">'+p['svg']+'</body></html>');print(len(p['connections']),'connections')" "$SCRATCH/overview.html"
```

Expected: `22 connections`. That is the 17 existing ones, the ITSM line and the four new lines. Open `$SCRATCH/overview.html` in Edge. Check that a fourth column, "Change and delivery", holds PPM, Azure DevOps and ITSM, and that the four lines run through the OIC and AIS bars. Note what you see in the task report.

- [ ] **Step 6: Commit.**

```bash
git add local/viewer/app_connections.yaml local/tests/test_app_overview.py local/tests/test_itsm_catalog.py local/tests/test_cmdb.py
git commit -m "Map: Change and delivery tier (PPM, Azure DevOps, ITSM) and the four XAP-PPM connections; the CMDB exports APP:PPM, APP:ADO and their integrations" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Sample projects and their scope (`projects.yaml`, `projects.py`)

**Files:**
- Create:
  - `local/viewer/projects.yaml`
  - `local/viewer/projects.py`
  - `local/tests/test_projects.py`

**Interfaces:**
- **Consumes:**
  - `data/collected/discovery.yaml` and the catalogs, for the ID checks and the step counts
  - `oracle_roles.yaml`
  - `Visibility` (`active`, `hidden_modules`, `guard_hits`, `redact_value`)
- **Produces** (`local/viewer/projects.py`):
  - `load_projects(path: Path = PROJECTS, catalog: dict | None = None, roles: dict | None = None) -> list`. It raises `ProjectError` (a `ValueError`) that lists every problem.
  - `resolve_scope(project: dict, tree) -> tuple[set, set]`, which returns (L3 IDs, `STP:` exclusions). `tree` is a `tree.json` document or its `applications` list.
  - `projects_payload(projects: list, tree, visibility=None, build: str = "", mdm_doc: dict | None = None, roles: dict | None = None, steps_of=None) -> dict`
  - Helpers: `tree_index(tree) -> dict`, `visible_scope(scope: dict, hidden_modules) -> dict`, `mdm_tables(apps, mdm_doc) -> list[str]`, `module_of(item_id, modules) -> str`, `catalog_steps(module_id) -> dict` and `registered_modules() -> dict`
  - Constants: `PROJECTS`, `TYPES`, `STATUSES`, `FLOWS = "XAP-PPM"` and `NOTE`
  - `main() -> int`, which prints `projects.yaml: 5 projects, 0 problem(s)`
- **The payload** is `{build, sample: true, note, types: [{id, name}], flows: {module, path, process}, projects: [...]}`. Each project has these keys:
  - `id`, `name`, `type`, `type_name`, `status`, `sponsor_role`, `sponsor`, `start`, `end`, `oracle_project`, `ado_project` and `note`
  - `scope`, `modules`, `applications`, `processes` and `exclude_steps`
  - `area_paths: [{path, module, module_name, processes}]`
  - `mdm_tables`
  - `counts: {modules, processes, steps}`

  Tasks 5, 6 and 7 read these names.

- [ ] **Step 1: Write the failing test.** Create `local/tests/test_projects.py`:

```python
"""The sample projects (local/viewer/projects.yaml, projects.py; Projects spec 2026-11-08): the loader's checks, scope
resolution (modules, processes, exclusions, step exclusions), the payload counts, and a site that hides an application."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

import export_checks  # noqa: E402
import projects  # noqa: E402
from visibility import Visibility  # noqa: E402

TREE = {"applications": [
    {"id": "APP1", "pillars": [{"id": "P1", "modules": [
        {"id": "M1", "name": "Module One", "overview": [{"id": "M1-00"}],
         "areas": [{"processes": [{"id": "M1-AR-01"}, {"id": "M1-AR-02"}]}]},
        {"id": "M2", "name": "Module Two", "areas": [{"processes": [{"id": "M2-AR-01"}]}]}]}]},
    {"id": "HIDE", "pillars": [{"id": "PH", "modules": [
        {"id": "H1", "name": "Hidden module", "areas": [{"processes": [{"id": "H1-AR-01"}]}]}]}]},
    {"id": "XAP", "pillars": [{"id": "PRJ", "modules": [
        {"id": "XAP-PPM", "name": "Projects, portfolio scope and delivery", "areas": [{"processes": [{"id": "XAP-PPM-PRJ-01"}]}]}]}]}]}
CATALOG = {"M1": {"M1-AR-01": ["S01", "S02", "E01"], "M1-AR-02": ["S01", "E01"]}, "M2": {"M2-AR-01": ["S01"]},
           "H1": {"H1-AR-01": ["S01", "E01"]}, "XAP-PPM": {"XAP-PPM-PRJ-01": ["S01"]}}
ROLES = {"R1": {"name": "Sponsor One"}}
PILLARS = {"applications": [
    {"id": "APP1", "name": "App One", "pillars": [{"id": "P1", "name": "Pillar One", "modules": ["M1", "M2"]}]},
    {"id": "HIDE", "name": "Hidden Corp", "hidden_in": ["lite"], "redact": {"terms": ["Hidden Corp", "HIDE"], "as": "Other system"},
     "pillars": [{"id": "PH", "name": "Hidden pillar", "modules": ["H1"]}]}]}
steps_of = lambda module: CATALOG.get(module, {})


def project(**changes) -> dict:
    p = {"id": "PRJ-27-901", "name": "Alpha", "type": "implementation", "status": "active", "sponsor_role": "R1",
         "start": "2027-01-04", "end": "2027-06-30", "oracle_project": "ORA-1", "ado_project": "Alpha ADO", "note": "A test.",
         "scope": {"modules": ["M1"], "processes": [], "exclude": []}}
    p.update(changes)
    return p


def load(*items) -> list:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "projects.yaml"
        path.write_text(yaml.safe_dump({"projects": list(items)}, sort_keys=False), encoding="utf-8")
        return projects.load_projects(path, catalog=CATALOG, roles=ROLES)


def payload(items, site="full", tree=TREE, mdm_doc=None) -> dict:
    return projects.projects_payload(items, tree, Visibility.from_pillars(PILLARS, site), "b1", mdm_doc, roles=ROLES, steps_of=steps_of)


class LoaderTests(unittest.TestCase):
    def test_the_repository_file_is_sound(self):
        found = projects.load_projects()
        self.assertEqual([p["id"] for p in found], ["PRJ-27-001", "PRJ-27-002", "PRJ-27-003", "PRJ-27-004", "PRJ-27-005"])
        self.assertEqual(projects.main(), 0)

    def test_the_sample_projects_have_the_spec_scope(self):
        found = {p["id"]: p for p in projects.load_projects()}
        modules = {pid: p["scope"]["modules"] for pid, p in found.items()}
        self.assertEqual(modules["PRJ-27-001"], ["GLG", "CFG", "I2P", "C2C", "AST", "EXP", "XAP-FIN"])
        self.assertEqual(modules["PRJ-27-002"], ["GHR", "ABS", "TLB", "XAP-UKG"])
        self.assertEqual(modules["PRJ-27-003"], ["GLG", "I2P", "PRO", "GHR"])
        self.assertEqual(modules["PRJ-27-004"], ["XAP-EAM", "PRO", "I2P", "ATN-EAM"])
        self.assertEqual(modules["PRJ-27-005"][0], "XAP-SVC")
        self.assertTrue(all(m.startswith("D365-") for m in modules["PRJ-27-005"][1:]))
        self.assertEqual([p["type"] for p in found.values()], ["implementation", "implementation", "upgrade", "integration", "integration"])
        self.assertIn("set by hand", found["PRJ-27-003"]["note"])

    def test_a_good_project_loads(self):
        good = project(scope={"modules": ["M1"], "processes": ["M2-AR-01"], "exclude": ["M2", "M1-AR-02", "STP:M1-AR-01/S02"]})
        self.assertEqual(load(good)[0]["id"], "PRJ-27-901")

    def test_each_kind_of_mistake_is_reported(self):
        bad = project(type="rollout", status="done", sponsor_role="NOPE", start="1 Jan 2027", colour="red",
                      scope={"modules": ["ZZZ"], "processes": ["M1-AR-99", "M1"], "exclude": ["Q-1", "STP:M1-AR-01/S09"], "extra": []})
        with self.assertRaises(projects.ProjectError) as caught:
            load(bad, project(id="PRJ-27-901"), project(id="P-1"))
        text = str(caught.exception)
        for part in ("type 'rollout' is not one of", "status 'done' is not one of", "sponsor_role NOPE is not in oracle_roles.yaml",
                     "start '1 Jan 2027' is not a YYYY-MM-DD date", "unknown field colour", "unknown scope key extra",
                     "module ZZZ is not a registered catalog", "processes M1-AR-99 is not an L3 process",
                     "processes M1 is not an L3 process", "exclude Q-1 is not an L3 process",
                     "exclude STP:M1-AR-01/S09 is not a step", "PRJ-27-901: duplicate project ID", "P-1: an ID is PRJ-<yy>-<nnn>"):
            self.assertIn(part, text)

    def test_a_missing_field_is_reported(self):
        bad = project()
        del bad["ado_project"]
        with self.assertRaises(projects.ProjectError) as caught:
            load(bad)
        self.assertIn("PRJ-27-901: ado_project is missing", str(caught.exception))


class ResolveTests(unittest.TestCase):
    def resolve(self, **scope):
        return projects.resolve_scope({"scope": scope}, TREE)

    def test_a_module_brings_all_its_processes(self):
        self.assertEqual(self.resolve(modules=["M1"]), ({"M1-00", "M1-AR-01", "M1-AR-02"}, set()))

    def test_a_listed_process_is_added(self):
        self.assertEqual(self.resolve(modules=["M1"], processes=["M2-AR-01"])[0], {"M1-00", "M1-AR-01", "M1-AR-02", "M2-AR-01"})

    def test_an_excluded_process_or_module_is_removed(self):
        self.assertEqual(self.resolve(modules=["M1", "M2"], exclude=["M1-AR-02", "M2"])[0], {"M1-00", "M1-AR-01"})

    def test_a_step_exclusion_removes_only_that_step(self):
        processes, steps = self.resolve(modules=["M1"], exclude=["STP:M1-AR-01/S02", "STP:M2-AR-01/S01"])
        self.assertIn("M1-AR-01", processes)
        self.assertEqual(steps, {"STP:M1-AR-01/S02"})            # M2-AR-01 is not in scope, so its step is not counted

    def test_what_the_site_does_not_publish_is_left_out(self):
        self.assertEqual(self.resolve(modules=["M9"], processes=["M9-AR-01"]), (set(), set()))
        self.assertEqual(projects.resolve_scope({"scope": {"modules": ["M2"]}}, TREE["applications"])[0], {"M2-AR-01"})


class PayloadTests(unittest.TestCase):
    def test_counts_area_paths_and_fields(self):
        doc = payload([project(scope={"modules": ["M1"], "processes": ["M2-AR-01"], "exclude": ["M1-AR-02", "STP:M1-AR-01/S02"]})])
        p = doc["projects"][0]
        self.assertEqual(doc["build"], "b1")
        self.assertTrue(doc["sample"])
        self.assertIn("fictional", doc["note"])
        self.assertEqual([t["id"] for t in doc["types"]], ["implementation", "upgrade", "integration"])
        self.assertEqual(p["counts"], {"modules": 2, "processes": 3, "steps": 3})      # (3 - 1) steps of M1-AR-01, 1 of M2-AR-01
        self.assertEqual(p["processes"], ["M1-00", "M1-AR-01", "M2-AR-01"])
        self.assertEqual(p["exclude_steps"], ["STP:M1-AR-01/S02"])
        self.assertEqual(p["modules"], ["M1", "M2"])
        self.assertEqual(p["applications"], ["APP1"])
        self.assertEqual(p["area_paths"], [
            {"path": "Alpha ADO\\M1", "module": "M1", "module_name": "Module One", "processes": 2},
            {"path": "Alpha ADO\\M2", "module": "M2", "module_name": "Module Two", "processes": 1}])
        self.assertEqual((p["sponsor"], p["type_name"], p["start"], p["oracle_project"]), ("Sponsor One", "Implementation", "2027-01-04", "ORA-1"))

    def test_flows_link_to_xap_ppm_once_the_tree_holds_it(self):
        self.assertEqual(payload([project()])["flows"], {"module": "XAP-PPM", "path": "XAP/PRJ/XAP-PPM", "process": "XAP-PPM-PRJ-01"})
        tree = {"applications": TREE["applications"][:1]}
        self.assertEqual(payload([project()], tree=tree)["flows"]["path"], "")

    def test_lite_drops_the_ids_of_a_hidden_application(self):
        scoped = project(scope={"modules": ["M1", "H1"], "processes": ["H1-AR-01"], "exclude": ["STP:H1-AR-01/S01", "M1-AR-02"]})
        full = payload([scoped])["projects"][0]
        self.assertIn("H1", full["modules"])
        self.assertEqual(full["counts"]["processes"], 3)
        lite_doc = payload([scoped], "lite")
        lite = lite_doc["projects"][0]
        self.assertEqual(lite["scope"], {"modules": ["M1"], "processes": [], "exclude": ["M1-AR-02"]})
        self.assertEqual(lite["modules"], ["M1"])
        self.assertEqual(lite["counts"], {"modules": 1, "processes": 2, "steps": 3})
        text = json.dumps(lite_doc)
        for term in ("H1", "HIDE", "Hidden Corp"):
            self.assertNotIn(term, text)
        self.assertEqual(Visibility.from_pillars(PILLARS, "lite").guard_hits(text), [])

    def test_a_project_that_names_a_hidden_application_stops_a_lite_build(self):
        named = project(name="Hidden Corp roll-out")
        self.assertEqual(payload([named])["projects"][0]["name"], "Hidden Corp roll-out")
        with self.assertRaises(projects.ProjectError) as caught:
            payload([named], "lite")
        self.assertIn("PRJ-27-901: the name or note names an application hidden on this site", str(caught.exception))

    def test_mdm_tables_follow_the_applications_in_scope(self):
        mdm_doc = {"tables": [{"id": "t_oracle", "authoring_system": "Oracle Payables"},
                              {"id": "t_eam", "attribute_groups": [{"owner": "Octave EAM"}]},
                              {"id": "t_both", "xrefs": [{"system": "Octave EAM"}, {"system": "Oracle"}]},
                              {"id": "t_control"}]}
        self.assertEqual(projects.mdm_tables(["ORACLE", "XAP"], mdm_doc), ["t_oracle", "t_both", "t_control"])
        self.assertEqual(projects.mdm_tables(["EAM"], mdm_doc), ["t_eam", "t_both", "t_control"])
        self.assertEqual(payload([project()], mdm_doc=mdm_doc)["projects"][0]["mdm_tables"], ["t_control"])   # APP1 feeds none

    def test_payload_has_no_forbidden_key(self):
        found = set()
        export_checks._walk_keys(payload([project()]), found)
        self.assertEqual(found & export_checks.FORBIDDEN_KEYS, set())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it.**

Run: `cd local && python -m pytest tests/test_projects.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'projects'`.

- [ ] **Step 3: Create `local/viewer/projects.yaml`:**

```yaml
# Sample projects: a fictional extract from the project portfolio tool, called PPM until one is chosen (spec
# docs/superpowers/specs/2026-11-08-projects-ppm-design.md). Not real projects, sponsors, dates or numbers.
# local/viewer/projects.py checks this file and writes data/projects.json; in the viewers a project is a filter that shows
# only its scope (projectfilter.js) and the Projects page lists them (projects.html). Sample projects never change in_scope.
#
# id: PRJ-<yy>-<nnn>.  type: implementation, upgrade or integration.  status: proposed, active or closed.
# sponsor_role: a role key in data/collected/roles/oracle_roles.yaml.  start, end: "YYYY-MM-DD".
# oracle_project: the project number in Oracle Project Management.  ado_project: its Azure DevOps project.
# scope: modules (module IDs: all their processes), processes (L3 process IDs) and exclude (module IDs, L3 process IDs,
#   or STP:<process>/<step>, which leaves out that step only). Names and notes must not name an application that a site
#   hides (pillars.yaml hidden_in); projects.py stops the build if one does.
projects:
  - id: PRJ-27-001
    name: ERP Phase 1 implementation
    type: implementation
    status: active
    sponsor_role: GL_MGR
    start: "2027-01-11"
    end: "2027-12-17"
    oracle_project: ORA-PRJ-10001
    ado_project: ERP Phase 1
    note: "Core finance and the subledger feeds. Leased assets and journal approval are left for a later phase."
    scope:
      modules: [GLG, CFG, I2P, C2C, AST, EXP, XAP-FIN]
      processes: []
      exclude: [AST-ACQ-03, AST-ACQ-04, "STP:GLG-JNL-01/S05"]
  - id: PRJ-27-002
    name: HCM implementation with UKG
    type: implementation
    status: active
    sponsor_role: HR_VP
    start: "2027-02-01"
    end: "2028-03-31"
    oracle_project: ORA-PRJ-10002
    ado_project: HCM with UKG
    note: "Core HR, absence and time with the UKG integration, and the UKG reporting feed to Fabric."
    scope:
      modules: [GHR, ABS, TLB, XAP-UKG]
      processes: [XAP-RPT-BRZ-03]
      exclude: []
  - id: PRJ-27-003
    name: Oracle 26D quarterly upgrade
    type: upgrade
    status: proposed
    sponsor_role: IT_APP_ADMIN
    start: "2027-04-05"
    end: "2027-05-28"
    oracle_project: ORA-PRJ-10003
    ado_project: Oracle 26D upgrade
    note: "The modules with 26D changes in the guide comparison. The release register has no lines yet, so the list is set by hand."
    scope:
      modules: [GLG, I2P, PRO, GHR]
      processes: []
      exclude: []
  - id: PRJ-27-004
    name: "EAM–Oracle procurement integration"
    type: integration
    status: active
    sponsor_role: EAM_ASSET_MGR
    start: "2027-03-01"
    end: "2027-10-29"
    oracle_project: ORA-PRJ-10004
    ado_project: EAM procurement integration
    note: "Octave EAM requisitions, purchase orders, receipts and invoices with Oracle Procurement and Payables."
    scope:
      modules: [XAP-EAM, PRO, I2P, ATN-EAM]
      processes: []
      exclude: []
  - id: PRJ-27-005
    name: Customer service integrations
    type: integration
    status: closed
    sponsor_role: PROCESS_OWNER
    start: "2026-09-07"
    end: "2027-02-26"
    oracle_project: ORA-PRJ-10005
    ado_project: Customer service integrations
    note: "Dynamics 365 cases to Octave EAM service requests, with the Dynamics 365 modules."
    scope:
      modules: [XAP-SVC, D365-SAL, D365-SVC, D365-FLD, D365-CIJ, D365-CID, D365-CVO, D365-COM]
      processes: []
      exclude: []
```

- [ ] **Step 4: Create `local/viewer/projects.py`:**

```python
"""Sample projects (a fictional extract from the portfolio tool, local/viewer/projects.yaml) as the static site's
data/projects.json. A project's business process scope is a list of the Hub's frozen catalog IDs, and in the viewers a
project is a filter (projectfilter.js) that shows only its scope. Sample projects never change in_scope.

    load_projects(path) -> [project]         checks the file; raises ProjectError listing every problem
    resolve_scope(project, tree) -> (process IDs, step exclusions)
    projects_payload(projects, tree, visibility) -> data/projects.json

Scope: every process of each listed module, plus each listed process, minus each exclusion (a module, a process, or
STP:<process>/<step>, which leaves out that step only). It resolves against the site's own tree, so admin-only processes
and the modules of a hidden application are never listed. On a site that hides an application (pillars.yaml hidden_in),
the scope IDs of its modules are dropped before anything is resolved, and a project whose name or note names it stops
the build. The leak guard then checks data/projects.json with the rest of the site.
"""
from __future__ import annotations

import functools
import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROJECTS = HERE / "projects.yaml"
COLLECTED = REPO / "data" / "collected"
DISCOVERY = COLLECTED / "discovery.yaml"
ROLES = COLLECTED / "roles" / "oracle_roles.yaml"

TYPES = {"implementation": "Implementation", "upgrade": "Upgrade", "integration": "Integration"}
STATUSES = ("proposed", "active", "closed")
REQUIRED = ("id", "name", "type", "status", "sponsor_role", "start", "end", "oracle_project", "ado_project")
KEYS = set(REQUIRED) | {"note", "scope"}
SCOPE_KEYS = {"modules", "processes", "exclude"}
STEP = "STP:"
PROJECT_ID = re.compile(r"^PRJ-\d{2}-\d{3}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FLOWS = "XAP-PPM"                 # the catalog module that models the Oracle, PPM and Azure DevOps flows
NOTE = "The data is fictional: not real projects, sponsors, dates or numbers."
# The MDM page (data/mdm.json) names the applications that feed a table in free text (authoring system, attribute group
# owners, cross-references, inputs). A table belongs to a project when one of them is an application with a module in its
# scope. A table that names none (the control tables) serves every table and is always listed.
MDM_SYSTEMS = (("Oracle", "ORACLE"), ("Octave", "EAM"), ("UKG", "UKG"), ("Dynamics 365", "D365"), ("POSSE", "POSSE"),
               ("Fabric", "FABRIC"))


class ProjectError(ValueError):
    pass


def load_yaml(path: Path):
    """A YAML file with the C loader when PyYAML has it."""
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}


@functools.lru_cache(maxsize=None)
def registered_modules() -> dict:
    """{module ID: catalog path} for every catalog in discovery.yaml."""
    return {Path(e["catalog"]).stem.upper(): COLLECTED / e["catalog"] for e in load_yaml(DISCOVERY).get("catalogs") or []}


@functools.lru_cache(maxsize=None)
def catalog_steps(module_id: str) -> dict:
    """{L3 ID: (step IDs)} for one registered module, read from its catalog ({} for a module with no catalog)."""
    path = registered_modules().get(module_id)
    if not path:
        return {}
    doc = load_yaml(path)
    return {p["id"]: tuple(s["id"] for s in p.get("steps") or []) for a in doc.get("areas") or [] for p in a.get("processes") or []}


def module_of(item_id: str, modules) -> str:
    """The module an ID belongs to: the longest module ID that is the ID itself or a prefix of it followed by "-"."""
    item_id = str(item_id)
    if item_id.startswith(STEP):
        item_id = item_id[len(STEP):].split("/", 1)[0]
    found = [m for m in modules if item_id == m or item_id.startswith(m + "-")]
    return max(found, key=len) if found else ""


def load_projects(path: Path = PROJECTS, catalog: dict | None = None, roles: dict | None = None) -> list:
    """The projects in projects.yaml, checked. catalog: {module ID: {L3 ID: [step IDs]}} (default: the registered
    catalogs); roles: the oracle_roles.yaml roles mapping (default: that file)."""
    doc = load_yaml(path)
    steps_of = (lambda m: catalog.get(m) or {}) if catalog is not None else catalog_steps
    modules = set(catalog) if catalog is not None else set(registered_modules())
    roles = roles if roles is not None else load_yaml(ROLES).get("roles") or {}
    problems, seen = [], set()
    for p in doc.get("projects") or []:
        pid = str(p.get("id") or "?")
        problems += [f"{pid}: {key} is missing" for key in REQUIRED if not p.get(key)]
        problems += [f"{pid}: unknown field {key}" for key in sorted(set(p) - KEYS)]
        if not PROJECT_ID.match(pid):
            problems.append(f"{pid}: an ID is PRJ-<yy>-<nnn>")
        if pid in seen:
            problems.append(f"{pid}: duplicate project ID")
        seen.add(pid)
        if p.get("type") not in TYPES:
            problems.append(f"{pid}: type {p.get('type')!r} is not one of {', '.join(TYPES)}")
        if p.get("status") not in STATUSES:
            problems.append(f"{pid}: status {p.get('status')!r} is not one of {', '.join(STATUSES)}")
        if p.get("sponsor_role") and p["sponsor_role"] not in roles:
            problems.append(f"{pid}: sponsor_role {p['sponsor_role']} is not in oracle_roles.yaml")
        for key in ("start", "end"):
            if p.get(key) and not DATE.match(str(p[key])):
                problems.append(f"{pid}: {key} {p[key]!r} is not a YYYY-MM-DD date")
        scope = p.get("scope") or {}
        problems += [f"{pid}: unknown scope key {key}" for key in sorted(set(scope) - SCOPE_KEYS)]
        for m in scope.get("modules") or []:
            if m not in modules:
                problems.append(f"{pid}: module {m} is not a registered catalog")
        for where in ("processes", "exclude"):
            for item in scope.get(where) or []:
                item = str(item)
                if where == "exclude" and item in modules:
                    continue
                if item.startswith(STEP):
                    proc, _, step = item[len(STEP):].partition("/")
                    if step not in steps_of(module_of(proc, modules)).get(proc, ()):
                        problems.append(f"{pid}: {where} {item} is not a step in the catalog")
                elif item not in steps_of(module_of(item, modules)):
                    problems.append(f"{pid}: {where} {item} is not an L3 process in the catalog")
    if problems:
        raise ProjectError("projects.yaml:\n  " + "\n  ".join(problems))
    return list(doc.get("projects") or [])


def tree_index(tree) -> dict:
    """{module ID: {app, pillar, name, processes}} in tree order; processes are the L3 IDs the site publishes for it.
    tree: the site's data/tree.json document or its `applications` list."""
    apps = (tree.get("applications") or []) if isinstance(tree, dict) else (tree or [])
    index = {}
    for app in apps:
        for pillar in app.get("pillars") or []:
            for module in pillar.get("modules") or []:
                procs = [p["id"] for p in module.get("overview") or []]
                procs += [p["id"] for area in module.get("areas") or [] for p in area.get("processes") or []]
                index[module["id"]] = {"app": app["id"], "pillar": pillar["id"], "name": module.get("name") or module["id"],
                                       "processes": procs}
    return index


def resolve_scope(project: dict, tree) -> tuple:
    """(set of L3 IDs, set of STP:<process>/<step> exclusions) for a project on a site. Only what the tree holds counts,
    and a step exclusion is kept only while its process is in scope."""
    index = tree_index(tree)
    known = {pid for info in index.values() for pid in info["processes"]}
    scope = project.get("scope") or {}
    chosen = set()
    for m in scope.get("modules") or []:
        chosen.update((index.get(m) or {}).get("processes") or [])
    chosen.update(pid for pid in scope.get("processes") or [] if pid in known)
    steps = set()
    for item in scope.get("exclude") or []:
        item = str(item)
        if item.startswith(STEP):
            steps.add(item)
        elif item in index:
            chosen.difference_update(index[item]["processes"])
        else:
            chosen.discard(item)
    steps = {s for s in steps if s[len(STEP):].split("/", 1)[0] in chosen}
    return chosen, steps


def visible_scope(scope: dict, hidden_modules) -> dict:
    """The scope with every ID of a hidden module dropped (a lite site never sees them)."""
    hidden = set(hidden_modules or ())
    if not hidden:
        return {key: list(scope.get(key) or []) for key in ("modules", "processes", "exclude")}
    keep = lambda item: module_of(item, hidden) == ""
    return {"modules": [m for m in scope.get("modules") or [] if m not in hidden],
            "processes": [p for p in scope.get("processes") or [] if keep(p)],
            "exclude": [x for x in scope.get("exclude") or [] if x not in hidden and keep(x)]}


def mdm_tables(apps, mdm_doc: dict | None) -> list:
    """The IDs of the MDM tables (data/mdm.json) fed by any of these applications, in the MDM page's order."""
    out = []
    for t in (mdm_doc or {}).get("tables") or []:
        texts = [t.get("authoring_system")] + [g.get("owner") for g in t.get("attribute_groups") or []]
        texts += [x.get("system") for x in (t.get("xrefs") or []) + (t.get("inputs") or [])]
        texts = [str(x) for x in texts if x]
        feeds = {app for text in texts for word, app in MDM_SYSTEMS if word.lower() in text.lower()}
        if not texts or feeds & set(apps):
            out.append(t["id"])
    return out


def projects_payload(projects: list, tree, visibility=None, build: str = "", mdm_doc: dict | None = None,
                     roles: dict | None = None, steps_of=None) -> dict:
    """data/projects.json for one site: {build, sample, note, types, flows, projects}. Each project carries its fields,
    its visible scope, the processes it resolves to, its modules, applications, ADO area paths (one per module), MDM
    tables and counts (modules, processes, steps). steps_of(module ID) -> {L3 ID: step IDs} (default: the catalogs)."""
    vis = visibility
    active = vis is not None and vis.active
    steps_of = steps_of or catalog_steps
    roles = roles if roles is not None else load_yaml(ROLES).get("roles") or {}
    index = tree_index(tree)
    out = []
    for p in projects:
        if active:
            hits = vis.guard_hits(" ".join(str(p.get(k) or "") for k in ("name", "note", "oracle_project", "ado_project")))
            if hits:
                raise ProjectError(f"{p['id']}: the name or note names an application hidden on this site ({', '.join(hits)})")
        scope = visible_scope(p.get("scope") or {}, vis.hidden_modules if active else ())
        processes, exclude_steps = resolve_scope({"scope": scope}, tree)
        modules = [m for m, info in index.items() if processes.intersection(info["processes"])]
        apps = list(dict.fromkeys(index[m]["app"] for m in modules))
        n_steps = sum(len(steps_of(m).get(pid, ())) for m in modules for pid in index[m]["processes"] if pid in processes)
        out.append({
            "id": p["id"], "name": p["name"], "type": p["type"], "type_name": TYPES[p["type"]], "status": p["status"],
            "sponsor_role": p["sponsor_role"], "sponsor": (roles.get(p["sponsor_role"]) or {}).get("name") or p["sponsor_role"],
            "start": str(p["start"]), "end": str(p["end"]), "oracle_project": p["oracle_project"],
            "ado_project": p["ado_project"], "note": p.get("note") or "", "scope": scope,
            "modules": modules, "applications": apps, "processes": sorted(processes), "exclude_steps": sorted(exclude_steps),
            "area_paths": [{"path": f"{p['ado_project']}\\{m}", "module": m, "module_name": index[m]["name"],
                            "processes": len(processes.intersection(index[m]["processes"]))} for m in modules],
            "mdm_tables": mdm_tables(apps, mdm_doc),
            "counts": {"modules": len(modules), "processes": len(processes), "steps": n_steps - len(exclude_steps)},
        })
    flows = index.get(FLOWS)
    doc = {"build": build, "sample": True, "note": NOTE,
           "types": [{"id": key, "name": name} for key, name in TYPES.items()],
           "flows": {"module": FLOWS, "path": f"{flows['app']}/{flows['pillar']}/{FLOWS}" if flows else "",
                     "process": flows["processes"][0] if flows and flows["processes"] else ""},
           "projects": out}
    if active:
        doc = vis.redact_value(doc)
        hits = vis.guard_hits(json.dumps(doc, ensure_ascii=False))
        if hits:
            raise ProjectError(f"data/projects.json still names a hidden application: {hits}")
    return doc


def main() -> int:
    try:
        projects = load_projects()
    except ProjectError as error:
        print(error)
        return 1
    print(f"projects.yaml: {len(projects)} projects, 0 problem(s)")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
```

- [ ] **Step 5: Run the tests and the checker.**

Run: `cd local && python -m pytest tests/test_projects.py -q`
Expected: `16 passed`, in about 2 seconds.

Run: `python local/viewer/projects.py`
Expected: `projects.yaml: 5 projects, 0 problem(s)`, and exit code 0.

- [ ] **Step 6: Commit.**

```bash
git add local/viewer/projects.yaml local/viewer/projects.py local/tests/test_projects.py
git commit -m "Projects: five fictional sample projects (PPM extract) and projects.py: checks, scope resolution with exclusions and step exclusions, payload with counts, ADO area paths and MDM tables; hidden applications dropped" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Export wiring (`data/projects.json` in full, lite and UI-only builds)

**Files:**
- Create:
  - `local/tests/test_projects_page.py`
- Modify:
  - `local/viewer/export_static.py`
  - `local/viewer/export_checks.py`
  - `local/tests/test_viewer_static.py`

**Interfaces:**
- **Consumes:**
  - `projects.load_projects`, `projects.projects_payload` and `projects.ProjectError` (Task 3)
  - `mdm_payload(vis)` (MDM work)
  - `write_json`, `BuildError` and `Visibility` in `export_static.py`
- **Produces** (`export_static.py`):
  - `write_projects(out: Path, tree_apps: list, build_id: str, visibility: Visibility | None = None) -> None`
  - `write_projects_from_site(stage: Path, out: Path, build_id: str, visibility: Visibility | None = None) -> bool`
  - `build_site` and `update_ui` call them.
  - `export_checks.check_admin_only` also reads `data/projects.json`.
- **Leak guard.** It needs no change. `build_site` runs `vis.check_site(out)` over the finished site, `update_ui` runs `vis.check_site(stage)` on everything it writes, and `publish_build` checks the staged plugin. `data/projects.json` is a file of the site, so all three cover it. `test_projects_page.py` proves that the guard reads the file.

- [ ] **Step 1: Write the failing tests.**
  1. **Create `local/tests/test_projects_page.py`.** Tasks 5 and 6 add classes to it, directly before its last two lines.

```python
"""Projects (spec docs/superpowers/specs/2026-11-08-projects-ppm-design.md): data/projects.json in full, lite and UI-only
builds (export_static.py), the Project filter (projectfilter.js) on the pages that filter processes, and the Projects page
(projects.html, projects.js) with its WordPress view. Node runs the scripts with small stand-ins for the page, like
test_map_page.py and test_mdm_page.py."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "wordpress"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_static  # noqa: E402
from visibility import Visibility  # noqa: E402

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
WEB = VIEWER / "web"
REPO = Path(__file__).resolve().parents[2]
# A lite tree with one XAP module and, though a real lite tree never has it, the hidden application's module.
LITE_TREE = [
    {"id": "XAP", "pillars": [{"id": "FCL", "modules": [{"id": "XAP-FIN", "name": "Subledger feeds", "areas": [
        {"processes": [{"id": "XAP-FIN-POS-01"}]}]}]}]},
    {"id": "POSSE", "pillars": [{"id": "PPLB", "modules": [{"id": "POS-PLS", "name": "Permits", "areas": [
        {"processes": [{"id": "POS-PLS-PMT-01"}]}]}]}]}]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class ExportTests(unittest.TestCase):
    def test_full_lite_and_ui_only_builds_write_projects_json(self):
        src = read(VIEWER / "export_static.py")
        update = src[src.index("def update_ui("):src.index("def git_commit(")]
        self.assertIn("write_projects_from_site(stage, out, build_id, vis)", update)
        build = src[src.index("def build_site("):]
        self.assertIn('write_projects(out, tree["applications"], build_id, vis)', build)

    def test_lite_projects_json_passes_the_leak_guard_and_the_guard_reads_it(self):
        vis = Visibility.load("lite")
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            export_static.write_projects(site, LITE_TREE, "b1", vis)
            doc = json.loads(read(site / "data" / "projects.json"))
            self.assertEqual(doc["build"], "b1")
            self.assertEqual(len(doc["projects"]), 5)
            self.assertEqual(doc["projects"][0]["modules"], ["XAP-FIN"])     # PRJ-27-001; its other modules are not in this tree
            self.assertEqual(vis.check_site(site), [])
            (site / "data" / "projects.json").write_text('{"projects": [{"name": "POSSE roll-out"}]}', encoding="utf-8")
            self.assertTrue(any("data/projects.json" in line for line in vis.check_site(site)))


if __name__ == "__main__":
    unittest.main()
```

  2. **In `local/tests/test_viewer_static.py`, `CheckTests`:** replace

```python
        self.site = Path(self.tmp.name)

    def test_extensions_reject_python_and_yaml(self):
```

  with:

```python
        self.site = Path(self.tmp.name)

    def test_admin_only_process_in_projects_json_is_found(self):
        write(self.site / "data" / "projects.json", '{"projects":[{"processes":["T-3","T-4"]}]}')
        self.assertEqual(checks.check_admin_only(self.site, {"T-3"}), ["admin-only process T-3 appears in data/projects.json"])

    def test_extensions_reject_python_and_yaml(self):
```

  3. **In `BuildTests`:** insert this method directly before the line `    def test_nothing_confidential_is_published(self):`:

```python
    def test_site_has_the_sample_projects(self):
        out, summary = self.build()
        doc = json.loads((out / "data" / "projects.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["build"], summary["build"])
        self.assertEqual([p["id"] for p in doc["projects"]], ["PRJ-27-001", "PRJ-27-002", "PRJ-27-003", "PRJ-27-004", "PRJ-27-005"])
        self.assertTrue(all(p["counts"]["processes"] == 0 for p in doc["projects"]))   # the stub tree holds no sample module

```

  4. **In `test_ui_only_refresh_updates_pages_and_leaves_the_data_alone`:** replace the two lines

```python
        rebuilt = [k for k in data_after if k in ("data/app_overview.json", "data/itsm.json") or k.startswith("data/cmdb/")]
        self.assertEqual(sorted(rebuilt), ["data/app_overview.json", "data/cmdb/index.json", "data/itsm.json"])
```

  with:

```python
        rebuilt = [k for k in data_after if k in ("data/app_overview.json", "data/itsm.json", "data/projects.json")
                   or k.startswith("data/cmdb/")]
        self.assertEqual(sorted(rebuilt), ["data/app_overview.json", "data/cmdb/index.json", "data/itsm.json", "data/projects.json"])
```

  Pre-flight allowed one case where the two lines already list `"data/mdm.json"`. In that case, keep `"data/mdm.json"` in both the tuple and the expected list, and add `"data/projects.json"` after it.

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_projects_page.py tests/test_viewer_static.py -q`
Expected: 5 failures:
- `test_full_lite_and_ui_only_builds_write_projects_json` (the call is not in the source)
- `test_lite_projects_json_passes_the_leak_guard_and_the_guard_reads_it` (`AttributeError: module 'export_static' has no attribute 'write_projects'`)
- `test_admin_only_process_in_projects_json_is_found` (an empty list)
- `test_site_has_the_sample_projects` (`FileNotFoundError ... data/projects.json`)
- `test_ui_only_refresh_updates_pages_and_leaves_the_data_alone` (the rebuilt list has no `data/projects.json`)

- [ ] **Step 3: Update `local/viewer/export_checks.py`.** In `check_admin_only`, replace:

```python
        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json"):
```

with:

```python
        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json", "projects.json"):
```

- [ ] **Step 4: Update `local/viewer/export_static.py`.**
  1. After `from mdm_model import mdm_payload  # noqa: E402`, add:

```python
import projects as sample_projects  # noqa: E402
```

  2. Insert directly before `def site_visibility(site: str) -> Visibility:`:

```python
def write_projects(out: Path, tree_apps: list, build_id: str, visibility: Visibility | None = None) -> None:
    """data/projects.json: the sample projects (projects.yaml) resolved against the site's own tree, so a full build and a
    UI-only refresh write the same file. A site that hides an application drops its scope IDs (projects.py), and the leak
    guard checks the file with the rest of the site. The first call reads the catalogs of the modules in scope for the
    step counts (about 12 seconds on the real site)."""
    vis = visibility or Visibility()
    try:
        doc = sample_projects.projects_payload(sample_projects.load_projects(), tree_apps, vis, build_id, mdm_payload(vis))
    except sample_projects.ProjectError as error:
        raise BuildError(str(error)) from error
    write_json(out / "data" / "projects.json", doc)


def write_projects_from_site(stage: Path, out: Path, build_id: str, visibility: Visibility | None = None) -> bool:
    """A UI-only refresh keeps the site's data, so data/projects.json is rebuilt from the site's own data/tree.json, like
    app_overview.json. False for a site without a tree."""
    tree_path = out / "data" / "tree.json"
    if not tree_path.is_file():
        return False
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    write_projects(stage, tree["applications"], build_id, visibility)
    return True


```

  3. In `update_ui`, directly after the line `        write_json(stage / "data" / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page`, add:

```python
        write_projects_from_site(stage, out, build_id, vis)   # the sample projects (projects.yaml): Projects page and filter
```

  4. In `build_site`, directly after the line `    write_json(data / "mdm.json", mdm_payload(vis))   # the sample MDM tables (mdm_model.yaml), MDM page`, add:

```python
    write_projects(out, tree["applications"], build_id, vis)   # the sample projects (projects.yaml): Projects page and filter
```

- [ ] **Step 5: Run the tests.**

Run: `cd local && python -m pytest tests/test_projects_page.py tests/test_viewer_static.py tests/test_projects.py tests/test_mdm_page.py -q`
Expected: all pass. `test_projects_page.py` has 2 tests so far.

- [ ] **Step 6: Measure the real output once.** This writes to the scratchpad only. Run from the repository root:

```bash
python -c "import json,sys,time,pathlib;sys.path.insert(0,'local/viewer');import export_static as e;from visibility import Visibility;out=pathlib.Path(sys.argv[1]);[print(site, (lambda t0: (e.write_projects(out/site, json.loads(pathlib.Path(src,'data/tree.json').read_text(encoding='utf-8'))['applications'], 'measure', Visibility.load(site)), round(time.time()-t0,1)))(time.time())[1], 's', (out/site/'data/projects.json').stat().st_size, 'bytes', Visibility.load(site).check_site(out/site)) for site, src in (('full','dist/web'),('lite','dist/web-lite'))]" "$SCRATCH/projects-measure"
```

Expected:
- A line `full 12.0 s 75655 bytes []`, give or take, and then `lite 1.5 s 75667 bytes []`.
- Both leak lists empty.

Write the numbers in the task report. If the lite list is not empty, stop and report it.

- [ ] **Step 7: Commit.**

```bash
git add local/viewer/export_static.py local/viewer/export_checks.py local/tests/test_viewer_static.py local/tests/test_projects_page.py
git commit -m "Export: data/projects.json in full, lite and UI-only builds, resolved from the site's own tree; admin-only check reads it" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: The Project filter (`projectfilter.js`) on every page that filters processes

**Files:**
- Create:
  - `local/viewer/web/static/projectfilter.js`
- Modify:
  - `local/viewer/web/static/rolefilter.js`
  - `local/viewer/web/static/data.js`
  - `local/viewer/web/static/app.js`
  - `local/viewer/web/static/capabilities.js`
  - `local/viewer/web/static/tiles.js`
  - `local/viewer/web/static/map.js`
  - `local/viewer/web/static/mdm.js`
  - `local/viewer/web/static/app.css`
  - Ten page templates in `local/viewer/web`: `bp.html`, `capabilities.html`, `index.html`, `map.html`, `mdm.html`, `process.html`, `processes.html`, `roles.html`, `tiles.html` and `training.html`
  - `local/tests/test_projects_page.py`

**Interfaces:**
- **Consumes:**
  - `data/projects.json` (Task 4) through the new `rexData.projects()`
  - `rexFilters.add(element, {active, clear})` and `rexFilters.refresh()` (filters.js)
  - `rexStore.get` and `rexStore.set`
  - `rexRoleFilter.notify()`
- **Produces:** `window.rexProjects`, with these members:
  - `ready` (a Promise)
  - `list() -> project[]`
  - `current() -> project | null`
  - `active() -> boolean`
  - `has(processId) -> boolean`
  - `set(id)`
  - `crumbText() -> "Project: <name>" | ""`
  - `crumbNodes() -> [span.project-crumb, span.sep] | []`
  - `onChange(fn)`

  Its `rexStore` key is `project`, and its address parameter is `?project=<id>`.
- **Who uses it:**
  - `rolefilter.js` `has()` and `active()` include the project, so every page that honours the Role filter honours it too.
  - `map.js` and `mdm.js` read `current()`. Each project carries `applications`, `modules` and `mdm_tables`.
  - Task 6 (`projects.js`) and Task 7 (`itsm.js`) use `set`, `current` and `onChange`.

- [ ] **Step 1: Write the failing tests.** In `local/tests/test_projects_page.py`, insert this block directly before the last two lines (`if __name__ == "__main__":` and `    unittest.main()`):

```python
FILTERED_PAGES = ("bp.html", "capabilities.html", "index.html", "map.html", "mdm.html", "process.html", "processes.html",
                  "roles.html", "tiles.html", "training.html")


class FilterWiringTests(unittest.TestCase):
    def test_pages_load_projectfilter_right_after_filters(self):
        for name in FILTERED_PAGES:
            scripts = re.findall(r'src="static/([\w.-]+\.js)"', read(WEB / name))
            self.assertIn("projectfilter.js", scripts, name)
            self.assertEqual(scripts.index("projectfilter.js"), scripts.index("filters.js") + 1, name)

    def test_role_filter_combines_the_project_as_an_and(self):
        src = read(WEB / "static" / "rolefilter.js")
        self.assertIn("(!window.rexProjects || window.rexProjects.has(id))", src)
        self.assertIn("Boolean(window.rexProjects && window.rexProjects.active())", src)

    def test_breadcrumbs_start_with_the_project(self):
        static = WEB / "static"
        self.assertEqual(read(static / "app.js").count("window.rexProjects.crumbText()"), 3)
        self.assertIn("window.rexProjects && window.rexProjects.crumbText(), \"Business capabilities\"", read(static / "capabilities.js"))
        self.assertEqual(read(static / "tiles.js").count("crumbsEl.replaceChildren(...projectCrumb());"), 3)
        for name in ("map.js", "mdm.js"):
            self.assertIn("nav.append(...window.rexProjects.crumbNodes())", read(static / name), name)

    def test_data_js_reads_projects_json_and_the_styles_mark_the_project(self):
        self.assertIn('projects: () => getJson("data/projects.json")', read(WEB / "static" / "data.js"))
        css = read(WEB / "static" / "app.css")
        for rule in (".project-crumb", ".tile.dimmed", ".ao-app.ao-dim"):
            self.assertIn(rule, css)


# projectfilter.js with a stand-in page: data/projects.json, rexStore, rexFilters (its add() calls are kept), the address.
FILTER_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const [script, docJson, search, saved] = [process.argv[2], process.argv[3], process.argv[4], process.argv[5]];
class El {
  constructor(tag) { this.tagName = tag; this.children = []; this.listeners = {}; this.className = ""; this.textContent = ""; this.value = "";
    this.id = ""; this.title = ""; this.htmlFor = ""; }
  append(...nodes) { this.children.push(...nodes); }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
}
const store = saved === "-" ? {} : { project: saved };
const added = [];
let refreshed = 0;
const replaced = [];
const classes = new Set();
const ctx = {
  console, URLSearchParams, Map, Set, Promise,
  location: { search, pathname: "/map.html", hash: "#X" },
  history: { replaceState: (a, b, url) => replaced.push(url) },
  rexStore: { get: (k) => (k in store ? store[k] : null), set: (k, v) => { store[k] = v; } },
  rexData: { projects: async () => JSON.parse(fs.readFileSync(docJson, "utf8")) },
  document: { createElement: (t) => new El(t), createTextNode: (t) => { const n = new El("#text"); n.textContent = t; return n; },
    documentElement: { classList: { toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) } } },
  window: { rexFilters: { add: (element, options) => added.push({ element, options }), refresh: () => { refreshed += 1; } } },
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(script, "utf8"), ctx);
const p = ctx.window.rexProjects;
(async () => {
  let changes = 0;
  p.onChange(() => { changes += 1; });
  const before = { active: p.active(), has: p.has("B-1") };
  await p.ready;
  const out = { before, active: p.active(), current: p.current() && p.current().id, hasA: p.has("A-1"), hasB: p.has("B-1"),
    crumb: p.crumbText(), nodes: p.crumbNodes().map((n) => [n.className, n.textContent]), changes, stored: store.project,
    filtered: classes.has("project-filtered"), added: added.length };
  const select = added[0].element.children.find((n) => n.tagName === "select");
  out.options = select.children.map((o) => [o.value, o.textContent]);
  out.select = select.value;
  out.option_active = added[0].options.active();
  select.value = "PRJ-T-2";
  select.listeners.change.forEach((f) => f());
  out.after_pick = { current: p.current().id, hasA: p.has("A-1"), hasB: p.has("B-1"), stored: store.project, replaced: replaced.slice() };
  added[0].options.clear();
  out.after_clear = { active: p.active(), hasB: p.has("B-1"), stored: store.project, crumb: p.crumbText(), nodes: p.crumbNodes().length,
    filtered: classes.has("project-filtered") };
  out.refreshed = refreshed > 0;
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""
FILTER_DOC = {"build": "b", "projects": [{"id": "PRJ-T-1", "name": "Test one", "processes": ["A-1", "A-2"]},
                                          {"id": "PRJ-T-2", "name": "Test two", "processes": ["B-1"]}]}


def run_filter(search: str, saved: str = "-") -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        harness, doc = Path(tmp) / "harness.js", Path(tmp) / "projects.json"
        harness.write_text(FILTER_HARNESS, encoding="utf-8")
        doc.write_text(json.dumps(FILTER_DOC), encoding="utf-8")
        run = subprocess.run(["node", str(harness), str(WEB / "static" / "projectfilter.js"), str(doc), search, saved],
                             capture_output=True, text=True, timeout=60)
    if run.returncode:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ProjectFilterScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.linked = run_filter("?project=PRJ-T-1")
        cls.saved = run_filter("", "PRJ-T-2")
        cls.bad_link = run_filter("?project=NOPE", "PRJ-T-2")
        cls.none = run_filter("")

    def test_a_link_chooses_the_project_and_saves_it(self):
        out = self.linked
        self.assertEqual(out["before"], {"active": False, "has": True})      # nothing is hidden before the projects load
        self.assertEqual((out["current"], out["hasA"], out["hasB"]), ("PRJ-T-1", True, False))
        self.assertEqual(out["crumb"], "Project: Test one")
        self.assertEqual(out["nodes"], [["project-crumb", "Project: Test one"], ["sep", "/"]])
        self.assertEqual((out["stored"], out["changes"], out["filtered"], out["select"]), ("PRJ-T-1", 1, True, "PRJ-T-1"))

    def test_the_menu_gets_one_select_through_rex_filters(self):
        out = self.linked
        self.assertEqual(out["added"], 1)
        self.assertEqual(out["options"], [["", "All projects"], ["PRJ-T-1", "PRJ-T-1 Test one"], ["PRJ-T-2", "PRJ-T-2 Test two"]])
        self.assertTrue(out["option_active"])
        self.assertTrue(out["refreshed"])

    def test_picking_another_project_updates_the_address_and_the_store(self):
        self.assertEqual(self.linked["after_pick"], {"current": "PRJ-T-2", "hasA": False, "hasB": True, "stored": "PRJ-T-2",
                                                     "replaced": ["/map.html?project=PRJ-T-2#X"]})
        self.assertEqual(self.saved["after_pick"]["replaced"], [])          # no ?project= in the address: it is left alone

    def test_clear_all_removes_the_filter(self):
        self.assertEqual(self.linked["after_clear"], {"active": False, "hasB": True, "stored": "", "crumb": "", "nodes": 0,
                                                      "filtered": False})

    def test_a_saved_choice_is_used_and_a_bad_link_falls_back_to_it(self):
        self.assertEqual((self.saved["current"], self.saved["changes"]), ("PRJ-T-2", 1))
        self.assertEqual((self.bad_link["current"], self.bad_link["stored"]), ("PRJ-T-2", "PRJ-T-2"))

    def test_no_project_hides_nothing(self):
        out = self.none
        self.assertEqual((out["active"], out["hasA"], out["hasB"], out["changes"], out["crumb"]), (False, True, True, 0, ""))
        self.assertFalse(out["option_active"])


# A chosen project for the map.js and mdm.js stand-ins: it holds X1 only (the Map test tree) and two MDM tables.
PROJECT = {"id": "PRJ-T-1", "name": "Test project", "processes": ["X1"], "applications": ["APP1"], "modules": ["M1"],
           "mdm_tables": ["gl_account", "employee_360"]}
PROJECT_JS = ('{ active: () => true, current: () => PROJECT, has: (id) => PROJECT.processes.includes(id), onChange() {}, '
              'crumbNodes: () => { const a = new El("span"); a.className = "project-crumb"; a._text = "Project: " + PROJECT.name; '
              'const s = new El("span"); s.className = "sep"; s._text = "/"; return [a, s]; } }')


def swap(text: str, old: str, new: str) -> str:
    """Replace one known line of a harness; fail loudly if the harness changed."""
    if text.count(old) != 1:
        raise AssertionError(f"harness line not found once: {old!r}")
    return text.replace(old, new)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class MapProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_map_page
        h = swap(test_map_page.HARNESS, "const store = {};", "const store = {};\nconst PROJECT = " + json.dumps(PROJECT) + ";")
        h = swap(h, "rexRoleFilter: { init() {}, has: () => true, active: () => false },",
                 "rexRoleFilter: { init() {}, has: (id) => PROJECT.processes.includes(id), active: () => true },")
        h = swap(h, "innerWidth: 1400 },", "innerWidth: 1400, rexProjects: " + PROJECT_JS + " },")
        h = swap(h, '    overview: all.some((n) => n.className === "app-overview"),',
                 '    overview: all.some((n) => n.className === "app-overview"),\n'
                 '    dimmed: all.filter((n) => / dimmed$/.test(n.className)).map((n) => n.children[1]._text),')
        with tempfile.TemporaryDirectory() as tmp:
            harness, tree = Path(tmp) / "harness.js", Path(tmp) / "tree.json"
            harness.write_text(h, encoding="utf-8")
            tree.write_text(json.dumps(test_map_page.TREE), encoding="utf-8")
            run = subprocess.run(["node", str(harness), str(WEB / "static" / "map.js"), str(tree), json.dumps(["", "#APP1", "#APP1/P1"])],
                                 capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.root, cls.app, cls.pillar = json.loads(run.stdout)

    def test_the_breadcrumb_starts_with_the_project(self):
        self.assertEqual(self.root["crumbs"], [["Project: Test project", None], ["Map", None]])
        self.assertEqual(self.app["crumbs"], [["Project: Test project", None], ["Map", "#"], ["App One", None]])

    def test_applications_with_nothing_in_scope_are_dimmed_and_the_drill_down_lists_only_the_scope(self):
        self.assertEqual(self.root["tiles"], ["#APP1", "", ""])
        self.assertEqual(self.root["dimmed"], ["Flat App", "Planned App"])
        self.assertEqual(self.app["tiles"], ["#APP1/P1"])                   # Pillar Two holds no process of the project
        self.assertEqual(self.pillar["tiles"], ["#APP1/P1/M1"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class MdmProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mdm_model
        import test_mdm_page
        h = swap(test_mdm_page.MDM_HARNESS, "innerWidth: 1400 },", "innerWidth: 1400, rexProjects: " + PROJECT_JS + " },")
        h = swap(h, "const ctx = context(", "const PROJECT = " + json.dumps(PROJECT) + ";\nconst ctx = context(")
        cls.root, cls.control, cls.gl = test_mdm_page.run_node(h, WEB / "static" / "mdm.js", mdm_model.mdm_payload(Visibility.load("full")),
                                                              json.dumps(["", "#control", "#gl_account"]))

    def test_only_the_tables_the_project_feeds_are_listed(self):
        self.assertEqual(self.root["cards"], ["#gl_account", "#employee_360"])
        self.assertEqual(self.root["nav_groups"], ["Domain tables", "Composite records (360)"])
        self.assertEqual(self.control["cards"], [])

    def test_the_breadcrumb_starts_with_the_project(self):
        self.assertEqual(self.root["crumbs"], [["Project: Test project", None], ["MDM", None]])
        self.assertEqual(self.gl["crumbs"][0], ["Project: Test project", None])
        self.assertEqual(self.gl["crumbs"][-1], ["GL account", None])


```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_projects_page.py -q`
Expected:
- The 4 `FilterWiringTests` fail.
- The 6 `ProjectFilterScriptTests` error in `setUpClass` with node `ENOENT` for `projectfilter.js`.
- The 2 `MapProjectTests` fail on the breadcrumb and the tiles.
- The 2 `MdmProjectTests` fail on the cards and the breadcrumb.
- The 2 `ExportTests` pass.

- [ ] **Step 3: Create `local/viewer/web/static/projectfilter.js`:**

```js
// The Project filter in the menu (filters.js): one of the sample projects in data/projects.json (projects.py, from the
// fictional PPM extract local/viewer/projects.yaml). A project's scope is a list of the Hub's frozen process IDs, so every
// page that honours the role filter honours the project too: rolefilter.js asks rexProjects.has(processId), and the filter
// combines with Role and In scope only as an AND. The choice is saved with the reader's other filters (rexStore), set by
// ?project=<id> in the address, and cleared by Clear all. Pages that do not use the role filter (MDM, Projects) listen
// with onChange.
//   rexProjects.ready              a promise, settled once data/projects.json has loaded or failed
//   rexProjects.list()             the projects ([] until loaded)
//   rexProjects.current()          the chosen project, or null
//   rexProjects.active()           true when a project is chosen
//   rexProjects.has(processId)     true when no project is chosen, or the process is in the project's scope
//   rexProjects.set(id)            choose a project ("" for none)
//   rexProjects.crumbText()        "Project: <name>", or "" when no project is chosen
//   rexProjects.crumbNodes()       [the breadcrumb item, a separator] for a breadcrumb built from nodes, or []
//   rexProjects.onChange(fn)       call fn() after the choice changes, and once after loading when a project is chosen
window.rexProjects = (() => {
  const KEY = "project";
  let projects = [];
  let byId = new Map();
  let ids = null;          // the chosen project's process IDs
  let select = null;
  const listeners = [];

  const fromAddress = () => {
    try { return new URLSearchParams(location.search).get("project") || ""; } catch (error) { return ""; }
  };
  const addressed = fromAddress();
  const saved = rexStore.get(KEY) || "";
  let chosen = addressed || saved;

  const current = () => (chosen && byId.has(chosen) ? byId.get(chosen) : null);

  function apply() {
    const project = current();
    ids = project ? new Set(project.processes || []) : null;
    if (select) select.value = project ? project.id : "";
    document.documentElement.classList.toggle("project-filtered", Boolean(project));
  }

  function changed() {
    if (window.rexFilters) window.rexFilters.refresh();
    if (typeof rexRoleFilter !== "undefined" && rexRoleFilter.notify) rexRoleFilter.notify();
    listeners.forEach((fn) => fn());
  }

  function set(id) {
    chosen = id && byId.has(id) ? id : "";
    rexStore.set(KEY, chosen);
    // The address keeps ?project= only while it names the choice, so a reload shows what the reader chose last.
    try {
      const params = new URLSearchParams(location.search);
      if (params.has("project") && params.get("project") !== chosen) {
        if (chosen) params.set("project", chosen);
        else params.delete("project");
        const search = params.toString();
        history.replaceState(null, "", location.pathname + (search ? "?" + search : "") + location.hash);
      }
    } catch (error) { /* the address is optional */ }
    apply();
    changed();
  }

  function crumbText() {
    const project = current();
    return project ? "Project: " + project.name : "";
  }

  function crumbNodes() {
    const text = crumbText();
    if (!text) return [];
    const item = document.createElement("span");
    item.className = "project-crumb";
    item.textContent = text;
    const sep = document.createElement("span");
    sep.className = "sep";
    sep.textContent = "/";
    return [item, sep];
  }

  // The control in the menu: a labelled drop-down with "All projects" and each sample project.
  function control() {
    const label = document.createElement("label");
    label.className = "project-filter";
    label.htmlFor = "project-filter";
    label.append(document.createTextNode("Project (sample) "));
    select = document.createElement("select");
    select.id = "project-filter";
    select.title = "Show only the scope of one sample project";
    const all = document.createElement("option");
    all.value = "";
    all.textContent = "All projects";
    select.append(all);
    for (const project of projects) {
      const option = document.createElement("option");
      option.value = project.id;
      option.textContent = `${project.id} ${project.name}`;
      select.append(option);
    }
    select.addEventListener("change", () => set(select.value));
    label.append(select);
    window.rexFilters.add(label, { active: () => Boolean(current()), clear: () => { if (current()) set(""); } });
  }

  const ready = rexData.projects().then((doc) => {
    projects = (doc && doc.projects) || [];
    byId = new Map(projects.map((project) => [project.id, project]));
    // A linked or saved project the site does not have is dropped (a bad link falls back to the saved choice).
    if (chosen && !byId.has(chosen)) chosen = byId.has(saved) ? saved : "";
    if (chosen !== saved) rexStore.set(KEY, chosen);
    if (window.rexFilters) control();
    apply();
    if (current()) changed();
  }).catch(() => { chosen = ""; apply(); });

  return {
    ready,
    list: () => projects.slice(),
    current,
    active: () => Boolean(current()),
    has: (id) => !ids || ids.has(id),
    set,
    crumbText,
    crumbNodes,
    onChange: (fn) => { listeners.push(fn); },
  };
})();
```

- [ ] **Step 4: Let the Role filter ask the project.** In `local/viewer/web/static/rolefilter.js`, replace:

```js
    has: (id) => (!ids || ids.has(id)) && (!window.rexFacets || window.rexFacets.has(id)),
    active: () => Boolean(ids) || Boolean(window.rexFacets && window.rexFacets.active()),
```

with:

```js
    // The Project filter (projectfilter.js) narrows the same lists, as an AND with the role and the facets.
    has: (id) => (!ids || ids.has(id)) && (!window.rexFacets || window.rexFacets.has(id))
      && (!window.rexProjects || window.rexProjects.has(id)),
    active: () => Boolean(ids) || Boolean(window.rexFacets && window.rexFacets.active())
      || Boolean(window.rexProjects && window.rexProjects.active()),
```

- [ ] **Step 5: Read the file in `data.js`.** In `local/viewer/web/static/data.js`, after `    mdm: () => getJson("data/mdm.json"),`, add:

```js
    // The sample projects (projects.yaml): the Project filter (projectfilter.js) and the Projects page.
    projects: () => getJson("data/projects.json"),
```

- [ ] **Step 6: Load the script on the ten pages.** It goes directly after `filters.js` on each page. Write this script to `$SCRATCH/add_projectfilter.py` and run it from the repository root. It keeps each file's own line ending.

```python
"""Add <script src="static/projectfilter.js"></script> directly after the filters.js tag of the pages that filter processes."""
from pathlib import Path

PAGES = ["bp", "capabilities", "index", "map", "mdm", "process", "processes", "roles", "tiles", "training"]
TAG = b'<script src="static/filters.js"></script>'
for name in PAGES:
    path = Path("local/viewer/web") / f"{name}.html"
    data = path.read_bytes()
    assert data.count(TAG) == 1 and b"projectfilter.js" not in data, name
    at = data.index(TAG)
    start = data.rindex(b"\n", 0, at) + 1
    indent = data[start:at]
    end = at + len(TAG)
    newline = b"\r\n" if data[end:end + 2] == b"\r\n" else b"\n"
    path.write_bytes(data[:end] + newline + indent + b'<script src="static/projectfilter.js"></script>' + data[end:])
    print("added:", path.as_posix())
```

Expected: ten `added:` lines.

- [ ] **Step 7: Start the breadcrumbs with the project.**
  - **`local/viewer/web/static/app.js`:** make two edits.
    1. Replace:

```js
  } else crumb.textContent = "Business processes";
```

    with:

```js
  } else crumb.append(document.createTextNode("Business processes"));
  // A project chosen in the menu (projectfilter.js) starts the breadcrumb.
  if (window.rexProjects && window.rexProjects.crumbText()) crumb.prepend(document.createTextNode(window.rexProjects.crumbText() + " › "));
```

    2. Replace:

```js
  crumb.textContent = [proc.application, proc.pillar, `${proc.module_id} ${proc.module_name}`, proc.area_name].filter(Boolean).join(" / ");
```

    with:

```js
  crumb.textContent = [window.rexProjects && window.rexProjects.crumbText(), proc.application, proc.pillar,
    `${proc.module_id} ${proc.module_name}`, proc.area_name].filter(Boolean).join(" / ");
```

  - **`local/viewer/web/static/capabilities.js`:** replace:

```js
  mainEl.append(el("div", "cap-crumb", ["Business capabilities", cap && cap.name, mod && modLabel(mod)].filter(Boolean).join(" › ")));
```

  with:

```js
  mainEl.append(el("div", "cap-crumb", [window.rexProjects && window.rexProjects.crumbText(), "Business capabilities", cap && cap.name,
    mod && modLabel(mod)].filter(Boolean).join(" › ")));
```

  - **`local/viewer/web/static/tiles.js`:** make two edits.
    1. After `const crumbsEl = document.getElementById("crumbs");`, add:

```js
// A project chosen in the menu (projectfilter.js) starts every breadcrumb: [its item, a separator], or nothing.
const projectCrumb = () => (window.rexProjects ? window.rexProjects.crumbNodes() : []);
```

    2. Replace all three lines `  crumbsEl.replaceChildren();` with `  crumbsEl.replaceChildren(...projectCrumb());`. Use the Edit tool with `replace_all: true`.

- [ ] **Step 8: Dim and narrow by project on the Map and the MDM page.**
  - **`local/viewer/web/static/map.js`:** make five edits.
    1. Replace:

```js
function mapFiltering() {
  return scopeOnlyEl.checked || l4OnlyEl.checked || rexRoleFilter.active();
}
```

    with:

```js
function mapFiltering() {
  return scopeOnlyEl.checked || l4OnlyEl.checked || rexRoleFilter.active();
}

// A project chosen in the menu (projectfilter.js). With one, an application with nothing in its scope is dimmed, not left out.
const mapProject = () => (window.rexProjects && window.rexProjects.active() ? window.rexProjects.current() : null);

// The overview graphic: dim the boxes of applications with nothing in the project's scope (Purview is the PUR-GOV module).
function dimOverview() {
  if (!overviewEl || typeof overviewEl.querySelectorAll !== "function") return;
  const project = mapProject();
  for (const box of overviewEl.querySelectorAll("a.ao-app")) {
    const id = box.getAttribute("data-app");
    const inScope = !project || (project.applications || []).includes(id) || (id === "PURVIEW" && (project.modules || []).includes("PUR-GOV"));
    box.classList.toggle("ao-dim", !inScope);
  }
}
```

    2. Replace:

```js
  nav.setAttribute("aria-label", "Breadcrumb");
  const trail = [{ name: "Map", ids: [] }];
```

    with:

```js
  nav.setAttribute("aria-label", "Breadcrumb");
  if (window.rexProjects) nav.append(...window.rexProjects.crumbNodes());   // "Project: <name>" first, when one is chosen
  const trail = [{ name: "Map", ids: [] }];
```

    3. Replace `  }).then(() => { if (body.hidden) section.hidden = true; });` with `  }).then(() => { if (body.hidden) section.hidden = true; dimOverview(); });`.
    4. Replace:

```js
    const pillars = shownPillars(a);
    if (mapFiltering() && !pillars.length) continue;
```

    with:

```js
    const pillars = shownPillars(a);
    if (mapFiltering() && !pillars.length) {
      if (mapProject()) items.push(tile(a.name, isFlat(a) ? "" : a.id, "Nothing in this project's scope", "", "dimmed"));
      continue;
    }
```

    5. Replace `    if (!overviewEl) overviewEl = overview();` with these two lines:

```js
    if (!overviewEl) overviewEl = overview();
    dimOverview();
```

  - **`local/viewer/web/static/mdm.js`:** make six edits.
    1. Replace:

```js
const tablesIn = (group) => doc.tables.filter((t) => t.group === group.id);
```

    with:

```js
// A project chosen in the menu (projectfilter.js) narrows the list to the tables its applications feed (projects.py mdm_tables).
const mdmProject = () => (window.rexProjects && window.rexProjects.active() ? window.rexProjects.current() : null);
const shownTables = () => { const p = mdmProject(); return p ? doc.tables.filter((t) => (p.mdm_tables || []).includes(t.id)) : doc.tables; };
const tablesIn = (group) => shownTables().filter((t) => t.group === group.id);
```

    2. Replace:

```js
  totalEl.textContent = plural(doc.tables.length, "table");
  navEl.append(navButton("All MDM tables", doc.tables.length, !at.group && !at.missing, () => go("")));
  for (const group of doc.groups) {
    const here = at.group === group && !at.table;
```

    with:

```js
  totalEl.textContent = plural(shownTables().length, "table");
  navEl.append(navButton("All MDM tables", shownTables().length, !at.group && !at.missing, () => go("")));
  for (const group of doc.groups) {
    if (!tablesIn(group).length && at.group !== group) continue;   // a group with no table in the project's scope
    const here = at.group === group && !at.table;
```

    3. Replace:

```js
  nav.setAttribute("aria-label", "Breadcrumb");
  const trail = [{ name: "MDM", hash: "#" }];
```

    with:

```js
  nav.setAttribute("aria-label", "Breadcrumb");
  if (window.rexProjects) nav.append(...window.rexProjects.crumbNodes());   // "Project: <name>" first, when one is chosen
  const trail = [{ name: "MDM", hash: "#" }];
```

    4. Replace `plural(at.group ? tablesIn(at.group).length : doc.tables.length, "table")` with `plural(at.group ? tablesIn(at.group).length : shownTables().length, "table")`.
    5. Replace:

```js
    for (const group of doc.groups) {
      const box = el("section", "cap-section");
```

    with:

```js
    for (const group of doc.groups) {
      if (!tablesIn(group).length) continue;
      const box = el("section", "cap-section");
```

    6. Replace:

```js
window.addEventListener("popstate", () => { if (!location.hash) render(); });
start();
```

    with:

```js
window.addEventListener("popstate", () => { if (!location.hash) render(); });
if (window.rexProjects) window.rexProjects.onChange(() => render());   // the Project filter changed
start();
```

- [ ] **Step 9: Add the styles.** In `local/viewer/web/static/app.css`, after the ITSM plan's last line, `html[data-theme="dark"] .itsm-dialog .facts li { color: var(--ink); }`, append:

```css
/* Projects (projectfilter.js, map.js): the project item that starts a breadcrumb, and an application with nothing in the
   chosen project's scope, dimmed on the Map (its tile and its box in the overview graphic). */
.project-crumb { font-weight: 600; }
.tile.dimmed { opacity: .45; border-left-color: var(--line); }
.ao-app.ao-dim { opacity: .35; }
```

- [ ] **Step 10: Run the tests.**

Run: `cd local && python -m pytest tests/test_projects_page.py tests/test_map_page.py tests/test_mdm_page.py tests/test_capabilities.py tests/test_wp_views.py -q`
Expected: all pass. `test_projects_page.py` has 16 tests.

Run: `node --check local/viewer/web/static/projectfilter.js && node --check local/viewer/web/static/map.js && node --check local/viewer/web/static/mdm.js && node --check local/viewer/web/static/app.js && node --check local/viewer/web/static/tiles.js && node --check local/viewer/web/static/capabilities.js && node --check local/viewer/web/static/rolefilter.js && node --test local/tests/js`
Expected: no `node --check` output, and `node --test` reports `fail 0`.

- [ ] **Step 11: Commit.**

```bash
git add local/viewer/web/static/projectfilter.js local/viewer/web/static/rolefilter.js local/viewer/web/static/data.js local/viewer/web/static/app.js local/viewer/web/static/capabilities.js local/viewer/web/static/tiles.js local/viewer/web/static/map.js local/viewer/web/static/mdm.js local/viewer/web/static/app.css local/viewer/web/bp.html local/viewer/web/capabilities.html local/viewer/web/index.html local/viewer/web/map.html local/viewer/web/mdm.html local/viewer/web/process.html local/viewer/web/processes.html local/viewer/web/roles.html local/viewer/web/tiles.html local/viewer/web/training.html local/tests/test_projects_page.py
git commit -m "Project filter in the menu (projectfilter.js): saved, ?project=, Clear all; an AND with Role and In scope only; breadcrumbs start with the project; Map dims applications out of scope; MDM lists the project's tables" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: The Projects page and its WordPress view

**Files:**
- Create:
  - `local/viewer/web/projects.html`
  - `local/viewer/web/static/projects.js`
- Modify:
  - `local/viewer/export_static.py` (`NAV_PAGES`)
  - `local/viewer/wp_views.py`
  - `wordpress/rex-hub/includes/settings.php`
  - `wordpress/rex-hub/rex-hub.php`
  - `wordpress/rex-hub/readme.txt`
  - `local/wordpress/deploy_wp.py`
  - `local/tests/test_deploy_wp.py`
  - `local/tests/js/no_page_literals.test.mjs`
  - `local/tests/test_projects_page.py`

**Interfaces:**
- **Consumes:**
  - `rexData.projects()` (Task 5)
  - The payload fields of Task 3
  - `rexProjects.set`, `current` and `onChange` (Task 5)
  - `rexConfig.link`
  - The `cap-*` classes in `capabilities.css`
- **Produces:**
  - The menu item `("Projects", "projects.html")` after Map
  - The WordPress view `projects` with the page title "Projects"
  - Hashes: `#<project ID>` opens a project, `#<type>` opens a type, and no hash shows the overview

- [ ] **Step 1: Write the failing tests.**
  1. **In `local/tests/test_projects_page.py`:** insert this block directly before the last two lines:

```python
class PageTests(unittest.TestCase):
    def test_projects_is_in_the_menu_right_after_map(self):
        keys = [key for key, _ in export_static.NAV_PAGES]
        self.assertEqual(keys[:3], ["Home", "Map", "Projects"])
        self.assertEqual(dict(export_static.NAV_PAGES)["Projects"], "projects.html")
        self.assertIn('href="projects.html" data-nav="Projects" aria-current="page">Projects</a>', export_static.nav_html("Projects"))

    def test_page_has_the_two_panels_and_its_scripts(self):
        page = read(WEB / "projects.html")
        self.assertIn("{{NAV:Projects}}", page)
        self.assertIn("<title>Business Process Hub: Projects</title>", page)
        for part in ('class="cap-layout" id="cap-layout"', 'id="cap-side"', 'id="cap-split"', 'id="cap-main"', 'id="cap-nav"',
                     'class="cap-side-head"', "<span>Sample projects</span>", "static/capabilities.css", '<div class="tools"></div>'):
            self.assertIn(part, page)
        scripts = re.findall(r'src="static/([\w.-]+\.js)"', page)
        self.assertEqual(scripts, ["data.js", "filters.js", "projectfilter.js", "facets.js", "site.js", "projects.js"])

    def test_rendered_page_has_no_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_static.render_pages(Path(tmp), "b1", "1 Jan 2026")
            page = read(Path(tmp) / "projects.html")
        self.assertNotIn("{{", page)
        self.assertIn("static/projects.js?v=b1", page)
        self.assertIn("static/projectfilter.js?v=b1", page)


class WordPressTests(unittest.TestCase):
    def test_projects_is_a_view_with_a_page_title(self):
        import deploy_wp
        import wp_views
        self.assertEqual(wp_views.VIEWS["projects"], "projects.html")
        self.assertEqual(deploy_wp.PAGE_TITLES["projects"], "Projects")
        self.assertIn("'map', 'projects', 'processes'", read(REPO / "wordpress" / "rex-hub" / "includes" / "settings.php"))
        for name in ("rex-hub.php", "readme.txt"):
            self.assertIn("home, map, projects, processes", read(REPO / "wordpress" / "rex-hub" / name), name)

    def test_fragment_lists_its_scripts_and_styles(self):
        import wp_views
        _, scripts, styles = wp_views.fragment(read(WEB / "projects.html"))
        for script in ("projects.js", "projectfilter.js"):
            self.assertIn(script, scripts)
        self.assertIn("capabilities.css", styles)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ProjectsScriptTests(unittest.TestCase):
    """projects.js with the MDM page's stand-in DOM (test_mdm_page.DOM) and a small payload made by projects.py."""

    @classmethod
    def setUpClass(cls):
        import projects
        from test_mdm_page import DOM, run_node
        tree = [{"id": "APP1", "pillars": [{"id": "P1", "modules": [
                    {"id": "M1", "name": "Module One", "overview": [{"id": "M1-00"}], "areas": [{"processes": [{"id": "M1-AR-01"}, {"id": "M1-AR-02"}]}]},
                    {"id": "M2", "name": "Module Two", "areas": [{"processes": [{"id": "M2-AR-01"}]}]}]}]},
                {"id": "XAP", "pillars": [{"id": "PRJ", "modules": [{"id": "XAP-PPM", "name": "Projects", "areas": [{"processes": [{"id": "XAP-PPM-PRJ-01"}]}]}]}]}]
        steps = {"M1": {"M1-AR-01": ("S01", "S02", "E01"), "M1-AR-02": ("S01", "E01")}, "M2": {"M2-AR-01": ("S01",)}}
        base = {"type": "implementation", "status": "active", "sponsor_role": "R1", "start": "2027-01-01", "end": "2027-06-30"}
        sample = [{**base, "id": "PRJ-27-901", "name": "Alpha", "oracle_project": "ORA-1", "ado_project": "Alpha ADO", "note": "First.",
                   "scope": {"modules": ["M1"], "processes": ["M2-AR-01"], "exclude": ["M1-AR-02", "STP:M1-AR-01/S02"]}},
                  {**base, "id": "PRJ-27-902", "name": "Beta", "type": "integration", "status": "proposed", "oracle_project": "ORA-2",
                   "ado_project": "Beta ADO", "note": "Second.", "scope": {"modules": ["M2"]}}]
        doc = projects.projects_payload(sample, tree, None, "b1", None, roles={"R1": {"name": "Sponsor One"}},
                                        steps_of=lambda m: steps.get(m, {}))
        harness = DOM + r"""
const [script, docJson, steps] = [process.argv[2], process.argv[3], JSON.parse(process.argv[4])];
const doc = JSON.parse(fs.readFileSync(docJson, "utf8"));
const ctx = context({ rexData: { projects: async () => doc } });
vm.runInContext(fs.readFileSync(script, "utf8"), ctx);
function snap() {
  const all = ids["cap-main"].walk();
  const crumbs = all.find((n) => n.className === "crumbs");
  return {
    crumbs: crumbs.children.filter((c) => c.className !== "sep").map((c) => [c._text, c.tagName === "a" ? c.href : null]),
    title: all.find((n) => n.className === "cap-title")._text,
    sections: all.filter((n) => n.tagName === "h2").map((n) => n._text),
    cards: all.filter((n) => n.className === "cap-card").map((n) => n.href),
    cells: all.filter((n) => n.tagName === "td").map((n) => n._text),
    links: all.filter((n) => n.tagName === "a" && n.className !== "cap-card").map((n) => n.href),
    buttons: all.filter((n) => n.tagName === "button").map((n) => n._text),
    nav: ids["cap-nav"].walk().filter((n) => n.tagName === "button").map((n) => text(n.children[0])),
    total: ids["cap-total"]._text,
    title_doc: ctx.document.title,
  };
}
(async () => {
  await new Promise((r) => setTimeout(r, 0));
  const out = [];
  for (const step of steps) { location.hash = step; out.push(snap()); }
  console.log(JSON.stringify(out));
})();
"""
        cls.root, cls.alpha, cls.integration, cls.missing = run_node(harness, WEB / "static" / "projects.js", doc,
                                                                     json.dumps(["", "#PRJ-27-901", "#integration", "#NOPE"]))

    def test_the_overview_is_labelled_sample_projects_and_groups_them_by_type(self):
        self.assertEqual(self.root["title"], "Sample projects")
        self.assertEqual(self.root["crumbs"], [["Projects", None]])
        self.assertEqual(self.root["sections"], ["Implementation", "Integration"])
        self.assertEqual(self.root["cards"], ["#PRJ-27-901", "#PRJ-27-902"])
        self.assertEqual(self.root["nav"], ["All projects", "Implementation", "PRJ-27-901 Alpha", "Integration", "PRJ-27-902 Beta"])
        self.assertEqual(self.root["total"], "2 projects")
        self.assertIn("WP:map.html#XAP/PRJ/XAP-PPM", self.root["links"])

    def test_a_project_shows_its_facts_counts_area_paths_and_the_filter_button(self):
        page = self.alpha
        self.assertEqual(page["crumbs"], [["Projects", "#"], ["Implementation", "#implementation"], ["Alpha", None]])
        self.assertEqual(page["sections"], ["About this project", "Scope", "Azure DevOps area paths"])
        for pair in (["Sponsor", "Sponsor One"], ["Oracle project", "ORA-1"], ["Azure DevOps project", "Alpha ADO"],
                     ["Modules", "2"], ["Processes", "3"], ["Steps", "3"]):
            at = page["cells"].index(pair[0])
            self.assertEqual(page["cells"][at + 1], pair[1], pair)
        self.assertIn("Alpha ADO\\M1", page["cells"])
        self.assertIn("Alpha ADO\\M2", page["cells"])
        self.assertEqual(page["buttons"], ["Apply as filter"])
        self.assertIn("WP:processes.html?project=PRJ-27-901", page["links"])
        self.assertIn("WP:map.html#XAP/PRJ/XAP-PPM", page["links"])
        self.assertEqual(page["title_doc"], "Business Process Hub: Alpha")

    def test_a_type_lists_its_projects_and_an_unknown_hash_says_so(self):
        self.assertEqual(self.integration["cards"], ["#PRJ-27-902"])
        self.assertEqual(self.integration["crumbs"], [["Projects", "#"], ["Integration", None]])
        self.assertEqual(self.missing["title"], "Not found")


```

  2. **`local/tests/test_deploy_wp.py`:** replace

```python
                         {"home", "map", "processes", "process", "capabilities", "mdm", "roles", "training", "tiles", "help", "about"})
```

  with:

```python
                         {"home", "map", "projects", "processes", "process", "capabilities", "mdm", "roles", "training", "tiles", "help",
                          "about"})
```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_projects_page.py tests/test_deploy_wp.py -q`
Expected:
- 6 failures: the 3 `PageTests`, the 2 `WordPressTests` and `test_page_titles_cover_every_view`.
- The 3 `ProjectsScriptTests` error in `setUpClass`, because node reports `ENOENT` for `projects.js`.

- [ ] **Step 3: Create `local/viewer/web/projects.html`:**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Business Process Hub: Projects</title>
  <link rel="icon" type="image/png" href="static/favicon.png">
  <link rel="stylesheet" href="static/app.css">
  <script>window.REX_BUILD = "{{BUILD}}";</script>
<script>
try {
  var t = localStorage.getItem("theme");
  if (t !== "dark" && t !== "light") {
    var m = document.cookie.match(/(?:^|; )rex_prefs=([^;]*)/);
    if (m) t = (JSON.parse(decodeURIComponent(m[1])) || {}).theme;
  }
  if (t !== "light") document.documentElement.dataset.theme = "dark";  // dark unless the reader chose light
} catch (e) {}
</script>
<link rel="stylesheet" href="static/theme.css">
<link rel="stylesheet" href="static/capabilities.css">
</head>
<body>
  <a class="skip" href="#cap-main">Skip to content</a>
  <header>
    {{NAV:Projects}}
    <!-- No Role, In scope or Level 4 filters here; the menu gets the Project filter (projectfilter.js) and the theme switch. -->
    <div class="tools"></div>
  </header>
  <div class="cap-layout" id="cap-layout">
    <aside id="cap-side" aria-label="Sample projects">
      <div class="cap-side-head"><span>Sample projects</span><span id="cap-total" class="cap-badge"></span></div>
      <nav id="cap-nav"></nav>
    </aside>
    <div id="cap-split" role="separator" aria-orientation="vertical" aria-label="Resize the project list" aria-valuemin="200" tabindex="0"></div>
    <main id="cap-main" tabindex="-1"><p class="empty">Loading…</p></main>
  </div>
  {{FOOTER}}
  <script src="static/data.js"></script>
  <script src="static/filters.js"></script>
  <script src="static/projectfilter.js"></script>
  <script src="static/facets.js"></script>
  <script src="static/site.js"></script>
  <script src="static/projects.js"></script>
</body>
</html>
```

- [ ] **Step 4: Create `local/viewer/web/static/projects.js`:**

```js
// Projects page: the sample projects (data/projects.json, from the fictional PPM extract local/viewer/projects.yaml), laid
// out like the Capabilities page. Left: the projects under their type (Implementation, Upgrade, Integration). Right: the
// chosen project's identity, dates, Oracle and Azure DevOps projects, scope counts, ADO area paths (one per module), a link
// to the XAP-PPM flows and "Apply as filter", which makes it the Project filter of every page (projectfilter.js).
// The place is in the hash: #PRJ-27-001 opens a project, #implementation a type, no hash the overview.
const navEl = document.getElementById("cap-nav");
const mainEl = document.getElementById("cap-main");
const totalEl = document.getElementById("cap-total");

let doc = null;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

const plural = (n, word, many) => `${Number(n).toLocaleString("en-CA")} ${n === 1 ? word : many || word + "s"}`;
const ofType = (type) => doc.projects.filter((p) => p.type === type.id);
const typeOf = (id) => doc.types.find((t) => t.id === id);

// {type, project, missing} from the hash.
function place() {
  let id = "";
  try { id = decodeURIComponent(location.hash.slice(1)); } catch (error) { id = ""; }
  if (!id) return { type: null, project: null, missing: false };
  const project = doc.projects.find((p) => p.id === id);
  if (project) return { type: typeOf(project.type), project, missing: false };
  const type = typeOf(id);
  return type ? { type, project: null, missing: false } : { type: null, project: null, missing: true };
}

function go(id) {
  const next = id ? "#" + encodeURIComponent(id) : "";
  if (location.hash === next || (!id && !location.hash)) render();
  else if (id) location.hash = next;
  else { history.pushState(null, "", location.pathname + location.search); render(); }
}

// ---- left panel ---------------------------------------------------------------------------------------------------
function navButton(label, count, current, onClick) {
  const btn = el("button");
  btn.type = "button";
  btn.append(el("span", "", label), el("span", "count", String(count)));
  if (current) btn.setAttribute("aria-current", "true");
  btn.addEventListener("click", onClick);
  return btn;
}

function renderNav(at) {
  navEl.replaceChildren();
  totalEl.textContent = plural(doc.projects.length, "project");
  navEl.append(navButton("All projects", doc.projects.length, !at.type && !at.missing, () => go("")));
  for (const type of doc.types) {
    const mine = ofType(type);
    if (!mine.length) continue;
    const box = el("div", "cap-group");
    box.append(navButton(type.name, mine.length, at.type === type && !at.project, () => go(type.id)));
    const list = el("ul", "cap-mods");
    for (const project of mine) {
      const li = el("li");
      li.append(navButton(`${project.id} ${project.name}`, project.counts.processes, at.project === project, () => go(project.id)));
      list.append(li);
    }
    box.append(list);
    navEl.append(box);
  }
}

// ---- right panel --------------------------------------------------------------------------------------------------
function crumbs(at) {
  const nav = el("nav", "crumbs");
  nav.setAttribute("aria-label", "Breadcrumb");
  const trail = [{ name: "Projects", hash: "#" }];
  if (at.type) trail.push({ name: at.type.name, hash: "#" + at.type.id });
  if (at.project) trail.push({ name: at.project.name, hash: "#" + at.project.id });
  trail.forEach((step, i) => {
    if (i) nav.append(el("span", "sep", "/"));
    if (i === trail.length - 1 && !at.missing) {
      const here = el("span", "", step.name);
      here.setAttribute("aria-current", "page");
      nav.append(here);
    } else {
      const a = el("a", "", step.name);
      a.href = step.hash;
      nav.append(a);
    }
  });
  return nav;
}

function card(project) {
  const node = el("a", "cap-card");
  node.href = "#" + encodeURIComponent(project.id);
  const row = el("div");
  row.append(el("span", "cap-chip", project.id), el("span", "cap-chip", project.status));
  node.append(row, el("h3", "", project.name), el("p", "", project.note));
  node.append(el("div", "meta", `${plural(project.counts.modules, "module")} · ${plural(project.counts.processes, "process", "processes")} · ${project.start} to ${project.end}`));
  return node;
}

function cards(projects) {
  const grid = el("div", "cap-cards");
  projects.forEach((p) => grid.append(card(p)));
  return grid;
}

// A titled box with a table, in the style of the Capabilities page's process register.
function register(title, head, rows, badge) {
  const box = el("section", "cap-register");
  const header = el("header");
  header.append(el("h2", "", title));
  if (badge) header.append(el("span", "cap-badge", badge));
  const wrap = el("div", "cap-table-wrap");
  const table = el("table");
  const thead = el("thead");
  const tr = el("tr");
  head.forEach((label) => tr.append(el("th", "", label)));
  thead.append(tr);
  const body = el("tbody");
  rows.forEach((cells) => {
    const row = el("tr");
    cells.forEach((cell) => row.append(el("td", "", String(cell))));
    body.append(row);
  });
  table.append(thead, body);
  wrap.append(table);
  box.append(header, wrap);
  return box;
}

// "Apply as filter" makes the project the Project filter of every page; pressed again it clears the filter.
function filterButton(project) {
  const row = el("p", "copy-link project-apply");
  const button = el("button", "tool-btn");
  button.type = "button";
  const status = el("span", "", "");
  status.setAttribute("role", "status");
  const paint = () => {
    const on = Boolean(window.rexProjects && rexProjects.current() && rexProjects.current().id === project.id);
    button.textContent = on ? "Clear the filter" : "Apply as filter";
    status.textContent = on ? " Every page now shows only this project's scope." : "";
  };
  button.addEventListener("click", () => {
    if (!window.rexProjects) return;
    const on = rexProjects.current() && rexProjects.current().id === project.id;
    rexProjects.set(on ? "" : project.id);
    paint();
  });
  paint();
  const open = el("a", "", "Open its processes");
  open.href = rexConfig.link("processes.html?project=" + encodeURIComponent(project.id));
  row.append(button, document.createTextNode(" "), open, status);
  return row;
}

function flowsLink() {
  const p = el("p", "cap-about");
  if (doc.flows && doc.flows.path) {
    const a = el("a", "", "The Oracle, PPM and Azure DevOps flows (XAP-PPM)");
    a.href = rexConfig.link("map.html#" + doc.flows.path);
    p.append(a);
  } else {
    p.textContent = "The Oracle, PPM and Azure DevOps flows (XAP-PPM) reach this site with its next full build.";
  }
  return p;
}

function renderProject(project) {
  mainEl.append(el("p", "cap-about", project.note));
  mainEl.append(filterButton(project));
  mainEl.append(register("About this project", ["Item", "Value"], [
    ["ID", project.id], ["Name", project.name], ["Type", project.type_name], ["Status", project.status],
    ["Sponsor", project.sponsor], ["Start", project.start], ["End", project.end],
    ["Oracle project", project.oracle_project], ["Azure DevOps project", project.ado_project]]));
  mainEl.append(register("Scope", ["Measure", "Count"], [
    ["Modules", project.counts.modules], ["Processes", project.counts.processes], ["Steps", project.counts.steps]],
  project.exclude_steps.length ? plural(project.exclude_steps.length, "step") + " left out" : ""));
  mainEl.append(register("Azure DevOps area paths", ["Area path", "Module", "Processes"],
    project.area_paths.map((a) => [a.path, `${a.module_name} (${a.module})`, a.processes]), "One per module"));
  mainEl.append(flowsLink());
}

function render() {
  if (!doc) return;
  if (location.hash === "#cap-main") return;      // the skip link is not a project
  const at = place();
  renderNav(at);
  const name = at.missing ? "Not found" : at.project ? at.project.name : at.type ? at.type.name : "Sample projects";
  mainEl.replaceChildren(crumbs(at));
  const title = el("h1", "cap-title", name);
  if (at.project) title.append(el("span", "cap-badge", at.project.id), el("span", "cap-progress", at.type.name));
  else if (!at.missing) title.append(el("span", "cap-badge", plural(at.type ? ofType(at.type).length : doc.projects.length, "project")));
  mainEl.append(title);
  document.title = "Business Process Hub: " + (at.project ? at.project.name : at.type ? at.type.name : "Projects");
  if (at.missing) {
    mainEl.append(el("p", "empty", "That project is not in the sample. Choose a project in the list on the left."));
  } else if (at.project) {
    renderProject(at.project);
  } else if (at.type) {
    mainEl.append(cards(ofType(at.type)));
  } else {
    mainEl.append(el("p", "cap-about", "Sample projects from the portfolio tool (PPM, not yet chosen). " + doc.note
      + " Each project's scope is a list of the Hub's catalog IDs; apply one as a filter to see only its scope on every page."));
    mainEl.append(flowsLink());
    for (const type of doc.types) {
      if (!ofType(type).length) continue;
      const box = el("section", "cap-section");
      box.append(el("h2", "", type.name), cards(ofType(type)));
      mainEl.append(box);
    }
  }
}

// The project list can be made wider or narrower by dragging the bar beside it (or with the arrow keys); the width is remembered.
function initSplit() {
  const layout = document.getElementById("cap-layout");
  const bar = document.getElementById("cap-split");
  const side = document.getElementById("cap-side");
  const min = 200;
  const max = () => Math.max(min, window.innerWidth - 360);
  const apply = (px) => {
    const width = Math.min(max(), Math.max(min, Math.round(px)));
    layout.style.setProperty("--cap-w", width + "px");
    bar.setAttribute("aria-valuenow", String(width));
    bar.setAttribute("aria-valuemax", String(max()));
    return width;
  };
  const saved = Number(rexStore.get("projectsWidth"));
  if (saved) apply(saved);
  const fromPointer = (event) => apply(event.clientX - layout.getBoundingClientRect().left);
  bar.addEventListener("pointerdown", (event) => {
    bar.setPointerCapture(event.pointerId);
    bar.classList.add("dragging");
    document.body.classList.add("resizing");
  });
  bar.addEventListener("pointermove", (event) => { if (bar.hasPointerCapture(event.pointerId)) fromPointer(event); });
  const stop = (event) => {
    if (!bar.hasPointerCapture(event.pointerId)) return;
    bar.releasePointerCapture(event.pointerId);
    bar.classList.remove("dragging");
    document.body.classList.remove("resizing");
    rexStore.set("projectsWidth", String(fromPointer(event)));
  };
  bar.addEventListener("pointerup", stop);
  bar.addEventListener("pointercancel", stop);
  bar.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? 80 : 20;
    const now = side.getBoundingClientRect().width;
    if (event.key === "ArrowLeft") rexStore.set("projectsWidth", String(apply(now - step)));
    else if (event.key === "ArrowRight") rexStore.set("projectsWidth", String(apply(now + step)));
    else return;
    event.preventDefault();
  });
}

async function start() {
  initSplit();
  try {
    doc = await rexData.projects();
  } catch (error) {
    mainEl.replaceChildren(el("p", "error", "The sample projects could not be loaded."));
    return;
  }
  render();
}

window.addEventListener("hashchange", () => {
  render();
  mainEl.scrollTop = 0;
});
window.addEventListener("popstate", () => { if (!location.hash) render(); });
if (window.rexProjects) rexProjects.onChange(() => render());
start();
```

- [ ] **Step 5: Add the menu item and the WordPress view.**
  - **`local/viewer/export_static.py`:** replace the first line of `NAV_PAGES`:

```python
NAV_PAGES = [("Home", "index.html"), ("Map", "map.html"), ("Capabilities", "capabilities.html"), ("MDM", "mdm.html"), ("Processes", "processes.html"),
```

  with these two lines. The next line, `             ("Roles", "roles.html"), ...`, stays as it is.

```python
NAV_PAGES = [("Home", "index.html"), ("Map", "map.html"), ("Projects", "projects.html"), ("Capabilities", "capabilities.html"),
             ("MDM", "mdm.html"), ("Processes", "processes.html"),
```

  - **`local/viewer/wp_views.py`:** replace `         "mdm": "mdm.html",` with these two lines:

```python
         "mdm": "mdm.html",
         "projects": "projects.html",
```

  - **`wordpress/rex-hub/includes/settings.php`:** replace `const REX_HUB_VIEWS = array('home', 'map', 'processes', 'process', 'capabilities', 'mdm', 'roles', 'training', 'tiles', 'help', 'about');` with `const REX_HUB_VIEWS = array('home', 'map', 'projects', 'processes', 'process', 'capabilities', 'mdm', 'roles', 'training', 'tiles', 'help', 'about');`.
  - **`wordpress/rex-hub/rex-hub.php`:** replace `(views: home, map, processes, process, capabilities, mdm,` with `(views: home, map, projects, processes, process, capabilities, mdm,`.
  - **`wordpress/rex-hub/readme.txt`:** replace `   Views: home, map, processes, process, capabilities, mdm,` with `   Views: home, map, projects, processes, process, capabilities, mdm,`.
  - **`local/wordpress/deploy_wp.py`:** replace `               "capabilities": "Capabilities", "mdm": "Master Data Management",` with:

```python
               "projects": "Projects", "capabilities": "Capabilities", "mdm": "Master Data Management",
```

  - **`local/tests/js/no_page_literals.test.mjs`:** replace `const FILES = ["app", "bp", "capabilities", "home", "roles", "site", "tiles", "training"];` with `const FILES = ["app", "bp", "capabilities", "home", "roles", "site", "tiles", "training", "projects", "projectfilter"];`.

- [ ] **Step 6: Run the tests.**

Run: `cd local && python -m pytest tests/test_projects_page.py tests/test_deploy_wp.py tests/test_wp_views.py tests/test_map_page.py tests/test_mdm_page.py tests/test_viewer_static.py -q`
Expected: all pass. `test_projects_page.py` has 24 tests.

Run: `node --check local/viewer/web/static/projects.js && node --test local/tests/js`
Expected: no `node --check` output, and `fail 0`.

- [ ] **Step 7: Commit.**

```bash
git add local/viewer/web/projects.html local/viewer/web/static/projects.js local/viewer/export_static.py local/viewer/wp_views.py wordpress/rex-hub/includes/settings.php wordpress/rex-hub/rex-hub.php wordpress/rex-hub/readme.txt local/wordpress/deploy_wp.py local/tests/test_deploy_wp.py local/tests/js/no_page_literals.test.mjs local/tests/test_projects_page.py
git commit -m "Projects page (Sample projects): projects by type, facts, scope counts, ADO area paths, XAP-PPM flows link, Apply as filter; menu item after Map; WordPress view projects" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: The ITSM pop-up names the project and its Azure DevOps project

**Files:**
- Modify:
  - `local/viewer/web/static/itsm.js`
  - `local/viewer/itsm_requests.yaml`
  - `local/tests/test_itsm_page.py`

**Interfaces:**
- **Consumes:**
  - `window.rexProjects.active()` and `current()` (Task 5). The project's `id`, `name` and `ado_project` are read.
  - The ITSM plan's `locationOf`, `ticket` and `open` in `itsm.js`
- **Produces:**
  - In `itsm.js`: `projectOf() -> {id, name, ado_project} | null` and `adoStage(stage, project) -> string`
  - The location key `Project`, shown as "Project: <id> <name>"
  - The ticket field `project`
  - The change routing stage "An Azure Boards work item is linked to the ticket (application ADO, Azure DevOps)", which ends with ", in the Azure DevOps project <ado_project>" when a project is active

- [ ] **Step 1: Write the failing test.** In `local/tests/test_itsm_page.py`, insert this block directly before the last two lines (`if __name__ == "__main__":` and `    unittest.main()`):

```python
# The harness's window with a project chosen in the menu (projectfilter.js).
PROJECT_WINDOW = ('window: { REX_BUILD: "b-test", rexProjects: { active: () => true, '
                  'current: () => ({ id: "PRJ-T-1", name: "Test project", ado_project: "Test ADO", processes: [] }) } },')


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ProjectLineTests(unittest.TestCase):
    """With a project chosen in the menu, the location block names it and a change names its Azure DevOps project
    (Projects spec, 2026-11-08). Change routing always names the ADO application."""

    @staticmethod
    def run_popup(harness: str) -> dict:
        cfg = itsm_requests.itsm_payload(itsm_requests.load_requests())
        cfg["groups"].append({"id": "APP1_SUPPORT", "name": "App One support"})
        with tempfile.TemporaryDirectory() as tmp:
            paths = {}
            for name, doc in (("harness.js", None), ("itsm.json", cfg), ("index.json", INDEX), ("M1.json", PART)):
                paths[name] = Path(tmp) / name
                paths[name].write_text(harness if doc is None else json.dumps(doc), encoding="utf-8")
            run = subprocess.run(["node", str(paths["harness.js"]), str(ITSM_JS), str(paths["itsm.json"]), str(paths["index.json"]),
                                  str(paths["M1.json"]), json.dumps(PLAN[:2])], capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        return json.loads(run.stdout)

    @classmethod
    def setUpClass(cls):
        harness = HARNESS.replace('window: { REX_BUILD: "b-test" },', PROJECT_WINDOW, 1)
        assert harness != HARNESS
        cls.out = cls.run_popup(harness)
        cls.plain = cls.run_popup(HARNESS)

    def test_the_location_block_names_the_project(self):
        for run in ("incident", "change"):
            self.assertIn("Project: PRJ-T-1 Test project", self.out[run]["location"])
            self.assertFalse(any(text.startswith("Project:") for text in self.plain[run]["location"]))

    def test_change_routing_names_the_ado_application_and_the_projects_ado_project(self):
        self.assertIn("An Azure Boards work item is linked to the ticket (application ADO, Azure DevOps), in the Azure DevOps "
                      "project Test ADO (ITSM-SVM-CHG-01)", self.out["change"]["ticket"])
        self.assertIn("An Azure Boards work item is linked to the ticket (application ADO, Azure DevOps) (ITSM-SVM-CHG-01)",
                      self.plain["change"]["ticket"])
        self.assertFalse(any("Azure DevOps project" in text for text in self.out["incident"]["ticket"]))


```

- [ ] **Step 2: Run it.**

Run: `cd local && python -m pytest tests/test_itsm_page.py -q`
Expected: 2 failures in `ProjectLineTests`. The location has no `Project:` line, and the routing does not name ADO. The ITSM plan's 13 tests still pass.

- [ ] **Step 3: Name the ADO application in change routing.** In `local/viewer/itsm_requests.yaml`, replace:

```yaml
      - {stage: "An Azure Boards work item is linked to the ticket", process: ITSM-SVM-CHG-01}
```

with:

```yaml
      - {stage: "An Azure Boards work item is linked to the ticket (application ADO, Azure DevOps)", process: ITSM-SVM-CHG-01}
```

- [ ] **Step 4: Read the project in `itsm.js`.** In `local/viewer/web/static/itsm.js`, make four edits.
  1. Replace:

```js
  function locationOf(proc, step) {
    const href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));
    return { application: proc.application || "",
```

  with:

```js
  // The project chosen in the menu (projectfilter.js): {id, name, ado_project}, or null.
  function projectOf() {
    const p = window.rexProjects && window.rexProjects.active() ? window.rexProjects.current() : null;
    return p ? { id: p.id, name: p.name, ado_project: p.ado_project || "" } : null;
  }

  // A change's Azure Boards stage also names the active project's Azure DevOps project.
  function adoStage(stage, project) {
    return project && project.ado_project && /Azure Boards/.test(stage) ? `${stage}, in the Azure DevOps project ${project.ado_project}` : stage;
  }

  function locationOf(proc, step) {
    const href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));
    const project = projectOf();
    return { ...(project ? { Project: `${project.id} ${project.name}` } : {}), application: proc.application || "",
```

  The rest of that `return` line, starting ` capability: proc.pillar || "",`, stays as it is.

  2. Replace:

```js
      routing: routingOf(type, values).map((s) => s.stage + (s.process ? ` (${s.process})` : "")),
```

  with:

```js
      routing: routingOf(type, values).map((s) => adoStage(s.stage, ctx.project) + (s.process ? ` (${s.process})` : "")),
```

  3. After `      location: ctx.location || {},`, add:

```js
      project: ctx.project ? `${ctx.project.id} ${ctx.project.name}` : "",
```

  4. Replace:

```js
      name: step ? step.name : proc.name, location: locationOf(proc, step) };
```

  with:

```js
      name: step ? step.name : proc.name, location: locationOf(proc, step), project: projectOf() };
```

- [ ] **Step 5: Run the tests.**

Run: `cd local && python -m pytest tests/test_itsm_page.py tests/test_itsm_requests.py -q`
Expected: all pass. `test_itsm_page.py` has 15 tests.

Run: `node --check local/viewer/web/static/itsm.js`
Expected: no output, and exit code 0.

- [ ] **Step 6: Commit.**

```bash
git add local/viewer/web/static/itsm.js local/viewer/itsm_requests.yaml local/tests/test_itsm_page.py
git commit -m "Raise a request: the location names the active project; change routing names the ADO application and the project's Azure DevOps project" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Projects page details: roles affected, integrations touched, likely conversion objects, Azure Boards CSV

The owner added these four items on 2026-11-08, after the spec was approved. Plan notes 13 to 20 record the decisions they needed.

**Files:**
- Modify:
  - `local/viewer/projects.py`
  - `local/viewer/web/static/projects.js`
  - `local/viewer/web/static/data.js`
  - `local/viewer/export_static.py` (`write_projects`)
  - `local/viewer/export_checks.py` (`check_admin_only`)
  - `local/tests/test_projects.py`
  - `local/tests/test_projects_page.py`
  - `local/tests/test_viewer_static.py`

**Interfaces:**
- **Consumes:**
  - `cmdb.integration_ids(connections) -> list[str]` and `cmdb.safe_name(identifier) -> str` from the ITSM plan. They are imported, not copied.
  - `mdm_model.DOMAIN_GROUPS` from the MDM work
  - `projects.mdm_tables(apps, mdm_doc)` (Task 3), the same filter the MDM page uses in Task 5
  - `local/viewer/app_connections.yaml` (Task 2)
  - `Visibility` (`active`, `hidden_apps`, `hidden_modules`, `guard_hits`, `redact_value`)
- **Produces** (`local/viewer/projects.py`):
  - `catalog_detail(module_id) -> {L3 ID: {name, primary_role, steps: ((step ID, name, lane), ...)}}`. It is cached, and `catalog_steps` is now derived from it, so each catalog is read once.
  - `roles_affected(processes: set, exclude_steps: set, index: dict, detail_of, roles: dict, visibility=None) -> list`. Each item is `{key, name, processes, steps}`.
  - `integrations_touched(modules: list, index: dict, connections: dict, visibility=None) -> list`. Each item is `{id, from, to, via, what, catalog}`.
  - `conversion_objects(project_type: str, apps, mdm_doc) -> list`. Each item is `{id, name, group, location}`.
  - `work_items(project: dict, tree, detail_of=None, visibility=None) -> {project, ado_project, items: [[L3 ID, name, module, [[step ID, name], ...]], ...]}`
  - `projects_payload(..., connections: dict | None = None, detail_of=None)`. Each project gains `roles`, `integrations`, `conversion_objects` and `work_items` (the path `data/projects/<ID>.json`).
  - `tree_index` entries gain `names`.
  - Constants: `CONNECTIONS`, `SYSTEM_PREFIX` and `CONVERSION_GROUPS`.
- **Produces** (other files):
  - `export_static.write_projects` also writes `data/projects/<ID>.json` for each project.
  - `rexData.projectWork(id)` in `data.js`.
  - In `projects.js`: `impactBoxes(project)`, `workItemGroups(project, work)`, `splitParts(groups, limit)`, `toCsv(rows)`, `saveFile(name, text)` and `workItemsBox(project)`, plus the constants `CSV_HEAD` and `CSV_LIMIT = 1000`.

- [ ] **Step 1: Write the failing tests.**
  1. **In `local/tests/test_projects.py`:** insert this block directly before the last two lines (`if __name__ == "__main__":` and `    unittest.main()`):

```python
# Task 8 (Projects page details): roles affected, integrations touched, likely conversion objects and the work items.
DETAIL = {
    "M1": {"M1-AR-01": {"name": "Post a journal", "primary_role": "R1",
                        "steps": (("S01", "Start", "R1"), ("S02", "Send to Hidden Corp", "HIDE_USER"), ("E01", "End", "SYS_X"))},
           "M1-AR-02": {"name": "Check", "primary_role": "R2", "steps": (("S01", "Check", "R2"), ("E01", "End", "R2"))}},
    "M2": {"M2-AR-01": {"name": "Pay", "primary_role": "R2", "steps": (("S01", "Pay", "R1"),)}},
    "H1": {"H1-AR-01": {"name": "Hidden work", "primary_role": "HIDE_USER", "steps": (("S01", "Work", "HIDE_USER"),)}}}
ROLES_KINDS = {"R1": {"name": "Sponsor One", "kind": "role"}, "R2": {"name": "Clerk", "kind": "role"},
               "SYS_X": {"name": "A system", "kind": "system"}, "HIDE_USER": {"name": "Hidden Corp user", "kind": "role"}}
PILLARS_LANES = {"applications": [
    PILLARS["applications"][0],
    {**PILLARS["applications"][1], "redact": {"terms": ["Hidden Corp", "HIDE"], "as": "Other system", "lanes": ["HIDE_USER"]}}]}
CONNECTIONS = {"connections": [
    {"from": "APP1", "to": "FABRIC", "via": "AIS", "what": "Data", "catalog": "XAP-X"},
    {"from": "APP1", "to": "FABRIC", "via": "AIS", "what": "More data", "catalog": "XAP-X"},
    {"from": "HIDE", "to": "APP1", "via": "OIC", "what": "Hidden Corp fees", "catalog": "XAP-X"},
    {"from": "EAM", "to": "D365", "via": "AIS", "what": "Cases", "catalog": "M2"},
    {"from": "FABRIC", "to": "ALL", "via": "AIS", "what": "Master data", "catalog": "XAP-X"}]}
MDM_DOC = {"tables": [
    {"id": "gl", "name": "GL account", "group": "domain", "location": "lh.mdm.gl", "authoring_system": "Oracle"},
    {"id": "sup", "name": "Supplier", "group": "procurement", "location": "lh.mdm.sup", "authoring_system": "Octave EAM"},
    {"id": "gl_360", "name": "GL 360", "group": "composite", "location": "lh.mdm.gl_360", "attribute_groups": [{"owner": "Oracle HCM"}]},
    {"id": "log", "name": "Publication log", "group": "control", "location": "lh.mdm.log"}]}
detail_of = lambda module: DETAIL.get(module, {})


def detailed(items, site="full", mdm_doc=None) -> dict:
    return projects.projects_payload(items, TREE, Visibility.from_pillars(PILLARS_LANES, site), "b1", mdm_doc, roles=ROLES_KINDS,
                                     connections=CONNECTIONS, detail_of=detail_of)


class ProjectDetailTests(unittest.TestCase):
    SCOPE = {"modules": ["M1"], "processes": ["M2-AR-01"], "exclude": ["M1-AR-02", "STP:M1-AR-01/S02"]}

    def test_roles_affected_count_processes_and_steps_without_system_lanes(self):
        p = detailed([project(scope=self.SCOPE)])["projects"][0]
        self.assertEqual(p["roles"], [{"key": "R1", "name": "Sponsor One", "processes": 2, "steps": 2},
                                      {"key": "R2", "name": "Clerk", "processes": 1, "steps": 0}])
        self.assertEqual(p["counts"], {"modules": 2, "processes": 3, "steps": 3})     # step counts now come from the same detail

    def test_lite_drops_the_lanes_of_a_hidden_application(self):
        scope = {"modules": ["M1"], "processes": [], "exclude": []}
        full = [r["key"] for r in detailed([project(scope=scope)])["projects"][0]["roles"]]
        lite = [r["key"] for r in detailed([project(scope=scope)], "lite")["projects"][0]["roles"]]
        self.assertEqual((full, lite), (["R2", "HIDE_USER", "R1"], ["R2", "R1"]))   # one process each: by name

    def test_integrations_touched_use_the_cmdb_ids_and_lite_drops_the_hidden_lines(self):
        full = detailed([project(scope=self.SCOPE)])["projects"][0]["integrations"]
        self.assertEqual([i["id"] for i in full], ["INT:XAP-X/APP1-FABRIC-1", "INT:XAP-X/APP1-FABRIC-2", "INT:XAP-X/HIDE-APP1-1",
                                                   "INT:M2/EAM-D365-1"])
        self.assertEqual(full[0], {"id": "INT:XAP-X/APP1-FABRIC-1", "from": "APP1", "to": "FABRIC", "via": "AIS", "what": "Data",
                                   "catalog": "XAP-X"})
        lite = detailed([project(scope=self.SCOPE)], "lite")["projects"][0]["integrations"]
        self.assertEqual([i["id"] for i in lite], ["INT:XAP-X/APP1-FABRIC-1", "INT:XAP-X/APP1-FABRIC-2", "INT:M2/EAM-D365-1"])

    def test_conversion_objects_are_the_domain_procurement_and_360_tables_of_an_implementation(self):
        self.assertEqual(projects.conversion_objects("implementation", ["ORACLE", "XAP"], MDM_DOC), [
            {"id": "gl", "name": "GL account", "group": "domain", "location": "lh.mdm.gl"},
            {"id": "gl_360", "name": "GL 360", "group": "composite", "location": "lh.mdm.gl_360"}])
        self.assertEqual([t["id"] for t in projects.conversion_objects("implementation", ["EAM"], MDM_DOC)], ["sup"])
        self.assertEqual(projects.conversion_objects("upgrade", ["ORACLE"], MDM_DOC), [])
        self.assertEqual(detailed([project()], mdm_doc=MDM_DOC)["projects"][0]["conversion_objects"], [])   # APP1 feeds none

    def test_work_items_list_each_process_and_its_steps_without_the_excluded_ones(self):
        entry = detailed([project(scope=self.SCOPE)])["projects"][0]
        self.assertEqual(entry["work_items"], "data/projects/PRJ-27-901.json")
        doc = projects.work_items(entry, TREE, detail_of)
        self.assertEqual(doc, {"project": "PRJ-27-901", "ado_project": "Alpha ADO", "items": [
            ["M1-00", "M1-00", "M1", []],
            ["M1-AR-01", "Post a journal", "M1", [["S01", "Start"], ["E01", "End"]]],
            ["M2-AR-01", "Pay", "M2", [["S01", "Pay"]]]]})

    def test_lite_work_items_are_redacted(self):
        entry = detailed([project(scope={"modules": ["M1"]})], "lite")["projects"][0]
        doc = projects.work_items(entry, TREE, detail_of, Visibility.from_pillars(PILLARS_LANES, "lite"))
        steps = dict((pid, s) for pid, _name, _module, s in doc["items"])
        self.assertEqual(steps["M1-AR-01"][1], ["S02", "Send to Other system"])
        self.assertNotIn("Hidden Corp", json.dumps(doc))

    def test_the_repository_detail_reads_names_roles_and_lanes(self):
        detail = projects.catalog_detail("GLG")["GLG-JNL-01"]
        self.assertEqual(detail["steps"][0][0], "S01")
        self.assertTrue(detail["primary_role"])
        self.assertEqual(projects.catalog_steps("GLG")["GLG-JNL-01"], tuple(s[0] for s in detail["steps"]))
```

  2. **In `local/tests/test_projects_page.py`:** make three edits.
     1. In `ProjectsScriptTests.test_a_project_shows_its_facts_counts_area_paths_and_the_filter_button`, replace

```python
        self.assertEqual(page["sections"], ["About this project", "Scope", "Azure DevOps area paths"])
```

     with:

```python
        self.assertEqual(page["sections"], ["About this project", "Scope", "Azure DevOps area paths", "Roles affected (training audience)",
                                            "Integrations touched", "Likely conversion objects", "Azure Boards work items"])
```

     2. In the same test, replace `        self.assertEqual(page["buttons"], ["Apply as filter"])` with `        self.assertEqual(page["buttons"], ["Apply as filter", "Download work items (CSV)"])`.
     3. Insert this block directly before the last two lines:

```python
class WorkItemsExportTests(unittest.TestCase):
    def test_each_project_gets_a_work_items_file_that_passes_the_leak_guard(self):
        vis = Visibility.load("lite")
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            export_static.write_projects(site, LITE_TREE, "b1", vis)
            doc = json.loads(read(site / "data" / "projects.json"))
            files = sorted(p.name for p in (site / "data" / "projects").glob("*.json"))
            self.assertEqual(files, [f"PRJ-27-00{n}.json" for n in range(1, 6)])
            self.assertEqual(doc["projects"][0]["work_items"], "data/projects/PRJ-27-001.json")
            first = json.loads(read(site / "data" / "projects" / "PRJ-27-001.json"))
            self.assertEqual([item[0] for item in first["items"]], ["XAP-FIN-POS-01"])
            self.assertTrue(first["items"][0][3])                     # its steps, from the XAP-FIN catalog, redacted
            self.assertEqual(vis.check_site(site), [])

    def test_data_js_reads_one_projects_work_items(self):
        self.assertIn('projectWork: (id) => getJson("data/projects/" + fileName(id) + ".json")', read(WEB / "static" / "data.js"))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ProjectDetailScriptTests(unittest.TestCase):
    """Task 8: the roles, integrations and conversion boxes, and the Azure Boards CSV, on a small payload from projects.py."""

    @classmethod
    def setUpClass(cls):
        import projects
        from test_mdm_page import DOM, run_node
        tree = [{"id": "ORACLE", "pillars": [{"id": "ERP", "modules": [
            {"id": "GLG", "name": "General Ledger", "areas": [{"processes": [{"id": "GLG-JNL-01", "name": "Create and Post Journals"},
                                                                            {"id": "GLG-JNL-02", "name": "Reverse a \"held\" journal"}]}]}]}]}]
        detail = {"GLG": {"GLG-JNL-01": {"name": "Create and Post Journals", "primary_role": "GL_ACCT",
                                         "steps": (("S01", "Enter lines", "GL_ACCT"), ("S02", "Approve", "GL_MGR"), ("E01", "Posted", "SYS_GL"))},
                          "GLG-JNL-02": {"name": "Reverse", "primary_role": "GL_ACCT", "steps": (("S01", "Reverse it", "GL_ACCT"),)}}}
        roles = {"GL_ACCT": {"name": "General Accountant", "kind": "role"}, "GL_MGR": {"name": "General Accounting Manager", "kind": "role"},
                 "SYS_GL": {"name": "Oracle General Ledger", "kind": "system"}}
        connections = {"connections": [{"from": "EAM", "to": "ORACLE", "via": "OIC", "what": "Subledger journals", "catalog": "XAP-FIN"}]}
        mdm_doc = {"tables": [{"id": "gl_account", "name": "GL account", "group": "domain", "location": "lh_silver.mdm.gl_account",
                               "authoring_system": "Oracle"}]}
        sample = [{"id": "PRJ-27-901", "name": "Alpha", "type": "implementation", "status": "active", "sponsor_role": "GL_MGR",
                   "start": "2027-01-01", "end": "2027-06-30", "oracle_project": "ORA-1", "ado_project": "Alpha ADO", "note": "First.",
                   "scope": {"modules": ["GLG"], "processes": [], "exclude": ["STP:GLG-JNL-01/S02"]}}]
        cls.doc = projects.projects_payload(sample, tree, None, "b1", mdm_doc, roles=roles, connections=connections,
                                            detail_of=lambda m: detail.get(m, {}))
        work = projects.work_items(cls.doc["projects"][0], tree, lambda m: detail.get(m, {}))
        harness = DOM + r"""
const [script, docJson, workJson] = [process.argv[2], process.argv[3], process.argv[4]];
const doc = JSON.parse(fs.readFileSync(docJson, "utf8"));
const work = JSON.parse(fs.readFileSync(workJson, "utf8"));
const saved = [];
El.prototype.click = function () { saved.push([this.download, blobs[this.href]]); };
El.prototype.remove = function () {};
const blobs = {};
class Blob { constructor(parts, options) { this.text = parts.join(""); this.type = options.type; } }
const URL = { createObjectURL: (b) => { const id = "blob:" + Object.keys(blobs).length; blobs[id] = [b.type, b.text]; return id; }, revokeObjectURL() {} };
const ctx = context({ rexData: { projects: async () => doc, projectWork: async (id) => (id === "PRJ-27-901" ? work : null) },
  Blob, URL, setTimeout });
vm.runInContext(fs.readFileSync(script, "utf8"), ctx);
(async () => {
  await new Promise((r) => setTimeout(r, 0));
  location.hash = "#PRJ-27-901";
  const all = ids["cap-main"].walk();
  const out = {
    sections: all.filter((n) => n.tagName === "h2").map((n) => n._text),
    cells: all.filter((n) => n.tagName === "td").map((n) => n._text),
    badges: all.filter((n) => n.className === "cap-badge").map((n) => n._text),
    buttons: all.filter((n) => n.tagName === "button").map((n) => n._text),
  };
  const download = all.find((n) => n.tagName === "button" && n._text === "Download work items (CSV)");
  await Promise.all(download.listeners.click.map((f) => f()));
  out.saved = saved;
  const project = doc.projects[0];
  out.parts = ctx.splitParts(ctx.workItemGroups(project, work), 3).map((rows) => rows.map((r) => r[1]));
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""
        with tempfile.TemporaryDirectory() as tmp:
            paths = {"harness.js": harness, "projects.json": json.dumps(cls.doc), "work.json": json.dumps(work)}
            for name, text in paths.items():
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            run = subprocess.run(["node", str(Path(tmp) / "harness.js"), str(WEB / "static" / "projects.js"), str(Path(tmp) / "projects.json"),
                                  str(Path(tmp) / "work.json")], capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_the_project_shows_roles_integrations_and_conversion_objects(self):
        for title in ("Roles affected (training audience)", "Integrations touched", "Likely conversion objects", "Azure Boards work items"):
            self.assertIn(title, self.out["sections"])
        cells = self.out["cells"]
        self.assertEqual(cells[cells.index("General Accountant (GL_ACCT)"):][:3], ["General Accountant (GL_ACCT)", "2", "2"])
        self.assertNotIn("Oracle General Ledger (SYS_GL)", cells)            # system lanes are not a training audience
        self.assertNotIn("General Accounting Manager (GL_MGR)", cells)       # its only step is excluded
        self.assertEqual(cells[cells.index("INT:XAP-FIN/EAM-ORACLE-1"):][:5],
                         ["INT:XAP-FIN/EAM-ORACLE-1", "EAM", "ORACLE", "OIC", "Subledger journals"])
        self.assertIn("GL account (gl_account)", cells)
        self.assertIn("Sample import file", self.out["badges"])
        self.assertIn("Download work items (CSV)", self.out["buttons"])

    def test_the_csv_follows_the_azure_boards_hierarchy_import(self):
        self.assertEqual(len(self.out["saved"]), 1)
        name, (mime, text) = self.out["saved"][0]
        self.assertEqual((name, mime), ("PRJ-27-901-work-items.csv", "text/csv;charset=utf-8"))
        note = "Sample import file from the Business Process Hub, project PRJ-27-901. Hub CI "
        self.assertEqual(text.split("\r\n"), [
            "ID,Work Item Type,Title 1,Title 2,Area Path,Tags,Description",
            f',"Epic","GLG-JNL-01 Create and Post Journals",,"Alpha ADO\\GLG","PRC:GLG-JNL-01","{note}PRC:GLG-JNL-01."',
            f',"User Story",,"S01 Enter lines","Alpha ADO\\GLG","STP:GLG-JNL-01/S01","{note}STP:GLG-JNL-01/S01."',
            f',"User Story",,"E01 Posted","Alpha ADO\\GLG","STP:GLG-JNL-01/E01","{note}STP:GLG-JNL-01/E01."',
            f',"Epic","GLG-JNL-02 Reverse a ""held"" journal",,"Alpha ADO\\GLG","PRC:GLG-JNL-02","{note}PRC:GLG-JNL-02."',
            f',"User Story",,"S01 Reverse it","Alpha ADO\\GLG","STP:GLG-JNL-02/S01","{note}STP:GLG-JNL-02/S01."',
            ""])

    def test_files_split_at_the_limit_and_keep_each_epic_with_its_stories(self):
        self.assertEqual(self.out["parts"], [["Epic", "User Story", "User Story"], ["Epic", "User Story"]])
```

  3. **In `local/tests/test_viewer_static.py`, `CheckTests`:** directly after the line `        self.assertEqual(checks.check_admin_only(self.site, {"T-3"}), ["admin-only process T-3 appears in data/projects.json"])` (Task 4), add:

```python

    def test_admin_only_process_in_a_project_work_items_file_is_found(self):
        write(self.site / "data" / "projects" / "PRJ-27-001.json", '{"items":[["T-5","Name","M",[]]]}')
        self.assertEqual(checks.check_admin_only(self.site, {"T-5"}),
                         ["admin-only process T-5 appears in data/projects/PRJ-27-001.json"])
```

- [ ] **Step 2: Run them.**

Run: `cd local && python -m pytest tests/test_projects.py tests/test_projects_page.py tests/test_viewer_static.py -q`
Expected:
- In `test_projects.py`:
  - 6 of the 7 new `ProjectDetailTests` error with `TypeError: projects_payload() got an unexpected keyword argument 'connections'`, or with `AttributeError` for `conversion_objects`.
  - `test_the_repository_detail_reads_names_roles_and_lanes` errors with `AttributeError: module 'projects' has no attribute 'catalog_detail'`.
- In `test_projects_page.py`:
  - `ProjectDetailScriptTests` errors in `setUpClass` with the same `TypeError`.
  - The 2 `WorkItemsExportTests` fail, because there is no `data/projects` folder and no `projectWork`.
  - `test_a_project_shows_its_facts_counts_area_paths_and_the_filter_button` fails on the sections.
- In `test_viewer_static.py`: `test_admin_only_process_in_a_project_work_items_file_is_found` fails with an empty list.

- [ ] **Step 3: Extend `local/viewer/projects.py`.** Make these edits in order. Each "replace" text appears exactly once.

  1. **The imports: add `mdm_model` and the CMDB ID functions.** Replace:

```python
import yaml

HERE = Path(__file__).resolve().parent
```

  with:

```python
import yaml

import mdm_model
from cmdb import integration_ids, safe_name

HERE = Path(__file__).resolve().parent
```

  2. **The constants: add the connections file, the system lane prefix and the conversion table groups.** Replace:

```python
ROLES = COLLECTED / "roles" / "oracle_roles.yaml"
```

  with:

```python
ROLES = COLLECTED / "roles" / "oracle_roles.yaml"
CONNECTIONS = HERE / "app_connections.yaml"
SYSTEM_PREFIX = "SYS_"                                         # a system lane, never a training audience
CONVERSION_GROUPS = mdm_model.DOMAIN_GROUPS + ("composite",)   # domain, procurement and the 360 composites
```

  3. **`catalog_steps`: read the catalog once, in the new `catalog_detail`, and derive the step IDs from it.** Replace:

```python
@functools.lru_cache(maxsize=None)
def catalog_steps(module_id: str) -> dict:
    """{L3 ID: (step IDs)} for one registered module, read from its catalog ({} for a module with no catalog)."""
    path = registered_modules().get(module_id)
    if not path:
        return {}
    doc = load_yaml(path)
    return {p["id"]: tuple(s["id"] for s in p.get("steps") or []) for a in doc.get("areas") or [] for p in a.get("processes") or []}
```

  with:

```python
@functools.lru_cache(maxsize=None)
def catalog_detail(module_id: str) -> dict:
    """{L3 ID: {name, primary_role, steps: ((step ID, name, lane), ...)}} for one registered module, read from its catalog
    ({} for a module with no catalog)."""
    path = registered_modules().get(module_id)
    if not path:
        return {}
    doc = load_yaml(path)
    return {p["id"]: {"name": p.get("name") or p["id"], "primary_role": p.get("primary_role") or "",
                      "steps": tuple((s["id"], s.get("name") or "", s.get("lane") or "") for s in p.get("steps") or [])}
            for a in doc.get("areas") or [] for p in a.get("processes") or []}


@functools.lru_cache(maxsize=None)
def catalog_steps(module_id: str) -> dict:
    """{L3 ID: (step IDs)} for one registered module ({} for a module with no catalog)."""
    return {pid: tuple(s[0] for s in d["steps"]) for pid, d in catalog_detail(module_id).items()}
```

  4. **`tree_index`: keep the process names the tree gives, for the Epic titles.** Replace:

```python
    """{module ID: {app, pillar, name, processes}} in tree order; processes are the L3 IDs the site publishes for it.
```

  with:

```python
    """{module ID: {app, pillar, name, processes, names}} in tree order; processes are the L3 IDs the site publishes for it
    and names their names where the tree has one.
```

  5. **The same function's loop body.** Replace:

```python
                procs = [p["id"] for p in module.get("overview") or []]
                procs += [p["id"] for area in module.get("areas") or [] for p in area.get("processes") or []]
                index[module["id"]] = {"app": app["id"], "pillar": pillar["id"], "name": module.get("name") or module["id"],
                                       "processes": procs}
```

  with:

```python
                nodes = list(module.get("overview") or []) + [p for area in module.get("areas") or [] for p in area.get("processes") or []]
                index[module["id"]] = {"app": app["id"], "pillar": pillar["id"], "name": module.get("name") or module["id"],
                                       "processes": [p["id"] for p in nodes],
                                       "names": {p["id"]: p["name"] for p in nodes if p.get("name")}}
```

  6. **The four new functions, inserted directly before `def projects_payload(`.** Replace:

```python
def projects_payload(projects: list, tree, visibility=None, build: str = "", mdm_doc: dict | None = None,
```

  with:

```python
def _hidden(visibility, *texts) -> bool:
    """True when the site hides an application and one of the texts names it."""
    return bool(visibility is not None and visibility.active and any(visibility.guard_hits(str(t)) for t in texts if t))


def roles_affected(processes: set, exclude_steps: set, index: dict, detail_of, roles: dict, visibility=None) -> list:
    """[{key, name, processes, steps}], most processes first: the people who act in the scope, the training audience. A
    role counts a process when it is the process's primary role or the lane of one of its steps that is not excluded,
    and a step for each such step. System lanes (kind system, or a SYS_ key) are left out, and so are the lanes of an
    application the site hides."""
    procs, steps = {}, {}
    for module, info in index.items():
        detail = detail_of(module)
        for pid in info["processes"]:
            if pid not in processes or pid not in detail:
                continue
            acting = {detail[pid]["primary_role"]} - {""}
            for sid, _name, lane in detail[pid]["steps"]:
                if lane and f"{STEP}{pid}/{sid}" not in exclude_steps:
                    acting.add(lane)
                    steps[lane] = steps.get(lane, 0) + 1
            for key in acting:
                procs[key] = procs.get(key, 0) + 1
    out = []
    for key, n in procs.items():
        meta = roles.get(key) or {}
        name = meta.get("name") or key
        if key.startswith(SYSTEM_PREFIX) or meta.get("kind") == "system" or _hidden(visibility, key, name):
            continue
        out.append({"key": key, "name": name, "processes": n, "steps": steps.get(key, 0)})
    return sorted(out, key=lambda r: (-r["processes"], r["name"].casefold(), r["key"]))


def integrations_touched(modules: list, index: dict, connections: dict, visibility=None) -> list:
    """[{id, from, to, via, what, catalog}] in app_connections.yaml order: the lines whose catalog module is in scope, or
    whose end is an application that owns a module in scope (PURVIEW stands for the PUR-GOV module). The IDs are the
    CMDB integration IDs (cmdb.integration_ids, numbered before any site filtering, so they match data/cmdb). A line to or
    from a hidden application, or modelled in a hidden module, is left out."""
    owners = {index[m]["app"] for m in modules if m in index}
    if "PUR-GOV" in modules:
        owners.add("PURVIEW")
    hidden_apps = set(visibility.hidden_apps) if visibility is not None and visibility.active else set()
    hidden_modules = set(visibility.hidden_modules) if visibility is not None and visibility.active else set()
    conns = (connections or {}).get("connections") or []
    out = []
    for conn, ci_id in zip(conns, integration_ids(conns)):
        catalog = conn.get("catalog") or ""
        if not (catalog in modules or conn["from"] in owners or conn["to"] in owners):
            continue
        if catalog in hidden_modules or {conn["from"], conn["to"]} & hidden_apps:
            continue
        out.append({"id": ci_id, "from": conn["from"], "to": conn["to"], "via": conn["via"], "what": conn.get("what") or "",
                    "catalog": catalog})
    return out


def conversion_objects(project_type: str, apps, mdm_doc: dict | None) -> list:
    """[{id, name, group, location}]: for an implementation only, the MDM domain and procurement tables and the 360
    composites that the applications in scope feed. It is the MDM page's filter (mdm_tables) without the control
    tables. These are the likely conversion objects."""
    if project_type != "implementation":
        return []
    wanted = set(mdm_tables(apps, mdm_doc))
    return [{"id": t["id"], "name": t.get("name") or t["id"], "group": t.get("group") or "", "location": t.get("location") or ""}
            for t in (mdm_doc or {}).get("tables") or [] if t["id"] in wanted and t.get("group") in CONVERSION_GROUPS]


def work_items(project: dict, tree, detail_of=None, visibility=None) -> dict:
    """data/projects/<project ID>.json, which only the Projects page's "Download work items (CSV)" button reads:
    {project, ado_project, items: [[L3 ID, name, module, [[step ID, step name], ...]], ...]} in tree order, without the
    excluded steps. project is one entry of projects_payload. With the step names it is 0.2 to 0.7 MB per project, so it
    stays out of data/projects.json, which every page loads."""
    detail_of = detail_of or catalog_detail
    index = tree_index(tree)
    chosen, excluded = set(project["processes"]), set(project["exclude_steps"])
    items = []
    for module, info in index.items():
        detail = detail_of(module)
        for pid in info["processes"]:
            if pid in chosen:
                d = detail.get(pid) or {}
                steps = [[sid, name] for sid, name, _lane in d.get("steps") or () if f"{STEP}{pid}/{sid}" not in excluded]
                items.append([pid, info["names"].get(pid) or d.get("name") or pid, module, steps])
    doc = {"project": project["id"], "ado_project": project["ado_project"], "items": items}
    if visibility is not None and visibility.active:
        doc = visibility.redact_value(doc)
        hits = visibility.guard_hits(json.dumps(doc, ensure_ascii=False))
        if hits:
            raise ProjectError(f"the work items of {project['id']} still name a hidden application: {hits}")
    return doc


def projects_payload(projects: list, tree, visibility=None, build: str = "", mdm_doc: dict | None = None,
```

  7. **The `projects_payload` signature.** Replace:

```python
                     roles: dict | None = None, steps_of=None) -> dict:
```

  with:

```python
                     roles: dict | None = None, steps_of=None, connections: dict | None = None, detail_of=None) -> dict:
```

  8. **Its defaults.** Replace:

```python
    steps_of = steps_of or catalog_steps
```

  with:

```python
    detail_of = detail_of or catalog_detail
    steps_of = steps_of or (lambda m: {pid: tuple(s[0] for s in d["steps"]) for pid, d in detail_of(m).items()})
    connections = connections if connections is not None else load_yaml(CONNECTIONS)
```

  9. **The new keys of each project.** Replace:

```python
            "mdm_tables": mdm_tables(apps, mdm_doc),
```

  with:

```python
            "mdm_tables": mdm_tables(apps, mdm_doc),
            "roles": roles_affected(processes, exclude_steps, index, detail_of, roles, vis),
            "integrations": integrations_touched(modules, index, connections, vis),
            "conversion_objects": conversion_objects(p["type"], apps, mdm_doc),
            "work_items": f"data/projects/{safe_name(p['id'])}.json",
```


- [ ] **Step 4: Run the Python tests.**

Run: `cd local && python -m pytest tests/test_projects.py -q`
Expected: `23 passed`. That is the 16 of Task 3, which pass unchanged, plus the 7 new ones.

- [ ] **Step 5: Show the details and the CSV button in `local/viewer/web/static/projects.js`.**

  1. **The boxes after the area paths.** Replace:

```js
    project.area_paths.map((a) => [a.path, `${a.module_name} (${a.module})`, a.processes]), "One per module"));
  mainEl.append(flowsLink());
```

  with:

```js
    project.area_paths.map((a) => [a.path, `${a.module_name} (${a.module})`, a.processes]), "One per module"));
  impactBoxes(project);
  mainEl.append(workItemsBox(project));
  mainEl.append(flowsLink());
```

  2. **The new functions, inserted directly before `function renderProject(project) {`.** Replace:

```js
function renderProject(project) {
```

  with:

```js
// Who and what the project touches (projects.py): the roles to train, the integrations, and for an implementation the
// MDM tables that are likely conversion objects.
function impactBoxes(project) {
  const roles = project.roles || [];
  mainEl.append(register("Roles affected (training audience)", ["Role", "Processes", "Steps"],
    roles.length ? roles.map((r) => [`${r.name} (${r.key})`, r.processes, r.steps]) : [["No role is recorded for these processes", "", ""]],
    plural(roles.length, "role")));
  const lines = project.integrations || [];
  mainEl.append(register("Integrations touched", ["Integration", "From", "To", "Via", "What"],
    lines.length ? lines.map((i) => [i.id, i.from, i.to === "ALL" ? "Subscribers" : i.to, i.via, i.what]) : [["None", "", "", "", ""]],
    plural(lines.length, "integration")));
  if (project.type === "implementation") {
    const tables = project.conversion_objects || [];
    mainEl.append(register("Likely conversion objects", ["MDM table", "Group", "Fabric location"],
      tables.length ? tables.map((t) => [`${t.name} (${t.id})`, t.group, t.location]) : [["No MDM table is fed by the applications in scope", "", ""]],
      plural(tables.length, "table")));
  }
}

// ---- the Azure Boards import file ---------------------------------------------------------------------------------
// The Azure Boards CSV import (https://learn.microsoft.com/en-us/azure/devops/boards/queries/import-work-items-from-csv):
// a new work item leaves ID empty; a child sits under the row above it, its title one column to the right (Title 1 for an
// Epic, Title 2 for its User Stories); one file holds at most 1,000 work items. User Story is the Agile process's type.
const CSV_HEAD = ["ID", "Work Item Type", "Title 1", "Title 2", "Area Path", "Tags", "Description"];
const CSV_LIMIT = 1000;

// [[Epic row, User Story row, ...], ...]: one group per process in scope, one User Story per step that is not excluded.
function workItemGroups(project, work) {
  const note = (ci) => `Sample import file from the Business Process Hub, project ${project.id}. Hub CI ${ci}.`;
  return (work.items || []).map(([pid, name, module, steps]) => {
    const area = `${project.ado_project}\\${module}`;
    return [["", "Epic", `${pid} ${name}`, "", area, `PRC:${pid}`, note(`PRC:${pid}`)],
      ...steps.map(([sid, title]) => ["", "User Story", "", `${sid} ${title}`, area, `STP:${pid}/${sid}`, note(`STP:${pid}/${sid}`)])];
  });
}

// Files of at most `limit` work items; a process's Epic and its User Stories always stay in the same file.
function splitParts(groups, limit) {
  const parts = [];
  let part = [];
  for (const group of groups) {
    if (part.length && part.length + group.length > limit) { parts.push(part); part = []; }
    part = part.concat(group);
  }
  if (part.length) parts.push(part);
  return parts;
}

const csvCell = (value) => (value === "" ? "" : `"${String(value).replace(/"/g, '""')}"`);
function toCsv(rows) {
  return [CSV_HEAD.join(","), ...rows.map((row) => row.map(csvCell).join(","))].join("\r\n") + "\r\n";
}

function saveFile(name, text) {
  const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
  const a = el("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// "Download work items (CSV)": reads data/projects/<ID>.json when pressed and saves the file, or offers one button per
// part when the scope holds more than 1,000 work items. Nothing is sent anywhere.
function workItemsBox(project) {
  const box = el("section", "cap-register project-work");
  const header = el("header");
  header.append(el("h2", "", "Azure Boards work items"), el("span", "cap-badge", "Sample import file"));
  const intro = el("p", "notes", `One Epic per process and one User Story per step: ${plural(project.counts.processes, "Epic")} and `
    + `${plural(project.counts.steps, "User Story", "User Stories")} for the Azure Boards CSV import (Agile process). Area paths must exist `
    + "in the ADO project first. The file is built in your browser from this site's data; nothing is sent.");
  const button = el("button", "tool-btn", "Download work items (CSV)");
  button.type = "button";
  const parts = el("p", "project-work-parts");
  parts.setAttribute("role", "status");
  button.addEventListener("click", async () => {
    let work;
    try {
      work = await rexData.projectWork(project.id);
    } catch (error) {
      parts.textContent = "The work items could not be loaded.";
      return;
    }
    const files = splitParts(workItemGroups(project, work), CSV_LIMIT);
    if (!files.length) { parts.textContent = "No process is in scope."; return; }
    const name = (i) => (files.length === 1 ? `${project.id}-work-items.csv` : `${project.id}-work-items-part-${i + 1}-of-${files.length}.csv`);
    if (files.length === 1) { saveFile(name(0), toCsv(files[0])); parts.textContent = "Saved " + name(0) + "."; return; }
    parts.replaceChildren(el("span", "", `${files.length} files, because Azure Boards imports at most 1,000 work items at a time: `));
    files.forEach((rows, i) => {
      const part = el("button", "tool-btn", `Part ${i + 1} (${rows.length})`);
      part.type = "button";
      part.addEventListener("click", () => saveFile(name(i), toCsv(rows)));
      parts.append(part);
    });
  });
  const body = el("div", "cap-about");
  body.append(intro, button, parts);
  box.append(header, body);
  return box;
}

function renderProject(project) {
```


- [ ] **Step 6: Read one project's work items in `data.js`.** In `local/viewer/web/static/data.js`, after `    projects: () => getJson("data/projects.json"),` (Task 5), add:

```js
    // One project's work items (projects.py work_items), read only by the Projects page's "Download work items (CSV)".
    projectWork: (id) => getJson("data/projects/" + fileName(id) + ".json"),
```

- [ ] **Step 7: Write the work items files.** In `local/viewer/export_static.py`, `write_projects` (Task 4), replace:

```python
    try:
        doc = sample_projects.projects_payload(sample_projects.load_projects(), tree_apps, vis, build_id, mdm_payload(vis))
    except sample_projects.ProjectError as error:
        raise BuildError(str(error)) from error
    write_json(out / "data" / "projects.json", doc)
```

with:

```python
    try:
        doc = sample_projects.projects_payload(sample_projects.load_projects(), tree_apps, vis, build_id, mdm_payload(vis))
        work = {p["work_items"]: sample_projects.work_items(p, tree_apps, visibility=vis) for p in doc["projects"]}
    except sample_projects.ProjectError as error:
        raise BuildError(str(error)) from error
    write_json(out / "data" / "projects.json", doc)
    for rel, items in work.items():
        write_json(out / rel, items)   # data/projects/<ID>.json: one project's work items, read by the CSV button only
```

The work items files carry no build ID. A UI-only refresh therefore writes the same bytes as the full build, and `test_ui_only_refresh_updates_pages_and_leaves_the_data_alone` needs no change. The leak guard checks the files with the rest of the site.

- [ ] **Step 8: Let the admin-only check read them.** In `local/viewer/export_checks.py`, `check_admin_only`, insert these lines directly before the ITSM plan's line `        # The CMDB files (cmdb.py) name a process as PRC:<id> and a step as STP:<id>/<step>.`:

```python
        # Each project's work items (projects.py work_items) name its processes by their ID.
        for path in sorted((site / "data" / "projects").glob("*.json")):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pid in sorted(admin_ids):
                if f'"{pid}"' in text:
                    problems.append(f"admin-only process {pid} appears in data/projects/{path.name}")
```

- [ ] **Step 9: Run the tests.**

Run: `cd local && python -m pytest tests/test_projects.py tests/test_projects_page.py tests/test_viewer_static.py tests/test_mdm_page.py tests/test_cmdb.py -q`
Expected: all pass. `test_projects_page.py` has 29 tests.

Run: `node --check local/viewer/web/static/projects.js && node --test local/tests/js`
Expected: no `node --check` output, and `fail 0`. `no_page_literals` checks `projects.js` since Task 6.

- [ ] **Step 10: Measure the real output once.** This writes to the scratchpad only. Run from the repository root:

```bash
python -c "import json,sys,time,pathlib;sys.path.insert(0,'local/viewer');import export_static as e;from visibility import Visibility;out=pathlib.Path(sys.argv[1]);[print(site, (lambda t0: (e.write_projects(out/site, json.loads(pathlib.Path(src,'data/tree.json').read_text(encoding='utf-8'))['applications'], 'measure', Visibility.load(site)), round(time.time()-t0,1)))(time.time())[1], 's | projects.json', (out/site/'data/projects.json').stat().st_size, '| work items', sorted(p.stat().st_size for p in (out/site/'data/projects').glob('*.json')), '| leaks', Visibility.load(site).check_site(out/site)) for site, src in (('full','dist/web'),('lite','dist/web-lite'))]" "$SCRATCH/projects-measure-8"
```

Expected, give or take, because the published trees change with each full build:
- `full 26 s | projects.json 91080 | work items [242477, 321552, 382368, 533940, 730994] | leaks []`
- `lite 4 s | projects.json 90312 | ... | leaks []`

Write the numbers in the task report. If a lite leak is listed, or any file is over 5 MB, stop and report it.

- [ ] **Step 11: Commit.**

```bash
git add local/viewer/projects.py local/viewer/web/static/projects.js local/viewer/web/static/data.js local/viewer/export_static.py local/viewer/export_checks.py local/tests/test_projects.py local/tests/test_projects_page.py local/tests/test_viewer_static.py
git commit -m "Projects page: roles affected (training audience), integrations touched (CMDB IDs), likely conversion objects (MDM tables), and a sample Azure Boards CSV of Epics and User Stories; work items per project in data/projects/<ID>.json" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Release and verification (the controller runs this, not a subagent)

**Files:**
- Modify:
  - `docs/superpowers/specs/2026-11-08-projects-ppm-design.md` (the status line only)
- Not committed (git-ignored build output):
  - `dist/web`
  - `dist/web-lite`
  - `dist/rex-hub`
  - `dist/rex-hub.zip`

**Interfaces:**
- **Consumes:**
  - `publish_static.py --ui-only` and `export_static.py --profile lite --ui-only`
  - `visibility.py --site lite`
  - `wp_package.stage_plugin` and `wp_package.write_plugin_zip`
- **Produces:**
  - Refreshed sites and plugin
  - The release report

- [ ] **Step 1: Run the full test suite.**

Run: `cd local && python -m pytest tests -q`, then `node --test local/tests/js`
Expected: every test passes, and `fail 0`.

The run must include the test files this plan adds or changes:
- `test_ppm_catalog.py` (15), `test_projects.py` (23), `test_projects_page.py` (29) and `test_itsm_page.py` (15)
- `test_app_overview.py`, `test_itsm_catalog.py`, `test_itsm_requests.py`, `test_cmdb.py`, `test_viewer_static.py` and `test_deploy_wp.py`

Confirm the four counts with `cd local && python -m pytest tests/test_ppm_catalog.py tests/test_projects.py tests/test_projects_page.py tests/test_itsm_page.py -q`. Expected: `82 passed`. If a test fails, compare it with the baseline from Task 0, Step 3. Expect about 15 minutes.

- [ ] **Step 2: Refresh the full site, UI only.** Follow the publish-static-site skill:
  - This plan asks for a UI-only refresh. Never start a full build without asking the owner.
  - Check that no other export is running. A `dist/web.build-*` folder, or a `python` process running `export_static.py`, means one is.

Run, in the background: `python local/viewer/publish_static.py --ui-only`
Expected:
- A line starting `ui-only: updated`.
- Exit code 0.
- A new line in `dist/publish_log.md`.
- `dist/web/data/projects.json`, the five `dist/web/data/projects/PRJ-27-00n.json` files, `dist/web/projects.html` and `dist/web/static/projectfilter.js` exist.

- [ ] **Step 3: Refresh the lite (WordPress) site, UI only.**

Run: `python local/viewer/export_static.py --out dist/web-lite --profile lite --ui-only`
Expected: a line starting `ui-only: updated`, and exit code 0. The refresh runs the leak guard on everything it writes.

- [ ] **Step 4: Check for leaks.**

Run: `python local/viewer/visibility.py --site lite dist/web-lite`
Expected: `leak guard (lite): 0 leak(s) in dist/web-lite for POSSE`.

Then run this check of the two new files from the repository root:

```bash
python -c "import json,sys;sys.path.insert(0,'local/viewer');from visibility import Visibility;vis=Visibility.load('lite');[print(site, len(d['projects']), 'projects,', sum(p['counts']['processes'] for p in d['projects']), 'processes, flows path', repr(d['flows']['path']), '| hidden terms:', vis.guard_hits(json.dumps(d)) + vis.guard_hits(open(site+'/projects.html',encoding='utf-8').read())) for site in ('dist/web','dist/web-lite') for d in [json.load(open(site+'/data/projects.json',encoding='utf-8'))]]"
```

Expected:
- Two lines.
  - `dist/web 5 projects, 4013 processes, flows path '' | hidden terms: []`, or close to it. The counts match the planning table: 490 + 582 + 444 + 1,074 + 1,423.
  - The same for `dist/web-lite`.
- `flows path ''` until a full build puts XAP-PPM in the trees.
- `hidden terms: []` on both lines. If the lite line lists any term, stop and report it.

Then check the work items files (Task 8):

```bash
python -c "import sys,pathlib;sys.path.insert(0,'local/viewer');from visibility import Visibility;vis=Visibility.load('lite');[print(site, len(files), 'work items files, largest', max(f.stat().st_size for f in files), 'bytes | hidden terms:', sum((vis.guard_hits(f.read_text(encoding='utf-8')) for f in files), [])) for site in ('dist/web','dist/web-lite') for files in [sorted(pathlib.Path(site,'data/projects').glob('*.json'))]]"
```

Expected: two lines, each with `5 work items files, largest` about `731000 bytes | hidden terms: []`. If the lite line lists any term, stop and report it.

- [ ] **Step 5: Restage the WordPress plugin.** Do not deploy. Run from the repository root:

```bash
python -c "import json,shutil,sys;from pathlib import Path;sys.path.insert(0,'local/viewer');import wp_package;from visibility import Visibility;site,dest,staged=Path('dist/web-lite'),Path('dist/rex-hub'),Path('dist/rex-hub.staging');shutil.rmtree(staged,ignore_errors=True);build=json.loads((site/'build.json').read_text(encoding='utf-8'))['build'];m=wp_package.stage_plugin(site,staged,build);leaks=Visibility.load('lite').check_site(staged);print('\n'.join(leaks) or 'plugin leak guard: clean');sys.exit(1) if leaks else None;shutil.rmtree(dest,ignore_errors=True);shutil.move(str(staged),str(dest));wp_package.write_plugin_zip(dest,Path('dist/rex-hub.zip'));print('projects view:','projects' in m['views'],'| projects.js loaded:','projects.js' in m['views']['projects']['scripts'],'| filter on processes:','projectfilter.js' in m['views']['processes']['scripts'])"
```

Expected:
- `plugin leak guard: clean`
- `projects view: True | projects.js loaded: True | filter on processes: True`
- `dist/rex-hub.zip` rewritten

- [ ] **Step 6: Mark the spec as built, and commit.** In `docs/superpowers/specs/2026-11-08-projects-ppm-design.md`, replace `Status: design approved in conversation ("proceed"), awaiting spec review.` with `Status: approved; built 2026-11-08 (plan docs/superpowers/plans/2026-11-08-projects-ppm.md). UI-only refresh done; XAP-PPM, PPM and ADO reach the sites' trees with the next full build.`

```bash
git add docs/superpowers/specs/2026-11-08-projects-ppm-design.md
git commit -m "Projects built: PPM scope filter, XAP-PPM catalog, Projects page; UI-only refresh of both sites, plugin restaged" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 7: Stop before deploying.** Do not run `deploy_wp.py`, and do not push. Report the following:
  - The result line of each step, and the counts from Step 4.
  - That a full build (about 50 minutes) is needed before several things appear on the sites. That build is the owner's call. Until it runs, the Projects page says so. The things that wait for it:
    - XAP-PPM in the trees, with the flows link on the Projects page
    - the PPM, Azure DevOps and ITSM boxes in the Change and delivery tier of the Map
    - `APP:PPM`, `APP:ADO` and the four `INT:XAP-PPM/...` integrations in the CMDB
  - That the WordPress deploy needs the owner to switch Wordfence off first. Then:
    - Run `python local/wordpress/deploy_wp.py --plugin --data --pages --settings` as a dry run, then again with `--apply`.
    - `--pages` creates the "Projects" page for the new view.

---

## Self-review (against the spec)

**1. Spec coverage.**

| Spec | Task |
|---|---|
| §1 PPM and ADO applications in `pillars.yaml`, `status: planned`, no catalog | 1 |
| §1 tier `delivery` after `reporting`, ITSM moved; nodes PPM and ADO; four connections with OIC and AIS by the rule | 2 |
| §1 supersedes the ITSM plan's "Azure DevOps is never an application or a connection"; `SYS_ADO` reused; `APP:ADO` and `APP:PPM` in the CMDB with no `cmdb.py` change, only test expectations | 1 (the note and the support groups), 2 (`test_itsm_catalog.py`, `test_cmdb.py`) |
| §1 ITSM change routing names ADO, and the project's ADO project when one is active | 7 |
| §2 XAP-PPM catalog under XAP, pillar PRJ, `l4-draft`/`review`, `rexflow --check`, refs as capability descriptions, the six L3 flows | 1 |
| §2 roles `PMO_ANALYST`, `SYS_PPM`; reused roles; lane pool PRJ; `discovery.yaml` | 1 (`PROJECT_MGR` reused as `PROJ_MANAGER`, Plan note 3) |
| §3 `projects.yaml` fields and five projects; scope resolution with step exclusions; `load_projects`, `resolve_scope`, `projects_payload` | 3 |
| §3 export in both sites by full builds, and by UI-only refreshes from the site's tree | 4 |
| §4 Project select under Filters with `rexFilters.add`, saved, `?project=`, Clear all, an AND with Role and In scope only | 5 |
| §4 trees and tiles narrowed with empty branches hidden; Map dims and drills only into the scope; MDM tables; breadcrumb "Project: <name>" | 5 |
| §4 Projects page: two panels, grouped by type, the right-panel facts, area paths, flows link, Apply as filter, "Sample projects", menu after Map | 6 |
| §4 ITSM pop-up "Project: <id> <name>" | 7 |
| §4 WordPress view `projects`, `REX_HUB_VIEWS`, `PAGE_TITLES` "Projects" | 6 |
| §5 lite drops hidden IDs; names and notes must not name a hidden application; the leak guard covers `projects.json` and the page | 3 (drop and stop), 4 (guard reads the file), 8 (the guard on both sites and the plugin, and the page text check) |
| §6 tests: `test_ppm_catalog.py`, `test_projects.py`, `test_projects_page.py`, and the updates to `test_app_overview.py`, `test_cmdb.py`, `test_itsm_page.py` and `test_deploy_wp.py` | 1, 3, 4–6, 2, 2, 7, 6 |
| §7 release order, full build note, Wordfence note | 0, 9 |
| Owner addition 1: "Roles affected (training audience)", `primary_role` and lanes with counts, no `SYS_*` lanes | 8 (`roles_affected`, `impactBoxes`) |
| Owner addition 2: "Integrations touched" as `INT:<catalog>/<from>-<to>-<n>` from `cmdb.integration_ids`, with `what` and `via` | 8 (`integrations_touched`) |
| Owner addition 3: "Likely conversion objects", implementations only, the domain, procurement and 360 tables, through the Task 5 MDM filter | 8 (`conversion_objects` reuses `mdm_tables`) |
| Owner addition 4: "Download work items (CSV)", "Sample import file", the Learn hierarchy format, Epics and User Stories with tags and area paths, the size measured | 8 (`work_items`, `workItemGroups`, `splitParts`, `toCsv`; Plan notes 14 to 17) |
| Owner additions on lite: hidden roles, integrations and tables dropped, the leak guard covers them | 8 (tests), 9 (Step 4) |
| Open points (PPM not chosen, sample field mapping, 26D scope by hand) | 1 (the catalog `version_note`, the PPM note), 3 (the PRJ-27-003 note) |

No spec requirement or owner addition is without a task. Plan notes 1 to 20 record the deliberate departures and decisions.

**2. Placeholder scan.**
- No step says "TBD", "TODO", "implement later" or "similar to Task N".
- Every code step carries its full code or an exact replacement.
- Every test step lists the expected failures, and every run step its expected output.

**3. Type and name consistency.**
- The `rexProjects` members (`ready`, `list`, `current`, `active`, `has`, `set`, `crumbText`, `crumbNodes` and `onChange`) are defined in Task 5. Task 5's `map.js`, `mdm.js`, `app.js`, `capabilities.js` and `tiles.js` edits, Task 6 (`projects.js`) and Task 7 (`itsm.js`) use them with those exact names.
- The payload keys of Task 3 are the ones Tasks 5, 6 and 7 read: `processes`, `applications`, `modules`, `mdm_tables`, `ado_project`, `area_paths[].path/module/module_name/processes`, `counts.modules/processes/steps`, `type_name`, `sponsor`, `exclude_steps` and `flows.path`.
- `export_static.write_projects(out, tree_apps, build_id, visibility)` and `write_projects_from_site(stage, out, build_id, visibility)` are defined and asserted in Task 4.
- The XAP pillar `PRJ` gives the flows path `XAP/PRJ/XAP-PPM`. That is the path in `test_projects.py` (Task 3) and `test_projects_page.py` (Task 6).
- `GRP:PMO` and `GRP:DEVOPS` (Task 1) are the groups `test_cmdb.py` expects in Task 2.
- Task 8's new payload keys (`roles[].key/name/processes/steps`, `integrations[].id/from/to/via/what/catalog`, `conversion_objects[].id/name/group/location` and `work_items`) are the names `projects.js` reads.
- `work_items()` writes `items: [[L3 ID, name, module, [[step ID, name], ...]]]`, which is what `workItemGroups()` reads, and `rexData.projectWork(id)` reads the file that `export_static.write_projects` writes at the `work_items` path.
