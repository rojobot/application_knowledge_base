"""Printed-to-PDF page map for Oracle guide PDFs, shared by extract_guide_section and the vector index.

The printed number of a PDF page is the lone integer in its first or last three lines. The offset between PDF index
and printed number is taken as the most common value in a window around the page, which tolerates front matter,
pages without a number and the odd mis-read.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

WINDOW = 15


def read_pdf_texts(pdf: Path) -> list[str]:
    from pypdf import PdfReader
    return [(p.extract_text() or "") for p in PdfReader(str(pdf)).pages]


def printed_candidates(text: str) -> list[int]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    edge = lines[:3] + lines[-3:]
    return [int(x) for x in edge if re.fullmatch(r"\d{1,4}", x)]


def build_page_map(texts: list[str]) -> list[int | None]:
    cands = [printed_candidates(t) for t in texts]
    offs = [[i + 1 - c for c in cs] for i, cs in enumerate(cands)]
    out: list[int | None] = []
    for i in range(len(texts)):
        window = collections.Counter()
        for j in range(max(0, i - WINDOW), min(len(texts), i + WINDOW + 1)):
            window.update(offs[j])
        if not window:
            out.append(None)
            continue
        best = window.most_common(1)[0][0]
        out.append(i + 1 - best if best in offs[i] else None)
    return out


def pdf_index_for(printed: list[int | None], page: int) -> tuple[int | None, bool]:
    """PDF page index (0-based) for a printed page. Second value: True when estimated."""
    for i, p in enumerate(printed):
        if p == page:
            return i, False
    known = [(i, p) for i, p in enumerate(printed) if p is not None]
    if not known:
        return None, True
    i, p = min(known, key=lambda kp: abs(kp[1] - page))
    est = i + (page - p)
    return (est if 0 <= est < len(printed) else None), True


def common_lines(texts: list[str]) -> set[str]:
    """Short lines that repeat on many pages are running headers and footers."""
    n = len(texts)
    if n < 6:
        return set()
    cnt = collections.Counter()
    for t in texts:
        cnt.update({ln.strip() for ln in t.splitlines() if ln.strip() and len(ln.strip()) < 100})
    return {ln for ln, c in cnt.items() if c > max(5, 0.3 * n)}


def clean_page(text: str, commons: set[str]) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip() and ln.strip() not in commons]
    # the page number is the first or last remaining line; lone numbers elsewhere belong to the body
    if lines and re.fullmatch(r"\d{1,4}", lines[-1].strip()):
        lines = lines[:-1]
    elif lines and re.fullmatch(r"\d{1,4}", lines[0].strip()):
        lines = lines[1:]
    return "\n".join(ln.rstrip() for ln in lines).strip()


def load_pdf_cached(pdf: Path, sha: str, cache_dir: Path) -> dict:
    """Page texts and printed map for a PDF, cached as <cache_dir>/<sha>.json so each file is read once."""
    cache = Path(cache_dir) / f"{sha}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    texts = read_pdf_texts(pdf)
    data = {"texts": texts, "printed": build_page_map(texts)}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data), encoding="utf-8")
    return data
