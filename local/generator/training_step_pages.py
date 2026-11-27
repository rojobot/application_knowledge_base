#!/usr/bin/env python3
"""Find the page of a step guide that each catalog step came from.

    python local/generator/training_step_pages.py            write data/collected/reference/training_step_pages.json
    python local/generator/training_step_pages.py --show C2C-BIL-08      print the match for one process, write nothing

A catalog flow drafted from an Oracle Navigator step guide has one step for several guide pages (the guide shows one click per
page). This script reads the text layer of the guide PDFs in dist/web/output/by_application/<APP>/<PILLAR>/<MODULE>/Training/<process>/
and places each step on a page: the steps keep their order, and each step takes the page whose words match it best (rarer
words count more). The result is a best guess, so a step with a weak match gets no page and links to the whole guide.
Guides without a text layer (scanned images) are skipped.

The viewers read the result to open the guide at the right page. The catalog is not changed.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

import layout

REPO = Path(__file__).resolve().parents[2]
CATALOGS = REPO / "data" / "collected" / "catalog"
OUTPUT = layout.OUTPUT / "by_application"
RESULT = REPO / "data" / "collected" / "reference" / "training_step_pages.json"
GUIDE_TITLE = "Oracle Navigator step guide"
MIN_SCORE = 0.18       # below this a step gets no page
MIN_TEXT_PAGES = 0.6   # share of pages that must have text, or the PDF is treated as scanned
STOP = set("the and for with that this from into then your you are will can click select enter and/or when each all any use "
           "page step new one two not has have been also but its their there which where these those may must should would "
           "next back same only more than other such per".split())


def words(text: str) -> list:
    return [w for w in re.findall(r"[a-z][a-z0-9]{2,}", text.lower()) if w not in STOP]


def page_texts(pdf: Path) -> list:
    from pypdf import PdfReader
    pages = []
    # The extended-length prefix lets Windows open the long file names the step guides have.
    path = "\\\\?\\" + str(pdf.resolve()) if sys.platform == "win32" else str(pdf)
    with open(path, "rb") as handle:
        reader = PdfReader(handle)
        pages = _read_pages(reader)
    return pages


def _read_pages(reader) -> list:
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return pages


def clean_pages(pages: list) -> list:
    """Drop lines that repeat on most pages (the guide title, the copyright footer, the page counter)."""
    lines = Counter(line.strip() for text in pages for line in set(text.splitlines()) if line.strip())
    common = {line for line, n in lines.items() if n >= max(3, len(pages) * 0.5)}
    out = []
    for text in pages:
        kept = [line for line in text.splitlines() if line.strip() and line.strip() not in common
                and not re.fullmatch(r"\d+\s*/\s*\d+", line.strip()) and "Copyright" not in line]
        out.append(" ".join(kept))
    return out


def align(steps: list, pages: list) -> list:
    """For each step, (page number, score) with page numbers non-decreasing; page 0 means no page."""
    n, m = len(steps), len(pages)
    token_pages = [set(words(p)) for p in pages]
    df = Counter(t for tokens in token_pages for t in tokens)
    idf = {t: math.log(1 + m / c) for t, c in df.items()}
    scores = []
    for step in steps:
        wanted = set(words(step)) & set(idf) | set()
        all_words = set(words(step))
        total = sum(idf.get(t, math.log(1 + m)) for t in all_words) or 1.0
        scores.append([sum(idf[t] for t in all_words & tokens) / total for tokens in token_pages])
    # best[i][j]: best total for steps 0..i with step i on page j and the pages never going backwards
    best = [[0.0] * m for _ in range(n)]
    back = [[0] * m for _ in range(n)]
    for i in range(n):
        running, arg = -1.0, 0
        for j in range(m):
            prev = best[i - 1][j] if i else 0.0
            if i:
                if prev > running:
                    running, arg = prev, j
                base = running
                back[i][j] = arg
            else:
                base = 0.0
            best[i][j] = base + scores[i][j]
    j = max(range(m), key=lambda k: best[n - 1][k])
    result = [None] * n
    for i in range(n - 1, -1, -1):
        result[i] = (j + 1, scores[i][j])
        j = back[i][j]
    return result


def load_steps() -> dict:
    """{process ID: [(step ID, name)]} for the task steps that cite an Oracle Navigator step guide."""
    found = {}
    for path in sorted(CATALOGS.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        refs = doc.get("refs") or {}
        guide_refs = {k for k, v in refs.items() if str((v or {}).get("title", "")).startswith(GUIDE_TITLE)}
        if not guide_refs:
            continue
        for area in doc.get("areas") or []:
            for proc in area.get("processes") or []:
                # Events and gateways are not guide pages; only task steps are placed.
                steps = [(s["id"], s.get("name") or "") for s in proc.get("steps") or []
                         if s.get("ref") in guide_refs and str(s.get("type", "")).endswith("Task")]
                if steps:
                    found[proc["id"]] = steps
    return found


def training_pdfs() -> dict:
    found = {}
    for pdf in sorted(OUTPUT.glob("*/*/*/Training/*/*.pdf")):
        found.setdefault(pdf.parent.name, []).append(pdf)
    return found


def match(pid: str, steps: list, pdfs: list):
    best = None
    for pdf in pdfs:
        try:
            pages = page_texts(pdf)
        except Exception as exc:
            print(f"skipped {pdf.name}: {exc}", file=sys.stderr)
            continue
        if not pages or sum(1 for p in pages if len(p.strip()) > 20) < MIN_TEXT_PAGES * len(pages):
            continue
        aligned = align([name for _, name in steps], clean_pages(pages))
        total = sum(score for _, score in aligned)
        if best is None or total > best[0]:
            best = (total, pdf, aligned)
    if best is None:
        return None
    _, pdf, aligned = best
    return {"file": pdf.name,
            "steps": {sid: {"page": page, "score": round(score, 2)} for (sid, _), (page, score) in zip(steps, aligned)
                      if score >= MIN_SCORE}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show", help="print the match for one process ID and write nothing")
    args = ap.parse_args(argv)
    steps_by_process = load_steps()
    pdfs_by_process = training_pdfs()
    if args.show:
        pid = args.show
        steps = steps_by_process.get(pid)
        if not steps or pid not in pdfs_by_process:
            print("no step-guide steps or no training PDF for", pid)
            return 1
        found = match(pid, steps, pdfs_by_process[pid])
        print(json.dumps(found, indent=1) if found else "no text layer")
        for sid, name in steps:
            hit = (found or {}).get("steps", {}).get(sid)
            print(f"{sid:>4}  p.{hit['page'] if hit else '-':>3}  {hit['score'] if hit else '':>5}  {name[:90]}")
        return 0
    result, skipped = {}, []
    for pid, steps in steps_by_process.items():
        if pid not in pdfs_by_process:
            continue
        found = match(pid, steps, pdfs_by_process[pid])
        if found and found["steps"]:
            result[pid] = found
        else:
            skipped.append(pid)
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    placed = sum(len(v["steps"]) for v in result.values())
    total = sum(len(steps_by_process[p]) for p in result) + sum(len(steps_by_process[p]) for p in skipped)
    print(f"{len(result)} processes, {placed} of {total} steps placed on a guide page; "
          f"{len(skipped)} processes skipped (no text layer or no match); wrote {RESULT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
