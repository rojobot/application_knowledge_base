"""Helpers every parser uses: IDs, token budget, split and merge, placeholders, building chunks."""
from __future__ import annotations

import collections
import hashlib
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from rag.chunk import Chunk, SourceFile

ITEM_REF = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+(?:/[A-Z]\d+[a-z]?)?\b")  # step IDs may end in a letter (S02a)
PLACEHOLDERS = frozenset({"steps are to be completed."})
MIN_TOKENS = 150
MAX_TOKENS = 800


@dataclass
class Part:
    """A unit of text before it becomes one or more chunks. Page ranges are (first, last) or None."""
    heading: str
    text: str
    item_ids: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    printed: tuple[int, int] | None = None
    pdf: tuple[int, int] | None = None


def approx_tokens(text: str) -> int:
    return math.ceil(len(text.split()) * 1.3)


def ids_in_text(text: str, known: set[str]) -> list[str]:
    """Known item IDs named in the text, in order of first mention. Unknown ID-shaped tokens are ignored."""
    return list(dict.fromkeys(m.group(0) for m in ITEM_REF.finditer(text) if m.group(0) in known))


def is_placeholder(text: str) -> bool:
    flat = " ".join(text.split()).lower()
    return not flat or flat in PLACEHOLDERS


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def file_code(filename: str) -> str:
    """Guide code from an Oracle PDF name: faiam_implementing-absence-management.pdf -> faiam."""
    return filename.split("_", 1)[0] if filename else ""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80] or "section"


def locator(heading: str) -> str:
    """Readable slug plus a short hash of the full heading path, so siblings with a shared long prefix never collide
    and adding a topic does not renumber the others."""
    return f"{slug(heading)}-{hashlib.sha1(heading.encode('utf-8')).hexdigest()[:8]}"


def _hard_split(text: str, max_tokens: int) -> list[str]:
    words = text.split()
    size = max(1, int(max_tokens / 1.3))
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def split_text(text: str, max_tokens: int = MAX_TOKENS) -> list[str]:
    """Split at paragraph boundaries (then lines, then words) so each piece fits the budget."""
    if approx_tokens(text) <= max_tokens:
        return [text]
    units = [u for u in re.split(r"\n\s*\n", text) if u.strip()]
    if len(units) == 1:
        units = [u for u in text.splitlines() if u.strip()]
    out: list[str] = []
    cur: list[str] = []
    for unit in units:
        if approx_tokens(unit) > max_tokens:
            if cur:
                out.append("\n\n".join(cur))
                cur = []
            out.extend(_hard_split(unit, max_tokens))
            continue
        if cur and approx_tokens("\n\n".join(cur + [unit])) > max_tokens:
            out.append("\n\n".join(cur))
            cur = []
        cur.append(unit)
    if cur:
        out.append("\n\n".join(cur))
    return out


def _parent(heading: str) -> str:
    return heading.rsplit(" > ", 1)[0] if " > " in heading else heading


def _leaf(heading: str) -> str:
    return heading.rsplit(" > ", 1)[-1]


def _span(a: tuple[int, int] | None, b: tuple[int, int] | None) -> tuple[int, int] | None:
    if a is None or b is None:
        return None
    return (min(a[0], b[0]), max(a[1], b[1]))


def merge_small(parts: list[Part], min_tokens: int = MIN_TOKENS, max_tokens: int = MAX_TOKENS) -> list[Part]:
    """Merge a small part into the previous one when they share a parent heading and fit the budget."""
    out: list[Part] = []
    for p in parts:
        if out:
            prev = out[-1]
            parent = _parent(p.heading)
            related = prev.heading == parent or _parent(prev.heading) == parent
            small = approx_tokens(prev.text) < min_tokens or approx_tokens(p.text) < min_tokens
            fits = approx_tokens(prev.text) + approx_tokens(p.text) <= max_tokens
            if related and small and fits:
                head_text = prev.text if prev.heading == parent else f"{_leaf(prev.heading)}\n{prev.text}"
                out[-1] = Part(parent, f"{head_text}\n\n{_leaf(p.heading)}\n{p.text}",
                               list(dict.fromkeys(prev.item_ids + p.item_ids)),
                               list(dict.fromkeys(prev.flags + p.flags)),
                               _span(prev.printed, p.printed), _span(prev.pdf, p.pdf))
                continue
        out.append(p)
    return out


def _fmt(span: tuple[int, int] | None) -> str:
    if span is None:
        return ""
    lo, hi = span
    return str(lo) if lo == hi else f"{lo}-{hi}"


def finalise(parts: list[Part], src: SourceFile, *, kind: str | None = None, max_tokens: int = MAX_TOKENS,
             guide: str = "", part_no: str = "", release: str = "", url: str = "") -> list[Chunk]:
    """Turn parts into chunks: drop placeholders, split over-budget text, give each chunk a unique stable id."""
    out: list[Chunk] = []
    seen: collections.Counter = collections.Counter()
    for p in parts:
        if is_placeholder(p.text):
            continue
        pieces = split_text(p.text, max_tokens)
        for n, piece in enumerate(pieces, 1):
            base = f"{src.rel}#{locator(p.heading)}"
            seen[base] += 1
            cid = base if seen[base] == 1 else f"{base}-{seen[base]}"
            flags = list(p.flags) + ([f"split:{n}/{len(pieces)}"] if len(pieces) > 1 else [])
            out.append(Chunk(id=cid, index=src.index, kind=kind or src.kind, source_path=src.rel,
                             source_sha=src.sha, text=piece, item_ids=list(p.item_ids), heading_path=p.heading,
                             guide=guide, part_no=part_no, release=release, printed_pages=_fmt(p.printed),
                             pdf_pages=_fmt(p.pdf), url=url, flags=flags))
    return out
