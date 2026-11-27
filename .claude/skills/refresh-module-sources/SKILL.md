---
name: refresh-module-sources
description: Rebuild one module's block in data/collected/discovery_sources.yaml (latest release plus prior releases, dead links removed) and download its materials. Use when asked to download, refresh or rebuild sources for an Oracle module such as C2C.
---

# Refresh module sources

Rebuilds `modules.<id>.materials` for one module under `applications.oracle-fusion` in `data/collected/discovery_sources.yaml`, then downloads. The downloader reads only the materials listed there and ignores scope flags, so "regardless of scope" needs no extra step.

## Steps

1. Read the module block, `catalog/<id>.yaml` (`guide.source_doc`, `refs`) and `data/collected/source/oracle_pdf/MANIFEST.md` for the current and prior-release PDFs already on disk.
2. For every `docs.oracle.com/en/cloud/saas/financials/<rel>/...` URL, probe the latest release and the previous two without following redirects (`urllib` with a handler whose `redirect_request` returns None). Only 200 is usable.
   - A 302 to `docs.oracle.com/pls/topic/lookup?...` means that release has no such page. The downloader's allowlist rejects it ("redirect leaves the configured URL allowlist"). Use a release that returns 200 instead.
   - Do not widen `allowed_url_prefixes` to get around this. Ask first.
3. Repoint every versioned doc URL to the latest release that returns 200. Keep unversioned URLs (for example `/financials/fafaq/...`) if they return 200.
4. Also look up the Implementing guide for that product. Open the family books page for the target release (`<family>/26d/books.html`). Human Resources has no 26D books page: `human-resources/26d/books.html` redirects to the unversioned home, so use `human-resources/books.html`. Add each Implementing PDF whose title is that product, when the URL returns 200, as a `companion-guide`. Record a title that is absent from the books page as not published. Configuring and Extending Applications is the shared extension book and is not that product's Implementing guide.
5. Add the previous releases' full-guide PDFs as `kind: prior-release-guide` entries (ids like `<id>-prior-26c`), with `local_path` pointing at the file already in `source/oracle_pdf/` (file names are in MANIFEST.md).
6. Remove entries that cannot be retrieved (for example community tag pages with a bad `local_path`) and say which ones in the summary.
7. Validate the YAML: `python -c "import yaml;yaml.safe_load(open('data/collected/discovery_sources.yaml',encoding='utf8'))"`.
8. Download from `local/generator`:
   `python run_source_discovery.py --application oracle-fusion --module <id> --config ../../data/collected/discovery_sources.yaml --download`
   Baselines are not replaced. The `summary` gives new, updated, unchanged and unavailable counts.
9. Report the counts and every unavailable item with its error.

## Notes

- The file's header says URLs are added only after approval. A direct user request to rebuild a module counts as approval for URLs inside the existing allowed prefixes.
- Preserve the file's line endings when editing with Python (`newline=''`).
- Follow up with `compare-guide-releases` to find what changed.
