"""Checks for the read-only site in dist/web: file types, confidential content, links, and fit-gap columns.

Each check returns a list of problem strings; an empty list means the check passed. The exporter fails the build
when any list is not empty (safety checks) or reports warnings (stray training files).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote

# Only these file types may be in the site. Anything else (.py, .yaml, .jsonl, .pyc, ...) fails the build.
ALLOWED_EXTENSIONS = {
    ".html", ".js", ".css", ".json", ".png", ".svg", ".pdf", ".docx", ".pptx", ".xlsx", ".mp4", ".zip",
    ".bpmn", ".vsdx", ".xml", ".txt", ".config", ".csv",
}
# Markdown is allowed in one place only: the process files that Export Markdown downloads (process_markdown.py).
MARKDOWN_DIR = "data/process/"


def allowed_file(rel: str) -> bool:
    """rel is the path inside the site, with forward slashes."""
    suffix = ("." + rel.rsplit(".", 1)[-1].lower()) if "." in rel.rsplit("/", 1)[-1] else ""
    return suffix in ALLOWED_EXTENSIONS or (suffix == ".md" and rel.startswith(MARKDOWN_DIR) and rel.count("/") == 2)


# Keys that carry answers, questions, uploads or administrator flags. None may appear in any site JSON.
FORBIDDEN_KEYS = {
    "questions", "question_count", "answered_count", "answer", "answers", "answer_source", "respondent",
    "interview_date", "evidence", "agrees_with_facts", "disagreement_detail", "carry_into_oracle", "re_stamp",
    "custom_versions", "admin_only",
}
# Path fragments that must never be published.
FORBIDDEN_PARTS = {"answers", "uploaded", "prefill", "facts", "scope_changes.jsonl", "interview", "__pycache__", ".backup"}
# Fit-gap columns that hold answers. A workbook with any of these is not published.
ANSWER_COLUMN = re.compile(r"answer|respondent|interview", re.I)


def check_extensions(site: Path) -> list:
    problems = []
    for path in sorted(p for p in site.rglob("*") if p.is_file()):
        if not allowed_file(path.relative_to(site).as_posix()):
            problems.append(f"file type not allowed in the site: {path.relative_to(site).as_posix()}")
        rel_parts = {part.lower() for part in path.relative_to(site).parts[:-1]}
        for bad in FORBIDDEN_PARTS & rel_parts:
            problems.append(f"folder not allowed in the site ({bad}): {path.relative_to(site).as_posix()}")
    return problems


def _walk_keys(value, found: set):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in FORBIDDEN_KEYS:
                found.add(key)
            _walk_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _walk_keys(item, found)


def check_json_keys(site: Path) -> list:
    problems = []
    for path in sorted((site / "data").rglob("*.json")):
        found: set = set()
        try:
            _walk_keys(json.loads(path.read_text(encoding="utf-8")), found)
        except ValueError as exc:
            problems.append(f"{path.relative_to(site).as_posix()}: not valid JSON ({exc})")
            continue
        if found:
            problems.append(f"{path.relative_to(site).as_posix()}: forbidden keys {sorted(found)}")
    return problems


# A process or step ID in the CMDB files: PRC:<process id> or STP:<process id>/<step id> (cmdb.py).
_CMDB_PROCESS = re.compile(r'(?:PRC|STP):([^"/,\r\n]+)')


def check_admin_only(site: Path, admin_ids: set) -> list:
    """No process marked admin-only may appear as a file, or in the tree, or in a roles or training list."""
    problems = []
    for pid in sorted(admin_ids):
        if (site / "data" / "process" / f"{safe_name(pid)}.json").exists():
            problems.append(f"admin-only process {pid} has a process file")
    if admin_ids:
        for name in ("tree.json", "roles.json", "training.json", "roles_index.json", "home.json", "projects.json", "identity.json"):
            text = (site / "data" / name).read_text(encoding="utf-8") if (site / "data" / name).exists() else ""
            for pid in sorted(admin_ids):
                if f'"{pid}"' in text:
                    problems.append(f"admin-only process {pid} appears in data/{name}")
        # Each project's work items (projects.py work_items) name its processes by their ID.
        for path in sorted((site / "data" / "projects").glob("*.json")):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pid in sorted(admin_ids):
                if f'"{pid}"' in text:
                    problems.append(f"admin-only process {pid} appears in data/projects/{path.name}")
        # The CMDB files (cmdb.py) name a process as PRC:<id> and a step as STP:<id>/<step>.
        for path in sorted((site / "data" / "cmdb").glob("*.json")) + sorted((site / "output" / "cmdb").glob("*.csv")):
            named = set(_CMDB_PROCESS.findall(path.read_text(encoding="utf-8", errors="ignore")))
            for pid in sorted(named & set(admin_ids)):
                problems.append(f"admin-only process {pid} appears in {path.relative_to(site).as_posix()}")
    return problems


def check_secret_text(site: Path, secrets: list) -> list:
    """No known answer text (40 characters or longer) may appear in any text file of the site."""
    secrets = [s for s in secrets if len(s) >= 40]
    if not secrets:
        return []
    problems = []
    for path in site.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".json", ".html", ".js", ".txt", ".xml", ".bpmn"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for secret in secrets:
            if secret in text:
                problems.append(f"{path.relative_to(site).as_posix()} contains answer text: {secret[:50]!r}")
                break
    return problems


def safe_name(identifier: str) -> str:
    """File-name form of an ID. Must match fileName() in static/data.js."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", str(identifier))


_LINK = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", re.I)


def _resolve(base: Path, link: str):
    """The file a relative link points at; None for links to other sites; "ABSOLUTE" for a link starting with a slash."""
    link = link.split("#", 1)[0].split("?", 1)[0]
    if not link or re.match(r"^[a-z][a-z0-9+.-]*:", link, re.I) or link.startswith("//"):
        return None
    if link.startswith("/"):
        return "ABSOLUTE"
    return base.parent / unquote(link)


def check_links(site: Path) -> list:
    """Every relative href and src in the HTML pages, and every file path named in the data, points at a file in the site."""
    problems = []
    root = site.resolve()
    for page in sorted(site.rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="ignore")
        # Template placeholders left behind would be a bug.
        if "{{" in text and page.parent == site:
            problems.append(f"{page.relative_to(site).as_posix()}: unreplaced template token")
        for link in _LINK.findall(text):
            target = _resolve(page, link)
            if target is None:
                continue
            if target == "ABSOLUTE":
                problems.append(f"{page.relative_to(site).as_posix()}: absolute link {link}")
                continue
            resolved = target.resolve()
            if not resolved.is_relative_to(root) or not resolved.exists():
                problems.append(f"{page.relative_to(site).as_posix()}: broken link {link}")
    data = site / "data"
    for path in sorted(data.rglob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for key, value in _site_paths(doc):
            if value.startswith("/") or "://" in value:
                if not value.startswith("http"):
                    problems.append(f"{path.relative_to(site).as_posix()}: absolute path in {key}: {value}")
                continue
            target = site / unquote(value.split("#", 1)[0])
            if not target.exists():
                problems.append(f"{path.relative_to(site).as_posix()}: missing file for {key}: {value}")
    return problems


def check_source_urls(site: Path) -> list:
    """A source link must be a web address, or a document published inside the site."""
    problems = []
    for path in sorted((site / "data" / "process").glob("*.json")):
        for src in json.loads(path.read_text(encoding="utf-8")).get("sources") or []:
            url = src.get("url") or ""
            if url and not re.match(r"^https?://", url) and not (src.get("local") and (site / url).is_file()):
                problems.append(f"{path.relative_to(site).as_posix()}: source link is not a web address or a file in the site: {url}")
    return problems


# Files a --without value leaves out of the site: (value, glob pattern).
LEFT_OUT = (("vsdx", "*.vsdx"), ("archimate", "*_archimate.xml"))


def check_left_out(site: Path, without: frozenset) -> list:
    """Files of a kind the build was told to leave out (--without vsdx, archimate) must not be in the site."""
    problems = []
    for value, pattern in LEFT_OUT:
        if value in without:
            for path in sorted(site.rglob(pattern)):
                problems.append(f"left out by --without {value} but published: {path.relative_to(site).as_posix()}")
    return problems


def _site_paths(value, key=""):
    """(field, value) for fields that name a site file: pdf_href, path (on file and training entries)."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k in ("pdf_href", "path") and isinstance(v, str) and v and not re.search(r"\s>\s|^Navigator", v):
                if k == "path" and not re.match(r"^(output|pdf)/", v) and not v.startswith("/"):
                    continue  # test-script "path" fields are navigation text, not files
                yield k, v
            else:
                yield from _site_paths(v, k)
    elif isinstance(value, list):
        for item in value:
            yield from _site_paths(item, key)


def fit_gap_answer_columns(workbook: Path) -> list:
    """Header cells of the fit-gap workbook that look like answer columns. Empty list = safe to publish."""
    from openpyxl import load_workbook

    wb = load_workbook(workbook, read_only=True)
    found = []
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows(min_row=1, max_row=1, values_only=True):
                for cell in row:
                    if isinstance(cell, str) and ANSWER_COLUMN.search(cell):
                        found.append(f"{ws.title}: {cell}")
    finally:
        wb.close()
    return found
