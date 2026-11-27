#!/usr/bin/env python3
"""extract_guide_section -- cut the source text for catalog L3 rows out of an Oracle guide PDF.

Catalog `page` values are PRINTED page numbers, which differ from the PDF page index. This script maps one to
the other, then writes the text of each L3's page range (from its page to the page of the next L3 in the same
document) so a person or a model can draft its L4 flow from it.

    python extract_guide_section.py --task L4B-REC-01 --out ../../scratch/l4_text
    python extract_guide_section.py --catalog ../../data/collected/catalog/rec.yaml --l3 REC-OVR-04 --out DIR

Output: DIR/<task or L3 id>.txt and a JSON summary on stdout (printed and PDF page ranges, size, warnings).
A cache of page texts and the page map is kept in DIR/_cache/ so each PDF is read once.

The printed number of a PDF page is the lone integer in its first or last three lines. The offset between PDF
index and printed number is taken as the most common value in a window around the page, which tolerates front
matter, pages without a number and the odd mis-read. Pages whose printed number cannot be found are estimated
from the nearest mapped page and flagged.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
PDF_DIR = REPO / "data" / "collected" / "source" / "oracle_pdf"
TASKS = REPO / "docs" / "sprints" / "L4_Build_Tasks.yaml"
MAX_TAIL = 12          # pages read when no later L3 bounds the last section
LONG_SLICE = 40        # warn above this many pages
WINDOW = 15


# ---------------------------------------------------------------- page text and map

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


def load_pdf(pdf: Path, cache_dir: Path) -> dict:
    cache = cache_dir / (pdf.stem + ".json")
    if cache.exists() and cache.stat().st_mtime >= pdf.stat().st_mtime:
        return json.loads(cache.read_text(encoding="utf-8"))
    texts = read_pdf_texts(pdf)
    data = {"texts": texts, "printed": build_page_map(texts)}
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data), encoding="utf-8")
    return data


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


# ---------------------------------------------------------------- catalog side

def source_file_for(cat: dict, area: dict, l3: dict) -> str:
    key = l3.get("doc") or area.get("doc")
    refs = cat.get("refs") or {}
    if key and key in refs and refs[key].get("file"):
        return refs[key]["file"]
    return cat["guide"]["source_file"]


def ordered_l3(cat: dict) -> list[dict]:
    rows = []
    for a in cat.get("areas", []):
        for p in a.get("processes", []) or []:
            rows.append({"id": p["id"], "name": p.get("name"), "page": p.get("page"),
                         "file": source_file_for(cat, a, p), "area": a["id"]})
    return rows


def next_section(rows: list[dict], l3id: str) -> dict | None:
    """The next L3 in the same guide by printed page, not by catalog order.

    A later row with an earlier page does not end this section. Two rows that share a printed page
    end at that page, in catalog order.
    """
    pos = next(i for i, r in enumerate(rows) if r["id"] == l3id)
    me = rows[pos]
    start = me.get("page")
    if not isinstance(start, int):
        return None
    best, best_key = None, None
    for i, r in enumerate(rows):
        if i == pos or r.get("file") != me.get("file") or not isinstance(r.get("page"), int):
            continue
        if r["page"] < start or (r["page"] == start and i < pos):
            continue
        key = (r["page"], i)
        if best_key is None or key < best_key:
            best, best_key = r, key
    return best


def bounds(rows: list[dict], l3id: str) -> tuple[int, int | None, list[str]]:
    """Printed start page and end page (inclusive) for an L3, with warnings."""
    warns: list[str] = []
    pos = next(i for i, r in enumerate(rows) if r["id"] == l3id)
    me = rows[pos]
    start = me["page"]
    if not isinstance(start, int):
        raise ValueError(f"{l3id} has no integer page")
    nxt = next_section(rows, l3id)
    if nxt is None:
        warns.append(f"no later L3 in this document; reading {MAX_TAIL} pages")
        return start, None, warns
    return start, nxt["page"], warns


# ---------------------------------------------------------------- extraction

def extract(cat_path: Path, l3_ids: list[str], out_dir: Path, name: str, header: str = "") -> dict:
    cat = yaml.safe_load(cat_path.read_bytes().decode("utf-8"))
    rows = ordered_l3(cat)
    byid = {r["id"]: r for r in rows}
    cache_dir = out_dir / "_cache"
    parts, summary = [], []
    if header:
        parts.append(header)
    all_warns: list[str] = []
    for l3id in l3_ids:
        if l3id not in byid:
            all_warns.append(f"{l3id}: not in catalog")
            continue
        row = byid[l3id]
        warns: list[str] = []
        try:
            start, end, w = bounds(rows, l3id)
        except ValueError as exc:
            all_warns.append(str(exc))
            continue
        warns += w
        pdf = PDF_DIR / row["file"]
        if not pdf.exists():
            warns.append(f"source file missing: {row['file']}")
            summary.append({"id": l3id, "warnings": warns})
            all_warns += [f"{l3id}: {x}" for x in warns]
            continue
        data = load_pdf(pdf, cache_dir)
        printed, texts = data["printed"], data["texts"]
        a, est_a = pdf_index_for(printed, start)
        if end is None:
            b, est_b = (a + MAX_TAIL - 1 if a is not None else None), False
            end_printed = start + MAX_TAIL - 1
        else:
            b, est_b = pdf_index_for(printed, end)
            end_printed = end
        if a is None or b is None:
            warns.append("could not map printed pages to the PDF")
            summary.append({"id": l3id, "warnings": warns})
            all_warns += [f"{l3id}: {x}" for x in warns]
            continue
        if est_a or est_b:
            warns.append("page map estimated for the start or end page; check the text boundaries")
        b = min(b, len(texts) - 1)
        if b < a:
            b = a
        if end is None and printed[b] is not None:
            end_printed = printed[b]
        if b - a + 1 > LONG_SLICE:
            warns.append(f"slice is {b - a + 1} pages; consider splitting this section by hand")
        commons = common_lines(texts)
        parts.append(f"##### L3 {l3id} | {row['name']} | printed pages {start}-{end_printed} | "
                     f"PDF pages {a + 1}-{b + 1} | {row['file']}")
        chars = 0
        for k in range(a, b + 1):
            body = clean_page(texts[k], commons)
            chars += len(body)
            label = printed[k] if printed[k] is not None else "?"
            parts.append(f"=== printed page {label} (PDF page {k + 1}) ===\n{body}")
        summary.append({"id": l3id, "printed": [start, end_printed], "pdf": [a + 1, b + 1], "chars": chars,
                        "warnings": warns})
        all_warns += [f"{l3id}: {x}" for x in warns]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{name}.txt"
    out_file.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    return {"file": str(out_file), "l3": summary, "warnings": all_warns}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Extract guide text for catalog L3 rows by printed page.")
    ap.add_argument("--task", help="task id from L4_Build_Tasks.yaml, for example L4B-REC-01")
    ap.add_argument("--tasks-file", type=Path, default=TASKS)
    ap.add_argument("--catalog", type=Path)
    ap.add_argument("--l3", action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.task:
        tasks = yaml.safe_load(a.tasks_file.read_text(encoding="utf-8"))["tasks"]
        t = next((x for x in tasks if x["id"] == a.task), None)
        if t is None:
            print(json.dumps({"error": f"task {a.task} not found"}))
            return 4
        cat = REPO / t["catalog"]
        ids = [x["id"] for x in t["l3"]]
        header = f"##### TASK {t['id']} | module {t['module']} | area {t['area']} {t.get('area_name') or ''}"
        res = extract(cat, ids, a.out, t["id"], header)
    elif a.catalog and a.l3:
        res = extract(a.catalog, a.l3, a.out, a.l3[0] if len(a.l3) == 1 else a.catalog.stem + "_selection")
    else:
        print(json.dumps({"error": "give --task, or --catalog with --l3"}))
        return 4
    print(json.dumps(res, indent=2, ensure_ascii=False))
    bad = any("missing" in w or "could not" in w or "not in catalog" in w for w in res["warnings"])
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
