# PRD: REX Simplified Viewer (read-only, static)

Status: draft for review. Date: 2026-10-18. Owner: REX project.

## 1. Summary

The current REX viewer (`local/viewer/server.py`) is a Python program that holds the catalogs in memory, serves JSON from `/api/*`, and also accepts changes (scope flags, answers, uploads, regenerate). Hosting it means running and supervising a Python process behind a reverse proxy (see [Hosting_Guide.md](Hosting_Guide.md)).

The Simplified Viewer is a second, smaller delivery of the same pages. It **only serves information**. It has no server-side code, no database and no write path, so it can be published to any commercial web server (IIS, nginx, Apache, or a CDN or storage-backed site) as a folder of files.

## 2. Problem

- Reviewers (business owners, project sponsors, auditors) need to browse the process catalog, roles and generated documents, but the full viewer is built for the discovery team.
- The IT group that runs the commercial web server will host static content readily. It is reluctant to host a Python service with write access and its own user-header trust model.
- The full viewer carries features that a read-only audience should not see, and a hosted copy has to switch them off through environment variables. Removing them from the artifact is safer than disabling them at run time.

## 3. Goals

1. Publish the catalog browsing experience as static files that any web server can serve with no runtime other than the web server itself.
2. Guarantee read-only by construction: the published artifact contains no code path that writes, and no endpoint that accepts POST.
3. Keep the pages and look familiar (same layout, navigation and styling as the current viewer) so reviewers do not need new training.
4. Make publishing a repeatable, one-command build from the repository, with a verification step.
5. Keep confidential material out of the published artifact unless the owner explicitly includes it.

## 4. Non-goals

- Collecting any information: no scope-flag editing, no answer entry, no interview forms, no uploads, no comments, no Regenerate or Reload buttons.
- Sign-in, roles or sessions inside the app. Access control belongs to the web server (see section 8).
- Replacing the full viewer or the multi-user server in `server/`. Both stay as they are.
- Server-side search, analytics, or a change log reader.
- Real-time updates. Content is as current as the last publish.

## 5. Users

| User | Needs |
|---|---|
| Reviewer / business owner | Browse hierarchy, open a process, see its step flow, diagram and roles. Download the fit-gap workbook or process documents. |
| Sponsor / executive | See scope at a glance on the tiles. |
| Web administrator | Deploy by copying a folder. No runtime to install, patch or restart. |
| REX team (publisher) | Build and verify the site from the repository, then hand over a folder. |

## 6. Scope

### 6.1 Pages included

Carried over from the current viewer, with data read from pre-built JSON files instead of `/api/*`:

| Page | Current source | Notes |
|---|---|---|
| Hierarchy (home) | `/api/tree`, `/api/process/<id>` | Tree of application, pillar, module, area, process, step. Process detail is unchanged from the full viewer: it shows steps, source references, diagrams, roles, test scripts and scope status as text, exactly as today. |
| Training (new) | `/api/tree` (to level 3) plus a training file listing | New page. Catalog down to level 3; each level 3 process lists links to its training materials. See 7.4. |
| Tiles | `/api/tree` | Unchanged apart from the data source. |
| Roles | `/api/roles` | Unchanged apart from the data source. |
| About | static | Rewritten for readers (U8). |
| Generated documents | `/output/...`, `/pdf/...` | Fit-gap workbooks, BPMN, Visio, ArchiMate, review pages and guide PDFs, served as static files. Markdown review pages are rendered to HTML at build time. |

### 6.2 Excluded

| Feature | Reason |
|---|---|
| Maps (`/maps`, `/api/map`), Test scripts (`/tests`, `/api/tests`), Releases (`/releases`, `/api/releases`) | Separate pages removed from the simplified viewer by decision. Not built, not linked, no standalone data file. Only the pages go: the same content (including test scripts) still appears in process detail. |
| Questions (`/qa`) with answer entry | Collects information. A read-only questionnaire listing may be added later (Q2). |
| Interview (`/interview`) and attachments | Collects information and holds confidential answers. |
| Uploads (`/uploads`, `/api/uploads`, `/uploads/files/*`) | Collects information. |
| Scope-flag controls, scope change log (`/api/scope-changes`), Reload, Regenerate | Write or administrator functions. |
| Admin-only processes | The build publishes the non-admin view only (section 7.5). |

Scope status (in scope, out of scope, and so on) is still **shown** as read-only text and filter, taken from the flags as they were at build time.

## 7. Functional requirements

### 7.1 Build (exporter)

- F1. A command, for example `python local/viewer/export_static.py --out dist/web`, produces the complete site in **`dist/web`**. It reuses the existing index and `public_tree`, `public_roles` and `process` functions so the content cannot drift from the full viewer.
- F1a. **`dist/web` is the whole deliverable.** It holds a copy of every file the site needs, laid out as it will sit on the server, so the folder can be copied to the server as is (or zipped). Nothing is read from elsewhere in the repository at run time, and no link points outside the folder. The build empties and rewrites `dist/web` on each run; nothing in it is edited by hand.
- F1b. **HTML, not Python.** The files in `dist/web` are HTML, CSS, JavaScript, JSON, images and the published documents only. It contains no `.py`, `.pyc`, `.yaml` catalog or source file, no virtual environment and no `__pycache__`. Python is used only by the build tool in the repository, which runs on the work machine and is not copied to the server. The build fails if any file with a disallowed extension is found in `dist/web`.
- F1c. `dist/web` has this layout:

```
dist/web/
  index.html, tiles.html, roles.html, training.html, about.html
  static/        app.css, page scripts, logos, favicon, Mermaid
  data/          tree.json, roles.json, training.json, process/<id>.json
  output/        published documents: <APP>/<MODULE>/..., with training in <APP>/<MODULE>/Training/<L3-ID>/
  pdf/           guide PDFs
  web.config, healthz.txt, build.json
```

- F2. The exporter writes the data the pages need as JSON files: `data/tree.json`, `data/roles.json`, and `data/process/<id>.json`, one per process. File names are URL-safe; IDs are encoded the same way every time.
- F3. The exporter copies the static assets (HTML, CSS, JS, logo, favicon, Mermaid) and the permitted generated documents and PDFs.
- F4. The exporter writes the build date, the source commit and a content manifest (file list with SHA-256) to `build.json`, and the About page shows the date and commit.
- F5. The build fails, rather than publishing, when any catalog fails to load, any link target is missing, or the safety checks in section 7.3 find a problem.
- F6. A `--check` mode runs all checks without writing the site.

### 7.2 Viewer (browser side)

- F7. Pages are the current pages with the data layer changed. A single small module maps each former `/api/...` call to its JSON file. No page makes a request other than GET.
- F8. All links are **relative**, so the site works at the web root or under a sub-path (for example `https://host/rex/`) without a rewrite rule.
- F9. Deep links work without server rewrites: pages use query strings or fragments (`index.html#C2C-BIL-01`, the process ID after the hash, which the process maps also use) rather than path routes such as `/roles`. Each page is a real file (`roles.html`, `tiles.html`).
- F10. Controls that exist only for editing (flag checkboxes, answer forms, save buttons, admin banners) are not present in the published JS and HTML, not hidden. The read-only viewer ships its own trimmed `app.js`.
- F11. Search and filtering run in the browser over `tree.json` (name, ID, module, scope status). If `tree.json` is too large to load at once, split it by application and load on demand (Q3).
- F12. Document links open inline for PDF, SVG and HTML, and download for workbooks and model files, as today.
- F13. Print-friendly output for a process page (steps and diagram).

### 7.3 Read-only interface (all pages)

The simplified viewer is read only for anyone with the URL, so the interface is changed around the content. Process detail, branding (colours, logo, layout) and the tree navigation are not changed.

- U1. **Navigation** lists only the pages that exist: Hierarchy, Tiles, Roles, Training and About. There are no disabled, greyed-out or "admin only" links.
- U2. **No editing leftovers.** Scope checkboxes, save buttons, admin banners and any text about flags, permissions or administrators are absent. Scope status appears as a plain label (for example "In scope") and as a filter, and nothing looks editable.
- U3. **Home view.** With no process chosen, the Hierarchy page shows a home view instead of an empty pane: what REX is, headline counts (processes, modules, processes with maps and test scripts, applications), "Start here" cards for six richly built processes (one per pillar, chosen by the build from step and test-script counts), ways to explore, the applications, and what the status labels mean. Clicking the logo or title returns to it.
- U4. **Search** is a prominent field in the header of every page, searching process name, ID and module, with results that open the process directly. A "no results" message suggests clearing filters.
- U5. **Orientation line.** Every page footer or header shows "Content as of <build date>" (from `build.json`) and the classification banner (F17).
- U6. **Copy link.** Each process page has a Copy link button that copies a stable deep link (F9). If the clipboard is unavailable, the link is shown for manual copying.
- U7. **Responsive and printable.** Pages work from phone width to desktop with no horizontal scrolling of the page, and print cleanly (F13).
- U8. **About page** is rewritten for readers: what the catalogue is, where its content comes from, how current it is and who to contact (info@rojobot.ca, Q9). It does not describe running or administering the viewer.
- U10. **Process map controls.** Each process map has zoom out, zoom in, Fit and Full screen buttons, a zoom percentage, Ctrl + mouse wheel zoom, drag to pan, and keyboard control (plus, minus, 0, arrow keys, F). The controls are shared with the admin viewer and hidden when printing.
- U11. **Branding.** Every page shows the REX logo, the title and the tagline "REX · Retrieval EXpert". Generated document pages (review, SOP, configuration, design documents) carry the same header bar and favicon, with a link back to the catalogue.
- U12. **Role filter.** The Hierarchy, Tiles and Training pages have a Role filter (79 catalogue roles today). A process matches a role when that role is its primary role or the lane of one of its level 4 steps, the same rule as the Roles page. Roles with the same name in different modules count as one. Data: `data/roles_index.json`, built from the process data.
- U13. **Automatic role from Active Directory.** In production the filter starts from the signed-in user's directory roles. The site stays static except for one small endpoint, `whoami.json` (or `whoami.ashx`), that returns the user's directory groups or roles; `data/role_map.json`, edited in the repository and built into the site, maps each directory role to catalogue role names (a directory role that already is a catalogue role needs no entry; the build warns about unknown names). One matching role sets the filter to it; several set "My roles"; none, or no endpoint, leaves the filter off for the reader to choose. The reader can choose All roles or another role at any time, kept for the browser session. This narrows the lists and is not access control (the IIS authorization rule is). Open: how the directory delivers the role (group membership or an attribute), and who owns the map.
- U14. **Legacy applications (owner, 2026-11-11).** An application marked `legacy` in `pillars.yaml` is listed after the others under a "Legacy applications (being replaced)" heading and marked Legacy. On the Capabilities page its modules form a "Legacy processes (being replaced)" group, and on the application map it sits in a "Legacy (being replaced)" column. A legacy process page shows a banner and a "Replaced by" table: each step and the replacement steps it maps to, "No equivalent" or "Not mapped yet". A replacement process shows "Replaces (legacy and interim)", with each step that no legacy step maps to marked new.
- U15. **Process map legend (owner, 2026-11-11).** Below each process map, a legend explains the shapes: Start or end, Step done by a person, Step done by a system, Decision, Hand-over (opens another process) and Lane. It is open by default and can be closed.
- U16. **Process page title and Tiles frame (2026-11-11).** On a process page the breadcrumb is the same size as the title, since the two together name the process. In Tiles, the process page opens in a frame that grows to the page's height, so it has no scroll bar of its own and the breadcrumb is not repeated.
- U9. Analyst-facing wording on process pages (for example "proposal" role labels, draft or skeleton status) is shown exactly as in the full viewer in release 1, because process detail is otherwise unchanged (Q9). The one exception is the Questions section, its answers and the question and answer counts, which are removed from process detail and the tree (F15, Q2), as are upload links. Test scripts are shown inline on the process page instead of linking to a separate page (Tests page removed, build plan D1), and the process data is one JSON file per process (build plan D2).

### 7.4 Training page

- T1. A new page, `training.html`, added to the navigation as **Training**. It is a new page in the simplified viewer only; it has no counterpart in the full viewer.
- T2. The page shows the Business Process Catalogue as an expandable tree from application down to **level 3 (process)**. Levels 4 (steps) are not shown. Hierarchy, labels and ordering match the Hierarchy page, built from the same `tree.json` data.
- T3. Under each level 3 process, the page lists links to the training materials for that process. A process with no materials shows "No training materials yet" (Q8), and a module or area shows how many of its processes have materials.
- T4. Materials live in the module's output folder, in a subfolder named `Training`: `dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/Training/`. The exporter copies this folder to the site at the same relative path and does not alter file contents.
- T5. **Matching a file to a level 3 process.** Each process has its own subfolder named with the process ID: `Training/<PROCESS_ID>/`, for example `Training/C2C-BIL-01/Invoice_Quick_Guide.pdf`. Every file in that subfolder belongs to that process, and file names are never changed or parsed. Files placed directly in `Training/` (not in a process subfolder) are module-wide and are listed once under the module heading as "Module training". A subfolder whose name is not a catalog process ID is reported (T8). Process IDs (for example `C2C-BIL-01`) are valid folder names on Windows and on the web server. The folders are created by `local/generator/training_folders.py`, which `run_discovery.py` also calls on every run, so a new process gets its folder automatically; existing folders and files are never removed.
- T6. Each link shows a readable title (the file name without extension, underscores shown as spaces), the file type and size. PDF, HTML and video open in the browser; Office documents and other types download.
- T7. The exporter writes `data/training.json`: for each module, the list of files with process ID, title, type, size, relative path. The page reads only this file and `tree.json`. A level 3 process page in Hierarchy is not changed.
- T8. The build reports any file in a `Training` folder that is of a disallowed type, and any `Training` subfolder whose name is not a process ID in the catalog, as warnings. With `--strict` they fail the build.
- T9. The page supports the same search and filter as Hierarchy, plus a filter "only processes with training".

### 7.5 Content safety

- F14. The export contains no files from `data/collected/answers/`, `data/uploaded/`, `local/viewer/scope_changes.jsonl`, prefill or shared-facts sources, or interview attachments.
- F15. The export includes no process marked admin-only, and no field derived from answers (answer text, stale flags, fact values). A build-time test scans the output for these and fails the build on a hit.
- F16. Generated documents are published from an allow-list of file types and folders, not by copying `output/` wholesale. `Training/` subfolders are on the allow-list, restricted to the file types in Q8. Workbooks that embed answers (answer workbooks) are excluded. The fit-gap workbook is included only if it contains no answer columns (Q4).
- F17. A banner on every page shows the text "Internal use only" (Q5).

## 8. Hosting requirements

- H1. The site is plain files. The target is IIS using the Static Content feature (Q1). No other IIS module, no application pool code and no runtime are needed; any server that serves static files with correct MIME types would also work.
- H2. MIME types required: `.html`, `.js`, `.css`, `.json`, `.png`, `.svg`, `.pdf`, `.docx`, `.pptx`, `.mp4`, `.zip`, `.xlsx`, `.bpmn`, `.vsdx`, `.xml`. `dist/web` includes a `web.config` for IIS covering these types, `X-Content-Type-Options: nosniff`, and a Content Security Policy that allows only same-origin scripts (Mermaid is bundled, not loaded from a CDN).
- H3. Authentication and authorisation are the web server's job (IIS, with access limited to the users authorised to see the URL, Q1). The package states that every path, including `/data/`, must be protected, because the JSON files hold the same information as the pages. The app does no checks of its own.
- H4. HTTPS is terminated by the web server. The app works over HTTP for local testing.
- H5. Directory listing is off. Compressed responses (gzip or Brotli) are enabled for `.json` and `.js`.
- H6. Update procedure: copy `dist/web` to the server's site folder, replacing the previous contents. There is nothing to restart and no state to preserve. Rollback is putting the previous folder back.
- H7. A `healthz.txt` file is included for monitors.

## 9. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | First page interactive in under 3 seconds on a corporate network. The largest single JSON file is under 5 MB uncompressed, or it is split. |
| Size | Total site, excluding optional document downloads, under 250 MB (to be confirmed once the first export is measured). |
| Browsers | Current Edge, Chrome and Firefox. No Internet Explorer. |
| Accessibility | Meets WCAG 2.1 AA for the pages as they exist today: keyboard navigation of the tree, visible focus, labelled controls, sufficient contrast. |
| Security | No server-side execution, no cookies, no storage of user input, no third-party requests. |
| Reliability | The site has no moving parts; its availability is the web server's availability. |
| Maintainability | One exporter, one trimmed set of page scripts. Changes to catalog content need only a rebuild. |
| Offline option | The same folder opens from a file share or local disk with `--relative-only` links, for people without access to the server (nice to have). |

## 10. Success criteria

1. A reviewer can find a process by name, open it, read its steps and see its diagram, with no feature that asks them for input.
2. A web administrator deploys a build with a file copy and no installation, and no process is left running on the server.
3. A scan of the published folder finds no answer data, uploads, change-log entries or admin-only processes (the automated test passes on every build).
4. No POST, PUT or DELETE request is possible: the server access log shows only GET and HEAD, and a test confirms the shipped JS contains no write calls.
5. Page content matches the full viewer for the same build: a comparison test of rendered process counts, step counts and links per module shows no differences.

## 11. Decisions and open items

Decided by the owner on 2026-10-18. The Q numbers are kept because other sections refer to them.

| # | Topic | Decision | Status |
|---|---|---|---|
| Q1 | Web server and access | IIS. Access is limited to users authorised to see the URL (IIS authorisation on the site). | Decided |
| Q2 | Read-only question lists | Not published. | Decided |
| Q3 | Size and splitting | Measure on the first export; split `tree.json` by application above 5 MB. | Closed 2026-10-18: `tree.json` is 2.3 MB and the largest process file 49.5 KB, so no split. Whole site is 906 MB (guide PDFs 505 MB, ArchiMate 210 MB, BPMN 85 MB, process JSON 50 MB); `--without` shrinks it |
| Q4 | Generated documents | Publish fit-gap workbooks only after a column check; exclude answer workbooks. | Check run 2026-10-18: all 99 fit-gap workbooks have a Linked Answers column, so none are published. Owner decision needed on stripping the column |
| Q5 | Classification banner | "Internal use only". | Decided |
| Q6 | Publishing | Rebuild on demand; the owner approves each publish. | Decided |
| Q7 | Audience | Internal only. | Decided |
| Q8 | Training | One subfolder per level 3 process ID; file types pdf, html, docx, pptx, xlsx, mp4, zip; a placeholder ("No training materials yet") for processes with none. | Decided |
| Q9 | Reader wording and contact | Analyst-facing labels on process pages stay as they are. The site contact is info@rojobot.ca (changed 2026-11-05; was the Business Architecture Group). | Decided |

Open item: whether fit-gap workbooks should be published with the Linked Answers column removed (Q4). See the [build plan](Simplified_Viewer_Build_Plan.md), which also raises D1 (test scripts shown inline on the process page).

## 12. Delivery plan

1. **Spike.** Run the export of `/api/tree`, one `/api/process/<id>` and the static assets, and serve the folder with `python -m http.server`. Measure sizes (Q3).
2. **Data layer.** Add the exporter and the single data-access module; switch Hierarchy, Tiles and Roles to it. Add the Training page and `training.json` (T1 to T9) once the file types (Q8) are agreed.
3. **Documents.** Add the document allow-list and the Markdown-to-HTML step.
4. **Hardening.** Content-safety scan (F14 to F16), link checker (including every Training link), relative-path test under a sub-path, CSP and `web.config`.
5. **Pilot.** Deploy to a test site on the target server, review with two or three users, fix findings.
6. **Release 1.** Publish, document the update procedure in the Hosting Guide.

## 13. Testing

- Unit tests for the exporter, in the style of the existing `local/tests/test_viewer_*.py`.
- Safety test: seed the repository with sample answers, uploads, a scope-log entry and an admin-only process; the build must exclude all of them.
- Parity test against the full viewer's API output for the same inputs.
- Link check across the built folder, served under both `/` and a sub-path.
- Header and MIME check against the target server after deployment.

## 14. Relationship to existing work

- Reuses the loading and `public_*` functions in `local/viewer/server.py`, and the pages in `local/viewer/static/`.
- Complements, and does not replace, the hosted proxy mode in [Hosting_Guide.md](Hosting_Guide.md) and the IIS-hosted API in `server/iis/`. Those remain the options when answers must be collected.
- Needs a backlog entry in [BACKLOG.md](BACKLOG.md) once this PRD is accepted.
