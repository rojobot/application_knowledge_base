# REX vector index: semantic search over the knowledge base

Date: 2026-11-28. Status: design agreed with the owner, for review.

## Goal

Give REX a local, Python-built vector index over the collected and generated materials, with hybrid (vector and
keyword) search that returns cited, ID-linked results to a CLI, a Python API and a local MCP server.

Neither REX nor the Hub has a vector database today. The server spec (`server/docs/superpowers/specs/
2026-10-07-server-migration-overview.md`) plans "Documents and RAG" on pgvector as phase 3, not started. This design
is the local index; it does not build the server phase.

Decisions (owner, 2026-11-28):

- **Two physically separate indexes.** `public` holds only export-safe content; `private` holds working papers and
  never leaves this machine.
- **Public is built from a `rex export` folder**, so the export's allowlist and wording check decide what is public.
  The private index reads the git-ignored folders directly.
- **PDF parsing: outline plus page map.** `pypdf`, split on the PDF bookmarks, with the existing printed-to-PDF page
  map for citations. Tables come out as flattened text; layout-aware parsing (Docling) is out of scope.
- **Embeddings: local only, pluggable.** One `Embedder` interface with two backends: the LM Studio
  `/v1/embeddings` endpoint and in-process `sentence-transformers`. Config picks one. No outside vendor.
- **Store: SQLite with `sqlite-vec`** for vectors and FTS5 for keywords, one `.db` file per index.
- **Consumers: CLI, Python API and a local stdio MCP server.** Hub integration is out of scope.
- **Generated outputs are linked, not re-embedded.** They attach to the item IDs they render; only markdown sections
  with text the catalog does not hold are embedded.

## Scope

| Index | Sources |
|---|---|
| `public` | A `rex export` folder as it is today: `applications.yaml`, `discovery.yaml`, `catalog/`, `roles/`, `scope/`, `reference/`, `fscr/`, `docs/`, `pdf/` (Oracle guides), `output/` (generated) |
| `private` | `data/collected/answers/`, `facts/`, `prefill/`, `policy/`, `reviews/`, rendered questionnaire editions, `data/uploaded/` |

The public index holds exactly what the export holds. Questionnaire YAML and `data/collected/configuration/` are not
in today's export, so they are in neither index. Adding them to the export is a separate decision under the export's
own rules; once exported, the `other_yaml.py` parsers for them apply unchanged.

Out of scope: the server's pgvector phase, a Hub search page, Docling or OCR, embedding images or diagrams, any
outside AI service.

## Layout

```
local/rag/
  sources.py          index -> source files; refuses cross-index sources
  chunk.py            Chunk dataclass
  parsers/
    common.py         ID extraction, context header, token budget, split and merge
    page_map.py       printed-to-PDF page map (moved from extract_guide_section.py, shared)
    guide_pdf.py
    catalog_yaml.py
    other_yaml.py     questions, roles, scope, reference, FSCR, configuration
    markdown.py       generated docs, private answers
    private.py        facts, policy, reviews, prefill YAML; answer XLSX; upload PDF and DOCX
    artifacts.py      generated outputs -> item ID links
  embed.py            Embedder interface; LMStudioEmbedder, SentenceTransformerEmbedder, FakeEmbedder (tests)
  store.py            SQLite + sqlite-vec + FTS5
  ingest.py
  search.py
  rex_ingest.py       CLI: build or update an index
  rex_search.py       CLI: query an index
  mcp_server.py       stdio MCP server
  config.yaml         embedder backend, model, endpoint, batch size
data/index/           git-ignored (add /data/index/ to .gitignore)
  public.db
  private/private.db
```

`extract_guide_section.py` imports the page map from `local/rag/parsers/page_map.py` after the move, so there is one
implementation.

## Chunk

| Field | Meaning |
|---|---|
| `id` | Stable: `<source path>#<locator>` (bookmark path, item ID, heading slug or row) |
| `index` | `public` or `private` |
| `kind` | `guide_topic`, `l3_process`, `l4_flow`, `question`, `role`, `scope`, `reference`, `config_item`, `fscr`, `generated_section`, `answer`, `questionnaire` (rendered editions), `fact`, `policy`, `review`, `prefill`, `upload` |
| `source_path`, `source_sha` | File and its sha256 |
| `item_ids` | Frozen process, step, question, fact and configuration-item IDs the chunk belongs to or names. Steps as `<process ID>/<step ID>` |
| `heading_path` | e.g. `Chapter 3 > Absence Plans > Accrual Rules` |
| `guide`, `part_no`, `release` | For guide chunks and citations |
| `printed_pages`, `pdf_pages` | Ranges; empty when not known |
| `url` | Help topic or guide URL when the source gives one |
| `flags` | e.g. `structure:pages`, `page_map:failed`, `split:2/3` |
| `text` | Body |

The embedded text is a context header plus the body, for example
`ABS > Absence Plans > Accrual Rules (faiam G34709-01, p.47-49)` then the topic text. The stored `text` is the body
only.

## Parsing

### Rules for every parser

- Fill `item_ids` from the source structure first, then from IDs named in the text, matched against the set of IDs
  in the catalogs (no free-form pattern guessing).
- Target 150 to 800 tokens per chunk. Split a long unit at paragraph boundaries, repeating its heading path, and flag
  `split:n/m`. Merge tiny sibling sections under one heading.
- Drop placeholder text, such as "Steps are to be completed.", and empty sections.
- Never guess. A field the parser cannot determine stays empty, the chunk is flagged, and the ingest report lists it.

### Oracle guide PDFs (`guide_pdf.py`)

1. **Outline.** Walk the bookmarks into (level, title, PDF page). A topic's own text runs to the next bookmark at
   any level, so a chapter chunk holds only its introduction and never repeats its sections; the heading path
   carries the ancestors. Skip front matter (copyright, preface, "Get Help").
2. **Page map.** Build the printed-to-PDF map with `page_map.py`; cache it per PDF sha256.
3. **Text.** Extract with `pypdf`. Remove running headers and footers (lines repeated on more than half the pages,
   and page numbers), rejoin hyphenated words and wrapped lines, keep list markers. Tables are flattened text.
4. **Mid-page starts.** Cut at the topic title when a topic starts partway down a page; fall back to the page boundary
   when the title is not found.
5. **Catalog links.** Set `item_ids` to the L3 processes whose `guide.source_file` or `refs.*.file` names this PDF and
   whose `page` lies in the chunk's printed range.
6. **Release.** Take release and part number from the catalog `guide` or `refs` entry, else from the filename
   (`_26d_`). Index every release; search defaults to the latest per guide.
7. **Failures.** No outline: chunk by page windows and flag `structure:pages`. Page map fails: leave `printed_pages`
   empty, flag `page_map:failed`, report the PDF.

### Catalog YAML (`catalog_yaml.py`)

- One `l3_process` chunk per L3: ID, name, area, node type, relevance, status, notes, roles.
- One `l4_flow` chunk per L3 that has steps: the steps in order with type, lane, gateway branch labels and notes. Each
  step's `ref` resolves to its `refs` entry for the citation (title, page, URL). Every step ID goes into `item_ids`. A
  flow over the token budget splits by step ranges.

### Other export-safe YAML (`other_yaml.py`)

One chunk per application, role, scope entry, reference entry and FSCR entry. `docs/` markdown goes through
`markdown.py`. Parsers for questions (with the process IDs each covers) and configuration items are built now and
used once the export includes those files.

### Generated outputs (`artifacts.py`, `markdown.py`)

- Every file under the export's `output/` (BPMN, VSDX, ArchiMate XML, fit-gap XLSX, SOP, review and configuration
  markdown) is registered in `artifacts` against the item IDs it renders, taken from its path and its content (for
  markdown, the IDs in its headings).
- Markdown is split on headings. A section is embedded as `generated_section` only when its normalised text is not
  already in the catalog chunks for the same IDs. Sections that only repeat the catalog, such as SOP step lists, are
  linked and not embedded.

### Private sources (`markdown.py`, `private.py`)

- Answers: markdown split on headings; XLSX one chunk per row, with the question ID as `item_ids`.
- Facts, policy, reviews, prefill: one chunk per YAML entry.
- Uploads: PDF through the guide pipeline without the outline and catalog steps; DOCX with `python-docx`, split on
  headings.

## Store (`store.py`)

| Table | Content |
|---|---|
| `chunks` | All Chunk fields except `item_ids` |
| `chunk_items` | (chunk ID, item ID), indexed on item ID |
| `artifacts` | (item ID, path, kind) |
| `vec_chunks` | `sqlite-vec` `vec0` table of embeddings |
| `fts_chunks` | FTS5 over heading path and text |
| `meta` | Embedder backend, model ID, dimension, schema version |

A configured embedder whose model ID or dimension differs from `meta` is refused; the user reruns with `--rebuild`.

## Ingest (`ingest.py`)

- Public: `python local/rag/rex_ingest.py --index public --from <export folder>`. The folder must contain the export's
  `manifest.json`; its sha256 values decide which files to re-parse.
- Private: `python local/rag/rex_ingest.py --index private`. Hashes the source files itself.
- A changed file's chunks are deleted and rebuilt in one transaction. Removed files lose their chunks.
- Item links and generated-markdown de-duplication depend on the catalogs, so the index stores a fingerprint of the
  catalog files. When it changes, every file is re-parsed. Vectors are reused for any chunk whose embedded text is
  unchanged (matched by its sha256), so only new or changed text is embedded again.
- The LM Studio backend refuses any endpoint that is not on this machine (`localhost`, `127.0.0.1`, `::1`).
- Embeddings go in batches (default 32). An embedder failure stops the run; finished files stay committed. A parse
  failure skips that file and the run continues.
- Each run writes a report: counts by kind, flagged chunks, skipped files, time taken.

## Search (`search.py`)

- Vector top 50 and BM25 top 50, merged by reciprocal rank fusion.
- Filters: `kind`, module (a chunk matches module `ABS` when one of its item IDs is `ABS` or starts with `ABS-`),
  `item_id` prefix, release (default: the latest lettered release per guide code, such as 26D over 26C; an
  `unversioned` guide is always kept, because the source does not say which release it is).
- An exact item ID in the query matches `chunk_items` directly and ranks first.
- Each result: text, heading path, citation (guide, part number, printed pages, URL), `item_ids`, and the artifacts
  linked to those IDs.

API: `search(query, index="public", k=10, filters=None) -> list[Result]`. CLI:
`python local/rag/rex_search.py "<query>" [--index public|private] [--kind ...] [--item ...] [-k 10]`.

## MCP server (`mcp_server.py`)

- Stdio, read-only. Tools: `search(query, filters, k)`, `get_chunk(id)`, `get_item(item_id)` (all chunks and
  artifacts for an ID).
- Serves `public` by default. `--private` serves the private index, and is used only where the AI tool calling it is
  one the business has approved for working papers.

## Privacy guards

- `store.py` opens `private.db` only when private mode is requested and only inside the git-ignored
  `data/index/private/`; it checks this at start.
- `sources.py` refuses any private source path for the public index and any export path for the private index.
- `data/index/` is git-ignored. No index file is committed, exported or synced to the Hub.
- No outside service: both embedder backends run on this machine.

## Testing

- Parser fixtures: a small PDF with an outline and a front-matter page offset, a catalog YAML with an L4 flow and
  refs, a SOP markdown that repeats its catalog flow (linked, not embedded), a review markdown with new text
  (embedded).
- `page_map.py` gives the same map as `extract_guide_section.py` did before the move, on a real guide.
- Incremental ingest: change one file and only its chunks change; remove a file and its chunks go.
- Model mismatch with `meta` is refused.
- Search with `FakeEmbedder`: an exact-ID query ranks first; filters apply; results carry artifacts.
- Separation: no private source path appears in `public.db`; `sources.py` refusals.
- Manual smoke: one real guide PDF end to end with the LM Studio backend.

## Build order

1. `chunk.py`, `store.py`, `FakeEmbedder`, `.gitignore` entry.
2. `catalog_yaml.py`, `ingest.py`, `search.py`, `rex_ingest.py`, `rex_search.py`.
3. `page_map.py` move, then `guide_pdf.py`.
4. `LMStudioEmbedder`, `SentenceTransformerEmbedder`, `config.yaml`.
5. `other_yaml.py`, `artifacts.py`, `markdown.py`, then `private.py`.
6. `mcp_server.py`.

## Dependencies

`pypdf` (present), `sqlite-vec`, `pyyaml` (present), `openpyxl`, `python-docx`, `mcp`. `sentence-transformers` only
when that backend is chosen.
