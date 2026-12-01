"""Which files feed which index. Public: only files a rex export manifest lists. Private: the git-ignored
working-paper folders under data/. A file never feeds the other index."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath

from rag.chunk import SourceFile
from rag.parsers.common import sha256_file

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
PRIVATE_TOPS = frozenset({"answers", "facts", "prefill", "policy", "reviews", "uploads", "uploaded"})
YAML_KINDS = {"roles": "role", "scope": "scope", "fscr": "fscr", "questionnaires": "question",
              "configuration": "config_item"}
PRIVATE_DIRS = {"collected/answers": "answer", "collected/facts": "fact", "collected/prefill": "prefill",
                "collected/policy": "policy", "collected/reviews": "review",
                "collected/questionnaires": "questionnaire", "uploaded": "upload"}
PRIVATE_PARSERS = {".md": "markdown", ".txt": "markdown", ".xlsx": "xlsx", ".xlsm": "xlsx", ".yaml": "yaml",
                   ".yml": "yaml", ".json": "yaml", ".docx": "docx", ".pdf": "upload_pdf"}


class SourceError(RuntimeError):
    pass


def classify_public(rel: str) -> tuple[str, str] | None:
    """(parser, kind) for a path in a rex export, or None to leave it out."""
    p = PurePosixPath(rel)
    top, suffix = p.parts[0], p.suffix.lower()
    if top == "catalog":
        if len(p.parts) == 2 and suffix == ".yaml":
            return "catalog", "l3_process"
        return ("yaml", "reference") if suffix in (".yaml", ".yml") else None
    if top == "pdf":
        return ("guide_pdf", "guide_topic") if suffix == ".pdf" else None
    if top == "output":
        return ("generated_md", "generated_section") if suffix == ".md" else ("artifact", "artifact")
    if suffix == ".md":
        return "markdown", "reference"
    if suffix in (".yaml", ".yml", ".json"):
        return "yaml", YAML_KINDS.get(top if len(p.parts) > 1 else p.stem, "reference")
    return None


def _inside(path: Path, folder: Path) -> bool:
    path, folder = Path(path).resolve(), Path(folder).resolve()
    return path == folder or folder in path.parents


def public_sources(export_root: Path, data_root: Path = DATA) -> list[SourceFile]:
    root = Path(export_root)
    if _inside(root, data_root):
        raise SourceError(f"{root} is inside {data_root}; the public index reads a rex export folder only")
    man = root / "manifest.json"
    if not man.is_file():
        raise SourceError(f"{root} has no manifest.json; build it with local/generator/rex_export.py --out <folder>")
    try:
        files = json.loads(man.read_text(encoding="utf-8"))["files"]
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError) as exc:
        raise SourceError(f"{man} is not a valid export manifest: {exc}") from exc
    if not isinstance(files, list):
        raise SourceError(f"{man}: 'files' is not a list")
    out: list[SourceFile] = []
    for f in files:
        if not isinstance(f, dict) or "path" not in f or "sha256" not in f:
            raise SourceError(f"{man} has an entry without 'path' and 'sha256': {f!r}")
        rel = _check_rel(f["path"], root)
        cls = classify_public(rel)
        if cls:
            out.append(SourceFile("public", root / rel, rel, f["sha256"], *cls))
    return out


def _check_rel(rel, root: Path) -> str:
    if not isinstance(rel, str) or not rel:
        raise SourceError(f"the export manifest has a path that is missing or not text: {rel!r}")
    if "\\" in rel or ":" in rel or rel.startswith("/"):
        raise SourceError(f"the export manifest lists an unsafe path ({rel}); refusing to index it")
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise SourceError(f"the export manifest lists an unsafe path ({rel}); refusing to index it")
    low = [p.lower().rstrip(". ") for p in parts]  # Windows drops trailing dots and spaces
    if any(p in PRIVATE_TOPS or p in ("collected", "uploaded") for p in low):
        raise SourceError(f"the export manifest lists a working paper ({rel}); refusing to index it")
    if low[-1] == ".env" or low[-1].startswith(".env."):
        raise SourceError(f"the export manifest lists an .env file ({rel}); refusing to index it")
    if not _inside(root / rel, root):
        raise SourceError(f"the export manifest lists a path outside the export ({rel}); refusing to index it")
    return rel


def private_parser(suffix: str) -> str | None:
    return PRIVATE_PARSERS.get(suffix.lower())


def private_sources(data_root: Path = DATA) -> list[SourceFile]:
    data_root = Path(data_root)
    out: list[SourceFile] = []
    for sub, kind in PRIVATE_DIRS.items():
        base = data_root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if p.name.lower() == "manifest.json":
                raise SourceError(f"{p} looks like an export manifest; the private index reads working papers only")
            if sub == "collected/questionnaires" and p.parent == base and p.suffix.lower() == ".yaml":
                continue  # tracked question YAML is not a working paper
            parser = private_parser(p.suffix)
            if parser is None:
                continue
            out.append(SourceFile("private", p, p.relative_to(data_root.parent).as_posix(), sha256_file(p),
                                  parser, kind))
    return out
