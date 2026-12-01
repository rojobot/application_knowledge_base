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
    found = [v for k, v in d.items() if str(k).endswith("_id") and isinstance(v, (str, int)) and v != ""]
    return str(found[0]) if len(found) == 1 else None  # two candidates: never pick one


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
