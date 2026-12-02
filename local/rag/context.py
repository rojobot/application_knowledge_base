"""What parsers need to know from the catalogs: known item IDs, guide metadata, L3 pages and catalog wording."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from rag.parsers.catalog_yaml import doc_file, parse_catalog
from rag.parsers.common import file_code, normalise, sha256_file


# Bump when a parser changes what it emits, so the next normal ingest re-parses every file (no --rebuild needed).
PARSER_VERSION = "3-step-letter-suffix"


@dataclass(frozen=True)
class GuideMeta:
    code: str
    title: str
    part_no: str
    release: str
    url: str


@dataclass
class ParseContext:
    index: str
    cache_dir: Path
    known_ids: set[str] = field(default_factory=set)
    guides: dict[str, GuideMeta] = field(default_factory=dict)                # by PDF file name
    l3_pages: dict[str, list[tuple[int, str]]] = field(default_factory=dict)  # PDF file name -> (printed page, L3)
    catalog_words: dict[str, set[str]] = field(default_factory=dict)          # item ID -> words of its catalog text
    fingerprint: str = ""

    def l3_for_pages(self, filename: str, lo: int, hi: int) -> list[str]:
        return [pid for page, pid in self.l3_pages.get(filename, []) if lo <= page <= hi]

    def words_for(self, item_ids: list[str]) -> set[str]:
        out: set[str] = set()
        for i in item_ids:
            out |= self.catalog_words.get(i, set())
        return out


def _question_ids(path: Path) -> set[str]:
    """IDs of the questions in one tracked questionnaire file (sections > questions > id)."""
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError):
        return set()
    out: set[str] = set()
    for sec in (doc.get("sections") if isinstance(doc, dict) else None) or []:
        for q in (sec.get("questions") if isinstance(sec, dict) else None) or []:
            if isinstance(q, dict) and q.get("id") not in (None, ""):
                out.add(str(q["id"]))
    return out


def build_context(index: str, catalog_dir: Path, cache_dir: Path) -> ParseContext:
    ctx = ParseContext(index, Path(cache_dir))
    fp = hashlib.sha256()
    fp.update(f"parser-version:{PARSER_VERSION}\n".encode("utf-8"))
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        fp.update(f"{path.name}:{sha256_file(path)}\n".encode("utf-8"))
        try:
            cat = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue  # ingest reports the broken file when it tries to parse it
        if not isinstance(cat, dict) or "areas" not in cat:
            continue
        g = cat.get("guide") or {}
        if g.get("id"):
            ctx.known_ids.add(str(g["id"]))
        if g.get("source_file"):
            ctx.guides[g["source_file"]] = GuideMeta(
                file_code(g["source_file"]), str(g.get("title") or g.get("name", "")),
                str(g.get("source_part_no", "")), str(g.get("source_release", "")), str(g.get("source_doc", "")))
        for ref in (cat.get("refs") or {}).values():
            if isinstance(ref, dict) and ref.get("file"):
                ctx.guides.setdefault(ref["file"], GuideMeta(
                    file_code(ref["file"]), str(ref.get("title", "")), str(ref.get("part_no", "")),
                    str(ref.get("release", "")), str(ref.get("url", ""))))
        for area in cat.get("areas") or []:
            if area.get("id"):
                ctx.known_ids.add(str(area["id"]))
            for proc in area.get("processes") or []:
                pid = proc.get("id")
                if not pid:
                    continue
                ctx.known_ids.add(pid)
                ctx.known_ids.update(f"{pid}/{s['id']}" for s in proc.get("steps") or [] if s.get("id"))
                if str(proc.get("page", "")).isdigit():
                    ctx.l3_pages.setdefault(doc_file(cat, area, proc), []).append((int(proc["page"]), pid))
        for c in parse_catalog(cat, path.name, "", index):
            if c.kind == "l4_step":
                continue  # restates the flow chunk with structure words; it must not widen the repeat check
            words = set(normalise(c.text).split())
            for item in c.item_ids:
                ctx.catalog_words.setdefault(item, set()).update(words)
    # Tracked top-level question files sit beside the catalog folder (data/collected/ or an export root); rendered
    # editions, sub-folders and working papers are not read.
    for path in sorted((Path(catalog_dir).parent / "questionnaires").glob("*.yaml")):
        fp.update(f"questionnaire:{path.name}:{sha256_file(path)}\n".encode("utf-8"))
        ctx.known_ids |= _question_ids(path)
    ctx.fingerprint = fp.hexdigest()
    return ctx
