"""Published IDs and the retirement record (CLAUDE.md: IDs are frozen; removing an item retires its ID, never reused).

An ID is an area ID, a process ID, or a step ID written <process id>/<step id> (the maps_to form). Step IDs are local
to their process, so the process ID is part of the published step ID."""
from pathlib import Path

from layout import load_yaml

REPO = Path(__file__).resolve().parents[2]
RETIRED = REPO / "data" / "collected" / "retired_ids.yaml"
RETIRED_NAME = "data/collected/retired_ids.yaml"


def catalog_ids(doc: dict) -> set[str]:
    ids = set()
    for area in (doc or {}).get("areas") or []:
        ids.add(area["id"])
        for proc in area.get("processes") or []:
            ids.add(proc["id"])
            ids.update(f"{proc['id']}/{step['id']}" for step in proc.get("steps") or [])
    return ids


def published_ids(catalog_dir: Path) -> set[str]:
    ids = set()
    for path in sorted(Path(catalog_dir).glob("*.yaml")):
        ids |= catalog_ids(load_yaml(path))
    return ids


def retired_ids(path: Path = RETIRED) -> set[str]:
    if not Path(path).is_file():
        return set()
    return set(((load_yaml(Path(path)) or {}).get("retired") or {}).keys())


def missing_ids(previous: set[str], current: set[str], retired: set[str]) -> list[str]:
    """Published IDs that are gone from the current set and not in the retirement record."""
    return sorted(previous - current - retired)


def id_problems(previous: set[str], current: set[str], retired: set[str]) -> list[str]:
    gone = [f"{i}: published before, now missing, and not in {RETIRED_NAME}" for i in missing_ids(previous, current, retired)]
    reused = [f"{i}: retired in {RETIRED_NAME} and must not be reused" for i in current & retired]
    return sorted(gone + reused)
