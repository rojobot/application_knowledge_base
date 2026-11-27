"""Where BPH reads REX content: BPH_CONTENT, else content/ (a synced REX export), else data/collected (before the split)."""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def resolve(env: dict | None = None, repo: Path = REPO) -> Path:
    env = os.environ if env is None else env
    if env.get("BPH_CONTENT"):
        return Path(env["BPH_CONTENT"])
    synced = repo / "content"
    if (synced / "manifest.json").is_file():
        return synced
    return repo / "data" / "collected"


CONTENT = resolve()


def is_export(content: Path | None = None) -> bool:
    """True when content is a REX export (rex_export.py writes manifest.json), not REX's own data/collected."""
    return ((CONTENT if content is None else content) / "manifest.json").is_file()


def docs_root(content: Path | None = None, repo: Path = REPO) -> Path:
    """Where the docs the Hub publishes are read: <export>/docs when content is a REX export (rex_export copies each doc a
    catalog cites there), else the repository's docs/ (REX)."""
    content = CONTENT if content is None else content
    return content / "docs" if is_export(content) else repo / "docs"
