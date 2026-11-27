---
name: process-inbox
description: Review and process files in data/uploaded/inbox/ (uploaded through /uploads or dropped in by hand). Use when the user says files are in the inbox, asks to review or process uploads, or asks what is left unprocessed.
---

# Process the inbox

The inbox (`data/uploaded/inbox/`) is git-ignored. Decisions are kept next to it in `data/uploaded/inbox_log.yaml`, also git-ignored. What changed in the catalogs goes in `docs/BACKLOG.md`, which is committed.

## 1. Triage (read-only)

`python local/generator/inbox_triage.py` prints one verdict per file. Files already in the log with the same sha16 show as `LOGGED` and are done. A logged file whose bytes changed is triaged again.

## 2. Act on each verdict

| Verdict | Action |
|---|---|
| `DUPLICATE` | Log `duplicate` with the matching file name. Do not copy it or register it again. |
| `REVISION` | A new copy of a guide already collected. **Do not overwrite the collected PDF.** Catalogs cite its printed pages (the script prints how many). Run `compare-guide-releases` on the old and new copies, then ask the user whether to adopt the new copy. For a revision within the same release (for example `-01` to `-02`), the outline diff is enough: compare titles and their PDF pages. Check the new copy byte for byte against the Oracle URL. If the user agrees: rename the old copy to `<name>_<old part no>.pdf`, copy the new one to the usual name (so `discovery_sources.yaml` paths stay valid), update its `MANIFEST.md` row and add a dated section, then change the catalog `part_no` (and pages only where the comparison shows they moved). |
| `NEW-PDF` | Read its contents and outline, then ask the user how to use it: a new guide (`new-guide-skeleton`, then `refresh-module-sources`), steps added to existing L3s (`extract-guide-section`, then `add-process-to-catalog`), reference only (a `ref` or materials entry), or set aside. Recommend one based on the outline. |
| `OTHER` | Read it. Business checklists and answers feed questionnaires or facts (`questionnaire-for-process`). A file with a process ID and label from /uploads is a custom version of that process. Steps from custom versions are not built yet (see `local/README.md`, Uploads), so log those `pending`. |

Ask about all `REVISION` and `NEW-PDF` files in one question, not one question per file.

## 3. Record

- Append one entry per file to `inbox_log.yaml`: `file`, `sha16` (from the triage output), `decision` (`duplicate`, `onboarded`, `extended`, `set-aside` or `pending`), `date` (YYYY-MM-DD) and `note`.
- If any catalog, source or manifest changed, add a dated entry to `docs/BACKLOG.md` naming the files used, what was added, and what was left unused.
- Leave the files in the inbox. Delete only if the user asks.
- Finish with `verify-discovery-change`.

## Common mistakes

- Treating a file with the same name as a duplicate. Same name with different bytes is a `REVISION`. Trust the script, not the file name.
- Replacing a cited PDF in place. Even a mid-release revision (`-01` to `-02`) can move pages.
- Reading the part-number suffix as a release. The release comes from the title page.
