#!/usr/bin/env python3
"""mcp_server -- read-only stdio MCP server over a REX vector index.

    python local/rag/mcp_server.py            # public index
    python local/rag/mcp_server.py --private  # private index: only for an AI tool approved for working papers

Register with Claude Code:  claude mcp add rex-index -- python local/rag/mcp_server.py
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
if str(LOCAL) not in sys.path:
    sys.path.insert(0, str(LOCAL))

from rag.embed import Embedder, EmbedderError, load_config, make_embedder  # noqa: E402
from rag.search import Result, group_artifacts, search  # noqa: E402
from rag.store import INDEX_ROOT, Store, StoreError  # noqa: E402

HERE = Path(__file__).resolve().parent
MAX_K = 50


class Service:
    """What the MCP tools do, kept free of the MCP SDK so it can be tested directly."""

    def __init__(self, store: Store, embedder: Embedder):
        self.store = store
        self.embedder = embedder

    def search(self, query: str, kinds: list[str] | None = None, module: str | None = None,
               item_prefix: str | None = None, release: str | None = None, k: int = 10,
               synonyms: bool = True) -> list[dict] | dict:
        k = max(1, min(int(k), MAX_K))
        try:
            return [r.to_dict() for r in search(query, self.store, self.embedder, k=k,
                                                kinds=set(kinds) if kinds else None, module=module,
                                                item_prefix=item_prefix, release=release, synonyms=synonyms)]
        except (EmbedderError, StoreError, sqlite3.Error) as exc:
            return {"error": str(exc)}

    def get_chunk(self, chunk_id: str) -> dict:
        c = self.store.chunk_by_id(chunk_id)
        if c is None:
            return {"error": f"no chunk {chunk_id!r}"}
        return Result(c, 0.0, self.store.artifacts_for(c.item_ids)).to_dict()

    def get_item(self, item_id: str) -> dict:
        chunks = [Result(self.store.chunk(rid), 0.0).to_dict() for rid in self.store.rids_for_item(item_id)]
        if not chunks and not self.store.artifacts_for([item_id]):
            return {"error": f"no item {item_id!r}"}
        return {"item_id": item_id, "chunks": chunks,
                "artifacts": group_artifacts(self.store.artifacts_for([item_id]))}


def build_server(service: Service):
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("rex-index")

    @mcp.tool()
    def search(query: str, kinds: list[str] | None = None, module: str | None = None,
               item_prefix: str | None = None, release: str | None = None, k: int = 10,
               synonyms: bool = True) -> list[dict] | dict:
        """Search the REX knowledge base. Returns cited chunks (guide, part number, printed pages, URL), the item
        IDs they belong to and the generated files linked to those IDs. kinds: guide_topic, l3_process, l4_flow,
        l4_step, question, role, scope, reference, generated_section and others. module: e.g. ABS. release: e.g. 26C.
        synonyms: false searches the words as typed, without rag/synonyms.yaml."""
        return service.search(query, kinds, module, item_prefix, release, k, synonyms)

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
