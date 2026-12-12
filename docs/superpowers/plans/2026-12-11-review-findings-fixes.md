# Review findings: fix plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every open finding from the 2026-12-11 reviews of REX (application_knowledge_base) and the Business
Process Hub (business-process-hub).

**Architecture:** Small, independent fixes. Each task is one commit in one repo. REX tasks come first because the Hub
is fed from the REX export.

**Tech Stack:** Python 3.11, pytest, PyYAML, pypdf, GitHub Actions, PHP 7.4 lint.

## Global Constraints

- IDs are frozen. No task renames or removes a process, step, question, fact or configuration-item ID.
- Working papers stay private. No task reads `.env`, or copies answers, questionnaires, facts, policy, reviews, prefill
  or uploads into a commit, export or prompt.
- The export's wording check is never bypassed or weakened. A change that makes it refuse less must keep every
  current true refusal (Task 4 lists them as tests).
- The Hub reads REX only through `python local/generator/rex_export.py --out <folder>`; never copy files by hand.
- Run tests from `local/`: `cd local && python -m pytest tests/<file> -q -p no:cacheprovider`.

## Status of the findings

| # | Repo | Finding | Task |
|---|------|---------|------|
| 1 | REX | `test_app_overview.py:291` seemed to hang | Task 1 (done, not committed) |
| 2 | REX | CI runs a path that does not exist | Task 2 |
| 3 | REX | Export wording check skips PDF and ZIP | Task 3 |
| 4 | REX | Filename markers match parts of words | Task 4 (needs a decision) |
| 5 | REX | `rex_export.py:326` shadows `data` | Task 5 |
| 6 | REX | RAG keyword search drops "no" and "not" | Task 6 |
| 7 | REX | Loose root media; maybe-unused root scripts | Closed: media is gone; `run_discovery.py` and `regenerate_archimate.py` are used by skills and `.github/instructions` |
| 8 | REX | Force-added `docs/POSSE_D365_POS_Licence_Sales_Decisions.pdf` | Task 7 (a person checks it) |
| 9 | Hub | Stale comment in `rojobot-hardening.php:5` | Task 8 |
| 10 | Hub | CI dependencies not pinned | Task 9 |
| 11 | Hub | PHP lint skips `local/wordpress/mu-plugins` | Task 10 |

---

### Task 1: The "hanging" app-overview test (done; commit only)

**Root cause:** not a hang. `INDEX.reload()` took about 6 minutes. `CatalogIndex._roles` (`local/viewer/catalog_index.py:815`)
calls `layout.module_dir` once per module and role, and each call parsed `data/collected/applications.yaml` twice with
the pure-Python YAML loader (`layout._placement`, via `application_of` and `pillar_of`).

**Fix applied:** `local/generator/layout.py` gains `_applications_doc()`, which parses the file once and reuses it
until its path, size or mtime changes. `_placement` and `application_name` use it. Test time: 351 s → 80 s (the
remaining 80 s is loading the 140 catalogs).

**Files:**
- Modified: `local/generator/layout.py`
- Created: `local/tests/test_layout_placement.py` (parsed once for 100 lookups; re-read after a change; fallbacks)

- [ ] **Step 1:** Confirm green: `python -m pytest tests/test_layout_placement.py tests/test_app_overview.py tests/test_discovery.py tests/test_split_bph_side.py tests/test_archi_export.py tests/test_yaml_loader.py -q`
- [ ] **Step 2:** Commit:
```bash
git add local/generator/layout.py local/tests/test_layout_placement.py
git commit -m "layout: parse applications.yaml once per change, not per lookup (app-overview test 351 s -> 80 s)"
```

### Task 2: Make REX CI run real tests

`.github/workflows/ci.yml` runs `pip install -e ".[dev]"` at the root (no root `pyproject.toml`; it is in `server/`)
and `pytest tests/server_api` (does not exist; the tests are in `server/tests/`). It never runs `local/tests`.

**Files:** Modify `.github/workflows/ci.yml`

- [ ] **Step 1:** Replace the job with two jobs:
```yaml
name: ci
on: [push, pull_request]
jobs:
  server:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - run: cd server && python -m pip install -e ".[dev]"
      - run: cd server && python -m pytest tests -q
  local-fast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - run: python -m pip install pytest==8.3.5 pyyaml==6.0.2 openpyxl==3.1.5 pypdf==6.19.0
      - run: cd local && python generator/id_check.py
      - run: cd local && python -m pytest tests/test_layout_placement.py tests/test_rex_export.py tests/test_yaml_loader.py -q
```
- [ ] **Step 2:** Run each command locally first; drop from `local-fast` any test that needs a git-ignored folder (it
  would fail on a clean checkout). Record the dropped ones in a comment in the workflow.
- [ ] **Step 3:** Push on a branch and confirm both jobs pass (`gh run list --branch <branch> --limit 2`).
- [ ] **Step 4:** Commit: `CI: run the server tests from server/ and a fast local tier`.

### Task 3: Check the wording of PDFs and ZIPs in the export

`rex_export.py:330` checks only `TEXT_TYPES | OFFICE_TYPES`. PDFs and ZIPs (training material) are copied unchecked.
PNG and MP4 have no text to check; they stay behind the filename guard, and the module docstring says so.

**Files:** Modify `local/generator/rex_export.py` (types near line 79; `text_problems` at 226; loop at 330). Test:
`local/tests/test_rex_export.py`.

- [ ] **Step 1: Failing tests** (append to `test_rex_export.py`; build the PDF with pypdf, no real material):
```python
class BinaryWordingTests(unittest.TestCase):
    def _pdf(self, folder, text):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, DecodedStreamObject, DictionaryObject
        w = PdfWriter()
        page = w.add_blank_page(200, 200)
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        page[NameObject("/Contents")] = w._add_object(stream)
        path = Path(folder) / "guide.pdf"
        with open(path, "wb") as f:
            w.write(f)
        return path

    def test_pdf_banner_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(rex_export.text_problems(self._pdf(d, "Privileged and confidential")))

    def test_clean_pdf_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(rex_export.text_problems(self._pdf(d, "Create an invoice")), [])

    def test_unreadable_pdf_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"not a pdf")
            self.assertTrue(rex_export.text_problems(p))
```
- [ ] **Step 2:** Run: `python -m pytest tests/test_rex_export.py -k BinaryWording -q`. Expect FAIL (PDF read as text).
- [ ] **Step 3: Implement.** Add `PDF_TYPES = {".pdf"}` and `ZIP_TYPES = {".zip"}` beside `OFFICE_TYPES`, then:
```python
def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _zip_text(path: Path) -> str:
    """Member names, and the text of members whose type the export checks as text."""
    import zipfile
    parts = []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            parts.append(info.filename)
            if PurePosixPath(info.filename).suffix.lower() in TEXT_TYPES:
                parts.append(z.read(info).decode("utf-8", errors="replace"))
    return "\n".join(parts)
```
  In `text_problems`, extend the first branch:
```python
    readers = {**{s: _office_text for s in OFFICE_TYPES}, **{s: _pdf_text for s in PDF_TYPES},
               **{s: _zip_text for s in ZIP_TYPES}}
    if suffix in readers:
        try:
            text = readers[suffix](path)
        except Exception as error:     # unreadable means unchecked: fail closed
            return [f"could not be read to check its wording ({type(error).__name__})"]
```
  and change line 330 to `if ... in TEXT_TYPES | OFFICE_TYPES | PDF_TYPES | ZIP_TYPES:`.
- [ ] **Step 4:** Run the tests: PASS.
- [ ] **Step 5: Dry run on real content before committing.** `python local/generator/rex_export.py --out <scratch>`.
  Oracle guide PDFs may now hit the wording list. For each hit, read the hit and report it to the user. Do not add to
  ALLOWED or skip a file without the user's decision. A run that succeeds or refuses only true positives is the gate.
- [ ] **Step 6:** Commit: `rex export: check the wording of PDFs and ZIPs; PNG and MP4 stay behind the name guard`.

### Task 4: Filename markers match parts of words (needs a decision)

`refusal()` (`rex_export.py:186`) refuses any name containing `policy` or `briefing`, so `insurance_policy_types.png`
is refused. Narrowing this makes the guard refuse less, which touches a standing rule.

**Decision for the user:** keep the substring match (safe, occasional false refusals) or add reviewed exact-name
exemptions.

If exemptions are chosen:
- [ ] **Step 1: Tests** in `test_rex_export.py`, keeping every true refusal:
```python
class MarkerTests(unittest.TestCase):
    REFUSED = ["C2C_answers.xlsx", "x_answer_book.docx", "OFC_questionnaire.docx", "c2c_questions.yaml",
               "policy.md", "Travel_Policy.docx", "travel-policy.pdf", "workshop_pack.pptx", "Briefing.md",
               "PolicyDraft.md", "ExpensePolicy.pdf"]

    def test_true_refusals_kept(self):
        for name in self.REFUSED:
            self.assertTrue(rex_export.refusal(Path("docs") / name), name)
```
- [ ] **Step 2:** Add `MARKER_EXEMPT = {...}`: exact file names the user has reviewed, checked in `refusal()` before
  the marker loop. Not a looser pattern: CamelCase names such as `ExpensePolicy.pdf` must still be refused, so token
  matching alone is not safe.
- [ ] **Step 3:** Commit: `rex export: exact-name exemptions for reviewed false refusals`.

### Task 5: Rename the shadowed `data`

- [ ] **Step 1:** In `rex_export.py` around line 326, rename the loop variable:
```python
            blob = target.read_bytes()
            files.append({"path": rel.as_posix(), "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()})
```
- [ ] **Step 2:** Confirm `data` is not used after the loop in that function (`grep -n "\bdata\b"` in the function).
- [ ] **Step 3:** `python -m pytest tests/test_rex_export.py -q` → PASS. Commit: `rex export: stop shadowing the data argument`.

### Task 6: Keep negation in RAG keyword search

`local/rag/store.py:42-47` lists `not no` in `STOPWORDS`, so "invoices not matched" searches like "invoices matched".

- [ ] **Step 1: Failing test** (in the existing RAG test file, `grep -ln "STOPWORDS\|store" local/tests/test_rag*.py`):
```python
def test_negation_is_kept(self):
    from rag import store
    self.assertNotIn("not", store.STOPWORDS)
    self.assertNotIn("no", store.STOPWORDS)
```
- [ ] **Step 2:** Remove `not no` from the list on line 46. Run the RAG tests → PASS.
- [ ] **Step 3:** Commit: `REX vector index: keep "no" and "not" in the keyword search`.

### Task 7: The force-added PDF (a person checks)

`docs/POSSE_D365_POS_Licence_Sales_Decisions.pdf` is tracked although `*.pdf` is ignored.

- [ ] **Step 1:** The user opens it and confirms it holds no client wording and no working-paper content.
- [ ] **Step 2:** If clean, add `!docs/POSSE_D365_POS_Licence_Sales_Decisions.pdf` to `.gitignore` with a one-line
  comment so the exception is recorded. If not clean, `git rm --cached` it and keep it local.
- [ ] **Step 3:** Commit accordingly.

### Task 8 (Hub): Fix the stale comment

- [ ] **Step 1:** In `local/wordpress/mu-plugins/rojobot-hardening.php:4-6`, change "Kept in the rex_evidence_archivist
  repository (local/wordpress/mu-plugins)" to "Kept in the business-process-hub repository (local/wordpress/mu-plugins)".
- [ ] **Step 2:** `php -l` the file if PHP is available. Commit: `mu-plugin: say which repo holds it`.

### Task 9 (Hub): Pin CI dependencies

- [ ] **Step 1:** Create `local/requirements-ci.txt` (versions verified locally on 2026-12-11):
```
pytest==8.3.5
PyYAML==6.0.2
openpyxl==3.1.5
pypdf==6.19.0
paramiko==5.1.0
```
- [ ] **Step 2:** In `.github/workflows/ci.yml` and `wording.yml`, replace the `pip install` line with
  `python -m pip install -r local/requirements-ci.txt` and add `cache: pip` to `setup-python`. Keep the comment that
  explains why each package is needed (move it into the requirements file).
- [ ] **Step 3:** Push on a branch; confirm `ci` and `wording` pass. Commit: `CI: pin the test dependencies`.

### Task 10 (Hub): Lint the must-use plugins

- [ ] **Step 1:** In `.github/workflows/ci.yml`, php-lint job:
```yaml
      - run: find wordpress/rex-hub local/wordpress/mu-plugins -name '*.php' -print0 | xargs -0 -n1 php -l
```
- [ ] **Step 2:** Push on a branch; confirm `php-lint` passes. Commit: `CI: lint the must-use plugins too`.

---

## Feature suggestions (not scheduled; for the user to choose)

From two read-only surveys on 2026-12-11. Size S/M/L.

**REX**
1. Frozen-ID guard in the export: keep published IDs in `manifest.json`; refuse when one disappears without a recorded retirement (M).
2. Citation check: flag `l4-draft` steps whose cited page is outside the guide or scores low against the page text, reusing `training_step_pages.py` scoring (M).
3. Validate `status` values and status/steps consistency in `rexflow --check` (S).
4. Test tiers: a fast tier under 2 minutes, slow viewer/generator tests marked (M). Full suite is about 56 minutes.
5. Pre-commit hook: `rexflow --check` on changed catalogs, `id_check.py`, and a guard against staging private folders (S).
6. RAG retrieval test set (about 50 queries with expected IDs, recall@k) before the first real embedding build (M).
7. Change report between two export manifests: added, changed and removed processes, steps and statuses (M).

**Hub**
1. Show the REX export date and commit on the site (from `content/manifest.json`), with a "data is N days old" badge (S-M).
2. Change report on each sync and a "What changed" page (M).
3. Incremental full build: rebuild only modules whose catalog changed (L). Full build is about 50 minutes.
4. CI speed: pytest-xdist, a `slow` marker, a separate job for build-heavy tests (S-M).
5. Run `audit_links.py` in CI and before `deploy_wp.py --apply` (S).
6. Header search over steps, roles, glossary, applications and integrations, not only process names (M).
7. `deploy_wp.py --apply` refuses to deploy while the wording test fails (S).
8. Post-deploy check that a served asset matches `build.json`, plus nginx purge if the host offers an API (S-M).
9. Security headers (CSP, X-Frame-Options, nosniff) on the WordPress pages, matching IIS (S).
10. Accessibility: `prefers-reduced-motion` for the Map and video, and an axe or pa11y check in CI (M).
