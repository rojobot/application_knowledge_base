"""Oracle guide PDFs: split on the bookmarks, cite printed pages, link L3 processes by page. Also uploaded PDFs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import GuideMeta, ParseContext
from rag.parsers.common import Part, file_code, finalise, ids_in_text, is_placeholder, merge_small, normalise
from rag.parsers.page_map import clean_page, common_lines, load_pdf_cached

FRONT_MATTER = frozenset({"title and copyright information", "title and copyright", "copyright", "get help",
                          "preface", "contents", "about this guide"})
WINDOW_PAGES = 3
LIST_MARK = re.compile(r"^([\u2022\u2013*-]|\d+[.)])\s")
SENTENCE_END = (".", ":", ";", "?", "!")

__all__ = ["OutlineItem", "Topic", "read_outline", "drop_front_matter", "topic_texts", "page_windows", "rejoin",
           "guide_meta", "build_chunks", "parse", "parse_upload", "clean_page", "common_lines"]


@dataclass
class OutlineItem:
    level: int
    title: str
    pdf_page: int  # 1-based


@dataclass
class Topic:
    path: str
    text: str
    start: int  # first PDF page, 1-based
    end: int    # last PDF page, 1-based
    flags: list[str] = field(default_factory=list)


def read_outline(reader) -> list[OutlineItem]:
    out: list[OutlineItem] = []

    def walk(items, depth):
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1)
                continue
            page = reader.get_destination_page_number(it)
            if page is None or page < 0:
                continue
            out.append(OutlineItem(depth, (it.title or "").strip(), page + 1))

    walk(reader.outline, 0)
    return out


def _is_front_matter(title: str) -> bool:
    """Exact title match, ignoring case, spacing and trailing punctuation; "Preface Rules" is body text."""
    return re.sub(r"\s+", " ", title).strip().rstrip(".:;,!? ").lower() in FRONT_MATTER


def drop_front_matter(items: list[OutlineItem]) -> list[OutlineItem]:
    out: list[OutlineItem] = []
    skip: int | None = None
    for it in items:
        if skip is not None and it.level > skip:
            continue
        skip = None
        if _is_front_matter(it.title):
            skip = it.level
            continue
        out.append(it)
    return out


def _find(title: str, text: str):
    """The title on a line of its own (it may wrap); case-sensitive, as the bookmarks match the printed headings."""
    words = re.findall(r"\w+", title)
    if not words:
        return None
    return re.search(r"(?m)^[^\w\n]*" + r"\W+".join(map(re.escape, words)) + r"[^\w\n]*$", text)


def topic_texts(items: list[OutlineItem], clean: list[str]) -> list[Topic]:
    """Each bookmark's own text: from its title to the next bookmark at any level."""
    n = len(clean)
    topics: list[Topic] = []
    stack: list[OutlineItem] = []
    for i, it in enumerate(items):
        if not 1 <= it.pdf_page <= n:
            continue
        stack = [s for s in stack if s.level < it.level] + [it]
        nxt = items[i + 1] if i + 1 < len(items) else None
        start = it.pdf_page
        end = n if nxt is None else min(n, max(nxt.pdf_page, start))
        flags: list[str] = []
        first = clean[start - 1]
        m = _find(it.title, first)
        if m:
            first = first[m.end():]
        else:
            flags.append("start:page")
        texts = [first] + clean[start:end]
        used_end = end
        if nxt is not None:
            m2 = _find(nxt.title, texts[-1])
            if m2:
                texts[-1] = texts[-1][:m2.start()]
                if end > start and not texts[-1].strip():
                    texts.pop()
                    used_end = end - 1
            elif end > start:
                texts.pop()
                used_end = end - 1
            else:
                flags.append("end:page")
        topics.append(Topic(" > ".join(s.title for s in stack), "\n".join(texts), start, used_end, flags))
    return topics


def page_windows(clean: list[str], size: int = WINDOW_PAGES) -> list[Topic]:
    out: list[Topic] = []
    for s in range(1, len(clean) + 1, size):
        e = min(len(clean), s + size - 1)
        out.append(Topic(f"Pages {s}-{e}", "\n".join(clean[s - 1:e]), s, e, ["structure:pages"]))
    return out


def rejoin(text: str) -> str:
    """Rejoin wrapped lines and hyphenated words (hyphen kept); keep list items and sentence ends on their own lines."""
    # ragged-right text: a hyphen at a line end is usually a real hyphen, so keep it and drop only the newline
    text = re.sub(r"([a-z])-\n([a-z])", r"\1-\2", text)
    out: list[str] = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            if out and out[-1]:
                out.append("")
            continue
        if out and out[-1] and not LIST_MARK.match(s) and not out[-1].endswith(SENTENCE_END):
            out[-1] += " " + s
        else:
            out.append(s)
    return "\n".join(out).strip()


def guide_meta(filename: str, ctx: ParseContext, texts: list[str]) -> GuideMeta:
    """Metadata from the catalogs; otherwise from the file name and the part number on the first pages."""
    if filename in ctx.guides:
        return ctx.guides[filename]
    stem = filename.rsplit(".", 1)[0]
    rel = re.search(r"_(\d{2}[a-dA-D])_", filename)
    part = re.search(r"\b(G\d{5}-\d{2})\b", "\n".join(texts[:4]))
    title = stem.split("_")[-1].replace("-", " ").capitalize()
    return GuideMeta(file_code(filename), title, part.group(1) if part else "", rel.group(1).upper() if rel else "", "")


def build_chunks(src: SourceFile, ctx: ParseContext, items: list[OutlineItem], texts: list[str],
                 printed: list[int | None], meta: GuideMeta, *, link_catalog: bool = True,
                 cite_printed: bool = True) -> list[Chunk]:
    commons = common_lines(texts)
    clean = [clean_page(t, commons) for t in texts]
    items = drop_front_matter(items)
    topics = topic_texts(items, clean) if items else page_windows(clean)
    parts: list[Part] = []
    for t in topics:
        body = rejoin(t.text)
        if is_placeholder(body):
            continue
        flags = list(t.flags)
        ids = ids_in_text(body, ctx.known_ids)
        span = None
        if cite_printed:
            lo, hi = printed[t.start - 1], printed[t.end - 1]
            if lo is None or hi is None:
                flags.append("page_map:failed")
            else:
                span = (lo, hi)
                if link_catalog:
                    ids = list(dict.fromkeys(ctx.l3_for_pages(src.path.name, lo, hi) + ids))
        root = t.path.split(" > ", 1)[0]
        same_root = normalise(root) == normalise(meta.title)
        heading = f"{meta.title} > {t.path}" if meta.title and not same_root else t.path
        parts.append(Part(heading, body, ids, flags, span, (t.start, t.end)))
    return finalise(merge_small(parts), src, guide=meta.code, part_no=meta.part_no, release=meta.release,
                    url=meta.url)


def parse(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    from pypdf import PdfReader
    data = load_pdf_cached(src.path, src.sha, ctx.cache_dir)
    items = read_outline(PdfReader(str(src.path)))
    meta = guide_meta(src.path.name, ctx, data["texts"])
    return build_chunks(src, ctx, items, data["texts"], data["printed"], meta), []


def parse_upload(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    """Uploaded PDFs: page windows, no outline, no catalog links by page, no printed-page citation."""
    data = load_pdf_cached(src.path, src.sha, ctx.cache_dir)
    meta = GuideMeta("", src.path.stem, "", "", "")
    return build_chunks(src, ctx, [], data["texts"], data["printed"], meta, link_catalog=False,
                        cite_printed=False), []
