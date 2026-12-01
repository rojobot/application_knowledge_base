#!/usr/bin/env python3
"""rex_search -- query a REX vector index.

    python local/rag/rex_search.py "how are accrual rules set up" [--index public|private] [--kind l4_flow]
        [--module ABS] [--item ABS-PLN] [--release 26D] [-k 10] [--json] [--no-synonyms]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
if str(LOCAL) not in sys.path:
    sys.path.insert(0, str(LOCAL))

from rag.embed import EmbedderError, load_config, make_embedder  # noqa: E402
from rag.search import group_artifacts, search  # noqa: E402
from rag.store import INDEX_ROOT, Store, StoreError  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # guide text is not all cp1252
    ap = argparse.ArgumentParser(description="Query a REX vector index.")
    ap.add_argument("query")
    ap.add_argument("--index", choices=("public", "private"), default="public")
    ap.add_argument("--kind", action="append", help="chunk kind; repeat for several")
    ap.add_argument("--module", help="module ID, e.g. ABS")
    ap.add_argument("--item", help="item ID prefix, e.g. ABS-PLN-01")
    ap.add_argument("--release", help="guide release, e.g. 26C (default: latest per guide)")
    ap.add_argument("-k", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-synonyms", action="store_true", help="do not widen the query with rag/synonyms.yaml")
    ap.add_argument("--config", type=Path, default=HERE / "config.yaml")
    ap.add_argument("--index-root", type=Path, default=INDEX_ROOT)
    a = ap.parse_args(argv)
    try:
        embedder = make_embedder(load_config(a.config))
        with Store(a.index, root=a.index_root, private_ok=a.index == "private", readonly=True) as store:
            store.check_embedder(embedder.model_id, embedder.dim)
            results = search(a.query, store, embedder, k=a.k, kinds=set(a.kind) if a.kind else None,
                             module=a.module, item_prefix=a.item, release=a.release,
                             synonyms=not a.no_synonyms)
    except (StoreError, EmbedderError, sqlite3.Error) as exc:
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
        for art in group_artifacts(r.artifacts)[:5]:
            print(f"   file: {art['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
