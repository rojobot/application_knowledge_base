#!/usr/bin/env python3
"""Collect the training links (videos and tutorials) that the Oracle guide PDFs point to, by module.

    python local/generator/training_links.py            update data/collected/reference/training_links.yaml
    python local/generator/training_links.py --dry-run  print what would be written

The viewers show these links with the module's other training. Each entry is attached to the module whose source guide
contains the link, and records the guide file and page it was found on. Guides repeat the general Oracle University pointer
(oracle.com/education) in every preface; that is not module training and is left out.

The file also holds entries added by hand (`kind: manual`). This script replaces only the `kind: extracted` entries and
keeps the others, so a link can be added or corrected in the file without being lost on the next run.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

REPO = Path(__file__).resolve().parents[2]
COLLECTED = REPO / "data" / "collected"
RESULT = COLLECTED / "reference" / "training_links.yaml"
HEADER = (
    "# Training links by module. Hand-edit `kind: manual` entries; `kind: extracted` entries are rewritten by\n"
    "# local/generator/training_links.py from the link annotations in the Oracle guide PDFs.\n"
    "# Each entry: module, title, url, kind, source (guide file and page).\n"
)


def is_training(url: str) -> bool:
    p = urlparse(url)
    host, path = p.netloc.lower(), p.path
    if host in ("videohub.oracle.com", "youtu.be", "www.youtube.com", "youtube.com"):
        return True
    if host == "education.oracle.com":
        return path not in ("", "/")
    if host == "www.oracle.com" and path.startswith("/webfolder/technetwork/tutorials"):
        return True
    return False


def title_for(url: str) -> str:
    p = urlparse(url)
    host, parts = p.netloc.lower(), [unquote(x) for x in p.path.split("/") if x]
    if host == "videohub.oracle.com":
        if len(parts) >= 2 and parts[0] == "media":
            name = parts[1].replace("+", " ")
            # Some links carry only the video's ID (media/t/1_abc123), not its name.
            return "Oracle video (Oracle Video Hub)" if len(name) < 4 or re.fullmatch(r"\d_\w+", name) else name + " (Oracle video)"
        return "Oracle video playlist"
    if host in ("youtu.be", "www.youtube.com", "youtube.com"):
        return f"YouTube video {parts[0] if parts else ''}".strip()
    if host == "www.oracle.com" and "readiness" in parts:
        product = (re.search(r"product=([^&]+)", p.query) or [None, ""])[1]
        return "Oracle Cloud Readiness: " + (product.replace("-", " ") or "release training")
    if host == "www.oracle.com" and "wn" in parts:
        after = lambda key: parts[parts.index(key) + 1] if key in parts and parts.index(key) + 1 < len(parts) else ""
        return f"What's new in {after('releases')} ({after('wn')}) (Oracle tutorial)".replace("  ", " ")
    if host == "www.oracle.com" and parts:
        # .../tutorials/obe/fusionapps/HCM/JWT_API_Authentication_OBE/html/index.html -> the folder before html/
        folder = next((x for x in reversed(parts[:-1]) if x.lower() not in ("html", "index.html", "releases", "wn")), parts[-1])
        return re.sub(r"[_-]+", " ", folder).strip() + " (Oracle tutorial)"
    return host + " training"


def guide_modules() -> dict:
    """{source PDF file name: module ID} from discovery_sources.yaml and the catalogs."""
    sources = yaml.safe_load((COLLECTED / "discovery_sources.yaml").read_text(encoding="utf-8")) or {}
    found = {}
    for app in (sources.get("applications") or {}).values():
        for module in (app.get("modules") or {}).values():
            catalog = module.get("catalog")
            if not catalog:
                continue
            try:
                doc = yaml.safe_load((COLLECTED / catalog).read_text(encoding="utf-8")) or {}
            except OSError:
                continue
            module_id = (doc.get("guide") or {}).get("id")
            if not module_id:
                continue
            for material in module.get("materials") or []:
                local = material.get("local_path") or ""
                if local.lower().endswith(".pdf"):
                    found.setdefault(Path(local).name, module_id)
    return found


def extract_links(pdf: Path) -> list:
    from pypdf import PdfReader
    links = []
    path = "\\\\?\\" + str(pdf.resolve()) if sys.platform == "win32" else str(pdf)
    with open(path, "rb") as handle:
        for number, page in enumerate(PdfReader(handle).pages, 1):
            for ref in page.get("/Annots") or []:
                try:
                    action = ref.get_object().get("/A")
                    uri = action.get_object().get("/URI") if action else None
                except Exception:
                    continue
                if uri and str(uri).startswith("http"):
                    links.append((number, str(uri)))
    return links


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    modules = guide_modules()
    entries, seen = [], set()
    for name, module_id in sorted(modules.items()):
        pdf = COLLECTED / "source" / "oracle_pdf" / name
        if not pdf.is_file():
            continue
        try:
            links = extract_links(pdf)
        except Exception as exc:
            print(f"skipped {name}: {exc}", file=sys.stderr)
            continue
        for page, url in links:
            clean = url.split("#", 1)[0]
            if not is_training(clean) or (module_id, clean) in seen:
                continue
            seen.add((module_id, clean))
            entries.append({"module": module_id, "title": title_for(clean), "url": clean, "kind": "extracted",
                            "source": f"{name}, p. {page}"})
    keep = []
    if RESULT.is_file():
        old = yaml.safe_load(RESULT.read_text(encoding="utf-8")) or {}
        keep = [e for e in old.get("links") or [] if e.get("kind") == "manual"]
    merged = sorted(keep + entries, key=lambda e: (e["module"], e["title"].casefold(), e["url"]))
    per_module = defaultdict(int)
    for e in merged:
        per_module[e["module"]] += 1
    print(f"{len(entries)} extracted links in {len(set(e['module'] for e in entries))} modules; {len(keep)} manual kept")
    if args.dry_run:
        for module, n in sorted(per_module.items()):
            print(f"  {module}: {n}")
        return 0
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(HEADER + yaml.safe_dump({"links": merged}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    print("wrote", RESULT.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
