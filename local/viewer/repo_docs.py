"""Which repository documents and guide PDFs the static site publishes (one definition for the export and the site build).

A catalog `url:` that is not http(s) and names docs/<name>.md is a repository document: export_static copies it into the
site and rex export copies it to docs/<name>. Imports only the standard library and yaml."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_DOC = re.compile(r"docs/[\w.-]+\.md")


def _urls(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "url" and isinstance(value, str):
                yield value
            else:
                yield from _urls(value)
    elif isinstance(node, list):
        for item in node:
            yield from _urls(item)


def published_docs(catalog_dir: Path) -> list:
    """Sorted docs/<name>.md paths that any catalog under catalog_dir cites as a source url."""
    found = set()
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        for url in _urls(yaml.safe_load(path.read_text(encoding="utf-8")) or {}):
            rel = url.replace("\\", "/").lstrip("/")
            if REPO_DOC.fullmatch(rel):
                found.add(rel)
    return sorted(found)


GUIDE_PDF = re.compile(r"[\w.-]+\.pdf")


def guide_file(entry: dict) -> str:
    """The guide PDF name a catalog `guide` or `refs` entry cites (catalog_index._source and published_guide_pdfs share it)."""
    return entry.get("file") or entry.get("source_file") or ""


def published_guide_pdfs(catalog_dir: Path, pdf_dir: Path) -> list:
    """Sorted names of the Oracle guide PDFs the Hub publishes: each catalog's main guide and refs that name a PDF
    found directly in pdf_dir (catalog_index._source links only those)."""
    found = set()
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        entries = [doc.get("guide") or {}] + list((doc.get("refs") or {}).values())
        for entry in entries:
            name = guide_file(entry) if isinstance(entry, dict) else ""
            if GUIDE_PDF.fullmatch(name) and (Path(pdf_dir) / name).is_file():
                found.add(name)
    return sorted(found)
