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
            store.remove_file(src.rel)  # no stale chunks; the missing row makes the next run retry it
            continue
        shas = [embed_sha(c) for c in chunks]
        have = store.vectors_by_embed_sha(shas)
        missing = [i for i, s in enumerate(shas) if s not in have]
        try:
            fresh: list[list[float]] = []
            for i in range(0, len(missing), batch_size):
                batch = missing[i:i + batch_size]
                got = embedder.embed_documents([chunks[j].embed_text() for j in batch])
                if len(got) != len(batch):
                    raise EmbedderError(f"embedder returned {len(got)} vectors for {len(batch)} texts")
                fresh.extend(got)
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
