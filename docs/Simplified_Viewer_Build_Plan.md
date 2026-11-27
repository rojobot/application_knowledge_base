# Build plan: REX Simplified Viewer

Implements [Simplified_Viewer_PRD.md](Simplified_Viewer_PRD.md). Output goes to `dist/web`. Status: phases 0 to 6 done 2026-10-18; phase 7 (pilot and release) is not started. The file names below are the plan as written: as built, the scripts and styles are in `local/viewer/web/static/` (for example `static/data.js`, `static/app.js`; there is no `search.js`), and the tests are in one file, `local/tests/test_viewer_static.py`.

## 1. What is being built

| Piece | Where | Runs on |
|---|---|---|
| Exporter (`export_static.py`) | `local/viewer/` | Work machine only; never copied to the server |
| Site source: pages, scripts, styles (`web/`) | `local/viewer/web/` | Copied into `dist/web` by the exporter |
| Build checks (content safety, links, extensions) | `local/viewer/export_checks.py` | Work machine |
| Tests | `local/tests/test_viewer_static_*.py` | Work machine |
| Result | `dist/web/` | The IIS server, as plain files |

The full viewer (`server.py`, `static/`) is not changed. The exporter imports its `CatalogIndex` and `public_*` functions, so the two cannot drift. The site source is a separate folder (`web/`) so edits for the read-only edition never touch the full viewer.

## 2. Findings that change the plan

Reading the current code showed three things the PRD did not account for:

1. **Process detail contains answers.** `/api/process/<id>` returns each process's `questions`, with answer text, respondent, history and stale status, and the tree carries `question_count` and `answered_count`. This is confidential and must not be published. The export strips the Questions section, the question and answer counts, and all answer fields from process detail and tree. This is the one deliberate change to process detail (PRD F15, decision Q2). Everything else on the process page stays.
2. **Test scripts on the process page are only a link** to the removed Tests page (`/tests#<id>`). With no Tests page, the link would break. **Decided (D1): show each process's test scripts inline on its process page**, using the data `process.test_scripts` already holds and the table layout from `tests.js`, so nothing is lost and no separate page exists.
3. **Uploads appear in process detail** (`custom_versions`, links to `/uploads/files/...`). These are removed with the Uploads feature.

Also: writing one JSON file per level 3 process makes about 12,000 small files. **Decided (D2): one file per process**, because IIS performance matters more than copy time. A page then downloads only the few KB for the process being viewed, instead of a whole module's data (the largest modules have 500 to 760 processes with steps), and small static files are cached well by IIS. The cost is a slower copy, handled in section 7.

## 3. Decisions needed before phase 2

| # | Decision | Recommendation |
|---|---|---|
| D1 | Test scripts on the process page | Decided: show inline. |
| D2 | JSON granularity | Decided: one file per process, favouring IIS page-serving performance over copy time. |
| D3 | About page contact | Decided: info@rojobot.ca (changed 2026-11-05; was the Business Architecture Group). |

## 4. Phases

Each phase ends with something that can be run and checked. Sizes: S under half a day, M about a day, L two to three days.

### Phase 0: Spike (S to M)

Goal: prove the approach and measure.

- Write a throwaway script that loads `CatalogIndex`, writes `tree.json` and 20 sample `process/<id>.json`, copies `static/`, and serves `dist/web` with a plain static file server.
- Open the Hierarchy page against it by changing only the fetch URLs.
- Measure: size of `tree.json`, total size of all process JSON, number of files, size of the `output/` documents that would be published, time to load a cold page.
- Check the sample `.json` and a folder name on an IIS test site for MIME types.

Exit: sizes known (including the largest single process file, with test scripts inline, and the whole `data/process` folder); D2 confirmed or flagged if any single file exceeds 5 MB; Q3 and the 250 MB size estimate confirmed or revised in the PRD.

### Phase 1: Exporter core (M)

Files: `local/viewer/export_static.py`.

- Empty and recreate `dist/web`. Never write outside it.
- Load the index; write `data/tree.json` and `data/roles.json` from `public_tree(False)` and `public_roles(False)` (non-admin view, so admin-only processes are excluded).
- Write one process JSON file per process (D2), including its test scripts, from `process(id, False)`.
- **Scrub step:** a function that removes questions, answers, question counts, `custom_versions`, change-log fields and any absolute `/...` link, and rewrites link fields to relative form. One scrub function, applied to every JSON file before it is written, with its own unit tests.
- Write `build.json` (date, git commit, file list with SHA-256).
- `--check` runs everything except writing the site.

Exit: `dist/web/data` is produced from a clean run and `--check` passes.

### Phase 2: Pages and data layer (L)

Files in `local/viewer/web/`: `index.html`, `tiles.html`, `roles.html`, `about.html`, `js/data.js`, `js/app.js`, `js/tiles.js`, `js/roles.js`, `js/search.js`, `css/app.css`.

- `data.js` is the single module that maps each former `/api/...` call to its JSON file. No page calls `fetch` any other way, and only GET is used.
- `app.js` is a trimmed copy of `static/app.js`: remove scope and admin checkbox code, the answer form and question cards (lines about 266-450 and 700-860 in the current file), the uploads list and the `/tests` link (replaced by an inline Test scripts section per D1, built from `process.test_scripts`; the step table code is adapted from `tests.js`). Keep the tree, step list, process map, sources and document links.
- `tiles.js` and `roles.js` are copies with the data source changed.
- Relative links throughout; deep links as `index.html#process=<id>`.
- Shared header with the five-page navigation (U1), search (U4), the "Internal use only" banner and "Content as of" line (U5).
- Orientation panel (U3), Copy link (U6), responsive and print styles (U7).
- `about.html` rewritten for readers with info@rojobot.ca as contact (U8).

Exit: all five pages except Training work against `dist/web` on a local static server.

### Phase 3: Training page (M)

Files: `web/training.html`, `web/js/training.js`; exporter additions.

- Exporter copies each `Training/` folder (allow-listed file types only) and writes `data/training.json` (module, process ID, title, type, size, relative path). Files directly in `Training/` become "Module training".
- Page shows the tree to level 3 from `tree.json`, links under each level 3, counts on modules and areas, a placeholder "No training materials yet", and the "only processes with training" filter (T1 to T9).
- Warnings for stray folders and disallowed types; `--strict` fails the build.

Exit: with a few sample files placed in two process folders, the page lists exactly those and the placeholder elsewhere.

### Phase 4: Documents and content safety (M)

Files: `local/viewer/export_checks.py`.

- Document allow-list: fit-gap workbooks (after the column check, Q4), BPMN, Visio, ArchiMate, review pages (Markdown converted to HTML), guide PDFs, preview images. Answer workbooks never.
- **Column check (Q4):** open each fit-gap workbook header row and compare against a deny list of answer columns (for example "Linked Answers", "Answer", "Answer Status"). Fail the build on a hit, listing the workbook and column. If the check finds answer columns, ask the owner whether to strip the column or exclude the file.
- **Safety scan** over the finished `dist/web`: no file from `data/collected/answers`, `data/uploaded`, `scope_changes.jsonl`, prefill, facts or interview attachments; no admin-only process IDs; no `answer`, `respondent`, `answered_count` keys; no extensions outside the allow-list (`.py`, `.pyc`, `.yaml`, `.yml`, `.jsonl` are all rejected, F1b).
- **Link check:** every `href` and `src` in the HTML and JSON resolves to a file in `dist/web`, including each Training link.

Exit: a deliberately poisoned test repository (sample answers, an upload, a scope-log line, an admin-only process) builds a site that passes the scan with none of them present.

### Phase 5: IIS package (S)

- `web.config` (MIME types for `.json .docx .pptx .mp4 .zip .xlsx .bpmn .vsdx .xml`, `nosniff`, content security policy limited to same origin, compression for `.json` and `.js`, directory browsing off, a default document), `healthz.txt`.
- IIS authorization rule: the site allows only the authorised users or group, applied to all paths including `/data/`. The group name is supplied by the IIS administrator.
- Deployment note added to [Hosting_Guide.md](Hosting_Guide.md): copy `dist/web`, replace the old contents, rollback by restoring the previous folder.

Exit: `dist/web` deployed to a test IIS site; an authorised user sees the site and an unauthorised user is refused on every path.

### Phase 6: Tests and hardening (M)

- Parity test: for the same repository, counts of modules, processes and steps per module in the site JSON equal the full viewer's API (minus the removed question and answer data).
- Sub-path test: serve under `/rex/` and click every navigation link.
- Browser check on Edge, Chrome and Firefox, at phone width, with print preview of one process.
- Accessibility pass (keyboard operation of the tree and search, focus visibility, contrast).
- Performance check against the PRD targets (under 3 seconds first page, JSON files under 5 MB each).

Exit: all PRD success criteria in section 10 pass.

### Phase 7: Pilot and release (S)

- Deploy to the test site; two or three internal reviewers use it for a day.
- Fix findings; the owner approves the build (Q6); copy to production.

## 5. Order and dependencies

```
Phase 0 -> Phase 1 -> Phase 2 -> Phase 3 -> Phase 4 -> Phase 5 -> Phase 6 -> Phase 7
                         \_____ phase 4 (checks) can start once phase 1 produces output
```

Phases 2 and 4 can run in parallel after phase 1, since one touches the pages and the other the exporter's checks. Everything else is sequential.

## 6. Tests per phase (new files in `local/tests/`)

| File | Covers |
|---|---|
| `test_viewer_static_scrub.py` | Scrub removes answers, uploads, absolute links; leaves everything else byte-identical |
| `test_viewer_static_export.py` | Layout of `dist/web`, no disallowed extensions, `build.json` manifest |
| `test_viewer_static_training.py` | Folder to process matching, placeholders, warnings, `--strict` |
| `test_viewer_static_safety.py` | Poisoned repository scan, fit-gap column check |
| `test_viewer_static_links.py` | Link check, sub-path rewrite |

Run with the project's existing test runner; the `verify-discovery-change` skill picks the smallest sufficient set after each phase.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Answers leak through a field nobody thought of | One scrub function plus a scan that fails on key names and on values from the answers folder; poisoned-repository test |
| 12,000 process files slow to copy to the server | Accepted (D2). Mitigate: the build also writes `dist/web.zip` to copy as one file and unzip on the server; updates use `robocopy /MIR` or the manifest in `build.json` to copy only changed files |
| Process JSON with inline test scripts is larger than expected | Phase 0 measures the largest files; split a test-script block into its own file loaded on demand only if a file exceeds 5 MB |
| Many small files slow IIS first request after a deploy | Enable IIS static file compression and caching headers in `web.config`; check in the pilot |
| Large documents or video in `Training/` make the site very big | Size report in the build output, with a warning above a set limit per file |
| The IIS authorization rule misses a path such as `/data/` | Phase 5 test covers every path type with an unauthorised account |
| Fit-gap workbooks contain answer columns | Column check blocks publication until the owner decides |
| Source edits to the full viewer break the exporter | Parity test and `--check` in the project's test run |
| OneDrive sync lag on the 12,000 empty Training folders | Warn the team; the exporter does not depend on sync timing |

## 8. Definition of done

1. `python local/viewer/export_static.py --out dist/web` completes with no warnings under `--strict`.
2. `dist/web` contains only the allowed file types and no Python.
3. All PRD success criteria (section 10) pass.
4. The site is served from IIS to authorised users only, and the owner has approved the build.
5. Hosting Guide updated; PRD open items (Q3, Q4) closed with the measured results.
