#!/usr/bin/env python3
"""
The catalog index: the application tree, every process record, roles and test scripts, read from REX content.

The laptop app (server.py, REX) and the static site build (export_static.py, BPH) both load it, so this file is copied to
both repositories (tools/split/manifest.yaml: both). It may import only other shared modules, the standard library and
PyYAML. Content is read from content_root.CONTENT: data/collected in REX, the synced REX export in BPH.

Questions and answers come from the answer workbooks and questionnaires through REX-only readers (answers.py,
questionnaire_workbook.py, render_questionnaire.py). They are loaded when present; without them (BPH, whose site scrubs
questions and answers anyway) the index has no questions and no answers.
"""
from __future__ import annotations

import html
import importlib
import json
import os
import re
import sys
import tempfile
import threading
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GEN = REPO / "local" / "generator"   # the generator files shared with the Hub (rexflow, layout, diagram_check)
for _path in (GEN, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import rexflow  # noqa: E402
import layout as ws_layout  # noqa: E402
import process_markdown  # noqa: E402
import legacy_map  # noqa: E402
from config_support import configuration_support, visible_support  # noqa: E402
from content_root import CONTENT, is_export  # noqa: E402
from repo_docs import guide_file  # noqa: E402
from training_links_store import links_for  # noqa: E402
from visibility import Visibility, pillars_doc, rules_source  # noqa: E402


def _optional(module: str, name: str):
    """A reader from a REX-only module, or None where the module is absent (BPH)."""
    # Only ImportError, on purpose: a module that is present but lacks the attribute (AttributeError) must fail loudly at
    # import, not quietly turn into "no answers".
    try:
        return getattr(importlib.import_module(module), name)
    except ImportError:
        return None


read_answer_book = _optional("answers", "_read_existing")
read_questionnaire_book = _optional("questionnaire_workbook", "_read_existing")
question_items = _optional("render_questionnaire", "question_items")

COLLECTED = CONTENT
CONNECTIONS = HERE / "app_connections.yaml"
RELEASES = HERE / "releases.yaml"
# Applications in no Map tier (Entra ID, cross-application processes, REX) sit under Shared services, before Legacy.
SHARED_TIER = {"id": "shared", "name": "Shared services"}
OTHER_TIER = {"id": "other", "name": "Other"}
FLAGS = COLLECTED / "scope" / "process_flags.yaml"
FLAGS_LOCK = threading.Lock()
# Release 1 of the hosted copy is read only (ERP_VIEWER_READ_ONLY=1, the default in hosted mode ERP_VIEWER_AUTH=proxy).
# The same rule as server.py: here it only marks answers as not editable.
READ_ONLY = os.environ.get("ERP_VIEWER_READ_ONLY", "1" if os.environ.get("ERP_VIEWER_AUTH", "local").strip().lower() == "proxy"
                           else "0") == "1"
OUTPUT = ws_layout.OUTPUT
TEST_SCRIPTS = OUTPUT / "by_application"
REFERENCE = COLLECTED / "reference"
# Guide PDFs: REX keeps them in source/oracle_pdf; a REX export carries the ones the Hub publishes in pdf/.
PDFS = COLLECTED / "pdf" if is_export(COLLECTED) else COLLECTED / "source" / "oracle_pdf"
UPLOAD_DIR = ws_layout.UPLOADED / "inbox"   # REX uploads; in BPH a folder the export never holds (list_uploads: [])
FIELD_KEYS = {
    "Answer": "answer",
    "Evidence / Interview Notes": "evidence",
    "Respondent": "respondent",
    "Interview Date": "interview_date",
    "Answer Source": "answer_source",
    "Agrees with Fact(s)?": "agrees_with_facts",
    "Disagreement Detail": "disagreement_detail",
    "Carry into Oracle?": "carry_into_oracle",
    "Re-stamp?": "re_stamp",
}
# Every answer that is received, in order, one JSON object per line. The answer workbook keeps the latest answer for
# the pipeline; this file keeps all of them. It sits in answers/, which is git-ignored (answers are privileged).
ANSWER_HISTORY = COLLECTED / "answers" / "answer_history.jsonl"
META_MAX = 300
META_KEYS = ("reason", "approved_by")
OUTPUT_TYPES = {
    ".png": "image/png",
    ".md": "text/markdown; charset=utf-8",
    ".yaml": "text/yaml; charset=utf-8",
    ".yml": "text/yaml; charset=utf-8",
    ".bpmn": "application/xml; charset=utf-8",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".vsdx": "application/vnd.ms-visio.drawing",
}
# Training materials live in <module folder>/Training/<process ID>/ (or directly in Training/ for the whole module).
TRAINING_TYPES = {
    ".pdf": "application/pdf",
    ".html": "text/html; charset=utf-8",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".mp4": "video/mp4",
    ".zip": "application/zip",
}
TRAINING_SKIP = {"thumbs.db", "desktop.ini", ".ds_store"}
OUTPUT_GROUPS = ("", "bpmn", "preview")
_offsets: dict = {}
_offsets_lock = threading.Lock()
_STEP_PAGES = {"mtime": None, "data": {}}


def tier_order(nodes: list, connections: Path = CONNECTIONS) -> list:
    """The applications in Map order (owner, 2026-11-12): by the tiers of app_connections.yaml, left to right, and in each
    tier in the order it lists them; applications in no tier under Shared services, just before the Legacy tier (or last
    without one), in applications.yaml order. Each node gets its tier ({id, name}) so the tree can show the tier headings."""
    conf = (yaml.safe_load(Path(connections).read_text(encoding="utf-8")) or {}) if Path(connections).is_file() else {}
    tiers = conf.get("tiers") or []
    rank, tier_of = {}, {}
    for i, tier in enumerate(tiers):
        for j, app_id in enumerate(tier.get("apps") or []):
            rank.setdefault(app_id, (i, j))
            tier_of.setdefault(app_id, {"id": tier["id"], "name": tier["name"]})
    legacy_at = next((i for i, tier in enumerate(tiers) if tier["id"] == "legacy"), len(tiers))
    for n, node in enumerate(nodes):
        node["tier"] = tier_of.get(node["id"], SHARED_TIER)
        node["_rank"] = rank.get(node["id"], (legacy_at - 0.5, n))
    nodes.sort(key=lambda node: node.pop("_rank"))
    return nodes


def read_answer_history(path: Path = None) -> dict:
    """{question ID: [entry, ...]} in the order received. A line that is not valid JSON is skipped."""
    path = path or ANSWER_HISTORY
    out = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("question_id"):
            out.setdefault(str(entry["question_id"]), []).append(entry)
    return out


def history_view(entries: list) -> list:
    """Entries as the pages show them: row-style keys (answer, evidence, ...), in the order received."""
    return [{"seq": e.get("seq"), "received_at": e.get("received_at"), "baseline": bool(e.get("baseline")),
             **{FIELD_KEYS[f]: v for f, v in (e.get("fields") or {}).items() if f in FIELD_KEYS}} for e in entries]


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _footer_number(reader, index: int):
    lines = [ln.strip() for ln in (reader.pages[index].extract_text() or "").splitlines() if ln.strip()]
    return next((int(ln) for ln in reversed(lines[-3:]) if ln.isdigit()), None)


def pdf_offset(name: str):
    """PDF page index minus printed page number for a downloaded guide, read from page footers and cached.

    Catalog pages are PRINTED pages (the footer number); the browser opens PDF pages, so the link adds this offset.
    None when no footer numbers are found (the link then opens the first page)."""
    with _offsets_lock:
        if name in _offsets:
            return _offsets[name]
    offset = None
    try:
        import pypdf
        reader = pypdf.PdfReader(str(PDFS / name))
        n = len(reader.pages)
        votes = Counter()
        for frac in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9):
            i = min(n - 1, max(0, int(n * frac)))
            num = _footer_number(reader, i)
            if num is not None:
                votes[(i + 1) - num] += 1
        if votes:
            offset = votes.most_common(1)[0][0]
    except Exception:
        offset = None
    with _offsets_lock:
        _offsets[name] = offset
    return offset


def resolve_attestations(procs: dict, loaded_modules: set) -> list:
    """Monthly integration attestations (XAP-ATT, owner 2026-11-12): each attestation L3 names the cross-application process
    it attests (`attests`). Turn the raw ID into a record {id, name, module_id} and add "attested_by" (a list of records) to
    the attested process. A target in a module this site does not load is dropped quietly; a target missing from a loaded
    module is an error. Returns the errors."""
    errors = []
    for detail in procs.values():
        target = detail.get("attests")
        if not target or not isinstance(target, str):
            detail.pop("attests", None)
            continue
        if target not in procs:
            detail.pop("attests", None)
            if target.rsplit("-", 2)[0] in loaded_modules:
                errors.append(f"{detail['id']}: attests {target}, which is not in its catalog")
            continue
        source = procs[target]
        detail["attests"] = {"id": source["id"], "name": source.get("name") or "", "module_id": source.get("module_id") or ""}
        source.setdefault("attested_by", []).append({"id": detail["id"], "name": detail.get("name") or "",
                                                     "module_id": detail.get("module_id") or ""})
    return errors


def _source(entry: dict, page):
    """One source link: the local PDF (when downloaded) and Oracle's online copy."""
    name = guide_file(entry)
    local = bool(name) and re.fullmatch(r"[\w.-]+\.pdf", name) is not None and (PDFS / name).is_file()
    return {
        "title": entry.get("title") or entry.get("guide") or "",
        "release": entry.get("release") or entry.get("source_release") or "",
        "file": name if local else "",
        "url": entry.get("url") or entry.get("source_doc") or "",
        "page": page,
    }


def load_flags(path: Path = None) -> dict:
    """Level 3 flags: {process_id: {"in_scope": bool, "admin_only": bool}}. A missing file means no flags set."""
    path = path or FLAGS
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    flags = {}
    for pid, entry in (raw.get("processes") or {}).items():
        entry = entry or {}
        flags[str(pid)] = {"in_scope": bool(entry.get("in_scope")), "admin_only": bool(entry.get("admin_only"))}
    return flags


def load_steps_out(path: Path = None) -> set:
    """Level 4 steps taken out of scope, as "PROCESS_ID/STEP_ID". A step is in scope with its process unless listed."""
    path = path or FLAGS
    if not path.is_file():
        return set()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {str(key) for key in (raw.get("steps_out") or [])}


class ScopeLogError(OSError):
    """The scope was changed but the change could not be written to the change log."""


def now_stamp() -> str:
    """Local time with its UTC offset, to the second: 2026-10-14T09:30:12-04:00."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def split_meta(payload: dict, user: str = "") -> tuple[dict, dict]:
    """(payload without the change-record keys, {"reason", "approved_by"}). The viewer has no sign-in, so approved_by
    is the signed-in user in hosted mode, otherwise whatever the administrator typed ("unknown" when empty)."""
    meta = {}
    for key in META_KEYS:
        value = payload.get(key, "")
        if not isinstance(value, str):
            raise ValueError(f"{key} must be text.")
        if len(value) > META_MAX:
            raise ValueError(f"{key} exceeds the {META_MAX} character limit.")
        meta[key] = value.strip()
    meta["approved_by"] = user or meta["approved_by"] or "unknown"
    return {k: v for k, v in payload.items() if k not in META_KEYS}, meta


def scope_log_path(path: Path = None) -> Path:
    return path or FLAGS.with_name("scope_changes.jsonl")


def scope_entries(level: str, scope_id: str, changes, meta: dict) -> list:
    """changes: (process ID, step ID or None, field, previous, new). One entry per change, all sharing a batch ID."""
    stamp = now_stamp()
    batch = f"{stamp}#{scope_id}"
    return [{"ts": stamp, "level": level, "id": f"{pid}/{step}" if step else pid, "process": pid, "field": field,
             "previous": previous, "new": new, "reason": (meta or {}).get("reason", ""),
             "approved_by": (meta or {}).get("approved_by") or "unknown", "batch": batch, "source": "viewer"}
            for pid, step, field, previous, new in changes]


def append_scope_log(entries: list, path: Path = None) -> None:
    """Append-only: nothing in the log is ever rewritten."""
    if not entries:
        return
    path = scope_log_path(path)
    try:
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries))
    except OSError as exc:
        raise ScopeLogError(str(exc)) from exc


def read_scope_log(process_id: str = None, limit: int = 200, path: Path = None) -> list:
    """Newest first. A line that is not valid JSON is skipped."""
    path = scope_log_path(path)
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if process_id is None or entry.get("process") == process_id:
            out.append(entry)
    return out[::-1][:max(1, limit)]


def save_flags(flags: dict, path: Path = None, steps_out=()) -> None:
    path = path or FLAGS
    body = {pid: flag for pid, flag in sorted(flags.items()) if flag["in_scope"] or flag["admin_only"]}
    text = ("# Scope and visibility flags, written by the viewer. processes: level 3 flags (admin_only hides a process\n"
            "# from non-administrators). steps_out: level 4 steps that are out of scope; any other step follows its process.\n")
    text += yaml.safe_dump({"processes": body, "steps_out": sorted(steps_out)}, sort_keys=True,
                           default_flow_style=False)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class CatalogIndex:
    def __init__(self, root: Path, site: str = "local", pillars: Path | None = None):
        """site picks which site_visibility.yaml `hidden_in` entries apply: local (this viewer), full or lite (the static
        sites). pillars: a merged pillars file instead (visibility.pillars_doc)."""
        self.root = root
        self.site = site
        self.pillars_path = pillars
        self.visibility = Visibility(site)
        self.flags = {}
        self.steps_out = set()
        self.tree_payload = {}
        self.pillar_apps = []
        self.roles_payload = {}
        self.tests_payload = {}
        self._procs = {}
        self.answer_paths = {}
        self.history = {}
        self.errors = []
        self.orphan_questions = []

    def reload(self) -> None:
        self._procs = {}
        self.errors = []
        try:
            self.history = read_answer_history()
        except (OSError, UnicodeDecodeError) as exc:
            self.history = {}
            self.errors.append(f"{ANSWER_HISTORY.name}: {exc}")
        try:
            self.flags = load_flags()
            self.steps_out = load_steps_out()
        except (OSError, yaml.YAMLError, AttributeError) as exc:
            self.flags = {}
            self.steps_out = set()
            self.errors.append(f"{FLAGS.name}: {exc}")
        cfg = yaml.safe_load((self.root / "discovery.yaml").read_text(encoding="utf-8"))
        pillars = pillars_doc(self.pillars_path)
        vis = self.visibility = Visibility.from_pillars(pillars, self.site, rules_source(self.pillars_path))
        self.pillar_apps = pillars["applications"]
        # An application hidden on this site is left out here, and every name it is known by is redacted from the rest.
        apps = [vis.redact_value(app) for app in self.pillar_apps if app["id"] not in vis.hidden_apps]
        roles = self.root / cfg["roles"]
        answers = self._answers(cfg)
        modules = {}
        for entry in cfg["catalogs"]:
            path = self.root / entry["catalog"]
            try:
                cat = rexflow.load(path, roles)
            except Exception as exc:
                self.errors.append(f"{path.name}: {exc}")
                continue
            g = cat["guide"]
            if g["id"] in vis.hidden_modules:
                continue
            if vis.active:
                for key, meta in (cat.get("roles") or {}).items():
                    if isinstance(meta, dict):
                        meta["name"] = vis.lane_label(key, meta.get("name") or key)
            modules[g["id"]] = self._module(cat)
        # Legacy processes mapped to their replacements (legacy_map.py): linked both ways, targets checked.
        self.errors.extend(legacy_map.resolve(self._procs, set(modules)))
        # Monthly integration attestations (XAP-ATT): linked both ways, targets checked.
        self.errors.extend(resolve_attestations(self._procs, set(modules)))
        questions, orphans, qerrors = self._questions(cfg, modules, answers)
        self.errors.extend(qerrors)
        for proc_id, qs in questions.items():
            if proc_id in self._procs:
                self._procs[proc_id]["questions"] = qs
        self.orphan_questions = self._place_orphans(orphans, modules)
        self._attach_test_scripts()
        if vis.active:
            self._procs = {pid: vis.redact_value(detail) for pid, detail in self._procs.items()}
            modules = {mid: vis.redact_value(module) for mid, module in modules.items()}
            self.orphan_questions = vis.redact_value(self.orphan_questions)
            self.extra_module = vis.redact_value(self.extra_module)
        self.tree_payload = self._tree(apps, modules)
        self.roles_payload = self._roles()
        self.tests_payload = self._tests()

    def _module(self, cat: dict) -> dict:
        g = cat["guide"]
        areas = []
        overview = []
        handovers = rexflow.Handovers(cat, viewer=True)  # hand-over boxes open the target process
        for area in cat["areas"]:
            procs = []
            for proc in area["processes"]:
                role_key = proc.get("primary_role") or ""
                role_meta = cat["roles"].get(role_key, {}) if role_key else {}
                detail = {
                    "id": proc["id"],
                    "name": proc["name"],
                    "status": proc.get("status") or "skeleton",
                    "node_type": proc.get("node_type") or "process",
                    "notes": proc.get("notes") or "",
                    "relevance": proc.get("relevance") or "standard",
                    "page": proc.get("page"),
                    "role": role_meta.get("name") or "",
                    "role_key": role_key,
                    "role_kind": role_meta.get("kind") or "",
                    "role_predefined": role_meta.get("oracle_predefined"),
                    "participants": self._participants(cat, proc),
                    "module_id": g["id"],
                    "module_name": g["name"],
                    "area_id": area["id"],
                    "area_name": area["name"],
                    "doc": proc.get("doc") or area.get("doc") or "",
                    "has_map": bool(proc.get("steps")),
                    "mermaid": (rexflow.mermaid_flow(cat, proc, clicks=True, handovers=handovers)
                                if proc.get("steps") else ""),
                    "relevance_note": proc.get("relevance_note") or "",
                    # What the process does and how it ends (process_markdown.py): shown above the process map.
                    "narrative": process_markdown.narrative(proc, cat.get("roles") or {}, area.get("name") or "", g.get("name") or ""),
                    "step_list": [{"id": s["id"], "name": s.get("name") or "", "type": s.get("type") or "",
                                   "lane": s.get("lane") or "", "page": s.get("page"),
                                   "lane_name": ((cat.get("roles") or {}).get(s.get("lane")) or {}).get("name") or "",
                                   "lane_kind": ((cat.get("roles") or {}).get(s.get("lane")) or {}).get("kind") or "",
                                   "next": [n if isinstance(n, dict) else {"to": n} for n in s.get("next") or []],
                                   "ref_title": str(((cat.get("refs") or {}).get(s.get("ref")) or {}).get("title") or ""),
                                   "ref_url": str(((cat.get("refs") or {}).get(s.get("ref")) or {}).get("url") or ""),
                                   "notes": s.get("notes") or "",
                                   **({"maps_to": list(s.get("maps_to") or [])} if "maps_to" in s else {}),
                                   # The step was written from an Oracle Navigator step guide, which is training material.
                                   "stepguide": str(((cat.get("refs") or {}).get(s.get("ref")) or {}).get("title") or "")
                                   .startswith("Oracle Navigator step guide")} for s in proc.get("steps") or []],
                    # A legacy process: the replacement L3s (resolved to records by legacy_map.resolve).
                    "replaced_by": list(proc.get("replaced_by") or []),
                    # A monthly integration attestation (XAP-ATT): the process it attests (resolve_attestations).
                    **({"attests": proc["attests"]} if proc.get("attests") else {}),
                    "questions": [],
                    "test_scripts": [],
                    "sources": self._sources(cat, area, proc),
                }
                detail["overview"] = proc["id"].endswith("-00") and proc.get("name") == "Overview"
                self._procs[proc["id"]] = detail
                procs.append(proc["id"])
            entry = {
                "id": area["id"],
                "name": area["name"],
                "shared_with": area.get("shared_with") or "",
                "processes": [pid for pid in procs if not self._procs[pid].get("overview")],
            }
            overview.extend(pid for pid in procs if self._procs[pid].get("overview"))
            if entry["processes"]:
                areas.append(entry)
        return {"id": g["id"], "name": g["name"], "areas": areas, "overview": overview}

    def _sources(self, cat: dict, area: dict, proc: dict) -> list:
        """The guide the process cites (its own `doc`, its area's `doc`, or the catalog's main guide) at the
        process page, then any other guides or help topics its L4 steps cite."""
        refs = cat.get("refs") or {}
        g = cat["guide"]
        doc = proc.get("doc") or area.get("doc")
        main = refs.get(doc) if doc and doc in refs else {**g, "title": g.get("title")}
        out = [_source(main, proc.get("page"))]
        seen = {doc or ""}
        for step in proc.get("steps") or []:
            key = step.get("ref")
            if key and key not in seen and key in refs:
                seen.add(key)
                out.append(_source(refs[key], None))
        return [s for s in out if s["file"] or s["url"]]

    def _attach_test_scripts(self) -> None:
        """Test scripts from output/by_application/*/*/*/*_test_scripts.yaml, with each step's navigation row."""
        nav = {}
        tax = REFERENCE / "navigation_taxonomy.yaml"
        if tax.exists():
            for row in yaml.safe_load(tax.read_text(encoding="utf-8")).get("navigation") or []:
                nav[row["navigation_id"]] = {
                    "id": row["navigation_id"],
                    "page": _text(row.get("target_page_name")),
                    "menu": _text(row.get("menu_path_hierarchy")),
                    "action": _text(row.get("task_drawer_action")),
                    "status": _text(row.get("active_status")) or "Unverified",
                    "cite": _text(row.get("source")),
                }
        for path in sorted(TEST_SCRIPTS.glob("*/*/*/*_test_scripts.yaml")):
            if path.parent.name in self.visibility.hidden_modules or path.parent.parent.parent.name in self.visibility.hidden_apps:
                continue
            try:
                doc = ws_layout.load_yaml(path)
            except Exception as exc:
                self.errors.append(f"{path.name}: {exc}")
                continue
            for script in doc.get("scripts") or []:
                proc = self._procs.get(script.get("process"))
                if not proc:
                    self.errors.append(f"{path.name}: {script.get('id')} names unknown process {script.get('process')}")
                    continue
                steps = []
                for step in script.get("steps") or []:
                    nid = step.get("nav")
                    steps.append({
                        "n": step.get("n"),
                        "catalog_id": _text(step.get("catalog_id")),
                        "description": _text(step.get("description")),
                        "expected": _text(step.get("expected")),
                        "execution": _text(step.get("execution")),
                        "page": step.get("page"),
                        "notes": _text(step.get("notes")),
                        "nav": nav.get(nid) or ({"id": nid, "page": "", "menu": "", "action": "",
                                                  "status": "Not in taxonomy", "cite": ""} if nid else None),
                    })
                proc["test_scripts"].append({
                    "id": script.get("id"),
                    "name": _text(script.get("name")),
                    "path": _text(script.get("path")),
                    "status": _text(script.get("status")) or "draft",
                    "preconditions": _text(script.get("preconditions")),
                    "source": path.name,
                    "steps": steps,
                })

    def _answers(self, cfg: dict) -> dict:
        """Answers by question ID. Empty without the REX answer readers (BPH)."""
        found = {}
        for module in cfg.get("modules", []):
            path = self.root / cfg["answers_dir"] / f"{module['prefix']}_answers.xlsx"
            if read_answer_book is None or not path.exists():
                continue
            rows, _archive = read_answer_book(path)
            for qid, rec in rows.items():
                answer = _text(rec.get("Answer"))
                status = _text(rec.get("Answer Status")) or ("Captured" if answer else "Unanswered")
                found[str(qid)] = {
                    "answer": answer,
                    "evidence": _text(rec.get("Evidence / Interview Notes")),
                    "respondent": _text(rec.get("Respondent")),
                    "interview_date": _text(rec.get("Interview Date")),
                    "answer_source": _text(rec.get("Answer Source")),
                    "agrees_with_facts": _text(rec.get("Agrees with Fact(s)?")),
                    "disagreement_detail": _text(rec.get("Disagreement Detail")),
                    "carry_into_oracle": _text(rec.get("Carry into Oracle?")),
                    "re_stamp": _text(rec.get("Re-stamp?")),
                    "status": status,
                    "editable": not READ_ONLY,
                }
        spec = cfg.get("questionnaire_workbook") or {}
        book = self.root / spec["out"] if spec.get("out") else None
        if book and book.exists() and read_questionnaire_book is not None:
            typed, _volumes, _orphans = read_questionnaire_book(book)
            for (_sheet, qid), val in typed.items():
                qid = str(qid)
                current = found.get(qid)
                if current and current.get("answer"):
                    continue
                found[qid] = {
                    "answer": _text(val),
                    "evidence": "",
                    "respondent": "",
                    "interview_date": "",
                    "answer_source": "Questionnaire workbook",
                    "status": "Captured",
                    "editable": False,
                }
        return found

    def _questions(self, cfg: dict, modules: dict, answers: dict):
        self.answer_paths = {}
        l3 = set(self._procs)
        areas = {}
        for module in modules.values():
            for area in module["areas"]:
                areas[area["id"]] = area["processes"]
        linked = {pid: [] for pid in l3}
        orphans = []
        qerrors = []
        if question_items is None:
            return linked, orphans, qerrors      # no questionnaire reader here (BPH): no questions
        for module in cfg.get("modules", []):
            path = self.root / module["questions"]
            try:
                doc = ws_layout.load_yaml(path)
                items, _ws, _n = question_items(doc)
            except Exception as exc:
                qerrors.append(f"{path.name}: {exc}")
                continue
            prefix = doc.get("prefix") or module["prefix"]
            title = doc.get("title") or prefix
            answer_path = self.root / cfg["answers_dir"] / f"{module['prefix']}_answers.xlsx"
            process_of = {}
            for sec in doc["sections"]:
                for item in sec["questions"]:
                    process_of[id(item)] = sec.get("process")
            for section, item, qid in items:
                self.answer_paths.setdefault(qid, answer_path)
                specific, via_area = [], []
                for ref in item.get("catalog") or []:
                    if ref in l3:
                        specific.append(ref)
                    elif ref in areas:
                        via_area.extend(areas[ref])
                if specific:
                    targets = specific
                elif via_area:
                    targets = via_area
                else:
                    proc = process_of.get(id(item))
                    if proc in l3:
                        targets = [proc]
                    elif proc in areas:
                        targets = list(areas[proc])
                    else:
                        targets = []
                rec = answers.get(qid, {})
                row = {
                    "id": qid,
                    "module": prefix,
                    "module_title": title,
                    "section": section,
                    "text": item.get("text") or "",
                    "status": rec.get("status") or "Unanswered",
                    "answer": rec.get("answer") or "",
                    "evidence": rec.get("evidence") or "",
                    "respondent": rec.get("respondent") or "",
                    "interview_date": rec.get("interview_date") or "",
                    "answer_source": rec.get("answer_source") or "",
                    "agrees_with_facts": rec.get("agrees_with_facts") or "",
                    "disagreement_detail": rec.get("disagreement_detail") or "",
                    "carry_into_oracle": rec.get("carry_into_oracle") or "",
                    "re_stamp": rec.get("re_stamp") or "",
                    "editable": bool(rec.get("editable")),
                    "history": history_view(self.history.get(qid, [])),
                }
                if not targets:
                    code = process_of.get(id(item)) or ""
                    if any(code == mid or code.startswith(mid + "-") for mid in self.visibility.hidden_modules):
                        continue   # a question about an application hidden on this site
                    orphans.append((code, row))
                    continue
                for pid in dict.fromkeys(targets):
                    linked[pid].append(row)
        return linked, orphans, qerrors

    def _place_orphans(self, orphans, modules: dict) -> list:
        """Questions whose process code is not in a catalog. Hang them on the matching
        module when the code starts with a guide id (C2C-ORG on C2C, ATN-EAM-SCP on ATN-EAM). The rest stay listed."""
        by_code = {}
        loose_by = {}
        # Longest id first so ATN-EAM-SCP hangs on ATN-EAM, not on a shorter id that shares a prefix.
        module_ids = sorted(modules, key=len, reverse=True)
        for code, row in orphans:
            prefix = next((mid for mid in module_ids if code == mid or code.startswith(mid + "-")), "")
            if prefix in modules and code not in self._procs:
                by_code.setdefault((prefix, code), []).append(row)
            else:
                loose_by.setdefault(code or row["id"], []).append(row)
        grouped = {}
        for (prefix, code), rows in by_code.items():
            self._procs[code] = self._question_only(code, rows, prefix, modules[prefix]["name"])
            grouped.setdefault(prefix, []).append(code)
        for prefix, codes in grouped.items():
            modules[prefix]["areas"].append({
                "id": prefix + "-unlinked",
                "name": "Not in the catalog yet",
                "shared_with": "",
                "processes": codes,
            })
        self.extra_module = None
        if loose_by:
            codes = []
            for code, rows in loose_by.items():
                pid = code if code not in self._procs else code + "-questions"
                self._procs[pid] = self._question_only(pid, rows, "OTHER", "Not in a catalog")
                codes.append(pid)
            self.extra_module = {
                "id": "OTHER",
                "name": "Questions without a catalog process",
                "areas": [{
                    "id": "OTHER-unlinked",
                    "name": "Question sections",
                    "shared_with": "",
                    "processes": codes,
                }],
            }
        return [row["id"] for rows in loose_by.values() for row in rows]

    def _tree(self, apps: list, modules: dict) -> dict:
        """Application, pillar, module. A planned application with no catalogs yet stays as a placeholder."""
        used, pillar_ids = {}, set()
        out = []
        for app in apps:
            node = {"id": app["id"], "name": app["name"], "status": app.get("status") or "active",
                    "note": app.get("note") or "", "pillars": []}
            if app.get("legacy"):
                # A legacy application (2026-11-11): marked, and listed after the others.
                names = {a["id"]: a["name"] for a in apps}
                node["legacy"] = {"replaced_by": [{"id": r, "name": names.get(r, r)}
                                                  for r in (app["legacy"].get("replaced_by") or [])]}
            for pillar in app.get("pillars") or []:
                if pillar["id"] in pillar_ids:
                    self.errors.append(f"applications.yaml: pillar {pillar['id']} is listed twice")
                pillar_ids.add(pillar["id"])
                group = {"id": pillar["id"], "name": pillar["name"], "modules": []}
                for mid in pillar["modules"]:
                    if mid in used:
                        self.errors.append(f"applications.yaml: module {mid} is listed under {used[mid]} and {pillar['id']}")
                        continue
                    if mid not in modules:
                        continue
                    used[mid] = pillar["id"]
                    group["modules"].append(self._tree_module(modules[mid]))
                group["modules"].sort(key=lambda module: (module["name"].casefold(), module["id"].casefold()))
                if group["modules"]:
                    node["pillars"].append(group)
            support = configuration_support(node)
            if support:
                node["config_support"] = support
            if node["pillars"] or node["status"] == "planned":
                out.append(node)
        out = tier_order(out)
        missing = [self._tree_module(modules[mid]) for mid in modules if mid not in used]
        if missing:
            missing.sort(key=lambda module: (module["name"].casefold(), module["id"].casefold()))
            out.append({"id": "UNASSIGNED", "name": "Unassigned", "status": "active", "note": "", "tier": OTHER_TIER,
                        "pillars": [{"id": "UNASSIGNED-P", "name": "Not in applications.yaml", "modules": missing}]})
        if self.extra_module:
            out.append({"id": "OTHER", "name": "Not in a catalog", "status": "active", "note": "", "tier": OTHER_TIER,
                        "pillars": [{"id": "OTHER-P", "name": "Questions without a catalog process",
                                     "modules": [self._tree_module(self.extra_module)]}]})
        return {"applications": out, "errors": self.errors}

    def _participants(self, cat: dict, proc: dict) -> list:
        """Job roles that act in the process: the primary role, then each level 4 lane that is a role."""
        out, seen = [], set()
        roles = cat.get("roles") or {}

        def add(key):
            if not key or key in seen:
                return
            meta = roles.get(key) or {}
            if meta.get("kind") != "role":
                return
            seen.add(key)
            out.append({"key": key, "name": meta.get("name") or key,
                        "predefined": meta.get("oracle_predefined")})

        add(proc.get("primary_role") or "")
        for step in proc.get("steps") or []:
            add(step.get("lane") or "")
        return out

    def _roles(self) -> dict:
        """Application, then each job role, then the processes where that role acts."""
        grouped = {}
        for proc in self._procs.values():
            if proc.get("node_type") == "questions":
                continue
            for part in proc.get("participants") or []:
                grouped.setdefault((proc.get("module_id"), part["key"]), []).append(proc)
        apps = []
        for app in self.tree_payload.get("applications", []):
            if app["id"] == "OTHER":
                continue
            pillars = []
            for pillar in app["pillars"]:
                modules = []
                for module in pillar["modules"]:
                    keys = [k for k in grouped if k[0] == module["id"]]
                    if not keys:
                        continue
                    roles = []
                    for key in sorted(keys, key=lambda k: next(p["name"] for p in grouped[k][0]["participants"] if p["key"] == k[1])):
                        procs = sorted(grouped[key], key=lambda p: p["id"])
                        part = next(p for p in procs[0]["participants"] if p["key"] == key[1])
                        sop_name = ws_layout.module_filename(module["id"], "sop.md")
                        sop_file = ws_layout.module_dir(module["id"], OUTPUT) / sop_name
                        sops = []
                        if sop_file.is_file():
                            sops.append({
                                "module_id": module["id"],
                                "name": f"{module['name']} SOP",
                                "path": f"/output/published/{app['id']}/{module['id']}/{sop_name}#role-{part['key'].lower()}",
                            })
                        roles.append({
                            "key": part["key"],
                            "name": part["name"],
                            "predefined": part.get("predefined") is True,
                            "custom": part.get("predefined") is False,
                            "sops": sops,
                            "processes": [{
                                "id": p["id"], "name": p["name"], "has_map": p["has_map"],
                                "scripts": [{"id": s["id"], "name": s["name"], "process_id": p["id"]}
                                            for s in (self._procs.get(p["id"], {}).get("test_scripts") or [])],
                            } for p in procs],
                        })
                    modules.append({"id": module["id"], "name": module["name"], "roles": roles})
                if modules:
                    pillars.append({"id": pillar["id"], "name": pillar["name"], "modules": modules})
            if pillars or app["status"] == "planned":
                apps.append({"id": app["id"], "name": app["name"], "status": app["status"], "note": app["note"],
                             "pillars": pillars})
        return {"applications": apps, "errors": self.errors}

    def _tests(self) -> dict:
        """Application, pillar, module, business process, then the test scripts generated for that process."""
        apps = []
        for app in self.tree_payload.get("applications", []):
            if app["id"] == "OTHER":
                continue
            pillars = []
            for pillar in app["pillars"]:
                modules = []
                for module in pillar["modules"]:
                    procs = []
                    for area in module["areas"]:
                        for node in area["processes"]:
                            scripts = self._procs.get(node["id"], {}).get("test_scripts") or []
                            if scripts:
                                procs.append({"id": node["id"], "name": node["name"],
                                              "scripts": [{"id": s["id"], "name": s["name"], "status": s["status"],
                                                           "steps": len(s["steps"])} for s in scripts]})
                    if procs:
                        modules.append({"id": module["id"], "name": module["name"], "processes": procs})
                if modules:
                    pillars.append({"id": pillar["id"], "name": pillar["name"], "modules": modules})
            # A cataloged application with no generated scripts still appears. Dropping it hid Octave EAM
            # on this page once its placeholder was replaced by the ATN-EAM catalog.
            if pillars or app["status"] == "planned" or app["pillars"]:
                apps.append({"id": app["id"], "name": app["name"], "status": app["status"], "note": app["note"],
                             "pillars": pillars})
        return {"applications": apps, "errors": self.errors}

    def release_report(self) -> dict:
        """ITIL-03 register. An invalid file is reported; in-scope processes are not treated as in production."""
        import releases as release_register   # the Hub's release register (local/viewer/releases.py)

        pillars = pillars_doc(self.pillars_path)
        pillars["applications"] = [a for a in pillars.get("applications") or [] if a["id"] not in self.visibility.hidden_apps]
        processes = {}
        for pid, proc in self._procs.items():
            processes[pid] = {
                "module": proc.get("module_id") or "",
                "name": proc.get("name") or "",
                "in_scope": bool(self.flag(pid).get("in_scope")),
            }
        try:
            doc = release_register.load(RELEASES)
            found = release_register.report(doc, pillars, processes)
        except release_register.RegisterError as exc:
            found = release_register.report({"releases": []}, pillars, processes)
            found["errors"] = [str(exc)]
        for release in found["releases"]:
            for line in release["lines"]:
                steps = []
                for pid in line["processes"]:
                    proc = self._procs.get(pid) or {}
                    for step in proc.get("step_list") or []:
                        if f"{pid}/{step['id']}" not in self.steps_out:
                            steps.append(f"{pid}/{step['id']}")
                line["steps"] = steps
        return self.visibility.redact_value(found)

    def _question_only(self, code, rows, module_id, module_name) -> dict:
        return {
            "id": code,
            "name": rows[0]["section"],
            "status": "not in catalog",
            "node_type": "questions",
            "notes": "These questions use a process code that is not in the catalog yet, so there is no process map.",
            "relevance": "standard",
            "page": None,
            "role": "",
            "module_id": module_id,
            "module_name": module_name,
            "area_id": module_id + "-unlinked",
            "area_name": "Not in the catalog yet",
            "has_map": False,
            "mermaid": "",
            "questions": rows,
            "test_scripts": [],
        }

    def _proc_node(self, pid: str) -> dict:
        detail = self._procs[pid]
        qs = detail["questions"]
        return {
            "id": detail["id"],
            "name": detail["name"],
            "status": detail["status"],
            "node_type": detail["node_type"],
            "has_map": detail["has_map"],
            "doc": detail.get("doc") or "",
            "overview": bool(detail.get("overview")),
            "question_count": len(qs),
            "answered_count": sum(1 for q in qs if q["status"] not in ("", "Unanswered")),
            "test_script_count": len(detail.get("test_scripts") or []),
            # Monthly integration attestation (XAP-ATT): the attested process, or the attestations of this process. IDs only;
            # the Integrations page finds the names in the tree.
            **({"attests": detail["attests"]["id"]} if detail.get("attests") else {}),
            **({"attested_by": [r["id"] for r in detail["attested_by"]]} if detail.get("attested_by") else {}),
        }

    def _tree_module(self, module: dict) -> dict:
        areas = []
        for area in module["areas"]:
            areas.append({
                "id": area["id"],
                "name": area["name"],
                "shared_with": area["shared_with"],
                "processes": [self._proc_node(pid) for pid in area["processes"]],
            })
        return {
            "id": module["id"],
            "name": module["name"],
            "overview": [self._proc_node(pid) for pid in module.get("overview") or []],
            "areas": areas,
        }

    def flag(self, process_id: str) -> dict:
        return self.flags.get(process_id) or {"in_scope": False, "admin_only": False}

    def hidden(self, process_id: str, admin: bool) -> bool:
        return not admin and self.flag(process_id)["admin_only"]

    def set_flag(self, process_id: str, updates: dict, meta: dict = None) -> dict:
        """Set level 3 flags, or with a "step" key the level 4 in_scope flag of one step. meta is the change record
        ({"reason", "approved_by"}); every real change is appended to the scope change log after the flags are saved."""
        if process_id not in self._procs:
            raise KeyError(process_id)
        updates = dict(updates)
        step = updates.pop("step", None)
        if step is not None:
            if set(updates) != {"in_scope"} or not isinstance(updates["in_scope"], bool):
                raise ValueError("Send in_scope as true or false for a step.")
            if step not in {s["id"] for s in self._procs[process_id]["step_list"]}:
                raise KeyError(step)
            key = f"{process_id}/{step}"
            with FLAGS_LOCK:
                previous = key not in self.steps_out
                steps_out = set(self.steps_out)
                if updates["in_scope"]:
                    steps_out.discard(key)
                else:
                    steps_out.add(key)
                save_flags(self.flags, steps_out=steps_out)
                self.steps_out = steps_out
                if previous != updates["in_scope"]:
                    append_scope_log(scope_entries("step", key, [(process_id, step, "in_scope", previous,
                                                                  updates["in_scope"])], meta))
            return {"step": step, "in_scope": updates["in_scope"]}
        unknown = set(updates) - {"in_scope", "admin_only"}
        if unknown or not updates or any(not isinstance(v, bool) for v in updates.values()):
            raise ValueError("Send in_scope and/or admin_only as true or false.")
        with FLAGS_LOCK:
            before = self.flag(process_id)
            flags = dict(self.flags)
            flags[process_id] = {**before, **updates}
            save_flags(flags, steps_out=self.steps_out)
            self.flags = flags
            append_scope_log(scope_entries("process", process_id, [
                (process_id, None, field, before[field], value) for field, value in updates.items()
                if before[field] != value], meta))
        return self.flags[process_id]

    def _set_scope(self, level: str, scope_id: str, ids: list, in_scope: bool, meta: dict) -> int:
        with FLAGS_LOCK:
            flags = dict(self.flags)
            changes = []
            for pid in ids:
                before = self.flag(pid)
                if before["in_scope"] != in_scope:
                    changes.append((pid, None, "in_scope", before["in_scope"], in_scope))
                flags[pid] = {**before, "in_scope": in_scope}
            save_flags(flags, steps_out=self.steps_out)
            self.flags = flags
            append_scope_log(scope_entries(level, scope_id, changes, meta))
        return len(ids)

    def set_area_scope(self, area_id: str, in_scope: bool, meta: dict = None) -> int:
        """Set in_scope on every process of one level 2 area with a single save."""
        if not isinstance(in_scope, bool):
            raise ValueError("Send in_scope as true or false.")
        ids = [pid for pid, proc in self._procs.items() if proc.get("area_id") == area_id]
        if not ids:
            raise KeyError(area_id)
        return self._set_scope("area", area_id, ids, in_scope, meta)

    def set_module_scope(self, module_id: str, in_scope: bool, meta: dict = None) -> int:
        """Set in_scope on every process of one module with a single save. Returns how many processes."""
        if not isinstance(in_scope, bool):
            raise ValueError("Send in_scope as true or false.")
        ids = [pid for pid, proc in self._procs.items()
               if proc.get("module_id") == module_id and proc.get("node_type") != "questions"]
        if not ids:
            raise KeyError(module_id)
        return self._set_scope("module", module_id, ids, in_scope, meta)

    def _shown_links(self, node: dict, admin: bool) -> dict:
        """A tree node or process record without attestation links to processes this reader does not receive."""
        out = dict(node)
        target = out.get("attests")
        if target and self.hidden(target if isinstance(target, str) else target["id"], admin):
            out.pop("attests")
        if out.get("attested_by"):
            kept = [r for r in out["attested_by"] if not self.hidden(r if isinstance(r, str) else r["id"], admin)]
            if kept:
                out["attested_by"] = kept
            else:
                out.pop("attested_by")
        return out

    def public_tree(self, admin: bool) -> dict:
        """The tree with each process's flags. Non-administrators do not receive admin_only processes."""
        tree = json.loads(json.dumps(self.tree_payload))
        for app in tree["applications"]:
            for pillar in app["pillars"]:
                for module in pillar["modules"]:
                    module["overview"] = [{**proc, **self.flag(proc["id"])} for proc in module.get("overview") or []
                                          if not self.hidden(proc["id"], admin)]
                    for area in module["areas"]:
                        area["processes"] = [self._shown_links({**proc, **self.flag(proc["id"])}, admin) for proc in area["processes"]
                                             if not self.hidden(proc["id"], admin)]
            if app.get("config_support"):
                support = visible_support(app["config_support"], lambda pid: self.hidden(pid, admin))
                if support:
                    for pillar in support["pillars"]:
                        for module in pillar["modules"]:
                            module["links"] = [{**link, **self.flag(link["id"])} for link in module["links"]]
                    app["config_support"] = support
                else:
                    app.pop("config_support", None)
        tree["admin"] = admin
        return tree

    def public_roles(self, admin: bool) -> dict:
        roles = json.loads(json.dumps(self.roles_payload))
        for app in roles["applications"]:
            for pillar in app["pillars"]:
                for module in pillar["modules"]:
                    for role in module["roles"]:
                        role["processes"] = [{**p, "in_scope": self.flag(p["id"])["in_scope"]}
                                             for p in role["processes"] if not self.hidden(p["id"], admin)]
                    module["roles"] = [r for r in module["roles"] if r["processes"]]
        return roles

    def public_tests(self, admin: bool) -> dict:
        tests = json.loads(json.dumps(self.tests_payload))
        for app in tests["applications"]:
            for pillar in app["pillars"]:
                for module in pillar["modules"]:
                    module["processes"] = [p for p in module["processes"] if not self.hidden(p["id"], admin)]
                pillar["modules"] = [m for m in pillar["modules"] if m["processes"]]
        return tests

    def _module_questions(self, admin: bool) -> tuple[dict, dict]:
        """({module ID: {question ID: row}}, {question ID: [module IDs]}). A question is listed under every module that
        has a process it applies to, so a shared question appears under each of them with the same answers."""
        by_module, modules_of = {}, {}
        for pid, proc in self._procs.items():
            if self.hidden(pid, admin):
                continue
            for row in proc.get("questions") or []:
                by_module.setdefault(proc["module_id"], {}).setdefault(row["id"], row)
                if proc["module_id"] not in modules_of.setdefault(row["id"], []):
                    modules_of[row["id"]].append(proc["module_id"])
        return by_module, modules_of

    def qa_overview(self, admin: bool) -> dict:
        """Application, pillar, module with question counts. Modules with no questions are left out."""
        by_module, _ = self._module_questions(admin)
        out = []
        for app in self.tree_payload.get("applications", []):
            pillars = []
            for group in app["pillars"]:
                modules = []
                for module in group["modules"]:
                    rows = by_module.get(module["id"])
                    if rows:
                        modules.append({"id": module["id"], "name": module["name"], "questions": len(rows),
                                        "answered": sum(1 for r in rows.values() if r["answer"] or r["history"])})
                if modules:
                    pillars.append({"id": group["id"], "name": group["name"], "modules": modules})
            if pillars:
                out.append({"id": app["id"], "name": app["name"], "pillars": pillars})
        return {"admin": admin, "applications": out}

    def qa_module(self, module_id: str, admin: bool):
        """The questions of one module with every answer received, in the order received. None for an unknown module."""
        by_module, modules_of = self._module_questions(admin)
        rows = by_module.get(module_id)
        if rows is None:
            return None
        names = {m["id"]: m["name"] for app in self.tree_payload.get("applications", [])
                 for g in app["pillars"] for m in g["modules"]}
        return {"module": module_id, "name": names.get(module_id, module_id), "questions": [
            {**row, "also_in": [{"id": m, "name": names.get(m, m)} for m in modules_of[row["id"]] if m != module_id]}
            for row in rows.values()]}

    def process(self, process_id: str, admin: bool = True):
        detail = self._procs.get(process_id)
        if not detail or self.hidden(process_id, admin):
            return None
        application = pillar = app_id = ""
        legacy_app = None
        for app in self.tree_payload.get("applications", []):
            for group in app["pillars"]:
                if any(m["id"] == detail["module_id"] for m in group["modules"]):
                    application, pillar, app_id = app["name"], group["name"], app["id"]
                    legacy_app = app.get("legacy")
                    break
            if app_id:
                break
        sources = []
        for src in detail.get("sources") or []:
            link = dict(src)
            if src["file"]:
                href = "/pdf/" + quote(src["file"])
                if src["page"]:
                    offset = pdf_offset(src["file"])
                    if offset is not None:
                        href += f"#page={int(src['page']) + offset}"
                link["pdf_href"] = href
            sources.append(link)
        in_scope = self.flag(process_id)["in_scope"]
        placed = training_step_pages().get(process_id) or {}
        steps = []
        for s in detail["step_list"]:
            step = {**s, "in_scope": in_scope and f"{process_id}/{s['id']}" not in self.steps_out}
            hit = (placed.get("steps") or {}).get(s["id"])
            if hit and s.get("stepguide"):
                # The page of the training guide this step was written from (a best match, see training_step_pages.py).
                step["training_file"], step["training_page"] = placed["file"], hit["page"]
            steps.append(step)
        files = module_output_files(app_id, detail["module_id"]) if detail.get("overview") else []
        training = None
        if detail.get("overview"):
            module_pids = {pid for pid, d in self._procs.items() if d.get("module_id") == detail["module_id"]}
            training = module_training(app_id, detail["module_id"], module_pids)
        process_training, module_training_files = [], []
        if not detail.get("overview"):
            found_training = module_training(app_id, detail["module_id"], {process_id})
            process_training = found_training["processes"].get(process_id, [])
            module_training_files = found_training["module_files"]
        return {**self._shown_links(detail, admin), **self.flag(process_id), "custom_versions": list_uploads(process_id), "steps": steps, "application": application, "application_id": app_id, "pillar": pillar,
                "legacy_app": legacy_app,
                "sources": sources, "files": files, "training": training, "process_training": process_training,
                "module_training_files": module_training_files}


def _archimate_belongs(app_id: str, module_id: str, name: str) -> bool:
    """OFC_ERP_C2C_archimate.xml: application, pillar, module."""
    module = (module_id or "").upper()
    if not name.endswith("_archimate.xml"):
        return False
    stem = name[: -len("_archimate.xml")]
    prefix = f"{app_id}_".upper()
    if not stem.upper().startswith(prefix) or not stem.upper().endswith(f"_{module}"):
        return False
    pillar = stem[len(prefix): -len(module) - 1]
    return bool(pillar) and "_" not in pillar


def module_output_dir(app_id: str, module_id: str) -> Path | None:
    """The module's output folder; None for an unknown module or one whose application is hidden on this site."""
    if app_id in INDEX.visibility.hidden_apps or module_id in INDEX.visibility.hidden_modules:
        return None
    if not re.fullmatch(r"[A-Za-z0-9]+", app_id or "") or not re.fullmatch(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", module_id or ""):
        return None
    base = (OUTPUT / "by_application").resolve()
    for root in sorted((base / app_id).glob(f"*/{module_id}")):
        if root.resolve().is_relative_to(base) and root.is_dir():
            return root.resolve()
    return None


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


def training_step_pages() -> dict:
    """{process ID: {"file": guide PDF name, "steps": {step ID: {"page", "score"}}}} from local/generator/training_step_pages.py.
    Re-read when the file changes; empty when it has not been generated."""
    path = REFERENCE / "training_step_pages.json"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    if _STEP_PAGES["mtime"] != mtime:
        try:
            _STEP_PAGES["data"] = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            _STEP_PAGES["data"] = {}
        _STEP_PAGES["mtime"] = mtime
    return _STEP_PAGES["data"]


def module_training(app_id: str, module_id: str, process_ids: set) -> dict:
    """Training files of one module: {"module_files": [...], "processes": {process ID: [...]}}. Paths are relative to the
    output URL space (output/<app>/<module>/Training/...), as in the read-only site's training.json."""
    result = {"module_files": [], "processes": {}}
    root = module_output_dir(app_id, module_id)
    if root is None or not (root / "Training").is_dir():
        result["module_files"] = links_for(module_id, REFERENCE)
        return result
    training = root / "Training"

    def entry(src: Path, rel: str) -> dict:
        size = src.stat().st_size
        return {"title": src.stem.replace("_", " "), "type": src.suffix.lower().lstrip("."), "size": size,
                "size_label": human_size(size), "path": f"output/published/{app_id}/{module_id}/Training/{rel}"}

    def usable(src: Path) -> bool:
        return (src.is_file() and src.name.lower() not in TRAINING_SKIP and not src.name.startswith(("~$", "."))
                and src.suffix.lower() in TRAINING_TYPES)

    for item in sorted(training.iterdir(), key=lambda p: p.name.casefold()):
        if item.is_file() and usable(item):
            result["module_files"].append(entry(item, item.name))
        elif item.is_dir() and item.name in process_ids:
            files = [entry(f, f"{item.name}/{f.name}") for f in sorted(item.iterdir(), key=lambda p: p.name.casefold()) if usable(f)]
            if files:
                result["processes"][item.name] = files
    result["module_files"] += links_for(module_id, REFERENCE)
    return result


def module_output_files(app_id: str, module_id: str) -> list:
    """Module-level generated files, plus BPMN and preview images. Backups are left out."""
    root = module_output_dir(app_id, module_id)
    if root is None:
        return []
    found = []
    for group in OUTPUT_GROUPS:
        folder = root if not group else root / group
        if not folder.is_dir():
            continue
        for file in sorted(folder.iterdir(), key=lambda item: item.name.casefold()):
            if not file.is_file() or file.suffix.lower() not in OUTPUT_TYPES or not _publishable(file):
                continue
            rel = file.name if not group else f"{group}/{file.name}"
            found.append({"name": file.name, "group": group or "module", "path": rel,
                          "size_label": human_size(file.stat().st_size)})
    archi = OUTPUT / "archimate"
    if archi.is_dir():
        for file in sorted(archi.glob("*_archimate.xml")):
            if _archimate_belongs(app_id, module_id, file.name) and _publishable(file):
                found.append({"name": file.name, "group": "archimate", "path": f"archimate/{file.name}",
                              "size_label": human_size(file.stat().st_size)})
    return found


def _publishable(file: Path) -> bool:
    """A module file may be listed and served unless it names an application hidden on this site. A preview image is
    judged by the BPMN file it was drawn from, since the image itself cannot be searched."""
    return INDEX.visibility.publishable(file)


def _md_inline(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(text))


def draft_page(title: str, text: str) -> bytes:
    """Render a module markdown file as HTML so the overview can preview it and a role link can land on its heading."""
    blocks = []
    lines = text.splitlines()
    i = 0
    mermaid = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            body = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(html.escape(lines[i]))
                i += 1
            code = "\n".join(body)
            if lang == "mermaid":
                mermaid = True
                blocks.append(f'<pre class="mermaid">{code}</pre>')
            else:
                blocks.append(f"<pre>{code}</pre>")
            i += 1
            continue
        if stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            data = [r for r in rows if not all(set(c) <= set("-: ") and c for c in r)]
            if data:
                head = "".join(f"<th>{_md_inline(c)}</th>" for c in data[0])
                body = "".join("<tr>" + "".join(f"<td>{_md_inline(c)}</td>" for c in r) + "</tr>" for r in data[1:])
                blocks.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
            continue
        anchor = re.fullmatch(r'<a id="(role-[a-z0-9_-]+)"></a>', stripped)
        if anchor:
            if blocks and blocks[-1].startswith("<h2"):
                blocks[-1] = blocks[-1].replace("<h2>", f'<h2 id="{anchor.group(1)}">', 1)
            else:
                blocks.append(f'<a id="{anchor.group(1)}"></a>')
            i += 1
            continue
        if line.startswith("### "):
            blocks.append(f"<h3>{_md_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            blocks.append(f"<h2>{_md_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            blocks.append(f"<h1>{_md_inline(line[2:])}</h1>")
        elif stripped.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(f"<li>{_md_inline(lines[i].strip()[2:])}</li>")
                i += 1
            blocks.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif stripped.startswith(">"):
            blocks.append(f"<blockquote><p>{_md_inline(stripped.lstrip('>').strip())}</p></blockquote>")
        elif stripped:
            blocks.append(f"<p>{_md_inline(stripped)}</p>")
        i += 1
    diagram = ""
    if mermaid:
        diagram = '<script src="/static/mermaid.min.js"></script><script>mermaid.initialize({startOnLoad:true,securityLevel:"loose"});</script>'
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
body {{ font: 16px Segoe UI, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; }}
h1 {{ font-size: 1.6rem; }} h2 {{ margin-top: 2rem; }} pre {{ font: 13px Consolas, monospace; white-space: pre-wrap; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }} th, td {{ border: 1px solid #ccc; padding: 4px 8px; text-align: left; vertical-align: top; }}
a {{ color: #0b57d0; }}
</style></head><body>
{''.join(blocks)}
{diagram}
</body></html>"""
    return page.encode("utf-8")


def list_uploads(process_id=None):
    if not UPLOAD_DIR.is_dir():
        return []
    files = [f for f in UPLOAD_DIR.iterdir() if f.is_file() and not f.name.endswith(".meta.json")]
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    out = []
    for f in files:
        meta = {}
        try:
            meta = json.loads((UPLOAD_DIR / (f.name + ".meta.json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        if process_id and meta.get("process") != process_id:
            continue
        out.append({"name": f.name, "size": f.stat().st_size, "process": meta.get("process", ""),
                    "label": meta.get("label", ""),
                    "uploaded": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})
    return out


INDEX = CatalogIndex(COLLECTED)
