#!/usr/bin/env python3
"""
Local catalog viewer. Binds to 127.0.0.1 only.

    python viewer/server.py
    python viewer/server.py --check

The hierarchy (application, pillar, module) is data/collected/applications.yaml, with the Hub's publishing rules
(site_visibility.yaml hidden_in and redact) merged in by visibility.pillars_doc(). Catalogs, questions, answers and test scripts
(dist/web/output/by_application/<app>/<pillar>/<module>/*_test_scripts.yaml) are read from the repo on each reload (the Reload button, or a restart).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import yaml
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

REPO = Path(__file__).resolve().parents[2]
COLLECTED = REPO / "data" / "collected"
GEN = REPO / "local" / "generator"
sys.path.insert(0, str(GEN))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import process_markdown  # noqa: E402
from viewer_maps import build_map  # noqa: E402
from app_overview import app_overview_payload  # noqa: E402
from config_support import support_lines  # noqa: E402
from visibility import pillars_doc  # noqa: E402
import interview_answers  # noqa: E402
# The catalog index (tree, process records, scope flags and their change log) is shared with the Hub's static build.
import catalog_index  # noqa: E402
from catalog_index import (  # noqa: E402,F401  (re-exported: the handler and the tests use them from here)
    ANSWER_HISTORY, FLAGS, INDEX, OUTPUT, OUTPUT_TYPES, PDFS, TRAINING_TYPES, UPLOAD_DIR, CatalogIndex, ScopeLogError,
    _archimate_belongs, _publishable, _text, append_scope_log, draft_page, history_view, list_uploads, load_flags,
    load_steps_out, module_output_dir, module_output_files, module_training, now_stamp, pdf_offset, read_answer_history,
    read_scope_log, resolve_attestations, save_flags, scope_entries, split_meta, tier_order,
)

# REX has the answer and questionnaire readers that catalog_index loads when present: stop here if one did not load,
# rather than run the laptop app without questions or answers.
for _reader in ("read_answer_book", "read_questionnaire_book", "question_items"):
    if getattr(catalog_index, _reader) is None:
        raise ImportError(f"catalog_index.{_reader} is missing: answers.py, questionnaire_workbook.py or "
                          "render_questionnaire.py did not load")

STATIC = Path(__file__).resolve().parent / "static"
# Set by --admin. Without it the viewer behaves as the non-administrator view: processes marked admin_only are
# hidden and the scope and visibility flags cannot be changed.
ADMIN = False
# Hosted mode (ERP_VIEWER_AUTH=proxy): a reverse proxy in front of the viewer signs users in and passes the user name in
# a header. Administrators are the names in ERP_VIEWER_ADMINS (comma separated, case-insensitive). The header is trusted
# only from the addresses in ERP_VIEWER_TRUSTED_PROXIES. Regenerate and upload run the local generators, so they are
# off in hosted mode unless ERP_VIEWER_ALLOW_REGENERATE=1.
AUTH_MODE = os.environ.get("ERP_VIEWER_AUTH", "local").strip().lower()
USER_HEADER = os.environ.get("ERP_VIEWER_USER_HEADER", "X-Forwarded-User")
ADMIN_USERS = {u.strip().lower() for u in os.environ.get("ERP_VIEWER_ADMINS", "").split(",") if u.strip()}
TRUSTED_PROXIES = {a.strip() for a in os.environ.get("ERP_VIEWER_TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if a.strip()}
ALLOW_REGENERATE = AUTH_MODE != "proxy" or os.environ.get("ERP_VIEWER_ALLOW_REGENERATE") == "1"
# Release 1 of the hosted copy is read only: with ERP_VIEWER_READ_ONLY=1 (the default in hosted mode) no scope flag,
# answer, upload or regenerate is accepted from anyone. Administrators still see admin_only processes and can reload.
READ_ONLY = os.environ.get("ERP_VIEWER_READ_ONLY", "1" if AUTH_MODE == "proxy" else "0") == "1"
HOST = os.environ.get("ERP_VIEWER_HOST", "127.0.0.1")
PORT = int(os.environ.get("ERP_VIEWER_PORT", "8765"))
ANSWER_LOCK = threading.Lock()
ANSWER_FIELDS = {
    "Answer": 50000,
    "Evidence / Interview Notes": 50000,
    "Respondent": 500,
    "Interview Date": 10,
    "Answer Source": 100,
    "Agrees with Fact(s)?": 20,
    "Disagreement Detail": 50000,
    "Carry into Oracle?": 40,
    "Re-stamp?": 3,
}
ANSWER_CHOICES = {
    "Answer Source": {"", "BA", "AI-assisted (BA reviewed)", "AI-conducted (respondent confirmed)"},
    "Agrees with Fact(s)?": {"", "Yes", "No", "Partly", "n/a"},
    "Carry into Oracle?": {"", "Yes - as is", "Yes - changed", "No - interim only", "Undecided"},
    "Re-stamp?": {"", "Yes"},
}


HISTORY_LOCK = threading.Lock()


class AnswerSaveError(ValueError):
    pass


class AnswerHistoryError(OSError):
    """The workbook was updated but the answer could not be added to the answer history."""


def record_answer(question_id: str, module: str, before: dict, after: dict, path: Path = None) -> list:
    """Add a received answer to the history and return the entries added. Nothing is ever removed or rewritten.

    Answers typed before the history existed are kept: when a question has no history yet and the workbook row held an
    answer, that row is added first as a baseline entry with no received time. Saving the same values again adds
    nothing."""
    path = path or ANSWER_HISTORY
    with HISTORY_LOCK:
        entries = read_answer_history(path).get(question_id, [])
        added = []
        if not entries and any(before.values()):
            added.append({"question_id": question_id, "module": module, "seq": 1, "received_at": None,
                          "baseline": True, "fields": before})
        last = (entries[-1]["fields"] if entries else added[-1]["fields"] if added else {})
        if any(after.get(f, "") != last.get(f, "") for f in after) or (not entries and not added and any(after.values())):
            added.append({"question_id": question_id, "module": module, "seq": len(entries) + len(added) + 1,
                          "received_at": now_stamp(), "baseline": False, "fields": after})
        if added:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(path, "a", encoding="utf-8", newline="\n") as handle:
                    handle.write("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in added))
            except OSError as exc:
                raise AnswerHistoryError(str(exc)) from exc
        return added


def save_answer(path: Path, question_id: str, updates: dict) -> dict:
    """Update only BA input columns in an existing answer workbook, preserving pipeline fields. Returns the input
    columns {"before": ..., "after": ...} so the caller can add the answer to the history."""
    if not path.is_file():
        raise AnswerSaveError("The answer workbook does not exist. Run the discovery pipeline, then reload the viewer.")
    if not isinstance(updates, dict) or not updates:
        raise AnswerSaveError("Provide at least one answer field to save.")
    unknown = set(updates) - ANSWER_FIELDS.keys()
    if unknown:
        raise AnswerSaveError(f"Unsupported answer fields: {', '.join(sorted(unknown))}.")

    clean = {}
    for field, value in updates.items():
        if not isinstance(value, str):
            raise AnswerSaveError(f"{field} must be text.")
        if len(value) > ANSWER_FIELDS[field]:
            raise AnswerSaveError(f"{field} exceeds the {ANSWER_FIELDS[field]} character limit.")
        if field == "Interview Date" and value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise AnswerSaveError("Interview Date must use YYYY-MM-DD format.") from exc
        if field in ANSWER_CHOICES and value not in ANSWER_CHOICES[field]:
            raise AnswerSaveError(f"{field} has an unsupported value.")
        clean[field] = value or None

    with ANSWER_LOCK:
        original_stat = path.stat()
        original_version = (original_stat.st_mtime_ns, original_stat.st_size)
        temp_path = None
        try:
            workbook = load_workbook(path)
            if "Answers" not in workbook.sheetnames:
                raise AnswerSaveError("The workbook has no Answers sheet.")
            sheet = workbook["Answers"]
            headers = {cell.value: cell.column for cell in sheet[1] if cell.value}
            if "Question ID" not in headers:
                raise AnswerSaveError("The Answers sheet has no Question ID column.")
            missing_fields = set(clean) - headers.keys()
            if missing_fields:
                raise AnswerSaveError(f"The Answers sheet is missing columns: {', '.join(sorted(missing_fields))}.")
            matches = [
                row for row in range(2, sheet.max_row + 1)
                if str(sheet.cell(row, headers["Question ID"]).value or "") == question_id
            ]
            if not matches:
                raise AnswerSaveError("That question is not in the answer workbook. Run the discovery pipeline, then reload.")
            if len(matches) > 1:
                raise AnswerSaveError("The answer workbook contains duplicate rows for that question; no changes were saved.")

            row = matches[0]
            before = {f: _text(sheet.cell(row, headers[f]).value) for f in ANSWER_FIELDS if f in headers}
            for field, value in clean.items():
                sheet.cell(row, headers[field]).value = value
            after = {**before, **{f: v or "" for f, v in clean.items()}}

            backup_dir = path.parent / ".backup"
            backup_dir.mkdir(exist_ok=True)
            backup = backup_dir / (
                f"{path.stem}_viewer_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}{path.suffix}"
            )
            shutil.copy2(path, backup)

            fd, temp_name = tempfile.mkstemp(prefix=f".{path.stem}_", suffix=".tmp.xlsx", dir=path.parent)
            os.close(fd)
            temp_path = Path(temp_name)
            workbook.save(temp_path)

            current_stat = path.stat()
            if (current_stat.st_mtime_ns, current_stat.st_size) != original_version:
                raise AnswerSaveError("The answer workbook changed while saving. Reload and try again.")
            os.replace(temp_path, path)
            temp_path = None
            return {"before": before, "after": after}
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


MAX_UPLOAD = 25 * 1024 * 1024
UPLOAD_TYPES = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv", ".txt", ".md", ".pptx", ".png", ".jpg", ".jpeg", ".json", ".yaml", ".yml", ".vsdx", ".msg", ".eml"}
OUTPUT_DOWNLOAD = {".xlsx", ".vsdx", ".xml"}
# Only PDF and video open in the browser. HTML from a training folder would run on the admin page's origin, so it downloads.
TRAINING_ATTACH = {".html", ".docx", ".pptx", ".xlsx", ".zip"}
OUTPUT_FORMATS = ("xlsx", "archimate", "mermaid", "bpmn", "vsdx")
_regen_guard = threading.Lock()
_regen_busy: set[str] = set()


def build_regenerate_command(module_id: str, formats: list, discovery: Path, collected: Path, xsd: Path) -> list[str]:
    """rexflow command that regenerates the selected output types for one registered catalog."""
    chosen = []
    for fmt in formats:
        if fmt not in OUTPUT_FORMATS:
            raise ValueError(f"Unknown output type {fmt}.")
        if fmt not in chosen:
            chosen.append(fmt)
    if not chosen:
        raise ValueError("Select at least one output type.")
    doc = yaml.safe_load(discovery.read_text(encoding="utf-8")) or {}
    want = module_id.upper()
    catalog = None
    for entry in doc.get("catalogs") or []:
        rel = str(entry.get("catalog") or "").replace("\\", "/")
        if Path(rel).stem.upper() == want:
            catalog = (collected / rel).resolve()
            break
    if catalog is None or not catalog.is_file():
        raise KeyError(module_id)
    roles = (collected / str(doc.get("roles") or "roles/oracle_roles.yaml").replace("\\", "/")).resolve()
    cmd = [sys.executable, str(GEN / "rexflow.py"), "--catalog", str(catalog), "--roles", str(roles),
           "--formats", ",".join(chosen)]
    if (xsd / "BPMN20.xsd").is_file() and (xsd / "archimate3_Diagram.xsd").is_file() and {"bpmn", "archimate"} & set(chosen):
        cmd += ["--xsd", str(xsd)]
    if "archimate" in chosen and (xsd / "archi-5.7").is_dir():
        cmd += ["--archi-rules", str(xsd / "archi-5.7")]
    return cmd


def regenerate_module(module_id: str, formats: list) -> str:
    """Run the generator for one module. Raises KeyError, ValueError, or RuntimeError."""
    key = module_id.upper()
    with _regen_guard:
        if key in _regen_busy:
            raise RuntimeError(f"{key} is already being regenerated.")
        _regen_busy.add(key)
    try:
        cmd = build_regenerate_command(key, formats, COLLECTED / "discovery.yaml", COLLECTED, OUTPUT / "archi" / "xsd")
        try:
            result = subprocess.run(cmd, cwd=str(GEN), capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Regeneration of {key} timed out.") from exc
        wrote = [line for line in (result.stdout or "").splitlines() if line.startswith("wrote ")]
        if result.returncode != 0:
            detail = ((result.stderr or result.stdout or "Generation failed.").strip())[-500:]
            raise RuntimeError(detail or "Generation failed.")
        return f"Regenerated {len(wrote)} file{'s' if len(wrote) != 1 else ''}."
    finally:
        with _regen_guard:
            _regen_busy.discard(key)


def module_output_file(app_id: str, module_id: str, rel: str) -> Path | None:
    root = module_output_dir(app_id, module_id)
    if root is None:
        return None
    rel = unquote(rel).replace("\\", "/").lstrip("/")
    parts = rel.split("/")
    if len(parts) == 1:
        group, name = "", parts[0]
    elif len(parts) == 2 and parts[0] in ("bpmn", "preview"):
        group, name = parts
    elif parts[0] == "Training" and len(parts) in (2, 3) and all(re.fullmatch(r"[\w.\- ]+", part) for part in parts[1:]):
        folder = (root / "Training").resolve()
        file = (folder.joinpath(*parts[1:])).resolve()
        if file.is_file() and file.is_relative_to(folder) and file.suffix.lower() in TRAINING_TYPES:
            return file
        return None
    elif len(parts) == 2 and parts[0] == "archimate" and _archimate_belongs(app_id, module_id, parts[1]):
        folder = (OUTPUT / "archimate").resolve()
        file = (folder / parts[1]).resolve()
        if file.is_file() and file.is_relative_to(folder):
            return file
        return None
    else:
        return None
    if not name or name.startswith(".") or Path(name).suffix.lower() not in OUTPUT_TYPES:
        return None
    file = (root / group / name).resolve() if group else (root / name).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        return None
    return file


def safe_upload_name(raw):
    name = re.sub(r"[^\w.-]+", "_", Path(raw.replace("\\", "/")).name).strip("._")
    return name[:100]


class Handler(BaseHTTPRequestHandler):
    @property
    def user(self) -> str:
        """The signed-in user name from the proxy header, or "" (local mode, no header, or an untrusted sender)."""
        if AUTH_MODE != "proxy" or self.client_address[0] not in TRUSTED_PROXIES:
            return ""
        return self.headers.get(USER_HEADER, "").strip()

    @property
    def admin(self) -> bool:
        """Local mode: the --admin flag. Hosted mode: the proxy-supplied user is listed in ERP_VIEWER_ADMINS."""
        if AUTH_MODE != "proxy":
            return ADMIN
        return self.user.lower() in ADMIN_USERS

    @property
    def editable(self) -> bool:
        """Whether this request may change anything: an administrator, and the copy is not read only."""
        return self.admin and not READ_ONLY

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", (STATIC / "index.html").read_bytes())
            return
        if path == "/roles":
            self._send(200, "text/html; charset=utf-8", (STATIC / "roles.html").read_bytes())
            return
        if path == "/tiles":
            self._send(200, "text/html; charset=utf-8", (STATIC / "tiles.html").read_bytes())
            return
        if path == "/tests":
            self._send(200, "text/html; charset=utf-8", (STATIC / "tests.html").read_bytes())
            return
        if path == "/about":
            self._send(200, "text/html; charset=utf-8", (STATIC / "about.html").read_bytes())
            return
        if path == "/applications":
            self._send(200, "text/html; charset=utf-8", (STATIC / "applications.html").read_bytes())
            return
        if path == "/api/app-overview":
            self._json(app_overview_payload(INDEX.pillar_apps, INDEX.public_tree(self.admin)["applications"],
                                            visibility=INDEX.visibility))
            return
        if path == "/releases":
            self._send(200, "text/html; charset=utf-8", (STATIC / "releases.html").read_bytes())
            return
        if path == "/uploads":
            self._send(200, "text/html; charset=utf-8", (STATIC / "uploads.html").read_bytes())
            return
        if path.startswith("/uploads/files/"):
            name = unquote(path[len("/uploads/files/"):])
            file = UPLOAD_DIR / name
            if not re.fullmatch(r"[\w.-]+", name) or name.endswith(".meta.json") or not file.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(file.stat().st_size))
            self.end_headers()
            self.wfile.write(file.read_bytes())
            return
        if path == "/api/uploads":
            self._json({"admin": self.editable, "max_bytes": MAX_UPLOAD, "files": list_uploads()})
            return
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            file = (STATIC / rel).resolve()
            if not str(file).startswith(str(STATIC.resolve())) or not file.is_file():
                self.send_error(404)
                return
            kind = "text/css; charset=utf-8" if file.suffix == ".css" else "text/javascript; charset=utf-8"
            if file.suffix == ".png":
                kind = "image/png"
            if file.suffix == ".js" and file.name.startswith("mermaid"):
                kind = "text/javascript; charset=utf-8"
            self._send(200, kind, file.read_bytes())
            return
        if path.startswith("/pdf/"):
            name = unquote(path[len("/pdf/"):])
            file = PDFS / name
            if not re.fullmatch(r"[\w.-]+\.pdf", name) or not file.is_file():
                self.send_error(404)
                return
            self._send(200, "application/pdf", file.read_bytes())
            return
        if path == "/maps":
            self._send(200, "text/html; charset=utf-8", (STATIC / "maps.html").read_bytes())
            return
        if path == "/api/map":
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            page = build_map(INDEX.public_tree(self.admin), q.get("kind", "home"), q.get("app", ""), q.get("pillar", ""),
                             q.get("module", ""), q.get("scope") == "1")
            if page is None:
                self._json({"error": "Unknown map"}, 404)
                return
            self._json(page)
            return
        if path == "/qa":
            self._send(200, "text/html; charset=utf-8", (STATIC / "qa.html").read_bytes())
            return
        if path == "/interview":
            self._send(200, "text/html; charset=utf-8", (STATIC / "interview.html").read_bytes())
            return
        if path == "/api/interview":
            self._json({**interview_answers.overview(), "editable": self.editable})
            return
        if path.startswith("/api/interview/"):
            module_id = unquote(path[len("/api/interview/"):])
            detail = interview_answers.detail(module_id)
            if detail is None:
                self._json({"error": "No interview questions for that module."}, 404)
                return
            self._json({**detail, "editable": self.editable})
            return
        if path.startswith("/interview/files/"):
            parts = [unquote(part) for part in path[len("/interview/files/"):].split("/") if part]
            if len(parts) != 2:
                self.send_error(404)
                return
            file = interview_answers.attachment_file(parts[0], parts[1])
            if file is None:
                self.send_error(404)
                return
            body = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", f'attachment; filename="{file.name}"')
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/qa":
            self._json({**INDEX.qa_overview(self.admin), "admin": self.editable})
            return
        if path.startswith("/api/qa/"):
            detail = INDEX.qa_module(unquote(path[len("/api/qa/"):]), self.admin)
            if detail is None:
                self._json({"error": "No questions for that module"}, 404)
                return
            self._json({**detail, "admin": self.editable})
            return
        if path == "/api/scope-changes":
            if not self.admin:
                self._json({"error": "Only administrators can read the scope change log."}, 403)
                return
            query = parse_qs(urlparse(self.path).query)
            try:
                limit = int(query.get("limit", ["200"])[0])
            except ValueError:
                limit = 200
            self._json({"changes": read_scope_log((query.get("process", [""])[0] or None), min(limit, 2000))})
            return
        if path == "/api/tree":
            self._json({**INDEX.public_tree(self.admin), "admin": self.editable})
            return
        if path == "/api/roles":
            self._json(INDEX.public_roles(self.admin))
            return
        if path == "/api/releases":
            self._json(INDEX.release_report())
            return
        if path == "/api/tests":
            self._json(INDEX.public_tests(self.admin))
            return
        if path.startswith("/output/published/"):
            parts = [unquote(part) for part in path[len("/output/published/"):].split("/") if part]
            if len(parts) < 3:
                self.send_error(404)
                return
            app_id, module_id, *rest = parts
            file = module_output_file(app_id, module_id, "/".join(rest))
            if file is None or not _publishable(file):
                self.send_error(404)
                return
            if file.suffix.lower() == ".md":
                body = draft_page(file.stem, INDEX.visibility.redact(file.read_text(encoding="utf-8")))
                kind = "text/html; charset=utf-8"
            elif file.suffix.lower() in (".bpmn", ".html") and INDEX.visibility.terms:
                body = INDEX.visibility.redact(file.read_text(encoding="utf-8", errors="replace")).encode("utf-8")
                kind = (OUTPUT_TYPES.get(file.suffix.lower()) or TRAINING_TYPES.get(file.suffix.lower())
                        or "application/xml; charset=utf-8")
            else:
                body = file.read_bytes()
                kind = (OUTPUT_TYPES.get(file.suffix.lower()) or TRAINING_TYPES.get(file.suffix.lower())
                        or "application/xml; charset=utf-8")  # ArchiMate model
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("X-Content-Type-Options", "nosniff")
            disposition = "attachment" if file.suffix.lower() in OUTPUT_DOWNLOAD or (
                "Training" in file.parts and file.suffix.lower() in TRAINING_ATTACH) else "inline"
            self.send_header("Content-Disposition", f'{disposition}; filename="{file.name}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/process/") and path.endswith(".md"):
            # The process as Markdown that can be loaded as a prompt (process_markdown.py); the static site pregenerates it.
            detail = INDEX.process(unquote(path[len("/api/process/"):-3]), self.admin)
            if detail is None or detail.get("overview"):
                self._json({"error": "Unknown process"}, 404)
                return
            known = {pid for pid in INDEX._procs if not INDEX.hidden(pid, self.admin)}
            text = process_markdown.render(detail, known, questions=detail.get("questions"))
            # Hub links point at the local viewer, where a process opens at /#<ID>.
            text = text.replace("](process.html#", "](/#")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{detail["id"]}.md"')
            body = text.encode("utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/process/"):
            detail = INDEX.process(unquote(path[len("/api/process/"):]), self.admin)
            if detail is None:
                self._json({"error": "Unknown process"}, 404)
                return
            self._json(detail)
            return
        self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        interview_post = re.fullmatch(
            r"/api/interview/([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)/((?:SHARED|[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)-CFG-\d+)(/attachment)?",
            path,
        )
        if interview_post:
            if not self.editable:
                self._json({"error": "Only administrators can record interview answers."}, 403)
                return
            module_id, item_id, attachment = interview_post.groups()
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if attachment:
                if length <= 0 or length > MAX_UPLOAD:
                    self._json({"error": f"The file must be between 1 byte and {MAX_UPLOAD // 1048576} MB."}, 413)
                    return
                data = self.rfile.read(length)
                if len(data) != length:
                    self._json({"error": "The upload was incomplete."}, 400)
                    return
                name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
                try:
                    record = interview_answers.save_attachment(module_id, item_id, name, data)
                except ValueError as exc:
                    self._json({"error": str(exc)}, 400)
                    return
                except OSError as exc:
                    print(f"Interview attachment failed for {item_id}: {exc}", flush=True)
                    self._json({"error": "The file could not be saved."}, 500)
                    return
                self._json({"ok": True, "attachment": record})
                return
            if length <= 0 or length > 20000:
                self._json({"error": "The answer must be between 1 and 20000 bytes."}, 413)
                return
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                self._json({"error": "Content-Type must be application/json."}, 415)
                return
            try:
                payload = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"error": "The request body is not valid JSON."}, 400)
                return
            if not isinstance(payload, dict) or "answer" not in payload:
                self._json({"error": "Send {\"answer\": \"...\"}."}, 400)
                return
            try:
                saved = interview_answers.save_answer(module_id, item_id, str(payload.get("answer") or ""))
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except OSError as exc:
                print(f"Interview answer failed for {item_id}: {exc}", flush=True)
                self._json({"error": "The answer could not be saved."}, 500)
                return
            self._json({"ok": True, "answer": saved})
            return
        if path == "/api/reload":
            if AUTH_MODE == "proxy" and not self.admin:
                self._json({"error": "Only administrators can reload."}, 403)
                return
            INDEX.reload()
            self._json({**INDEX.public_tree(self.admin), "admin": self.editable})
            return
        if path == "/api/regenerate":
            if not self.editable or not ALLOW_REGENERATE:
                self._json({"error": "Only administrators can regenerate output, and not on a hosted copy."}, 403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if length <= 0 or length > 2000:
                self._json({"error": "The request body must be between 1 and 2000 bytes."}, 413)
                return
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                self._json({"error": "Content-Type must be application/json."}, 415)
                return
            try:
                payload = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"error": "The request body is not valid JSON."}, 400)
                return
            if not isinstance(payload, dict) or not isinstance(payload.get("module"), str) or not isinstance(payload.get("formats"), list):
                self._json({"error": "Send {\"module\": \"C2C\", \"formats\": [\"xlsx\"]}."}, 400)
                return
            try:
                message = regenerate_module(payload["module"].strip(), payload["formats"])
            except KeyError:
                self._json({"error": "Unknown module."}, 404)
                return
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except RuntimeError as exc:
                code = 409 if "already being regenerated" in str(exc) else 500
                self._json({"error": str(exc)}, code)
                return
            self._json({"ok": True, "message": message})
            return
        if path == "/api/upload":
            if not self.editable or not ALLOW_REGENERATE:
                self._json({"error": "Only administrators can upload documents, and not on a hosted copy."}, 403)
                return
            query = parse_qs(urlparse(self.path).query)
            name = safe_upload_name(query.get("name", [""])[0])
            process_id = query.get("process", [""])[0].strip()
            label = query.get("label", [""])[0].strip()[:120]
            if process_id and INDEX.process(process_id, True) is None:
                self._json({"error": f"Unknown process {process_id}."}, 400)
                return
            if process_id and not label:
                label = "Custom version"
            if not name or Path(name).suffix.lower() not in UPLOAD_TYPES:
                self._json({"error": "Unsupported or missing file name. Allowed: " + ", ".join(sorted(UPLOAD_TYPES))}, 400)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if length <= 0 or length > MAX_UPLOAD:
                self._json({"error": f"The file must be between 1 byte and {MAX_UPLOAD // 1048576} MB."}, 413)
                return
            data = self.rfile.read(length)
            if len(data) != length:
                self._json({"error": "The upload was incomplete."}, 400)
                return
            try:
                UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
                stored = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{name}"
                target = UPLOAD_DIR / stored
                with open(target, "xb") as fh:
                    fh.write(data)
                if process_id:
                    (UPLOAD_DIR / (stored + ".meta.json")).write_text(
                        json.dumps({"process": process_id, "label": label}), encoding="utf-8")
            except (OSError, FileExistsError) as exc:
                print(f"Upload failed for {name}: {exc}", flush=True)
                self._json({"error": "The file could not be saved."}, 500)
                return
            self._json({"ok": True, "name": stored, "size": length, "process": process_id})
            return
        if path.startswith("/api/module-flags/") or path.startswith("/api/area-flags/"):
            if not self.editable:
                self._json({"error": "Only administrators can change scope or visibility."}, 403)
                return
            is_area = path.startswith("/api/area-flags/")
            module_id = unquote(path[len("/api/area-flags/" if is_area else "/api/module-flags/"):])
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if content_length <= 0 or content_length > 1000:
                self._json({"error": "The request body must be between 1 and 1000 bytes."}, 413)
                return
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                self._json({"error": "Content-Type must be application/json."}, 415)
                return
            try:
                payload = json.loads(self.rfile.read(content_length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"error": "The request body is not valid JSON."}, 400)
                return
            try:
                payload, meta = split_meta(payload, self.user) if isinstance(payload, dict) else (payload, {})
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            if not isinstance(payload, dict) or set(payload) != {"in_scope"}:
                self._json({"error": "Send {\"in_scope\": true/false} and optionally reason and approved_by."}, 400)
                return
            try:
                if is_area:
                    count = INDEX.set_area_scope(module_id, payload["in_scope"], meta)
                else:
                    count = INDEX.set_module_scope(module_id, payload["in_scope"], meta)
            except KeyError:
                self._json({"error": "Unknown area" if is_area else "Unknown module"}, 404)
                return
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except ScopeLogError as exc:
                print(f"Scope change log failed for {module_id}: {exc}", flush=True)
                self._json({"error": "The scope was changed, but the change could not be written to the change log."}, 500)
                return
            except OSError as exc:
                print(f"Flag save failed for module {module_id}: {exc}", flush=True)
                self._json({"error": "The flags file could not be saved."}, 500)
                return
            self._json({"ok": True, "in_scope": payload["in_scope"], "processes": count})
            return
        if path.startswith("/api/flags/"):
            if not self.editable:
                self._json({"error": "Only administrators can change scope or visibility."}, 403)
                return
            process_id = unquote(path[len("/api/flags/"):])
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if content_length <= 0 or content_length > 1000:
                self._json({"error": "The request body must be between 1 and 1000 bytes."}, 413)
                return
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                self._json({"error": "Content-Type must be application/json."}, 415)
                return
            try:
                payload = json.loads(self.rfile.read(content_length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"error": "The request body is not valid JSON."}, 400)
                return
            if not isinstance(payload, dict):
                self._json({"error": "The request body must be a JSON object."}, 400)
                return
            try:
                payload, meta = split_meta(payload, self.user)
                flag = INDEX.set_flag(process_id, payload, meta)
            except KeyError:
                self._json({"error": "Unknown process"}, 404)
                return
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except ScopeLogError as exc:
                print(f"Scope change log failed for {process_id}: {exc}", flush=True)
                self._json({"error": "The scope was changed, but the change could not be written to the change log."}, 500)
                return
            except OSError as exc:
                print(f"Flag save failed for {process_id}: {exc}", flush=True)
                self._json({"error": "The flags file could not be saved."}, 500)
                return
            self._json({"ok": True, **flag})
            return
        if path.startswith("/api/answer/") and READ_ONLY:
            self._json({"error": "This copy is read only; answers cannot be saved."}, 403)
            return
        if path.startswith("/api/answer/"):
            question_id = unquote(path[len("/api/answer/"):])
            answer_path = INDEX.answer_paths.get(question_id)
            if answer_path is None:
                self._json({"error": "That question is not part of a registered module."}, 404)
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json({"error": "Invalid Content-Length."}, 400)
                return
            if content_length <= 0 or content_length > 150000:
                self._json({"error": "The request body must be between 1 and 150000 bytes."}, 413)
                return
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                self._json({"error": "Content-Type must be application/json."}, 415)
                return
            try:
                payload = json.loads(self.rfile.read(content_length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"error": "The request body is not valid JSON."}, 400)
                return
            if not isinstance(payload, dict):
                self._json({"error": "The request body must be a JSON object."}, 400)
                return
            try:
                saved = save_answer(answer_path, question_id, payload.get("updates"))
                added = record_answer(question_id, answer_path.stem.removesuffix("_answers"),
                                      saved["before"], saved["after"])
            except AnswerHistoryError as exc:
                print(f"Answer history failed for {question_id}: {exc}", flush=True)
                INDEX.reload()
                self._json({"error": "The answer was saved to the workbook, but it could not be added to the answer "
                                     "history. Do not retype it; ask for the history file to be checked."}, 500)
                return
            except AnswerSaveError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except PermissionError:
                self._json({"error": "The answer workbook could not be replaced. Close it in Excel and retry."}, 423)
                return
            except FileNotFoundError:
                self._json({"error": "The answer workbook was removed. Run the discovery pipeline, then reload."}, 409)
                return
            except (OSError, InvalidFileException, zipfile.BadZipFile) as exc:
                print(f"Answer save failed for {question_id}: {exc}", flush=True)
                self._json({"error": "The answer workbook could not be read or saved. No success was reported."}, 500)
                return
            INDEX.reload()
            received = next((e["received_at"] for e in reversed(added) if e["received_at"]), None)
            self._json({
                "ok": True,
                "added": bool(received),
                "received_at": received,
                "message": ("Saved and added to the answer history at " + received + "." if received else
                            "Nothing changed, so no new answer was added.")
                           + " Answer status and staleness are updated by the next discovery pipeline run.",
            })
            return
        self.send_error(404)

    def log_message(self, fmt, *args):
        if args and str(args[1]).startswith("2"):
            return
        super().log_message(fmt, *args)

    def _json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body)

    def _send(self, status, content_type, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.end_headers()
        self.wfile.write(body)


def check() -> int:
    INDEX.reload()
    n_mod = n_proc = n_q = 0
    for app in INDEX.tree_payload["applications"]:
        if not app["pillars"]:
            print(f"{app['name']}: {app['status']}, no catalogs yet")
        for line in support_lines(app["name"], app.get("config_support")):
            print(line)
        for pillar in app["pillars"]:
            mods = pillar["modules"]
            procs = sum(len(module.get("overview") or []) + sum(len(area["processes"]) for area in module["areas"]) for module in mods)
            n_mod += len(mods)
            n_proc += procs
            print(f"{app['name']} / {pillar['name']}: {len(mods)} modules, {procs} processes")
    for proc in INDEX._procs.values():
        n_q += len(proc["questions"])
    n_ts = sum(len(proc.get("test_scripts") or []) for proc in INDEX._procs.values())
    print(f"question links: {n_q}; questions outside a catalog module: {len(INDEX.orphan_questions)}; "
          f"test scripts: {n_ts}")
    for err in INDEX.errors:
        print("ERROR", err)
    return 1 if INDEX.errors else 0


def main(argv=None):
    global ADMIN
    argv = argv if argv is not None else sys.argv[1:]
    ADMIN = "--admin" in argv
    if "--check" in argv:
        return check()
    # Bind before loading so a second copy fails fast. Address reuse is off: on Windows it lets two servers share the
    # port, and requests then reach whichever copy (possibly running older code) the OS picks.
    ThreadingHTTPServer.allow_reuse_address = False
    try:
        httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        print(f"Port {PORT} is already in use. Another viewer is probably running; stop it first.", flush=True)
        return 1
    print("Loading catalogs...", flush=True)
    INDEX.reload()
    if AUTH_MODE == "proxy":
        print(f"Hosted mode on http://{HOST}:{PORT}/ ; user from {USER_HEADER} (trusted from {sorted(TRUSTED_PROXIES)}); "
              f"{len(ADMIN_USERS)} administrator(s); regenerate/upload {'on' if ALLOW_REGENERATE else 'off'}; {'READ ONLY' if READ_ONLY else 'editable'}", flush=True)
        if not ADMIN_USERS:
            print("WARNING: ERP_VIEWER_ADMINS is empty, so nobody can change scope.", flush=True)
    else:
        print(f"Open http://{HOST}:{PORT}/  (this machine only, {'administrator' if ADMIN else 'non-administrator'} view)",
              flush=True)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
