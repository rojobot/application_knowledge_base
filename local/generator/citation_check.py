"""Report L4 steps whose cited printed page does not look like the step (a review aid; it changes nothing).

CLAUDE.md: every L4 step cites a printed page of a guide, or a help topic with its release and URL. This report scores
each l4-draft step's name against the text of its printed page and the next one, using IDF-weighted word overlap
(training_step_pages.words). A low score is a prompt for a person to look, not proof of a wrong citation. Reviewed
processes are not checked: a person has checked them. Reads catalogs and the public Oracle guide PDFs only."""
import argparse
import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout import load_yaml  # noqa: E402
from rag.parsers.page_map import build_page_map, pdf_index_for, read_pdf_texts  # noqa: E402
from training_step_pages import words  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PDF_DIR = REPO / "data" / "collected" / "source" / "oracle_pdf"
EVENTS = {"startEvent", "endEvent", "exclusiveGateway", "parallelGateway", "inclusiveGateway"}
DEFAULT_THRESHOLD = 0.34   # provisional; uncalibrated until reviewed processes exist


def idf_weights(texts: list[str]) -> dict[str, float]:
    m = len(texts)
    df: dict[str, int] = {}
    for t in texts:
        for w in set(words(t)):
            df[w] = df.get(w, 0) + 1
    return {w: math.log(1 + m / n) for w, n in df.items()}


def step_score(name: str, page_text: str, idf: dict[str, float]) -> float:
    terms = set(words(name))
    if not terms:
        return 1.0
    default = max(idf.values(), default=1.0)
    total = sum(idf.get(w, default) for w in terms)
    on_page = set(words(page_text))
    return sum(idf.get(w, default) for w in terms if w in on_page) / total


def check_catalog(cat: dict, texts: list[str], printed: list, threshold: float,
                  statuses: tuple = ("l4-draft",)) -> list[dict]:
    idf = idf_weights(texts)
    rows = []
    for area in cat.get("areas") or []:
        for proc in area.get("processes") or []:
            if proc.get("status") not in statuses:
                continue
            for st in proc.get("steps") or []:
                if st.get("type") in EVENTS or "page" not in st or "doc" in st:
                    continue
                row = {"process": proc["id"], "step": st["id"], "page": st["page"]}
                idx, _ = pdf_index_for(printed, int(st["page"]))
                if idx is None or not 0 <= idx < len(texts):
                    rows.append({**row, "score": 0.0, "reason": "printed page not in the guide"})
                    continue
                text = texts[idx] + "\n" + (texts[idx + 1] if idx + 1 < len(texts) else "")
                score = round(step_score(st.get("name", ""), text, idf), 2)
                if score < threshold:
                    rows.append({**row, "score": score, "reason": "low match"})
    return rows


def ref_problems(cat: dict) -> list[dict]:
    cited = {st["ref"] for area in cat.get("areas") or [] for proc in area.get("processes") or []
             for st in proc.get("steps") or [] if "ref" in st}
    rows = []
    for key in sorted(cited):
        ref = (cat.get("refs") or {}).get(key) or {}
        for field in ("release", "url"):
            if not ref.get(field):
                rows.append({"process": "", "step": "", "page": "", "score": "", "reason": f"ref {key} has no {field}"})
    return rows


def not_checked(cat: dict) -> int:
    return sum(1 for area in cat.get("areas") or [] for proc in area.get("processes") or []
               if proc.get("status") == "l4-draft" for st in proc.get("steps") or [] if "doc" in st)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalog", required=True, type=Path)
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    ap.add_argument("--csv", type=Path, help="write the flagged rows here (outside the repository)")
    ap.add_argument("--strict", action="store_true", help="exit 1 when anything is flagged")
    a = ap.parse_args(argv)
    cat = load_yaml(a.catalog)
    pdf = PDF_DIR / cat["guide"]["source_file"]
    if not pdf.is_file():
        print(f"guide PDF not found: {pdf}", file=sys.stderr)
        return 2
    texts = read_pdf_texts(pdf)
    rows = check_catalog(cat, texts, build_page_map(texts), a.threshold) + ref_problems(cat)
    for r in rows:
        print(f"{r['process']}/{r['step']}\tpage {r['page']}\t{r['score']}\t{r['reason']}")
    print(f"{cat['guide']['id']}: {len(rows)} flagged, {not_checked(cat)} doc-cited steps not checked")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["process", "step", "page", "score", "reason"])
            w.writeheader()
            w.writerows(rows)
    return 1 if a.strict and rows else 0


if __name__ == "__main__":
    sys.exit(main())
