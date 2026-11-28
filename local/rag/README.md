# REX vector index

Semantic and keyword search over the REX knowledge base. Design:
[docs/superpowers/specs/2026-11-28-rex-vector-index-design.md](../../docs/superpowers/specs/2026-11-28-rex-vector-index-design.md).

Two indexes, kept apart:

| Index | Built from | File |
|---|---|---|
| public | a `rex export` folder (only what its `manifest.json` lists) | `data/index/public.db` |
| private | working papers under `data/` (answers, facts, prefill, policy, reviews, rendered questionnaires, uploads) | `data/index/private/private.db` |

`data/index/` is git-ignored. Index files are never committed, exported or synced to the Hub. The store refuses to
write the real index folder unless its `.gitignore` line is present.

## Set up

```bash
python -m pip install -r local/rag/requirements.txt
```

The MCP server needs the 1.x SDK (`mcp>=1.2,<2`); version 2 renamed the `FastMCP` class this server uses.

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

Only changed files are parsed again. When a catalog changes, every file is re-parsed, but vectors are reused for text
that did not change. Each run writes `data/index/<index>-ingest-report.txt` (in `data/index/private/` for private)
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

## Query

```bash
python local/rag/rex_search.py "how are accrual rules set up" --module ABS
python local/rag/rex_search.py "ATN-EAM-PUR-01/S04" --json
```

Search fuses vector and keyword hits, and an item ID in the query is matched exactly. Filters (`--kind`, `--module`,
`--item`, `--release`) run after fusion, so the candidate pool is widened (four times each round) until `k` results
pass the filters or the whole index has been searched. Guide topics from an older release are hidden unless
`--release` names it.

## MCP server

```bash
claude mcp add rex-index -- python local/rag/mcp_server.py
```

A read-only stdio server over the public index. It opens the index read-only and offers three tools: `search`
(`query`, `kinds`, `module`, `item_prefix`, `release`, `k`, with `k` capped at 50), `get_chunk` and `get_item`. It
checks that the loaded embedding model matches the one the index was built with, and exits with status 2 and a
message when it does not.

`--private` serves the private index. Use it only from an AI tool the business has approved for working papers.
