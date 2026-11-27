# Lite Site and WordPress REX Hub Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lite copy of the read-only REX site (no ArchiMate, no Visio) and a WordPress plugin, `rex-hub`, that renders its views natively inside WordPress pages, then deploy both to the WordPress host.

**Architecture:** The existing exporter (`local/viewer/export_static.py`) gains a `lite` profile. With that profile it also stages a WordPress plugin in `dist/rex-hub/`. The plugin holds:
- PHP from `wordpress/rex-hub/`;
- the site's scripts;
- a scoped copy of the site's CSS;
- one HTML body fragment per view.

The plugin's `[rex_hub view="..."]` shortcode prints a fragment and loads the view's scripts. A `window.REX_CONFIG` object tells the scripts where the data lives (`wp-content/uploads/rex-hub/`) and which WordPress page holds each view. A deploy script copies the plugin and data by SFTP and uses the REST API to activate the plugin, create the pages and save the settings.

**Tech Stack:** Python 3.11 (unittest), plain browser JavaScript (tested with `node --test`, Node 26), PHP 7.4+ WordPress plugin (linted with `docker run php:8.2-cli php -l`), Docker Compose for a local WordPress, `paramiko` for SFTP, `urllib` for the WordPress REST API.

Spec: `server/docs/superpowers/specs/2026-11-04-wordpress-lite-hub-design.md`.

## Global Constraints

- The lite build keeps guide PDFs (`pdf/`) and training files, including StepGuide PDFs. It leaves out only ArchiMate XML (`*_archimate.xml`) and Visio (`*_process_flows.vsdx`).
- Command: `python local/viewer/export_static.py --out dist/web-lite --profile lite`. The IIS build (`--out dist/web`, no profile) must keep the same files and behave the same as before. Its only content changes are the edited scripts (Tasks 3-4), which return their inputs unchanged when there is no `REX_CONFIG`.
- The host allows 8 GB. The lite build is expected to be about 3.2 GB.
- With no `window.REX_CONFIG`, every JavaScript helper returns its input unchanged, so the IIS site behaves as it does today.
- Views: `home, processes, process, capabilities, roles, training, tiles, help, about`. `bp.html` is not a WordPress view.
- Admin mode is not part of WordPress: `admin.js`, `admin-config.js` and `admin.css` are never enqueued.
- WordPress credentials live in `.env.local`, which is git-ignored (`.gitignore:49`). Never print, log or commit their values. Keys: `WP_SITE_URL`, `WP_ADMIN_USERNAME`, `WP_ADMIN_PASSWORD`, `WP_APPLICATION_PASSWORD`. SFTP needs these extra keys, which the user adds: `WP_SFTP_HOST`, `WP_SFTP_PORT`, `WP_SFTP_USERNAME`, plus `WP_SFTP_PASSWORD` or `WP_SFTP_KEY_FILE`, and `WP_SFTP_WP_ROOT` (the WordPress folder on the server, for example `/var/www/html`).
- The plugin needs `manage_options` for settings and uses nonces through the Settings API. Escape all output (`esc_attr`, `esc_url`, `esc_html`, `wp_json_encode`).
- Prerequisite: the city-name cleanup (a separate task in this session) runs before Task 9 builds the real site.
- Run Python tests from the repository root: `python -m pytest local/tests/<file> -q`.
- Commit only the files each task names (`git add <files>`, then `git commit -- <files>`). The working tree has unrelated staged deletions that must not be swept in. End every commit message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## File Structure

| File | Responsibility |
|---|---|
| `local/viewer/export_static.py` (modify) | `vsdx` value for `--without`, `PROFILES`, `--profile`, a call to plugin staging |
| `local/viewer/export_checks.py` (modify) | `check_left_out()` |
| `local/viewer/wp_views.py` (create) | Turns page templates into body fragments plus a manifest, and scopes the CSS |
| `local/viewer/wp_package.py` (create) | Stages `dist/rex-hub/` from `wordpress/rex-hub/` and the build, and writes `dist/rex-hub.zip` |
| `local/viewer/web/static/data.js` (modify) | `rexConfig` (`file`, `link`, `page`, `cookiePath`), base prefix on fetches and file links |
| `local/viewer/web/static/{app,bp,capabilities,home,roles,site,tiles,training}.js` (modify) | Page links through `rexConfig.link`, page detection through `rexConfig.page` |
| `local/viewer/static/overview.js` | No change: it gets its hrefs from callers |
| `wordpress/rex-hub/rex-hub.php` (create) | Plugin header, shortcode, asset loading, `REX_CONFIG`, embed template |
| `wordpress/rex-hub/includes/settings.php` (create) | Settings page and settings registered for REST |
| `wordpress/rex-hub/templates/embed.php` (create) | Bare page (no theme chrome) for `?embed=1` frames |
| `wordpress/rex-hub/readme.txt` (create) | Install and upload instructions |
| `wordpress/dev/docker-compose.yml` (create) | Local WordPress for smoke tests |
| `local/wordpress/deploy_wp.py` (create) | Reads `.env.local`, syncs files by SFTP, REST calls for activation, pages and settings |
| `local/tests/test_viewer_lite.py` (create) | Tests for the lite profile and `check_left_out` |
| `local/tests/test_wp_views.py` (create) | Tests for fragments, manifest and CSS scoping |
| `local/tests/test_wp_package.py` (create) | Tests for plugin staging and the zip |
| `local/tests/test_deploy_wp.py` (create) | Tests for the deploy script with fake SFTP and HTTP |
| `local/tests/js/data_config.test.mjs` (create) | Node tests for `rexConfig` |
| `local/tests/js/no_page_literals.test.mjs` (create) | Guard against hard-coded page links coming back |

---

### Task 1: Lite profile in the exporter

**Files:**
- Modify: `local/viewer/export_static.py`, which includes `copy_module_documents` (line 132) and `main` (lines 714-724, 755-756)
- Modify: `local/viewer/export_checks.py` (add a function after `check_source_urls`, line 152)
- Test: `local/tests/test_viewer_lite.py`

**Interfaces:**
- Produces: `exporter.PROFILES: dict[str, frozenset]`, where `PROFILES["lite"] == frozenset({"archimate", "vsdx"})`. Also `checks.check_left_out(site: Path, without: frozenset) -> list[str]`, and `build_site(..., without=...)` honours `"vsdx"`.

- [ ] **Step 1: Write the failing tests**

Create `local/tests/test_viewer_lite.py`:

```python
"""Tests for the lite site profile (export_static.py --profile lite)."""
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(TESTS.parent / "viewer"))

import export_checks as checks  # noqa: E402
import export_static as exporter  # noqa: E402
from test_viewer_static import StubIndex, make_output, write  # noqa: E402

DRAFT = lambda title, text: ("<html><head><title>t</title></head><body>" + text + "</body></html>").encode()


class LiteProfileTests(unittest.TestCase):
    def build(self, without=frozenset()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        make_output(base / "output")
        write(base / "output/by_application/ORACLE/ERP/TST/ERP_TST_process_flows.vsdx", b"vsdx", binary=True)
        write(base / "pdfs" / "guide.pdf", b"%PDF", binary=True)
        out = base / "site"
        out.mkdir()
        exporter.build_site(StubIndex(), out, base / "output", base / "pdfs", DRAFT, without=without)
        return out

    def test_lite_profile_is_archimate_and_visio(self):
        self.assertEqual(exporter.PROFILES["lite"], frozenset({"archimate", "vsdx"}))

    def test_lite_leaves_out_archimate_and_visio_and_keeps_pdfs(self):
        out = self.build(exporter.PROFILES["lite"])
        self.assertFalse(list(out.rglob("*.vsdx")))
        self.assertFalse(list(out.rglob("*_archimate.xml")))
        self.assertTrue((out / "pdf" / "guide.pdf").is_file())
        self.assertTrue(list(out.rglob("Quick_Guide.pdf")))
        self.assertTrue(list(out.rglob("*.bpmn")))
        self.assertEqual(checks.check_links(out), [])

    def test_full_build_still_publishes_visio(self):
        out = self.build()
        self.assertTrue(list(out.rglob("ERP_TST_process_flows.vsdx")))


class CheckLeftOutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)

    def test_reports_visio_and_archimate_that_should_be_left_out(self):
        write(self.site / "output/published/ORACLE/TST/ERP_TST_process_flows.vsdx", "x")
        write(self.site / "output/published/ORACLE/TST/archimate/ORACLE_ERP_TST_archimate.xml", "x")
        text = "\n".join(checks.check_left_out(self.site, frozenset({"vsdx", "archimate"})))
        self.assertIn("ERP_TST_process_flows.vsdx", text)
        self.assertIn("ORACLE_ERP_TST_archimate.xml", text)

    def test_nothing_reported_when_kept(self):
        write(self.site / "output/published/ORACLE/TST/ERP_TST_process_flows.vsdx", "x")
        self.assertEqual(checks.check_left_out(self.site, frozenset()), [])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest local/tests/test_viewer_lite.py -q`
Expected: FAIL with `AttributeError: module 'export_static' has no attribute 'PROFILES'` and `module 'export_checks' has no attribute 'check_left_out'`.

- [ ] **Step 3: Implement**

In `local/viewer/export_checks.py`, after `check_source_urls`:

```python
# Files a --without value leaves out of the site: (value, glob pattern).
LEFT_OUT = (("vsdx", "*.vsdx"), ("archimate", "*_archimate.xml"))


def check_left_out(site: Path, without: frozenset) -> list:
    """Files of a kind the build was told to leave out (--without vsdx, archimate) must not be in the site."""
    problems = []
    for value, pattern in LEFT_OUT:
        if value in without:
            for path in sorted(site.rglob(pattern)):
                problems.append(f"left out by --without {value} but published: {path.relative_to(site).as_posix()}")
    return problems
```

In `local/viewer/export_static.py`, after `FIT_GAP = ...` (line 61):

```python
# Named sets of --without values. lite: the WordPress site, with the ArchiMate model and Visio files left out.
PROFILES = {"lite": frozenset({"archimate", "vsdx"})}
```

In `copy_module_documents`, replace the `elif ROOT_DOCS.search(src.name):` branch header so Visio can be skipped:

```python
        elif ROOT_DOCS.search(src.name):
            if src.suffix.lower() == ".vsdx" and "vsdx" in without:
                continue
            if src.suffix.lower() == ".md":
```

(The rest of the branch is unchanged.)

In `build_site`, after `problems += checks.check_source_urls(out)`:

```python
    problems += checks.check_left_out(out, without)
```

In `main`, add the argument after `--without`, and update the help text of `--without`:

```python
    ap.add_argument("--without", default="", help="comma list to leave out and shrink the site: pdf (guide PDFs), "
                    "archimate, vsdx (Visio process flows), bpmn, preview")
    ap.add_argument("--profile", choices=sorted(PROFILES), help="lite: leave out ArchiMate and Visio and stage the WordPress "
                    "plugin in dist/rex-hub (see wordpress/rex-hub/readme.txt)")
```

Then replace the `without=` expression in the `build_site` call (lines 755-756):

```python
        without = frozenset(x.strip() for x in a.without.split(',') if x.strip()) | PROFILES.get(a.profile or "", frozenset())
        summary = build_site(server.INDEX, scratch, server.OUTPUT, server.PDFS, server.draft_page, strict=a.strict, docs_root=REPO / "docs",
                              without=without)
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `python -m pytest local/tests/test_viewer_lite.py local/tests/test_viewer_static.py -q`
Expected: all pass. `test_site_matches_the_full_viewer` is skipped unless `REX_PARITY=1`.

- [ ] **Step 5: Commit**

```bash
git add local/viewer/export_static.py local/viewer/export_checks.py local/tests/test_viewer_lite.py
git commit -m "Add lite profile to the static exporter (no ArchiMate, no Visio)" -- local/viewer/export_static.py local/viewer/export_checks.py local/tests/test_viewer_lite.py
```

---

### Task 2: WordPress view fragments, manifest and scoped CSS

**Files:**
- Create: `local/viewer/wp_views.py`
- Test: `local/tests/test_wp_views.py`

**Interfaces:**
- Consumes: `export_static.WEB`, `export_static.VIEW_SWITCH` and `export_static.HERE`. These are module constants; import them inside the functions to avoid a circular import.
- Produces:
  - `wp_views.VIEWS: dict[str, str]`, mapping each view to its template file name, such as `{"home": "index.html", ...}`.
  - `wp_views.SKIP_ASSETS: set[str]`.
  - `wp_views.fragment(template_text: str) -> tuple[str, list[str], list[str]]`, returning the body HTML, script file names and stylesheet file names.
  - `wp_views.scope_css(css: str) -> str`.
  - `wp_views.write_views(dest: Path, build_id: str) -> dict`. It writes `dest/views/<view>.html` and `dest/views/manifest.json`, and returns the manifest.
  - Manifest shape: `{"build": "<id>", "views": {"<view>": {"scripts": ["data.js", ...], "styles": ["rex-hub.css"], "mermaid": true|false}}}`.

- [ ] **Step 1: Write the failing tests**

Create `local/tests/test_wp_views.py`:

```python
"""Tests for the WordPress view fragments (local/viewer/wp_views.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

import wp_views  # noqa: E402

PAGE = """<!DOCTYPE html>
<html lang="en" class="single">
<head>
  <link rel="stylesheet" href="static/app.css">
  <link rel="stylesheet" href="static/admin.css">
  <script>window.REX_BUILD = "{{BUILD}}";</script>
</head>
<body>
  <a class="skip" href="#detail">Skip</a>
  <header>
    {{NAV:Processes}}
    <div class="tools">{{VIEWSWITCH}}<input id="search"></div>
  </header>
  <main id="detail"></main>
  {{FOOTER}}
  <script src="static/mermaid.min.js"></script>
  <script src="static/data.js"></script>
  <script src="static/admin.js"></script>
  <script src="static/app.js"></script>
</body>
</html>
"""


class FragmentTests(unittest.TestCase):
    def test_fragment_keeps_body_tools_and_drops_page_chrome(self):
        html, scripts, styles = wp_views.fragment(PAGE)
        self.assertIn('id="search"', html)
        self.assertIn('data-view="list"', html)          # VIEWSWITCH expanded
        self.assertIn('<main id="detail">', html)
        for gone in ("<html", "<head", "<body", "{{", "<script", "nav class=\"pages\"", "confidential"):
            self.assertNotIn(gone, html)
        self.assertEqual(scripts, ["mermaid.min.js", "data.js", "app.js"])   # admin.js skipped
        self.assertEqual(styles, ["app.css"])                                # admin.css skipped

    def test_every_view_has_a_template(self):
        from export_static import WEB
        for view, name in wp_views.VIEWS.items():
            self.assertTrue((WEB / name).is_file(), f"{view}: {name}")
        self.assertNotIn("bp", wp_views.VIEWS)

    def test_write_views_writes_fragments_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = wp_views.write_views(Path(tmp), "20261104-1200-abc1234")
            on_disk = json.loads((Path(tmp) / "views" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest, on_disk)
            self.assertEqual(manifest["build"], "20261104-1200-abc1234")
            self.assertEqual(set(manifest["views"]), set(wp_views.VIEWS))
            for view, entry in manifest["views"].items():
                text = (Path(tmp) / "views" / f"{view}.html").read_text(encoding="utf-8")
                self.assertNotIn("{{", text, view)
                self.assertIn("data.js", entry["scripts"], view)
                self.assertEqual(entry["styles"], ["rex-hub.css"], view)
                self.assertEqual(entry["mermaid"], "mermaid.min.js" in entry["scripts"], view)
            self.assertTrue((Path(tmp) / "assets" / "css" / "rex-hub.css").is_file())


class ScopeCssTests(unittest.TestCase):
    def test_root_html_and_body_become_the_container(self):
        out = wp_views.scope_css(":root { --x: 1px; }\nhtml { margin: 0; }\nbody { font-family: Segoe UI; padding: 1rem; }")
        self.assertIn(".rex-hub { --x: 1px; }", out)
        self.assertIn(".rex-hub { margin: 0; }", out)
        self.assertIn(".rex-hub { padding: 1rem; }", out)      # the body font is dropped so the theme's font applies
        self.assertNotIn("Segoe", out)

    def test_other_selectors_are_prefixed_and_page_classes_stay_outside(self):
        out = wp_views.scope_css(".tree a, #detail { color: red; }\n.single #tree { display: none; }\n.embed body > header { display: none; }")
        self.assertIn(".rex-hub .tree a, .rex-hub #detail { color: red; }", out)
        self.assertIn(".single .rex-hub #tree { display: none; }", out)
        self.assertIn(".embed .rex-hub > header { display: none; }", out)

    def test_media_blocks_are_scoped_and_dark_theme_rules_dropped(self):
        css = ("@media (max-width: 700px) { .layout { display: block; } }\n"
               "[data-theme=\"dark\"] .x { color: white; }\n"
               "@media (prefers-color-scheme: dark) { .y { color: white; } }\n"
               "@keyframes spin { from { transform: rotate(0); } to { transform: rotate(1turn); } }")
        out = wp_views.scope_css(css)
        self.assertIn("@media (max-width: 700px) { .rex-hub .layout { display: block; } }", out)
        self.assertNotIn("data-theme", out)
        self.assertNotIn("prefers-color-scheme", out)
        self.assertIn("@keyframes spin { from { transform: rotate(0); } to { transform: rotate(1turn); } }", out)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest local/tests/test_wp_views.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'wp_views'`.

- [ ] **Step 3: Implement `local/viewer/wp_views.py`**

```python
"""WordPress view fragments for the REX Hub plugin.

Each read-only page template (local/viewer/web/*.html) becomes a body fragment with no <html>, <head>, page menu, footer or
<script> tags. The plugin prints a fragment inside a WordPress page and enqueues the scripts listed for it in
views/manifest.json. The site's stylesheets are joined into one file scoped under .rex-hub, so they style only the hub and
the theme supplies the page around it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

# View name (used in [rex_hub view="..."]) -> page template. bp.html is not linked from the menu and is not a view.
VIEWS = {"home": "index.html", "processes": "processes.html", "process": "process.html", "capabilities": "capabilities.html",
         "roles": "roles.html", "training": "training.html", "tiles": "tiles.html", "help": "help.html", "about": "about.html"}
# Admin mode is not part of WordPress.
SKIP_ASSETS = {"admin.js", "admin-config.js", "admin.css"}
# Classes the pages put on <html>; in WordPress data.js puts them on <html> too, so they stay outside the container.
PAGE_CLASSES = ("single", "embed")
SCOPE = ".rex-hub"

_SCRIPT = re.compile(r'<script\b[^>]*\bsrc="static/([\w.-]+\.js)"[^>]*>\s*</script>\s*', re.I)
_INLINE_SCRIPT = re.compile(r"<script\b(?![^>]*\bsrc=)[^>]*>.*?</script>\s*", re.I | re.S)
_STYLE = re.compile(r'<link\b[^>]*rel="stylesheet"[^>]*href="static/([\w.-]+\.css)"[^>]*>', re.I)
_BODY = re.compile(r"<body\b[^>]*>(.*)</body>", re.I | re.S)


def fragment(template_text: str) -> tuple[str, list, list]:
    """(body HTML, script names, stylesheet names) of one page template, in page order, without the admin assets."""
    from export_static import VIEW_SWITCH
    styles = [s for s in _STYLE.findall(template_text) if s not in SKIP_ASSETS]
    match = _BODY.search(template_text)
    body = match.group(1) if match else ""
    scripts = [s for s in _SCRIPT.findall(body) if s not in SKIP_ASSETS]
    body = _SCRIPT.sub("", body)
    body = _INLINE_SCRIPT.sub("", body)
    body = re.sub(r"\{\{NAV:\w+\}\}", "", body)
    body = body.replace("{{VIEWSWITCH}}", VIEW_SWITCH).replace("{{FOOTER}}", "")
    body = re.sub(r"\{\{(BUILD|DATE)\}\}", "", body)
    return body.strip() + "\n", scripts, styles


def _scope_selector(selector: str) -> str:
    s = selector.strip()
    lead = ""
    m = re.match(r"^((?:\.(?:%s))+)\s+" % "|".join(PAGE_CLASSES), s)
    if m:
        lead, s = m.group(1) + " ", s[m.end():]
    if re.match(r"^(:root|html|body)\b", s):
        s = SCOPE + re.sub(r"^(:root|html|body)", "", s)
    else:
        s = f"{SCOPE} {s}"
    return lead + s


def _drop_body_font(selector_out: str, block: str) -> str:
    if selector_out.strip() != SCOPE:
        return block
    return re.sub(r"\s*font-family\s*:[^;}]*;?", "", block)


def _blocks(css: str):
    """Top-level (prelude, body) pairs of a stylesheet; body is the text between the matching braces."""
    i, n = 0, len(css)
    while i < n:
        start = css.find("{", i)
        if start < 0:
            return
        depth, j = 1, start + 1
        while j < n and depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        yield css[i:start].strip(), css[start + 1:j - 1]
        i = j


def scope_css(css: str) -> str:
    """Scope a stylesheet under .rex-hub: prefix selectors, map :root/html/body to the container, keep page classes outside,
    drop dark-theme rules and the body font, scope inside @media, pass @keyframes and @font-face through."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for prelude, body in _blocks(css):
        if not prelude:
            continue
        if prelude.startswith("@"):
            if "prefers-color-scheme" in prelude:
                continue
            if prelude.startswith("@media") or prelude.startswith("@supports"):
                out.append(f"{prelude} {{ {scope_css(body).strip()} }}")
            else:
                out.append(f"{prelude} {{ {' '.join(body.split())} }}")
            continue
        if "data-theme" in prelude:
            continue
        selector = ", ".join(_scope_selector(s) for s in prelude.split(","))
        decls = " ".join(_drop_body_font(selector, body).split())
        out.append(f"{selector} {{ {decls} }}")
    return "\n".join(out) + "\n"


def write_views(dest: Path, build_id: str) -> dict:
    """Write dest/views/<view>.html, dest/views/manifest.json and dest/assets/css/rex-hub.css. Returns the manifest."""
    from export_static import HERE, WEB
    views_dir = dest / "views"
    views_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"build": build_id, "views": {}}
    css_names: list = []
    for view, name in VIEWS.items():
        html, scripts, styles = fragment((WEB / name).read_text(encoding="utf-8"))
        (views_dir / f"{view}.html").write_text(html, encoding="utf-8")
        manifest["views"][view] = {"scripts": scripts, "styles": ["rex-hub.css"], "mermaid": "mermaid.min.js" in scripts}
        css_names += [s for s in styles if s not in css_names]
    # The site's app.css already has readonly.css and overview.css appended at export (copy_site_assets); do the same here.
    parts = []
    for css_name in css_names:
        parts.append((WEB / "static" / css_name).read_text(encoding="utf-8"))
        if css_name == "app.css":
            parts.append((WEB / "readonly.css").read_text(encoding="utf-8"))
            parts.append((HERE / "static" / "overview.css").read_text(encoding="utf-8"))
    css_dir = dest / "assets" / "css"
    css_dir.mkdir(parents=True, exist_ok=True)
    (css_dir / "rex-hub.css").write_text(scope_css("\n".join(parts)), encoding="utf-8")
    (views_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `python -m pytest local/tests/test_wp_views.py -q`
Expected: all pass. If `test_fragment_keeps_body_tools_and_drops_page_chrome` fails on `confidential`, the footer placeholder was not removed; check the `{{FOOTER}}` replace.

- [ ] **Step 5: Commit**

```bash
git add local/viewer/wp_views.py local/tests/test_wp_views.py
git commit -m "Add WordPress view fragments, manifest and scoped CSS" -- local/viewer/wp_views.py local/tests/test_wp_views.py
```

---

### Task 3: `rexConfig` in data.js

**Files:**
- Modify: `local/viewer/web/static/data.js` (top of the file; `getJson` fetch at line 7; `encodePath` at line 90; `sitePath` at line 160)
- Test: `local/tests/js/data_config.test.mjs`

**Interfaces:**
- Produces a global `rexConfig` with these members:
  - `on: boolean`
  - `file(path: string) -> string`: puts `REX_CONFIG.base` before a relative site path
  - `link(href: string) -> string`: turns `page.html[?query][#hash]` into the WordPress page URL
  - `page() -> string`: the static file name of the current view, such as `"process.html"`
  - `cookiePath() -> string|null`
- Also: when `REX_CONFIG.view === "process"`, data.js adds class `single` to `<html>`, and adds class `embed` when the URL has `embed=1`.
- `REX_CONFIG` shape (set by the plugin in Task 5): `{base: "https://site/wp-content/uploads/rex-hub/", pages: {"<view>": "<absolute page URL>"}, cookiePath: "/", view: "<view>", build: "<build id>"}`.

- [ ] **Step 1: Write the failing test**

Create `local/tests/js/data_config.test.mjs`:

```js
// node --test local/tests/js
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../../viewer/web/static/data.js", import.meta.url), "utf8");

function load(config, { pathname = "/web/process.html", search = "" } = {}) {
  const classes = new Set();
  const context = {
    window: config ? { REX_CONFIG: config } : {},
    location: { pathname, search, hash: "", protocol: "https:", href: "https://x" + pathname },
    document: { cookie: "", documentElement: { classList: { add: (c) => classes.add(c), contains: (c) => classes.has(c) } } },
    localStorage: { getItem: () => null, setItem() {} },
    fetch: async (url) => { context.fetched.push(url); return { ok: true, json: async () => ({}) }; },
    fetched: [],
    CustomEvent: class {},
  };
  vm.createContext(context);
  const api = vm.runInContext(source + "\n;({ rexConfig, rexData });", context);
  return { ...api, context, classes };
}

const WP = {
  base: "https://wp.example/wp-content/uploads/rex-hub",
  pages: { process: "https://wp.example/hub/process/", processes: "https://wp.example/?page_id=7", home: "https://wp.example/hub/" },
  cookiePath: "/hub/", view: "process", build: "b1",
};

test("without REX_CONFIG every helper returns its input", () => {
  const { rexConfig, rexData } = load(null);
  assert.equal(rexConfig.on, false);
  assert.equal(rexConfig.file("data/tree.json"), "data/tree.json");
  assert.equal(rexConfig.link("process.html#A-1"), "process.html#A-1");
  assert.equal(rexConfig.page(), "process.html");
  assert.equal(rexConfig.cookiePath(), null);
  assert.equal(rexData.encodePath("output/published/A B/x.pdf"), "output/published/A%20B/x.pdf");
});

test("file puts the data base before relative site paths only", () => {
  const { rexConfig, rexData } = load(WP);
  assert.equal(rexConfig.file("data/tree.json"), "https://wp.example/wp-content/uploads/rex-hub/data/tree.json");
  assert.equal(rexConfig.file("pdf/g.pdf#page=4"), "https://wp.example/wp-content/uploads/rex-hub/pdf/g.pdf#page=4");
  assert.equal(rexConfig.file("https://docs.oracle.com/x"), "https://docs.oracle.com/x");
  assert.equal(rexConfig.file("#top"), "#top");
  assert.equal(rexData.encodePath("output/published/A B/x.pdf"),
    "https://wp.example/wp-content/uploads/rex-hub/output/published/A%20B/x.pdf");
});

test("link maps page files to the WordPress page of the view", () => {
  const { rexConfig } = load(WP);
  assert.equal(rexConfig.link("process.html#A-1"), "https://wp.example/hub/process/#A-1");
  assert.equal(rexConfig.link("index.html"), "https://wp.example/hub/");
  assert.equal(rexConfig.link("processes.html?embed=1#A-1"), "https://wp.example/?page_id=7&embed=1#A-1");
  assert.equal(rexConfig.link("roles.html#x"), "roles.html#x");          // no page set for roles: unchanged
  assert.equal(rexConfig.link("#local"), "#local");
});

test("page and html classes follow the view", () => {
  const { rexConfig, classes } = load(WP, { search: "?embed=1" });
  assert.equal(rexConfig.page(), "process.html");
  assert.equal(rexConfig.cookiePath(), "/hub/");
  assert.ok(classes.has("single"));
  assert.ok(classes.has("embed"));
  assert.equal(load({ ...WP, view: "home" }).rexConfig.page(), "index.html");
});

test("data fetches go to the data base", async () => {
  const { rexData, context } = load(WP);
  await rexData.home();
  assert.equal(context.fetched[0], "https://wp.example/wp-content/uploads/rex-hub/data/home.json?v=b1");
});
```

- [ ] **Step 2: Run the test and confirm it fails**

Run: `node --test local/tests/js`
Expected: FAIL with `ReferenceError: rexConfig is not defined`.

- [ ] **Step 3: Implement**

At the very top of `local/viewer/web/static/data.js`, before `const rexData`, insert:

```js
// WordPress embedding (the REX Hub plugin). The plugin sets window.REX_CONFIG = {base, pages, cookiePath, view, build} before
// these scripts. Without it every helper returns its input, so the static site works exactly as before.
const rexConfig = (() => {
  const c = window.REX_CONFIG || null;
  if (c && c.build && !window.REX_BUILD) window.REX_BUILD = c.build;
  const viewOf = (file) => (file === "index.html" ? "home" : file.replace(/\.html$/, ""));
  if (c) {
    if (c.view === "process") document.documentElement.classList.add("single");
    if (/[?&]embed=1/.test(location.search)) document.documentElement.classList.add("embed");
  }
  return {
    on: !!c,
    // A site file (data/..., output/published/..., pdf/...) as a URL under the data folder. Web addresses, absolute
    // paths and in-page anchors are returned as they are.
    file(path) {
      path = String(path);
      if (!c || /^([a-z][a-z0-9+.-]*:|\/|#)/i.test(path)) return path;
      return String(c.base).replace(/\/?$/, "/") + path;
    },
    // A page link such as "process.html#ID" or "processes.html?embed=1#ID" as the WordPress page that holds that view.
    link(href) {
      href = String(href);
      if (!c) return href;
      const m = /^([\w-]+\.html)([?#].*)?$/.exec(href);
      const page = m && c.pages && c.pages[viewOf(m[1])];
      if (!page) return href;
      let rest = m[2] || "";
      if (rest.startsWith("?") && page.includes("?")) rest = "&" + rest.slice(1);
      return page + rest;
    },
    // The page being shown as its static file name ("process.html"), for code that branches on the page.
    page() {
      if (c) return c.view === "home" ? "index.html" : c.view + ".html";
      return location.pathname.split("/").pop() || "index.html";
    },
    cookiePath: () => (c && c.cookiePath) || null,
  };
})();

```

In `getJson`, change the fetch line:

```js
      const pending = fetch(rexConfig.file(path) + version).then((res) => {
```

Change `encodePath` (line 90):

```js
    encodePath: (path) => rexConfig.file(String(path).split("/").map(encodeURIComponent).join("/")),
```

Change `sitePath` in `rexStore` (line 160):

```js
  const sitePath = () => rexConfig.cookiePath() || location.pathname.replace(/[^/]*$/, "") || "/";
```

`version` is read when `rexData` is created, which happens after `rexConfig` has set `REX_BUILD`, so its order is right.

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `node --test local/tests/js`
Expected: 5 tests pass.

Run: `python -m pytest local/tests/test_viewer_static.py -q`
Expected: pass (the build copies data.js, and no Python test depends on its contents).

- [ ] **Step 5: Commit**

```bash
git add local/viewer/web/static/data.js local/tests/js/data_config.test.mjs
git commit -m "Add rexConfig to data.js for WordPress embedding" -- local/viewer/web/static/data.js local/tests/js/data_config.test.mjs
```

---

### Task 4: Route every page link and page check through rexConfig

**Files:**
- Modify (line numbers as of commit `ff88370`; find each by its text):
  - `local/viewer/web/static/app.js`: lines 124, 690, 712, 747, 772, 773-774
  - `local/viewer/web/static/bp.js`: lines 186, 496
  - `local/viewer/web/static/capabilities.js`: lines 244, 317, 336
  - `local/viewer/web/static/home.js`: line 209, plus the `lastPage` link (find `lastPage`)
  - `local/viewer/web/static/roles.js`: lines 362, 400
  - `local/viewer/web/static/site.js`: lines 42, 45, 71, 76, 84, 85, 99, 148
  - `local/viewer/web/static/tiles.js`: lines 128, 230
  - `local/viewer/web/static/training.js`: lines 255, 317
- Test: `local/tests/js/no_page_literals.test.mjs`

**Interfaces:**
- Consumes: `rexConfig.link`, `rexConfig.page`, `rexConfig.file` from Task 3.

- [ ] **Step 1: Write the failing guard test**

Create `local/tests/js/no_page_literals.test.mjs`:

```js
// Every page link in the site's scripts goes through rexConfig.link, so WordPress pages get the right address.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const FILES = ["app", "bp", "capabilities", "home", "roles", "site", "tiles", "training"];
// A quoted page file name ("process.html" or "process.html#..."/"?..."), outside a comment.
const LITERAL = /["'`](index|processes|process|capabilities|roles|training|tiles|help|about|bp)\.html[#?"'`]/;

test("no page file name is used as a link without rexConfig.link", () => {
  const offenders = [];
  for (const name of FILES) {
    const lines = readFileSync(new URL(`../../viewer/web/static/${name}.js`, import.meta.url), "utf8").split("\n");
    lines.forEach((line, i) => {
      const code = line.replace(/\/\/.*$/, "");
      if (LITERAL.test(code) && !/rexConfig\.(link|page)\(|=== ?["']|!== ?["']|page === |page !== /.test(code)) {
        offenders.push(`${name}.js:${i + 1}: ${line.trim()}`);
      }
    });
  }
  assert.deepEqual(offenders, []);
});
```

- [ ] **Step 2: Run the test and confirm it fails**

Run: `node --test local/tests/js/no_page_literals.test.mjs`
Expected: FAIL, listing the lines from the Files list above.

- [ ] **Step 3: Make the edits**

Each edit wraps a page link in `rexConfig.link(...)` or swaps the page check to `rexConfig.page()`.

`app.js`:
```js
// line 124
  return rexConfig.link(document.documentElement.classList.contains("single") ? "process.html" : "processes.html");
// line 690
      trainingPageHref: (id) => rexConfig.link("training.html#" + encodeURIComponent(id)),
// line 712 (only the 4th argument changes)
    trainingBox.replaceWith(processTrainingSection(proc, found, rexData.encodePath, rexConfig.link("training.html#" + encodeURIComponent(proc.module_id)), wide));
// line 747: the shareable link of a process
  const url = rexConfig.on ? rexConfig.link("process.html#" + encodeURIComponent(proc.id))
    : new URL("process.html#" + encodeURIComponent(proc.id), location.href.replace(/[?#].*$/, "")).href;
// line 772: the guide PDF is a site file
    if (src.pdf_href) li.append(srcLink(rexConfig.file(src.pdf_href), src.page ? `PDF at p. ${src.page}` : "PDF"));
// lines 773-774: a document published inside the site
    if (src.url && src.local) {
      li.append(srcLink(rexConfig.file(src.url), "Open document"));
```

Before editing line 124, read how its return value is used (`grep -n "processPage\|function .*124" app.js`, or the function name around line 122). If callers append `"#" + id`, wrapping the base works because `rexConfig.link("process.html")` returns the page URL with nothing after it. If a caller compares the value to `"process.html"`, change that comparison to `rexConfig.page() === "process.html"`.

`bp.js` and `tiles.js` (the same two kinds of edit):
```js
  if (!place) return rexConfig.link("process.html#" + encodeURIComponent(procId));
    frame.src = rexConfig.link("processes.html?embed=1#" + encodeURIComponent(proc.id));
```

`capabilities.js`:
```js
      p.in_scope ? "In scope" : "Not in scope", null, rexConfig.link("process.html#" + encodeURIComponent(p.id)))));
    link.href = rexConfig.link("process.html#" + encodeURIComponent(p.id));
        subLink.href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));
```

`home.js`:
```js
  return rexConfig.link("process.html#" + encodeURIComponent(id));
```
Also wrap the saved `lastPage` value wherever home.js turns it into an href: `href = rexConfig.link(saved)`.

`roles.js`:
```js
    link.href = rexConfig.link("process.html#" + encodeURIComponent(script.process_id));
    link.href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));
```

`training.js`:
```js
  link.href = rexConfig.link("process.html#" + encodeURIComponent(proc.id));
// line 317: wrap the last argument
      ..., null, rexConfig.link("process.html#" + encodeURIComponent(item.proc.id)) ...
```

`site.js`:
```js
// lines 42 and 99
  const page = rexConfig.page();
// line 45
  const processesHref = () => rexConfig.link(get() === "tiles" ? "tiles.html" : "processes.html");
// line 71
      location.href = rexConfig.link("tiles.html" + (hash ? await tileHash(hash) : ""));
// line 76
      location.href = rexConfig.link("processes.html" + (parts.length >= 5 ? "#" + encodeURIComponent(parts[4]) : ""));
// lines 84-85
    if (page === "processes.html" && get() === "tiles") location.replace(rexConfig.link("tiles.html"));
    if (page === "tiles.html" && get() === "list") location.replace(rexConfig.link("processes.html"));
// line 148
      a.href = rexConfig.link("process.html#" + encodeURIComponent(item.id));
```

In WordPress the menu is the theme's, so `nav.pages a[data-nav='Processes']` in `sync()` matches nothing. That is expected.

- [ ] **Step 4: Run all JS and Python tests**

Run: `node --test local/tests/js`
Expected: all pass.

Run: `python -m pytest local/tests/test_viewer_static.py local/tests/test_viewer_training.py local/tests/test_training_pages_links.py -q`
Expected: pass.

Then smoke-test the IIS build. Run `python local/viewer/export_static.py --out dist/web --ui-only`, open `dist/web/index.html` through the existing local server (the publish-static-site skill describes it) and click Home → a process → Training → back. The behaviour must be unchanged.

- [ ] **Step 5: Commit**

```bash
git add local/viewer/web/static/{app,bp,capabilities,home,roles,site,tiles,training}.js local/tests/js/no_page_literals.test.mjs
git commit -m "Route page links and page checks through rexConfig" -- local/viewer/web/static local/tests/js/no_page_literals.test.mjs
```

---

### Task 5: The WordPress plugin

**Files:**
- Create: `wordpress/rex-hub/rex-hub.php`
- Create: `wordpress/rex-hub/includes/settings.php`
- Create: `wordpress/rex-hub/templates/embed.php`
- Create: `wordpress/rex-hub/readme.txt`
- Create: `wordpress/dev/docker-compose.yml`

**Interfaces:**
- Consumes: at runtime, `views/manifest.json`, `views/<view>.html`, `assets/js/*.js` and `assets/css/rex-hub.css` inside the plugin folder. Task 6 stages them.
- Produces:
  - option `rex_hub_options` = `{base: string, pages: {view: page_id}}`, registered with `show_in_rest`;
  - shortcode `rex_hub`;
  - the `window.REX_CONFIG` shape from Task 3.

- [ ] **Step 1: Write `wordpress/rex-hub/rex-hub.php`**

```php
<?php
/**
 * Plugin Name: REX Hub
 * Description: Business Process Hub views inside WordPress pages. Use [rex_hub view="processes"] (views: home, processes, process, capabilities, roles, training, tiles, help, about). The data is uploaded separately to wp-content/uploads/rex-hub/.
 * Version: 1.0.0
 * Requires PHP: 7.4
 * License: Proprietary
 */

if (!defined('ABSPATH')) {
    exit;
}

define('REX_HUB_DIR', plugin_dir_path(__FILE__));
define('REX_HUB_URL', plugin_dir_url(__FILE__));

require_once REX_HUB_DIR . 'includes/settings.php';

/** The views manifest written by the exporter: {build, views: {view: {scripts, styles, mermaid}}}. */
function rex_hub_manifest() {
    static $manifest = null;
    if ($manifest === null) {
        $path = REX_HUB_DIR . 'views/manifest.json';
        $manifest = is_readable($path) ? json_decode(file_get_contents($path), true) : null;
        if (!is_array($manifest) || empty($manifest['views'])) {
            $manifest = array('build' => '0', 'views' => array());
        }
    }
    return $manifest;
}

/** The view named in the first [rex_hub] shortcode of the current page, or ''. */
function rex_hub_current_view() {
    if (!is_singular()) {
        return '';
    }
    $post = get_post();
    if (!$post || !has_shortcode($post->post_content, 'rex_hub')) {
        return '';
    }
    if (preg_match('/\[rex_hub[^\]]*\bview=["\']?([a-z]+)/', $post->post_content, $m)) {
        return $m[1];
    }
    return '';
}

/** Absolute URL of the page that holds each view, from the settings (page IDs, found automatically when not set). */
function rex_hub_page_urls() {
    $urls = array();
    foreach (rex_hub_options()['pages'] as $view => $page_id) {
        $url = $page_id ? get_permalink((int) $page_id) : '';
        if ($url) {
            $urls[$view] = $url;
        }
    }
    return $urls;
}

function rex_hub_enqueue() {
    $view = rex_hub_current_view();
    $manifest = rex_hub_manifest();
    if ($view === '' || empty($manifest['views'][$view])) {
        return;
    }
    $entry = $manifest['views'][$view];
    $ver = $manifest['build'];
    foreach ($entry['styles'] as $style) {
        wp_enqueue_style('rex-hub-' . sanitize_key($style), REX_HUB_URL . 'assets/css/' . $style, array(), $ver);
    }
    $previous = array();
    foreach ($entry['scripts'] as $script) {
        $handle = 'rex-hub-' . sanitize_key(str_replace('.', '-', $script));
        wp_enqueue_script($handle, REX_HUB_URL . 'assets/js/' . $script, $previous, $ver, true);
        $previous = array($handle);
    }
    $options = rex_hub_options();
    $cookie_path = (string) wp_parse_url(home_url('/'), PHP_URL_PATH);
    $config = array(
        'base' => $options['base'],
        'pages' => rex_hub_page_urls(),
        'cookiePath' => $cookie_path !== '' ? $cookie_path : '/',
        'view' => $view,
        'build' => $ver,
    );
    $first = 'rex-hub-' . sanitize_key(str_replace('.', '-', $entry['scripts'][0]));
    wp_add_inline_script($first, 'window.REX_CONFIG = ' . wp_json_encode($config) . ';', 'before');
}
add_action('wp_enqueue_scripts', 'rex_hub_enqueue');

function rex_hub_shortcode($atts) {
    $atts = shortcode_atts(array('view' => 'home'), $atts, 'rex_hub');
    $view = sanitize_key($atts['view']);
    $manifest = rex_hub_manifest();
    $path = REX_HUB_DIR . 'views/' . $view . '.html';
    if (empty($manifest['views'][$view]) || !is_readable($path)) {
        if (current_user_can('edit_posts')) {
            return '<p class="rex-hub-error">' . esc_html(sprintf('REX Hub: unknown view "%s".', $view)) . '</p>';
        }
        return '';
    }
    // The fragment is produced by the exporter from the site's own page templates; it is trusted plugin content.
    return '<div class="rex-hub" data-view="' . esc_attr($view) . '">' . file_get_contents($path) . '</div>';
}
add_shortcode('rex_hub', 'rex_hub_shortcode');

/** Pages framed by the Tiles view (?embed=1) use a bare template with no theme header, menu or footer. */
function rex_hub_embed_template($template) {
    if (isset($_GET['embed']) && $_GET['embed'] === '1' && rex_hub_current_view() !== '') {
        return REX_HUB_DIR . 'templates/embed.php';
    }
    return $template;
}
add_filter('template_include', 'rex_hub_embed_template');
```

- [ ] **Step 2: Write `wordpress/rex-hub/templates/embed.php`**

```php
<?php
if (!defined('ABSPATH')) {
    exit;
}
?><!DOCTYPE html>
<html <?php language_attributes(); ?> class="embed">
<head>
<meta charset="<?php bloginfo('charset'); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<?php wp_head(); ?>
</head>
<body <?php body_class('rex-hub-embed'); ?>>
<?php
while (have_posts()) {
    the_post();
    echo do_shortcode(get_the_content());
}
wp_footer();
?>
</body>
</html>
```

- [ ] **Step 3: Write `wordpress/rex-hub/includes/settings.php`**

```php
<?php
if (!defined('ABSPATH')) {
    exit;
}

const REX_HUB_VIEWS = array('home', 'processes', 'process', 'capabilities', 'roles', 'training', 'tiles', 'help', 'about');

function rex_hub_default_base() {
    $uploads = wp_upload_dir(null, false);
    return trailingslashit($uploads['baseurl']) . 'rex-hub/';
}

/** {base, pages: {view: page_id}}; pages not set in the settings are found by looking for [rex_hub view="..."]. */
function rex_hub_options() {
    $saved = get_option('rex_hub_options', array());
    $base = !empty($saved['base']) ? $saved['base'] : rex_hub_default_base();
    $pages = isset($saved['pages']) && is_array($saved['pages']) ? $saved['pages'] : array();
    foreach (REX_HUB_VIEWS as $view) {
        if (empty($pages[$view])) {
            $pages[$view] = rex_hub_find_page($view);
        }
    }
    return array('base' => trailingslashit($base), 'pages' => $pages);
}

function rex_hub_find_page($view) {
    static $cache = array();
    if (!array_key_exists($view, $cache)) {
        $found = get_posts(array(
            'post_type' => 'page', 'post_status' => 'publish', 'numberposts' => 1, 'fields' => 'ids',
            's' => '[rex_hub view="' . $view . '"', 'search_columns' => array('post_content'),
        ));
        $cache[$view] = $found ? (int) $found[0] : 0;
    }
    return $cache[$view];
}

function rex_hub_sanitize($input) {
    $clean = array('base' => '', 'pages' => array());
    if (!empty($input['base'])) {
        $url = esc_url_raw(trim($input['base']), array('http', 'https'));
        if ($url) {
            $clean['base'] = trailingslashit($url);
        } else {
            add_settings_error('rex_hub_options', 'rex_hub_base', 'The data base URL must start with http:// or https://.');
        }
    }
    foreach (REX_HUB_VIEWS as $view) {
        $clean['pages'][$view] = isset($input['pages'][$view]) ? absint($input['pages'][$view]) : 0;
    }
    return $clean;
}

function rex_hub_register_settings() {
    register_setting('rex_hub', 'rex_hub_options', array(
        'type' => 'object',
        'sanitize_callback' => 'rex_hub_sanitize',
        'default' => array('base' => '', 'pages' => array()),
        'show_in_rest' => array('schema' => array(
            'type' => 'object',
            'properties' => array(
                'base' => array('type' => 'string'),
                'pages' => array('type' => 'object', 'additionalProperties' => array('type' => 'integer')),
            ),
        )),
    ));
}
add_action('admin_init', 'rex_hub_register_settings');
add_action('rest_api_init', 'rex_hub_register_settings');

function rex_hub_settings_menu() {
    add_options_page('REX Hub', 'REX Hub', 'manage_options', 'rex-hub', 'rex_hub_settings_page');
}
add_action('admin_menu', 'rex_hub_settings_menu');

function rex_hub_settings_page() {
    if (!current_user_can('manage_options')) {
        return;
    }
    $options = rex_hub_options();
    $saved = get_option('rex_hub_options', array());
    ?>
    <div class="wrap">
      <h1>REX Hub</h1>
      <form method="post" action="options.php">
        <?php settings_fields('rex_hub'); ?>
        <table class="form-table" role="presentation">
          <tr>
            <th scope="row"><label for="rex-hub-base">Data base URL</label></th>
            <td>
              <input id="rex-hub-base" class="regular-text" type="url" name="rex_hub_options[base]"
                     value="<?php echo esc_attr(isset($saved['base']) ? $saved['base'] : ''); ?>"
                     placeholder="<?php echo esc_attr(rex_hub_default_base()); ?>">
              <p class="description">The folder that holds data/, output/ and pdf/. Leave empty for the default.</p>
              <p><button type="button" class="button" id="rex-hub-check">Check data</button> <span id="rex-hub-check-result" role="status"></span></p>
            </td>
          </tr>
          <?php foreach (REX_HUB_VIEWS as $view) : ?>
          <tr>
            <th scope="row"><label for="rex-hub-page-<?php echo esc_attr($view); ?>">Page for <?php echo esc_html($view); ?></label></th>
            <td><?php
                wp_dropdown_pages(array(
                    'name' => 'rex_hub_options[pages][' . $view . ']',
                    'id' => 'rex-hub-page-' . $view,
                    'selected' => (int) $options['pages'][$view],
                    'show_option_none' => '(found automatically)',
                    'option_none_value' => '0',
                ));
            ?></td>
          </tr>
          <?php endforeach; ?>
        </table>
        <?php submit_button(); ?>
      </form>
    </div>
    <script>
    document.getElementById("rex-hub-check").addEventListener("click", async () => {
      const out = document.getElementById("rex-hub-check-result");
      const base = (document.getElementById("rex-hub-base").value || <?php echo wp_json_encode($options['base']); ?>).replace(/\/?$/, "/");
      out.textContent = "Checking…";
      try {
        const res = await fetch(base + "data/home.json", { cache: "no-store" });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const home = await res.json();
        out.textContent = "Found. Content as of " + (home.built || "unknown") + ", " + (home.stats ? home.stats.processes : "?") + " processes.";
      } catch (error) {
        out.textContent = "Not found at " + base + "data/home.json (" + error.message + ").";
      }
    });
    </script>
    <?php
}
```

`search_columns` needs WordPress 6.2 or later. On older sites `get_posts` ignores it and searches the title too, which still finds the shortcode in the content.

- [ ] **Step 4: Write `wordpress/rex-hub/readme.txt`**

```text
=== REX Hub ===
Business Process Hub views inside WordPress pages.

Install
1. Copy the rex-hub folder to wp-content/plugins/ (or upload rex-hub.zip under Plugins > Add New > Upload) and activate it.
2. Upload the lite site's data by SFTP to wp-content/uploads/rex-hub/ so that these exist:
   wp-content/uploads/rex-hub/data/home.json, .../data/tree.json, .../output/published/..., .../pdf/...
   (python local/wordpress/deploy_wp.py does steps 1 to 4.)
3. Create one page per view with the shortcode, for example a page "Business Processes" holding [rex_hub view="processes"].
   Views: home, processes, process, capabilities, roles, training, tiles, help, about.
4. Settings > REX Hub: check the data base URL ("Check data") and the page for each view, then save.

Updating
- New data: upload the new lite build over wp-content/uploads/rex-hub/ (deploy_wp.py uploads only changed files).
- New scripts or views: replace the plugin folder with the new dist/rex-hub.
```

- [ ] **Step 5: Write `wordpress/dev/docker-compose.yml`** (local smoke-test WordPress)

```yaml
# Local WordPress for smoke-testing the REX Hub plugin: docker compose -f wordpress/dev/docker-compose.yml up -d
# then open http://localhost:8089 and finish the WordPress install. The staged plugin and lite data are mounted read-only.
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_ROOT_PASSWORD: rexdev
      MARIADB_DATABASE: wordpress
      MARIADB_USER: wordpress
      MARIADB_PASSWORD: rexdev
    volumes: [db:/var/lib/mysql]
  wordpress:
    image: wordpress:6.6-php8.2-apache
    depends_on: [db]
    ports: ["8089:80"]
    environment:
      WORDPRESS_DB_HOST: db
      WORDPRESS_DB_USER: wordpress
      WORDPRESS_DB_PASSWORD: rexdev
      WORDPRESS_DB_NAME: wordpress
    volumes:
      - ../../dist/rex-hub:/var/www/html/wp-content/plugins/rex-hub:ro
      - ../../dist/web-lite:/var/www/html/wp-content/uploads/rex-hub:ro
volumes:
  db:
```

- [ ] **Step 6: Lint the PHP**

Run: `docker run --rm -v "$PWD/wordpress/rex-hub:/p" php:8.2-cli sh -c 'for f in $(find /p -name "*.php"); do php -l "$f" || exit 1; done'`
Expected: `No syntax errors detected` for each of the 3 files.

Run it again with `php:7.4-cli` to confirm the PHP 7.4 floor.
Expected: the same.

- [ ] **Step 7: Commit**

```bash
git add wordpress/rex-hub wordpress/dev/docker-compose.yml
git commit -m "Add REX Hub WordPress plugin and local dev WordPress" -- wordpress
```

---

### Task 6: Stage the plugin and zip it during the lite build

**Files:**
- Create: `local/viewer/wp_package.py`
- Modify: `local/viewer/export_static.py`, in `main` after `replace_site(out, scratch)` (line 771)
- Test: `local/tests/test_wp_package.py`

**Interfaces:**
- Consumes: `wp_views.write_views(dest, build_id)` from Task 2. Also the site's `static/*.js` as built by `copy_site_assets`.
- Produces: `wp_package.stage_plugin(site: Path, dest: Path, build_id: str) -> dict`, which returns the manifest, and `wp_package.write_plugin_zip(dest: Path, target: Path) -> None`.

- [ ] **Step 1: Write the failing test**

Create `local/tests/test_wp_package.py`:

```python
"""Tests for staging the REX Hub plugin (local/viewer/wp_package.py)."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

import wp_package  # noqa: E402
from export_static import WEB  # noqa: E402


class StagePluginTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.site = self.base / "web-lite"
        static = self.site / "static"
        static.mkdir(parents=True)
        for src in (WEB / "static").glob("*.js"):
            (static / src.name).write_text("// " + src.name, encoding="utf-8")
        for name in ("overview.js", "mapzoom.js"):
            (static / name).write_text("// " + name, encoding="utf-8")

    def test_stage_copies_php_views_and_every_enqueued_script(self):
        dest = self.base / "rex-hub"
        manifest = wp_package.stage_plugin(self.site, dest, "b1")
        self.assertTrue((dest / "rex-hub.php").is_file())
        self.assertTrue((dest / "includes" / "settings.php").is_file())
        self.assertTrue((dest / "templates" / "embed.php").is_file())
        self.assertTrue((dest / "assets" / "css" / "rex-hub.css").is_file())
        for view, entry in manifest["views"].items():
            self.assertTrue((dest / "views" / f"{view}.html").is_file(), view)
            for script in entry["scripts"]:
                self.assertTrue((dest / "assets" / "js" / script).is_file(), script)
        self.assertFalse((dest / "assets" / "js" / "admin.js").exists())

    def test_restaging_removes_old_files(self):
        dest = self.base / "rex-hub"
        (dest / "assets" / "js").mkdir(parents=True)
        (dest / "assets" / "js" / "stale.js").write_text("old", encoding="utf-8")
        wp_package.stage_plugin(self.site, dest, "b1")
        self.assertFalse((dest / "assets" / "js" / "stale.js").exists())

    def test_zip_has_a_rex_hub_top_folder(self):
        dest = self.base / "rex-hub"
        wp_package.stage_plugin(self.site, dest, "b1")
        target = self.base / "rex-hub.zip"
        wp_package.write_plugin_zip(dest, target)
        names = zipfile.ZipFile(target).namelist()
        self.assertIn("rex-hub/rex-hub.php", names)
        self.assertIn("rex-hub/views/manifest.json", names)
        self.assertTrue(all(n.startswith("rex-hub/") for n in names))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test and confirm it fails**

Run: `python -m pytest local/tests/test_wp_package.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'wp_package'`.

- [ ] **Step 3: Implement `local/viewer/wp_package.py`**

```python
"""Stage the REX Hub WordPress plugin (dist/rex-hub) from wordpress/rex-hub and a lite site build, and zip it."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import wp_views

REPO = Path(__file__).resolve().parents[2]
PLUGIN_SOURCE = REPO / "wordpress" / "rex-hub"


def stage_plugin(site: Path, dest: Path, build_id: str) -> dict:
    """Replace dest with the plugin: PHP and readme from wordpress/rex-hub, views and scoped CSS from the page templates,
    and the scripts the views use, copied from the built site's static folder. Returns the views manifest."""
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(PLUGIN_SOURCE, dest)
    manifest = wp_views.write_views(dest, build_id)
    js = dest / "assets" / "js"
    js.mkdir(parents=True, exist_ok=True)
    needed = sorted({s for entry in manifest["views"].values() for s in entry["scripts"]})
    missing = [s for s in needed if not (site / "static" / s).is_file()]
    if missing:
        raise FileNotFoundError(f"scripts used by the WordPress views are not in {site / 'static'}: {', '.join(missing)}")
    for name in needed:
        shutil.copyfile(site / "static" / name, js / name)
    return manifest


def write_plugin_zip(dest: Path, target: Path) -> None:
    """dest as an installable plugin zip with a rex-hub/ top folder."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(p for p in dest.rglob("*") if p.is_file()):
            z.write(path, "rex-hub/" + path.relative_to(dest).as_posix())
```

In `local/viewer/export_static.py`'s `main`, right after `leftover = replace_site(out, scratch)` and its `if leftover` block, add:

```python
    if a.profile == "lite":
        import wp_package
        plugin = out.parent / "rex-hub"
        wp_package.stage_plugin(out, plugin, summary["build"])
        wp_package.write_plugin_zip(plugin, out.parent / "rex-hub.zip")
        print(f"staged the WordPress plugin in {plugin} and wrote {plugin.name}.zip")
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `python -m pytest local/tests/test_wp_package.py local/tests/test_wp_views.py local/tests/test_viewer_lite.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add local/viewer/wp_package.py local/viewer/export_static.py local/tests/test_wp_package.py
git commit -m "Stage and zip the REX Hub plugin in lite builds" -- local/viewer/wp_package.py local/viewer/export_static.py local/tests/test_wp_package.py
```

---

### Task 7: Deploy script (SFTP sync and WordPress REST)

**Files:**
- Create: `local/wordpress/deploy_wp.py`
- Test: `local/tests/test_deploy_wp.py`

**Interfaces:**
- Consumes: `dist/web-lite/build.json`, which `write_manifest` writes as `{"files": [{"path", "bytes", "sha256"}]}`, and `dist/rex-hub/`.
- Produces:
  - CLI: `python local/wordpress/deploy_wp.py [--plugin] [--data] [--pages] [--settings] [--apply] [--env PATH]`. Without `--apply` it only prints what it would do.
  - `load_env(path) -> dict`
  - `plan_upload(local_manifest: dict, remote_manifest: dict|None) -> list[str]`
  - `class Rest(site_url, user, app_password, opener=None)` with `get(path)`, `post(path, body)` and `ensure_page(title, view) -> int`
  - `PAGE_TITLES: dict[str, str]`

- [ ] **Step 1: Ask the user to add the SFTP keys to `.env.local`**

Keys: `WP_SFTP_HOST`, `WP_SFTP_PORT` (default 22), `WP_SFTP_USERNAME`, plus `WP_SFTP_PASSWORD` or `WP_SFTP_KEY_FILE`, and `WP_SFTP_WP_ROOT`. Do not read or print the values. To check they are present, print only the key names: `sed -E 's/=.*//' .env.local`.

- [ ] **Step 2: Install paramiko**

Run: `python -m pip install "paramiko>=3.4"`
Expected: `Successfully installed paramiko-...`. If the repo has a `requirements*.txt`, add `paramiko>=3.4` to it.

- [ ] **Step 3: Write the failing tests**

Create `local/tests/test_deploy_wp.py`:

```python
"""Tests for local/wordpress/deploy_wp.py with fake HTTP; no network."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "wordpress"))

import deploy_wp  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, replies):
        self.replies = replies
        self.requests = []

    def open(self, request, timeout=60):
        self.requests.append(request)
        key = (request.get_method(), request.full_url.split("/wp-json", 1)[1])
        return FakeResponse(json.dumps(self.replies[key]).encode())


class EnvTests(unittest.TestCase):
    def test_load_env_reads_keys_and_ignores_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env.local"
            path.write_text("# c\nWP_SITE_URL=https://wp.example\nWP_ADMIN_USERNAME = admin\nQUOTED=\"a b\"\n", encoding="utf-8")
            env = deploy_wp.load_env(path)
        self.assertEqual(env["WP_SITE_URL"], "https://wp.example")
        self.assertEqual(env["WP_ADMIN_USERNAME"], "admin")
        self.assertEqual(env["QUOTED"], "a b")


class PlanUploadTests(unittest.TestCase):
    LOCAL = {"files": [{"path": "data/a.json", "sha256": "1"}, {"path": "pdf/g.pdf", "sha256": "2"},
                       {"path": "build.json", "sha256": "9"}]}

    def test_everything_when_nothing_is_on_the_server(self):
        self.assertEqual(deploy_wp.plan_upload(self.LOCAL, None), ["data/a.json", "pdf/g.pdf"])

    def test_only_changed_files(self):
        remote = {"files": [{"path": "data/a.json", "sha256": "1"}, {"path": "pdf/g.pdf", "sha256": "old"}]}
        self.assertEqual(deploy_wp.plan_upload(self.LOCAL, remote), ["pdf/g.pdf"])


class RestTests(unittest.TestCase):
    PAGES = "/wp/v2/pages?search=rex_hub&per_page=100&status=publish,draft&context=edit"

    def test_ensure_page_reuses_a_page_that_has_the_shortcode(self):
        opener = FakeOpener({("GET", self.PAGES): [{"id": 5, "content": {"raw": '[rex_hub view="processes"]'}}]})
        rest = deploy_wp.Rest("https://wp.example", "admin", "app pass", opener=opener)
        self.assertEqual(rest.ensure_page("Business Processes", "processes"), 5)
        self.assertEqual(len(opener.requests), 1)

    def test_ensure_page_creates_a_missing_page(self):
        opener = FakeOpener({("GET", self.PAGES): [], ("POST", "/wp/v2/pages"): {"id": 9}})
        rest = deploy_wp.Rest("https://wp.example", "admin", "app pass", opener=opener)
        self.assertEqual(rest.ensure_page("Roles", "roles"), 9)
        body = json.loads(opener.requests[1].data)
        self.assertEqual(body, {"title": "Roles", "content": '[rex_hub view="roles"]', "status": "publish"})

    def test_requests_use_basic_auth_with_the_application_password(self):
        opener = FakeOpener({("GET", "/wp/v2/users/me"): {"id": 1}})
        deploy_wp.Rest("https://wp.example/", "admin", "ab cd", opener=opener).get("/wp/v2/users/me")
        self.assertTrue(opener.requests[0].get_header("Authorization").startswith("Basic "))

    def test_page_titles_cover_every_view(self):
        self.assertEqual(set(deploy_wp.PAGE_TITLES),
                         {"home", "processes", "process", "capabilities", "roles", "training", "tiles", "help", "about"})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 4: Run the tests and confirm they fail**

Run: `python -m pytest local/tests/test_deploy_wp.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'deploy_wp'`.

- [ ] **Step 5: Implement `local/wordpress/deploy_wp.py`**

```python
#!/usr/bin/env python3
"""
Deploy the lite site and the REX Hub plugin to WordPress.

    python local/wordpress/deploy_wp.py --plugin --data --pages --settings            show what would be done
    python local/wordpress/deploy_wp.py --plugin --data --pages --settings --apply    do it

--plugin    copy dist/rex-hub to wp-content/plugins/rex-hub by SFTP, then activate it through the REST API
--data      copy changed files of dist/web-lite to wp-content/uploads/rex-hub by SFTP (compares build.json hashes)
--pages     create the hub pages that do not exist yet ([rex_hub view="..."]), as published pages
--settings  save the page IDs to the plugin settings (rex_hub_options) through the REST API
--env PATH  credentials file (default: .env.local at the repository root)

Credentials are read from the env file and never printed: WP_SITE_URL, WP_ADMIN_USERNAME, WP_APPLICATION_PASSWORD,
WP_SFTP_HOST, WP_SFTP_PORT, WP_SFTP_USERNAME, WP_SFTP_PASSWORD or WP_SFTP_KEY_FILE, WP_SFTP_WP_ROOT.
"""
from __future__ import annotations

import argparse
import base64
import json
import posixpath
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SITE = REPO / "dist" / "web-lite"
PLUGIN = REPO / "dist" / "rex-hub"
PAGE_TITLES = {"home": "Business Process Hub", "processes": "Business Processes", "process": "Business Process",
               "capabilities": "Capabilities", "roles": "Roles", "training": "Training", "tiles": "Business Process Tiles",
               "help": "Hub Help", "about": "About the Hub"}


def load_env(path: Path) -> dict:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def plan_upload(local_manifest: dict, remote_manifest: dict | None) -> list:
    """Site paths whose hash differs from the server's build.json (all of them when the server has none). build.json
    itself is uploaded last by the caller, so an interrupted upload is retried next time."""
    remote = {f["path"]: f["sha256"] for f in (remote_manifest or {}).get("files", [])}
    return [f["path"] for f in local_manifest["files"] if f["path"] != "build.json" and remote.get(f["path"]) != f["sha256"]]


class Rest:
    def __init__(self, site_url: str, user: str, app_password: str, opener=None):
        self.base = site_url.rstrip("/") + "/wp-json"
        token = base64.b64encode(f"{user}:{app_password}".encode()).decode()
        self.headers = {"Authorization": "Basic " + token, "Content-Type": "application/json", "Accept": "application/json"}
        self.opener = opener or urllib.request.build_opener()

    def _call(self, method: str, path: str, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, headers=self.headers, method=method)
        with self.opener.open(request, timeout=60) as res:
            return json.loads(res.read() or b"null")

    def get(self, path: str):
        return self._call("GET", path)

    def post(self, path: str, body: dict):
        return self._call("POST", path, body)

    def ensure_page(self, title: str, view: str) -> int:
        shortcode = f'[rex_hub view="{view}"]'
        for page in self.get("/wp/v2/pages?search=rex_hub&per_page=100&status=publish,draft&context=edit"):
            if shortcode in (page.get("content") or {}).get("raw", ""):
                return int(page["id"])
        return int(self.post("/wp/v2/pages", {"title": title, "content": shortcode, "status": "publish"})["id"])


def sftp_connect(env: dict):
    import paramiko
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.connect(env["WP_SFTP_HOST"], port=int(env.get("WP_SFTP_PORT") or 22), username=env["WP_SFTP_USERNAME"],
                   password=env.get("WP_SFTP_PASSWORD") or None, key_filename=env.get("WP_SFTP_KEY_FILE") or None,
                   look_for_keys=False, allow_agent=False)
    return client, client.open_sftp()


def sftp_makedirs(sftp, remote_dir: str, made: set):
    parts = remote_dir.strip("/").split("/")
    for i in range(1, len(parts) + 1):
        path = "/" + "/".join(parts[:i])
        if path in made:
            continue
        try:
            sftp.stat(path)
        except FileNotFoundError:
            sftp.mkdir(path)
        made.add(path)


def upload_tree(sftp, local_root: Path, remote_root: str, paths: list, apply: bool):
    made: set = set()
    for n, rel in enumerate(paths, 1):
        remote = posixpath.join(remote_root, rel)
        if apply:
            sftp_makedirs(sftp, posixpath.dirname(remote), made)
            sftp.put(str(local_root / rel), remote)
        if n % 500 == 0 or n == len(paths):
            print(f"  {'uploaded' if apply else 'would upload'} {n}/{len(paths)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("--plugin", "--data", "--pages", "--settings", "--apply"):
        ap.add_argument(flag, action="store_true")
    ap.add_argument("--env", type=Path, default=REPO / ".env.local")
    a = ap.parse_args(argv)
    env = load_env(a.env)
    rest = Rest(env["WP_SITE_URL"], env["WP_ADMIN_USERNAME"], env["WP_APPLICATION_PASSWORD"])
    me = rest.get("/wp/v2/users/me?context=edit")
    if "manage_options" not in (me.get("capabilities") or {}):
        print("The WordPress user cannot manage options; use an administrator's application password.", file=sys.stderr)
        return 2
    print(f"WordPress: signed in as user {me.get('id')}{'' if a.apply else ' (dry run: add --apply to make changes)'}")

    if a.plugin or a.data:
        client, sftp = sftp_connect(env)
        root = env["WP_SFTP_WP_ROOT"].rstrip("/")
        try:
            if a.plugin:
                files = sorted(p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob("*") if p.is_file())
                print(f"plugin: {len(files)} files to wp-content/plugins/rex-hub")
                upload_tree(sftp, PLUGIN, f"{root}/wp-content/plugins/rex-hub", files, a.apply)
            if a.data:
                local = json.loads((SITE / "build.json").read_text(encoding="utf-8"))
                remote_root = f"{root}/wp-content/uploads/rex-hub"
                try:
                    with sftp.open(f"{remote_root}/build.json") as f:
                        remote = json.loads(f.read())
                except (FileNotFoundError, ValueError):
                    remote = None
                paths = plan_upload(local, remote)
                print(f"data: {len(paths)} of {len(local['files'])} files changed")
                upload_tree(sftp, SITE, remote_root, paths + ["build.json"], a.apply)
        finally:
            sftp.close()
            client.close()

    if a.plugin:
        print("plugin: activate rex-hub/rex-hub")
        if a.apply:
            rest.post("/wp/v2/plugins/rex-hub/rex-hub", {"status": "active"})

    page_ids = {}
    if a.pages or a.settings:
        for view, title in PAGE_TITLES.items():
            if a.apply:
                page_ids[view] = rest.ensure_page(title, view)
                print(f"page: {view} -> {page_ids[view]}")
            else:
                print(f"page: {view} ({title}), created if missing")
    if a.settings and a.apply:
        rest.post("/wp/v2/settings", {"rex_hub_options": {"base": "", "pages": page_ids}})
        print("settings: page IDs saved; data base URL left at the default (uploads/rex-hub)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 6: Run the tests and confirm they pass**

Run: `python -m pytest local/tests/test_deploy_wp.py -q`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add local/wordpress/deploy_wp.py local/tests/test_deploy_wp.py
git commit -m "Add WordPress deploy script (SFTP sync, REST pages and settings)" -- local/wordpress/deploy_wp.py local/tests/test_deploy_wp.py
```

---

### Task 8: Local WordPress smoke test

**Files:** none changed. Checks only; fix anything found in the task that owns the file.

- [ ] **Step 1: Build a lite site**

Run: `python local/viewer/export_static.py --out dist/web-lite --profile lite`
Expected:
- the build line shows the number of processes;
- the plugin is staged in `dist/rex-hub` and `rex-hub.zip` is written;
- no `.vsdx` files: `find dist/web-lite -name "*.vsdx" | wc -l` prints `0`;
- `dist/web-lite/pdf/` holds the guide PDFs.

This takes about 50 minutes. For a faster first pass, build with `--without pdf` into `dist/web-lite`, then rebuild without it in Task 9.

- [ ] **Step 2: Start the local WordPress**

Run: `docker compose -f wordpress/dev/docker-compose.yml up -d`
Then open `http://localhost:8089`, finish the install (any admin user) and activate REX Hub under Plugins.

- [ ] **Step 3: Create the pages**

Under Users > Profile, create an application password for the local admin. Write a scratch env file outside the repo with `WP_SITE_URL=http://localhost:8089`, `WP_ADMIN_USERNAME` and `WP_APPLICATION_PASSWORD`. Then run:

`python local/wordpress/deploy_wp.py --pages --settings --apply --env <scratch env file>`

Expected: 9 `page:` lines and `settings: page IDs saved`.

- [ ] **Step 4: Check each view**

Open Settings > REX Hub and click "Check data". It should report the build date and the number of processes.

For each page, check that it loads with no errors in the browser console (F12) and that it uses the theme's header and footer. Then follow these paths:
- Home → a featured process opens the Business Process page with the process shown;
- Business Processes: the tree loads, a process opens, the map draws, the List/Tiles switch moves to the Tiles page;
- Tiles → drill down to a process: the frame shows the process with no theme chrome (the embed template);
- process page → "PDF at p. N" opens `.../uploads/rex-hub/pdf/<guide>.pdf#page=N`;
- Training → a StepGuide PDF opens from `.../uploads/rex-hub/output/published/.../Training/...`;
- Roles → a role → an SOP link opens the published SOP page;
- reload a page: the saved view and role filter come back (cookie path).

- [ ] **Step 5: Record the results**

Record pass or fail for each item in the task notes. Fix failures in the task that owns the file (JS in Task 4, PHP in Task 5, CSS scoping in Task 2), re-run that task's tests, commit, and repeat this check.

---

### Task 9: Deploy to the WordPress host

**Files:** none changed.

- [ ] **Step 1: Confirm the prerequisite**

The city-name cleanup is complete and committed. `git log --oneline -5` should show it.

- [ ] **Step 2: Do the full lite build**

Run: `python local/viewer/export_static.py --out dist/web-lite --profile lite`
Expected: success; `du -sh dist/web-lite` prints about 3.2G.

- [ ] **Step 3: Dry run**

Run: `python local/wordpress/deploy_wp.py --plugin --data --pages --settings`
Expected:
- `signed in as user N (dry run...)`;
- the plugin file count;
- the number of data files to upload (all of them the first time);
- the 9 page lines.

The output must contain no credential values.

- [ ] **Step 4: Ask the user before applying**

This changes the live WordPress site: it uploads files, activates the plugin and publishes 9 pages. Show the dry-run summary, ask for a go-ahead, and then run:

`python local/wordpress/deploy_wp.py --plugin --data --pages --settings --apply`

Run it in the background, since about 3.2 GB will take a while. Expected: the upload progress lines, `plugin: activate`, the 9 `page:` lines and `settings: page IDs saved`.

- [ ] **Step 5: Smoke test the live site**

Repeat Task 8 Step 4 against `WP_SITE_URL`. Report each item honestly, with anything that failed.

---

### Task 10: Full-page app pages (same look and feel as the local web app)

Added 2026-11-04 after user feedback: the hub must look and behave exactly like the local web app, not take the WordPress theme's styling.

**Decision:** a WordPress page whose content holds `[rex_hub view="<view>"]` is rendered by the plugin as a complete standalone page (no theme header, menu, footer, theme CSS or theme JS): the exporter's own rendered page for that view (`dist/web-lite/<template>.html`, same file the IIS site serves), with its original `static/` CSS and JS.

**Files:**
- Modify: `local/viewer/wp_package.py` (stage `views/pages/<view>.html` copied from the built site's rendered pages, and `assets/static/*` copied from the built site's `static/`)
- Create: `wordpress/rex-hub/templates/app.php` (full-page renderer)
- Modify: `wordpress/rex-hub/rex-hub.php` (template_include for every hub page, not only `?embed=1`; the shortcode body stays as a fallback for posts)
- Delete: `wordpress/rex-hub/templates/embed.php` (the full page already handles `?embed=1`, because the app's own head script adds the `embed` class)
- Test: `local/tests/test_wp_package.py`

**Behaviour of `templates/app.php`:**
1. Read `views/pages/<view>.html` (view from `rex_hub_current_view()`; manifest check as for the shortcode; unknown view or missing file → `status_header(404)` and a plain message for editors, nothing else).
2. Rewrite asset references `(src|href)="static/<file>(?v=...)?"` to `<plugin URL>assets/static/<file>?v=<build>`.
3. Rewrite page links `href="<page>.html[#...|?...]"` for the nine views (index→home) to the view's WordPress permalink (same mapping as `rex_hub_page_urls()`), joining a `?query` with `&` when the permalink already has one. Links to views without a page are left as they are.
4. Insert `<script>window.REX_CONFIG = {...};</script>` (same fields as today: base, pages, cookiePath, view, build; `wp_json_encode`) immediately after `<head>`'s opening tag, before any app script.
5. Output with `Content-Type: text/html; charset=utf-8`. Do not call `wp_head()`/`wp_footer()`; no theme or plugin assets are loaded.
6. Admin mode stays off: drop `<script src="static/admin*.js">` and `<link href="static/admin.css">` tags.

**Keep:** REST settings, page finder, settings page, the shortcode output for non-hub contexts, `data.js` rexConfig. **Remove:** the theme-scoped CSS (`rex-hub.css`, `WP_LAYOUT_CSS`, the alignfull/breakout classes) from what the full page uses; leave `wp_views.py` fragments as they are for the shortcode fallback.

**Checks:** Python tests for staging; PHP lint 8.2 and 7.4; local Docker WordPress (http://localhost:8089): each of the nine pages looks like the IIS page (app header, menu, footer, dark-mode toggle), menu links go to WordPress permalinks, no theme markup in the HTML, no console errors, Tiles frame works, data loads.
