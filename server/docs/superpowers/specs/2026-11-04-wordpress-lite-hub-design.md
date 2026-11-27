# Lite site and WordPress plugin (REX Hub) design

Date: 2026-11-04. Status: approved in conversation, pending spec review.

## Goal

Publish a lighter copy of the read-only REX site that WordPress pages render natively through a plugin. The pages take the
WordPress theme's look; they do not have to match the current IIS site style. Files reach the server by SFTP. The host
allows 8 GB.

The city-name cleanup of the stored data runs first, so both the IIS site and the lite site are built from cleaned data.

## 1. Lite build (exporter)

`python local/viewer/export_static.py --out dist/web-lite --profile lite`

- `--profile lite` is shorthand for `--without archimate,vsdx` plus the WordPress outputs below. It can be combined with
  `--without` for further items.
- Kept: guide PDFs (`pdf/`), training files including StepGuide PDFs (`output/published/<APP>/<MODULE>/Training/`), BPMN,
  preview PNGs, process JSON, the generated review, SOP and configuration pages, and fit-gap workbooks.
- Left out: ArchiMate XML (`*_archimate.xml`, about 257 MB) and Visio files (`*_process_flows.vsdx`, about 33 MB).
  `vsdx` is a new `--without` value; `copy_module_documents` skips files matching `_process_flows\.vsdx$` when it is set.
- Expected size: about 3.2 GB (the current site is 3.5 GB), within the 8 GB host limit.
- New build checks (fail the build):
  - no `.vsdx` file and no `*_archimate.xml` file in the output when those are left out;
  - no link or `files` entry in the data points at a file that was left out (extends `check_links` to the JSON `path`
    fields of module files).
- The existing IIS build (`--out dist/web` with no profile) is unchanged.

## 2. WordPress plugin `rex-hub`

Source in `wordpress/rex-hub/`. The lite build also writes the installable plugin to `dist/rex-hub.zip`.

### Contents

```
rex-hub/
  rex-hub.php            plugin header, shortcode, asset loading
  includes/settings.php  settings page
  assets/js/*.js         the site's scripts, copied from the lite build's static/ at export time
  assets/css/rex-hub.css structural styles scoped under .rex-hub
  views/<view>.html      body fragments written by the exporter
  readme.txt
```

### Shortcode

`[rex_hub view="home|processes|process|capabilities|roles|training|tiles|help|about"]`

- Outputs `<div class="rex-hub" data-view="...">` holding the view's fragment.
- Fragments are the site's page bodies without `<html>`, `<head>`, the brand bar, the page nav or the footer. The theme
  supplies those. The site search box stays inside the fragment.
- An unknown view prints an inline notice for editors (`edit_posts`) and nothing for visitors.

### Asset loading

- Scripts and CSS are enqueued only on pages whose content holds the shortcode, in the order the site's page uses them.
- `mermaid.min.js` is enqueued only for views that draw maps (processes, process, tiles).
- Asset URLs carry the build ID as the version so browsers drop old copies after an update.
- `window.REX_CONFIG` is printed with `wp_add_inline_script` before the site's scripts (see section 3).

### Data location

The data (`data/`, `output/published/`, `pdf/`, about 3.2 GB) is uploaded by SFTP to `wp-content/uploads/rex-hub/`. The
plugin does not read or serve the data; the browser fetches it as static files.

### Settings page (Settings > REX Hub)

- Needs `manage_options`; the form uses a nonce and the Settings API.
- Data base URL. Default `<uploads URL>/rex-hub/`. Stored escaped and validated as an http(s) URL.
- Page for each view. Auto-filled from published pages that contain `[rex_hub view="..."]`; can be overridden.
- "Check data" button. Fetches `<base>/data/home.json` from the browser and shows the build date, or the error.

## 3. App JavaScript changes

- `window.REX_CONFIG = {base, pages, cookiePath}` is set only by the plugin.
- `data.js` prefixes `base` to every data fetch (`data/...`) and to file links (`output/published/...`, `pdf/...`).
- New helper `rexLink(href)` in `data.js`. It maps a site page link such as `process.html#ID` to the WordPress page set
  for that view (`pages.process + "#ID"`). It replaces the hard-coded `*.html` links in app.js, bp.js, capabilities.js,
  home.js, rolefilter.js, roles.js, site.js, tiles.js and training.js (about 33 places).
- The preferences cookie uses `cookiePath` when it is set.
- With no `REX_CONFIG` every function behaves as today, so the IIS site is unchanged.
- Hash routing (`#ID`) is kept; it works inside a WordPress page.

## 4. Styling

`rex-hub.css` holds only structural rules scoped under `.rex-hub`: the split layout and splitter, tree, map container
and zoom, tables, tiles grid and badges. Fonts and colours come from the theme. The brand header, dark-mode toggle and
theme colour tokens are not used in WordPress.

## 5. Testing

- Python (`local/tests`):
  - lite profile writes no `.vsdx` or `*_archimate.xml`, and keeps guide and training PDFs;
  - no data entry points at a left-out file;
  - fragments hold no `<html>`, `<head>`, page nav or footer, and no unreplaced `{{` tokens;
  - the plugin zip holds `rex-hub.php`, every enqueued asset and one fragment per view.
- JavaScript: `rexLink` and the `base` prefix with and without `REX_CONFIG` (run with node if available).
- PHP: `php -l` on every plugin file if PHP is installed locally.
- Manual smoke test in WordPress: install the zip, upload the data by SFTP, add one page per view, open each view,
  follow links between views, open a guide PDF and a training PDF.

## Out of scope

- Rewriting the app for WordPress (REST endpoints, blocks, server-side rendering).
- Admin mode, questionnaires and uploads (the read-only site has none).
- Rewriting git history for the city cleanup.
