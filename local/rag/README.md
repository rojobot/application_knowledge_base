# REX vector index

Semantic and keyword search over the REX knowledge base. Design:
[docs/superpowers/specs/2026-11-28-rex-vector-index-design.md](../../docs/superpowers/specs/2026-11-28-rex-vector-index-design.md).

Two indexes, kept apart:

| Index | Built from | File |
|---|---|---|
| public | a `rex export` folder (only what its `manifest.json` lists) | `data/index/public.db` |
| private | working papers under `data/` (answers, facts, prefill, policy, reviews, rendered questionnaires, uploads) | `data/index/private/private.db` |

`data/index/` is git-ignored. Index files are never committed, exported or synced to the Hub. The store refuses to
write the real index folder unless its `.gitignore` line is present. The private index may live only in that folder
or in a folder `git check-ignore` reports as ignored; any other `--index-root` is refused for it.

## Set up

```bash
python -m pip install -r local/rag/requirements.txt
```

The MCP server needs the 1.x SDK (`mcp>=1.2,<2`); `mcp` 2.x no longer provides `mcp.server.fastmcp`.

Load an embedding model in LM Studio and put its id in `local/rag/config.yaml` (`lmstudio.model`). The embedder must
run on this machine: LM Studio at `localhost`, `127.0.0.1` or `::1`, or in-process `sentence-transformers`. A remote
URL is refused. The LM Studio call goes out with no proxy, so a system proxy cannot carry text off this machine.
Changing the model needs `--rebuild` for each index.

## Build or update

```bash
python local/generator/rex_export.py --out <export folder>
python local/rag/rex_ingest.py --index public --from <export folder>
python local/rag/rex_ingest.py --index private
```

Only changed files are parsed again. When a catalog changes, or a parser changes what it emits (the parser version in
`context.py`), every file is re-parsed on the next normal run, with no `--rebuild`; vectors are reused for text that
did not change. An index built before step chunks existed gains them this way. Each run writes `data/index/<index>-ingest-report.txt` (in `data/index/private/` for private)
listing skipped files and flagged chunks (`structure:pages`, `page_map:failed`, `start:page`, `end:page`).

### What each index will read

The public index reads only the files an export's `manifest.json` lists, and `sources.py` checks every manifest path
before indexing it. It refuses the whole run when:

- there is no `manifest.json`, or it is not valid, or an entry lacks `path` and `sha256`;
- the export folder is inside `data/`;
- a path is empty, absolute, uses a backslash or a drive colon, or has an empty, `.` or `..` segment;
- a path has a working-paper folder name (`answers`, `facts`, `prefill`, `policy`, `reviews`, `uploads`, `uploaded`,
  `collected`), checked after dropping the trailing dots and spaces Windows ignores;
- a path is an `.env` file, or resolves outside the export folder.

The private index reads the git-ignored working-paper folders only, and refuses a file that looks like an export
manifest. A source for one index is refused by the other.

### IDs and citations

Parsers read item IDs and never create them. Question IDs come from the tracked top-level questionnaire YAML
(`questionnaires/*.yaml` beside the catalog folder: `data/collected/` for the private index, the export root for the
public one, if the export has any). Rendered editions and sub-folders are not read. A record in other YAML links to
an ID only when it is a known ID: its `id` field, or a single `*_id` field; with two `*_id` fields none is chosen.

Chunk IDs end in a short hash of the full heading path, so adding a topic does not renumber the others; only true
duplicates get an ordinal suffix. Each L4 flow chunk is cited from one source:

- numeric step pages: the L3 guide's code, part number, release and URL, with those pages;
- help-topic references only: the first reference's release and URL, no guide, part number or pages;
- a step reference to a different PDF than the L3's: no pages, flag `cite:mixed-doc`;
- no numeric step page, or a non-numeric one: no pages (the L3 page is never borrowed), flag `page:none`.

Every reference stays in the chunk's `Sources:` line.

Each task step (any step whose `type` does not end in `Event` or `Gateway`, or has no `type`) also gets its own
`l4_step` chunk, id `<catalog file>#PID/SID`, items `PID` and `PID/SID`, so a step's own wording is not lost among the
other steps of its flow. Its text, one fact per line: `PID/SID name`, `Type: ...; lane ...`, `Process:`, `Area:`,
`Reached from:` (each predecessor step, with the edge label when it has one), `Next:`, the step's notes and a
`Sources:` line when it has a reference. It is cited from that one step by the same rules as a flow chunk: the step's
own numeric page, or no page and `page:none`, or no page and `cite:mixed-doc` when its reference names another PDF.
The L3 and flow chunks and their IDs are unchanged.

## Query

```bash
python local/rag/rex_search.py "how are accrual rules set up" --module ABS
python local/rag/rex_search.py "ATN-EAM-PUR-01/S04" --json
```

Search fuses vector and keyword hits, and an item ID in the query is matched exactly. A process ID (`ABS-AMI-01`)
puts its L3 and flow chunks first; its step chunks are not in the exact list and rank by score like any other chunk.
A step ID (`ABS-ABM-01/S04`) puts that step's chunk first, then the flow chunk that holds it. Filters (`--kind`, `--module`,
`--item`, `--release`) run after fusion, so the candidate pool is widened (four times each round) until `k` results
pass the filters or the whole index has been searched. The vector list is capped at 4096 candidates
(`VEC_K_MAX`, the sqlite-vec limit); the keyword pool and the item-prefix backfill keep widening. Guide topics from an older release are hidden unless
`--release` names it.

### Synonyms

`local/rag/synonyms.yaml` is a tracked file a person reviews and extends; the seed entries are only a start. It has
two lists:

- `groups`: two-way groups of equivalent words or phrases, for example `[worker, employee, person]`. A query with any
  member gains all the others.
- `one_way`: entries `{from: <word or phrase>, add: [<terms>]}`. A query with `from` gains the `add` terms, but a
  query with an `add` term does not gain `from`. The seed has `{from: "on behalf of", add: [for]}`, so "on behalf of"
  adds "for" and a plain "for" adds nothing.

Matching is by whole word or phrase, in any case. Before a query is embedded and keyword-searched, the added terms
are written in ("enter or record an absence ...") for the embedder and ORed into the keyword search. Item IDs in a
query are never changed. `--no-synonyms` (or `synonyms: false` on the MCP `search` tool) searches the words as typed.
A missing or malformed file is reported on stderr and search carries on without synonyms; a malformed `one_way` entry
is skipped with a message. The result shape is unchanged.

### Step chunk weight

A step chunk's fused score is multiplied by `STEP_WEIGHT` (0.7, in `search.py`) so the many step chunks do not crowd
out L3, flow and guide chunks on broad queries. The exact-ID rule is not weighted: a query naming `PID/SID` still
puts that step first.

## MCP server

```bash
claude mcp add rex-index -- python local/rag/mcp_server.py
```

A read-only stdio server over the public index. Generated files are listed once per path with the item IDs they
link to. A failed search, or an unknown item ID, returns `{"error": ...}`. `rex_search.py` exits with status 2 and a
message on stderr for database errors too.
It opens the index read-only and offers three tools: `search`
(`query`, `kinds`, `module`, `item_prefix`, `release`, `k`, `synonyms`, with `k` capped at 50), `get_chunk` and `get_item`. It
checks that the loaded embedding model matches the one the index was built with, and exits with status 2 and a
message when it does not.

`--private` serves the private index. Use it only from an AI tool the business has approved for working papers.
