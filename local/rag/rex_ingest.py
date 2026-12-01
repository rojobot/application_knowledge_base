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
