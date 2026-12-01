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
