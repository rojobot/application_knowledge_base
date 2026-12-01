"""Hybrid search over one index: vector and BM25 lists merged by reciprocal rank fusion, exact IDs first."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rag.chunk import Artifact, Chunk
from rag.embed import Embedder
from rag.parsers.common import ITEM_REF
from rag.store import Store
from rag.synonyms import expand, load_groups

RRF_K = 60
POOL = 50
EMBED_FORM = "inline"  # how synonyms enter the embedded text: "inline" (X or Y) or "appended"
STEP_WEIGHT = 0.7  # fused score multiplier for l4_step chunks, so 657 steps do not crowd out L3 and guide chunks
VEC_K_MAX = 4096  # sqlite-vec 0.1.9 refuses k above this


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


def group_artifacts(artifacts: list[Artifact]) -> list[dict]:
    """One entry per file path, with every item ID the file is linked to."""
    by_path: dict[str, dict] = {}
    for a in artifacts:
        e = by_path.setdefault(a.path, {"path": a.path, "kind": a.kind, "item_ids": []})
        if a.item_id not in e["item_ids"]:
            e["item_ids"].append(a.item_id)
    return list(by_path.values())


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
                "score": round(self.score, 4), "artifacts": group_artifacts(self.artifacts)}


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


def _exact(query: str, store: Store) -> list[int]:
    """Chunks for the item IDs the query names. A step chunk counts only for its own PROCESS/STEP ID, and comes
    first there; a process ID gives its L3 and flow chunks, not every step chunk of the process."""
    out: list[int] = []
    for tok in dict.fromkeys(ITEM_REF.findall(query)):
        steps, rest = [], []
        for rid in store.rids_for_item(tok):
            if store.chunk(rid).kind == "l4_step":
                if "/" in tok:
                    steps.append(rid)
            else:
                rest.append(rid)
        out += steps + rest
    return list(dict.fromkeys(out))


def search(query: str, store: Store, embedder: Embedder, *, k: int = 10, kinds=None, module: str | None = None,
           item_prefix: str | None = None, release: str | None = None, pool: int = POOL,
           synonyms: bool = True) -> list[Result]:
    """Fused vector and keyword search. Filters run after fusion, so the pool grows until k results pass them.
    With `synonyms`, the query is widened with the groups in synonyms.yaml before it is embedded and searched."""
    if k <= 0:
        return []
    embed_text, extra = query, []
    if synonyms:
        ex = expand(query, load_groups())
        embed_text, extra = (ex.inline if EMBED_FORM == "inline" else ex.appended), ex.extra
    qvec = embedder.embed_query(embed_text)
    exact = _exact(query, store)
    exact_set = set(exact)
    latest = latest_releases(store.guide_releases())
    total = store.count()
    while True:
        fused: dict[int, float] = {}
        for hits in (store.vector_search(qvec, min(pool, VEC_K_MAX)), store.keyword_search(query, pool, extra)):
            for rank, (rid, _) in enumerate(hits):
                fused[rid] = fused.get(rid, 0.0) + 1.0 / (RRF_K + rank + 1)
        for rid in store.rids_of_kind(fused, "l4_step"):
            fused[rid] *= STEP_WEIGHT
        order = exact + [rid for rid, _ in sorted(fused.items(), key=lambda kv: -kv[1]) if rid not in exact_set]
        prefix = item_prefix or (f"{module}-" if module else None)
        if prefix:
            seen = set(order)
            order += [rid for rid in store.rids_for_prefix(prefix) if rid not in seen]
        results: list[Result] = []
        for rid in order:
            c = store.chunk(rid)
            if not _keep(c, kinds, module, item_prefix, release, latest):
                continue
            score = fused.get(rid, 0.0) + (1.0 if rid in exact_set else 0.0)
            results.append(Result(c, score, store.artifacts_for(c.item_ids)))
            if len(results) >= k:
                return results
        if pool >= total:
            return results
        pool *= 4
