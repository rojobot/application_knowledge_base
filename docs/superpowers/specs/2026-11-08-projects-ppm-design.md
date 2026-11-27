# Projects: PPM scope as a viewer filter, with sample Oracle → PPM → Azure DevOps flows

Date: 2026-11-08. Status: approved; built 2026-11-08 (plan docs/superpowers/plans/2026-11-08-projects-ppm.md). UI-only refresh done; XAP-PPM, PPM and ADO reach the sites' trees with the next full build. Builds on the ITSM/CMDB
design ([2026-11-08-itsm-cmdb-design.md](2026-11-08-itsm-cmdb-design.md), ITIL-18) and runs after its plan.

## Purpose

A further sample use of the Hub's data. A project is created in Oracle and published to a portfolio tool (named "PPM"
until one is chosen). There the project's business process scope is kept as a list of the Hub's frozen catalog IDs. The
scope is then published to Azure DevOps as work items. In the viewers, a project acts as a filter, so each page shows only
that project's scope.

Out of scope: a real PPM or Azure DevOps connection, editing projects in the viewer, and changing the real scope flags in
`process_flags.yaml`. Sample projects never change `in_scope`.

## 1. Applications and the Map

- New applications in `local/viewer/pillars.yaml`:
  - `PPM`, "PPM (project portfolio tool)", with a note that the product is not chosen.
  - `ADO`, "Azure DevOps".
  - Both use `status: planned` and have no catalog of their own. Their flows are in XAP-PPM (§2).
- `local/viewer/app_connections.yaml`:
  - New tier `{id: delivery, name: Change and delivery, apps: [PPM, ADO, ITSM]}` after `reporting`. ITSM moves here
    from the back office.
  - Nodes: `PPM: {label: PPM}`, `ADO: {label: Azure DevOps}`.
  - Connections, following the file's rule (Oracle at one end uses OIC, a Microsoft product uses AIS), all `catalog: XAP-PPM`:
    - ORACLE → PPM via OIC: "Project created in Oracle Project Management".
    - PPM → ADO via AIS: "Business process scope published as Azure Boards work items".
    - ADO → PPM via AIS: "Work item status and progress".
    - PPM → ORACLE via OIC: "Percent complete and milestone status for the Oracle project".
- This supersedes the ITSM plan's rule that "Azure DevOps … is never an application box or a connection".
  - The ITSM plan runs unchanged.
  - The `SYS_ADO` lane it adds is reused here.
  - Once ADO is in pillars.yaml, the CMDB builder exports `APP:ADO` and `APP:PPM` by its normal rules, with no change to
    cmdb.py beyond test expectations.
- ITSM Change routing text names the ADO application. When a project is active (§4), it also names the project's ADO
  project.

## 2. Sample flows: catalog XAP-PPM

New module `XAP-PPM` in `data/collected/catalog/xap-ppm.yaml`:
- It sits under application XAP, pillar `PJD`, "Projects, portfolio scope and delivery". The pillar was first `PRJ`, but pillar and module IDs must be unique and Oracle has module PRJ, so it was renamed at release.
- Every process is `status: l4-draft`, `relevance: review`, as in XAP-RPT.
- It is checked by `rexflow.py --check`.
- `refs` are short descriptions of each system's documented capability. No guide PDF is downloaded, as for the other
  XAP catalogs.

| Area | L3 | Flow (L4 summary) |
| --- | --- | --- |
| PRJ Project set-up | XAP-PPM-PRJ-01 Create the project in Oracle and publish it to PPM | Project manager creates the project in Oracle Project Management (lane `SYS_PROJ`). OIC publishes the project ID, name, type, dates and organization to PPM. PPM creates the portfolio entry, and the PPM ID is written back to the Oracle project. |
| SCP Scope | XAP-PPM-SCP-01 Maintain business process scope in PPM | PMO analyst picks modules, processes and steps from the Hub catalog (frozen IDs, from the CMDB export) and marks exclusions. The process owner approves the scope baseline. |
| SCP | XAP-PPM-SCP-02 Control a scope change | A change to an approved baseline is raised as an ITSM Change (ITSM-SVM-CHG-01). The CAB decision updates the PPM baseline, and a rejection leaves it unchanged (gateway). |
| ADO Delivery | XAP-PPM-ADO-01 Publish scope to Azure DevOps | AIS maps the scope to Azure DevOps: project → ADO project, module → area path, process → Epic, step → User story. Each work item carries the CI ID (`PRC:`, `STP:`). |
| ADO | XAP-PPM-ADO-02 Roll up delivery status | ADO work item states roll up to PPM per process. PPM sends percent complete and milestones to the Oracle project through OIC. |
| CLS Close | XAP-PPM-CLS-01 Accept scope and close the project | Process owner accepts each in-scope process. A gateway checks whether open work items remain. When none remain, PPM closes the project, Oracle closes it, and the ADO project is set read-only. |

Roles and lanes:
- New: `PMO_ANALYST`, `SYS_PPM`.
- Reused: `PROJ_MANAGER` (the project manager), `PROCESS_OWNER`, `CHANGE_MGR`, `DEVOPS_ENG`, `SYS_ADO` (from the ITSM plan) and `SYS_PROJ` (oracle_roles.yaml).
- New lane pool `PJD`.
- Registered in discovery.yaml like XAP-RPT.

## 3. Sample projects

`local/viewer/projects.yaml` is a sample PPM extract with fictional data. Each project has:
- Identity and status: `id`, `name`, `type` (implementation, upgrade, integration), `status` (proposed, active, closed),
  `sponsor_role`, `start`, `end`, `oracle_project`, `ado_project`.
- Scope: `{modules: [...], processes: [...], exclude: [...]}`, using module IDs, L3 process IDs and `STP:` step IDs.

A project's scope resolves to a set of process IDs:
- All processes of each listed module.
- Plus each listed process.
- Minus each exclusion. A step exclusion removes only that step.

| ID | Name | Type | Scope |
| --- | --- | --- | --- |
| PRJ-27-001 | ERP Phase 1 implementation | implementation | GLG, CFG, I2P, C2C, AST, EXP, XAP-FIN |
| PRJ-27-002 | HCM implementation with UKG | implementation | GHR, ABS, TLB, XAP-UKG |
| PRJ-27-003 | Oracle 26D quarterly upgrade | upgrade | GLG, I2P, PRO, GHR: the modules with 26D changes in the guide comparison. The release register is still empty, so the list is set by hand and noted. |
| PRJ-27-004 | EAM–Oracle procurement integration | integration | XAP-EAM, PRO, I2P, plus the Octave EAM modules |
| PRJ-27-005 | Customer service integrations | integration | XAP-SVC and the Dynamics 365 modules |

Loader `local/viewer/projects.py`:
- `load_projects(path)` validates the file. It rejects unknown types and statuses, and IDs that are not in the tree.
- `resolve_scope(project, tree)` returns the set of process IDs and step exclusions.
- `projects_payload(projects, tree, visibility)` builds the export.

Export `data/projects.json`, as `{build, sample, note, types, flows, projects}`:
- `types` lists the project types, and `flows` gives the XAP-PPM module, its Map path and its first process.
- Each project carries its fields, `scope`, `modules`, `applications`, `processes`, `exclude_steps`, `area_paths`,
  `mdm_tables`, `roles`, `integrations`, `conversion_objects`, `work_items` (the path of its work-items file) and `counts`
  (modules, processes, steps).
- Written in both sites by full builds.
- Rebuilt by UI-only refreshes from the site's own tree.json, like app_overview.json. The processes then come from the
  last full build's tree and the steps from the current catalogs, and a full build realigns them. Per-project files that
  are no longer produced are removed.

Export `data/projects/<ID>.json`, one file per project, as `{project, ado_project, items: [[L3 ID, name, module, [[step ID,
step name], ...]], ...]}` in tree order, without the excluded steps:
- Only the "Download work items (CSV)" button reads it, so the step names stay out of `data/projects.json`, which every
  page loads.
- Written and rebuilt together with `data/projects.json`.

## 4. Viewer

- **Project filter.**
  - A "Project" select in the header Menu, under Filters, added with `rexFilters.add`.
  - It is saved like the other filters, set by `?project=<id>`, and cleared by "Clear all".
  - When a project is selected:
    - **Capabilities, Business Processes:** trees and tiles show only the project's processes. Empty modules and pillars
      are hidden.
    - **Map:** applications with nothing in scope are dimmed, and drill-down lists only modules in scope.
    - **MDM:** shows tables whose source applications have a module in scope.
    - **Breadcrumb:** starts with "Project: <name>".
  - The filter combines with Role and "In scope only" as an AND.
- **Projects page.**
  - `projects.html` and `projects.js`, with menu item "Projects" after Map.
  - It uses the usual two panels (cap-* classes):
    - Left: projects grouped by type.
    - Right: ID, name, type, status, sponsor, dates, Oracle and ADO project names, scope counts (modules, processes,
      steps), ADO area paths (one per module), a link to the XAP-PPM flows, and "Apply as filter".
  - The page is labelled "Sample projects". The data is fictional.
- **Owner additions (Task 8).** Plan notes 13 to 20 give the decisions. On the project's page:
  - **Roles affected (training audience).** A role counts a process when it is the process's primary role or the lane of
    one of its steps that is not excluded. System lanes are left out.
  - **Integrations touched.** The app_connections lines whose catalog module is in scope or whose end is an application
    that owns a module in scope. The IDs are the CMDB integration IDs, so they match `data/cmdb`.
  - **Likely conversion objects.** For an implementation only, the MDM domain, procurement and 360 composite tables that
    the applications in scope feed.
  - **Azure Boards work items.** A "Download work items (CSV)" button builds a sample import file in the browser from
    `data/projects/<ID>.json`: Epics for processes and User Stories for steps, in parts of at most 1,000 work items.
- **ITSM pop-up.** When a project is active, the sample ticket's location block adds "Project: <id> <name>". Change
  routing names the project's ADO project.
- **WordPress.** New view `projects` (wp_views.py, settings.php REX_HUB_VIEWS), and deploy_wp.py PAGE_TITLES `projects`:
  "Projects".

## 5. Lite site and visibility

- On the lite site, scope IDs from hidden applications (POSSE) are dropped before export. Project names and notes must
  not name a hidden application.
- The leak guard (`visibility.py --site lite`) covers `projects.json`, the per-project files `data/projects/<ID>.json`,
  and the projects page. The roles, integrations and work items of a project are cut and redacted like its scope.

## 6. Testing

- `test_ppm_catalog.py`:
  - The catalog checks.
  - Every process is a reviewable draft.
  - Oracle↔PPM steps use OIC and PPM↔ADO steps use AIS.
  - SCP-02 names ITSM-SVM-CHG-01.
  - ADO-01 names the Epic and User story mapping.
- `test_projects.py`:
  - Loader validation.
  - Scope resolution: modules, processes, exclusions and step exclusions.
  - Unknown IDs are rejected.
  - Lite drops hidden IDs.
  - The payload counts.
- `test_projects_page.py`:
  - The page and menu item exist.
  - The filter is registered with rexFilters and honours `?project=`.
  - The export writes `data/projects.json` in full, lite and UI-only builds.
- Updates:
  - `test_app_overview.py`: the delivery tier and four new connections.
  - `test_cmdb.py`: expects `APP:PPM` and `APP:ADO`.
  - `test_itsm_page.py`: the project line in the ticket.
  - `test_deploy_wp.py`: the projects page title.

## 7. Release

- Order: MDM (in progress), then the ITSM/CMDB plan, then this plan. All three touch export_static.py, data.js,
  capabilities-data.js, the WordPress plugin and the nav.
- XAP-PPM is a new catalog. It reaches the sites' trees only after a full build (about 50 minutes).
- WordPress deployment needs Wordfence turned off by the owner first.

## Open points

- The PPM product is not chosen, and "PPM" is a placeholder.
- The Oracle–PPM field mapping is a sample. Oracle Project Management fields would be confirmed once a PPM product is chosen.
- The 26D upgrade scope is set by hand until the release register has lines.
