"""Interview questions are the configuration setup tasks.

A typed answer is written into the configuration workbook. A shared task is written once, in the shared
workbook. A file attached to a question is stored and checked against the question text. The check records
whether the document mentions the setup task, or that its text could not be read and relevance is still
to be processed.
"""
from __future__ import annotations

import re
import threading
import zipfile
from datetime import datetime
from pathlib import Path

import yaml

import layout
from write_section7_drafts import (
    SHARED_ANSWER,
    TASK_ID,
    _cell,
    load_setup_tasks,
    parse_setup_answers,
    shared_config_path,
)

LOCK = threading.Lock()
STOP = {
    "and", "the", "for", "with", "from", "that", "this", "are", "was", "use", "used", "via", "into",
    "any", "its", "not", "per", "all",
}
READABLE = {".txt", ".md", ".csv", ".yaml", ".yml", ".json", ".docx"}


def answers_path() -> Path:
    return layout.COLLECTED / "configuration" / "interview_answers.yaml"


def upload_root() -> Path:
    return layout.UPLOADED / "interview"


def module_config_path(module_id: str) -> Path:
    return layout.module_dir(module_id) / layout.module_filename(module_id, "configuration.md")


def _words(text: str) -> list[str]:
    found = re.findall(r"[a-z0-9]{4,}", (text or "").lower())
    return [word for word in found if word not in STOP]


def read_text(path: Path) -> str:
    """Text that can be checked. An empty string means the file still has to be processed."""
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".csv", ".yaml", ".yml", ".json"}:
        return path.read_text(encoding="utf-8", errors="replace")[:200_000]
    if suffix == ".docx":
        try:
            xml = zipfile.ZipFile(path).read("word/document.xml")
        except (OSError, KeyError, zipfile.BadZipFile):
            return ""
        text = re.sub(r"</w:p>", "\n", xml.decode("utf-8", errors="replace"))
        text = re.sub(r"<[^>]+>", " ", text)
        return text[:200_000]
    return ""


def judge_relevance(item: dict, text: str) -> tuple[str, str]:
    """relevant, not_relevant, or pending when the document text could not be read."""
    if not (text or "").strip():
        return (
            "pending",
            "The file is stored. Its text could not be read, so relevance is still to be processed.",
        )
    words = _words(item.get("name") or "")
    body = text.lower()
    hits = []
    for word in words:
        stem = word[:-1] if word.endswith("s") and len(word) > 4 else word
        if word in body or stem in body:
            hits.append(word)
    if hits:
        shown = ", ".join(hits[:6])
        return "relevant", f"The document mentions {shown}."
    return "not_relevant", "The document does not mention this setup task."


def _load_attachments() -> dict[str, list]:
    path = answers_path()
    if not path.is_file():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    found = {}
    for item_id, rows in (doc.get("attachments") or {}).items():
        if TASK_ID.match(str(item_id)) and isinstance(rows, list):
            found[str(item_id)] = [row for row in rows if isinstance(row, dict) and row.get("file")]
    return found


def _save_attachments(attachments: dict[str, list]) -> None:
    path = answers_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"attachments": attachments}
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")


def _set_cell(text: str, item_id: str, shown: str) -> str:
    lines = text.splitlines()
    in_setup = False
    replaced = False
    for index, line in enumerate(lines):
        if line.strip() == "## Setup tasks":
            in_setup = True
            continue
        if in_setup and line.startswith("## "):
            in_setup = False
        if not in_setup or not line.strip().startswith("|"):
            continue
        cols = [col.strip() for col in line.strip().strip("|").split("|")]
        if not cols or cols[0] != item_id:
            continue
        cols[-1] = _cell(shown)
        lines[index] = "| " + " | ".join(cols) + " |"
        replaced = True
        break
    if not replaced:
        raise ValueError(f"{item_id} is not in the setup-task grid.")
    newline = "\n" if text.endswith("\n") or not text else ""
    return "\n".join(lines) + newline


def _read_answers() -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    module_answers = {}
    items = load_setup_tasks()
    modules = {module for item in items for module in item["modules"]}
    for module in modules:
        path = module_config_path(module)
        if path.is_file():
            module_answers[module] = parse_setup_answers(path.read_text(encoding="utf-8"))
    shared_path = shared_config_path()
    shared = parse_setup_answers(shared_path.read_text(encoding="utf-8")) if shared_path.is_file() else {}
    return module_answers, shared


def _answer_of(item: dict, module_answers: dict, shared: dict) -> str:
    if len(item["modules"]) > 1:
        return shared.get(item["id"], "")
    module = item["modules"][0] if item["modules"] else ""
    return (module_answers.get(module) or {}).get(item["id"], "")


def _module_name(module_id: str) -> str:
    path = module_config_path(module_id)
    prefix = f"- Module: {module_id} "
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(prefix):
                return line[len(prefix):].strip() or module_id
    return module_id


def overview() -> dict:
    items = load_setup_tasks()
    module_answers, shared = _read_answers()
    attachments = _load_attachments()
    modules = []
    seen = []
    for item in items:
        for module in item["modules"]:
            if module not in seen:
                seen.append(module)
    for module in seen:
        rows = [item for item in items if module in item["modules"]]
        answered = 0
        for item in rows:
            if _answer_of(item, module_answers, shared) or attachments.get(item["id"]):
                answered += 1
        modules.append({
            "id": module,
            "name": _module_name(module),
            "questions": len(rows),
            "answered": answered,
        })
    return {"modules": modules}


def detail(module_id: str) -> dict | None:
    module_id = module_id.upper()
    items = [item for item in load_setup_tasks() if module_id in item["modules"]]
    if not items:
        return None
    module_answers, shared = _read_answers()
    attachments = _load_attachments()
    sections = []
    by_name: dict[str, list] = {}
    order = []
    for item in items:
        section = item["section"] or "Setup tasks"
        if section not in by_name:
            order.append(section)
            by_name[section] = []
        others = [module for module in item["modules"] if module != module_id]
        by_name[section].append({
            "id": item["id"],
            "name": item["name"],
            "shared_with": others,
            "answer": _answer_of(item, module_answers, shared),
            "attachments": [
                {
                    "file": row["file"],
                    "relevance": row.get("relevance") or "pending",
                    "note": row.get("note") or "",
                    "processed": row.get("processed") or "",
                }
                for row in attachments.get(item["id"], [])
            ],
        })
    for section in order:
        sections.append({"name": section, "questions": by_name[section]})
    return {"id": module_id, "name": _module_name(module_id), "sections": sections}


def _item_for(module_id: str, item_id: str) -> dict:
    module_id = module_id.upper()
    if not TASK_ID.match(item_id):
        raise ValueError("Unknown question.")
    for item in load_setup_tasks():
        if item["id"] == item_id and module_id in item["modules"]:
            return item
    raise ValueError("That question is not in this module.")


def save_answer(module_id: str, item_id: str, answer: str) -> str:
    """Write one answer. A shared question is stored once."""
    item = _item_for(module_id, item_id)
    answer = _cell(answer)[:5000]
    with LOCK:
        if len(item["modules"]) > 1:
            shared_path = shared_config_path()
            shared_path.write_text(_set_cell(shared_path.read_text(encoding="utf-8"), item["id"], answer), encoding="utf-8")
            shown = SHARED_ANSWER if not answer else f"{SHARED_ANSWER} {answer}"
            for module in item["modules"]:
                path = module_config_path(module)
                if path.is_file():
                    path.write_text(_set_cell(path.read_text(encoding="utf-8"), item["id"], shown), encoding="utf-8")
        else:
            path = module_config_path(item["modules"][0])
            path.write_text(_set_cell(path.read_text(encoding="utf-8"), item["id"], answer), encoding="utf-8")
    return answer


def save_attachment(module_id: str, item_id: str, filename: str, data: bytes) -> dict:
    """Store a file on the question and record whether it is relevant to that question."""
    item = _item_for(module_id, item_id)
    name = re.sub(r"[^\w.-]+", "_", Path(filename.replace("\\", "/")).name).strip("._")[:100]
    if not name or Path(name).suffix.lower() not in READABLE | {".pdf", ".png", ".jpg", ".jpeg", ".xlsx", ".xls", ".pptx", ".doc"}:
        raise ValueError("Unsupported or missing file name.")
    stored = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{name}"
    folder = (upload_root() / item["id"]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if not folder.is_relative_to(upload_root().resolve()):
        raise ValueError("The file could not be saved.")
    target = folder / stored
    with LOCK:
        with open(target, "xb") as handle:
            handle.write(data)
        relevance, note = judge_relevance(item, read_text(target))
        record = {
            "file": stored,
            "relevance": relevance,
            "note": note,
            "processed": datetime.now().replace(microsecond=0).isoformat(),
        }
        attachments = _load_attachments()
        attachments.setdefault(item["id"], []).append(record)
        _save_attachments(attachments)
    return record


def attachment_file(item_id: str, filename: str) -> Path | None:
    if not TASK_ID.match(item_id) or not filename or "/" in filename or "\\" in filename or filename.startswith("."):
        return None
    folder = (upload_root() / item_id).resolve()
    file = (folder / filename).resolve()
    if not file.is_file() or not file.is_relative_to(folder):
        return None
    return file
