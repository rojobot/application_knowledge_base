"""Workspace layout: where the generator, viewer, collected data, uploads and output live.

REPO/local      application files for the laptop version (generator, viewer, prefill, tests)
REPO/server     application files for the future server version
REPO/data       collected/ (catalogs, source, questionnaires, answers, ...) and uploaded/
REPO/dist/web/output     by_application/<APP>/<PILLAR>/<MODULE>/ files; ArchiMate in archimate/<APP>_<PILLAR>_<MODULE>_archimate.xml
Config paths in data/collected/discovery.yaml are relative to data/collected.
"""
import os
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]


def _data_root() -> Path:
    """Where the content is: BPH_CONTENT, else content/ when it holds manifest.json (the REX export synced into BPH), else
    data/collected (REX). This file is shared with the Hub (BPH), so it mirrors local/viewer/content_root.py rather than
    importing it."""
    if os.environ.get("BPH_CONTENT"):
        return Path(os.environ["BPH_CONTENT"])
    synced = REPO / "content"
    if (synced / "manifest.json").is_file():
        return synced
    return REPO / "data" / "collected"


COLLECTED = _data_root()
if (COLLECTED / "manifest.json").is_file():   # content_root.is_export: a REX export, not data/collected
    # A content export (BPH): the outputs are in its output/ folder. Uploads are working papers and never leave REX, so
    # UPLOADED names a folder the export never holds and nothing creates; its readers find nothing.
    OUTPUT = COLLECTED / "output"
    UPLOADED = COLLECTED / "uploaded"
else:
    UPLOADED = COLLECTED.parent / "uploaded"     # REX: data/uploaded, beside data/collected
    # Source checkout writes under dist/web/output. The laptop package built by local/build_dist.py
    # is rooted at dist/ and keeps its own output folder beside local/ and data/.
    OUTPUT = REPO / "dist" / "web" / "output" if ((REPO / "dist" / "web").exists() or (REPO / ".git").exists()) else REPO / "output"
APPLICATIONS = COLLECTED / "applications.yaml"   # applications, pillars, modules
FLAGS = COLLECTED / "scope" / "process_flags.yaml"
DISCOVERY = COLLECTED / "discovery.yaml"
DISCOVERY_SOURCES = COLLECTED / "discovery_sources.yaml"
BY_APPLICATION = OUTPUT / "by_application"
ARCHI_OUT = OUTPUT / "archi"
SHARED = "_shared"

# libyaml's C loader parses the large catalogs several times faster; fall back to the pure-Python loader without it.
_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def load_yaml(source):
    """Parse YAML from a Path or a text string with the fast safe loader (same results as yaml.safe_load)."""
    text = source.read_text(encoding="utf-8") if isinstance(source, Path) else source
    return yaml.load(text, Loader=_YAML_LOADER)


UNASSIGNED = "UNASSIGNED"


_APPS_CACHE: dict = {}


def _applications_doc() -> dict:
    """data/collected/applications.yaml, parsed once and reused until the file changes (path, size and mtime). The
    viewer asks for a module's folder once per module and role; parsing the file each time made a reload take minutes.
    Read-only: callers must not change the returned document."""
    st = APPLICATIONS.stat()
    key = (str(APPLICATIONS), st.st_size, st.st_mtime_ns)
    if _APPS_CACHE.get("key") != key:
        _APPS_CACHE.update(key=key, doc=load_yaml(APPLICATIONS) or {})
    return _APPS_CACHE["doc"]


def _placement(module_id: str):
    """(application ID, pillar ID) that list the module in data/collected/applications.yaml, or (None, None)."""
    doc = _applications_doc()
    module = module_id.upper()
    for app in doc.get("applications") or []:
        for pillar in app.get("pillars") or []:
            if module in (pillar.get("modules") or []):
                return app["id"], pillar["id"]
    return None, None


def application_of(module_id: str) -> str:
    """Application ID that lists the module in data/collected/applications.yaml (OFC when it is not listed)."""
    return _placement(module_id)[0] or "OFC"


def application_name(application_id: str) -> str:
    """Display name of an application in data/collected/applications.yaml, or the id when it is not listed."""
    doc = _applications_doc()
    for app in doc.get("applications") or []:
        if app.get("id") == application_id:
            return app.get("name") or application_id
    return application_id


def strategy_folder_documentation(application_id: str) -> str:
    """Documentation Archi puts on the model's Strategy folder. The application name is the only varying part."""
    name = application_name(application_id)
    return (
        f"Retrieval EXpert (REX) collects what the vendor has published about {name}, "
        "keeps it in one catalog, and shows that same record here. Each process, step, role and system "
        "is taken from the guide or help topic that states it, and the citation is stored with the item. "
        "The catalog is what you see in the local viewer, in the fit-gap workbook, and in this model, so a "
        "workshop, a test script and an architecture review are all looking at the same source. When a guide "
        "is updated, the catalog is regenerated and this model is replaced.\n"
        "\n"
        "Use this model to:\n"
        "\n"
        "- Follow a business process from the module down to the step, and open the guide page or help topic behind it.\n"
        "- See who performs a step, whether that is a job role, an external party, or an application service.\n"
        "- See what the company has marked in scope, from a single step up to the module.\n"
        "- Prepare a fit-gap workshop with the vendor's path already drawn and the open questions attached to the processes they refer to.\n"
        "- Hand a tester or a new analyst a process they can trace back to the source, instead of a slide that has drifted away from it."
    )


def pillar_of(module_id: str) -> str:
    """Pillar ID that lists the module in data/collected/applications.yaml (UNASSIGNED when it is not listed)."""
    return _placement(module_id)[1] or UNASSIGNED


def module_filename(module_id: str, suffix: str) -> str:
    """Pillar-prefixed file name. suffix is the tail after the module, e.g. fit_gap.xlsx."""
    return f"{pillar_of(module_id)}_{module_id.upper()}_{suffix}"


def archi_filename(module_id: str) -> str:
    """ArchiMate file name: application, pillar, module (OFC_ERP_GLG_archimate.xml)."""
    return f"{application_of(module_id)}_{module_filename(module_id, 'archimate.xml')}"


def archi_dir(module_id: str, output: Path = OUTPUT) -> Path:
    """Folder for every ArchiMate model: output/archimate."""
    return output / "archimate"


def old_archi_dir(module_id: str, output: Path = OUTPUT) -> Path:
    """Earlier per-application folder, e.g. by_application/OFC/archimate."""
    return output / "by_application" / application_of(module_id) / "archimate"


def stale_module_files(directory: Path, module_id: str, suffix: str, keep: Path) -> list:
    """Earlier exports of one module: either order of pillar and module, and the old unprefixed name."""
    module = module_id.upper()
    pillar = pillar_of(module_id)
    found = {directory / f"{module}_{suffix}", directory / f"{pillar}_{module}_{suffix}",
             directory / f"{module}_{pillar}_{suffix}", *directory.glob(f"*_{module}_{suffix}"),
             *directory.glob(f"{module}_*_{suffix}")}
    return sorted(p for p in found if p.is_file() and p.resolve() != keep.resolve())


def stale_archi_files(archi_dir: Path, module_id: str, keep: Path) -> list:
    """Earlier ArchiMate exports: the old <MODULE>_archimate.xml and the file under any other pillar."""
    return stale_module_files(archi_dir, module_id, "archimate.xml", keep)


def module_dir(module_id: str, output: Path = OUTPUT) -> Path:
    return output / "by_application" / application_of(module_id) / pillar_of(module_id) / module_id.upper()


def pillar_dir(application_id: str, pillar_id: str, output: Path = OUTPUT) -> Path:
    return output / "by_application" / application_id / pillar_id
