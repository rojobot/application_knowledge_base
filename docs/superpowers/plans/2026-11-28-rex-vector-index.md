# REX Vector Index Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local Python vector index over REX's collected and generated materials: two physically separate
SQLite indexes (public from a `rex export` folder, private from the git-ignored working papers), hybrid search, a CLI
and a local MCP server.

**Architecture:** Format-specific parsers turn source files into `Chunk` records (structure-aware, ID-linked, cited).
`ingest.py` re-parses only changed files, embeds through a pluggable local `Embedder`, and replaces each file's chunks
in one SQLite transaction (`sqlite-vec` for vectors, FTS5 for keywords). `search.py` fuses vector and BM25 results
and attaches generated files linked to the same item IDs.

**Tech Stack:** Python 3.11, `pypdf` 6.x, PyYAML, `sqlite-vec` 0.1.9, SQLite 3.40 FTS5, `openpyxl` 3.1,
`python-docx` 1.2, `mcp` (FastMCP), optional `sentence-transformers`; tests with `unittest` run by `pytest` 8.

**Spec:** [docs/superpowers/specs/2026-11-28-rex-vector-index-design.md](../specs/2026-11-28-rex-vector-index-design.md)

## Global Constraints

- **Two indexes, never mixed.** `public` is built only from a folder that has a `rex export` `manifest.json`; `private`
  only from `data/collected/{answers,facts,prefill,policy,reviews}/`, rendered questionnaire editions and
  `data/uploaded/`. A source for one index is refused by the other.
- **Index files live in `data/index/`**, which is git-ignored. The private index is `data/index/private/private.db`.
  No index file is committed, exported or synced to the Hub.
- **No outside service.** Embeddings run on this machine: LM Studio at `localhost`, `127.0.0.1` or `::1`, or
  in-process `sentence-transformers`. A remote embedding URL is refused.
- **IDs are frozen.** Parsers read process, step, question, fact and configuration-item IDs; they never create or
  change them. Step IDs are written `<process ID>/<step ID>`, e.g. `ATN-EAM-PUR-01/S02`.
- **Never guess.** A field a parser cannot determine stays empty and the chunk is flagged (`structure:pages`,
  `page_map:failed`, `start:page`, `end:page`, `split:n/m`).
- **`.env` files are never read.**
- **Code layout:** package `local/rag/`; modules import each other absolutely (`from rag.chunk import Chunk`) with
  `local/` on `sys.path`. CLIs insert `local/` into `sys.path` themselves.
- **Tests:** `unittest` classes in `local/tests/test_rag_*.py`, following the existing tests (they insert `local/`
  into `sys.path`). Run with `python -m pytest local/tests/test_rag_*.py -q` from the repository root. Close every
  `Store` before its temporary folder is deleted (Windows cannot delete an open SQLite file).
- **Commits:** one per task, only the task's files, message ending with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. `data/collected/catalog/atn-eam.yaml` has unrelated
  uncommitted work; never stage it.
- Chunk budget: 150 to 800 tokens (`approx_tokens = ceil(words * 1.3)`).

## File Structure

| File | Responsibility |
|---|---|
| `local/rag/__init__.py` | Package marker |
| `local/rag/chunk.py` | `SourceFile`, `Chunk`, `Artifact` records |
| `local/rag/parsers/__init__.py` | Package marker |
| `local/rag/parsers/common.py` | `Part`, ID extraction, token budget, split, merge, `finalise` to chunks |
| `local/rag/parsers/page_map.py` | Printed-to-PDF page map (moved from `extract_guide_section.py`) and its cache |
| `local/rag/parsers/catalog_yaml.py` | L3 and L4 flow chunks from catalog YAML |
| `local/rag/parsers/guide_pdf.py` | Oracle guide and upload PDFs |
| `local/rag/parsers/other_yaml.py` | Any other YAML/JSON: one chunk per record |
| `local/rag/parsers/markdown.py` | Markdown by heading; generated markdown with de-duplication |
| `local/rag/parsers/artifacts.py` | Generated files linked to item IDs |
| `local/rag/parsers/private.py` | Answer workbooks (XLSX) and uploaded DOCX |
| `local/rag/parsers/registry.py` | Parser name to function |
| `local/rag/context.py` | `ParseContext` from the catalogs: known IDs, guide metadata, L3 pages, catalog words, fingerprint |
| `local/rag/sources.py` | Which files feed which index |
| `local/rag/embed.py` | `Embedder` backends and config |
| `local/rag/config.yaml` | Embedder configuration |
| `local/rag/store.py` | SQLite + sqlite-vec + FTS5 store |
| `local/rag/ingest.py` | Incremental ingest and its report |
| `local/rag/search.py` | Hybrid search and `Result` |
| `local/rag/rex_ingest.py` | Ingest CLI |
| `local/rag/rex_search.py` | Search CLI |
| `local/rag/mcp_server.py` | Read-only stdio MCP server |
| `local/rag/requirements.txt` | Dependencies |
| `local/rag/README.md` | How to build, query and serve the indexes |
| `local/tests/rag_fixtures.py` | Shared test fixtures (synthetic catalog, export writer, fake config) |
| `.gitignore` | Add `/data/index/` |
| `local/generator/extract_guide_section.py` | Import the page map from `rag.parsers.page_map` |

---

### Task 1: Records, shared parser helpers, ignore rule

**Files:**
- Create: `local/rag/__init__.py`, `local/rag/parsers/__init__.py`, `local/rag/chunk.py`,
  `local/rag/parsers/common.py`, `local/rag/requirements.txt`
- Modify: `.gitignore` (append under `# --- Generated output ---`)
- Test: `local/tests/test_rag_chunk_common.py`

**Interfaces:**
- Produces:
  - `SourceFile(index: str, path: Path, rel: str, sha: str, parser: str, kind: str)` (frozen)
  - `Chunk(id, index, kind, source_path, source_sha, text, item_ids=[], heading_path="", guide="", part_no="",
    release="", printed_pages="", pdf_pages="", url="", flags=[])` with `header() -> str`, `embed_text() -> str`
  - `Artifact(item_id: str, path: str, kind: str)` (frozen)
  - `rag.parsers.common`: `ITEM_REF`, `MIN_TOKENS=150`, `MAX_TOKENS=800`,
    `Part(heading, text, item_ids=[], flags=[], printed: tuple[int,int]|None=None, pdf: tuple[int,int]|None=None)`,
    `approx_tokens(text) -> int`, `ids_in_text(text, known: set[str]) -> list[str]`, `is_placeholder(text) -> bool`,
    `normalise(text) -> str`, `file_code(filename) -> str`, `sha256_file(path) -> str`, `slug(text) -> str`,
    `split_text(text, max_tokens=800) -> list[str]`, `merge_small(parts, min_tokens=150, max_tokens=800) -> list[Part]`,
    `finalise(parts, src, *, kind=None, max_tokens=800, guide="", part_no="", release="", url="") -> list[Chunk]`

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_chunk_common.py`:

```python
"""rag.chunk and rag.parsers.common: chunk records, IDs, token budget, split, merge, finalise."""
import sys
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import Chunk, SourceFile  # noqa: E402
from rag.parsers import common  # noqa: E402

SRC = SourceFile("public", Path("x.md"), "docs/x.md", "abc", "markdown", "reference")


class ChunkRecord(unittest.TestCase):
    def test_header_carries_heading_guide_part_and_pages(self):
        c = Chunk("a#b", "public", "guide_topic", "pdf/a.pdf", "s", "Body",
                  heading_path="ABS > Absence Plans > Accrual Rules", guide="faiam", part_no="G34709-01",
                  printed_pages="47-49")
        self.assertEqual(c.header(), "ABS > Absence Plans > Accrual Rules (faiam G34709-01, p.47-49)")
        self.assertEqual(c.embed_text(), "ABS > Absence Plans > Accrual Rules (faiam G34709-01, p.47-49)\n\nBody")

    def test_header_without_citation_is_the_heading(self):
        c = Chunk("a", "private", "answer", "data/a.md", "s", "Body", heading_path="answers > Q1")
        self.assertEqual(c.header(), "answers > Q1")

    def test_unknown_index_or_kind_is_refused(self):
        with self.assertRaises(ValueError):
            Chunk("a", "shared", "answer", "p", "s", "t")
        with self.assertRaises(ValueError):
            Chunk("a", "public", "essay", "p", "s", "t")

    def test_gitignore_keeps_indexes_out_of_git(self):
        lines = (LOCAL.parent / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("/data/index/", [ln.strip() for ln in lines])


class Ids(unittest.TestCase):
    def test_only_known_ids_in_order_of_first_mention(self):
        known = {"ABS-PLN-01", "ABS-PLN-01/S02", "ATN-EAM"}
        text = "See ABS-PLN-01/S02 then ATN-EAM and ABS-PLN-01; ignore G34709-01 and ABS-PLN-01 again"
        self.assertEqual(common.ids_in_text(text, known), ["ABS-PLN-01/S02", "ATN-EAM", "ABS-PLN-01"])

    def test_placeholder_and_file_code(self):
        self.assertTrue(common.is_placeholder("  Steps are to be  completed. "))
        self.assertTrue(common.is_placeholder("\n"))
        self.assertFalse(common.is_placeholder("Define the plan."))
        self.assertEqual(common.file_code("faiam_implementing-absence-management.pdf"), "faiam")


class Budget(unittest.TestCase):
    def test_short_text_is_one_piece(self):
        self.assertEqual(common.split_text("a b c", 10), ["a b c"])

    def test_split_at_paragraphs_within_budget(self):
        paras = [" ".join(["w"] * 50) for _ in range(4)]
        pieces = common.split_text("\n\n".join(paras), 140)
        self.assertEqual(len(pieces), 2)
        self.assertTrue(all(common.approx_tokens(p) <= 140 for p in pieces))

    def test_one_huge_paragraph_is_split_by_words(self):
        pieces = common.split_text(" ".join(["w"] * 1000), 130)
        self.assertTrue(all(common.approx_tokens(p) <= 130 for p in pieces))
        self.assertEqual(sum(len(p.split()) for p in pieces), 1000)


class Merge(unittest.TestCase):
    def test_small_siblings_merge_under_their_parent(self):
        parts = [common.Part("G > A", "alpha text", ["X-1"], printed=(1, 1)),
                 common.Part("G > B", "beta text", ["X-2"], printed=(2, 3))]
        out = common.merge_small(parts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].heading, "G")
        self.assertEqual(out[0].text, "A\nalpha text\n\nB\nbeta text")
        self.assertEqual(out[0].item_ids, ["X-1", "X-2"])
        self.assertEqual(out[0].printed, (1, 3))

    def test_parent_followed_by_child_keeps_parent_heading(self):
        out = common.merge_small([common.Part("G > A", "intro"), common.Part("G > A > B", "child")])
        self.assertEqual([(p.heading, p.text) for p in out], [("G > A", "intro\n\nB\nchild")])

    def test_large_parts_stay_apart(self):
        big = " ".join(["w"] * 200)
        self.assertEqual(len(common.merge_small([common.Part("G > A", big), common.Part("G > B", big)])), 2)

    def test_unrelated_parts_stay_apart(self):
        self.assertEqual(len(common.merge_small([common.Part("G > A", "x"), common.Part("H > B", "y")])), 2)


class Finalise(unittest.TestCase):
    def test_ids_are_unique_and_placeholders_dropped(self):
        parts = [common.Part("x > Same", "one"), common.Part("x > Same", "two"),
                 common.Part("x > Gap", "Steps are to be completed.")]
        chunks = common.finalise(parts, SRC)
        self.assertEqual([c.id for c in chunks], ["docs/x.md#x-same", "docs/x.md#x-same-2"])
        self.assertTrue(all(c.kind == "reference" and c.index == "public" for c in chunks))

    def test_split_pieces_are_flagged(self):
        chunks = common.finalise([common.Part("x > Long", " ".join(["w"] * 1000))], SRC)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0].flags, [f"split:1/{len(chunks)}"])

    def test_pages_are_formatted(self):
        c = common.finalise([common.Part("x", "t", printed=(4, 4), pdf=(10, 12))], SRC)[0]
        self.assertEqual((c.printed_pages, c.pdf_pages), ("4", "10-12"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_chunk_common.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'rag'`.

- [ ] **Step 3: Write the implementation**

`local/rag/__init__.py`:

```python
"""REX vector index: parsers, store, ingest and search over the knowledge base (see local/rag/README.md)."""
```

`local/rag/parsers/__init__.py`:

```python
"""Parsers: one per source format, each returning (chunks, artifacts) for one SourceFile."""
```

`local/rag/chunk.py`:

```python
"""Records shared by the REX vector index: source files, chunks and artifact links."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

INDEXES = ("public", "private")
KINDS = frozenset({
    "guide_topic", "l3_process", "l4_flow", "question", "role", "scope", "reference", "config_item", "fscr",
    "generated_section", "answer", "questionnaire", "fact", "policy", "review", "prefill", "upload",
})


@dataclass(frozen=True)
class SourceFile:
    """One file to ingest. `rel` is the path stored in the index, `parser` picks the parser, `kind` the chunk kind."""
    index: str
    path: Path
    rel: str
    sha: str
    parser: str
    kind: str


@dataclass
class Chunk:
    id: str
    index: str
    kind: str
    source_path: str
    source_sha: str
    text: str
    item_ids: list[str] = field(default_factory=list)
    heading_path: str = ""
    guide: str = ""
    part_no: str = ""
    release: str = ""
    printed_pages: str = ""
    pdf_pages: str = ""
    url: str = ""
    flags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.index not in INDEXES:
            raise ValueError(f"unknown index {self.index!r}")
        if self.kind not in KINDS:
            raise ValueError(f"unknown chunk kind {self.kind!r}")

    def header(self) -> str:
        """Context line put in front of the text before embedding."""
        cite = " ".join(p for p in (self.guide, self.part_no) if p)
        if self.printed_pages:
            cite = f"{cite}, p.{self.printed_pages}" if cite else f"p.{self.printed_pages}"
        return " ".join(p for p in (self.heading_path, f"({cite})" if cite else "") if p)

    def embed_text(self) -> str:
        head = self.header()
        return f"{head}\n\n{self.text}" if head else self.text


@dataclass(frozen=True)
class Artifact:
    """A generated file linked to an item ID; listed with search results, never embedded."""
    item_id: str
    path: str
    kind: str
```

`local/rag/parsers/common.py`:

```python
"""Helpers every parser uses: IDs, token budget, split and merge, placeholders, building chunks."""
from __future__ import annotations

import collections
import hashlib
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from rag.chunk import Chunk, SourceFile

ITEM_REF = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+(?:/[A-Z]\d+)?\b")
PLACEHOLDERS = frozenset({"steps are to be completed."})
MIN_TOKENS = 150
MAX_TOKENS = 800


@dataclass
class Part:
    """A unit of text before it becomes one or more chunks. Page ranges are (first, last) or None."""
    heading: str
    text: str
    item_ids: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    printed: tuple[int, int] | None = None
    pdf: tuple[int, int] | None = None


def approx_tokens(text: str) -> int:
    return math.ceil(len(text.split()) * 1.3)


def ids_in_text(text: str, known: set[str]) -> list[str]:
    """Known item IDs named in the text, in order of first mention. Unknown ID-shaped tokens are ignored."""
    return list(dict.fromkeys(m.group(0) for m in ITEM_REF.finditer(text) if m.group(0) in known))


def is_placeholder(text: str) -> bool:
    flat = " ".join(text.split()).lower()
    return not flat or flat in PLACEHOLDERS


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def file_code(filename: str) -> str:
    """Guide code from an Oracle PDF name: faiam_implementing-absence-management.pdf -> faiam."""
    return filename.split("_", 1)[0] if filename else ""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80] or "section"


def _hard_split(text: str, max_tokens: int) -> list[str]:
    words = text.split()
    size = max(1, int(max_tokens / 1.3))
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def split_text(text: str, max_tokens: int = MAX_TOKENS) -> list[str]:
    """Split at paragraph boundaries (then lines, then words) so each piece fits the budget."""
    if approx_tokens(text) <= max_tokens:
        return [text]
    units = [u for u in re.split(r"\n\s*\n", text) if u.strip()]
    if len(units) == 1:
        units = [u for u in text.splitlines() if u.strip()]
    out: list[str] = []
    cur: list[str] = []
    for unit in units:
        if approx_tokens(unit) > max_tokens:
            if cur:
                out.append("\n\n".join(cur))
                cur = []
            out.extend(_hard_split(unit, max_tokens))
            continue
        if cur and approx_tokens("\n\n".join(cur + [unit])) > max_tokens:
            out.append("\n\n".join(cur))
            cur = []
        cur.append(unit)
    if cur:
        out.append("\n\n".join(cur))
    return out


def _parent(heading: str) -> str:
    return heading.rsplit(" > ", 1)[0] if " > " in heading else heading


def _leaf(heading: str) -> str:
    return heading.rsplit(" > ", 1)[-1]


def _span(a: tuple[int, int] | None, b: tuple[int, int] | None) -> tuple[int, int] | None:
    if a is None or b is None:
        return None
    return (min(a[0], b[0]), max(a[1], b[1]))


def merge_small(parts: list[Part], min_tokens: int = MIN_TOKENS, max_tokens: int = MAX_TOKENS) -> list[Part]:
    """Merge a small part into the previous one when they share a parent heading and fit the budget."""
    out: list[Part] = []
    for p in parts:
        if out:
            prev = out[-1]
            parent = _parent(p.heading)
            related = prev.heading == parent or _parent(prev.heading) == parent
            small = approx_tokens(prev.text) < min_tokens or approx_tokens(p.text) < min_tokens
            fits = approx_tokens(prev.text) + approx_tokens(p.text) <= max_tokens
            if related and small and fits:
                head_text = prev.text if prev.heading == parent else f"{_leaf(prev.heading)}\n{prev.text}"
                out[-1] = Part(parent, f"{head_text}\n\n{_leaf(p.heading)}\n{p.text}",
                               list(dict.fromkeys(prev.item_ids + p.item_ids)),
                               list(dict.fromkeys(prev.flags + p.flags)),
                               _span(prev.printed, p.printed), _span(prev.pdf, p.pdf))
                continue
        out.append(p)
    return out


def _fmt(span: tuple[int, int] | None) -> str:
    if span is None:
        return ""
    lo, hi = span
    return str(lo) if lo == hi else f"{lo}-{hi}"


def finalise(parts: list[Part], src: SourceFile, *, kind: str | None = None, max_tokens: int = MAX_TOKENS,
             guide: str = "", part_no: str = "", release: str = "", url: str = "") -> list[Chunk]:
    """Turn parts into chunks: drop placeholders, split over-budget text, give each chunk a unique stable id."""
    out: list[Chunk] = []
    seen: collections.Counter = collections.Counter()
    for p in parts:
        if is_placeholder(p.text):
            continue
        pieces = split_text(p.text, max_tokens)
        for n, piece in enumerate(pieces, 1):
            base = f"{src.rel}#{slug(p.heading)}"
            seen[base] += 1
            cid = base if seen[base] == 1 else f"{base}-{seen[base]}"
            flags = list(p.flags) + ([f"split:{n}/{len(pieces)}"] if len(pieces) > 1 else [])
            out.append(Chunk(id=cid, index=src.index, kind=kind or src.kind, source_path=src.rel,
                             source_sha=src.sha, text=piece, item_ids=list(p.item_ids), heading_path=p.heading,
                             guide=guide, part_no=part_no, release=release, printed_pages=_fmt(p.printed),
                             pdf_pages=_fmt(p.pdf), url=url, flags=flags))
    return out
```

`local/rag/requirements.txt`:

```text
# REX vector index. Everything runs on this machine.
pypdf>=6.0
PyYAML>=6.0
sqlite-vec==0.1.9
openpyxl>=3.1
python-docx>=1.2
mcp>=1.2
# Optional, only for the sentence_transformers backend (pulls in torch):
# sentence-transformers>=3.0
```

`.gitignore`: append after the `/output/` line under `# --- Generated output ---`:

```text
# Vector indexes (local only; the private index holds working papers)
/data/index/
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_chunk_common.py -q`
Expected: PASS (16 passed).

- [ ] **Step 5: Commit**

```bash
git add .gitignore local/rag/__init__.py local/rag/parsers/__init__.py local/rag/chunk.py local/rag/parsers/common.py local/rag/requirements.txt local/tests/test_rag_chunk_common.py
git commit -m "Add REX vector index records and parser helpers" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Embedders and configuration

**Files:**
- Create: `local/rag/embed.py`, `local/rag/config.yaml`
- Test: `local/tests/test_rag_embed.py`

**Interfaces:**
- Produces:
  - `EmbedderError(RuntimeError)`, `LOCAL_HOSTS`
  - Protocol `Embedder`: attributes `backend: str`, `model_id: str`, property `dim: int`,
    `embed_documents(texts: list[str]) -> list[list[float]]`, `embed_query(text: str) -> list[float]`
  - `FakeEmbedder(dim=64)` (backend `fake`, model_id `fake-hash-64`)
  - `LMStudioEmbedder(base_url, model, *, document_prefix="", query_prefix="", timeout=120.0)`
  - `SentenceTransformerEmbedder(model, *, document_prefix="", query_prefix="")`
  - `load_config(path) -> dict`, `make_embedder(cfg: dict) -> Embedder`

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_embed.py`:

```python
"""rag.embed: fake embedder, LM Studio client against a local stub, local-only guard, config."""
import json
import math
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag import embed  # noqa: E402


def dot(u, v):
    return sum(x * y for x, y in zip(u, v))


class Fake(unittest.TestCase):
    def test_deterministic_normalised_and_similar_texts_closer(self):
        e = embed.FakeEmbedder()
        a, b, c = e.embed_documents(["accrual rules for absence", "absence accrual rules", "purchase order clauses"])
        self.assertEqual(len(a), e.dim)
        self.assertAlmostEqual(math.sqrt(dot(a, a)), 1.0, places=6)
        self.assertGreater(dot(a, b), dot(a, c))
        self.assertEqual(e.embed_query("accrual rules for absence"), a)


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append(body)
        data = [{"index": i, "embedding": [float(len(t)), 1.0, 0.0]} for i, t in enumerate(body["input"])]
        out = json.dumps({"data": list(reversed(data))}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class LMStudio(unittest.TestCase):
    def setUp(self):
        _Handler.seen = []
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}/v1"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_order_prefix_and_dimension(self):
        e = embed.LMStudioEmbedder(self.base, "m", document_prefix="doc: ", query_prefix="q: ")
        self.assertEqual(e.embed_documents(["a", "bbb"]), [[6.0, 1.0, 0.0], [8.0, 1.0, 0.0]])
        self.assertEqual(_Handler.seen[-1], {"model": "m", "input": ["doc: a", "doc: bbb"]})
        e.embed_query("x")
        self.assertEqual(_Handler.seen[-1]["input"], ["q: x"])
        self.assertEqual(e.dim, 3)

    def test_server_down_is_an_embedder_error(self):
        e = embed.LMStudioEmbedder(self.base, "m")
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaises(embed.EmbedderError):
            e.embed_documents(["a"])


class Guards(unittest.TestCase):
    def test_remote_endpoint_is_refused(self):
        with self.assertRaises(embed.EmbedderError):
            embed.LMStudioEmbedder("https://api.example.com/v1", "m")

    def test_make_embedder_backends(self):
        self.assertIsInstance(embed.make_embedder({"backend": "fake"}), embed.FakeEmbedder)
        e = embed.make_embedder({"backend": "lmstudio",
                                 "lmstudio": {"base_url": "http://localhost:1234/v1", "model": "nomic"}})
        self.assertEqual((e.backend, e.model_id), ("lmstudio", "nomic"))
        with self.assertRaises(embed.EmbedderError):
            embed.make_embedder({"backend": "cloud"})
        with self.assertRaises(embed.EmbedderError):
            embed.make_embedder({"backend": "lmstudio", "lmstudio": {}})

    def test_shipped_config_is_local(self):
        cfg = embed.load_config(LOCAL / "rag" / "config.yaml")
        self.assertEqual(cfg["backend"], "lmstudio")
        self.assertIn(urlparse(cfg["lmstudio"]["base_url"]).hostname, embed.LOCAL_HOSTS)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_embed.py -q`
Expected: FAIL with `ImportError: cannot import name 'embed' from 'rag'`.

- [ ] **Step 3: Write the implementation**

`local/rag/embed.py`:

```python
"""Embedders for the REX vector index. Every backend runs on this machine; no outside service is called."""
from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import yaml

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class EmbedderError(RuntimeError):
    pass


class Embedder(Protocol):
    backend: str
    model_id: str

    @property
    def dim(self) -> int: ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FakeEmbedder:
    """Hashed bag of words. Deterministic and offline; for tests only."""
    backend = "fake"
    model_id = "fake-hash-64"

    def __init__(self, dim: int = 64):
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self._dim
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16) % self._dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class LMStudioEmbedder:
    """LM Studio's OpenAI-compatible /v1/embeddings endpoint on this machine."""
    backend = "lmstudio"

    def __init__(self, base_url: str, model: str, *, document_prefix: str = "", query_prefix: str = "",
                 timeout: float = 120.0):
        if urlparse(base_url).hostname not in LOCAL_HOSTS:
            raise EmbedderError(f"the LM Studio endpoint must be on this machine (localhost); got {base_url}")
        self.url = base_url.rstrip("/") + "/embeddings"
        self.model_id = model
        self.document_prefix = document_prefix
        self.query_prefix = query_prefix
        self.timeout = timeout
        self._dim: int | None = None

    def _post(self, inputs: list[str]) -> list[list[float]]:
        req = urllib.request.Request(self.url, data=json.dumps({"model": self.model_id, "input": inputs}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.load(r)
            rows = sorted(data["data"], key=lambda d: d["index"])
            vecs = [[float(x) for x in d["embedding"]] for d in rows]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise EmbedderError(f"LM Studio embeddings call to {self.url} failed: {exc}") from exc
        if len(vecs) != len(inputs):
            raise EmbedderError(f"LM Studio returned {len(vecs)} vectors for {len(inputs)} texts")
        return vecs

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._dim = len(self._post(["dimension probe"])[0])
        return self._dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._post([self.document_prefix + t for t in texts]) if texts else []

    def embed_query(self, text: str) -> list[float]:
        return self._post([self.query_prefix + text])[0]


class SentenceTransformerEmbedder:
    """In-process sentence-transformers model. The model download is its only network use; no text is sent."""
    backend = "sentence_transformers"

    def __init__(self, model: str, *, document_prefix: str = "", query_prefix: str = ""):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbedderError("sentence-transformers is not installed: pip install sentence-transformers, "
                                "or use the lmstudio backend") from exc
        self.model_id = model
        self.document_prefix = document_prefix
        self.query_prefix = query_prefix
        self._model = SentenceTransformer(model)

    @property
    def dim(self) -> int:
        return int(self._model.get_sentence_embedding_dimension())

    def _encode(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in v] for v in self._model.encode(texts, normalize_embeddings=True)]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode([self.document_prefix + t for t in texts]) if texts else []

    def embed_query(self, text: str) -> list[float]:
        return self._encode([self.query_prefix + text])[0]


def load_config(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def make_embedder(cfg: dict) -> Embedder:
    backend = cfg.get("backend")
    if backend == "fake":
        return FakeEmbedder()
    if backend == "lmstudio":
        c = cfg.get("lmstudio") or {}
        if not c.get("model"):
            raise EmbedderError("config lmstudio.model is required")
        return LMStudioEmbedder(c.get("base_url", "http://localhost:1234/v1"), c["model"],
                                document_prefix=c.get("document_prefix", ""), query_prefix=c.get("query_prefix", ""))
    if backend == "sentence_transformers":
        c = cfg.get("sentence_transformers") or {}
        if not c.get("model"):
            raise EmbedderError("config sentence_transformers.model is required")
        return SentenceTransformerEmbedder(c["model"], document_prefix=c.get("document_prefix", ""),
                                           query_prefix=c.get("query_prefix", ""))
    raise EmbedderError(f"unknown embedder backend {backend!r} (lmstudio, sentence_transformers or fake)")
```

`local/rag/config.yaml`:

```yaml
# Embedder for the REX vector index. Both backends run on this machine; no text leaves it.
# Changing the model or its dimension needs `rex_ingest.py --rebuild` for each index.
backend: lmstudio            # lmstudio | sentence_transformers | fake (tests only)
batch_size: 32
lmstudio:
  base_url: http://localhost:1234/v1
  model: text-embedding-nomic-embed-text-v1.5   # the id LM Studio shows for the loaded embedding model
  document_prefix: "search_document: "
  query_prefix: "search_query: "
sentence_transformers:
  model: BAAI/bge-small-en-v1.5
  document_prefix: ""
  query_prefix: "Represent this sentence for searching relevant passages: "
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_embed.py -q`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/embed.py local/rag/config.yaml local/tests/test_rag_embed.py
git commit -m "Add local embedders for the REX vector index" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: SQLite store

**Files:**
- Create: `local/rag/store.py`
- Test: `local/tests/test_rag_store.py`

**Interfaces:**
- Consumes: `Chunk`, `Artifact` (Task 1); `FakeEmbedder` (Task 2, tests only).
- Produces:
  - `INDEX_ROOT`, `StoreError`, `index_path(index, root=INDEX_ROOT) -> Path`, `embed_sha(chunk) -> str`
  - `Store(index, *, root=INDEX_ROOT, private_ok=False, readonly=False)`, a context manager, with:
    `meta() -> dict[str,str]`, `set_meta(key, value)`, `set_embedder(backend, model_id, dim, *, rebuild=False)`,
    `check_embedder(model_id, dim)`, `clear()`, `file_shas() -> dict[str,str]`,
    `replace_file(source_path, sha, chunks, vectors, artifacts)`, `remove_file(source_path)`,
    `vectors_by_embed_sha(shas) -> dict[str, list[float]]`, `vector_search(vector, k) -> list[tuple[int,float]]`,
    `keyword_search(query, k) -> list[tuple[int,float]]`, `rids_for_item(item_id) -> list[int]`,
    `rids_for_prefix(prefix) -> list[int]`, `chunk(rid) -> Chunk`, `chunk_by_id(id) -> Chunk | None`,
    `artifacts_for(item_ids) -> list[Artifact]`, `guide_releases() -> list[tuple[str,str]]`,
    `source_paths() -> list[str]`, `count() -> int`, `close()`

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_store.py`:

```python
"""rag.store: round trip, replace and remove, search primitives, embedder meta, private and read-only guards."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import Artifact, Chunk  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.store import Store, StoreError, embed_sha  # noqa: E402


def mk(cid, text="t", items=(), source="catalog/a.yaml", kind="l3_process", **kw):
    return Chunk(cid, "public", kind, source, "sha1", text, item_ids=list(items), **kw)


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)  # cleanups run last-in first-out, so stores close before the folder goes
        self.root = Path(tmp.name)
        self.e = FakeEmbedder()

    def open(self, **kw):
        s = Store("public", root=self.root, **kw)
        self.addCleanup(s.close)
        return s

    def vecs(self, chunks):
        return self.e.embed_documents([c.embed_text() for c in chunks])

    def filled(self):
        s = self.open()
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        cs = [mk("a#1", "accrual rules for absence plans", ["X-1", "X-1/S01"]),
              mk("a#2", "purchase order clauses", ["X-2"])]
        s.replace_file("catalog/a.yaml", "sha1", cs, self.vecs(cs), [Artifact("X-1", "output/x.bpmn", "bpmn")])
        return s, cs

    def test_round_trip_item_links_and_artifacts(self):
        s, _ = self.filled()
        self.assertEqual(s.file_shas(), {"catalog/a.yaml": "sha1"})
        got = s.chunk(s.rids_for_item("X-1/S01")[0])
        self.assertEqual((got.id, got.text, got.item_ids), ("a#1", "accrual rules for absence plans",
                                                             ["X-1", "X-1/S01"]))
        self.assertEqual(s.chunk_by_id("a#2").item_ids, ["X-2"])
        self.assertIsNone(s.chunk_by_id("missing"))
        self.assertEqual(s.artifacts_for(["X-1"]), [Artifact("X-1", "output/x.bpmn", "bpmn")])
        self.assertEqual(len(s.rids_for_prefix("X-")), 2)
        self.assertEqual(s.count(), 2)

    def test_vector_and_keyword_search_find_the_chunk(self):
        s, _ = self.filled()
        rid = s.rids_for_item("X-1")[0]
        self.assertEqual(s.vector_search(self.e.embed_query("absence accrual"), 1)[0][0], rid)
        self.assertEqual(s.keyword_search("accrual", 5)[0][0], rid)
        self.assertEqual(s.keyword_search("!!!", 5), [])

    def test_replacing_a_file_removes_its_old_chunks(self):
        s, _ = self.filled()
        new = [mk("a#3", "carryover", ["X-3"])]
        s.replace_file("catalog/a.yaml", "sha2", new, self.vecs(new), [])
        self.assertEqual(s.count(), 1)
        self.assertEqual(s.rids_for_item("X-1"), [])
        self.assertEqual(s.keyword_search("accrual", 5), [])
        self.assertEqual(s.artifacts_for(["X-1"]), [])
        self.assertEqual(s.file_shas(), {"catalog/a.yaml": "sha2"})

    def test_remove_file(self):
        s, _ = self.filled()
        s.remove_file("catalog/a.yaml")
        self.assertEqual((s.count(), s.file_shas(), s.source_paths()), (0, {}, []))

    def test_vectors_are_found_by_embedded_text(self):
        s, cs = self.filled()
        got = s.vectors_by_embed_sha([embed_sha(cs[0]), "nope"])
        self.assertEqual(list(got), [embed_sha(cs[0])])
        for x, y in zip(got[embed_sha(cs[0])], self.vecs(cs)[0]):
            self.assertAlmostEqual(x, y, places=5)

    def test_model_mismatch_is_refused_and_rebuild_clears(self):
        s, _ = self.filled()
        with self.assertRaises(StoreError):
            s.set_embedder("fake", "other-model", 64)
        with self.assertRaises(StoreError):
            s.check_embedder("other-model", 64)
        s.set_embedder("fake", "other-model", 32, rebuild=True)
        self.assertEqual((s.count(), s.meta()["dim"], s.meta()["model_id"]), (0, "32", "other-model"))

    def test_replace_needs_embedder_and_matching_vectors(self):
        s = self.open()
        with self.assertRaises(StoreError):
            s.replace_file("a", "s", [mk("a#1")], [[0.0] * 64], [])
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        with self.assertRaises(StoreError):
            s.replace_file("a", "s", [mk("a#1")], [], [])

    def test_private_needs_private_mode(self):
        with self.assertRaises(StoreError):
            Store("private", root=self.root)
        s = Store("private", root=self.root, private_ok=True)
        self.addCleanup(s.close)
        self.assertEqual(s.path, self.root / "private" / "private.db")

    def test_readonly_needs_an_existing_index(self):
        with self.assertRaises(StoreError):
            Store("public", root=self.root, readonly=True)
        s, _ = self.filled()
        s.close()
        ro = Store("public", root=self.root, readonly=True)
        self.addCleanup(ro.close)
        self.assertEqual(ro.count(), 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_store.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'rag.store'`.

- [ ] **Step 3: Write the implementation**

`local/rag/store.py`:

```python
"""SQLite store for one index: chunks, item links, artifacts, FTS5 keywords and sqlite-vec vectors."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import struct
from pathlib import Path

import sqlite_vec

from rag.chunk import Artifact, Chunk

REPO = Path(__file__).resolve().parents[2]
INDEX_ROOT = REPO / "data" / "index"
SCHEMA_VERSION = "1"
IGNORE_LINE = "/data/index/"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files(source_path TEXT PRIMARY KEY, sha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks(
  rid INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, source_path TEXT NOT NULL,
  source_sha TEXT NOT NULL, heading_path TEXT NOT NULL, guide TEXT NOT NULL, part_no TEXT NOT NULL,
  release TEXT NOT NULL, printed_pages TEXT NOT NULL, pdf_pages TEXT NOT NULL, url TEXT NOT NULL,
  flags TEXT NOT NULL, text TEXT NOT NULL, embed_sha TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chunks_source ON chunks(source_path);
CREATE INDEX IF NOT EXISTS chunks_embed_sha ON chunks(embed_sha);
CREATE TABLE IF NOT EXISTS chunk_items(rid INTEGER NOT NULL, item_id TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chunk_items_item ON chunk_items(item_id);
CREATE INDEX IF NOT EXISTS chunk_items_rid ON chunk_items(rid);
CREATE TABLE IF NOT EXISTS artifacts(item_id TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
  source_path TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS artifacts_item ON artifacts(item_id);
CREATE INDEX IF NOT EXISTS artifacts_source ON artifacts(source_path);
CREATE VIRTUAL TABLE IF NOT EXISTS fts_chunks USING fts5(heading_path, text);
"""
_COLS = ("id", "kind", "source_path", "source_sha", "heading_path", "guide", "part_no", "release",
         "printed_pages", "pdf_pages", "url", "flags", "text")


class StoreError(RuntimeError):
    pass


def index_path(index: str, root: Path = INDEX_ROOT) -> Path:
    if index == "public":
        return Path(root) / "public.db"
    if index == "private":
        return Path(root) / "private" / "private.db"
    raise StoreError(f"unknown index {index!r}")


def embed_sha(chunk: Chunk) -> str:
    return hashlib.sha256(chunk.embed_text().encode("utf-8")).hexdigest()


def _check_ignored(root: Path) -> None:
    """The real index folder must be git-ignored before anything is written there."""
    if Path(root).resolve() != INDEX_ROOT.resolve():
        return
    gi = REPO / ".gitignore"
    lines = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    if IGNORE_LINE not in (ln.strip() for ln in lines):
        raise StoreError(f"{IGNORE_LINE} is not in .gitignore; refusing to write an index git could pick up")


class Store:
    def __init__(self, index: str, *, root: Path = INDEX_ROOT, private_ok: bool = False, readonly: bool = False):
        if index not in ("public", "private"):
            raise StoreError(f"unknown index {index!r}")
        if index == "private" and not private_ok:
            raise StoreError("the private index opens only in private mode")
        _check_ignored(root)
        self.index = index
        self.path = index_path(index, root)
        if readonly:
            if not self.path.exists():
                raise StoreError(f"no {index} index at {self.path}; run rex_ingest.py first")
            self.db = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        if not readonly:
            self.db.executescript(SCHEMA)

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    # ------------------------------------------------------------------ meta and embedder

    def meta(self) -> dict[str, str]:
        return dict(self.db.execute("SELECT key, value FROM meta"))

    def set_meta(self, key: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    def _has_vectors(self) -> bool:
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'vec_chunks'").fetchone() is not None

    def _require_vectors(self) -> None:
        if not self._has_vectors():
            raise StoreError("the index has no embedder set; call set_embedder first")

    def check_embedder(self, model_id: str, dim: int) -> None:
        m = self.meta()
        if (m.get("model_id"), m.get("dim")) != (model_id, str(dim)):
            raise StoreError(f"the {self.index} index was built with {m.get('model_id')} (dim {m.get('dim')}); "
                             f"the configured embedder is {model_id} (dim {dim}). Rerun rex_ingest.py --rebuild.")

    def set_embedder(self, backend: str, model_id: str, dim: int, *, rebuild: bool = False) -> None:
        m = self.meta()
        if rebuild:
            self.clear()
        elif m.get("model_id") and (m["model_id"], m["dim"]) != (model_id, str(dim)):
            self.check_embedder(model_id, dim)
        with self.db:
            for k, v in {"backend": backend, "model_id": model_id, "dim": str(dim),
                         "schema_version": SCHEMA_VERSION}.items():
                self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
            self.db.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks USING vec0(embedding float[{int(dim)}])")

    def clear(self) -> None:
        with self.db:
            self.db.execute("DROP TABLE IF EXISTS vec_chunks")
            for table in ("chunks", "chunk_items", "artifacts", "files", "fts_chunks", "meta"):
                self.db.execute(f"DELETE FROM {table}")

    # ------------------------------------------------------------------ writing

    def file_shas(self) -> dict[str, str]:
        return dict(self.db.execute("SELECT source_path, sha FROM files"))

    def _delete_source(self, source_path: str) -> None:
        rids = [r for (r,) in self.db.execute("SELECT rid FROM chunks WHERE source_path = ?", (source_path,))]
        for rid in rids:
            self.db.execute("DELETE FROM chunk_items WHERE rid = ?", (rid,))
            self.db.execute("DELETE FROM fts_chunks WHERE rowid = ?", (rid,))
            if self._has_vectors():
                self.db.execute("DELETE FROM vec_chunks WHERE rowid = ?", (rid,))
        self.db.execute("DELETE FROM chunks WHERE source_path = ?", (source_path,))
        self.db.execute("DELETE FROM artifacts WHERE source_path = ?", (source_path,))

    def replace_file(self, source_path: str, sha: str, chunks: list[Chunk], vectors: list[list[float]],
                     artifacts: list[Artifact]) -> None:
        """Replace everything one source file contributed, in one transaction."""
        self._require_vectors()
        if len(chunks) != len(vectors):
            raise StoreError(f"{source_path}: {len(chunks)} chunks but {len(vectors)} vectors")
        with self.db:
            self._delete_source(source_path)
            for c, v in zip(chunks, vectors):
                row = [getattr(c, col) for col in _COLS]
                row[_COLS.index("flags")] = json.dumps(c.flags)
                cur = self.db.execute(f"INSERT INTO chunks({', '.join(_COLS)}, embed_sha) "
                                      f"VALUES ({', '.join('?' * (len(_COLS) + 1))})", row + [embed_sha(c)])
                rid = cur.lastrowid
                self.db.executemany("INSERT INTO chunk_items VALUES (?, ?)",
                                    [(rid, i) for i in dict.fromkeys(c.item_ids)])
                self.db.execute("INSERT INTO fts_chunks(rowid, heading_path, text) VALUES (?, ?, ?)",
                                (rid, c.heading_path, c.text))
                self.db.execute("INSERT INTO vec_chunks(rowid, embedding) VALUES (?, ?)",
                                (rid, sqlite_vec.serialize_float32(v)))
            self.db.executemany("INSERT INTO artifacts VALUES (?, ?, ?, ?)",
                                [(a.item_id, a.path, a.kind, source_path) for a in dict.fromkeys(artifacts)])
            self.db.execute("INSERT OR REPLACE INTO files VALUES (?, ?)", (source_path, sha))

    def remove_file(self, source_path: str) -> None:
        with self.db:
            self._delete_source(source_path)
            self.db.execute("DELETE FROM files WHERE source_path = ?", (source_path,))

    # ------------------------------------------------------------------ reading

    def vectors_by_embed_sha(self, shas: list[str]) -> dict[str, list[float]]:
        """Stored vectors for chunks whose embedded text has these sha256 values (to skip re-embedding)."""
        if not self._has_vectors():
            return {}
        out: dict[str, list[float]] = {}
        uniq = list(dict.fromkeys(shas))
        for i in range(0, len(uniq), 500):
            batch = uniq[i:i + 500]
            rows = self.db.execute(f"SELECT embed_sha, MIN(rid) FROM chunks WHERE embed_sha IN "
                                   f"({', '.join('?' * len(batch))}) GROUP BY embed_sha", batch).fetchall()
            for sha, rid in rows:
                blob = self.db.execute("SELECT embedding FROM vec_chunks WHERE rowid = ?", (rid,)).fetchone()
                if blob:
                    out[sha] = list(struct.unpack(f"{len(blob[0]) // 4}f", blob[0]))
        return out

    def vector_search(self, vector: list[float], k: int) -> list[tuple[int, float]]:
        self._require_vectors()
        return [(rid, dist) for rid, dist in self.db.execute(
            "SELECT rowid, distance FROM vec_chunks WHERE embedding MATCH ? AND k = ? ORDER BY distance",
            (sqlite_vec.serialize_float32(vector), int(k)))]

    def keyword_search(self, query: str, k: int) -> list[tuple[int, float]]:
        terms = re.findall(r"\w+", query)
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        return [(rid, score) for rid, score in self.db.execute(
            "SELECT rowid, bm25(fts_chunks) FROM fts_chunks WHERE fts_chunks MATCH ? "
            "ORDER BY bm25(fts_chunks) LIMIT ?", (match, int(k)))]

    def rids_for_item(self, item_id: str) -> list[int]:
        return [r for (r,) in self.db.execute(
            "SELECT DISTINCT rid FROM chunk_items WHERE item_id = ? ORDER BY rid", (item_id,))]

    def rids_for_prefix(self, prefix: str) -> list[int]:
        like = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        return [r for (r,) in self.db.execute(
            "SELECT DISTINCT rid FROM chunk_items WHERE item_id LIKE ? ESCAPE '\\' ORDER BY rid", (like,))]

    def _item_ids(self, rid: int) -> list[str]:
        return [i for (i,) in self.db.execute("SELECT item_id FROM chunk_items WHERE rid = ? ORDER BY rowid", (rid,))]

    def _row_to_chunk(self, rid: int, row: tuple) -> Chunk:
        values = dict(zip(_COLS, row))
        values["flags"] = json.loads(values["flags"])
        return Chunk(index=self.index, item_ids=self._item_ids(rid), **values)

    def chunk(self, rid: int) -> Chunk:
        row = self.db.execute(f"SELECT {', '.join(_COLS)} FROM chunks WHERE rid = ?", (rid,)).fetchone()
        if row is None:
            raise StoreError(f"no chunk with rid {rid}")
        return self._row_to_chunk(rid, row)

    def chunk_by_id(self, chunk_id: str) -> Chunk | None:
        row = self.db.execute(f"SELECT rid, {', '.join(_COLS)} FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        return None if row is None else self._row_to_chunk(row[0], row[1:])

    def artifacts_for(self, item_ids: list[str]) -> list[Artifact]:
        ids = list(dict.fromkeys(item_ids))
        if not ids:
            return []
        rows = self.db.execute(f"SELECT DISTINCT item_id, path, kind FROM artifacts WHERE item_id IN "
                               f"({', '.join('?' * len(ids))}) ORDER BY path, item_id", ids)
        return [Artifact(*r) for r in rows]

    def guide_releases(self) -> list[tuple[str, str]]:
        return list(self.db.execute(
            "SELECT DISTINCT guide, release FROM chunks WHERE kind = 'guide_topic' AND guide != ''"))

    def source_paths(self) -> list[str]:
        return [p for (p,) in self.db.execute("SELECT DISTINCT source_path FROM chunks ORDER BY source_path")]

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_store.py -q`
Expected: PASS (9 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/store.py local/tests/test_rag_store.py
git commit -m "Add SQLite and sqlite-vec store for the REX vector index" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Catalog parser and parse context

**Files:**
- Create: `local/rag/parsers/catalog_yaml.py`, `local/rag/context.py`, `local/tests/rag_fixtures.py`
- Test: `local/tests/test_rag_catalog.py`

**Interfaces:**
- Consumes: `Chunk`, `SourceFile`, `common.*` (Task 1).
- Produces:
  - `catalog_yaml.doc_file(cat, area, proc) -> str`,
    `catalog_yaml.parse_catalog(cat, rel, sha, index, max_tokens=800) -> list[Chunk]`,
    `catalog_yaml.parse(src, ctx) -> tuple[list[Chunk], list[Artifact]]`
  - `context.GuideMeta(code, title, part_no, release, url)` (frozen)
  - `context.ParseContext(index, cache_dir, known_ids=set(), guides={}, l3_pages={}, catalog_words={}, fingerprint="")`
    with `l3_for_pages(filename, lo, hi) -> list[str]` and `words_for(item_ids) -> set[str]`
  - `context.build_context(index, catalog_dir, cache_dir) -> ParseContext`
  - `rag_fixtures.CATALOG` (str), `rag_fixtures.write_export(root, files) -> Path`,
    `rag_fixtures.fake_config(path) -> Path`

- [ ] **Step 1: Write the fixtures and the failing test**

`local/tests/rag_fixtures.py`:

```python
"""Synthetic fixtures for the rag tests: a small catalog, an export writer and a fake-embedder config."""
import hashlib
import json
from pathlib import Path

CATALOG = """\
guide:
  id: XYZ
  name: Things Management
  title: Implementing Things
  source_release: 26D
  source_doc: https://docs.oracle.com/xyz/implementing-things.pdf
  source_part_no: G00000-01
  source_file: faxyz_26d_implementing-things.pdf
refs:
  help_topic: {title: "Things / Defining things", release: "12.4", url: "https://help.example.com/things/1"}
  using: {title: Using Things, release: 26D, part_no: G00000-02, file: fuxyz_26d_using-things.pdf,
          url: "https://docs.oracle.com/xyz/using-things.pdf"}
areas:
- id: XYZ-ABS
  name: Absence Plans
  chapter: 1
  page: 1
  processes:
  - id: XYZ-ABS-01
    name: Define accrual rules
    node_type: process
    relevance: standard
    status: l4-draft
    primary_role: HR_APP_ADMIN
    page: 2
    notes: Accrual rules set the rate.
    steps:
      - {id: S01, name: Accruals are needed, type: startEvent, lane: HR_APP_ADMIN, page: 2, next: [S02]}
      - {id: S02, name: Define the accrual rule, type: userTask, lane: HR_APP_ADMIN, page: 3, ref: help_topic,
         notes: Rate and frequency., next: [S03]}
      - {id: S03, name: Carry over?, type: exclusiveGateway, lane: HR_APP_ADMIN, page: 3,
         next: [{to: S04, label: "Yes"}, {to: E01, label: "No"}]}
      - {id: S04, name: Define carryover, type: userTask, lane: HR_APP_ADMIN, page: 4, next: [E01]}
      - {id: E01, name: Accrual rules in place, type: endEvent, lane: HR_APP_ADMIN, page: 4}
  - id: XYZ-ABS-02
    name: Review balances
    node_type: process
    status: skeleton
    doc: using
    page: 10
"""


def write_export(root: Path, files: dict) -> Path:
    """Write files (str or bytes) under root and a rex-export-style manifest.json listing them."""
    root.mkdir(parents=True, exist_ok=True)
    entries = []
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8") if isinstance(content, str) else content
        p.write_bytes(data)
        entries.append({"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (root / "manifest.json").write_text(json.dumps({"rex_commit": "test", "files": entries}), encoding="utf-8")
    return root


def fake_config(path: Path) -> Path:
    path.write_text("backend: fake\nbatch_size: 2\n", encoding="utf-8")
    return path
```

`local/tests/test_rag_catalog.py`:

```python
"""rag.parsers.catalog_yaml and rag.context on a synthetic catalog."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.context import build_context  # noqa: E402
from rag.parsers.catalog_yaml import parse_catalog  # noqa: E402
from rag_fixtures import CATALOG  # noqa: E402


class CatalogChunks(unittest.TestCase):
    def setUp(self):
        self.chunks = parse_catalog(yaml.safe_load(CATALOG), "catalog/xyz.yaml", "sha", "public")
        self.by_id = {c.id: c for c in self.chunks}

    def test_one_l3_chunk_per_process_cited_from_guide_or_doc_ref(self):
        a = self.by_id["catalog/xyz.yaml#XYZ-ABS-01"]
        self.assertEqual((a.kind, a.heading_path),
                         ("l3_process", "Things Management > Absence Plans > Define accrual rules"))
        self.assertEqual((a.guide, a.part_no, a.release, a.printed_pages, a.url),
                         ("faxyz", "G00000-01", "26D", "2", "https://docs.oracle.com/xyz/implementing-things.pdf"))
        self.assertIn("status: l4-draft", a.text)
        self.assertIn("Accrual rules set the rate.", a.text)
        b = self.by_id["catalog/xyz.yaml#XYZ-ABS-02"]
        self.assertEqual((b.guide, b.part_no, b.printed_pages), ("fuxyz", "G00000-02", "10"))

    def test_flow_chunk_keeps_order_branches_notes_and_step_ids(self):
        f = self.by_id["catalog/xyz.yaml#XYZ-ABS-01/flow"]
        self.assertEqual(f.kind, "l4_flow")
        self.assertIn("S03 [exclusiveGateway] Carry over? (lane HR_APP_ADMIN) -> Yes: S04; No: E01", f.text)
        self.assertIn("S02 [userTask] Define the accrual rule (lane HR_APP_ADMIN)\n  Rate and frequency.", f.text)
        self.assertLess(f.text.index("S01 "), f.text.index("S04 "))
        self.assertIn("Sources: Things / Defining things (https://help.example.com/things/1)", f.text)
        self.assertEqual(f.item_ids, ["XYZ-ABS-01", "XYZ-ABS-01/S01", "XYZ-ABS-01/S02", "XYZ-ABS-01/S03",
                                      "XYZ-ABS-01/S04", "XYZ-ABS-01/E01"])
        self.assertEqual((f.printed_pages, f.url, f.release), ("2-4", "https://help.example.com/things/1", "12.4"))
        self.assertNotIn("catalog/xyz.yaml#XYZ-ABS-02/flow", self.by_id)

    def test_long_flow_splits_by_step_ranges(self):
        chunks = parse_catalog(yaml.safe_load(CATALOG), "catalog/xyz.yaml", "sha", "public", max_tokens=12)
        flows = [c for c in chunks if c.kind == "l4_flow"]
        self.assertGreater(len(flows), 1)
        self.assertTrue(flows[0].id.endswith("/flow-1"))
        self.assertEqual(flows[0].flags, [f"split:1/{len(flows)}"])
        self.assertEqual(sum(len(c.item_ids) - 1 for c in flows), 5)


class Context(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cat_dir = Path(self.tmp.name) / "catalog"
        self.cat_dir.mkdir()
        (self.cat_dir / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        (self.cat_dir / "broken.yaml").write_text("guide: [unclosed", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_known_ids_guides_pages_and_words(self):
        ctx = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache")
        self.assertTrue({"XYZ", "XYZ-ABS", "XYZ-ABS-01", "XYZ-ABS-01/S01", "XYZ-ABS-02"} <= ctx.known_ids)
        self.assertEqual(ctx.guides["faxyz_26d_implementing-things.pdf"].part_no, "G00000-01")
        self.assertEqual(ctx.guides["fuxyz_26d_using-things.pdf"].title, "Using Things")
        self.assertEqual(ctx.l3_for_pages("faxyz_26d_implementing-things.pdf", 1, 3), ["XYZ-ABS-01"])
        self.assertEqual(ctx.l3_for_pages("fuxyz_26d_using-things.pdf", 1, 9), [])
        self.assertIn("accrual", ctx.words_for(["XYZ-ABS-01"]))

    def test_fingerprint_changes_with_the_catalog(self):
        before = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        (self.cat_dir / "xyz.yaml").write_text(CATALOG.replace("set the rate", "set the daily rate"), encoding="utf-8")
        after = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        self.assertTrue(before and after and before != after)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_catalog.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'rag.context'`.

- [ ] **Step 3: Write the implementation**

`local/rag/parsers/catalog_yaml.py`:

```python
"""Catalog YAML: one chunk per L3 process and one per L4 flow, cited from the guide, its refs or the step refs."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml

from rag.chunk import Artifact, Chunk, SourceFile
from rag.parsers.common import MAX_TOKENS, approx_tokens, file_code

if TYPE_CHECKING:
    from rag.context import ParseContext


@dataclass(frozen=True)
class Doc:
    code: str
    part_no: str
    release: str
    url: str


def doc_file(cat: dict, area: dict, proc: dict) -> str:
    """PDF file an L3 cites: its own or its area's `doc` ref when that ref has a file, else the guide's."""
    key = proc.get("doc") or area.get("doc")
    refs = cat.get("refs") or {}
    if key and isinstance(refs.get(key), dict) and refs[key].get("file"):
        return refs[key]["file"]
    return (cat.get("guide") or {}).get("source_file", "")


def _doc(cat: dict, area: dict, proc: dict) -> Doc:
    key = proc.get("doc") or area.get("doc")
    ref = (cat.get("refs") or {}).get(key) if key else None
    if isinstance(ref, dict) and ref.get("file"):
        return Doc(file_code(ref["file"]), str(ref.get("part_no", "")), str(ref.get("release", "")),
                   str(ref.get("url", "")))
    g = cat.get("guide") or {}
    return Doc(file_code(g.get("source_file", "")) or str(g.get("id", "")), str(g.get("source_part_no", "")),
               str(g.get("source_release", "")), str(g.get("source_doc", "")))


def _l3_text(area: dict, proc: dict) -> str:
    lines = [f"{proc['id']} {proc.get('name', '')}".strip(),
             f"Area: {area.get('id', '')} {area.get('name', '')}".strip()]
    for key in ("node_type", "relevance", "status", "primary_role"):
        if proc.get(key):
            lines.append(f"{key}: {proc[key]}")
    if proc.get("notes"):
        lines.append(str(proc["notes"]).strip())
    return "\n".join(lines)


def _step_line(step: dict) -> str:
    line = f"{step.get('id', '')} [{step.get('type', '')}] {step.get('name', '')}"
    if step.get("lane"):
        line += f" (lane {step['lane']})"
    labels = [f"{n['label']}: {n['to']}" for n in step.get("next") or [] if isinstance(n, dict) and n.get("label")]
    if labels:
        line += " -> " + "; ".join(labels)
    if step.get("notes"):
        line += f"\n  {str(step['notes']).strip()}"
    return line


def _groups(steps: list[dict], max_tokens: int) -> list[list[dict]]:
    groups: list[list[dict]] = []
    cur: list[dict] = []
    size = 0
    for s in steps:
        t = approx_tokens(_step_line(s))
        if cur and size + t > max_tokens:
            groups.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += t
    if cur:
        groups.append(cur)
    return groups


def _pages(steps: list[dict], fallback) -> str:
    pages = sorted(int(s["page"]) for s in steps if str(s.get("page", "")).isdigit())
    if not pages:
        return str(fallback) if fallback else ""
    return str(pages[0]) if pages[0] == pages[-1] else f"{pages[0]}-{pages[-1]}"


def _flow_chunks(cat: dict, proc: dict, rel: str, sha: str, index: str, head: str, doc: Doc,
                 max_tokens: int) -> list[Chunk]:
    pid = proc["id"]
    refs = cat.get("refs") or {}
    groups = _groups(proc["steps"], max_tokens)
    out: list[Chunk] = []
    for n, group in enumerate(groups, 1):
        used = [refs[s["ref"]] for s in group if isinstance(refs.get(s.get("ref")), dict)]
        used = list({(r.get("url") or r.get("title")): r for r in used}.values())
        lines = [f"{pid} {proc.get('name', '')} - L4 flow"] + [_step_line(s) for s in group]
        if used:
            lines.append("Sources: " + "; ".join(f"{r.get('title', '')} ({r.get('url', '')})" for r in used))
        split = len(groups) > 1
        out.append(Chunk(
            id=f"{rel}#{pid}/flow" + (f"-{n}" if split else ""), index=index, kind="l4_flow", source_path=rel,
            source_sha=sha, text="\n".join(lines),
            item_ids=[pid] + [f"{pid}/{s['id']}" for s in group if s.get("id")],
            heading_path=f"{head} > L4 flow", guide=doc.code, part_no=doc.part_no,
            release=next((str(r["release"]) for r in used if r.get("release")), "") or doc.release,
            printed_pages=_pages(group, proc.get("page")),
            url=next((r["url"] for r in used if r.get("url")), "") or doc.url,
            flags=[f"split:{n}/{len(groups)}"] if split else []))
    return out


def parse_catalog(cat, rel: str, sha: str, index: str, max_tokens: int = MAX_TOKENS) -> list[Chunk]:
    if not isinstance(cat, dict):
        return []
    g = cat.get("guide") or {}
    gname = g.get("name") or g.get("id", "")
    out: list[Chunk] = []
    for area in cat.get("areas") or []:
        for proc in area.get("processes") or []:
            if not proc.get("id"):
                continue
            doc = _doc(cat, area, proc)
            head = " > ".join(x for x in (gname, area.get("name", ""), proc.get("name", "")) if x)
            out.append(Chunk(id=f"{rel}#{proc['id']}", index=index, kind="l3_process", source_path=rel,
                             source_sha=sha, text=_l3_text(area, proc), item_ids=[proc["id"]], heading_path=head,
                             guide=doc.code, part_no=doc.part_no, release=doc.release,
                             printed_pages=str(proc["page"]) if proc.get("page") else "", url=doc.url))
            if proc.get("steps"):
                out.extend(_flow_chunks(cat, proc, rel, sha, index, head, doc, max_tokens))
    return out


def parse(src: SourceFile, ctx: "ParseContext") -> tuple[list[Chunk], list[Artifact]]:
    cat = yaml.safe_load(src.path.read_text(encoding="utf-8"))
    return parse_catalog(cat, src.rel, src.sha, src.index), []
```

`local/rag/context.py`:

```python
"""What parsers need to know from the catalogs: known item IDs, guide metadata, L3 pages and catalog wording."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from rag.parsers.catalog_yaml import doc_file, parse_catalog
from rag.parsers.common import file_code, normalise, sha256_file


@dataclass(frozen=True)
class GuideMeta:
    code: str
    title: str
    part_no: str
    release: str
    url: str


@dataclass
class ParseContext:
    index: str
    cache_dir: Path
    known_ids: set[str] = field(default_factory=set)
    guides: dict[str, GuideMeta] = field(default_factory=dict)                # by PDF file name
    l3_pages: dict[str, list[tuple[int, str]]] = field(default_factory=dict)  # PDF file name -> (printed page, L3)
    catalog_words: dict[str, set[str]] = field(default_factory=dict)          # item ID -> words of its catalog text
    fingerprint: str = ""

    def l3_for_pages(self, filename: str, lo: int, hi: int) -> list[str]:
        return [pid for page, pid in self.l3_pages.get(filename, []) if lo <= page <= hi]

    def words_for(self, item_ids: list[str]) -> set[str]:
        out: set[str] = set()
        for i in item_ids:
            out |= self.catalog_words.get(i, set())
        return out


def build_context(index: str, catalog_dir: Path, cache_dir: Path) -> ParseContext:
    ctx = ParseContext(index, Path(cache_dir))
    fp = hashlib.sha256()
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        fp.update(f"{path.name}:{sha256_file(path)}\n".encode("utf-8"))
        try:
            cat = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue  # ingest reports the broken file when it tries to parse it
        if not isinstance(cat, dict) or "areas" not in cat:
            continue
        g = cat.get("guide") or {}
        if g.get("id"):
            ctx.known_ids.add(str(g["id"]))
        if g.get("source_file"):
            ctx.guides[g["source_file"]] = GuideMeta(
                file_code(g["source_file"]), str(g.get("title") or g.get("name", "")),
                str(g.get("source_part_no", "")), str(g.get("source_release", "")), str(g.get("source_doc", "")))
        for ref in (cat.get("refs") or {}).values():
            if isinstance(ref, dict) and ref.get("file"):
                ctx.guides.setdefault(ref["file"], GuideMeta(
                    file_code(ref["file"]), str(ref.get("title", "")), str(ref.get("part_no", "")),
                    str(ref.get("release", "")), str(ref.get("url", ""))))
        for area in cat.get("areas") or []:
            if area.get("id"):
                ctx.known_ids.add(str(area["id"]))
            for proc in area.get("processes") or []:
                pid = proc.get("id")
                if not pid:
                    continue
                ctx.known_ids.add(pid)
                ctx.known_ids.update(f"{pid}/{s['id']}" for s in proc.get("steps") or [] if s.get("id"))
                if str(proc.get("page", "")).isdigit():
                    ctx.l3_pages.setdefault(doc_file(cat, area, proc), []).append((int(proc["page"]), pid))
        for c in parse_catalog(cat, path.name, "", index):
            words = set(normalise(c.text).split())
            for item in c.item_ids:
                ctx.catalog_words.setdefault(item, set()).update(words)
    ctx.fingerprint = fp.hexdigest()
    return ctx
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_catalog.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/parsers/catalog_yaml.py local/rag/context.py local/tests/rag_fixtures.py local/tests/test_rag_catalog.py
git commit -m "Add catalog parser and parse context for the REX vector index" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Sources, incremental ingest and the ingest CLI

**Files:**
- Create: `local/rag/sources.py`, `local/rag/parsers/registry.py`, `local/rag/ingest.py`, `local/rag/rex_ingest.py`
- Test: `local/tests/test_rag_ingest.py`

**Interfaces:**
- Consumes: `SourceFile`, `sha256_file` (Task 1); `make_embedder`, `load_config`, `EmbedderError`, `FakeEmbedder`
  (Task 2); `Store`, `StoreError`, `INDEX_ROOT`, `index_path`, `embed_sha` (Task 3); `build_context`, `ParseContext`,
  `catalog_yaml.parse` (Task 4).
- Produces:
  - `sources.DATA`, `sources.SourceError`, `sources.classify_public(rel) -> tuple[str,str] | None`,
    `sources.public_sources(export_root, data_root=DATA) -> list[SourceFile]`,
    `sources.private_parser(suffix) -> str | None`, `sources.private_sources(data_root=DATA) -> list[SourceFile]`
  - `registry.PARSERS: dict[str, Callable[[SourceFile, ParseContext], tuple[list[Chunk], list[Artifact]]]]`
  - `ingest.Report` (fields `index, parsed, unchanged, removed, skipped, counts, artifacts, reused, flagged,
    stopped, seconds`; methods `summary() -> str`, `to_text() -> str`)
  - `ingest.ingest(store, embedder, sources, ctx, *, batch_size=32, rebuild=False) -> Report`
  - `rex_ingest.main(argv=None) -> int` (0 ok, 1 stopped by the embedder, 2 refused)

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_ingest.py`:

```python
"""rag.sources, rag.ingest and rex_ingest: public sources, incremental updates, failures, refusals."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_ingest, sources  # noqa: E402
from rag.chunk import SourceFile  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import EmbedderError, FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.store import Store, StoreError  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


class FlakyEmbedder(FakeEmbedder):
    def __init__(self, fail_after):
        super().__init__()
        self.calls = 0
        self.fail_after = fail_after

    def embed_documents(self, texts):
        self.calls += 1
        if self.calls > self.fail_after:
            raise EmbedderError("LM Studio went away")
        return super().embed_documents(texts)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.export = self.base / "export"
        self.data = self.base / "data"
        self.data.mkdir()
        self.root = self.base / "index"

    def tearDown(self):
        self.tmp.cleanup()

    def run_ingest(self, embedder=None, files=None, **kw):
        write_export(self.export, files or {"catalog/xyz.yaml": CATALOG})
        srcs = sources.public_sources(self.export, data_root=self.data)
        ctx = build_context("public", self.export / "catalog", self.base / "cache")
        with Store("public", root=self.root) as store:
            rep = ingest(store, embedder or FakeEmbedder(), srcs, ctx, batch_size=2, **kw)
            return rep, store.count(), store.source_paths()


class PublicSources(Base):
    def test_classification(self):
        c = sources.classify_public
        self.assertEqual(c("catalog/abs.yaml"), ("catalog", "l3_process"))
        self.assertEqual(c("catalog/crosswalk/abs.yaml"), ("yaml", "reference"))
        self.assertEqual(c("pdf/faiam_x.pdf"), ("guide_pdf", "guide_topic"))
        self.assertEqual(c("output/by_application/A/B/x_sop.md"), ("generated_md", "generated_section"))
        self.assertEqual(c("output/bpmn/X-1.bpmn"), ("artifact", "artifact"))
        self.assertEqual(c("roles/lane_pools.yaml"), ("yaml", "role"))
        self.assertEqual(c("scope/process_flags.yaml"), ("yaml", "scope"))
        self.assertEqual(c("applications.yaml"), ("yaml", "reference"))
        self.assertEqual(c("docs/guide.md"), ("markdown", "reference"))
        self.assertIsNone(c("media/logo.png"))

    def test_refusals(self):
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.base / "nowhere", data_root=self.data)
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.data, data_root=self.data)
        write_export(self.export, {"answers/a.md": "private"})
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.export, data_root=self.data)

    def test_sha_comes_from_the_manifest(self):
        write_export(self.export, {"catalog/xyz.yaml": CATALOG})
        man = json.loads((self.export / "manifest.json").read_text(encoding="utf-8"))
        [src] = sources.public_sources(self.export, data_root=self.data)
        self.assertEqual((src.index, src.rel, src.sha), ("public", "catalog/xyz.yaml", man["files"][0]["sha256"]))


class Incremental(Base):
    def test_first_run_then_unchanged(self):
        rep, count, paths = self.run_ingest()
        self.assertEqual((rep.parsed, rep.counts["l3_process"], rep.counts["l4_flow"]), (["catalog/xyz.yaml"], 2, 1))
        self.assertEqual((count, paths), (3, ["catalog/xyz.yaml"]))
        rep2, count2, _ = self.run_ingest()
        self.assertEqual((rep2.parsed, rep2.unchanged, count2), ([], 1, 3))

    def test_changed_file_is_reparsed_and_unchanged_text_reuses_vectors(self):
        self.run_ingest()
        rep, count, _ = self.run_ingest(files={"catalog/xyz.yaml": CATALOG.replace("Review balances",
                                                                                  "Review all balances")})
        self.assertEqual((rep.parsed, count), (["catalog/xyz.yaml"], 3))
        self.assertEqual(rep.reused, 2)

    def test_removed_file_loses_its_chunks(self):
        self.run_ingest(files={"catalog/xyz.yaml": CATALOG, "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        rep, count, paths = self.run_ingest()
        self.assertEqual((rep.removed, paths, count), (["catalog/abc.yaml"], ["catalog/xyz.yaml"], 3))

    def test_broken_file_is_skipped_and_the_run_continues(self):
        rep, count, _ = self.run_ingest(files={"catalog/bad.yaml": "guide: [unclosed", "catalog/xyz.yaml": CATALOG})
        self.assertEqual([p for p, _ in rep.skipped], ["catalog/bad.yaml"])
        self.assertEqual((rep.parsed, count), (["catalog/xyz.yaml"], 3))

    def test_embedder_failure_stops_but_finished_files_stay(self):
        files = {"catalog/abc.yaml": CATALOG.replace("XYZ", "ABC"), "catalog/xyz.yaml": CATALOG}
        rep, count, paths = self.run_ingest(embedder=FlakyEmbedder(fail_after=2), files=files)
        self.assertIn("LM Studio went away", rep.stopped)
        self.assertEqual((rep.parsed, paths, count), (["catalog/abc.yaml"], ["catalog/abc.yaml"], 3))

    def test_unknown_parser_is_skipped_and_wrong_index_refused(self):
        ctx = build_context("public", self.base, self.base / "cache")
        odd = SourceFile("public", self.base / "x.bin", "x.bin", "s", "nope", "reference")
        with Store("public", root=self.root) as store:
            rep = ingest(store, FakeEmbedder(), [odd], ctx)
            self.assertEqual(rep.skipped, [("x.bin", "no parser registered for 'nope'")])
            wrong = SourceFile("private", self.base / "a.md", "data/a.md", "s", "markdown", "answer")
            with self.assertRaises(StoreError):
                ingest(store, FakeEmbedder(), [wrong], ctx)

    def test_catalog_change_reparses_every_file(self):
        self.run_ingest(files={"catalog/xyz.yaml": CATALOG, "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        rep, _, _ = self.run_ingest(files={"catalog/xyz.yaml": CATALOG.replace("set the rate", "set it"),
                                           "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        self.assertEqual(sorted(rep.parsed), ["catalog/abc.yaml", "catalog/xyz.yaml"])


class Cli(Base):
    def test_public_run_writes_a_report(self):
        write_export(self.export, {"catalog/xyz.yaml": CATALOG})
        cfg = fake_config(self.base / "config.yaml")
        code = rex_ingest.main(["--index", "public", "--from", str(self.export), "--config", str(cfg),
                                "--index-root", str(self.root), "--data-root", str(self.data)])
        self.assertEqual(code, 0)
        self.assertIn("1 parsed", (self.root / "public-ingest-report.txt").read_text(encoding="utf-8"))

    def test_public_needs_an_export_and_private_refuses_one(self):
        cfg = fake_config(self.base / "config.yaml")
        with self.assertRaises(SystemExit):
            rex_ingest.main(["--index", "public", "--config", str(cfg)])
        with self.assertRaises(SystemExit):
            rex_ingest.main(["--index", "private", "--from", str(self.export), "--config", str(cfg)])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_ingest.py -q`
Expected: FAIL with `ImportError: cannot import name 'rex_ingest' from 'rag'`.

- [ ] **Step 3: Write the implementation**

`local/rag/sources.py`:

```python
"""Which files feed which index. Public: only files a rex export manifest lists. Private: the git-ignored
working-paper folders under data/. A file never feeds the other index."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath

from rag.chunk import SourceFile
from rag.parsers.common import sha256_file

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
PRIVATE_TOPS = frozenset({"answers", "facts", "prefill", "policy", "reviews", "uploads", "uploaded"})
YAML_KINDS = {"roles": "role", "scope": "scope", "fscr": "fscr", "questionnaires": "question",
              "configuration": "config_item"}
PRIVATE_DIRS = {"collected/answers": "answer", "collected/facts": "fact", "collected/prefill": "prefill",
                "collected/policy": "policy", "collected/reviews": "review",
                "collected/questionnaires": "questionnaire", "uploaded": "upload"}
PRIVATE_PARSERS = {".md": "markdown", ".txt": "markdown", ".xlsx": "xlsx", ".xlsm": "xlsx", ".yaml": "yaml",
                   ".yml": "yaml", ".json": "yaml", ".docx": "docx", ".pdf": "upload_pdf"}


class SourceError(RuntimeError):
    pass


def classify_public(rel: str) -> tuple[str, str] | None:
    """(parser, kind) for a path in a rex export, or None to leave it out."""
    p = PurePosixPath(rel)
    top, suffix = p.parts[0], p.suffix.lower()
    if top == "catalog":
        if len(p.parts) == 2 and suffix == ".yaml":
            return "catalog", "l3_process"
        return ("yaml", "reference") if suffix in (".yaml", ".yml") else None
    if top == "pdf":
        return ("guide_pdf", "guide_topic") if suffix == ".pdf" else None
    if top == "output":
        return ("generated_md", "generated_section") if suffix == ".md" else ("artifact", "artifact")
    if suffix == ".md":
        return "markdown", "reference"
    if suffix in (".yaml", ".yml", ".json"):
        return "yaml", YAML_KINDS.get(top if len(p.parts) > 1 else p.stem, "reference")
    return None


def _inside(path: Path, folder: Path) -> bool:
    path, folder = Path(path).resolve(), Path(folder).resolve()
    return path == folder or folder in path.parents


def public_sources(export_root: Path, data_root: Path = DATA) -> list[SourceFile]:
    root = Path(export_root)
    if _inside(root, data_root):
        raise SourceError(f"{root} is inside {data_root}; the public index reads a rex export folder only")
    man = root / "manifest.json"
    if not man.is_file():
        raise SourceError(f"{root} has no manifest.json; build it with local/generator/rex_export.py --out <folder>")
    out: list[SourceFile] = []
    for f in json.loads(man.read_text(encoding="utf-8")).get("files", []):
        rel = f["path"]
        if PurePosixPath(rel).parts[0] in PRIVATE_TOPS:
            raise SourceError(f"the export manifest lists a working paper ({rel}); refusing to index it")
        cls = classify_public(rel)
        if cls:
            out.append(SourceFile("public", root / rel, rel, f["sha256"], *cls))
    return out


def private_parser(suffix: str) -> str | None:
    return PRIVATE_PARSERS.get(suffix.lower())


def private_sources(data_root: Path = DATA) -> list[SourceFile]:
    data_root = Path(data_root)
    out: list[SourceFile] = []
    for sub, kind in PRIVATE_DIRS.items():
        base = data_root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if p.name == "manifest.json":
                raise SourceError(f"{p} looks like an export manifest; the private index reads working papers only")
            if sub == "collected/questionnaires" and p.parent == base and p.suffix.lower() == ".yaml":
                continue  # tracked question YAML is not a working paper
            parser = private_parser(p.suffix)
            if parser is None:
                continue
            out.append(SourceFile("private", p, p.relative_to(data_root.parent).as_posix(), sha256_file(p),
                                  parser, kind))
    return out
```

`local/rag/parsers/registry.py`:

```python
"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import catalog_yaml

PARSERS = {
    "catalog": catalog_yaml.parse,
}
```

`local/rag/ingest.py`:

```python
"""Incremental ingest: re-parse changed files, embed in batches, replace each file's chunks in one transaction."""
from __future__ import annotations

import collections
import time
from dataclasses import dataclass, field

from rag.chunk import SourceFile
from rag.context import ParseContext
from rag.embed import Embedder, EmbedderError
from rag.parsers.registry import PARSERS
from rag.store import Store, StoreError, embed_sha


@dataclass
class Report:
    index: str
    parsed: list[str] = field(default_factory=list)
    unchanged: int = 0
    removed: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    counts: collections.Counter = field(default_factory=collections.Counter)
    artifacts: int = 0
    reused: int = 0
    flagged: list[tuple[str, list[str]]] = field(default_factory=list)
    stopped: str = ""
    seconds: float = 0.0

    def summary(self) -> str:
        lines = [f"REX {self.index} index ingest: {len(self.parsed)} parsed, {self.unchanged} unchanged, "
                 f"{len(self.removed)} removed, {len(self.skipped)} skipped, {self.seconds:.1f}s"]
        lines += [f"  chunks {k}: {v}" for k, v in sorted(self.counts.items())]
        lines.append(f"  artifact links: {self.artifacts}; vectors reused: {self.reused}; "
                     f"flagged chunks: {len(self.flagged)}")
        if self.stopped:
            lines.append(f"STOPPED: {self.stopped}")
        return "\n".join(lines)

    def to_text(self) -> str:
        lines = [self.summary()]
        lines += [f"  skipped {p}: {why}" for p, why in self.skipped]
        lines += [f"  removed {p}" for p in self.removed]
        lines += [f"  flagged {cid}: {', '.join(fl)}" for cid, fl in self.flagged]
        return "\n".join(lines)


def ingest(store: Store, embedder: Embedder, sources: list[SourceFile], ctx: ParseContext, *,
           batch_size: int = 32, rebuild: bool = False) -> Report:
    start = time.monotonic()
    rep = Report(store.index)
    for src in sources:
        if src.index != store.index:
            raise StoreError(f"{src.rel} belongs to the {src.index} index, not {store.index}")
    store.set_embedder(embedder.backend, embedder.model_id, embedder.dim, rebuild=rebuild)
    reparse_all = store.meta().get("context_sha") != ctx.fingerprint
    known = store.file_shas()
    wanted = {s.rel for s in sources}
    for rel in sorted(set(known) - wanted):
        store.remove_file(rel)
        rep.removed.append(rel)
    for src in sources:
        if known.get(src.rel) == src.sha and not reparse_all:
            rep.unchanged += 1
            continue
        parser = PARSERS.get(src.parser)
        if parser is None:
            rep.skipped.append((src.rel, f"no parser registered for '{src.parser}'"))
            continue
        try:
            chunks, artifacts = parser(src, ctx)
        except Exception as exc:  # one broken file must not stop the run; the report lists it
            rep.skipped.append((src.rel, f"{type(exc).__name__}: {exc}"))
            continue
        shas = [embed_sha(c) for c in chunks]
        have = store.vectors_by_embed_sha(shas)
        missing = [i for i, s in enumerate(shas) if s not in have]
        try:
            fresh: list[list[float]] = []
            for i in range(0, len(missing), batch_size):
                batch = missing[i:i + batch_size]
                fresh.extend(embedder.embed_documents([chunks[j].embed_text() for j in batch]))
        except EmbedderError as exc:
            rep.stopped = f"embedder failed on {src.rel}: {exc}"
            break
        by_index = dict(zip(missing, fresh))
        vectors = [by_index[i] if i in by_index else have[s] for i, s in enumerate(shas)]
        store.replace_file(src.rel, src.sha, chunks, vectors, artifacts)
        rep.parsed.append(src.rel)
        rep.reused += len(chunks) - len(missing)
        rep.counts.update(c.kind for c in chunks)
        rep.artifacts += len(artifacts)
        rep.flagged += [(c.id, c.flags) for c in chunks if any(not f.startswith("split:") for f in c.flags)]
    if not rep.stopped:
        store.set_meta("context_sha", ctx.fingerprint)
    rep.seconds = time.monotonic() - start
    return rep
```

`local/rag/rex_ingest.py`:

```python
#!/usr/bin/env python3
"""rex_ingest -- build or update a REX vector index.

    python local/rag/rex_ingest.py --index public --from <rex export folder>
    python local/rag/rex_ingest.py --index private

The public index reads only the files a rex export manifest lists. The private index reads the git-ignored working
papers under data/ and is written to data/index/private/. Exit code: 0 done, 1 stopped by the embedder, 2 refused.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
if str(LOCAL) not in sys.path:
    sys.path.insert(0, str(LOCAL))

from rag.context import build_context  # noqa: E402
from rag.embed import EmbedderError, load_config, make_embedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.sources import DATA, SourceError, private_sources, public_sources  # noqa: E402
from rag.store import INDEX_ROOT, Store, StoreError, index_path  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build or update a REX vector index.")
    ap.add_argument("--index", choices=("public", "private"), required=True)
    ap.add_argument("--from", dest="export", type=Path, help="rex export folder (public index only)")
    ap.add_argument("--rebuild", action="store_true", help="drop the index and embed everything again")
    ap.add_argument("--config", type=Path, default=HERE / "config.yaml")
    ap.add_argument("--index-root", type=Path, default=INDEX_ROOT)
    ap.add_argument("--data-root", type=Path, default=DATA)
    a = ap.parse_args(argv)
    if a.index == "public" and a.export is None:
        ap.error("--from <rex export folder> is required for the public index")
    if a.index == "private" and a.export is not None:
        ap.error("the private index reads data/ only; --from is for the public index")
    try:
        cfg = load_config(a.config)
        embedder = make_embedder(cfg)
        if a.index == "public":
            srcs = public_sources(a.export, data_root=a.data_root)
            catalog_dir = a.export / "catalog"
        else:
            srcs = private_sources(a.data_root)
            catalog_dir = a.data_root / "collected" / "catalog"
        out_dir = index_path(a.index, a.index_root).parent
        ctx = build_context(a.index, catalog_dir, out_dir / f"cache-{a.index}")
        with Store(a.index, root=a.index_root, private_ok=a.index == "private") as store:
            rep = ingest(store, embedder, srcs, ctx, batch_size=int(cfg.get("batch_size", 32)), rebuild=a.rebuild)
    except (SourceError, StoreError, EmbedderError) as exc:
        print(f"rex_ingest: {exc}", file=sys.stderr)
        return 2
    report = out_dir / f"{a.index}-ingest-report.txt"
    report.write_text(rep.to_text() + "\n", encoding="utf-8")
    print(rep.summary())
    print(f"  full report: {report}")
    return 1 if rep.stopped else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_ingest.py -q`
Expected: PASS (12 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/sources.py local/rag/parsers/registry.py local/rag/ingest.py local/rag/rex_ingest.py local/tests/test_rag_ingest.py
git commit -m "Add sources, incremental ingest and rex_ingest CLI" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Hybrid search and the search CLI

**Files:**
- Create: `local/rag/search.py`, `local/rag/rex_search.py`
- Test: `local/tests/test_rag_search.py`

**Interfaces:**
- Consumes: `Store` and its reading methods (Task 3); `ITEM_REF` (Task 1); `Embedder` (Task 2).
- Produces:
  - `search.release_key(release) -> tuple[int,str] | None`, `search.latest_releases(pairs) -> dict[str,str]`
  - `search.Result(chunk: Chunk, score: float, artifacts: list[Artifact])` with `citation() -> str`, `to_dict() -> dict`
  - `search.search(query, store, embedder, *, k=10, kinds=None, module=None, item_prefix=None, release=None,
    pool=50) -> list[Result]`
  - `rex_search.main(argv=None) -> int`

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_search.py`:

```python
"""rag.search and rex_search: exact IDs first, filters, latest release, artifacts, CLI JSON."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_search, sources  # noqa: E402
from rag.chunk import Artifact, Chunk  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.search import latest_releases, release_key, search  # noqa: E402
from rag.store import Store  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


def topic(cid, release, guide="faxyz", text="accrual rules carry over balances"):
    return Chunk(cid, "public", "guide_topic", f"pdf/{cid}.pdf", "s", text, heading_path="Implementing Things",
                 guide=guide, release=release, printed_pages="5")


class Search(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "index"
        export = write_export(base / "export", {"catalog/xyz.yaml": CATALOG})
        (base / "data").mkdir()
        self.e = FakeEmbedder()
        self.store = Store("public", root=self.root)
        ingest(self.store, self.e, sources.public_sources(export, data_root=base / "data"),
               build_context("public", export / "catalog", base / "cache"))
        for cid, rel in (("old", "26C"), ("new", "26D"), ("plain", "unversioned")):
            c = topic(cid, rel)
            self.store.replace_file(c.source_path, "s", [c], self.e.embed_documents([c.embed_text()]), [])
        self.store.replace_file("output/x.bpmn", "s", [], [], [Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn")])

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_release_helpers(self):
        self.assertEqual(release_key("26d"), (26, "D"))
        self.assertIsNone(release_key("unversioned"))
        self.assertEqual(latest_releases([("g", "26C"), ("g", "26D"), ("g", "unversioned"), ("h", "x")]),
                         {"g": "26D"})

    def test_exact_process_and_step_ids_rank_first(self):
        r = search("XYZ-ABS-02 balances", self.store, self.e)
        self.assertIn("XYZ-ABS-02", r[0].chunk.item_ids)
        r = search("what happens at XYZ-ABS-01/S04", self.store, self.e)
        self.assertEqual(r[0].chunk.kind, "l4_flow")

    def test_kind_and_module_filters(self):
        r = search("accrual", self.store, self.e, kinds={"l4_flow"})
        self.assertTrue(r and all(x.chunk.kind == "l4_flow" for x in r))
        self.assertTrue(search("accrual", self.store, self.e, module="XYZ"))
        self.assertEqual(search("accrual", self.store, self.e, module="ABC"), [])
        r = search("balances", self.store, self.e, item_prefix="XYZ-ABS-02")
        self.assertTrue(r and all(any(i.startswith("XYZ-ABS-02") for i in x.chunk.item_ids) for x in r))

    def test_latest_release_by_default_and_explicit_release(self):
        ids = [x.chunk.id for x in search("accrual rules carry over balances", self.store, self.e,
                                          kinds={"guide_topic"})]
        self.assertEqual(sorted(ids), ["new", "plain"])
        ids = [x.chunk.id for x in search("accrual rules", self.store, self.e, kinds={"guide_topic"}, release="26C")]
        self.assertEqual(ids, ["old"])

    def test_results_carry_artifacts_and_citation(self):
        r = search("XYZ-ABS-01", self.store, self.e)[0]
        self.assertIn(Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn"), r.artifacts)
        self.assertIn("G00000-01", r.citation())
        d = r.to_dict()
        self.assertEqual(d["artifacts"][0]["path"], "output/x.bpmn")
        self.assertIn("XYZ-ABS-01", d["item_ids"])

    def test_cli_json(self):
        self.store.close()
        cfg = fake_config(Path(self.tmp.name) / "config.yaml")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rex_search.main(["XYZ-ABS-01", "--json", "-k", "2", "--config", str(cfg),
                                    "--index-root", str(self.root)])
        self.store = Store("public", root=self.root)
        self.assertEqual(code, 0)
        rows = json.loads(out.getvalue())
        self.assertEqual(len(rows), 2)
        self.assertIn("XYZ-ABS-01", rows[0]["item_ids"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_search.py -q`
Expected: FAIL with `ImportError: cannot import name 'rex_search' from 'rag'`.

- [ ] **Step 3: Write the implementation**

`local/rag/search.py`:

```python
"""Hybrid search over one index: vector and BM25 lists merged by reciprocal rank fusion, exact IDs first."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from rag.chunk import Artifact, Chunk
from rag.embed import Embedder
from rag.parsers.common import ITEM_REF
from rag.store import Store

RRF_K = 60
POOL = 50


def release_key(release: str) -> tuple[int, str] | None:
    """26D -> (26, 'D'). Anything else (unversioned, 12.4) has no order and returns None."""
    m = re.fullmatch(r"(\d{2})([A-Da-d])", release or "")
    return (int(m.group(1)), m.group(2).upper()) if m else None


def latest_releases(pairs: list[tuple[str, str]]) -> dict[str, str]:
    best: dict[str, str] = {}
    for guide, rel in pairs:
        key = release_key(rel)
        if key and (guide not in best or key > release_key(best[guide])):
            best[guide] = rel
    return best


@dataclass
class Result:
    chunk: Chunk
    score: float
    artifacts: list[Artifact] = field(default_factory=list)

    def citation(self) -> str:
        c = self.chunk
        bits = [b for b in (c.guide, c.part_no, c.release) if b]
        if c.printed_pages:
            bits.append(f"p.{c.printed_pages}")
        if c.url:
            bits.append(c.url)
        return ", ".join(bits)

    def to_dict(self) -> dict:
        c = self.chunk
        return {"id": c.id, "kind": c.kind, "heading_path": c.heading_path, "citation": self.citation(),
                "item_ids": c.item_ids, "source_path": c.source_path, "text": c.text, "flags": c.flags,
                "score": round(self.score, 4), "artifacts": [asdict(a) for a in self.artifacts]}


def _keep(c: Chunk, kinds, module, item_prefix, release, latest: dict[str, str]) -> bool:
    if kinds and c.kind not in kinds:
        return False
    if module and not any(i == module or i.startswith(module + "-") for i in c.item_ids):
        return False
    if item_prefix and not any(i.startswith(item_prefix) for i in c.item_ids):
        return False
    if c.kind == "guide_topic":
        if release:
            return c.release.upper() == release.upper()
        newest = latest.get(c.guide)
        if newest and release_key(c.release) and c.release != newest:
            return False
    return True


def search(query: str, store: Store, embedder: Embedder, *, k: int = 10, kinds=None, module: str | None = None,
           item_prefix: str | None = None, release: str | None = None, pool: int = POOL) -> list[Result]:
    exact = list(dict.fromkeys(rid for tok in ITEM_REF.findall(query) for rid in store.rids_for_item(tok)))
    fused: dict[int, float] = {}
    for hits in (store.vector_search(embedder.embed_query(query), pool), store.keyword_search(query, pool)):
        for rank, (rid, _) in enumerate(hits):
            fused[rid] = fused.get(rid, 0.0) + 1.0 / (RRF_K + rank + 1)
    exact_set = set(exact)
    order = exact + [rid for rid, _ in sorted(fused.items(), key=lambda kv: -kv[1]) if rid not in exact_set]
    prefix = item_prefix or (f"{module}-" if module else None)
    if prefix:
        seen = set(order)
        order += [rid for rid in store.rids_for_prefix(prefix) if rid not in seen]
    latest = latest_releases(store.guide_releases())
    results: list[Result] = []
    for rid in order:
        c = store.chunk(rid)
        if not _keep(c, kinds, module, item_prefix, release, latest):
            continue
        score = fused.get(rid, 0.0) + (1.0 if rid in exact_set else 0.0)
        results.append(Result(c, score, store.artifacts_for(c.item_ids)))
        if len(results) >= k:
            break
    return results
```

`local/rag/rex_search.py`:

```python
#!/usr/bin/env python3
"""rex_search -- query a REX vector index.

    python local/rag/rex_search.py "how are accrual rules set up" [--index public|private] [--kind l4_flow]
        [--module ABS] [--item ABS-PLN] [--release 26D] [-k 10] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
if str(LOCAL) not in sys.path:
    sys.path.insert(0, str(LOCAL))

from rag.embed import EmbedderError, load_config, make_embedder  # noqa: E402
from rag.search import search  # noqa: E402
from rag.store import INDEX_ROOT, Store, StoreError  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Query a REX vector index.")
    ap.add_argument("query")
    ap.add_argument("--index", choices=("public", "private"), default="public")
    ap.add_argument("--kind", action="append", help="chunk kind; repeat for several")
    ap.add_argument("--module", help="module ID, e.g. ABS")
    ap.add_argument("--item", help="item ID prefix, e.g. ABS-PLN-01")
    ap.add_argument("--release", help="guide release, e.g. 26C (default: latest per guide)")
    ap.add_argument("-k", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--config", type=Path, default=HERE / "config.yaml")
    ap.add_argument("--index-root", type=Path, default=INDEX_ROOT)
    a = ap.parse_args(argv)
    try:
        embedder = make_embedder(load_config(a.config))
        with Store(a.index, root=a.index_root, private_ok=a.index == "private", readonly=True) as store:
            store.check_embedder(embedder.model_id, embedder.dim)
            results = search(a.query, store, embedder, k=a.k, kinds=set(a.kind) if a.kind else None,
                             module=a.module, item_prefix=a.item, release=a.release)
    except (StoreError, EmbedderError) as exc:
        print(f"rex_search: {exc}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps([r.to_dict() for r in results], indent=1, ensure_ascii=False))
        return 0
    for n, r in enumerate(results, 1):
        c = r.chunk
        print(f"{n}. [{c.kind}] {c.heading_path}")
        if r.citation():
            print(f"   {r.citation()}")
        if c.item_ids:
            print(f"   items: {', '.join(c.item_ids[:8])}{' ...' if len(c.item_ids) > 8 else ''}")
        preview = " ".join(c.text.split())
        print(f"   {preview[:300]}{'...' if len(preview) > 300 else ''}")
        for art in r.artifacts[:5]:
            print(f"   file: {art.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_search.py -q`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/search.py local/rag/rex_search.py local/tests/test_rag_search.py
git commit -m "Add hybrid search and rex_search CLI" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Move the printed-to-PDF page map into a shared module

**Files:**
- Create: `local/rag/parsers/page_map.py`
- Modify: `local/generator/extract_guide_section.py` (constant at line 35, functions at lines 40-65 and 78-109)
- Test: `local/tests/test_rag_page_map.py`; the existing `local/tests/test_extract_guide_section.py` must still pass.

**Interfaces:**
- Produces: `page_map.WINDOW`, `read_pdf_texts(pdf) -> list[str]`, `printed_candidates(text) -> list[int]`,
  `build_page_map(texts) -> list[int | None]`, `pdf_index_for(printed, page) -> tuple[int | None, bool]`,
  `common_lines(texts) -> set[str]`, `clean_page(text, commons) -> str`,
  `load_pdf_cached(pdf, sha, cache_dir) -> dict` (keys `texts`, `printed`)

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_page_map.py`:

```python
"""rag.parsers.page_map: one implementation shared with extract_guide_section, cached by sha."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(LOCAL / "generator"))

import extract_guide_section as x  # noqa: E402
from rag.parsers import page_map as pm  # noqa: E402


class Shared(unittest.TestCase):
    def test_extract_guide_section_uses_the_shared_functions(self):
        for name in ("read_pdf_texts", "printed_candidates", "build_page_map", "pdf_index_for", "common_lines",
                     "clean_page"):
            self.assertIs(getattr(x, name), getattr(pm, name), name)

    def test_cache_is_keyed_by_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            texts = ["front"] + [f"body {n}\n{n}" for n in range(1, 8)]
            with mock.patch.object(pm, "read_pdf_texts", return_value=texts) as reader:
                first = pm.load_pdf_cached(Path("guide.pdf"), "abc", cache)
                second = pm.load_pdf_cached(Path("guide.pdf"), "abc", cache)
            self.assertEqual(reader.call_count, 1)
            self.assertEqual(first, second)
            self.assertEqual(first["printed"][1], 1)
            self.assertEqual(json.loads((cache / "abc.json").read_text(encoding="utf-8"))["texts"], texts)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_page_map.py -q`
Expected: FAIL with `ImportError: cannot import name 'page_map' from 'rag.parsers'`.

- [ ] **Step 3: Create the shared module**

`local/rag/parsers/page_map.py`. The function bodies are moved unchanged from `extract_guide_section.py`:

```python
"""Printed-to-PDF page map for Oracle guide PDFs, shared by extract_guide_section and the vector index.

The printed number of a PDF page is the lone integer in its first or last three lines. The offset between PDF index
and printed number is taken as the most common value in a window around the page, which tolerates front matter,
pages without a number and the odd mis-read.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

WINDOW = 15


def read_pdf_texts(pdf: Path) -> list[str]:
    from pypdf import PdfReader
    return [(p.extract_text() or "") for p in PdfReader(str(pdf)).pages]


def printed_candidates(text: str) -> list[int]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    edge = lines[:3] + lines[-3:]
    return [int(x) for x in edge if re.fullmatch(r"\d{1,4}", x)]


def build_page_map(texts: list[str]) -> list[int | None]:
    cands = [printed_candidates(t) for t in texts]
    offs = [[i + 1 - c for c in cs] for i, cs in enumerate(cands)]
    out: list[int | None] = []
    for i in range(len(texts)):
        window = collections.Counter()
        for j in range(max(0, i - WINDOW), min(len(texts), i + WINDOW + 1)):
            window.update(offs[j])
        if not window:
            out.append(None)
            continue
        best = window.most_common(1)[0][0]
        out.append(i + 1 - best if best in offs[i] else None)
    return out


def pdf_index_for(printed: list[int | None], page: int) -> tuple[int | None, bool]:
    """PDF page index (0-based) for a printed page. Second value: True when estimated."""
    for i, p in enumerate(printed):
        if p == page:
            return i, False
    known = [(i, p) for i, p in enumerate(printed) if p is not None]
    if not known:
        return None, True
    i, p = min(known, key=lambda kp: abs(kp[1] - page))
    est = i + (page - p)
    return (est if 0 <= est < len(printed) else None), True


def common_lines(texts: list[str]) -> set[str]:
    """Short lines that repeat on many pages are running headers and footers."""
    n = len(texts)
    if n < 6:
        return set()
    cnt = collections.Counter()
    for t in texts:
        cnt.update({ln.strip() for ln in t.splitlines() if ln.strip() and len(ln.strip()) < 100})
    return {ln for ln, c in cnt.items() if c > max(5, 0.3 * n)}


def clean_page(text: str, commons: set[str]) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip() and ln.strip() not in commons]
    # the page number is the first or last remaining line; lone numbers elsewhere belong to the body
    if lines and re.fullmatch(r"\d{1,4}", lines[-1].strip()):
        lines = lines[:-1]
    elif lines and re.fullmatch(r"\d{1,4}", lines[0].strip()):
        lines = lines[1:]
    return "\n".join(ln.rstrip() for ln in lines).strip()


def load_pdf_cached(pdf: Path, sha: str, cache_dir: Path) -> dict:
    """Page texts and printed map for a PDF, cached as <cache_dir>/<sha>.json so each file is read once."""
    cache = Path(cache_dir) / f"{sha}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    texts = read_pdf_texts(pdf)
    data = {"texts": texts, "printed": build_page_map(texts)}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data), encoding="utf-8")
    return data
```

- [ ] **Step 4: Point `extract_guide_section.py` at the shared module**

In `local/generator/extract_guide_section.py`:

1. Delete the line `WINDOW = 15` (line 35).
2. Delete the functions `read_pdf_texts`, `printed_candidates` and `build_page_map` (lines 40-65) and
   `pdf_index_for`, `common_lines` and `clean_page` (lines 78-109). **Keep `load_pdf`** (lines 67-75). It still calls
   `read_pdf_texts` and `build_page_map`, which now come from the import.
3. After `import yaml` (line 28), add:

```python

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.parsers.page_map import (WINDOW, build_page_map, clean_page, common_lines,  # noqa: E402,F401
                                  pdf_index_for, printed_candidates, read_pdf_texts)
```

4. Check that nothing else in the file still defines these names:
   Run: `python -c "import ast; t=ast.parse(open('local/generator/extract_guide_section.py',encoding='utf-8').read()); print(sorted(n.name for n in t.body if isinstance(n, ast.FunctionDef)))"`
   Expected: `['bounds', 'extract', 'load_pdf', 'main', 'next_section', 'ordered_l3', 'source_file_for']`.

- [ ] **Step 5: Run both test files**

Run: `python -m pytest local/tests/test_rag_page_map.py local/tests/test_extract_guide_section.py -q`
Expected: PASS (2 new tests, plus every existing `test_extract_guide_section` test).

- [ ] **Step 6: Commit**

```bash
git add local/rag/parsers/page_map.py local/generator/extract_guide_section.py local/tests/test_rag_page_map.py
git commit -m "Share the printed-to-PDF page map between extract_guide_section and the vector index" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Oracle guide PDF parser

**Files:**
- Create: `local/rag/parsers/guide_pdf.py`
- Modify: `local/rag/parsers/registry.py`
- Test: `local/tests/test_rag_guide_pdf.py`

**Interfaces:**
- Consumes: `Part`, `finalise`, `merge_small`, `ids_in_text`, `is_placeholder`, `file_code` (Task 1); `GuideMeta`,
  `ParseContext` (Task 4); `clean_page`, `common_lines`, `load_pdf_cached` (Task 7).
- Produces: `OutlineItem(level, title, pdf_page)`, `Topic(path, text, start, end, flags)`, re-exported `common_lines`
  and `clean_page`, `read_outline(reader) -> list[OutlineItem]`, `drop_front_matter(items) -> list[OutlineItem]`,
  `topic_texts(items, clean) -> list[Topic]`, `page_windows(clean, size=3) -> list[Topic]`, `rejoin(text) -> str`,
  `guide_meta(filename, ctx, texts) -> GuideMeta`,
  `build_chunks(src, ctx, items, texts, printed, meta, *, link_catalog=True, cite_printed=True) -> list[Chunk]`,
  `parse(src, ctx)`, `parse_upload(src, ctx)`; registry names `guide_pdf` and `upload_pdf`.

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_guide_pdf.py`:

```python
"""rag.parsers.guide_pdf: outline reading, topic cutting, rejoining, page citations and catalog links."""
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import SourceFile  # noqa: E402
from rag.context import GuideMeta, ParseContext  # noqa: E402
from rag.parsers import guide_pdf as g  # noqa: E402
from rag.parsers.page_map import build_page_map  # noqa: E402

FILE = "faxyz_26d_implementing-things.pdf"
HEAD = "Oracle Fusion Cloud\nImplementing Things"
BODIES = {
    1: "Absence Plans\nAbsence plans define how time\nis accrued.\nAccrual Rules\nAccrual rules set the rate.",
    2: "More accrual detail on page 2.",
    3: "More accrual detail on page 3.",
    4: "Carryover\nCarryover moves balances.",
}


def pages():
    front = ["Title and Copyright Information\nCopyright text", "Contents\nAbsence Plans ... 1"]
    return front + [f"{HEAD}\n{BODIES.get(n, f'Filler text {n}.')}\n{n}" for n in range(1, 11)]


OUTLINE = [g.OutlineItem(0, "Title and Copyright Information", 1), g.OutlineItem(1, "Copyright", 1),
           g.OutlineItem(0, "Absence Plans", 3), g.OutlineItem(1, "Accrual Rules", 3), g.OutlineItem(1, "Carryover", 6)]


def ctx(tmp):
    return ParseContext("public", Path(tmp), known_ids={"XYZ-ABS-01"}, l3_pages={FILE: [(2, "XYZ-ABS-01")]})


SRC = SourceFile("public", Path(FILE), f"pdf/{FILE}", "sha", "guide_pdf", "guide_topic")
META = GuideMeta("faxyz", "Implementing Things", "G00000-01", "26D", "https://docs.oracle.com/xyz.pdf")


class Outline(unittest.TestCase):
    def test_read_outline_levels_and_one_based_pages(self):
        w = PdfWriter()
        for _ in range(4):
            w.add_blank_page(width=200, height=200)
        ch = w.add_outline_item("Chapter 1", 1)
        w.add_outline_item("Topic A", 2, parent=ch)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "o.pdf"
            with path.open("wb") as f:
                w.write(f)
            items = g.read_outline(PdfReader(str(path)))
        self.assertEqual(items, [g.OutlineItem(0, "Chapter 1", 2), g.OutlineItem(1, "Topic A", 3)])

    def test_front_matter_and_its_children_are_dropped(self):
        self.assertEqual([i.title for i in g.drop_front_matter(OUTLINE)],
                         ["Absence Plans", "Accrual Rules", "Carryover"])


class Topics(unittest.TestCase):
    def setUp(self):
        texts = pages()
        commons = g.common_lines(texts)
        self.clean = [g.clean_page(t, commons) for t in texts]
        self.topics = g.topic_texts(g.drop_front_matter(OUTLINE), self.clean)

    def test_each_topic_holds_only_its_own_text(self):
        plans, rules, carry = self.topics
        self.assertEqual(plans.path, "Absence Plans")
        self.assertEqual(g.rejoin(plans.text), "Absence plans define how time is accrued.")
        self.assertEqual((plans.start, plans.end), (3, 3))
        self.assertEqual(rules.path, "Absence Plans > Accrual Rules")
        self.assertIn("Accrual rules set the rate.", rules.text)
        self.assertIn("page 3", rules.text)
        self.assertNotIn("Carryover", rules.text)
        self.assertEqual((rules.start, rules.end), (3, 5))
        self.assertTrue(g.rejoin(carry.text).startswith("Carryover moves balances."))
        self.assertEqual((carry.start, carry.end), (6, 12))

    def test_missing_title_falls_back_to_the_page_and_is_flagged(self):
        topics = g.topic_texts([g.OutlineItem(0, "Not On The Page", 3), g.OutlineItem(0, "Carryover", 6)], self.clean)
        self.assertEqual(topics[0].flags, ["start:page"])
        self.assertEqual((topics[0].start, topics[0].end), (3, 5))

    def test_rejoin_lines_keeps_lists_and_sentences(self):
        self.assertEqual(g.rejoin("Define the\nplan.\n\u2022 First\n\u2022 Second\nNext line"),
                         "Define the plan.\n\u2022 First\n\u2022 Second Next line")
        self.assertEqual(g.rejoin("accru-\nal rules."), "accrual rules.")

    def test_page_windows(self):
        w = g.page_windows(["a", "b", "c", "d"], size=3)
        self.assertEqual([(t.path, t.start, t.end, t.flags) for t in w],
                         [("Pages 1-3", 1, 3, ["structure:pages"]), ("Pages 4-4", 4, 4, ["structure:pages"])])


class Chunks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_chunks_cite_printed_pages_and_link_l3_by_page(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), OUTLINE, texts, build_page_map(texts), META)
        first = chunks[0]
        self.assertTrue(first.heading_path.startswith("Implementing Things > Absence Plans"))
        self.assertEqual((first.guide, first.part_no, first.release), ("faxyz", "G00000-01", "26D"))
        self.assertIn("XYZ-ABS-01", first.item_ids)
        self.assertTrue(first.printed_pages.startswith("1"))
        self.assertTrue(all("Oracle Fusion Cloud" not in c.text for c in chunks))

    def test_page_map_failure_is_flagged_not_guessed(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), OUTLINE, texts, [None] * len(texts), META)
        self.assertTrue(all(c.printed_pages == "" and "page_map:failed" in c.flags for c in chunks))
        self.assertTrue(all("XYZ-ABS-01" not in c.item_ids for c in chunks))

    def test_no_outline_uses_page_windows(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), [], texts, build_page_map(texts), META)
        self.assertTrue(chunks and all("structure:pages" in c.flags for c in chunks))

    def test_guide_meta_falls_back_to_the_file_name(self):
        meta = g.guide_meta("faabc_26c_using-widgets.pdf", ctx(self.tmp.name), ["Part G12345-02 text"])
        self.assertEqual(meta, GuideMeta("faabc", "Using widgets", "G12345-02", "26C", ""))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_guide_pdf.py -q`
Expected: FAIL with `ImportError: cannot import name 'guide_pdf' from 'rag.parsers'`.

- [ ] **Step 3: Write the implementation**

`local/rag/parsers/guide_pdf.py`:

```python
"""Oracle guide PDFs: split on the bookmarks, cite printed pages, link L3 processes by page. Also uploaded PDFs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import GuideMeta, ParseContext
from rag.parsers.common import Part, file_code, finalise, ids_in_text, is_placeholder, merge_small
from rag.parsers.page_map import clean_page, common_lines, load_pdf_cached

FRONT_MATTER = ("title and copyright", "copyright", "get help", "preface", "contents", "about this guide")
WINDOW_PAGES = 3
LIST_MARK = re.compile(r"^([\u2022\u2013*-]|\d+[.)])\s")
SENTENCE_END = (".", ":", ";", "?", "!")

__all__ = ["OutlineItem", "Topic", "read_outline", "drop_front_matter", "topic_texts", "page_windows", "rejoin",
           "guide_meta", "build_chunks", "parse", "parse_upload", "clean_page", "common_lines"]


@dataclass
class OutlineItem:
    level: int
    title: str
    pdf_page: int  # 1-based


@dataclass
class Topic:
    path: str
    text: str
    start: int  # first PDF page, 1-based
    end: int    # last PDF page, 1-based
    flags: list[str] = field(default_factory=list)


def read_outline(reader) -> list[OutlineItem]:
    out: list[OutlineItem] = []

    def walk(items, depth):
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1)
                continue
            page = reader.get_destination_page_number(it)
            if page is None or page < 0:
                continue
            out.append(OutlineItem(depth, (it.title or "").strip(), page + 1))

    walk(reader.outline, 0)
    return out


def drop_front_matter(items: list[OutlineItem]) -> list[OutlineItem]:
    out: list[OutlineItem] = []
    skip: int | None = None
    for it in items:
        if skip is not None and it.level > skip:
            continue
        skip = None
        if it.title.lower().startswith(FRONT_MATTER):
            skip = it.level
            continue
        out.append(it)
    return out


def _find(title: str, text: str):
    """The title on a line of its own (it may wrap); case-sensitive, as the bookmarks match the printed headings."""
    words = re.findall(r"\w+", title)
    if not words:
        return None
    return re.search(r"(?m)^[^\w\n]*" + r"\W+".join(map(re.escape, words)) + r"[^\w\n]*$", text)


def topic_texts(items: list[OutlineItem], clean: list[str]) -> list[Topic]:
    """Each bookmark's own text: from its title to the next bookmark at any level."""
    n = len(clean)
    topics: list[Topic] = []
    stack: list[OutlineItem] = []
    for i, it in enumerate(items):
        if not 1 <= it.pdf_page <= n:
            continue
        stack = [s for s in stack if s.level < it.level] + [it]
        nxt = items[i + 1] if i + 1 < len(items) else None
        start = it.pdf_page
        end = n if nxt is None else min(n, max(nxt.pdf_page, start))
        flags: list[str] = []
        first = clean[start - 1]
        m = _find(it.title, first)
        if m:
            first = first[m.end():]
        else:
            flags.append("start:page")
        texts = [first] + clean[start:end]
        used_end = end
        if nxt is not None:
            m2 = _find(nxt.title, texts[-1])
            if m2:
                texts[-1] = texts[-1][:m2.start()]
                if end > start and not texts[-1].strip():
                    texts.pop()
                    used_end = end - 1
            elif end > start:
                texts.pop()
                used_end = end - 1
            else:
                flags.append("end:page")
        topics.append(Topic(" > ".join(s.title for s in stack), "\n".join(texts), start, used_end, flags))
    return topics


def page_windows(clean: list[str], size: int = WINDOW_PAGES) -> list[Topic]:
    out: list[Topic] = []
    for s in range(1, len(clean) + 1, size):
        e = min(len(clean), s + size - 1)
        out.append(Topic(f"Pages {s}-{e}", "\n".join(clean[s - 1:e]), s, e, ["structure:pages"]))
    return out


def rejoin(text: str) -> str:
    """Rejoin hyphenated words and wrapped lines; keep list items and sentence ends on their own lines."""
    text = re.sub(r"([a-z])-\n([a-z])", r"\1\2", text)
    out: list[str] = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            if out and out[-1]:
                out.append("")
            continue
        if out and out[-1] and not LIST_MARK.match(s) and not out[-1].endswith(SENTENCE_END):
            out[-1] += " " + s
        else:
            out.append(s)
    return "\n".join(out).strip()


def guide_meta(filename: str, ctx: ParseContext, texts: list[str]) -> GuideMeta:
    """Metadata from the catalogs; otherwise from the file name and the part number on the first pages."""
    if filename in ctx.guides:
        return ctx.guides[filename]
    stem = filename.rsplit(".", 1)[0]
    rel = re.search(r"_(\d{2}[a-dA-D])_", filename)
    part = re.search(r"\b(G\d{5}-\d{2})\b", "\n".join(texts[:4]))
    title = stem.split("_")[-1].replace("-", " ").capitalize()
    return GuideMeta(file_code(filename), title, part.group(1) if part else "", rel.group(1).upper() if rel else "", "")


def build_chunks(src: SourceFile, ctx: ParseContext, items: list[OutlineItem], texts: list[str],
                 printed: list[int | None], meta: GuideMeta, *, link_catalog: bool = True,
                 cite_printed: bool = True) -> list[Chunk]:
    commons = common_lines(texts)
    clean = [clean_page(t, commons) for t in texts]
    items = drop_front_matter(items)
    topics = topic_texts(items, clean) if items else page_windows(clean)
    parts: list[Part] = []
    for t in topics:
        body = rejoin(t.text)
        if is_placeholder(body):
            continue
        flags = list(t.flags)
        ids = ids_in_text(body, ctx.known_ids)
        span = None
        if cite_printed:
            lo, hi = printed[t.start - 1], printed[t.end - 1]
            if lo is None or hi is None:
                flags.append("page_map:failed")
            else:
                span = (lo, hi)
                if link_catalog:
                    ids = list(dict.fromkeys(ctx.l3_for_pages(src.path.name, lo, hi) + ids))
        heading = f"{meta.title} > {t.path}" if meta.title else t.path
        parts.append(Part(heading, body, ids, flags, span, (t.start, t.end)))
    return finalise(merge_small(parts), src, guide=meta.code, part_no=meta.part_no, release=meta.release,
                    url=meta.url)


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    from pypdf import PdfReader
    data = load_pdf_cached(src.path, src.sha, ctx.cache_dir)
    items = read_outline(PdfReader(str(src.path)))
    meta = guide_meta(src.path.name, ctx, data["texts"])
    return build_chunks(src, ctx, items, data["texts"], data["printed"], meta), []


def parse_upload(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    """Uploaded PDFs: page windows, no outline, no catalog links by page, no printed-page citation."""
    data = load_pdf_cached(src.path, src.sha, ctx.cache_dir)
    meta = GuideMeta("", src.path.stem, "", "", "")
    return build_chunks(src, ctx, [], data["texts"], data["printed"], meta, link_catalog=False,
                        cite_printed=False), []
```

`local/rag/parsers/registry.py` (full file):

```python
"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import catalog_yaml, guide_pdf

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_guide_pdf.py local/tests/test_rag_ingest.py -q`
Expected: PASS (10 guide_pdf tests and the 12 ingest tests).

- [ ] **Step 5: Commit**

```bash
git add local/rag/parsers/guide_pdf.py local/rag/parsers/registry.py local/tests/test_rag_guide_pdf.py
git commit -m "Add outline-based Oracle guide PDF parser" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Other YAML and JSON

**Files:**
- Create: `local/rag/parsers/other_yaml.py`
- Modify: `local/rag/parsers/registry.py`
- Test: `local/tests/test_rag_other_yaml.py`

**Interfaces:**
- Consumes: `Part`, `finalise`, `merge_small`, `ids_in_text` (Task 1); `ParseContext` (Task 4).
- Produces: `record_id(d) -> str | None`, `records(node, path) -> Iterator[tuple[list[str], str | None, object]]`,
  `parts_for(data, stem, known) -> list[Part]`, `parse(src, ctx)`; registry name `yaml`.

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_other_yaml.py`:

```python
"""rag.parsers.other_yaml: one chunk per record, keyed maps, lists, ID links, merging, JSON."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import SourceFile  # noqa: E402
from rag.context import ParseContext  # noqa: E402
from rag.parsers import other_yaml as oy  # noqa: E402

ROLES = "pillars:\n  HCM:\n    - HR_APP_ADMIN\n    - HR_SPEC\nmodules:\n  WFS: [SCHEDULER]\n"
SCOPE = ("processes:\n  XYZ-ABS-01:\n    admin_only: false\n    in_scope: true\n"
         "  XYZ-ABS-02:\n    admin_only: false\n    in_scope: false\n")
NAV = ("navigation:\n  - navigation_id: NAV-1\n    target_page_name: Create Batch\n"
       "  - navigation_id: NAV-2\n    target_page_name: Review XYZ-ABS-01\n")
KNOWN = {"XYZ-ABS-01", "XYZ-ABS-02"}


class Records(unittest.TestCase):
    def test_record_id_prefers_id_then_any_underscore_id(self):
        self.assertEqual(oy.record_id({"id": "A-1", "x_id": "B"}), "A-1")
        self.assertEqual(oy.record_id({"navigation_id": "NAV-1"}), "NAV-1")
        self.assertIsNone(oy.record_id({"name": "x"}))

    def test_keyed_map_records_link_their_ids(self):
        parts = oy.parts_for(yaml.safe_load(SCOPE), "process_flags", KNOWN)
        self.assertEqual([p.heading for p in parts], ["process_flags > processes > XYZ-ABS-01",
                                                      "process_flags > processes > XYZ-ABS-02"])
        self.assertEqual(parts[0].item_ids, ["XYZ-ABS-01"])
        self.assertIn("in_scope: true", parts[0].text)

    def test_lists_of_strings_are_one_record(self):
        parts = oy.parts_for(yaml.safe_load(ROLES), "lane_pools", KNOWN)
        self.assertEqual([p.heading for p in parts], ["lane_pools > pillars > HCM", "lane_pools > modules > WFS"])
        self.assertIn("- HR_SPEC", parts[0].text)


class Parse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ctx = ParseContext("public", Path(self.tmp.name), known_ids=KNOWN)

    def tearDown(self):
        self.tmp.cleanup()

    def src(self, name, text, kind):
        p = Path(self.tmp.name) / name
        p.write_text(text, encoding="utf-8")
        return SourceFile("public", p, f"x/{name}", "s", "yaml", kind)

    def test_small_records_merge_under_their_parent(self):
        chunks, arts = oy.parse(self.src("process_flags.yaml", SCOPE, "scope"), self.ctx)
        self.assertEqual(arts, [])
        self.assertEqual(len(chunks), 1)
        self.assertEqual((chunks[0].kind, chunks[0].heading_path), ("scope", "process_flags > processes"))
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01", "XYZ-ABS-02"])

    def test_ids_named_in_values_are_linked(self):
        chunks, _ = oy.parse(self.src("navigation.yaml", NAV, "reference"), self.ctx)
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01"])

    def test_json_and_empty_files(self):
        chunks, _ = oy.parse(self.src("ref.json", '{"links": [{"id": "L-1", "title": "XYZ-ABS-02"}]}', "reference"),
                             self.ctx)
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-02"])
        self.assertEqual(oy.parse(self.src("empty.yaml", "# nothing\n", "reference"), self.ctx), ([], []))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_other_yaml.py -q`
Expected: FAIL with `ImportError: cannot import name 'other_yaml' from 'rag.parsers'`.

- [ ] **Step 3: Write the implementation**

`local/rag/parsers/other_yaml.py`:

```python
"""YAML and JSON other than catalogs: one chunk per record (a list item or a keyed map entry), small siblings merged."""
from __future__ import annotations

from typing import Iterator

import yaml

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers.common import Part, finalise, ids_in_text, merge_small


def record_id(d: dict) -> str | None:
    if d.get("id") not in (None, ""):
        return str(d["id"])
    for k, v in d.items():
        if str(k).endswith("_id") and isinstance(v, (str, int)) and v != "":
            return str(v)
    return None


def records(node, path: list[str]) -> Iterator[tuple[list[str], str | None, object]]:
    """(heading path, record ID or None, value) for each record in a YAML document."""
    if isinstance(node, list):
        if node and all(isinstance(x, dict) for x in node):
            for i, d in enumerate(node, 1):
                rid = record_id(d)
                yield path + [rid or f"#{i}"], rid, d
            return
        yield path, None, node
        return
    if isinstance(node, dict):
        if path and node and all(isinstance(v, dict) for v in node.values()):
            for k, v in node.items():
                yield path + [str(k)], str(k), v
            return
        for k, v in node.items():
            yield from records(v, path + [str(k)])
        return
    yield path, None, node


def _dump(value) -> str:
    if isinstance(value, (dict, list)):
        return yaml.safe_dump(value, sort_keys=False, allow_unicode=True, width=1000).strip()
    return "" if value is None else str(value)


def parts_for(data, stem: str, known: set[str]) -> list[Part]:
    out: list[Part] = []
    for path, rid, value in records(data, []):
        body = _dump(value)
        if not body.strip():
            continue
        text = f"{path[-1]}\n{body}" if path else body
        ids = list(dict.fromkeys(([rid] if rid in known else []) + ids_in_text(text, known)))
        out.append(Part(" > ".join([stem] + path), text, ids))
    return out


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    data = yaml.safe_load(src.path.read_text(encoding="utf-8"))
    if data is None:
        return [], []
    return finalise(merge_small(parts_for(data, src.path.stem, ctx.known_ids)), src), []
```

`local/rag/parsers/registry.py` (full file):

```python
"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import catalog_yaml, guide_pdf, other_yaml

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
    "yaml": other_yaml.parse,
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_other_yaml.py -q`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/parsers/other_yaml.py local/rag/parsers/registry.py local/tests/test_rag_other_yaml.py
git commit -m "Add record-level YAML and JSON parser" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Markdown, generated outputs and artifact links

**Files:**
- Create: `local/rag/parsers/artifacts.py`, `local/rag/parsers/markdown.py`
- Modify: `local/rag/parsers/registry.py`
- Test: `local/tests/test_rag_markdown.py`

**Interfaces:**
- Consumes: `Artifact` (Task 1); `common.*` (Task 1); `ParseContext.words_for`, `known_ids` (Task 4).
- Produces:
  - `artifacts.item_ids_for_path(rel, known) -> list[str]` (path segments that are known IDs, such as a module
    folder `ATN-EAM` or `ABS`, plus ID-shaped tokens),
    `artifacts.artifacts_for_file(src, known, headings="") -> list[Artifact]`, `artifacts.parse(src, ctx)`
  - `markdown.sections(text, title) -> list[Part]`, `markdown.parse_text(text, src, ctx) -> list[Chunk]`,
    `markdown.is_repeat(part, ctx) -> bool`, `markdown.parse(src, ctx)`, `markdown.parse_generated(src, ctx)`
  - registry names `markdown`, `generated_md` and `artifact`.

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_markdown.py`:

````python
"""rag.parsers.markdown and artifacts: heading sections, generated-text de-duplication, artifact links."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.chunk import Artifact, SourceFile  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.parsers import artifacts, markdown  # noqa: E402
from rag_fixtures import CATALOG  # noqa: E402

SOP = """# XYZ standard operating procedures

## HR Application Administrator

<a id="role-hr_app_admin"></a>

### XYZ-ABS-01 Define accrual rules

1. S01 Accruals are needed
2. S02 Define the accrual rule
3. S03 Carry over?

### XYZ-ABS-02 Review balances

Steps are to be completed.
"""

REVIEW = """# XYZ review

### XYZ-ABS-01 Define accrual rules

Finding: the union agreement caps carryover at five days.

```text
# not a heading
```
"""


class Sections(unittest.TestCase):
    def test_heading_paths_anchors_fences_and_placeholders(self):
        parts = markdown.sections(SOP, "x_sop")
        self.assertEqual([p.heading for p in parts],
                         ["x_sop > XYZ standard operating procedures > HR Application Administrator > "
                          "XYZ-ABS-01 Define accrual rules"])
        self.assertTrue(parts[0].text.startswith("1. S01"))
        review = markdown.sections(REVIEW, "x_review")
        self.assertIn("# not a heading", review[0].text)
        self.assertEqual(len(review), 1)


class Generated(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base / "catalog").mkdir()
        (base / "catalog" / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        self.ctx = build_context("public", base / "catalog", base / "cache")
        self.base = base

    def tearDown(self):
        self.tmp.cleanup()

    def src(self, rel, text, parser="generated_md", kind="generated_section"):
        p = self.base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return SourceFile("public", p, rel, "s", parser, kind)

    def test_sop_that_repeats_the_catalog_is_linked_not_embedded(self):
        chunks, arts = markdown.parse_generated(self.src("output/by_application/X/XYZ/XYZ_sop.md", SOP), self.ctx)
        self.assertEqual(chunks, [])
        self.assertEqual({a.item_id for a in arts}, {"XYZ", "XYZ-ABS-01", "XYZ-ABS-02"})
        self.assertTrue(all(a.kind == "md" for a in arts))

    def test_review_with_new_text_is_embedded(self):
        chunks, arts = markdown.parse_generated(self.src("output/by_application/X/XYZ/XYZ_review.md", REVIEW),
                                                self.ctx)
        self.assertEqual(len(chunks), 1)
        self.assertEqual((chunks[0].kind, chunks[0].item_ids), ("generated_section", ["XYZ-ABS-01"]))
        self.assertIn("union agreement", chunks[0].text)
        self.assertIn(Artifact("XYZ-ABS-01", "output/by_application/X/XYZ/XYZ_review.md", "md"), arts)

    def test_plain_markdown_is_embedded_with_ids(self):
        chunks, arts = markdown.parse(self.src("docs/notes.md", REVIEW, "markdown", "reference"), self.ctx)
        self.assertEqual((len(chunks), arts), (1, []))
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01"])

    def test_artifact_ids_come_from_the_path(self):
        self.assertEqual(artifacts.item_ids_for_path("output/bpmn/XYZ-ABS-01.bpmn", self.ctx.known_ids),
                         ["XYZ-ABS-01"])
        chunks, arts = artifacts.parse(self.src("output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "x",
                                                "artifact", "artifact"), self.ctx)
        self.assertEqual((chunks, arts),
                         ([], [Artifact("XYZ", "output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "xlsx")]))


if __name__ == "__main__":
    unittest.main()
````

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_markdown.py -q`
Expected: FAIL with `ImportError: cannot import name 'artifacts' from 'rag.parsers'`.

- [ ] **Step 3: Write the implementation**

`local/rag/parsers/artifacts.py`:

```python
"""Generated files (BPMN, VSDX, ArchiMate, workbooks, PDFs, images, markdown) linked to the item IDs they render."""
from __future__ import annotations

import re

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers.common import ids_in_text


def item_ids_for_path(rel: str, known: set[str]) -> list[str]:
    """Known IDs in a path: whole segments (module folders such as ABS or ATN-EAM) and ID-shaped tokens."""
    tokens = [t for t in re.split(r"[/_.\\\s]+", rel) if t]
    return list(dict.fromkeys([t for t in tokens if t in known] + ids_in_text(" ".join(tokens), known)))


def artifacts_for_file(src: SourceFile, known: set[str], headings: str = "") -> list[Artifact]:
    kind = src.path.suffix.lower().lstrip(".") or "file"
    ids = list(dict.fromkeys(item_ids_for_path(src.rel, known) + ids_in_text(headings, known)))
    return [Artifact(i, src.rel, kind) for i in ids]


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return [], artifacts_for_file(src, ctx.known_ids)
```

`local/rag/parsers/markdown.py`:

```python
"""Markdown split on headings. Generated markdown embeds only sections whose text the catalog does not hold."""
from __future__ import annotations

import re

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers.artifacts import artifacts_for_file
from rag.parsers.common import Part, finalise, ids_in_text, is_placeholder, merge_small, normalise

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
ANCHOR = re.compile(r"<a\s+id=\"[^\"]*\"\s*>\s*</a>", re.I)
STEP_WORD = re.compile(r"[a-z]\d+")
REPEAT_THRESHOLD = 0.9


def sections(text: str, title: str) -> list[Part]:
    """One part per heading section (text under the heading, not its subsections). Code fences are kept whole."""
    parts: list[Part] = []
    stack: list[tuple[int, str]] = []
    lines: list[str] = []
    heading = title
    fence = False

    def flush() -> None:
        body = ANCHOR.sub("", "\n".join(lines)).strip()
        if not is_placeholder(body):
            parts.append(Part(heading, body))

    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
            lines.append(line)
            continue
        m = None if fence else HEADING.match(line)
        if m:
            flush()
            lines = []
            level = len(m.group(1))
            stack = [(lv, t) for lv, t in stack if lv < level] + [(level, m.group(2))]
            heading = " > ".join([title] + [t for _, t in stack])
        else:
            lines.append(line)
    flush()
    return parts


def _with_ids(parts: list[Part], known: set[str]) -> list[Part]:
    for p in parts:
        p.item_ids = ids_in_text(f"{p.heading}\n{p.text}", known)
    return parts


def parse_text(text: str, src: SourceFile, ctx: ParseContext) -> list[Chunk]:
    return finalise(merge_small(_with_ids(sections(text, src.path.stem), ctx.known_ids)), src)


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return parse_text(src.path.read_text(encoding="utf-8", errors="replace"), src, ctx), []


def is_repeat(part: Part, ctx: ParseContext) -> bool:
    """True when the section's words (ignoring numbers and step IDs) are almost all in its items' catalog text."""
    if not part.item_ids:
        return False
    ref = ctx.words_for(part.item_ids)
    if not ref:
        return False
    words = [w for w in normalise(part.text).split() if not w.isdigit() and not STEP_WORD.fullmatch(w)]
    if not words:
        return True
    return sum(w in ref for w in words) / len(words) >= REPEAT_THRESHOLD


def parse_generated(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    text = src.path.read_text(encoding="utf-8", errors="replace")
    headings = "\n".join(m.group(2) for m in map(HEADING.match, text.splitlines()) if m)
    arts = artifacts_for_file(src, ctx.known_ids, headings)
    keep = [p for p in _with_ids(sections(text, src.path.stem), ctx.known_ids) if not is_repeat(p, ctx)]
    return finalise(merge_small(keep), src), arts
```

`local/rag/parsers/registry.py` (full file):

```python
"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import artifacts, catalog_yaml, guide_pdf, markdown, other_yaml

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
    "yaml": other_yaml.parse,
    "markdown": markdown.parse,
    "generated_md": markdown.parse_generated,
    "artifact": artifacts.parse,
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_markdown.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/parsers/artifacts.py local/rag/parsers/markdown.py local/rag/parsers/registry.py local/tests/test_rag_markdown.py
git commit -m "Add markdown parser, generated-output de-duplication and artifact links" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 11: Private sources (workbooks, DOCX) and index separation

**Files:**
- Create: `local/rag/parsers/private.py`
- Modify: `local/rag/parsers/registry.py`
- Test: `local/tests/test_rag_private.py`

**Interfaces:**
- Consumes: `markdown.parse_text` (Task 10); `Part`, `finalise`, `ids_in_text` (Task 1); `private_sources` (Task 5);
  `rex_ingest.main` (Task 5); `Store` (Task 3).
- Produces: `private.parse_xlsx(src, ctx)`, `private.docx_to_markdown(path) -> str`, `private.parse_docx(src, ctx)`;
  registry names `xlsx` and `docx`.

- [ ] **Step 1: Write the failing test**

`local/tests/test_rag_private.py`:

```python
"""Private index: answer workbooks, DOCX uploads, source selection and strict separation from the public index."""
import sys
import tempfile
import unittest
from pathlib import Path

import docx
from openpyxl import Workbook

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_ingest, sources  # noqa: E402
from rag.chunk import SourceFile  # noqa: E402
from rag.context import ParseContext  # noqa: E402
from rag.parsers import private  # noqa: E402
from rag.store import Store, StoreError  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


def make_xlsx(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    ws.append(["question_id", "answer"])
    ws.append(["XYZ-ABS-01", "We accrue monthly."])
    ws.append([None, None])
    ws.append(["XYZ-ABS-02", "Balances are reviewed yearly."])
    wb.save(path)


def make_docx(path):
    d = docx.Document()
    d.add_heading("Leave policy", level=1)
    d.add_paragraph("Staff accrue leave under XYZ-ABS-01.")
    d.add_heading("Carryover", level=2)
    d.add_paragraph("Five days carry over.")
    d.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.data = self.base / "data"
        col = self.data / "collected"
        for sub in ("catalog", "answers", "facts", "questionnaires", "reviews"):
            (col / sub).mkdir(parents=True)
        (self.data / "uploaded").mkdir()
        (col / "catalog" / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        (col / "answers" / "a.md").write_text("## XYZ-ABS-01 answer\n\nWe accrue monthly.\n", encoding="utf-8")
        make_xlsx(col / "answers" / "w.xlsx")
        (col / "facts" / "f.yaml").write_text("facts:\n  - id: F-1\n    text: Union rules apply to XYZ-ABS-01\n",
                                              encoding="utf-8")
        (col / "questionnaires" / "q.yaml").write_text("questions: []\n", encoding="utf-8")
        (col / "questionnaires" / "q_business.md").write_text("# Q\n\nRendered edition text.\n", encoding="utf-8")
        make_docx(self.data / "uploaded" / "note.docx")
        (self.data / "uploaded" / ".gitkeep").write_text("", encoding="utf-8")
        self.root = self.base / "index"
        self.ctx = ParseContext("private", self.base / "cache", known_ids={"XYZ-ABS-01", "XYZ-ABS-02"})

    def tearDown(self):
        self.tmp.cleanup()


class Parsers(Base):
    def test_xlsx_one_chunk_per_row_with_question_ids(self):
        p = self.data / "collected" / "answers" / "w.xlsx"
        chunks, _ = private.parse_xlsx(SourceFile("private", p, "data/collected/answers/w.xlsx", "s", "xlsx",
                                                  "answer"), self.ctx)
        self.assertEqual([c.item_ids for c in chunks], [["XYZ-ABS-01"], ["XYZ-ABS-02"]])
        self.assertEqual(chunks[0].text, "question_id: XYZ-ABS-01\nanswer: We accrue monthly.")
        self.assertEqual(chunks[0].heading_path, "w > Answers > row 2")

    def test_docx_headings_become_sections(self):
        self.assertEqual(private.docx_to_markdown(self.data / "uploaded" / "note.docx").splitlines()[:2],
                         ["# Leave policy", "Staff accrue leave under XYZ-ABS-01."])
        p = self.data / "uploaded" / "note.docx"
        chunks, _ = private.parse_docx(SourceFile("private", p, "data/uploaded/note.docx", "s", "docx", "upload"),
                                       self.ctx)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].kind, "upload")
        self.assertIn("XYZ-ABS-01", chunks[0].item_ids)
        self.assertIn("Five days carry over.", chunks[0].text)


class Selection(Base):
    def test_private_sources_skip_tracked_question_yaml_and_unknown_files(self):
        got = {(s.rel, s.parser, s.kind) for s in sources.private_sources(self.data)}
        self.assertEqual(got, {
            ("data/collected/answers/a.md", "markdown", "answer"),
            ("data/collected/answers/w.xlsx", "xlsx", "answer"),
            ("data/collected/facts/f.yaml", "yaml", "fact"),
            ("data/collected/questionnaires/q_business.md", "markdown", "questionnaire"),
            ("data/uploaded/note.docx", "docx", "upload"),
        })
        self.assertTrue(all(s.index == "private" for s in sources.private_sources(self.data)))

    def test_export_manifest_in_data_is_refused(self):
        (self.data / "collected" / "answers" / "manifest.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(sources.SourceError):
            sources.private_sources(self.data)


class Separation(Base):
    def test_both_indexes_end_to_end_stay_apart(self):
        cfg = fake_config(self.base / "config.yaml")
        export = write_export(self.base / "export", {"catalog/xyz.yaml": CATALOG})
        common = ["--config", str(cfg), "--index-root", str(self.root), "--data-root", str(self.data)]
        self.assertEqual(rex_ingest.main(["--index", "private"] + common), 0)
        self.assertEqual(rex_ingest.main(["--index", "public", "--from", str(export)] + common), 0)
        with Store("public", root=self.root, readonly=True) as pub:
            self.assertTrue(pub.source_paths())
            self.assertFalse([p for p in pub.source_paths() if p.startswith("data/")])
        with self.assertRaises(StoreError):
            Store("private", root=self.root)
        with Store("private", root=self.root, private_ok=True, readonly=True) as priv:
            paths = priv.source_paths()
            self.assertIn("data/collected/answers/w.xlsx", paths)
            self.assertTrue(all(p.startswith("data/") for p in paths))
        self.assertTrue((self.root / "private" / "private.db").exists())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_private.py -q`
Expected: FAIL with `ImportError: cannot import name 'private' from 'rag.parsers'`.

- [ ] **Step 3: Write the implementation**

`local/rag/parsers/private.py`:

```python
"""Private working papers that need their own reader: answer workbooks (one chunk per row) and DOCX uploads."""
from __future__ import annotations

import re
from pathlib import Path

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers import markdown
from rag.parsers.common import Part, finalise, ids_in_text


def parse_xlsx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    from openpyxl import load_workbook
    wb = load_workbook(src.path, read_only=True, data_only=True)
    parts: list[Part] = []
    try:
        for ws in wb.worksheets:
            header: list[str] | None = None
            for n, row in enumerate(ws.iter_rows(values_only=True), 1):
                vals = ["" if v is None else str(v).strip() for v in row]
                if not any(vals):
                    continue
                if header is None:
                    header = [h or f"col{i + 1}" for i, h in enumerate(vals)]
                    continue
                text = "\n".join(f"{h}: {v}" for h, v in zip(header, vals) if v)
                parts.append(Part(f"{src.path.stem} > {ws.title} > row {n}", text, ids_in_text(text, ctx.known_ids)))
    finally:
        wb.close()
    return finalise(parts, src), []


def docx_to_markdown(path: Path) -> str:
    import docx
    d = docx.Document(str(path))
    lines: list[str] = []
    for p in d.paragraphs:
        text = p.text.strip()
        if not text:
            lines.append("")
            continue
        m = re.match(r"Heading (\d)", p.style.name if p.style is not None else "")
        lines.append(f"{'#' * int(m.group(1))} {text}" if m else text)
    for table in d.tables:
        lines.append("")
        lines += [" | ".join(c.text.strip() for c in row.cells) for row in table.rows]
    return "\n".join(lines)


def parse_docx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return markdown.parse_text(docx_to_markdown(src.path), src, ctx), []
```

`local/rag/parsers/registry.py` (full file):

```python
"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import artifacts, catalog_yaml, guide_pdf, markdown, other_yaml, private

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
    "yaml": other_yaml.parse,
    "markdown": markdown.parse,
    "generated_md": markdown.parse_generated,
    "artifact": artifacts.parse,
    "xlsx": private.parse_xlsx,
    "docx": private.parse_docx,
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_private.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add local/rag/parsers/private.py local/rag/parsers/registry.py local/tests/test_rag_private.py
git commit -m "Add private workbook and DOCX parsers with index separation tests" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 12: MCP server and README

**Files:**
- Create: `local/rag/mcp_server.py`, `local/rag/README.md`
- Test: `local/tests/test_rag_mcp.py`

**Interfaces:**
- Consumes: `search`, `Result` (Task 6); `Store` (Task 3); `make_embedder`, `load_config` (Task 2).
- Produces: `Service(store, embedder)` with `search(query, kinds=None, module=None, item_prefix=None, release=None,
  k=10) -> list[dict]`, `get_chunk(chunk_id) -> dict`, `get_item(item_id) -> dict`; `build_server(service)` (FastMCP
  with tools `search`, `get_chunk`, `get_item`); `main(argv=None) -> int`.

- [ ] **Step 1: Install the MCP SDK**

Run: `python -m pip install "mcp>=1.2"`
Expected: `Successfully installed mcp-...` (or "Requirement already satisfied").

- [ ] **Step 2: Write the failing test**

`local/tests/test_rag_mcp.py`:

```python
"""rag.mcp_server: the read-only Service behind the MCP tools, and the tool list."""
import asyncio
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import mcp_server, sources  # noqa: E402
from rag.chunk import Artifact  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.store import Store  # noqa: E402
from rag_fixtures import CATALOG, write_export  # noqa: E402


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        export = write_export(base / "export", {"catalog/xyz.yaml": CATALOG})
        (base / "data").mkdir()
        self.e = FakeEmbedder()
        with Store("public", root=base / "index") as s:
            ingest(s, self.e, sources.public_sources(export, data_root=base / "data"),
                   build_context("public", export / "catalog", base / "cache"))
            s.replace_file("output/x.bpmn", "s", [], [], [Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn")])
        self.store = Store("public", root=base / "index", readonly=True)
        self.svc = mcp_server.Service(self.store, self.e)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_search_clamps_k_and_returns_dicts(self):
        rows = self.svc.search("XYZ-ABS-01", k=500)
        self.assertLessEqual(len(rows), 50)
        self.assertIn("XYZ-ABS-01", rows[0]["item_ids"])
        self.assertEqual(self.svc.search("accrual", kinds=["l4_flow"])[0]["kind"], "l4_flow")

    def test_get_chunk_and_get_item(self):
        row = self.svc.get_chunk("catalog/xyz.yaml#XYZ-ABS-01")
        self.assertEqual(row["kind"], "l3_process")
        self.assertIn("error", self.svc.get_chunk("nope"))
        item = self.svc.get_item("XYZ-ABS-01")
        self.assertEqual(sorted(c["kind"] for c in item["chunks"]), ["l3_process", "l4_flow"])
        self.assertEqual(item["artifacts"], [{"item_id": "XYZ-ABS-01", "path": "output/x.bpmn", "kind": "bpmn"}])

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "mcp not installed")
    def test_server_exposes_three_read_only_tools(self):
        server = mcp_server.build_server(self.svc)
        names = sorted(t.name for t in asyncio.run(server.list_tools()))
        self.assertEqual(names, ["get_chunk", "get_item", "search"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `python -m pytest local/tests/test_rag_mcp.py -q`
Expected: FAIL with `ImportError: cannot import name 'mcp_server' from 'rag'`.

- [ ] **Step 4: Write the implementation**

`local/rag/mcp_server.py`:

```python
#!/usr/bin/env python3
"""mcp_server -- read-only stdio MCP server over a REX vector index.

    python local/rag/mcp_server.py            # public index
    python local/rag/mcp_server.py --private  # private index: only for an AI tool approved for working papers

Register with Claude Code:  claude mcp add rex-index -- python local/rag/mcp_server.py
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import asdict
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
if str(LOCAL) not in sys.path:
    sys.path.insert(0, str(LOCAL))

from rag.embed import Embedder, EmbedderError, load_config, make_embedder  # noqa: E402
from rag.search import Result, search  # noqa: E402
from rag.store import INDEX_ROOT, Store, StoreError  # noqa: E402

HERE = Path(__file__).resolve().parent
MAX_K = 50


class Service:
    """What the MCP tools do, kept free of the MCP SDK so it can be tested directly."""

    def __init__(self, store: Store, embedder: Embedder):
        self.store = store
        self.embedder = embedder

    def search(self, query: str, kinds: list[str] | None = None, module: str | None = None,
               item_prefix: str | None = None, release: str | None = None, k: int = 10) -> list[dict]:
        k = max(1, min(int(k), MAX_K))
        return [r.to_dict() for r in search(query, self.store, self.embedder, k=k,
                                            kinds=set(kinds) if kinds else None, module=module,
                                            item_prefix=item_prefix, release=release)]

    def get_chunk(self, chunk_id: str) -> dict:
        c = self.store.chunk_by_id(chunk_id)
        if c is None:
            return {"error": f"no chunk {chunk_id!r}"}
        return Result(c, 0.0, self.store.artifacts_for(c.item_ids)).to_dict()

    def get_item(self, item_id: str) -> dict:
        chunks = [Result(self.store.chunk(rid), 0.0).to_dict() for rid in self.store.rids_for_item(item_id)]
        return {"item_id": item_id, "chunks": chunks,
                "artifacts": [asdict(a) for a in self.store.artifacts_for([item_id])]}


def build_server(service: Service):
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("rex-index")

    @mcp.tool()
    def search(query: str, kinds: list[str] | None = None, module: str | None = None,
               item_prefix: str | None = None, release: str | None = None, k: int = 10) -> list[dict]:
        """Search the REX knowledge base. Returns cited chunks (guide, part number, printed pages, URL), the item
        IDs they belong to and the generated files linked to those IDs. kinds: guide_topic, l3_process, l4_flow,
        question, role, scope, reference, generated_section and others. module: e.g. ABS. release: e.g. 26C."""
        return service.search(query, kinds, module, item_prefix, release, k)

    @mcp.tool()
    def get_chunk(chunk_id: str) -> dict:
        """One chunk by its id, as returned by search."""
        return service.get_chunk(chunk_id)

    @mcp.tool()
    def get_item(item_id: str) -> dict:
        """Every chunk and generated file for one process, step (PROCESS/S01), question or other item ID."""
        return service.get_item(item_id)

    return mcp


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read-only MCP server over a REX vector index.")
    ap.add_argument("--private", action="store_true",
                    help="serve the private index (working papers); only for an approved AI tool")
    ap.add_argument("--config", type=Path, default=HERE / "config.yaml")
    ap.add_argument("--index-root", type=Path, default=INDEX_ROOT)
    a = ap.parse_args(argv)
    index = "private" if a.private else "public"
    try:
        embedder = make_embedder(load_config(a.config))
        store = Store(index, root=a.index_root, private_ok=a.private, readonly=True)
        store.check_embedder(embedder.model_id, embedder.dim)
    except (StoreError, EmbedderError) as exc:
        print(f"mcp_server: {exc}", file=sys.stderr)
        return 2
    try:
        build_server(Service(store, embedder)).run()  # stdio is FastMCP's default transport
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

`local/rag/README.md`:

````markdown
# REX vector index

Semantic and keyword search over the REX knowledge base. Design:
[docs/superpowers/specs/2026-11-28-rex-vector-index-design.md](../../docs/superpowers/specs/2026-11-28-rex-vector-index-design.md).

Two indexes, kept apart:

| Index | Built from | File |
|---|---|---|
| public | a `rex export` folder (only what its `manifest.json` lists) | `data/index/public.db` |
| private | working papers under `data/` (answers, facts, prefill, policy, reviews, rendered questionnaires, uploads) | `data/index/private/private.db` |

`data/index/` is git-ignored. Index files are never committed, exported or synced to the Hub.

## Set up

```bash
python -m pip install -r local/rag/requirements.txt
```

Load an embedding model in LM Studio and put its id in `local/rag/config.yaml` (`lmstudio.model`). The embedder must
run on this machine; a remote URL is refused. Changing the model needs `--rebuild` for each index.

## Build or update

```bash
python local/generator/rex_export.py --out <export folder>
python local/rag/rex_ingest.py --index public --from <export folder>
python local/rag/rex_ingest.py --index private
```

Only changed files are parsed again. When a catalog changes, every file is re-parsed, but vectors are reused for text
that did not change. Each run writes `data/index/<index>-ingest-report.txt` (in `data/index/private/` for private)
listing skipped files and flagged chunks (`structure:pages`, `page_map:failed`, `start:page`, `end:page`).

## Query

```bash
python local/rag/rex_search.py "how are accrual rules set up" --module ABS
python local/rag/rex_search.py "ATN-EAM-PUR-01/S04" --json
```

## MCP server

```bash
claude mcp add rex-index -- python local/rag/mcp_server.py
```

`--private` serves the private index. Use it only from an AI tool the business has approved for working papers.
````

- [ ] **Step 5: Run the test to verify it passes**

Run: `python -m pytest local/tests/test_rag_mcp.py -q`
Expected: PASS (3 passed).

- [ ] **Step 6: Run the whole suite**

Run: `python -m pytest local/tests -q`
Expected: every test passes, including all 85 rag tests. If an older test fails, check whether it also fails on `main`
without these changes. Because of the uncommitted catalog, don't use `git stash`. Instead run
`git worktree add ../akb-main main`, run the test in that worktree, and report the result rather than changing the
test.

- [ ] **Step 7: Commit**

```bash
git add local/rag/mcp_server.py local/rag/README.md local/tests/test_rag_mcp.py
git commit -m "Add read-only MCP server and README for the REX vector index" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 13: Smoke run on real content (manual, nothing committed)

**Files:** none in the repository. Everything goes in the session scratchpad
(`C:\Users\ronjo\AppData\Local\Temp\claude\142d1ff827451a8a\b2a4218d-f73d-4136-8b93-ee5a2c7379c9\scratchpad`, below
`<scratchpad>`).

- [ ] **Step 1: Build a one-guide export slice in the scratchpad**

The Hub's `content/` folder is a `rex export` snapshot. Copy one catalog, its main guide PDF and that module's
generated files, with a matching manifest:

```bash
python - <<'EOF'
import json, shutil
from pathlib import Path
src = Path("../business-process-hub/content")
dst = Path(r"C:\Users\ronjo\AppData\Local\Temp\claude\142d1ff827451a8a\b2a4218d-f73d-4136-8b93-ee5a2c7379c9\scratchpad\export_abs")
man = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
keep = [f for f in man["files"] if f["path"] in ("catalog/abs.yaml", "pdf/faiam_implementing-absence-management.pdf")
        or "/ABS/" in f["path"]]
for f in keep:
    (dst / f["path"]).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / f["path"], dst / f["path"])
(dst / "manifest.json").write_text(json.dumps({**man, "files": keep}), encoding="utf-8")
print(len(keep), "files;", "pdf included:", any(f["path"].startswith("pdf/") for f in keep))
EOF
```

Expected: a count of files and `pdf included: True`. If it prints `False`, choose another catalog whose
`guide.source_file` is in `content/pdf/` and repeat with that.

- [ ] **Step 2: Ingest with LM Studio serving an embedding model**

Run: `python local/rag/rex_ingest.py --index public --from "<scratchpad>\export_abs" --index-root "<scratchpad>\index"`
Expected: exit code 0, with a summary that shows `guide_topic`, `l3_process` and `l4_flow` counts and a number of
artifact links. If the exit code is 2 with an embedder error, LM Studio isn't serving the configured model; report
that and stop.

- [ ] **Step 3: Check parsing quality by hand**

- Open `<scratchpad>\index\public-ingest-report.txt` and count the flagged chunks by flag.
- Run `python local/rag/rex_search.py "accrual rules" --module ABS --kind guide_topic -k 5 --index-root "<scratchpad>\index"`.
- Pick 3 results. For each one, open the PDF at the printed page it cites and confirm that the heading path, the
  printed pages and the text match that topic.
- Run `python local/rag/rex_search.py "ABS-AMI-01" -k 3 --index-root "<scratchpad>\index"` and confirm that the L3
  chunk ranks first and that generated files are listed with it.

- [ ] **Step 4: Report**

Report the counts, the flagged share, the three spot checks (pass or fail, with the cited page) and how long the
ingest took. Don't change the parsers in this step. Any parsing defect becomes a new task with its own failing test.
