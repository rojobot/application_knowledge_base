"""Catalog YAML: one chunk per L3 process, per L4 flow and per L4 task step, cited from the guide, its refs or the
step refs."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml

from rag.chunk import Artifact, Chunk, SourceFile
from rag.parsers.common import MAX_TOKENS, approx_tokens, file_code

if TYPE_CHECKING:
    from rag.context import ParseContext


@dataclass(frozen=True)
class Doc:
    code: str
    part_no: str
    release: str
    url: str


def doc_file(cat: dict, area: dict, proc: dict) -> str:
    """PDF file an L3 cites: its own or its area's `doc` ref when that ref has a file, else the guide's."""
    key = proc.get("doc") or area.get("doc")
    refs = cat.get("refs") or {}
    if key and isinstance(refs.get(key), dict) and refs[key].get("file"):
        return refs[key]["file"]
    return (cat.get("guide") or {}).get("source_file", "")


def _doc(cat: dict, area: dict, proc: dict) -> Doc:
    key = proc.get("doc") or area.get("doc")
    ref = (cat.get("refs") or {}).get(key) if key else None
    if isinstance(ref, dict) and ref.get("file"):
        return Doc(file_code(ref["file"]), str(ref.get("part_no", "")), str(ref.get("release", "")),
                   str(ref.get("url", "")))
    g = cat.get("guide") or {}
    return Doc(file_code(g.get("source_file", "")) or str(g.get("id", "")), str(g.get("source_part_no", "")),
               str(g.get("source_release", "")), str(g.get("source_doc", "")))


def _l3_text(area: dict, proc: dict) -> str:
    lines = [f"{proc['id']} {proc.get('name', '')}".strip(),
             f"Area: {area.get('id', '')} {area.get('name', '')}".strip()]
    for key in ("node_type", "relevance", "status", "primary_role"):
        if proc.get(key):
            lines.append(f"{key}: {proc[key]}")
    if proc.get("notes"):
        lines.append(str(proc["notes"]).strip())
    return "\n".join(lines)


def _step_line(step: dict) -> str:
    line = f"{step.get('id', '')} [{step.get('type', '')}] {step.get('name', '')}"
    if step.get("lane"):
        line += f" (lane {step['lane']})"
    labels = [f"{n['label']}: {n['to']}" for n in step.get("next") or [] if isinstance(n, dict) and n.get("label")]
    if labels:
        line += " -> " + "; ".join(labels)
    if step.get("notes"):
        line += f"\n  {str(step['notes']).strip()}"
    return line


def _groups(steps: list[dict], max_tokens: int) -> list[list[dict]]:
    groups: list[list[dict]] = []
    cur: list[dict] = []
    size = 0
    for s in steps:
        t = approx_tokens(_step_line(s))
        if cur and size + t > max_tokens:
            groups.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += t
    if cur:
        groups.append(cur)
    return groups


def _pages(steps: list[dict]) -> tuple[str, bool]:
    """(page range from the numeric step pages, whether any step page is present but not a number)."""
    pages = sorted(int(s["page"]) for s in steps if str(s.get("page", "")).isdigit())
    odd = any(str(s.get("page", "")).strip() and not str(s.get("page", "")).isdigit() for s in steps)
    if not pages:
        return "", odd
    return (str(pages[0]) if pages[0] == pages[-1] else f"{pages[0]}-{pages[-1]}"), odd


def _citation(group: list[dict], used: list[dict], doc: Doc, doc_pdf: str) -> tuple[Doc, str, list[str]]:
    """Cite one flow chunk from one source only: step pages belong to the L3 doc, so never pair them with another
    release; a chunk with no numeric page gets none (never the L3 page) and the flag page:none."""
    pages, odd = _pages(group)
    flags: list[str] = []
    mixed = any(r.get("file") and r["file"] != doc_pdf for r in used)
    if mixed:
        flags.append("cite:mixed-doc")
    if odd or not pages:
        flags.append("page:none")
    if mixed:
        return doc, "", flags
    if pages or not used:
        return doc, pages, flags
    first = used[0]  # help topics only: cite the first one, with no guide, part number or pages
    return Doc("", "", str(first.get("release", "")), str(first.get("url", ""))), "", flags


def _flow_chunks(cat: dict, area: dict, proc: dict, rel: str, sha: str, index: str, head: str, doc: Doc,
                 max_tokens: int) -> list[Chunk]:
    pid = proc["id"]
    refs = cat.get("refs") or {}
    groups = _groups(proc["steps"], max_tokens)
    doc_pdf = doc_file(cat, area, proc)
    out: list[Chunk] = []
    for n, group in enumerate(groups, 1):
        used = [refs[s["ref"]] for s in group if isinstance(refs.get(s.get("ref")), dict)]
        used = list({(r.get("url") or r.get("title")): r for r in used}.values())
        lines = [f"{pid} {proc.get('name', '')} - L4 flow"] + [_step_line(s) for s in group]
        if used:
            lines.append("Sources: " + "; ".join(f"{r.get('title', '')} ({r.get('url', '')})" for r in used))
        split = len(groups) > 1
        cite, pages, cflags = _citation(group, used, doc, doc_pdf)
        out.append(Chunk(
            id=f"{rel}#{pid}/flow" + (f"-{n}" if split else ""), index=index, kind="l4_flow", source_path=rel,
            source_sha=sha, text="\n".join(lines),
            item_ids=[pid] + [f"{pid}/{s['id']}" for s in group if s.get("id")],
            heading_path=f"{head} > L4 flow", guide=cite.code, part_no=cite.part_no,
            release=cite.release, printed_pages=pages, url=cite.url,
            flags=cflags + ([f"split:{n}/{len(groups)}"] if split else [])))
    return out


def is_task(step: dict) -> bool:
    """A step with no type counts as a task; gateways and events are recognised by the type's ending."""
    t = str(step.get("type") or "")
    return not (t.endswith("Event") or t.endswith("Gateway"))


def _edges(step: dict) -> list[tuple[str, str]]:
    """(target step ID, edge label) for each entry of the step's `next`."""
    out: list[tuple[str, str]] = []
    for n in step.get("next") or []:
        if isinstance(n, dict) and n.get("to"):
            out.append((str(n["to"]), str(n.get("label") or "")))
        elif isinstance(n, (str, int)):
            out.append((str(n), ""))
    return out


def _step_chunks(cat: dict, area: dict, proc: dict, rel: str, sha: str, index: str, head: str, doc: Doc) -> list[Chunk]:
    """One chunk per task step, so a step's own wording is not lost among the other steps of its flow."""
    pid = proc["id"]
    refs = cat.get("refs") or {}
    steps = [s for s in proc["steps"] if isinstance(s, dict)]
    names = {str(s["id"]): str(s.get("name", "")) for s in steps if s.get("id")}
    reached: dict[str, list[str]] = {}
    for s in steps:
        for to, label in _edges(s):
            who = names.get(str(s.get("id")), "") or str(s.get("id", ""))
            reached.setdefault(to, []).append(f"{who} ({label})" if label else who)
    doc_pdf = doc_file(cat, area, proc)
    out: list[Chunk] = []
    for s in steps:
        if not s.get("id") or not is_task(s):
            continue
        sid = str(s["id"])
        name = str(s.get("name", ""))
        used = [refs[s["ref"]]] if isinstance(refs.get(s.get("ref")), dict) else []
        kind_line = f"Type: {s.get('type') or 'task'}" + (f"; lane {s['lane']}" if s.get("lane") else "")
        lines = [f"{pid}/{sid} {name}".strip(), kind_line, f"Process: {pid} {proc.get('name', '')}".strip(),
                 f"Area: {area.get('id', '')} {area.get('name', '')}".strip()]
        if reached.get(sid):
            lines.append("Reached from: " + "; ".join(reached[sid]))
        nxt = [names.get(to, "") or to for to, _ in _edges(s)]
        if nxt:
            lines.append("Next: " + "; ".join(nxt))
        if s.get("notes"):
            lines.append(str(s["notes"]).strip())
        if used:
            lines.append("Sources: " + "; ".join(f"{r.get('title', '')} ({r.get('url', '')})" for r in used))
        cite, pages, cflags = _citation([s], used, doc, doc_pdf)
        out.append(Chunk(
            id=f"{rel}#{pid}/{sid}", index=index, kind="l4_step", source_path=rel, source_sha=sha,
            text="\n".join(lines), item_ids=[pid, f"{pid}/{sid}"], heading_path=f"{head} > {sid} {name}".strip(),
            guide=cite.code, part_no=cite.part_no, release=cite.release, printed_pages=pages, url=cite.url,
            flags=cflags))
    return out


def parse_catalog(cat, rel: str, sha: str, index: str, max_tokens: int = MAX_TOKENS) -> list[Chunk]:
    if not isinstance(cat, dict):
        return []
    g = cat.get("guide") or {}
    gname = g.get("name") or g.get("id", "")
    out: list[Chunk] = []
    for area in cat.get("areas") or []:
        for proc in area.get("processes") or []:
            if not proc.get("id"):
                continue
            doc = _doc(cat, area, proc)
            head = " > ".join(x for x in (gname, area.get("name", ""), proc.get("name", "")) if x)
            out.append(Chunk(id=f"{rel}#{proc['id']}", index=index, kind="l3_process", source_path=rel,
                             source_sha=sha, text=_l3_text(area, proc), item_ids=[proc["id"]], heading_path=head,
                             guide=doc.code, part_no=doc.part_no, release=doc.release,
                             printed_pages=str(proc["page"]) if proc.get("page") else "", url=doc.url))
            if proc.get("steps"):
                out.extend(_flow_chunks(cat, area, proc, rel, sha, index, head, doc, max_tokens))
                out.extend(_step_chunks(cat, area, proc, rel, sha, index, head, doc))
    return out


def parse(src: SourceFile, ctx: "ParseContext") -> tuple[list[Chunk], list[Artifact]]:
    cat = yaml.safe_load(src.path.read_text(encoding="utf-8"))
    return parse_catalog(cat, src.rel, src.sha, src.index), []
