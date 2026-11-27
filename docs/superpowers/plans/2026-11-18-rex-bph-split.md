# REX / BPH Repository Split Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split `rojobot/business-process-discovery` into `rojobot/application_knowledge_base` (REX) and
`rojobot/business-process-hub` (BPH), with BPH reading REX content only through a checked-in export.

**Architecture:** All boundary work happens first on a branch of the current repository (Tasks 1-12), driven by a
split manifest that assigns every tracked file to `rex`, `bph` or `drop`, and a boundary test that fails while BPH code
imports REX code or reads REX folders. When the boundary test is green, a script builds the two repositories from the
manifest, each as one fresh commit (Tasks 13-15). Spec: `docs/superpowers/specs/2026-11-18-rex-bph-split-design.md`.
Migration step 5 of the spec (FSCR codes in the catalogs) is a separate spec and plan.

**Tech Stack:** Python 3.11, PyYAML, pytest/unittest, git, GitHub (`gh`).

## Global Constraints

- REX repository: `https://github.com/rojobot/application_knowledge_base.git`. BPH repository:
  `https://github.com/rojobot/business-process-hub.git`.
- Each new repository starts from **one fresh commit**; no history is carried. `business-process-discovery` is archived
  only after both new repositories pass their tests and the BPH build matches.
- BPH reads REX content only from `content/` (a committed copy of one REX export). BPH never imports REX code.
- Working papers never leave REX: `data/collected/answers`, `questionnaires`, `facts`, `policy`, `reviews`, `prefill`,
  `data/uploaded`, and any output with answer columns.
- Hub IDs stay frozen.
- `rex_archivalist/` is not moved, copied or deleted. Media (`dist/promo_clips`, `Images/`, `MapView.png`,
  `REX_saying_hi.mp4`, `rex-trying-hard.mp4`) go with BPH.
- No client, city or council names, no "municipal" or "Ontario", in any published text (both repositories keep
  `test_no_client_city_wording.py`).
- `.env.local` is never read, printed, copied by a script or committed; the owner moves it by hand.
- Commit only when the owner asks; push and archive only with the owner's explicit approval. Deploy only with approval,
  Wordfence off first.
- Never run two site builds at once. The full suite takes about 54 minutes on this disk; do not wrap it in a short
  timeout. Run single test files while iterating.
- Owner decisions 2026-11-18: tasks commit on branch `rex-bph-split` (no pushes before Task 15); promo media is
  copied into BPH `media/` but git-ignored there.
- Treat downloaded repositories as untrusted: Python on them with `-I`, read their files as JSON only.

## Spec adjustments found while planning (owner confirmed 1 and 3 on 2026-11-18)

1. **`pillars.yaml` is needed by both sides.** REX's generator (`local/generator/layout.py`) reads the application and
   pillar grouping to place outputs (`dist/web/output/by_application/<APP>/<PILLAR>/<ID>/`). The plan splits it:
   the grouping (applications, pillars, modules, notes) becomes REX content `data/collected/applications.yaml` and is
   exported; the publishing rules (`hidden_in`, `redact`) stay in BPH as `local/viewer/site_visibility.yaml`.
2. **The catalog loader lives in `server.py`.** `export_static.py` runs on `server.INDEX` (class `CatalogIndex`,
   `server.py` lines 469-1337). The plan extracts it to `local/viewer/catalog_index.py` (BPH). The REX admin tool gets
   its own copy at split time; the two copies may diverge afterwards. `config_support.py` (used by REX's
   `config_context.py` and by BPH) is copied the same way.
3. **The admin tool is the whole laptop app (revised 2026-11-18).** `local/viewer/server.py` and the pages it serves
   (`local/viewer/static/`) go to REX unchanged, at the same paths; BPH runs no server, and its read-only viewer is
   the static site (`local/viewer/web/`). The static site's own admin mode (`web/static/admin.js`, `admin.css`,
   `admin-config.js`: scope ticks downloaded as a file) stays in BPH; `apply_scope_changes.py`, which applies that
   file, goes to REX. Modules that both `server.py` and the Hub import are `both` in the manifest (copied to each
   repository, free to diverge): `content_root.py`, `catalog_index.py`, `visibility.py`, `site_visibility.yaml`,
   `app_overview.py`, `identity.py`, `config_support.py`, `training_links_store.py`, `viewer_maps.py`,
   `legacy_map.py`, `process_markdown.py`. The server sections of `docs/Hosting_Guide.md` move to a REX
   `docs/Admin_Tool_Hosting.md`.

4. **The catalog reader and diagram renderer are shared (owner, 2026-11-18).** `CatalogIndex` needs `rexflow.load`,
   `rexflow.Handovers` and `rexflow.mermaid_flow`, so `local/generator/rexflow.py`, `diagram_check.py` and `layout.py`
   are `both`: copied into BPH at the same paths, free to diverge. The rule is "BPH never imports from a REX checkout"
   rather than "never runs REX-written code". `layout.py` resolves its data root the way `content_root.py` does
   (`content/` when it holds `manifest.json`, else `data/collected`), so the BPH copy reads `content/`. BPH files may
   name `local/generator` on `sys.path`; the boundary import check still fails on any REX-only module.

## File Structure

| File | Side | Responsibility |
|---|---|---|
| `tools/split/manifest.yaml` | drop | Glob rules: every tracked path to `rex`, `bph`, `both` or `drop` |
| `tools/split/manifest.py` | drop | `side(path)`, `assignments(paths)`, `unassigned(paths)` |
| `tools/split/make_repos.py` | drop | Build the two repository folders from the manifest |
| `tools/split/compare_builds.py` | drop | Compare two built sites, ignoring build stamps |
| `local/tests/test_split_manifest.py` | drop | Every tracked file has exactly one side |
| `local/tests/test_split_boundaries.py` | drop | BPH code does not import REX modules or read REX folders, and the reverse |
| `local/viewer/content_root.py` | both | `CONTENT` root: `BPH_CONTENT` env, else `content/`, else `data/collected` |
| `local/viewer/catalog_index.py` | both | `CatalogIndex` and the flag/scope readers, moved out of `server.py` |
| `local/viewer/site_visibility.yaml` | both | `hidden_in` and `redact` per application |
| `data/collected/applications.yaml` | rex | Application, pillar and module grouping |
| `local/tests/test_admin_split.py` | rex | The laptop app is REX; no BPH file imports `server` |
| `docs/Admin_Tool_Hosting.md` | rex | Hosted mode of `server.py`, moved out of the Hosting Guide |
| `local/generator/rex_export.py` | rex | `rex export --out`: publishable content plus `manifest.json`, with guard |
| `local/viewer/sync_content.py` | bph | Copy a REX export into `content/` after checking its manifest |

---

### Task 1: Split manifest and its test

**Files:**
- Create: `tools/split/manifest.yaml`
- Create: `tools/split/manifest.py`
- Test: `local/tests/test_split_manifest.py`

**Interfaces:**
- Produces: `manifest.side(path: str) -> str` (one of `rex`, `bph`, `both`, `drop`; raises `KeyError` when no rule
  matches); `manifest.unassigned(paths) -> list[str]`; `manifest.files_for(side: str, paths) -> list[str]` (a `both`
  path is in each side).

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_split_manifest.py
"""Every tracked file is assigned to one side of the REX / BPH split (plan 2026-11-18-rex-bph-split, Task 1)."""
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "split"))

import manifest  # noqa: E402


def tracked() -> list:
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


class ManifestTests(unittest.TestCase):
    def test_every_tracked_file_has_a_side(self):
        self.assertEqual(manifest.unassigned(tracked()), [])

    def test_known_paths(self):
        self.assertEqual(manifest.side("data/collected/catalog/ghr.yaml"), "rex")
        self.assertEqual(manifest.side("data/collected/answers/ghr_answers.xlsx"), "rex")
        self.assertEqual(manifest.side("local/generator/rexflow.py"), "rex")
        self.assertEqual(manifest.side("local/viewer/export_static.py"), "bph")
        self.assertEqual(manifest.side("local/viewer/web/static/app.js"), "bph")
        self.assertEqual(manifest.side("wordpress/rex-hub/rex-hub.php"), "bph")
        self.assertEqual(manifest.side("server/pyproject.toml"), "rex")
        self.assertEqual(manifest.side("tools/split/manifest.py"), "drop")
        self.assertEqual(manifest.side("local/tests/test_no_client_city_wording.py"), "both")
        self.assertEqual(manifest.side("local/viewer/server.py"), "rex")
        self.assertEqual(manifest.side("local/viewer/static/uploads.html"), "rex")
        self.assertEqual(manifest.side("local/viewer/web/static/admin.js"), "bph")
        self.assertEqual(manifest.side("local/viewer/apply_scope_changes.py"), "rex")
        self.assertEqual(manifest.side("local/viewer/visibility.py"), "both")
        self.assertEqual(manifest.side(".github/workflows/ci.yml"), "rex")
        self.assertEqual(manifest.side("docs/promo/record_shots.py"), "bph")

    def test_first_matching_rule_wins(self):
        self.assertEqual(manifest.side("local/viewer/fscr_tasks.py"), "bph")
        self.assertEqual(manifest.side("data/collected/fscr/offering_map.yaml"), "rex")

    def test_both_paths_go_to_each_side(self):
        paths = ["local/tests/test_no_client_city_wording.py", "local/generator/rexflow.py"]
        self.assertEqual(manifest.files_for("rex", paths), paths)
        self.assertEqual(manifest.files_for("bph", paths), ["local/tests/test_no_client_city_wording.py"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_split_manifest.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'manifest'`.

- [ ] **Step 3: Write the manifest module**

```python
# tools/split/manifest.py
"""Which repository each tracked path goes to in the REX / BPH split. Rules are tried in order; the first match wins."""
from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

import yaml

RULES_FILE = Path(__file__).with_name("manifest.yaml")
SIDES = ("rex", "bph", "both", "drop")


def rules(path: Path = RULES_FILE) -> list:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    out = []
    for entry in doc["rules"]:
        (pattern, side), = entry.items()
        if side not in SIDES:
            raise ValueError(f"{pattern}: unknown side {side}")
        out.append((pattern, side))
    return out


def side(path: str, table: list | None = None) -> str:
    for pattern, where in table if table is not None else rules():
        if fnmatch(path, pattern):
            return where
    raise KeyError(path)


def unassigned(paths) -> list:
    table = rules()
    missing = []
    for p in paths:
        try:
            side(p, table)
        except KeyError:
            missing.append(p)
    return missing


def files_for(which: str, paths) -> list:
    table = rules()
    return [p for p in paths if side(p, table) in (which, "both")]
```

- [ ] **Step 4: Write the rules**

```yaml
# tools/split/manifest.yaml
# REX / BPH split (plan docs/superpowers/plans/2026-11-18-rex-bph-split.md). First matching rule wins.
rules:
  - "tools/split/*": drop
  - "local/tests/test_split_*.py": drop
  - "rex_archivalist/*": drop                       # separate clone, never moved (owner 2026-11-18)
  # Shared tests and checks (each side runs its own copy)
  - "local/tests/test_no_client_city_wording.py": both
  - ".gitignore": both
  # Helpers that the laptop app (REX) and the Hub both import: copied to each side (spec adjustment 3)
  - "local/viewer/content_root.py": both
  - "local/viewer/catalog_index.py": both
  - "local/viewer/visibility.py": both
  - "local/viewer/site_visibility.yaml": both
  - "local/viewer/app_overview.py": both
  - "local/viewer/identity.py": both
  - "local/viewer/config_support.py": both
  - "local/viewer/training_links_store.py": both
  - "local/viewer/viewer_maps.py": both
  - "local/viewer/legacy_map.py": both
  - "local/viewer/process_markdown.py": both
  # REX: the laptop app (admin tool) and the scripts that work on REX data
  - "local/viewer/server.py": rex
  - "local/viewer/static/*": rex                    # the laptop app's pages (uploads, Q&A, interview, tests)
  - "local/viewer/interview_answers.py": rex        # answers are working papers
  - "local/viewer/apply_scope_changes.py": rex      # applies the scope file downloaded from the site's admin mode
  - "local/viewer/sync_rex_reference.ps1": rex
  - ".github/*": rex                                # ci.yml runs the server/ API tests; BPH gets its own CI
  - "docs/Admin_Tool_Hosting.md": rex
  # BPH: Hub code, configuration, site, WordPress, media
  - "local/viewer/fscr_tasks.py": bph               # payload half; the --project CLI moves to REX in Task 10
  - "local/viewer/fscr_map.py": bph
  - "local/viewer/web/*": bph                       # includes web/static/admin.js: the static site's admin mode
  - "local/viewer/*": bph
  - "local/wordpress/*": bph
  - "wordpress/*": bph
  - "Images/*": bph
  - "MapView.png": bph
  - "local/REX.png": bph
  - "oracle_erp_process_documentation.html": bph
  - "local/tests/test_viewer*.py": bph
  - "local/tests/test_projects*.py": bph
  - "local/tests/test_export*.py": bph
  - "local/tests/test_deploy_wp.py": bph
  - "local/tests/test_wp_*.py": bph
  - "local/tests/test_visibility*.py": bph
  - "local/tests/test_fscr_tasks.py": bph
  - "local/tests/test_projects_fscr.py": bph
  - ".claude/skills/publish-static-site/*": bph
  - "docs/Hosting_Guide.md": bph
  - "docs/BACKLOG.md": bph
  - "docs/superpowers/*": bph
  - "docs/promo/*": bph                             # promo shot recorder
  # REX: tools and knowledge base
  - "data/*": rex
  - "local/generator/*": rex
  - "local/prefill/*": rex
  - "local/build_dist.py": rex
  - "local/tests/*": rex
  - "server/*": rex
  - ".claude/*": rex
  - "docs/*": rex
  - "run_discovery.py": rex
  - "regenerate_archimate.py": rex
  - "reports/*": rex
  - "README.md": rex
  - "local/README.md": rex
  - "temp_modules.txt": drop
```

- [ ] **Step 5: Run the test; fix rules until it passes**

Run: `cd local && python -m pytest tests/test_split_manifest.py -q`
Expected: PASS. If `test_every_tracked_file_has_a_side` lists paths, add a rule for each (decide the side by the
inventory in the spec) and rerun. Then sort the tests by what they import:
`grep -lE "viewer|export_static|server|viewer_import" local/tests/*.py`. A test that loads `server.py` (directly or
through `viewer_import.py`) tests the laptop app and goes to `rex`, with `viewer_import.py`. A test of Hub modules or
the static site goes to `bph`. A test that loads `server.py` only to reach `INDEX` or the tree (today
`test_viewer_static.py`, `test_viewer_lite.py`, `test_integrations_page.py`, `test_attestations_and_tree_order.py`)
goes to `bph` and is pointed at `catalog_index` in Task 6.

The sync-conflict copies `local/viewer/process_flags-LTAO25069408SBE.yaml` and `scope_changes-LTAO25069408SBE.jsonl`
are git-ignored, so the split leaves them behind. Before Task 5, show the owner any lines that differ from the
originals and merge the ones the owner keeps.

- [ ] **Step 6: Commit (when the owner asks)**

```bash
git add tools/split/manifest.py tools/split/manifest.yaml local/tests/test_split_manifest.py
git commit -m "Split manifest: every tracked file assigned to REX or BPH"
```

---

### Task 2: Boundary test with a shrinking list of known violations

**Files:**
- Test: `local/tests/test_split_boundaries.py`

**Interfaces:**
- Consumes: `manifest.side(path)`, `manifest.files_for(side, paths)` (Task 1).
- Produces: `KNOWN` (set of `"path: imported module"` strings) that Tasks 3-11 shrink to empty.

- [ ] **Step 1: Write the test**

```python
# local/tests/test_split_boundaries.py
"""BPH code must not import REX code or read REX folders, and REX code must not import BPH code (plan Task 2).
KNOWN lists the violations not yet fixed; each task that fixes one removes it. The split (Task 13) needs KNOWN empty."""
import ast
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "split"))
import manifest  # noqa: E402

KNOWN = {
    "local/viewer/export_static.py: layout",
    "local/viewer/export_static.py: server",
    "local/viewer/export_static.py: path local/generator",
    "local/viewer/publish_static.py: path local/generator",
    "local/generator/config_context.py: config_support",
    "local/generator/layout.py: path local/viewer",
    "local/generator/rexflow.py: path local/viewer",
}
REX_FOLDERS = re.compile(r"local[/\\\"', ]+generator|[\"']generator[\"']")
BPH_FOLDERS = re.compile(r"local[/\\\"', ]+viewer|[\"']viewer[\"']")


def tracked_py() -> list:
    out = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def module_names(paths) -> set:
    return {Path(p).stem for p in paths}


def imports(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def violations() -> set:
    files = tracked_py()
    sides = {p: manifest.side(p) for p in files}
    rex_mods = module_names(p for p, s in sides.items() if s == "rex" and p.startswith("local/"))
    bph_mods = module_names(p for p, s in sides.items() if s == "bph" and p.startswith("local/"))
    found = set()
    for p, s in sides.items():
        if s not in ("rex", "bph") or not p.startswith("local/"):
            continue
        text = (REPO / p).read_text(encoding="utf-8-sig")
        other = (rex_mods - bph_mods) if s == "bph" else (bph_mods - rex_mods)
        for name in sorted(imports(REPO / p) & other):
            found.add(f"{p}: {name}")
        if s == "rex" and p.startswith("local/viewer/"):
            continue                                 # the laptop app lives in local/viewer on the REX side too
        if (REX_FOLDERS if s == "bph" else BPH_FOLDERS).search(text):
            found.add(f"{p}: path {'local/generator' if s == 'bph' else 'local/viewer'}")
    return found


class BoundaryTests(unittest.TestCase):
    def test_no_new_violations(self):
        new = violations() - KNOWN
        self.assertFalse(new, "new boundary violations:\n" + "\n".join(sorted(new)))

    def test_known_list_has_no_fixed_entries(self):
        fixed = KNOWN - violations()
        self.assertFalse(fixed, "fixed, remove from KNOWN:\n" + "\n".join(sorted(fixed)))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it and make KNOWN exact**

Run: `cd local && python -m pytest tests/test_split_boundaries.py -q`
Expected first run: one or both tests fail, printing the real list. Replace `KNOWN` with exactly the printed
violations (the starting list above is from the 2026-11-18 survey). Rerun: PASS.

- [ ] **Step 3: Commit (when the owner asks)**

```bash
git add local/tests/test_split_boundaries.py
git commit -m "Boundary test for the REX / BPH split, with the known violations listed"
```

---

### Task 3: Content root for BPH

**Files:**
- Create: `local/viewer/content_root.py`
- Modify: `local/viewer/cmdb.py:34`, `local/viewer/projects.py:33`,
  `local/viewer/itsm_requests.py:18-23`, `local/viewer/fscr_map.py:14`, `local/viewer/fscr_tasks.py:41-42`,
  `local/viewer/publish_static.py:38`, `local/viewer/export_static.py` (every `REPO / "data" / "collected"`)
- Test: `local/tests/test_content_root.py`

**Interfaces:**
- Produces: `content_root.CONTENT: Path` and `content_root.resolve(env: dict | None = None) -> Path`. Order:
  `BPH_CONTENT` environment variable; else `REPO/content` if it holds `manifest.json`; else `REPO/data/collected`.

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_content_root.py
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import content_root  # noqa: E402


class ContentRootTests(unittest.TestCase):
    def test_environment_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(content_root.resolve({"BPH_CONTENT": tmp}), Path(tmp))

    def test_content_folder_with_manifest_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "content").mkdir()
            (Path(tmp) / "content" / "manifest.json").write_text("{}", encoding="utf-8")
            self.assertEqual(content_root.resolve({}, repo=Path(tmp)), Path(tmp) / "content")

    def test_falls_back_to_data_collected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(content_root.resolve({}, repo=Path(tmp)), Path(tmp) / "data" / "collected")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_content_root.py -q`
Expected: FAIL with `No module named 'content_root'`.

- [ ] **Step 3: Write the module**

```python
# local/viewer/content_root.py
"""Where BPH reads REX content: BPH_CONTENT, else content/ (a synced REX export), else data/collected (before the split)."""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def resolve(env: dict | None = None, repo: Path = REPO) -> Path:
    env = os.environ if env is None else env
    if env.get("BPH_CONTENT"):
        return Path(env["BPH_CONTENT"])
    synced = repo / "content"
    if (synced / "manifest.json").is_file():
        return synced
    return repo / "data" / "collected"


CONTENT = resolve()
```

- [ ] **Step 4: Run the test**

Run: `cd local && python -m pytest tests/test_content_root.py -q`
Expected: PASS.

- [ ] **Step 5: Replace the hard-coded roots**

In each file listed under **Modify**, add `from content_root import CONTENT` and replace `REPO / "data" / "collected"`
with `CONTENT` (for example `cmdb.py:34` becomes `COLLECTED = CONTENT`; `itsm_requests.py:18` becomes
`ITSM_CATALOG = CONTENT / "catalog" / "itsm-svm.yaml"`). Leave string constants that are shown to users
(`cmdb.py:54 ROLES_SOURCE = "data/collected/roles/oracle_roles.yaml"`) unchanged in this task.
Leave `server.py` alone: it is REX's laptop app and keeps reading `data/collected`.
Check none are left: `grep -n 'REPO / "data" / "collected"' local/viewer/*.py | grep -v server.py` prints nothing.

- [ ] **Step 6: Run the viewer tests that read content**

Run: `cd local && python -m pytest tests/test_projects.py tests/test_fscr_tasks.py tests/test_content_root.py -q`
Expected: PASS (no `content/` exists yet, so `CONTENT` is `data/collected` and behaviour is unchanged).

- [ ] **Step 7: Commit (when the owner asks)**

```bash
git add local/viewer/content_root.py local/tests/test_content_root.py local/viewer/*.py
git commit -m "BPH reads REX content from one root (BPH_CONTENT, content/, or data/collected)"
```

---

### Task 4: Split `pillars.yaml` into REX grouping and BPH visibility

Needs the owner's confirmation of spec adjustment 1.

**Files:**
- Create: `data/collected/applications.yaml` (REX), `local/viewer/site_visibility.yaml` (BPH)
- Modify: `local/generator/layout.py:14,42-90` (read `applications.yaml`), `local/viewer/visibility.py` (read hidden_in
  and redact from `site_visibility.yaml`), every reader of `PILLARS` in `local/viewer/`
- Delete: `local/viewer/pillars.yaml` (after both readers pass)
- Test: `local/tests/test_applications_split.py`

**Interfaces:**
- Produces: `layout.APPLICATIONS = REPO / "data" / "collected" / "applications.yaml"`;
  `visibility.load_rules(applications: Path, site_rules: Path) -> dict` returning today's pillars document (applications
  with `hidden_in` and `redact` merged back in), so every existing caller keeps one dict.

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_applications_split.py
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import visibility  # noqa: E402

APPS = REPO / "data" / "collected" / "applications.yaml"
SITE = REPO / "local" / "viewer" / "site_visibility.yaml"


class SplitTests(unittest.TestCase):
    def test_grouping_has_no_publishing_rules(self):
        doc = yaml.safe_load(APPS.read_text(encoding="utf-8"))
        for app in doc["applications"]:
            self.assertNotIn("hidden_in", app)
            self.assertNotIn("redact", app)

    def test_site_rules_name_known_applications(self):
        apps = {a["id"] for a in yaml.safe_load(APPS.read_text(encoding="utf-8"))["applications"]}
        rules = yaml.safe_load(SITE.read_text(encoding="utf-8"))["applications"]
        self.assertLessEqual(set(rules), apps)

    def test_merged_document_keeps_hidden_in(self):
        merged = visibility.load_rules(APPS, SITE)
        posse = next(a for a in merged["applications"] if a["id"] == "POSSE")
        self.assertIn("hidden_in", posse)
        self.assertIn("redact", posse)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_applications_split.py -q`
Expected: FAIL (`applications.yaml` does not exist).

- [ ] **Step 3: Write the two files from `pillars.yaml`**

Run once (keeps the comments of the grouping by copying the file, then removes the two keys with a YAML round trip
only for `site_visibility.yaml`):

```bash
python - <<'EOF'
import yaml
from pathlib import Path
src = Path("local/viewer/pillars.yaml")
doc = yaml.safe_load(src.read_text(encoding="utf-8"))
rules = {a["id"]: {k: a.pop(k) for k in ("hidden_in", "redact") if k in a} for a in doc["applications"]}
rules = {k: v for k, v in rules.items() if v}
Path("data/collected/applications.yaml").write_text(
    "# Applications, pillars and modules (REX). Publishing rules are in the Hub's local/viewer/site_visibility.yaml.\n"
    + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
Path("local/viewer/site_visibility.yaml").write_text(
    "# Which site hides an application (hidden_in: local, full, lite) and how other content names it (redact).\n"
    + yaml.safe_dump({"applications": rules}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
EOF
```

Then copy the explanatory comments of `pillars.yaml` (its header and the POSSE `hidden_in` history comments) by hand
into the matching file.

- [ ] **Step 4: Add `load_rules` to `visibility.py`**

```python
def load_rules(applications: Path, site_rules: Path) -> dict:
    """The grouping (REX applications.yaml) with each application's hidden_in and redact (BPH site_visibility.yaml)
    merged in: the document pillars.yaml used to hold."""
    doc = yaml.safe_load(applications.read_text(encoding="utf-8"))
    rules = (yaml.safe_load(site_rules.read_text(encoding="utf-8")) or {}).get("applications") or {}
    for app in doc.get("applications") or []:
        app.update(rules.get(app["id"]) or {})
    return doc
```

Replace each place that loads `pillars.yaml` in `local/viewer/` (find them with
`grep -n "pillars" local/viewer/*.py`) with `load_rules(CONTENT / "applications.yaml", HERE / "site_visibility.yaml")`.
Keep the `--pillars <file>` option of `export_static.py` working by accepting a site-rules file in its place. `server.py`
(REX) loads the same way: `site_visibility.yaml` is `both`, so `hidden_in: local` still hides an application in the
laptop app.

- [ ] **Step 5: Point `layout.py` at the grouping**

In `local/generator/layout.py` replace `VIEWER / "pillars.yaml"` with
`REPO / "data" / "collected" / "applications.yaml"`, and change the docstrings that say `viewer/pillars.yaml`.

- [ ] **Step 6: Delete `pillars.yaml`, run the tests**

Run: `git rm local/viewer/pillars.yaml`, then
`cd local && python -m pytest tests/test_applications_split.py tests/test_split_boundaries.py tests/test_projects.py -q`
and the visibility tests (`grep -l visibility tests/*.py`).
Expected: PASS. Remove `local/generator/layout.py: path local/viewer` from `KNOWN` if the boundary test says it is
fixed.

- [ ] **Step 7: Commit (when the owner asks)**

```bash
git add -A data/collected/applications.yaml local/viewer/site_visibility.yaml local/viewer local/generator/layout.py local/tests
git commit -m "Applications grouping is REX content; hidden_in and redact stay with the Hub"
```

---

### Task 5: Scope flags move to REX content

**Files:**
- Move: `local/viewer/process_flags.yaml` -> `data/collected/scope/process_flags.yaml`,
  `local/viewer/scope_changes.jsonl` -> `data/collected/scope/scope_changes.jsonl`
- Modify: `local/generator/rexflow.py:614-660` (`load_scope` default path), `local/viewer/server.py:359-468`
  (`load_flags`, `load_steps_out`, `scope_log_path`, `save_flags` defaults), `local/viewer/apply_scope_changes.py`
- Test: `local/tests/test_scope_location.py`

**Interfaces:**
- Produces: `FLAGS = CONTENT / "scope" / "process_flags.yaml"` in the BPH readers; REX writes
  `data/collected/scope/process_flags.yaml`.

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_scope_location.py
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]


class ScopeLocationTests(unittest.TestCase):
    def test_flags_are_rex_content(self):
        self.assertTrue((REPO / "data" / "collected" / "scope" / "process_flags.yaml").is_file())
        self.assertFalse((REPO / "local" / "viewer" / "process_flags.yaml").exists())

    def test_readers_name_the_new_place(self):
        for rel in ("local/generator/rexflow.py", "local/viewer/server.py"):
            text = (REPO / rel).read_text(encoding="utf-8")
            self.assertNotIn('"process_flags.yaml"', text.replace('"scope" / "process_flags.yaml"', ""), rel)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_scope_location.py -q` — Expected: FAIL.

- [ ] **Step 3: Move the files and change the defaults**

```bash
mkdir -p data/collected/scope
git mv local/viewer/process_flags.yaml data/collected/scope/process_flags.yaml
git mv local/viewer/scope_changes.jsonl data/collected/scope/scope_changes.jsonl
```

In `server.py` set `FLAGS_PATH = COLLECTED / "scope" / "process_flags.yaml"` and
`SCOPE_LOG = COLLECTED / "scope" / "scope_changes.jsonl"` and use them as the defaults of the functions at lines
359-468. In `rexflow.py` `load_scope` default to `REPO / "data" / "collected" / "scope" / "process_flags.yaml"`.
Do not touch the `-LTAO25069408SBE` sync-conflict copies (git-ignored).

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_scope_location.py tests/test_split_boundaries.py -q` and
`grep -l "flags" tests/*.py | xargs python -m pytest -q`.
Expected: PASS. Remove `local/generator/rexflow.py: path local/viewer` from `KNOWN` when reported fixed.

- [ ] **Step 5: Commit (when the owner asks)**

```bash
git add -A data/collected/scope local/viewer local/generator/rexflow.py local/tests/test_scope_location.py
git commit -m "Scope flags and their change log are REX content (data/collected/scope)"
```

---

### Task 6: Extract `CatalogIndex` from `server.py`

**Files:**
- Create: `local/viewer/catalog_index.py`
- Modify: `local/viewer/server.py` (remove lines 140-1337 except the admin-only answer helpers, import from
  `catalog_index`), `local/viewer/export_static.py:1066-1075` (use `catalog_index.INDEX`)
- Test: `local/tests/test_catalog_index_module.py`

**Interfaces:**
- Produces: `catalog_index.CatalogIndex` (unchanged class), `catalog_index.INDEX` (module-level instance, as
  `server.INDEX` today), and the scope readers `load_flags`, `load_steps_out`, `save_flags`, `read_scope_log`,
  `append_scope_log`, `scope_entries`, `split_meta`, `now_stamp`, `resolve_attestations`, `pdf_offset`. `server.py`
  re-exports them (`from catalog_index import *` names listed explicitly) so its tests keep passing.

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_catalog_index_module.py
import ast
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))


class CatalogIndexModuleTests(unittest.TestCase):
    def test_export_does_not_import_server(self):
        tree = ast.parse((REPO / "local/viewer/export_static.py").read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertNotIn("server", names)

    def test_catalog_index_imports_no_generator_module(self):
        tree = ast.parse((REPO / "local/viewer/catalog_index.py").read_text(encoding="utf-8"))
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertFalse(mods & {"rexflow", "layout", "answers", "questionnaire_workbook", "render_questionnaire"})

    def test_class_is_importable(self):
        import catalog_index
        self.assertTrue(hasattr(catalog_index, "CatalogIndex"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_catalog_index_module.py -q` — Expected: FAIL.

- [ ] **Step 3: Move the code**

Cut `server.py` lines 276-1337 (from `def _text` through the end of `class CatalogIndex`) and lines 359-468 (scope
readers) into `catalog_index.py`, with the imports they use. Keep `AnswerSaveError`, `read_answer_history`,
`record_answer`, `history_view`, `save_answer` (lines 140-275) in `server.py`: they are admin code.
`catalog_index.py` is `both` (it goes to each repository), so it may import only other `both` modules and the
standard library and PyYAML: no `projects`, no `layout`, no `rexflow`. Where `CatalogIndex` calls
`ws_layout.load_yaml`, use a `load_yaml` defined in `catalog_index.py`; for the one `rexflow` use, copy the function
body into `catalog_index.py` with a comment naming its origin (`rexflow.py`, 2026-11-18). Read content through
`content_root.CONTENT` (in REX it resolves to `data/collected`). Create `INDEX = CatalogIndex()` at the end of `catalog_index.py`; in `server.py` replace the
instance with `from catalog_index import INDEX, CatalogIndex, load_flags, load_steps_out, save_flags, read_scope_log,
append_scope_log, scope_entries, split_meta, now_stamp, resolve_attestations, pdf_offset`.

In `export_static.py:1066` replace `import server` / `server.INDEX` with `import catalog_index` /
`catalog_index.INDEX`, and remove `local/viewer/export_static.py: server` from `KNOWN`. Point the Hub tests that load
`server.py` only for `INDEX` or the tree (`test_viewer_static.py`, `test_viewer_lite.py`,
`test_integrations_page.py`, `test_attestations_and_tree_order.py`) at `catalog_index` instead.

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_catalog_index_module.py tests/test_split_boundaries.py tests/test_viewer_static.py -q`
(`test_viewer_static.py` is slow; let it run). Then `python local/viewer/server.py --check`.
Expected: PASS and the check prints its usual summary. Remove fixed entries from `KNOWN`.

- [ ] **Step 5: Commit (when the owner asks)**

```bash
git add local/viewer/catalog_index.py local/viewer/server.py local/viewer/export_static.py local/tests/test_catalog_index_module.py local/tests/test_split_boundaries.py
git commit -m "CatalogIndex in its own module; the static export no longer imports the server"
```

---

### Task 7: The laptop app becomes the REX admin tool

Spec adjustment 3: `server.py` and `local/viewer/static/` go to REX whole, at the same paths. Nothing is stripped out
of the server; the work is making sure no BPH file depends on it, and moving its hosting notes.

**Files:**
- Modify: `tools/split/manifest.yaml` (rules already listed in Task 1), `docs/Hosting_Guide.md` (static site and
  WordPress only)
- Create: `docs/Admin_Tool_Hosting.md` (the `ERP_VIEWER_*` hosted-mode sections, moved from the Hosting Guide)
- Test: `local/tests/test_admin_split.py`
- Keep in place: `local/viewer/web/static/admin.js`, `admin.css`, `admin-config.js` (BPH: the static site's admin
  mode, which downloads a scope-changes file; nothing moves)

**Interfaces:**
- Produces: no BPH file imports `server` or loads `viewer_import.py`; the scope-changes file downloaded from the
  site's admin mode is applied in REX with `python local/viewer/apply_scope_changes.py <file>` (unchanged).

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_admin_split.py
"""The laptop app (server.py, static/) is REX's admin tool; the Hub depends on none of it (plan Task 7)."""
import ast
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "split"))
import manifest  # noqa: E402


def tracked_py() -> list:
    out = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


class AdminSplitTests(unittest.TestCase):
    def test_laptop_app_is_rex(self):
        for rel in ("local/viewer/server.py", "local/viewer/static/uploads.html", "local/viewer/apply_scope_changes.py",
                    "local/viewer/interview_answers.py", "local/tests/viewer_import.py"):
            self.assertEqual(manifest.side(rel), "rex", rel)

    def test_site_admin_mode_is_bph(self):
        for rel in ("local/viewer/web/static/admin.js", "local/viewer/web/static/admin-config.js"):
            self.assertEqual(manifest.side(rel), "bph", rel)

    def test_no_hub_or_shared_file_imports_the_server(self):
        bad = []
        for rel in tracked_py():
            if manifest.side(rel) not in ("bph", "both"):
                continue
            text = (REPO / rel).read_text(encoding="utf-8-sig")
            mods = set()
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Import):
                    mods |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods.add(node.module.split(".")[0])
            if mods & {"server", "viewer_import"}:
                bad.append(rel)
        self.assertEqual(bad, [])

    def test_hosting_guide_has_no_server_mode(self):
        text = (REPO / "docs" / "Hosting_Guide.md").read_text(encoding="utf-8")
        self.assertNotIn("ERP_VIEWER_AUTH", text)
        self.assertIn("ERP_VIEWER_AUTH", (REPO / "docs" / "Admin_Tool_Hosting.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_admin_split.py -q` — Expected: FAIL (`viewer_import.py` side, Hub tests
that load the server, Hosting Guide).

- [ ] **Step 3: Move the tests that load the server**

Add `"local/tests/viewer_import.py": rex` to `manifest.yaml`. Every test that loads `server.py` and is still `bph`
(the failure lists them) either moves to `rex` (it tests routes, answers, uploads, flags, hosted mode) or is pointed
at `catalog_index` (it tests the tree the Hub also builds) as Task 6 did for four of them.

- [ ] **Step 4: Split the Hosting Guide**

Move the sections about running `local/viewer/server.py` (environment table, proxy set-up, service, reload,
`--check`) to `docs/Admin_Tool_Hosting.md`, with a first line saying it is the REX admin tool. Leave the static site,
IIS (`web/README_IIS.md`) and WordPress sections in `docs/Hosting_Guide.md`, with one line pointing to the admin
guide.

- [ ] **Step 5: Run the tests and the checks**

Run: `cd local && python -m pytest tests/test_admin_split.py tests/test_split_manifest.py tests/test_split_boundaries.py -q`,
then `python local/viewer/server.py --check`. Expected: PASS and the usual check summary.

- [ ] **Step 6: Commit (when the owner asks)**

```bash
git add local/tests docs/Hosting_Guide.md docs/Admin_Tool_Hosting.md tools/split/manifest.yaml
git commit -m "The laptop app is the REX admin tool; the Hub depends on none of it"
```

---

### Task 8: Remove the remaining cross imports

**Files:**
- Modify: `local/viewer/export_static.py:31,36,60` (use `projects.load_yaml`), `local/generator/config_context.py:25`
  (import a REX copy of `config_support`), `local/viewer/publish_static.py:42` (remove `REGEN`)
- Create: `local/generator/config_support.py` (copy of `local/viewer/config_support.py` at this commit, header comment
  naming its origin)

- [ ] **Step 1: Run the boundary test to see what is left**

Run: `cd local && python -m pytest tests/test_split_boundaries.py -q`
Expected: PASS with `KNOWN` still holding the entries for these three files.

- [ ] **Step 2: Fix `export_static.py`**

Delete `sys.path.insert(0, str(HERE.parent / "generator"))` (line 36) and replace both `from layout import load_yaml`
(lines 31 and 60) with `from projects import load_yaml`.

- [ ] **Step 3: Give REX its own `config_support.py`**

```bash
cp local/viewer/config_support.py local/generator/config_support.py
```

Add at the top of the copy: `# Copied from the Hub's local/viewer/config_support.py on 2026-11-18 (REX / BPH split).`
In `config_context.py` delete the `sys.path` line that adds `local/viewer`.

- [ ] **Step 4: Take regeneration out of `publish_static.py`**

Delete `REGEN` (line 42) and the code that runs it; `--full` now only exports. The changed-catalog report stays and
says "regenerate in REX before exporting" instead of regenerating. Update the module docstring and
`.claude/skills/publish-static-site/SKILL.md` to match.

- [ ] **Step 4a: Split the tests that cross sides**

The Task 1 review found tests that import code from both sides. Each will appear in `KNOWN` as
`local/tests/<file>: <module>`. Known on 2026-11-18:
- REX tests importing BPH `export_static`: `test_app_overview.py`, `test_hide_application.py`.
- BPH tests importing REX generator code: `test_iam_catalog.py` (`id_check`), `test_legacy_apps.py` (`rexflow`),
  `test_training_pages_links.py` (`training_links`, `training_step_pages`), and possibly `test_ppm_catalog.py` and
  `test_xap_eam_catalog.py` (`rexflow`).

For each one, move the test classes that exercise the other side's code into a new file on that side
(`test_<name>_rex.py` or `test_<name>_hub.py`), and add its rule to `manifest.yaml`. A class that needs both sides,
such as a catalog check followed by a Hub render, becomes two classes with a fixture file between them, or the REX half
is dropped when the catalog check already covers it. Do not copy generator code into tests. Also drop the transitional
old-location checks in `test_scope_location.py` (the `assertFalse` on `local/viewer/process_flags.yaml` and the
`"local/viewer/server.py"` string; read `server.FLAGS` instead) so its `KNOWN` entry goes. Remove each entry from
`KNOWN` once it is fixed.

- [ ] **Step 5: Run the tests**

Run: `cd local && python -m pytest tests/test_split_boundaries.py tests/test_projects_page.py -q`, then
`grep -l publish_static tests/*.py | xargs python -m pytest -q`.
Expected: the boundary test fails only with "fixed, remove from KNOWN"; empty `KNOWN` of those entries and rerun: PASS.
`KNOWN` must now be empty except FSCR entries (Task 10).

- [ ] **Step 6: Commit (when the owner asks)**

```bash
git add local/viewer/export_static.py local/viewer/publish_static.py local/generator/config_support.py local/generator/config_context.py local/tests/test_split_boundaries.py .claude/skills/publish-static-site/SKILL.md
git commit -m "No imports across the REX / BPH boundary; publishing no longer regenerates module outputs"
```

---

### Task 9: `rex export` with its guard and manifest

**Files:**
- Create: `local/generator/rex_export.py`
- Test: `local/tests/test_rex_export.py`

**Interfaces:**
- Produces: `rex_export.export(out: Path, repo: Path = REPO, commit: str | None = None) -> dict` (the manifest);
  `rex_export.EXPORTED` (tuple of folder globs); `rex_export.PRIVATE` (tuple of folders that fail the export);
  `class ExportError(RuntimeError)`. CLI: `python local/generator/rex_export.py --out <folder>`.
  `manifest.json`: `{"rex_commit": str, "exported": "YYYY-MM-DDTHH:MM:SSZ", "files": [{"path": str, "bytes": int,
  "sha256": str}]}` with paths relative to the export folder.

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_rex_export.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))
import rex_export  # noqa: E402


def fake_repo(root: Path) -> Path:
    files = {
        "data/collected/catalog/ghr.yaml": "areas: []\n",
        "data/collected/roles/oracle_roles.yaml": "roles: {}\n",
        "data/collected/applications.yaml": "applications: []\n",
        "data/collected/scope/process_flags.yaml": "{}\n",
        "data/collected/scope/scope_changes.jsonl": '{"who": "x"}\n',
        "data/collected/fscr/offering_map.yaml": "offerings: {}\n",
        "data/collected/answers/ghr_answers.xlsx": "secret",
        "data/collected/facts/shared_facts.yaml": "secret",
        "dist/web/output/by_application/ORACLE/HCM/GHR/GHR_review.docx": "doc",
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


class ExportTests(unittest.TestCase):
    def test_exports_publishable_content_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            doc = rex_export.export(out, repo=repo, commit="abc1234")
            paths = {f["path"] for f in doc["files"]}
            self.assertIn("catalog/ghr.yaml", paths)
            self.assertIn("scope/process_flags.yaml", paths)
            self.assertNotIn("scope/scope_changes.jsonl", paths)
            self.assertIn("output/by_application/ORACLE/HCM/GHR/GHR_review.docx", paths)
            self.assertFalse(any(p.startswith(("answers/", "facts/")) for p in paths))
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "abc1234")

    def test_hashes_match_files(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            for f in rex_export.export(out, repo=repo, commit="x")["files"]:
                self.assertEqual(hashlib.sha256((out / f["path"]).read_bytes()).hexdigest(), f["sha256"])

    def test_answer_columns_in_an_output_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            bad = repo / "dist/web/output/by_application/ORACLE/HCM/GHR/GHR_answers.xlsx"
            bad.write_text("x", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="x")
            self.assertFalse((Path(tmp) / "out").exists())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_rex_export.py -q` — Expected: FAIL (`No module named 'rex_export'`).

- [ ] **Step 3: Write the exporter**

```python
# local/generator/rex_export.py
"""Export REX's publishable content for the Business Process Hub (spec 2026-11-18-rex-bph-split-design.md).

    python local/generator/rex_export.py --out <folder>

Writes catalogs, roles, applications, scope flags, FSCR knowledge and the generated outputs, with manifest.json (REX
commit, export time, path, size and SHA-256 of every file). Working papers are never exported; an output whose name
says it carries answers fails the export, and nothing is written."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXPORTED = (                      # (source under the repository, destination under the export)
    ("data/collected/catalog", "catalog"),
    ("data/collected/roles", "roles"),
    ("data/collected/scope/process_flags.yaml", "scope/process_flags.yaml"),  # not scope_changes.jsonl: it names people
    ("data/collected/fscr", "fscr"),
    ("data/collected/applications.yaml", "applications.yaml"),
    ("data/collected/reference/training_links.yaml", "reference/training_links.yaml"),  # the only exported reference
    ("data/collected/discovery.yaml", "discovery.yaml"),  # Hub tests and catalog checks read the module list (Task 8 review)
    # plus each REX doc that export_static publishes (its docs_root list, read at implementation time) -> "docs/<name>"
    # (Task 8 review: export_static, test_iam_catalog and test_mdm_page read them; Task 12 points them at CONTENT/docs
    # and empties those KNOWN entries)
    ("dist/web/output", "output"),
)
PRIVATE = ("answers", "questionnaires", "facts", "policy", "reviews", "prefill", "uploaded")
ANSWER_MARKERS = ("_answers", "answer_book", "_questionnaire")


class ExportError(RuntimeError):
    pass


def git_commit(repo: Path) -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True,
                          check=True).stdout.strip()


def _files(src: Path):
    if src.is_file():
        yield src
    elif src.is_dir():
        yield from sorted(p for p in src.rglob("*") if p.is_file())


def check_catalogs(repo: Path) -> list:
    """Run `rexflow.py --check` on every catalog that discovery.yaml lists, with its roles file. Returns problems."""
    import yaml
    doc = yaml.safe_load((repo / "data/collected/discovery.yaml").read_text(encoding="utf-8")) or {}
    problems = []
    for entry in catalog_entries(doc):           # (catalog path, roles path) pairs; see Step 3a
        run = subprocess.run([sys.executable, str(repo / "local/generator/rexflow.py"), "--catalog", str(repo / entry[0]),
                              "--roles", str(repo / entry[1]), "--check"], capture_output=True, text=True)
        if run.returncode:
            problems.append(f"{entry[0]}: {(run.stderr or run.stdout).strip()[-500:]}")
    return problems


def export(out: Path, repo: Path = REPO, commit: str | None = None, check=check_catalogs) -> dict:
    commit = commit or git_commit(repo)
    problems = check(repo) if check else []
    if problems:
        raise ExportError("catalog check failed:\n" + "\n".join(problems))
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "export"
        stage.mkdir()
        files = []
        for src_rel, dest_rel in EXPORTED:
            src = repo / src_rel
            for path in _files(src):
                rel = Path(dest_rel) / path.relative_to(src) if src.is_dir() else Path(dest_rel)
                parts = {p.lower() for p in rel.parts}
                if parts & set(PRIVATE) or any(m in path.name.lower() for m in ANSWER_MARKERS):
                    raise ExportError(f"working paper in the export: {src_rel}/{path.relative_to(src) if src.is_dir() else ''}")
                target = stage / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                data = target.read_bytes()
                files.append({"path": rel.as_posix(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        doc = {"rex_commit": commit, "exported": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "files": files}
        (stage / "manifest.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(stage, out)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Export REX's publishable content for the Hub.")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        doc = export(args.out)
    except ExportError as error:
        print(f"export refused: {error}", file=sys.stderr)
        return 1
    print(f"{args.out}: {len(doc['files'])} files from REX {doc['rex_commit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 3a: Write `catalog_entries`**

Read how `data/collected/discovery.yaml` lists each module's catalog and roles file (and how `run_discovery.py` reads
them), and write `catalog_entries(doc) -> list[tuple[str, str]]` in `rex_export.py` to return the same pairs. In the
tests above, pass `check=None` to `rex_export.export` (the fake repository has no `rexflow.py`), and add:

```python
    def test_a_failing_catalog_check_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(out, repo=repo, commit="x", check=lambda r: ["ghr.yaml: bad node"])
            self.assertFalse(out.exists())
```

and assert in `test_exports_publishable_content_only` that `reference/training_links.yaml` is exported when the fake
repository has it (add `"data/collected/reference/training_links.yaml": "modules: {}\n"` and
`"data/collected/reference/other.yaml": "x"` to `fake_repo`; only the first is exported).

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_rex_export.py -q` — Expected: PASS (4 tests).

- [ ] **Step 5: Export the real content once**

Run: `python local/generator/rex_export.py --out "<scratchpad>/rex_export"`.
Expected: a file count and the commit. If it refuses, the message names the file: rename or exclude it in `EXPORTED`,
never weaken `PRIVATE`.

- [ ] **Step 6: Commit (when the owner asks)**

```bash
git add local/generator/rex_export.py local/tests/test_rex_export.py
git commit -m "rex export: publishable content and manifest for the Hub, working papers refused"
```

---

### Task 10: FSCR knowledge to REX, Hub use to BPH

**Files:**
- Create: `local/generator/fscr_links.py` (the `build_links`, `match`, `CatalogIndex`-reading, `write_snapshot`, CLI
  half of today's `local/viewer/fscr_tasks.py`), `local/generator/fscr_map.py` (copy of `local/viewer/fscr_map.py`)
- Modify: `local/viewer/fscr_tasks.py` (keep `STATUSES`, `snapshots`, `setup_tasks_payload`; read
  `CONTENT / "fscr"`), `tools/split/manifest.yaml`
- Move: `local/tests/test_fscr_tasks.py` matcher and build tests to `local/tests/test_fscr_links.py` (REX);
  payload tests stay (BPH)

**Interfaces:**
- Produces: REX `python local/generator/fscr_links.py --project <FSCR project folder>` writes
  `data/collected/fscr/<project>/task_links.yaml` (unchanged format). BPH
  `fscr_tasks.setup_tasks_payload(tree_apps, visibility=None, docs=None) -> dict` (unchanged), reading snapshots from
  `CONTENT / "fscr"`.

- [ ] **Step 1: Split the tests first**

Move `WordTests`, `MatchTests`, `BuildLinksTests` and `SnapshotTests.test_reviewed_file_parses` from
`local/tests/test_fscr_tasks.py` into a new `local/tests/test_fscr_links.py` that imports `fscr_links` from
`local/generator`; keep `PayloadTests` and the snapshot shape and wording tests in `test_fscr_tasks.py`. Add
`"local/tests/test_fscr_links.py": rex` and `"local/generator/fscr_*.py": rex` above the general rules in
`manifest.yaml`.

- [ ] **Step 2: Run them to verify the REX half fails**

Run: `cd local && python -m pytest tests/test_fscr_links.py -q` — Expected: FAIL (`No module named 'fscr_links'`).

- [ ] **Step 3: Move the code**

Copy `local/viewer/fscr_tasks.py` to `local/generator/fscr_links.py`, delete `setup_tasks_payload` from the copy,
and change its `from projects import load_yaml` to `from layout import load_yaml`. Copy `local/viewer/fscr_map.py` to
`local/generator/fscr_map.py`. In `local/viewer/fscr_tasks.py` delete `words`, `padded`, `core`, `CatalogIndex`,
`match`, `all_catalogs`, `load_reviewed`, `build_links`, `snapshot_path`, `write_snapshot`, `main`, and set
`FSCR_DATA = CONTENT / "fscr"`. Delete `local/viewer/fscr_map.py` if nothing in `local/viewer` imports it any more
(`grep -n fscr_map local/viewer/*.py`).

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_fscr_links.py tests/test_fscr_tasks.py tests/test_projects_fscr.py tests/test_split_boundaries.py -q`
Expected: PASS, and `KNOWN` is empty.

- [ ] **Step 5: Commit (when the owner asks)**

```bash
git add -A local/generator/fscr_links.py local/generator/fscr_map.py local/viewer/fscr_tasks.py local/viewer/fscr_map.py local/tests tools/split/manifest.yaml
git commit -m "FSCR task linking is REX; the Hub reads the links from content"
```

---

### Task 11: BPH `sync_content.py`

**Files:**
- Create: `local/viewer/sync_content.py`
- Test: `local/tests/test_sync_content.py`

**Interfaces:**
- Consumes: the export layout and `manifest.json` (Task 9).
- Produces: `sync_content.sync(export: Path, content: Path, force: bool = False) -> dict` (the new manifest);
  `class SyncError(RuntimeError)`. CLI: `python local/viewer/sync_content.py --from <export> [--force]` (it does not
  commit; the owner commits with the printed message).

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_sync_content.py
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import sync_content  # noqa: E402


def make_export(root: Path, commit: str, exported: str, text: str = "areas: []\n") -> Path:
    (root / "catalog").mkdir(parents=True)
    (root / "catalog" / "ghr.yaml").write_text(text, encoding="utf-8")
    data = (root / "catalog" / "ghr.yaml").read_bytes()
    doc = {"rex_commit": commit, "exported": exported,
           "files": [{"path": "catalog/ghr.yaml", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}]}
    (root / "manifest.json").write_text(json.dumps(doc), encoding="utf-8")
    return root


class SyncTests(unittest.TestCase):
    def test_copies_a_valid_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = make_export(Path(tmp) / "e", "a1", "2026-11-18T10:00:00Z")
            content = Path(tmp) / "content"
            sync_content.sync(export, content)
            self.assertTrue((content / "catalog" / "ghr.yaml").is_file())
            self.assertTrue((content / "manifest.json").is_file())

    def test_refuses_a_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = make_export(Path(tmp) / "e", "a1", "2026-11-18T10:00:00Z")
            (export / "catalog" / "ghr.yaml").write_text("changed", encoding="utf-8")
            with self.assertRaises(sync_content.SyncError):
                sync_content.sync(export, Path(tmp) / "content")

    def test_refuses_an_older_export_unless_forced(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = Path(tmp) / "content"
            sync_content.sync(make_export(Path(tmp) / "new", "b2", "2026-11-18T12:00:00Z"), content)
            old = make_export(Path(tmp) / "old", "a1", "2026-11-17T12:00:00Z")
            with self.assertRaises(sync_content.SyncError):
                sync_content.sync(old, content)
            self.assertEqual(sync_content.sync(old, content, force=True)["rex_commit"], "a1")

    def test_files_not_in_the_manifest_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = make_export(Path(tmp) / "e", "a1", "2026-11-18T10:00:00Z")
            (export / "stray.txt").write_text("x", encoding="utf-8")
            with self.assertRaises(sync_content.SyncError):
                sync_content.sync(export, Path(tmp) / "content")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd local && python -m pytest tests/test_sync_content.py -q` — Expected: FAIL.

- [ ] **Step 3: Write the sync script**

```python
# local/viewer/sync_content.py
"""Copy a REX export into content/ (spec 2026-11-18-rex-bph-split-design.md).

    python local/viewer/sync_content.py --from <REX export folder> [--force]

Checks every file against the export's manifest.json, refuses files the manifest does not list and an export older
than the one in content/ (unless --force), then replaces content/ as a whole. It does not commit."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTENT = REPO / "content"


class SyncError(RuntimeError):
    pass


def read_manifest(folder: Path) -> dict:
    path = folder / "manifest.json"
    if not path.is_file():
        raise SyncError(f"{folder}: no manifest.json")
    return json.loads(path.read_text(encoding="utf-8"))


def verify(export: Path, doc: dict) -> None:
    listed = {f["path"] for f in doc["files"]}
    present = {p.relative_to(export).as_posix() for p in export.rglob("*") if p.is_file()} - {"manifest.json"}
    if present - listed:
        raise SyncError("files not in the manifest: " + ", ".join(sorted(present - listed)[:10]))
    if listed - present:
        raise SyncError("files missing from the export: " + ", ".join(sorted(listed - present)[:10]))
    for f in doc["files"]:
        if hashlib.sha256((export / f["path"]).read_bytes()).hexdigest() != f["sha256"]:
            raise SyncError(f"{f['path']}: hash does not match the manifest")


def sync(export: Path, content: Path = CONTENT, force: bool = False) -> dict:
    doc = read_manifest(export)
    verify(export, doc)
    if content.is_dir() and (content / "manifest.json").is_file() and not force:
        current = read_manifest(content)
        if doc["exported"] < current["exported"]:
            raise SyncError(f"export {doc['rex_commit']} ({doc['exported']}) is older than content/ "
                            f"{current['rex_commit']} ({current['exported']}); use --force to go back")
    staged = content.with_name(content.name + ".sync")
    if staged.exists():
        shutil.rmtree(staged)
    shutil.copytree(export, staged)
    if content.exists():
        shutil.rmtree(content)
    staged.rename(content)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Copy a REX export into content/.")
    ap.add_argument("--from", dest="export", required=True, type=Path)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    try:
        doc = sync(args.export, force=args.force)
    except SyncError as error:
        print(f"sync refused: {error}", file=sys.stderr)
        return 1
    print(f"content/: {len(doc['files'])} files from REX {doc['rex_commit']} ({doc['exported']})")
    print(f'commit with: git add content && git commit -m "Content from REX {doc["rex_commit"]}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests**

Run: `cd local && python -m pytest tests/test_sync_content.py -q` — Expected: PASS (4 tests).

- [ ] **Step 5: Commit (when the owner asks)**

```bash
git add local/viewer/sync_content.py local/tests/test_sync_content.py
git commit -m "sync_content: copy a checked REX export into content/"
```

---

### Task 12: BPH builds from `content/` (still in one repository)

**Files:**
- Modify: `local/viewer/export_static.py` (where it reads `dist/web/output` for downloads, read
  `CONTENT / "output"` when `CONTENT` is a synced export), `.gitignore` (nothing to add: `content/` is committed in
  BPH, but is not created in this repository except under `BPH_CONTENT`)
- Test: `local/tests/test_build_from_export.py`

- [ ] **Step 1: Write the failing test**

```python
# local/tests/test_build_from_export.py
"""The Hub's static export runs against a REX export through BPH_CONTENT (slow: builds a lite site)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


class BuildFromExportTests(unittest.TestCase):
    def test_lite_build_runs_on_an_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = Path(tmp) / "export"
            subprocess.run([sys.executable, "local/generator/rex_export.py", "--out", str(export)], cwd=REPO, check=True)
            env = dict(os.environ, BPH_CONTENT=str(export))
            run = subprocess.run([sys.executable, "local/viewer/export_static.py", "--out", str(Path(tmp) / "site"),
                                  "--profile", "lite", "--check"], cwd=REPO, env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run it** (long; no short timeout)

Run: `cd local && python -m pytest tests/test_build_from_export.py -q`
Expected first run: FAIL where the export still reads a REX path. Fix each failure by reading from `CONTENT`
(the error names the path), rerun until PASS.

- [ ] **Step 3: Make the shared wording test work on both sides**

In `local/tests/test_no_client_city_wording.py` set `DATA = Path(os.environ["BPH_CONTENT"]) if "BPH_CONTENT" in
os.environ else (ROOT / "content" if (ROOT / "content" / "manifest.json").is_file() else ROOT / "data" / "collected")`
(add `import os`), and skip the `web` sources when `local/viewer/web` does not exist (REX) and the `roles`/catalog
sources when the folder does not exist. Run it here: `cd local && python -m pytest tests/test_no_client_city_wording.py -q`
— Expected: PASS (about 7 minutes).

- [ ] **Step 4: Commit (when the owner asks)**

```bash
git add local/viewer/export_static.py local/tests/test_build_from_export.py local/tests/test_no_client_city_wording.py
git commit -m "The Hub's static export builds from a REX export"
```

---

### Task 13: Repository folders from the manifest

**Files:**
- Create: `tools/split/make_repos.py`
- Fill (content written by the script): `../repos/application_knowledge_base/` and `../repos/business-process-hub/`
  (beside this repository), the empty clones of the two GitHub repositories. Since 2026-11-18 they hold a skeleton
  (README, `.gitignore`, `.gitkeep` folders), which the script replaces.

**Interfaces:**
- Consumes: `manifest.files_for(side, paths)` (Task 1), `rex_export.export` (Task 9), `sync_content.sync` (Task 11).
- Produces: the two clones, each with one commit on `main`; BPH has `content/` from a fresh export and the media in
  `media/`.

- [ ] **Step 1: Write the script**

```python
# tools/split/make_repos.py
"""Build the REX and BPH repository folders from the split manifest, each with one fresh commit.

    python tools/split/make_repos.py [--out ../repos]

Fills the two empty clones in ../repos (skeleton only: README, .gitignore, .gitkeep) from the manifest. Copies
tracked files only (never .env*, never rex_archivalist/), adds the media that go with BPH under media/, fills BPH
content/ from a fresh REX export, and commits each clone once. Nothing is pushed."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(REPO / "local" / "generator"))
sys.path.insert(0, str(REPO / "local" / "viewer"))

import manifest  # noqa: E402

MEDIA = {"MapView.png": "media/MapView.png", "REX_saying_hi.mp4": "media/REX_saying_hi.mp4",
         "rex-trying-hard.mp4": "media/rex-trying-hard.mp4", "dist/promo_clips": "media/promo_clips"}
NAMES = {"rex": "application_knowledge_base", "bph": "business-process-hub"}
SKELETON = {".git", ".gitignore", "README.md", ".gitkeep"}   # what the clones in repos/ hold before the split
# Note (owner 2026-11-19): clear_skeleton deletes the skeleton .gitignore and ".gitignore": both copies REX's, so the BPH
# rule "/content/pdf/" (Oracle guide PDFs: exported by REX, kept out of git like media/) must be in REX's .gitignore
# (it is) or the PDFs are committed by `git add -A`.
MESSAGE = {"rex": "REX knowledge base and tools, split from business-process-discovery",
           "bph": "Business Process Hub, split from business-process-discovery"}


def tracked() -> list:
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def copy(rel: str, dest: Path, to: str | None = None) -> None:
    src = REPO / rel
    if ".env" in Path(rel).name or rel.startswith("rex_archivalist/"):
        raise RuntimeError(f"refusing to copy {rel}")
    target = dest / (to or rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, target, dirs_exist_ok=True)
    else:
        shutil.copyfile(src, target)


def clear_skeleton(dest: Path) -> None:
    """The clones in repos/ start as a skeleton (README, .gitignore, .gitkeep files). Remove it; refuse anything else."""
    if not (dest / ".git").is_dir():
        raise RuntimeError(f"{dest} is not a clone; clone the empty GitHub repository there first")
    if subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=dest, capture_output=True).returncode == 0:
        raise RuntimeError(f"{dest} already has commits; the split needs the empty clone")
    for p in sorted(dest.rglob("*"), reverse=True):
        if ".git" in p.relative_to(dest).parts[:1]:
            continue
        if p.is_file():
            if p.name.startswith(".env"):
                continue                          # the owner's .env.local: never read, moved or deleted
            if p.name not in SKELETON:
                raise RuntimeError(f"{p} is not part of the skeleton; move it out first")
            p.unlink()
        elif p.is_dir() and not any(p.iterdir()):
            p.rmdir()


def build(out: Path) -> None:
    paths = tracked()
    for side, name in NAMES.items():
        dest = out / name
        clear_skeleton(dest)
        for rel in manifest.files_for(side, paths):
            copy(rel, dest)
    for rel, to in MEDIA.items():
        if (REPO / rel).exists():
            copy(rel, out / NAMES["bph"], to)
    import rex_export
    import sync_content
    export = out / "rex_export"
    rex_export.export(export)
    sync_content.sync(export, out / NAMES["bph"] / "content")
    shutil.rmtree(export)
    for side, name in NAMES.items():
        dest = out / name
        subprocess.run(["git", "add", "-A"], cwd=dest, check=True)
        subprocess.run(["git", "commit", "-m", MESSAGE[side] + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"],
                       cwd=dest, check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=REPO.parent / "repos",
                    help="folder holding the two empty clones (default: the repos/ folder beside this repository)")
    build(ap.parse_args(argv).out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Prepare each side's top-level files before running it**

Write, in this repository on the branch, the files each side needs and add them to the manifest:
`tools/split/rex/README.md`, `tools/split/rex/CLAUDE.md`, `tools/split/bph/README.md`, `tools/split/bph/CLAUDE.md`
(rules: `"tools/split/rex/*": rex` and `"tools/split/bph/*": bph` above `"tools/split/*": drop`), and have
`make_repos.py` move them to each repository's root after copying. README for REX: the first two sections of today's
`README.md` (purpose, data collection) plus "Publishing: `rex export --out`; the Hub syncs it". README for BPH: what
the Hub is, `sync_content.py`, the build and deploy commands, the hosting guide link. Each CLAUDE.md carries the
standing rules of its side (wording, Wordfence and deploy for BPH; IDs frozen, sources cited, working papers private
for REX). Add `tools/split/bph/.github/workflows/ci.yml` (moved to `.github/workflows/ci.yml` in BPH): Python 3.11,
`pip install pyyaml openpyxl`, then `cd local && python -m pytest tests -q --ignore=tests/test_no_client_city_wording.py`
(the wording test is too slow for every push; run it before each deploy).

- [ ] **Step 3: Run it into a scratch folder**

Run: `python tools/split/make_repos.py`
Expected: each clone has one commit (`git -C <clone> log --oneline` shows one line). To rerun after a fix, delete
the clone folder and clone the empty GitHub repository again (nothing has been pushed); the script accepts an empty
clone with or without the skeleton.

- [ ] **Step 4: Check secrets and boundaries in the output**

Run: `git -C ../repos/business-process-hub ls-files | grep -iE "\.env|answers/|facts/|policy/"` and the
same for REX with `\.env`. Expected: no output for BPH; no `.env` for REX.

---

### Task 14: Each repository passes on its own

- [ ] **Step 1: REX tests**

Run: `cd ../repos/application_knowledge_base/local && python -m pytest tests -q` (long; no short timeout).
Expected: PASS. A failure that imports a Hub module means a test was given the wrong side: fix the rule in
`tools/split/manifest.yaml` here, re-clone the empty repositories (Task 13 Step 3) and rerun Task 13.

- [ ] **Step 2: BPH tests**

Run: `cd ../repos/business-process-hub/local && python -m pytest tests -q`.
Expected: PASS, with `content_root.CONTENT` resolving to `content/`.

- [ ] **Step 3: Equivalence build**

Write `tools/split/compare_builds.py`:

```python
# tools/split/compare_builds.py
"""Compare two built sites file for file; build stamps (build ID, source commit, build date) are ignored."""
from __future__ import annotations

import re
import sys
from pathlib import Path

STAMPS = re.compile(rb"\d{8}-\d{4}-[0-9a-f]{7}|\"source_commit\": \"[0-9a-f]+\"|\"built\": \"[^\"]+\"")


def files(site: Path) -> dict:
    return {p.relative_to(site).as_posix(): p for p in site.rglob("*") if p.is_file()}


def compare(a: Path, b: Path) -> list:
    fa, fb = files(a), files(b)
    out = [f"only in {a}: {p}" for p in sorted(fa.keys() - fb.keys())]
    out += [f"only in {b}: {p}" for p in sorted(fb.keys() - fa.keys())]
    for p in sorted(fa.keys() & fb.keys()):
        if STAMPS.sub(b"", fa[p].read_bytes()) != STAMPS.sub(b"", fb[p].read_bytes()):
            out.append(f"differs: {p}")
    return out


if __name__ == "__main__":
    problems = compare(Path(sys.argv[1]), Path(sys.argv[2]))
    print("\n".join(problems[:200]) or "identical apart from build stamps")
    sys.exit(1 if problems else 0)
```

In the BPH folder run a full build to a scratch folder (one build at a time; about 50 minutes):
`python local/viewer/export_static.py --out "<scratchpad>/bph_web"`, then
`python tools/split/compare_builds.py dist/web "<scratchpad>/bph_web"` from this repository.
Expected: `identical apart from build stamps`. Every listed difference is a bug in Tasks 3-12; fix it on the branch
here and rerun Tasks 13-14.

---

### Task 15: Push, switch over, archive (owner approval at each step)

- [ ] **Step 1: Push** (only after the owner approves)

```bash
git -C ../repos/application_knowledge_base push -u origin main
git -C ../repos/business-process-hub push -u origin main
```

The clones already have `origin` set.

If a remote already has commits, stop and ask the owner; never force-push.

- [ ] **Step 2: Owner moves the working copies**

The clones in `../repos/` are the working copies. The owner copies `.env.local` into the BPH clone by hand, and
copies `data/collected/source/` (git-ignored vendor PDFs) into the REX clone by hand.

- [ ] **Step 3: First deploy from BPH** (Wordfence off first, owner approval)

From the BPH clone: `python local/viewer/export_static.py --out dist/web-lite --profile lite`, then
`python local/wordpress/deploy_wp.py --plugin --data --pages --settings` (dry run), then with `--apply`. Check a
changed asset with curl for a stale host cache.

- [ ] **Step 4: Archive the old repository** (owner approval)

```bash
gh repo archive rojobot/business-process-discovery --yes
```

- [ ] **Step 5: Hand-off note**

Add to each README the date of the split and the last `business-process-discovery` commit it came from.
