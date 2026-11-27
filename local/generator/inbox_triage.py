"""Triage data/uploaded/inbox/: classify each file against the collected sources.

Read-only. Prints one row per inbox file with a verdict:

  LOGGED     already decided in data/uploaded/inbox_log.yaml (shows the decision)
  DUPLICATE  byte-identical to a file in data/collected/source/oracle_pdf/
  REVISION   same guide as a collected PDF (file name or part-number stem) but different bytes
  NEW-PDF    a PDF that matches nothing collected
  OTHER      not a PDF (checklists, spreadsheets, images)

For REVISION it also counts the catalogs that cite the collected copy's part number,
because replacing that file can move the printed pages every one of them cites.

Usage (from the repo root):  python local/generator/inbox_triage.py
"""
from __future__ import annotations

import hashlib
import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
INBOX = REPO / "data" / "uploaded" / "inbox"
LOG = REPO / "data" / "uploaded" / "inbox_log.yaml"
SRC = REPO / "data" / "collected" / "source" / "oracle_pdf"
CATALOGS = REPO / "data" / "collected" / "catalog"

PART_RE = re.compile(r"\b([EFG]\d{5})-(\d{2})\b")
REL_RE = re.compile(r"\b(2\d[A-D])\b")


@lru_cache(maxsize=None)
def sha16(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


@lru_cache(maxsize=None)
def pdf_ident(p: Path) -> tuple[str, str, int]:
    """(part number, release, pages) read from the first pages; blanks if unreadable."""
    try:
        import pypdf

        r = pypdf.PdfReader(str(p))
        text = " ".join((r.pages[i].extract_text() or "") for i in range(min(3, len(r.pages))))
        part = PART_RE.search(text)
        rel = REL_RE.search(text)
        return (part.group(0) if part else "", rel.group(1) if rel else "unversioned", len(r.pages))
    except Exception as exc:  # noqa: BLE001 - report, never stop the triage
        return ("", f"unreadable: {exc.__class__.__name__}", 0)


def guide_stem(name: str) -> str:
    """'oaext_26d_configuring-x.pdf' and 'configuring-x.pdf' both give 'configuring-x'."""
    stem = Path(name).stem.lower()
    return re.sub(r"^[a-z]{4,6}_(?:\d\d[a-d]_|unversioned_)?", "", stem)


def catalogs_citing(part: str) -> list[str]:
    if not part:
        return []
    return sorted(c.stem for c in CATALOGS.glob("*.yaml") if part in c.read_text(encoding="utf-8"))


def main() -> int:
    if not INBOX.is_dir():
        print(f"No inbox at {INBOX}")
        return 1
    log = {}
    if LOG.exists():
        log = {e["file"]: e for e in (yaml.safe_load(LOG.read_text(encoding="utf-8")) or [])}

    pdfs = sorted(SRC.glob("*.pdf"))
    by_stem: dict[str, list[Path]] = {}
    by_size: dict[int, list[Path]] = {}
    for c in pdfs:
        by_stem.setdefault(guide_stem(c.name), []).append(c)
        by_size.setdefault(c.stat().st_size, []).append(c)

    files = sorted(f for f in INBOX.iterdir() if f.is_file() and f.name != ".keep")
    if not files:
        print("Inbox is empty.")
        return 0
    for f in files:
        digest = sha16(f)
        entry = log.get(f.name)
        if entry and entry.get("sha16") == digest:
            print(f"LOGGED     {f.name}  [{entry.get('decision')}] {entry.get('note', '')}")
            continue
        if f.suffix.lower() != ".pdf":
            print(f"OTHER      {f.name}  ({f.stat().st_size:,} bytes, sha16 {digest})")
            continue
        twin = next((c for c in by_size.get(f.stat().st_size, []) if sha16(c) == digest), None)
        if twin:
            print(f"DUPLICATE  {f.name}  = {twin.name}  (sha16 {digest})")
            continue
        part, rel, pages = pdf_ident(f)
        same = list(by_stem.get(guide_stem(f.name), []))
        ident = f"{part or 'no part no.'}, {rel}, {pages} pages, sha16 {digest}"
        if same:
            print(f"REVISION   {f.name}  ({ident})")
            for c in same:
                cpart, crel, cpages = pdf_ident(c)
                cites = catalogs_citing(cpart)
                print(f"             vs {c.name} ({cpart}, {crel}, {cpages} pages); "
                      f"cited by {len(cites)} catalog(s)")
        else:
            print(f"NEW-PDF    {f.name}  ({ident})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
