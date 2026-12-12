# REX guards and test tiers: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enforce the frozen-ID rule in the export and at commit time. Add a report that flags L4 citations whose page
does not match the step. Split the local tests into a fast tier and a slow tier.

**Architecture:** One new module, `local/generator/frozen_ids.py`, lists the published IDs and the retirement record.
The export (`rex_export.py`) and a new pre-commit check (`precommit_check.py`) both use it. The citation report
(`citation_check.py`) reuses the existing printed-page map (`rag/parsers/page_map.py`) and word scoring
(`training_step_pages.words`). The test tiers are pytest markers set in one `conftest.py`.

**Tech Stack:** Python 3.11, PyYAML (CSafeLoader through `layout.load_yaml`), pypdf, pytest, unittest, Git hooks,
GitHub Actions.

## Global Constraints

- "Process, step, question, fact and configuration-item IDs never change once published. Renaming an item changes its
  name, not its ID. Removing an item retires its ID; the ID is not reused." (CLAUDE.md)
- "Every L4 step cites a printed page of a guide, or a help topic with its release and URL. No citation, no step."
- "Only a person moves an item to `reviewed`." The citation report never changes a catalog or a status.
- Working papers (answers, questionnaires, facts, policy, reviews, prefill, uploads) are never read by these tools,
  never copied into a commit or export, and `.env` files are never read.
- "The export checks every text file for disallowed wording. Fix the source when it refuses; never bypass the check."
  The frozen-ID guard is a new refusal, and no task adds a way to skip a check.
- Run tests from `local/`: `cd local && python -m pytest tests/<file> -q -p no:cacheprovider`.
- Catalog page numbers are PRINTED pages, not PDF indexes. Map them with `rag.parsers.page_map`.
- Branch before committing. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Scope of the published IDs

| ID kind | Where it lives | In the guard? |
|---|---|---|
| Area | `areas[].id` in `data/collected/catalog/*.yaml` | Yes |
| Process (L3) | `areas[].processes[].id` | Yes |
| Step (L4) | `<process id>/<step id>`, from `steps[].id` (the `maps_to` form) | Yes |
| Question | Working paper; appears only as free text in step notes | No (not published as IDs) |
| Fact | `facts/` is private | No |
| Configuration item | Configuration tasks are processes | Covered as processes |

A rename keeps the ID, so the guard sees nothing. A process that `replaced_by` names stays in the catalog, so the guard
sees nothing either. Only a deletion needs a line in the retirement record.

---

### Task 1: Frozen-ID module and retirement record

**Files:**
- Create: `local/generator/frozen_ids.py`
- Create: `data/collected/retired_ids.yaml`
- Test: `local/tests/test_frozen_ids.py`

**Interfaces:**
- Produces:
  - `catalog_ids(doc: dict) -> set[str]` lists the IDs in one parsed catalog.
  - `published_ids(catalog_dir: Path) -> set[str]` lists the IDs across every `*.yaml` directly in `catalog_dir`.
  - `retired_ids(path: Path = RETIRED) -> set[str]`; a missing file gives an empty set.
  - `id_problems(previous: set[str], current: set[str], retired: set[str]) -> list[str]` returns sorted problem
    lines: an ID that disappeared without retirement, or a retired ID that is in use again.
  - Constant `RETIRED = REPO / "data/collected/retired_ids.yaml"`.

- [ ] **Step 1: Write the failing tests**

```python
# local/tests/test_frozen_ids.py
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
import frozen_ids  # noqa: E402

CAT = {"guide": {"id": "ABS"}, "areas": [{"id": "ABS-AMI", "processes": [
    {"id": "ABS-AMI-01", "steps": [{"id": "S00"}, {"id": "S01"}, {"id": "E01"}]},
    {"id": "ABS-AMI-02"}]}]}


class CatalogIdsTests(unittest.TestCase):
    def test_areas_processes_and_steps_are_listed(self):
        self.assertEqual(frozen_ids.catalog_ids(CAT), {
            "ABS-AMI", "ABS-AMI-01", "ABS-AMI-02", "ABS-AMI-01/S00", "ABS-AMI-01/S01", "ABS-AMI-01/E01"})

    def test_published_ids_reads_every_catalog_and_skips_subfolders(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "abs.yaml").write_text("areas: [{id: A-B, processes: [{id: A-B-01}]}]\n", encoding="utf-8")
            (Path(d) / "crosswalk").mkdir()
            (Path(d) / "crosswalk" / "x.yaml").write_text("areas: [{id: X-Y}]\n", encoding="utf-8")
            self.assertEqual(frozen_ids.published_ids(Path(d)), {"A-B", "A-B-01"})

    def test_retired_ids_missing_file_is_empty(self):
        self.assertEqual(frozen_ids.retired_ids(Path("no/such/file.yaml")), set())

    def test_retired_ids_reads_the_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "retired_ids.yaml"
            p.write_text("retired:\n  ABS-AMI-02: {date: 2026-12-12, note: merged into ABS-AMI-01}\n", encoding="utf-8")
            self.assertEqual(frozen_ids.retired_ids(p), {"ABS-AMI-02"})


class IdProblemsTests(unittest.TestCase):
    def test_unchanged_and_added_ids_pass(self):
        self.assertEqual(frozen_ids.id_problems({"A"}, {"A", "B"}, set()), [])

    def test_a_removed_id_without_retirement_is_a_problem(self):
        self.assertEqual(frozen_ids.id_problems({"A", "B"}, {"A"}, set()),
                         ["B: published before, now missing, and not in data/collected/retired_ids.yaml"])

    def test_a_retired_removal_passes(self):
        self.assertEqual(frozen_ids.id_problems({"A", "B"}, {"A"}, {"B"}), [])

    def test_a_retired_id_in_use_again_is_a_problem(self):
        self.assertEqual(frozen_ids.id_problems(set(), {"B"}, {"B"}),
                         ["B: retired in data/collected/retired_ids.yaml and must not be reused"])
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd local && python -m pytest tests/test_frozen_ids.py -q -p no:cacheprovider`
Expected: FAIL with `ModuleNotFoundError: No module named 'frozen_ids'`.

- [ ] **Step 3: Implement**

```python
# local/generator/frozen_ids.py
"""Published IDs and the retirement record (CLAUDE.md: IDs are frozen; removing an item retires its ID, never reused).

An ID is an area ID, a process ID, or a step ID written <process id>/<step id> (the maps_to form). Step IDs are local
to their process, so the process ID is part of the published step ID."""
from pathlib import Path

from layout import load_yaml

REPO = Path(__file__).resolve().parents[2]
RETIRED = REPO / "data" / "collected" / "retired_ids.yaml"
RETIRED_NAME = "data/collected/retired_ids.yaml"


def catalog_ids(doc: dict) -> set[str]:
    ids = set()
    for area in (doc or {}).get("areas") or []:
        ids.add(area["id"])
        for proc in area.get("processes") or []:
            ids.add(proc["id"])
            ids.update(f"{proc['id']}/{step['id']}" for step in proc.get("steps") or [])
    return ids


def published_ids(catalog_dir: Path) -> set[str]:
    ids = set()
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        ids |= catalog_ids(load_yaml(path))
    return ids


def retired_ids(path: Path = RETIRED) -> set[str]:
    if not Path(path).is_file():
        return set()
    return set(((load_yaml(Path(path)) or {}).get("retired") or {}).keys())


def id_problems(previous: set[str], current: set[str], retired: set[str]) -> list[str]:
    gone = [f"{i}: published before, now missing, and not in {RETIRED_NAME}" for i in previous - current - retired]
    reused = [f"{i}: retired in {RETIRED_NAME} and must not be reused" for i in current & retired]
    return sorted(gone + reused)
```

```yaml
# data/collected/retired_ids.yaml
# IDs removed from the catalogs after they were published (CLAUDE.md: IDs are frozen). An ID listed here is never
# reused. Step IDs are written <process id>/<step id>. Add a line in the same commit that removes the item.
# Format:  <ID>: {date: YYYY-MM-DD, note: "why, and what replaces it"}
retired: {}
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `cd local && python -m pytest tests/test_frozen_ids.py -q -p no:cacheprovider`
Expected: 8 passed.

- [ ] **Step 5: Measure the real ID count** (this sizes the manifest growth in Task 2)

Run: `cd local && python -c "import sys; sys.path.insert(0,'generator'); import frozen_ids as f; print(len(f.published_ids(f.REPO/'data/collected/catalog')))"`
Expected: a number around 20,000. Record it in the commit message.

- [ ] **Step 6: Commit**

```bash
git add local/generator/frozen_ids.py local/tests/test_frozen_ids.py data/collected/retired_ids.yaml
git commit -m "frozen IDs: list published area, process and step IDs; retirement record"
```

### Task 2: Frozen-ID guard in the export

**Files:**
- Modify: `local/generator/rex_export.py` (`export()` at about line 334, the manifest at lines 376-378, `main()` at
  about line 408, the module docstring)
- Test: `local/tests/test_rex_export.py`

**Interfaces:**
- Consumes: `frozen_ids.published_ids`, `frozen_ids.retired_ids`, `frozen_ids.id_problems` (Task 1).
- Produces:
  - `export(out, repo=REPO, commit=None, check=check_catalogs, data=None, previous: Path | None = None) -> dict`.
    `previous` is a manifest.json. It defaults to `out / "manifest.json"` when that file exists.
  - The manifest gains the key `"ids"`, a sorted list of strings.
  - The CLI gains `--previous <manifest.json>`.
  - The Hub's `sync_content.py` ignores unknown manifest keys. Confirm with
    `grep -n "doc\[" ../business-process-hub/local/viewer/sync_content.py`: it reads only `rex_commit`, `exported` and
    `files`.

- [ ] **Step 1: Write the failing tests** (append to `ExportTests`, which uses `fake_repo`)

```python
    def test_manifest_lists_the_published_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/ghr.yaml").write_text(
                "areas: [{id: GHR-A, processes: [{id: GHR-A-01, steps: [{id: S00}]}]}]\n", encoding="utf-8")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertIn("GHR-A-01/S00", doc["ids"])
            saved = json.loads((Path(tmp) / "out/manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["ids"], sorted(saved["ids"]))

    def test_a_removed_id_refuses_the_export_and_keeps_the_previous_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            cat = repo / "data/collected/catalog/ghr.yaml"
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}, {id: GHR-A-02}]}]\n", encoding="utf-8")
            rex_export.export(out, repo=repo, commit="a", check=None)
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}]}]\n", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="b", check=None)
            self.assertIn("GHR-A-02", str(caught.exception))
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "a")

    def test_a_retired_removal_is_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            cat = repo / "data/collected/catalog/ghr.yaml"
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}, {id: GHR-A-02}]}]\n", encoding="utf-8")
            rex_export.export(out, repo=repo, commit="a", check=None)
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}]}]\n", encoding="utf-8")
            (repo / "data/collected/retired_ids.yaml").write_text(
                "retired:\n  GHR-A-02: {date: 2026-12-12, note: test}\n", encoding="utf-8")
            self.assertEqual(rex_export.export(out, repo=repo, commit="b", check=None)["rex_commit"], "b")

    def test_previous_manifest_without_ids_is_not_compared(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            out.mkdir()
            (out / "manifest.json").write_text('{"rex_commit": "old", "exported": "x", "files": []}', encoding="utf-8")
            self.assertEqual(rex_export.export(out, repo=repo, commit="b", check=None)["rex_commit"], "b")

    def test_previous_can_name_another_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            prev = Path(tmp) / "hub_manifest.json"
            prev.write_text(json.dumps({"ids": ["GONE-01"]}), encoding="utf-8")
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None, previous=prev)
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd local && python -m pytest tests/test_rex_export.py -q -p no:cacheprovider -k "ids or previous or retired"`
Expected: FAIL, with `KeyError: 'ids'` and `TypeError: ... unexpected keyword argument 'previous'`.

- [ ] **Step 3: Implement**

At the top of `rex_export.py`, next to the other generator imports:

```python
import frozen_ids  # noqa: E402  (published IDs and the retirement record; CLAUDE.md "IDs are frozen")
```

Add a helper above `export()`:

```python
def frozen_id_problems(repo: Path, previous: Path | None) -> tuple[list[str], list[str]]:
    """(problems, current IDs). previous is an earlier export's manifest.json; one without "ids" (an export made before
    this guard) is not compared, but a retired ID in use is still a problem."""
    current = frozen_ids.published_ids(repo / "data/collected/catalog")
    retired = frozen_ids.retired_ids(repo / "data/collected/retired_ids.yaml")
    before = set()
    if previous is not None and Path(previous).is_file():
        before = set(json.loads(Path(previous).read_text(encoding="utf-8")).get("ids") or [])
    return frozen_ids.id_problems(before, current, retired), sorted(current)
```

In `export()`:
- Add the parameter `previous: Path | None = None`.
- Right after the `problems = check(repo)` block raises, add:

```python
    if previous is None and (Path(out) / "manifest.json").is_file():
        previous = Path(out) / "manifest.json"
    id_problems, ids = frozen_id_problems(repo, previous)
    if id_problems:
        raise ExportError(f"published IDs changed without a retirement record ({len(id_problems)}):\n"
                          + "\n".join(id_problems[:200]))
```

- In the manifest dict (lines 376-377), add `"ids": ids` after `"files": files`.

In `main()`:

```python
    ap.add_argument("--previous", type=Path, help="an earlier export's manifest.json to compare published IDs with "
                    "(default: <out>/manifest.json); the Hub's content/manifest.json is the published state")
```

Pass `previous=args.previous` to `export(...)`.

Docstring: add point 4: "4. Frozen IDs. Area, process and step IDs in the previous export's manifest (or `--previous`)
must still be in the catalogs or be listed in data/collected/retired_ids.yaml; a retired ID must not be reused."

- [ ] **Step 4: Run the export tests**

Run: `cd local && python -m pytest tests/test_rex_export.py tests/test_frozen_ids.py -q -p no:cacheprovider`
Expected: all pass (43 existing + 5 new + 8).

- [ ] **Step 5: Dry run against the real repository and the Hub's published state**

Run (the Hub manifest has no `ids` yet, so this run only checks for reuse):
`python local/generator/rex_export.py --out "<scratchpad>/export-ids" --previous ../business-process-hub/content/manifest.json`
Expected: `... files from REX <commit>`, and `manifest.json` has `ids`. Report the size of `manifest.json` before and
after.

- [ ] **Step 6: Commit**

```bash
git add local/generator/rex_export.py local/tests/test_rex_export.py
git commit -m "rex export: refuse when a published ID disappears without a retirement record"
```

### Task 3: L4 citation report

**Files:**
- Create: `local/generator/citation_check.py`
- Test: `local/tests/test_citation_check.py`

**Interfaces:**
- Consumes:
  - `rag.parsers.page_map.read_pdf_texts(pdf) -> list[str]`
  - `rag.parsers.page_map.build_page_map(texts) -> list[int | None]`
  - `rag.parsers.page_map.pdf_index_for(printed, page) -> (int | None, bool)`
  - `training_step_pages.words(text) -> list[str]`
  - `layout.load_yaml`
- Produces:
  - `step_score(name: str, page_text: str, idf: dict[str, float]) -> float`: the IDF-weighted share of the step's
    words found on the page, from 0 to 1.
  - `idf_weights(texts: list[str]) -> dict[str, float]`
  - `check_catalog(cat: dict, texts: list[str], printed: list, threshold: float) -> list[dict]`: one row per flagged
    step: `{"process", "step", "page", "score", "reason"}`.
  - `ref_problems(cat: dict) -> list[dict]`: refs that steps cite but that lack a `release` or a `url`.
  - CLI: `python generator/citation_check.py --catalog <yaml> [--threshold 0.34] [--csv <path>] [--strict]`. It
    exits 0 by default and 1 with `--strict` when anything is flagged. It reads catalogs and the public Oracle PDFs
    only, and writes nothing into the repo.

**What is checked.** Only processes with `status: l4-draft`. Reviewed processes were checked by a person, and skeletons
have no steps. A step with `page` (and no `doc`) is scored against the guide `guide.source_file`, on its printed page
and the next one, because a section often continues. A step with `ref` has its ref checked for `release` and `url`.
Steps with `doc` + `page` are counted as "not checked" and reported in the summary.

- [ ] **Step 1: Write the failing tests** (synthetic text; no real PDF)

```python
# local/tests/test_citation_check.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import citation_check as cc  # noqa: E402

PAGES = ["Front matter", "Manage absence plans\nCreate an absence plan and enter the accrual rules\n1",
         "Approve absence requests\nRoute the request to the line manager for approval\n2"]
PRINTED = [None, 1, 2]


def cat(steps, status="l4-draft", refs=None):
    return {"guide": {"id": "ABS", "source_file": "x.pdf"}, "refs": refs or {},
            "areas": [{"id": "ABS-A", "processes": [{"id": "ABS-A-01", "status": status, "steps": steps}]}]}


class ScoreTests(unittest.TestCase):
    def test_matching_page_scores_high_and_other_page_low(self):
        idf = cc.idf_weights(PAGES)
        self.assertGreater(cc.step_score("Create an absence plan", PAGES[1], idf), 0.6)
        self.assertLess(cc.step_score("Create an absence plan", PAGES[2], idf), 0.2)

    def test_step_with_no_scorable_words_scores_one(self):
        self.assertEqual(cc.step_score("Start", PAGES[1], cc.idf_weights(PAGES)), 1.0)


class CheckCatalogTests(unittest.TestCase):
    def test_wrong_page_is_flagged(self):
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Route the request to the line manager", "page": 1}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual([(r["step"], r["reason"]) for r in rows], [])   # page 1 + next page 2 covers it
        # pdf_index_for estimates an unmapped page from the offset; page 99 lands past the end of the guide
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Route the request to the line manager", "page": 99}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual(rows[0]["reason"], "printed page not in the guide")

    def test_unrelated_text_is_flagged_low_score(self):
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Reconcile supplier invoices", "page": 1}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual(rows[0]["reason"], "low match")
        self.assertEqual(rows[0]["process"], "ABS-A-01")

    def test_reviewed_processes_and_events_are_skipped(self):
        steps = [{"id": "S00", "name": "Start: x", "type": "startEvent", "page": 1},
                 {"id": "S01", "name": "Reconcile supplier invoices", "page": 1}]
        self.assertEqual(cc.check_catalog(cat(steps, status="reviewed"), PAGES, PRINTED, 0.34), [])
        self.assertEqual(len(cc.check_catalog(cat(steps), PAGES, PRINTED, 0.34)), 1)


class RefTests(unittest.TestCase):
    def test_cited_ref_without_release_or_url_is_flagged(self):
        c = cat([{"id": "S01", "name": "x", "ref": "nv"}], refs={"nv": {"title": "Navigator", "url": "https://x"}})
        self.assertEqual([r["reason"] for r in cc.ref_problems(c)], ["ref nv has no release"])

    def test_uncited_ref_is_ignored(self):
        self.assertEqual(cc.ref_problems(cat([], refs={"nv": {"title": "x"}})), [])
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd local && python -m pytest tests/test_citation_check.py -q -p no:cacheprovider`
Expected: FAIL with `ModuleNotFoundError: No module named 'citation_check'`.

- [ ] **Step 3: Implement**

```python
# local/generator/citation_check.py
"""Report L4 steps whose cited printed page does not look like the step (a review aid; it changes nothing).

CLAUDE.md: every L4 step cites a printed page of a guide, or a help topic with its release and URL. This report scores
each l4-draft step's name against the text of its printed page and the next one, using IDF-weighted word overlap
(training_step_pages.words). A low score is a prompt for a person to look, not proof of a wrong citation. Reviewed
processes are not checked: a person has checked them. Reads catalogs and the public Oracle guide PDFs only."""
import argparse
import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout import load_yaml  # noqa: E402
from rag.parsers.page_map import build_page_map, pdf_index_for, read_pdf_texts  # noqa: E402
from training_step_pages import words  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PDF_DIR = REPO / "data" / "collected" / "source" / "oracle_pdf"
EVENTS = {"startEvent", "endEvent", "exclusiveGateway", "parallelGateway", "inclusiveGateway"}
DEFAULT_THRESHOLD = 0.34   # provisional; Step 5 calibrates it on reviewed processes


def idf_weights(texts: list[str]) -> dict[str, float]:
    m = len(texts)
    df: dict[str, int] = {}
    for t in texts:
        for w in set(words(t)):
            df[w] = df.get(w, 0) + 1
    return {w: math.log(1 + m / n) for w, n in df.items()}


def step_score(name: str, page_text: str, idf: dict[str, float]) -> float:
    terms = set(words(name))
    if not terms:
        return 1.0
    default = max(idf.values(), default=1.0)
    total = sum(idf.get(w, default) for w in terms)
    on_page = set(words(page_text))
    return sum(idf.get(w, default) for w in terms if w in on_page) / total


def check_catalog(cat: dict, texts: list[str], printed: list, threshold: float) -> list[dict]:
    idf = idf_weights(texts)
    rows = []
    for area in cat.get("areas") or []:
        for proc in area.get("processes") or []:
            if proc.get("status") != "l4-draft":
                continue
            for st in proc.get("steps") or []:
                if st.get("type") in EVENTS or "page" not in st or "doc" in st:
                    continue
                row = {"process": proc["id"], "step": st["id"], "page": st["page"]}
                idx, _ = pdf_index_for(printed, int(st["page"]))
                if idx is None or not 0 <= idx < len(texts):
                    rows.append({**row, "score": 0.0, "reason": "printed page not in the guide"})
                    continue
                text = texts[idx] + "\n" + (texts[idx + 1] if idx + 1 < len(texts) else "")
                score = round(step_score(st.get("name", ""), text, idf), 2)
                if score < threshold:
                    rows.append({**row, "score": score, "reason": "low match"})
    return rows


def ref_problems(cat: dict) -> list[dict]:
    cited = {st["ref"] for area in cat.get("areas") or [] for proc in area.get("processes") or []
             for st in proc.get("steps") or [] if "ref" in st}
    rows = []
    for key in sorted(cited):
        ref = (cat.get("refs") or {}).get(key) or {}
        for field in ("release", "url"):
            if not ref.get(field):
                rows.append({"process": "", "step": "", "page": "", "score": "", "reason": f"ref {key} has no {field}"})
    return rows


def not_checked(cat: dict) -> int:
    return sum(1 for area in cat.get("areas") or [] for proc in area.get("processes") or []
               if proc.get("status") == "l4-draft" for st in proc.get("steps") or [] if "doc" in st)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalog", required=True, type=Path)
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    ap.add_argument("--csv", type=Path, help="write the flagged rows here (outside the repository)")
    ap.add_argument("--strict", action="store_true", help="exit 1 when anything is flagged")
    a = ap.parse_args(argv)
    cat = load_yaml(a.catalog)
    pdf = PDF_DIR / cat["guide"]["source_file"]
    if not pdf.is_file():
        print(f"guide PDF not found: {pdf}", file=sys.stderr)
        return 2
    texts = read_pdf_texts(pdf)
    rows = check_catalog(cat, texts, build_page_map(texts), a.threshold) + ref_problems(cat)
    for r in rows:
        print(f"{r['process']}/{r['step']}\tpage {r['page']}\t{r['score']}\t{r['reason']}")
    print(f"{cat['guide']['id']}: {len(rows)} flagged, {not_checked(cat)} doc-cited steps not checked")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["process", "step", "page", "score", "reason"])
            w.writeheader()
            w.writerows(rows)
    return 1 if a.strict and rows else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `cd local && python -m pytest tests/test_citation_check.py -q -p no:cacheprovider`
Expected: 7 passed. If `words()` drops a word these tests rely on (it removes its STOP set and words under 3
letters), change the test sentences, not the scorer.

- [ ] **Step 5: Calibrate the threshold on reviewed work (report to the user and change nothing)**

`reviewed` processes are skipped by design, so for calibration only, run with a temporary local edit that also accepts
`reviewed`. Do not commit that edit. Run it on the two catalogs with the most `reviewed` processes
(`grep -c "status: reviewed" data/collected/catalog/*.yaml | sort -t: -k2 -n | tail -2`). Report:
- the score distribution as deciles;
- the share of reviewed steps that would be flagged at 0.25, 0.34 and 0.45.

Pick the threshold that flags at most 5% of reviewed steps, set `DEFAULT_THRESHOLD`, and say which value was chosen
and why.

- [ ] **Step 6: Commit**

```bash
git add local/generator/citation_check.py local/tests/test_citation_check.py
git commit -m "citation check: report l4-draft steps whose printed page does not match, and refs without release or URL"
```

### Task 4: Pre-commit check

**Files:**
- Create: `local/generator/precommit_check.py`
- Create: `.githooks/pre-commit`
- Modify: `.github/workflows/ci.yml` (the `local-fast` job runs the new tests through Task 5's tier)
- Test: `local/tests/test_precommit_check.py`

**Interfaces:**
- Consumes: `frozen_ids.catalog_ids`, `frozen_ids.retired_ids`, `frozen_ids.id_problems` (Task 1), and
  `id_check.check_repository() -> (errors, warnings)`.
- Produces:
  - `private_problems(paths: list[str]) -> list[str]`: a staged path in a private data folder, or a `.env` file.
  - `removed_id_problems(changed: dict[str, tuple[str | None, str | None]], retired: set[str]) -> list[str]`. The
    argument maps a catalog path to `(HEAD text or None, staged text or None)`.
  - `main(argv=None, run=subprocess.run) -> int`
  - The hook runs `python local/generator/precommit_check.py`.

**What it checks, on staged files only:**
1. No staged path under `data/collected/<private folder>/`. The private folders are `rex_export.PRIVATE`: answers,
   questionnaires, facts, policy, reviews, prefill and uploaded. No staged `.env` or `.env.*` file anywhere.
2. Each staged catalog (`data/collected/catalog/*.yaml`) passes `rexflow.py --catalog <c> --roles
   data/collected/roles/oracle_roles.yaml --check`.
3. No area, process or step ID is removed from a staged catalog unless the staged `retired_ids.yaml` lists it.
4. When a catalog, `applications.yaml`, `discovery.yaml` or `pillars` file is staged, `id_check.check_repository()`
   reports no errors.

- [ ] **Step 1: Write the failing tests**

```python
# local/tests/test_precommit_check.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
import precommit_check as pc  # noqa: E402

OLD = "areas: [{id: A-B, processes: [{id: A-B-01, steps: [{id: S00}]}, {id: A-B-02}]}]\n"
NEW = "areas: [{id: A-B, processes: [{id: A-B-01, steps: [{id: S00}]}]}]\n"


class PrivateTests(unittest.TestCase):
    def test_private_folders_and_env_files_are_refused(self):
        bad = ["data/collected/answers/c2c.yaml", "data/collected/Facts/x.yaml", "server/.env",
               ".env.local", "data/collected/uploaded/a.pdf"]
        self.assertEqual(len(pc.private_problems(bad)), len(bad))

    def test_ordinary_paths_pass(self):
        self.assertEqual(pc.private_problems(["data/collected/catalog/c2c.yaml", "local/generator/x.py",
                                              "docs/policy_notes_for_devs.md", ".github/workflows/ci.yml"]), [])


class RemovedIdTests(unittest.TestCase):
    def test_removed_process_is_refused(self):
        probs = pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, NEW)}, set())
        self.assertEqual(len(probs), 1)
        self.assertIn("A-B-02", probs[0])

    def test_retired_removal_and_new_files_pass(self):
        self.assertEqual(pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, NEW)}, {"A-B-02"}), [])
        self.assertEqual(pc.removed_id_problems({"data/collected/catalog/a.yaml": (None, NEW)}, set()), [])

    def test_deleted_catalog_needs_every_id_retired(self):
        probs = pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, None)}, set())
        self.assertEqual(len(probs), 4)
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd local && python -m pytest tests/test_precommit_check.py -q -p no:cacheprovider`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement**

```python
# local/generator/precommit_check.py
"""Checks on the staged files before a commit (.githooks/pre-commit runs this). Enable once per clone with:
    git config core.hooksPath .githooks
It refuses: a working paper or .env file staged by force; a catalog that fails rexflow --check; an area, process or
step ID removed without a line in data/collected/retired_ids.yaml (CLAUDE.md: IDs are frozen); an ID clash from
id_check. Nothing is changed; fix the files and commit again."""
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frozen_ids  # noqa: E402
from layout import load_yaml  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PRIVATE = ("answers", "questionnaires", "facts", "policy", "reviews", "prefill", "uploaded")   # rex_export.PRIVATE
CATALOG = "data/collected/catalog/"
ROLES = "data/collected/roles/oracle_roles.yaml"
ID_FILES = ("data/collected/applications.yaml", "data/collected/discovery.yaml", "data/collected/pillars")


def private_problems(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        parts = PurePosixPath(p).parts
        if parts[-1].lower() == ".env" or parts[-1].lower().startswith(".env."):
            out.append(f"{p}: .env files are never committed")
        elif parts[:2] == ("data", "collected") and len(parts) > 3 and parts[2].lower().startswith(PRIVATE):
            out.append(f"{p}: working papers stay in git-ignored folders")
    return out


def _ids(text: str | None) -> set[str]:
    return frozen_ids.catalog_ids(load_yaml(text)) if text else set()


def removed_id_problems(changed: dict, retired: set[str]) -> list[str]:
    out = []
    for path, (before, after) in sorted(changed.items()):
        out += [f"{path}: {p}" for p in frozen_ids.id_problems(_ids(before), _ids(after), retired)
                if "now missing" in p]
    return out


def _git(*args, run=subprocess.run) -> str | None:
    r = run(["git", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def main(argv=None, run=subprocess.run) -> int:
    staged = (_git("diff", "--cached", "--name-only", "--diff-filter=ACMRD", run=run) or "").split()
    problems = private_problems(staged)
    catalogs = [p for p in staged if p.startswith(CATALOG) and p.count("/") == 3 and p.endswith(".yaml")]
    for c in catalogs:
        if (REPO / c).is_file():
            r = run([sys.executable, str(REPO / "local/generator/rexflow.py"), "--catalog", str(REPO / c),
                     "--roles", str(REPO / ROLES), "--check"], cwd=REPO, capture_output=True, text=True)
            if r.returncode:
                problems.append(f"{c}: rexflow --check failed\n{(r.stderr or r.stdout).strip()[:2000]}")
    changed = {c: (_git("show", f"HEAD:{c}", run=run), _git("show", f":{c}", run=run)) for c in catalogs}
    retired_text = _git("show", ":data/collected/retired_ids.yaml", run=run)
    retired = set(((load_yaml(retired_text) or {}).get("retired") or {}).keys()) if retired_text else set()
    problems += removed_id_problems(changed, retired)
    if catalogs or any(p.startswith(ID_FILES) for p in staged):
        import id_check
        errors, _warnings = id_check.check_repository()
        problems += [f"id_check: {e}" for e in errors]
    for p in problems:
        print(f"pre-commit: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
```

```sh
#!/bin/sh
# .githooks/pre-commit: enable once per clone with  git config core.hooksPath .githooks
exec python local/generator/precommit_check.py
```

`rexflow --check` reads the working-tree file, not the staged copy. The docstring says so. Partial staging of a catalog
is rare here, and reading the staged copy would need a temporary file.

- [ ] **Step 4: Run the tests to see them pass**

Run: `cd local && python -m pytest tests/test_precommit_check.py -q -p no:cacheprovider`
Expected: 5 passed.

- [ ] **Step 5: Try the hook by hand**

```bash
git config core.hooksPath .githooks
python local/generator/precommit_check.py; echo "exit=$?"     # with nothing staged
```
Expected: `exit=0`. Then stage one catalog with no change in content (`git add data/collected/catalog/pos-pls.yaml`)
and run it again. Expected: `exit=0` within a few seconds. Report the time.

- [ ] **Step 6: Commit**

```bash
git add local/generator/precommit_check.py local/tests/test_precommit_check.py .githooks/pre-commit
git update-index --chmod=+x .githooks/pre-commit
git commit -m "pre-commit check: working papers, rexflow --check, frozen IDs and id_check on staged files"
```

### Task 5: Fast and slow test tiers

**Files:**
- Create: `local/tests/conftest.py`
- Create: `local/tests/test_tiers.py`
- Modify: `.github/workflows/ci.yml` (the `local-fast` job)

**Interfaces:**
- Produces:
  - The markers `slow` (a file that takes more than 30 s) and `needs_data` (a file that needs a git-ignored data
    folder and fails on a clean checkout).
  - The fast tier is `python -m pytest tests -q -m "not slow and not needs_data"`.
  - `conftest.SLOW: set[str]` and `conftest.NEEDS_DATA: set[str]` hold test file names.

- [ ] **Step 1: Measure every test file (long: about an hour; run in the background)**

```bash
cd local && python -m pytest tests -q -p no:cacheprovider --junitxml="<scratchpad>/junit.xml" > "<scratchpad>/full.log" 2>&1
python - "<scratchpad>/junit.xml" <<'EOF'
import sys, collections, xml.etree.ElementTree as ET
t = collections.Counter()
for case in ET.parse(sys.argv[1]).iter("testcase"):
    t[case.get("classname", "?").split(".")[0]] += float(case.get("time", 0))
for name, secs in t.most_common():
    print(f"{secs:8.1f}  {name}")
EOF
```
The classname's first part is the module, `test_<name>`. Files over 30 s go in `SLOW`, as `test_<name>.py`.

- [ ] **Step 2: Find the files that need data**

```bash
git clone --quiet . "<scratchpad>/tier-clone"
cd "<scratchpad>/tier-clone/local"
for f in tests/test_*.py; do timeout 300 python -m pytest "$f" -q -p no:cacheprovider -x >/dev/null 2>&1 || echo "$(basename $f)"; done
```
Each file printed goes in `NEEDS_DATA`. The six files the CI `local-fast` job runs today must not be printed. If one is,
stop and report.

- [ ] **Step 3: Write the failing guard test**

```python
# local/tests/test_tiers.py
"""The tier lists in conftest.py name real test files, so a renamed file cannot drop out of its tier unnoticed."""
import unittest
from pathlib import Path

import conftest

HERE = Path(__file__).resolve().parent


class TierTests(unittest.TestCase):
    def test_every_listed_file_exists(self):
        for name in sorted(conftest.SLOW | conftest.NEEDS_DATA):
            with self.subTest(name=name):
                self.assertTrue((HERE / name).is_file())

    def test_ci_fast_files_are_in_the_fast_tier(self):
        fast = {"test_layout_placement.py", "test_rex_export.py", "test_yaml_loader.py", "test_rag_store.py",
                "test_rag_search.py", "test_rag_synonyms.py", "test_frozen_ids.py", "test_precommit_check.py",
                "test_citation_check.py", "test_tiers.py"}
        self.assertFalse(fast & (conftest.SLOW | conftest.NEEDS_DATA))
```

Run: `cd local && python -m pytest tests/test_tiers.py -q -p no:cacheprovider`
Expected: FAIL with `ModuleNotFoundError: No module named 'conftest'`.

- [ ] **Step 4: Implement `conftest.py`**, using the names from Steps 1 and 2

```python
# local/tests/conftest.py
"""Test tiers. The fast tier (-m "not slow and not needs_data") runs in CI and before a commit; the full suite runs on
the workstation, where the git-ignored data folders exist. Re-measure (plan 2026-12-12, Task 5 Steps 1-2) when a file
moves past 30 s. test_tiers.py checks that every name here is a real file."""
from pathlib import Path

import pytest

SLOW = {
    # file names from Step 1 (more than 30 s), one per line, sorted
}
NEEDS_DATA = {
    # file names from Step 2 (fail on a clean checkout), one per line, sorted
}


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: the file takes more than 30 s (conftest.SLOW)")
    config.addinivalue_line("markers", "needs_data: the file needs git-ignored data folders (conftest.NEEDS_DATA)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        name = Path(str(item.fspath)).name
        if name in SLOW:
            item.add_marker(pytest.mark.slow)
        if name in NEEDS_DATA:
            item.add_marker(pytest.mark.needs_data)
```

The two sets hold measured values, so they are filled in from Steps 1 and 2. An empty set is valid only if the
measurement found nothing.

- [ ] **Step 5: Use the tier in CI**

In `.github/workflows/ci.yml`, job `local-fast`, replace the pytest step with:

```yaml
      - run: cd local && python -m pytest tests -q -p no:cacheprovider -m "not slow and not needs_data"
```

Update the job's comment to say that the tier comes from `local/tests/conftest.py`.

- [ ] **Step 6: Verify**

Run: `cd "<scratchpad>/tier-clone" && git pull -q && cd local && time python -m pytest tests -q -p no:cacheprovider -m "not slow and not needs_data"`
Expected: all pass on the clean clone, in under 5 minutes. Report the count and the time. Then push on a branch and
confirm both CI jobs pass with `gh run list --branch <branch> --limit 2`.

- [ ] **Step 7: Commit**

```bash
git add local/tests/conftest.py local/tests/test_tiers.py .github/workflows/ci.yml
git commit -m "tests: fast and slow tiers by marker; CI runs the fast tier"
```

---

## Order and dependencies

Task 1 comes before Tasks 2 and 4. Tasks 3 and 5 are independent. Task 5 runs last because its fast-file list includes
the new test files. The full measurement in Task 5 Step 1 takes about an hour; start it in the background early.

## Decisions for the user (asked before the task that needs them)

- Task 2: should the export compare against the Hub's `content/manifest.json` by default, when the Hub checkout is
  next to REX? The plan uses `<out>/manifest.json` plus an explicit `--previous`. The Hub manifest is the true
  published state.
- Task 3: the threshold chosen in Step 5, and whether the report should later run in CI with `--strict`. The plan
  keeps it report-only.
