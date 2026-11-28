"""Markdown split on headings. Generated markdown embeds only sections whose text the catalog does not hold."""
from __future__ import annotations

import re

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers.artifacts import artifacts_for_file
from rag.parsers.common import Part, finalise, ids_in_text, is_placeholder, merge_small, normalise

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
ANCHOR = re.compile(r"<a\s+id=\"[^\"]*\"\s*>\s*</a>", re.I)
STEP_WORD = re.compile(r"[a-z]\d+")
REPEAT_THRESHOLD = 0.9


def _walk(text: str):
    """Yield ("heading", match) for each heading line and ("line", line) for the rest; fenced lines are never headings."""
    fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
            yield "line", line
            continue
        m = None if fence else HEADING.match(line)
        yield ("heading", m) if m else ("line", line)


def heading_texts(text: str) -> list[str]:
    """The text of every real heading (none from inside a code fence)."""
    return [m.group(2) for kind, m in _walk(text) if kind == "heading"]


def sections(text: str, title: str) -> list[Part]:
    """One part per heading section (text under the heading, not its subsections). Code fences are kept whole."""
    parts: list[Part] = []
    stack: list[tuple[int, str]] = []
    lines: list[str] = []
    heading = title

    def flush() -> None:
        body = ANCHOR.sub("", "\n".join(lines)).strip()
        if not is_placeholder(body):
            parts.append(Part(heading, body))

    for kind, m in _walk(text):
        if kind == "heading":
            flush()
            lines = []
            level = len(m.group(1))
            stack = [(lv, t) for lv, t in stack if lv < level] + [(level, m.group(2))]
            heading = " > ".join([title] + [t for _, t in stack])
        else:
            lines.append(m)
    flush()
    return parts


def _with_ids(parts: list[Part], known: set[str]) -> list[Part]:
    for p in parts:
        p.item_ids = ids_in_text(f"{p.heading}\n{p.text}", known)
    return parts


def parse_text(text: str, src: SourceFile, ctx: ParseContext) -> list[Chunk]:
    return finalise(merge_small(_with_ids(sections(text, src.path.stem), ctx.known_ids)), src)


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return parse_text(src.path.read_text(encoding="utf-8", errors="replace"), src, ctx), []


def is_repeat(part: Part, ctx: ParseContext) -> bool:
    """True when the section's words (ignoring numbers and step IDs) are almost all in its items' catalog text."""
    if not part.item_ids:
        return False
    ref = ctx.words_for(part.item_ids)
    if not ref:
        return False
    words = [w for w in normalise(part.text).split() if not w.isdigit() and not STEP_WORD.fullmatch(w)]
    if not words:
        return False  # numbers or step IDs only (counts tables, reference lists): embed it, never drop it silently
    return sum(w in ref for w in words) / len(words) >= REPEAT_THRESHOLD


def parse_generated(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    text = src.path.read_text(encoding="utf-8", errors="replace")
    headings = "\n".join(heading_texts(text))
    arts = artifacts_for_file(src, ctx.known_ids, headings)
    keep = [p for p in _with_ids(sections(text, src.path.stem), ctx.known_ids) if not is_repeat(p, ctx)]
    return finalise(merge_small(keep), src), arts
