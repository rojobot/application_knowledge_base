"""FSCR offerings and functional areas -> Hub catalogs (BACKLOG OCP-02).

The map lives in data/collected/fscr/offering_map.yaml. resolve() gives the Hub catalogs for one FSCR setup task's
offering and functional area, or a gap note when the Hub has no catalog for it yet.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from content_root import CONTENT

REPO = Path(__file__).resolve().parents[2]
MAP_PATH = CONTENT / "fscr" / "offering_map.yaml"


@dataclass(frozen=True)
class Resolution:
    catalogs: tuple[str, ...]
    gap: str = ""


def load_map(path: Path = MAP_PATH) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["offerings"]


def find_offering(offerings: dict, offering: str) -> dict | None:
    """Look an offering up by its code (ORA_GLOBAL_PAYROLL) or its name (Global Payroll), as FSCR files use both."""
    if offering in offerings:
        return offerings[offering]
    return next((entry for entry in offerings.values() if entry["name"] == offering), None)


def resolve(offerings: dict, offering: str, area: str) -> Resolution | None:
    """The Hub catalogs for a functional area of an offering. None: the offering is not in the map."""
    entry = find_offering(offerings, offering)
    if entry is None:
        return None
    override = (entry.get("areas") or {}).get(area)
    if isinstance(override, list):
        return Resolution(tuple(override))
    if isinstance(override, dict):
        return Resolution(tuple(override.get("catalogs") or ()), override.get("gap", ""))
    return Resolution(tuple(entry.get("catalogs") or ()), entry.get("gap", ""))
