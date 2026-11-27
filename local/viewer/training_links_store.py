"""Training links (videos and tutorials) by module, read from data/collected/reference/training_links.yaml.

Shared by the full viewer and the static export so both list the same links with a module's training files.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

import yaml

_CACHE: dict = {"key": None, "by_module": {}}


def links_for(module_id: str, reference_dir: Path) -> list:
    """Link entries shaped like training file entries, so the pages list them together: type "link", the address in `url`,
    and no `path` (there is no file to open). Re-read when the YAML file changes."""
    path = reference_dir / "training_links.yaml"
    try:
        key = (str(path), path.stat().st_mtime)
    except OSError:
        return []
    if _CACHE["key"] != key:
        by_module: dict = {}
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            doc = {}
        for item in doc.get("links") or []:
            url = str(item.get("url") or "")
            if not re.match(r"^https?://", url) or not item.get("module"):
                continue
            by_module.setdefault(str(item["module"]), []).append({
                "title": str(item.get("title") or urlparse(url).netloc), "type": "link", "url": url, "size": 0,
                "size_label": urlparse(url).netloc, "path": ""})
        _CACHE["key"], _CACHE["by_module"] = key, by_module
    return [dict(entry) for entry in _CACHE["by_module"].get(module_id, [])]
