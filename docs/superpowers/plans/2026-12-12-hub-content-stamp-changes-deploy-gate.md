# Hub: content stamp, "What changed" page and deploy wording gate (implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Repository:** `c:\Users\ronjo\source\repos\business-process-hub` (the Business Process Hub, "BPH"). This plan is kept
in REX next to the review that proposed it. All paths below are relative to the Hub repository.

**Goal:** Show on the site which REX export it was built from. Add a "What changed" page for each sync. Make
`deploy_wp.py --apply` refuse to run while the client-wording check fails.

**Architecture:**
- `content/manifest.json` is written by REX's export and synced verbatim. Its keys are `rex_commit`, `exported`
  (`YYYY-MM-DDTHH:MM:SSZ`) and `files`. It is the source of the stamp.
- `sync_content.py` already reads the previous manifest before it swaps folders. It will also write a file-level
  change report, `content_changes.json` at the repository root, which is tracked in git and committed with `content/`.
- The site build turns that report into `data/changes.json` for a new page.
- The wording scan moves out of the test file into `local/viewer/wording_scan.py`, so that both the test and
  `deploy_wp.py` call the same function.

**Tech Stack:** Python 3.11 (stdlib for the sync and the deploy gate), unittest/pytest, plain JavaScript (`rexData`
from `static/data.js`), node:test for JS.

## Global Constraints

- Run tests from `local/`: `cd local && python -m pytest tests/<file> -q`. JS tests: `cd local && node --test tests/js`.
- From the Hub's CLAUDE.md: never run two site builds at once, including tests that build the site.
- Run the wording test before each deploy, and do not deploy while it fails (CLAUDE.md:16-17). Task 3 enforces this.
- The WordPress (lite) site is public: "Proof of concept. No live data." Anything new on it must not name an
  application hidden on the lite site. Task 2 shows only counts there.
- Page links in scripts go through `rexConfig.link` (`tests/js/no_page_literals.test.mjs`).
- Do not copy files into `content/` by hand. It changes only through `sync_content.py`.
- Branch before committing. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Show the REX export on the site

**Files:**
- Modify: `local/viewer/content_root.py` (add `export_stamp`)
- Modify: `local/viewer/export_static.py`:
  - add `stamp_text`;
  - `footer_html` at :420;
  - `render_pages` at :431;
  - the `build_site` call at :858 and its summary at :882;
  - `write_manifest` at :933;
  - `update_ui` at :621-626.
- Modify: `local/viewer/web/static/app.css:128-129` (footer spacing)
- Test: `local/tests/test_export_stamp.py`

**Interfaces:**
- Produces:
  - `content_root.export_stamp(content: Path | None = None) -> dict | None` returns `{"rex_commit", "exported"}`, or
    None when there is no manifest.
  - `export_static.stamp_text(stamp: dict | None) -> str`, for example `"REX 11534b1, exported 1 Dec 2026"`. It
    returns `""` for None.
  - `footer_html(date_text, site="full", source="")` and `render_pages(out, build_id, date_text, site="full", source="")`.
  - `build.json` gains `"content": {"rex_commit", "exported"} | null`.

- [ ] **Step 1: Write the failing tests**

```python
# local/tests/test_export_stamp.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import content_root  # noqa: E402
import export_static  # noqa: E402


class StampTests(unittest.TestCase):
    def test_export_stamp_reads_commit_and_date(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "manifest.json").write_text(json.dumps(
                {"rex_commit": "abc1234", "exported": "2026-12-01T22:42:11Z", "files": []}), encoding="utf-8")
            self.assertEqual(content_root.export_stamp(Path(d)), {"rex_commit": "abc1234", "exported": "2026-12-01T22:42:11Z"})

    def test_no_manifest_no_stamp(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(content_root.export_stamp(Path(d)))

    def test_stamp_text(self):
        self.assertEqual(export_static.stamp_text({"rex_commit": "abc1234", "exported": "2026-12-01T22:42:11Z"}),
                         "REX abc1234, exported 1 Dec 2026")
        self.assertEqual(export_static.stamp_text(None), "")
        self.assertEqual(export_static.stamp_text({"rex_commit": "abc1234", "exported": "yesterday"}),
                         "REX abc1234, exported yesterday")

    def test_footer_shows_the_source_only_when_given(self):
        self.assertNotIn('class="source"', export_static.footer_html("2 Dec 2026"))
        foot = export_static.footer_html("2 Dec 2026", "full", "REX abc1234, exported 1 Dec 2026")
        self.assertIn('<span class="source">REX abc1234, exported 1 Dec 2026</span>', foot)

    def test_rendered_pages_carry_the_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_static.render_pages(Path(tmp), "b1", "2 Dec 2026", "full", "REX abc1234, exported 1 Dec 2026")
            page = (Path(tmp) / "glossary.html").read_text(encoding="utf-8")
        self.assertIn("REX abc1234, exported 1 Dec 2026", page)
        self.assertNotIn("{{", page)
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd local && python -m pytest tests/test_export_stamp.py -q`
Expected: FAIL with `AttributeError: module 'content_root' has no attribute 'export_stamp'`.

- [ ] **Step 3: Implement**

`content_root.py`: add `import json` next to `import os`, then:

```python
def export_stamp(content: Path | None = None) -> dict | None:
    """The REX commit and export time of the content (rex_export.py's manifest.json), or None outside an export."""
    path = (CONTENT if content is None else content) / "manifest.json"
    if not path.is_file():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {"rex_commit": doc.get("rex_commit", ""), "exported": doc.get("exported", "")}
```

`export_static.py`: change the import at :41 to `from content_root import CONTENT, docs_root, export_stamp`. Then:

```python
def stamp_text(stamp: dict | None) -> str:
    """'REX <commit>, exported <d Mon yyyy>' for the footer, or '' when the content is not a REX export."""
    if not stamp:
        return ""
    try:
        day = datetime.strptime(stamp.get("exported", ""), "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y").lstrip("0")
    except ValueError:
        day = stamp.get("exported", "")
    return f"REX {stamp.get('rex_commit', '')}, exported {day}"


def footer_html(date_text: str, site: str = "full", source: str = "") -> str:
    # The "representative company" disclaimer was removed from the footer (owner, 2026-11-14). source: the REX export
    # the content came from (stamp_text), full site only.
    extra = f'<span class="source">{htmllib.escape(source)}</span>' if source else ""
    return (f'<footer class="confidential"><p class="banner">{site_notice(site)}'
            f'<span class="asof">Content as of {date_text}</span>{extra}</p></footer>')
```

`render_pages`: add the parameter `source: str = ""` and pass it: `footer_html(date_text, site, source)`.

`build_site`:
- Before the `render_pages` call at :858, add `stamp = export_stamp()`.
- Change the call to `render_pages(out, build_id, date_text, vis.site, stamp_text(stamp) if vis.site == "full" else "")`.
- In the returned summary dict (:882), add `"content": stamp,`.

`write_manifest` (:933): add `"content": summary.get("content"),` to `doc`.

`update_ui` (:621-626): after `date_text = ...`, add
`source = stamp_text(manifest.get("content")) if (manifest.get("site") or "full") == "full" else ""`. Then pass it:
`render_pages(stage, build_id, date_text, vis.site, source)`. `update_ui` keeps the other keys of `build.json`, so
`content` is preserved.

`app.css:128-129`: add `.confidential .source` to the selector list:

```css
.confidential .disclaimer,
.confidential .asof,
.confidential .source { margin-left: 1em; }
```

- [ ] **Step 4: Run the new and neighbouring tests**

Run: `cd local && python -m pytest tests/test_export_stamp.py tests/test_home_overview.py tests/test_map_page.py tests/test_glossary_page.py -q`
Expected: all pass. `test_home_overview.py:23-29` calls `footer_html` with two arguments and is unchanged.

- [ ] **Step 5: Note the first appearance; do not build**

A `build.json` from an older build has no `content`, so a UI-only refresh will not show the stamp. It appears after the
next full build, which follows the next sync. Do not start a full build for this task, and say so in the report.

- [ ] **Step 6: Commit**

```bash
git add local/viewer/content_root.py local/viewer/export_static.py local/viewer/web/static/app.css local/tests/test_export_stamp.py
git commit -m "site: show the REX export commit and date in the footer (full site)"
```

### Task 2: "What changed" page

**Files:**
- Modify: `local/viewer/sync_content.py` (`sync` at :84, `main` at :122)
- Create: `local/viewer/changes.py`
- Create: `local/viewer/web/changes.html`
- Create: `local/viewer/web/static/changes.js`
- Modify:
  - `local/viewer/web/static/data.js:514`, to add the loader entry;
  - `local/viewer/export_static.py`, for `NAV_PAGES` at :356-359, `NAV_LABELS` at :360, and the data write next to
    the glossary at :737.
- Test: `local/tests/test_sync_content.py`, `local/tests/test_changes_page.py`

**Interfaces:**
- Produces:
  - `sync_content.CHANGES = REPO / "content_changes.json"`.
  - `sync_content.change_report(previous: dict, current: dict) -> dict` returns
    `{"from": {"rex_commit", "exported"}, "to": {...}, "added": [paths], "removed": [paths], "changed": [paths]}`,
    each list sorted.
  - `sync(export, content=CONTENT, force=False, changes: Path | None = None) -> dict`. When `changes` is given and
    `content/` held an earlier export, it writes the report there after a successful swap.
  - `changes.load_report(path: Path = CHANGES) -> dict | None`.
  - `changes.changes_payload(report: dict | None, site: str = "full") -> dict`:
    - `{"available": False}` when there is no report;
    - otherwise `{"available": True, "from", "to", "groups": [{"folder", "added", "removed", "changed"}]}`.
    - On the full site the three fields are sorted path lists. On the lite site they are counts (ints), and no path
      is included, because paths can name an application hidden there.
  - Data file `data/changes.json`. Loader `rexData.changes()`. Nav key `Changes`, label "What changed".

- [ ] **Step 1: Write the failing sync tests** (append to `test_sync_content.py`; `make_export` is at :16)

```python
class ChangeReportTests(unittest.TestCase):
    def test_report_lists_added_removed_and_changed_paths(self):
        prev = {"rex_commit": "a", "exported": "2026-11-01T00:00:00Z", "files": [
            {"path": "catalog/a.yaml", "sha256": "1"}, {"path": "catalog/b.yaml", "sha256": "2"}]}
        cur = {"rex_commit": "b", "exported": "2026-12-01T00:00:00Z", "files": [
            {"path": "catalog/a.yaml", "sha256": "9"}, {"path": "catalog/c.yaml", "sha256": "3"}]}
        r = sync_content.change_report(prev, cur)
        self.assertEqual((r["added"], r["removed"], r["changed"]), (["catalog/c.yaml"], ["catalog/b.yaml"], ["catalog/a.yaml"]))
        self.assertEqual(r["from"], {"rex_commit": "a", "exported": "2026-11-01T00:00:00Z"})
        self.assertEqual(r["to"]["rex_commit"], "b")

    def test_sync_writes_the_report_only_over_an_earlier_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            content, report = Path(tmp) / "content", Path(tmp) / "content_changes.json"
            sync_content.sync(make_export(Path(tmp) / "e1", "a1", "2026-11-18T10:00:00Z"), content, changes=report)
            self.assertFalse(report.exists())     # nothing to compare with
            sync_content.sync(make_export(Path(tmp) / "e2", "b2", "2026-11-19T10:00:00Z", text="areas: [x]\n"),
                              content, changes=report)
            doc = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(doc["changed"], ["catalog/ghr.yaml"])
            self.assertEqual((doc["from"]["rex_commit"], doc["to"]["rex_commit"]), ("a1", "b2"))

    def test_a_refused_sync_leaves_the_report_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            content, report = Path(tmp) / "content", Path(tmp) / "content_changes.json"
            sync_content.sync(make_export(Path(tmp) / "e1", "a1", "2026-11-18T10:00:00Z"), content)
            report.write_text("{}", encoding="utf-8")
            with self.assertRaises(sync_content.SyncError):
                sync_content.sync(make_export(Path(tmp) / "e0", "z0", "2026-11-01T10:00:00Z"), content, changes=report)
            self.assertEqual(report.read_text(encoding="utf-8"), "{}")
```

Run: `cd local && python -m pytest tests/test_sync_content.py -q -k ChangeReport`
Expected: FAIL with `AttributeError: ... 'change_report'`.

- [ ] **Step 2: Implement in `sync_content.py`**

After `CONTENT = REPO / "content"` (:18):

```python
CHANGES = REPO / "content_changes.json"   # what the last sync changed (changes.py, the "What changed" page); committed


def change_report(previous: dict, current: dict) -> dict:
    """The files added, removed and changed between two export manifests, by path and SHA-256."""
    before = {f["path"]: f["sha256"] for f in previous.get("files", [])}
    after = {f["path"]: f["sha256"] for f in current.get("files", [])}
    stamp = lambda d: {"rex_commit": d.get("rex_commit", ""), "exported": d.get("exported", "")}  # noqa: E731
    return {"from": stamp(previous), "to": stamp(current),
            "added": sorted(after.keys() - before.keys()), "removed": sorted(before.keys() - after.keys()),
            "changed": sorted(p for p in after.keys() & before.keys() if after[p] != before[p])}
```

In `sync`:
- Add the parameter `changes: Path | None = None`.
- Replace the older-export block (:88-92) with this, so the earlier manifest is read once:

```python
    current = read_manifest(content) if content.is_dir() and (content / "manifest.json").is_file() else None
    if current is not None and not force and doc["exported"] < current["exported"]:
        raise SyncError(f"export {doc['rex_commit']} ({doc['exported']}) is older than content/ "
                        f"{current['rex_commit']} ({current['exported']}); use --force to go back")
```

- Just before `return doc` at the end, add:

```python
    if changes is not None and current is not None:
        Path(changes).write_text(json.dumps(change_report(current, doc), indent=1), encoding="utf-8")
```

In `main`, call `sync(args.export, force=args.force, changes=CHANGES)` and change the hint to
`git add content content_changes.json && git commit -m "Content from REX {doc["rex_commit"]}"`. `json` is already
imported (`read_manifest` uses it); check with `grep -n "^import json" local/viewer/sync_content.py`.

Run: `cd local && python -m pytest tests/test_sync_content.py -q`
Expected: all pass.

- [ ] **Step 3: Write the failing page tests**

```python
# local/tests/test_changes_page.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import changes  # noqa: E402
import export_static  # noqa: E402

REPORT = {"from": {"rex_commit": "a", "exported": "2026-11-01T00:00:00Z"},
          "to": {"rex_commit": "b", "exported": "2026-12-01T00:00:00Z"},
          "added": ["catalog/c.yaml", "output/by_application/OFC/HCM/GHR/x.md"],
          "removed": ["catalog/b.yaml"], "changed": ["catalog/a.yaml", "manifest.json"]}


class PayloadTests(unittest.TestCase):
    def test_no_report(self):
        self.assertEqual(changes.changes_payload(None), {"available": False})

    def test_full_site_groups_paths_by_top_folder(self):
        doc = changes.changes_payload(REPORT, "full")
        groups = {g["folder"]: g for g in doc["groups"]}
        self.assertEqual(groups["catalog"]["added"], ["catalog/c.yaml"])
        self.assertEqual(groups["output"]["added"], ["output/by_application/OFC/HCM/GHR/x.md"])
        self.assertNotIn("manifest.json", groups)          # the manifest always changes; not news
        self.assertEqual(doc["to"]["rex_commit"], "b")

    def test_lite_site_has_counts_and_no_paths(self):
        doc = changes.changes_payload(REPORT, "lite")
        self.assertEqual({g["folder"]: (g["added"], g["removed"], g["changed"]) for g in doc["groups"]},
                         {"catalog": (1, 1, 1), "output": (1, 0, 0)})
        self.assertNotIn("OFC", json.dumps(doc))

    def test_load_report_missing_file(self):
        self.assertIsNone(changes.load_report(Path("no/such/file.json")))


class PageTests(unittest.TestCase):
    def test_nav_and_template(self):
        keys = [k for k, _ in export_static.NAV_PAGES]
        self.assertEqual(keys[keys.index("Glossary") + 1], "Changes")
        self.assertIn('data-nav="Changes"', export_static.nav_html("Changes"))
        self.assertIn(">What changed</a>", export_static.nav_html("Changes"))
        with tempfile.TemporaryDirectory() as tmp:
            export_static.render_pages(Path(tmp), "b1", "1 Jan 2026")
            page = (Path(tmp) / "changes.html").read_text(encoding="utf-8")
        self.assertNotIn("{{", page)
        self.assertIn("static/changes.js?v=b1", page)

    def test_data_loader_entry(self):
        js = (REPO / "local/viewer/web/static/data.js").read_text(encoding="utf-8")
        self.assertIn('changes: () => getJson("data/changes.json")', js)
```

Run: `cd local && python -m pytest tests/test_changes_page.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'changes'`.

- [ ] **Step 4: Implement `changes.py` and wire it in**

```python
# local/viewer/changes.py
"""The "What changed" page: the last sync's change report (sync_content.change_report, content_changes.json) shaped
for data/changes.json. The full site lists paths, grouped by top folder; the lite site gets counts only, because a path
can name an application hidden there."""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHANGES = REPO / "content_changes.json"
SKIP = {"manifest.json"}   # changes on every export


def load_report(path: Path = CHANGES) -> dict | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else None


def changes_payload(report: dict | None, site: str = "full") -> dict:
    if not report:
        return {"available": False}
    groups: dict[str, dict] = {}
    for kind in ("added", "removed", "changed"):
        for path in report.get(kind, []):
            if path in SKIP:
                continue
            folder = path.split("/", 1)[0] if "/" in path else "(top)"
            groups.setdefault(folder, {"folder": folder, "added": [], "removed": [], "changed": []})[kind].append(path)
    rows = [groups[k] for k in sorted(groups)]
    if site != "full":
        rows = [{"folder": g["folder"], **{k: len(g[k]) for k in ("added", "removed", "changed")}} for g in rows]
    return {"available": True, "from": report.get("from"), "to": report.get("to"), "groups": rows}
```

In `export_static.py`:
- Add the import `from changes import changes_payload, load_report  # noqa: E402` next to the glossary import (:47).
- Insert `("Changes", "changes.html"),` right after `("Glossary", "glossary.html"),` in `NAV_PAGES`.
- Add `"Changes": "What changed"` to `NAV_LABELS`.
- After the glossary write (:737), add:

```python
    write_json(data / "changes.json", changes_payload(load_report(), vis.site))   # content_changes.json: What changed
```

`update_ui` does not rebuild data. A sync is always followed by a full build, which writes the file.

In `data.js`, after the `glossary:` entry (:514):

```js
    // What the last content sync changed (changes.py, content_changes.json): the What changed page.
    changes: () => getJson("data/changes.json"),
```

- [ ] **Step 5: Implement the page.** Copy `web/glossary.html` to `web/changes.html` and change:
  - the `<title>` to `Business Process Hub: What changed`;
  - the skip link to `#changes`;
  - `{{NAV:Glossary}}` to `{{NAV:Changes}}`;
  - the `<main>` to the block below;
  - the last script to `static/changes.js`;
  - the inline `<style>` to the block below.

  Keep the head, the theme script, `{{FOOTER}}` and the shared scripts as they are.

```html
  <main id="changes" class="ch-page" tabindex="-1">
    <h1 class="ch-title">What changed</h1>
    <p class="ch-lead">The files that the last content update added, removed or changed, compared with the content
      before it. Each update brings in a new export of the knowledge base.</p>
    <p id="ch-span" class="ch-span" role="status"></p>
    <div id="ch-body"><p class="empty">Loading…</p></div>
  </main>
```

```html
  <style>
    .ch-page { max-width: 1100px; margin: 0 auto; padding: 32px 20px 72px; color: var(--ink); }
    .ch-title { margin: 0 0 8px; font-size: 2rem; }
    .ch-lead, .ch-span { margin: 0 0 16px; color: var(--muted); max-width: 820px; }
    .ch-group { margin: 0 0 20px; }
    .ch-group h2 { font-size: 1.1rem; margin: 0 0 6px; }
    .ch-group ul { margin: 4px 0 8px 1.2em; padding: 0; font-family: ui-monospace, Consolas, monospace; font-size: .85rem; }
    .ch-kind { font-weight: 600; }
  </style>
```

```js
// local/viewer/web/static/changes.js
// What changed (plan 2026-12-12): the last content sync's change report, data/changes.json (changes.py). The full site
// lists the paths by top folder; the lite site shows counts only.
const chBody = document.getElementById("ch-body");
const chSpan = document.getElementById("ch-span");

function chEl(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
const chDay = (iso) => (iso ? new Date(iso).toLocaleDateString("en-CA", { day: "numeric", month: "short", year: "numeric" }) : "?");
const KINDS = [["added", "Added"], ["removed", "Removed"], ["changed", "Changed"]];

function renderChanges(doc) {
  chBody.replaceChildren();
  if (!doc || !doc.available) {
    chBody.append(chEl("p", "empty", "No change report in this build. It appears after the next content update."));
    return;
  }
  chSpan.textContent = `From ${doc.from.rex_commit} (${chDay(doc.from.exported)}) to ${doc.to.rex_commit} (${chDay(doc.to.exported)})`;
  if (!doc.groups.length) chBody.append(chEl("p", "empty", "The update changed no published file."));
  for (const g of doc.groups) {
    const section = chEl("section", "ch-group");
    section.append(chEl("h2", "", g.folder));
    for (const [key, label] of KINDS) {
      const v = g[key];
      const n = Array.isArray(v) ? v.length : v;
      if (!n) continue;
      section.append(chEl("p", "ch-kind", `${label}: ${n.toLocaleString("en-CA")}`));
      if (Array.isArray(v)) {
        const ul = chEl("ul");
        for (const path of v) ul.append(chEl("li", "", path));
        section.append(ul);
      }
    }
    chBody.append(section);
  }
}

rexData.changes().then(renderChanges).catch(() => {
  chBody.replaceChildren(chEl("p", "empty", "The change report could not be loaded."));
});
```

- [ ] **Step 6: Run the tests**

Run: `cd local && python -m pytest tests/test_changes_page.py tests/test_sync_content.py tests/test_glossary_page.py tests/test_map_page.py -q && node --test tests/js`
Expected: all pass. If a test lists every page template or nav key exactly, add `changes` / `Changes` there. Find them
with `grep -rn "glossary.html\|\"Glossary\"" tests/`.

- [ ] **Step 7: Commit**

```bash
git add local/viewer/sync_content.py local/viewer/changes.py local/viewer/web/changes.html local/viewer/web/static/changes.js \
        local/viewer/web/static/data.js local/viewer/export_static.py local/tests/test_sync_content.py local/tests/test_changes_page.py
git commit -m "What changed page: the sync writes a file-level change report; full site lists paths, lite site counts"
```

The page is not added to WordPress (`wp_views.VIEWS`, `deploy_wp.PAGE_TITLES`, `settings.php`). Adding it there is a
separate decision for the owner.

### Task 3: `deploy_wp.py --apply` refuses while the wording check fails

**Files:**
- Create: `local/viewer/wording_scan.py` (moved out of the test)
- Modify:
  - `local/tests/test_no_client_city_wording.py`, to import from `wording_scan`;
  - `local/wordpress/deploy_wp.py`, adding `wording_check()` and the gate in `main` after the leak guard at :556-561;
  - `local/tests/test_deploy_wp.py`;
  - `.github/workflows/wording.yml`, adding `local/viewer/wording_scan.py` to the trigger paths.

**Interfaces:**
- Produces:
  - `wording_scan.published_sources(data: Path | None = None) -> list[Path]`. This is the test's function, unchanged,
    except that it raises `RuntimeError` instead of `assert` when there is no catalog.
  - `wording_scan.wording_problems(data: Path | None = None) -> list[str]` returns `"<path>: ...<hit>..."` lines. When
    there is no catalog it returns one line with the error.
  - `deploy_wp.wording_check() -> list[str]`
  - With `--apply`, `deploy_wp.main` returns 1 and prints `WORDING CHECK FAILED` before it loads the env or signs in.

- [ ] **Step 1: Write the failing tests** (append to `test_deploy_wp.py`; add the module-level patch first)

At the top of `test_deploy_wp.py`, after `import deploy_wp`:

```python
def setUpModule():
    # The real wording scan reads the repository's content; every test here uses fakes, so it is off unless a test
    # turns it on (WordingGateTests).
    global _wording
    _wording = mock.patch.object(deploy_wp, "wording_check", return_value=[])
    _wording.start()


def tearDownModule():
    _wording.stop()
```

```python
class WordingGateTests(unittest.TestCase):
    def test_apply_refuses_while_the_wording_check_fails(self):
        with mock.patch.object(deploy_wp, "wording_check", return_value=["content/catalog/x.yaml: ...the City..."]), \
             mock.patch.object(deploy_wp, "load_env") as load_env, \
             mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            rc = deploy_wp.main(["--pages", "--apply"])
        self.assertEqual(rc, 1)
        load_env.assert_not_called()
        self.assertIn("WORDING CHECK FAILED", err.getvalue())

    def test_dry_run_does_not_run_the_check(self):
        with mock.patch.object(deploy_wp, "wording_check", return_value=["x"]) as check, \
             mock.patch.object(deploy_wp, "load_env", side_effect=SystemExit(9)):
            with self.assertRaises(SystemExit):
                deploy_wp.main(["--pages"])
        check.assert_not_called()


class WordingScanTests(unittest.TestCase):
    def test_wording_problems_names_the_file(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))
        import wording_scan
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "catalog").mkdir()
            (Path(d) / "catalog" / "a.yaml").write_text("note: confirm with the City\n", encoding="utf-8")
            with mock.patch.object(wording_scan, "WEB", Path(d) / "no-web"):
                problems = wording_scan.wording_problems(Path(d))
        self.assertTrue(problems)
        self.assertIn("a.yaml", problems[0])

    def test_no_catalogs_is_a_problem_not_a_pass(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))
        import wording_scan
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(wording_scan.wording_problems(Path(d)))
```

Run: `cd local && python -m pytest tests/test_deploy_wp.py -q -k "Wording"`
Expected: FAIL with `AttributeError: ... 'wording_check'`, from `setUpModule`.

- [ ] **Step 2: Create `wording_scan.py`**, moving `published_sources` out of the test

```python
# local/viewer/wording_scan.py
"""The client-wording scan of what the site publishes: shared by tests/test_no_client_city_wording.py and
deploy_wp.py --apply (CLAUDE.md: do not deploy while the wording test fails). See the test's docstring for what is
scanned and why."""
from __future__ import annotations

import re
from pathlib import Path

from client_wording import find_hits
from content_root import CONTENT, docs_root

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "local" / "viewer" / "web"   # the Hub's pages


def published_sources(data: Path | None = None) -> list[Path]:
    data = CONTENT if data is None else Path(data)
    catalogs = sorted((data / "catalog").glob("*.yaml"))
    # Never pass on nothing: a wrong or empty content folder must fail, not scan zero files.
    if not catalogs:
        raise RuntimeError(f"no catalogs to scan under {data}")
    files = list(catalogs)
    files += sorted((data / "roles").glob("*.yaml"))
    files += sorted(data.glob("*.yaml")) + sorted(data.glob("*.json"))
    if WEB.is_dir():
        files += sorted(p for p in WEB.rglob("*") if p.suffix in {".html", ".js", ".css"} and "vendor" not in p.parts)
    docs = set()
    for cat in catalogs:
        docs.update(re.findall(r"docs/([\w.-]+\.md)", cat.read_text(encoding="utf-8")))
    folder = docs_root(data)
    files += sorted(folder / d for d in docs if (folder / d).is_file())
    return files


def wording_problems(data: Path | None = None) -> list[str]:
    try:
        sources = published_sources(data)
    except RuntimeError as error:
        return [str(error)]
    return [f"{path}: ...{hit}..." for path in sources
            for hit in find_hits(path.read_text(encoding="utf-8", errors="replace"))]
```

In `test_no_client_city_wording.py`:
- Delete the body of `published_sources` and the `ROOT`/`re`/`content_root` lines it used.
- Import `from wording_scan import published_sources, wording_problems  # noqa: E402`.
- Make `test_published_sources_have_no_client_city_wording` read:

```python
def test_published_sources_have_no_client_city_wording():
    problems = wording_problems()
    assert not problems, "Client city wording found:\n" + "\n".join(problems[:50])
```

Keep the module docstring and `test_patterns_catch_client_wording` as they are. The `sys.path` line for
`local/viewer` stays.

- [ ] **Step 3: Add the gate to `deploy_wp.py`**

Next to `leak_check` (:134):

```python
def wording_check() -> list:
    """The client-wording scan (wording_scan.py, the same as tests/test_no_client_city_wording.py). CLAUDE.md: do not
    deploy while it fails."""
    sys.path.insert(0, str(REPO / "local" / "viewer"))
    from wording_scan import wording_problems
    return wording_problems()
```

In `main`, right after the leak-guard block (:556-561) and before `env = load_env(a.env)`:

```python
    if a.apply:
        problems = wording_check()
        if problems:
            print("WORDING CHECK FAILED: nothing was changed. Fix the source in REX, export and sync again:\n"
                  + "\n".join(problems[:50]), file=sys.stderr)
            return 1
```

`wording.yml`: add `- "local/viewer/wording_scan.py"` to the `paths:` list.

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_deploy_wp.py tests/test_no_client_city_wording.py -q`
Expected: all pass. The wording test still scans the real `content/` and must still pass.

- [ ] **Step 5: Check the real gate without deploying**

Run: `cd local && python -c "import sys; sys.path.insert(0,'wordpress'); import deploy_wp; print(len(deploy_wp.wording_check()))"`
Expected: `0`. Do NOT run `deploy_wp.py --apply` as part of this task.

- [ ] **Step 6: Commit**

```bash
git add local/viewer/wording_scan.py local/tests/test_no_client_city_wording.py local/wordpress/deploy_wp.py \
        local/tests/test_deploy_wp.py .github/workflows/wording.yml
git commit -m "deploy_wp --apply refuses while the client-wording check fails; the scan moves to wording_scan.py"
```

---

## Order and verification

The tasks are independent. Run them as 3 → 1 → 2, smallest risk first. After all three:
- run `cd local && python -m pytest tests -q --ignore=tests/test_no_client_city_wording.py`, which is what CI's `ci`
  job runs;
- run `python -m pytest tests/test_no_client_city_wording.py -q`;
- run `node --test tests/js`;
- push on a branch and confirm `ci` and `wording` pass.

## Decisions for the user (asked before the task that needs them)

- Task 1: the stamp is on the full site only. Should the public lite (WordPress) site show it too?
- Task 2: should the page also go on WordPress (counts only)? And should a REX ID-level report (processes and steps
  added, removed or renamed) replace the file-level one later? That needs REX's manifest `ids` key from the REX plan,
  Task 2.
