"""
config_context -- per-module AI file for working out which configuration tasks are needed.

Writes <PREFIX>_config_context.md. An AI uses it to interview the business. The AI derives its questions at runtime
from the tasks and steps in the file, so no per-task questions are written here.

Which L3 processes count as configuration tasks is decided by viewer/config_support.py (module_task_processes). This
file calls it; it does not repeat the rule.

All modules are in scope during analysis (owner, 2026-11-07). Scope is used only in the viewers, for filtering. So
nothing here reads relevance, relevance_note, admin_only, in_scope, process flags or scope changes, and no task is
dropped because of them.
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

_VIEWER = str(Path(__file__).resolve().parents[1] / "viewer")
if _VIEWER not in sys.path:
    sys.path.append(_VIEWER)   # appended, so a viewer module can never shadow a generator module

from config_support import module_task_processes  # noqa: E402

GENERATOR = "local/generator/config_context.py"

HOW_TO_RUN = [
    "Ask one question at a time, in business wording.",
    "Derive scoping questions only from the tasks and steps below.",
    "Never state product behaviour the file does not give.",
    "Accept \"pass\" and \"unknown\", and move on.",
    "Do not mark a task Needed without a reason that quotes an answer or a confirmed fact.",
    "Treat every task as in scope. Scope decisions are not part of this interview.",
    "Do not write anything back; the result is for the BA.",
]


def config_tasks(catalog: dict) -> list[tuple[dict, dict]]:
    """(area, process) pairs of the catalog's configuration tasks, by the viewer's rule."""
    guide = catalog["guide"]
    module = {"id": guide["id"], "name": guide.get("name") or guide["id"], "areas": catalog.get("areas") or []}
    return module_task_processes(module)


def _source(catalog: dict, proc: dict) -> str:
    refs = catalog.get("refs") or {}
    guide = catalog["guide"]
    doc = proc.get("doc")
    if doc and doc in refs:
        title, url = refs[doc].get("title") or doc, refs[doc].get("url") or ""
    else:
        title, url = guide.get("title") or guide["id"], guide.get("source_doc") or ""
    page = proc.get("page")
    out = title + (f", p.{page}" if page is not None else "")
    return f"{out} ({url})" if url else out


def _cell(text) -> str:
    """A value for a Markdown table cell: one line, with | escaped."""
    return _clean(text).replace("|", "\\|")


def _clean(text) -> str:
    return " ".join(str(text or "").split())


def _task_lines(catalog: dict, area: dict, proc: dict, facts: dict, answers: dict) -> list[str]:
    L = [f"### {proc['id']} {proc.get('name') or proc['id']}", "",
         f"- Area: {area.get('name') or area.get('id') or '-'}"]
    if _clean(proc.get("notes")):
        L.append(f"- Notes: {_clean(proc['notes'])}")
    L.append(f"- Source: {_source(catalog, proc)}")
    steps = proc.get("steps") or []
    L += ["", "Parameters to ask about (from the steps):", ""]
    if steps:
        for st in steps:
            note = _clean(st.get("notes"))
            L.append(f"- {st.get('id', '')} {st.get('name', '')}" + (f": {note}" if note else ""))
    else:
        L.append("- No steps recorded for this task.")
    linked = [(qid, q) for qid, q in answers.items() if proc["id"] in (q.get("processes") or [])]
    L += ["", "Questionnaire questions linked to this task:", ""]
    if linked:
        for qid, q in linked:
            line = f"- {qid}: {_clean(q.get('text'))} [status: {q.get('status') or 'Unanswered'}]"
            if _clean(q.get("answer")):
                line += f" Answer: {_clean(q['answer'])}"
            L.append(line)
    else:
        L.append("- None.")
    keys = {k for _, q in linked for k in (q.get("facts") or []) if k in facts}
    keys |= {k for k in facts if re.search(rf"(?<![a-z0-9_]){re.escape(k)}(?![a-z0-9_])", str(proc.get("notes") or ""))}
    keys = sorted(keys)
    L += ["", "Confirmed facts that bear on this task:", ""]
    if keys:
        for k in keys:
            f = facts[k]
            L.append(f"- {k} ({f.get('label') or k}; owner {f.get('owner') or '-'}): {_clean(f.get('value'))}")
    else:
        L.append("- None.")
    L.append("")
    return L


def write_config_context(module: dict, catalog: dict, facts: dict, answers: dict, out_path: Path,
                         today: str | None = None) -> Path:
    """Write <PREFIX>_config_context.md and return its path.

    module:  {"id", "name", "application", "pillar"}; id is the catalog's guide ID and the file prefix.
    catalog: a loaded catalog (guide, refs, areas -> processes -> steps).
    facts:   confirmed facts only, {key: {"label", "owner", "value"}}, values as the business edition shows them.
    answers: {question ID: {"text": business wording, "answer", "status", "facts": [keys], "processes": [L3 IDs]}}.
    """
    today = today or dt.date.today().isoformat()
    guide = catalog["guide"]
    name = module.get("name") or guide.get("name") or guide["id"]
    prefix = module.get("id") or guide["id"]
    L = [f"# {name} ({prefix}): configuration context for an AI interviewer", "",
         f"Generated {today} by {GENERATOR}.", "",
         "PRIVILEGED & CONFIDENTIAL. May contain interview answers. Use only in AI tools approved for business data.", "",
         "## How to run this interview", ""]
    L += [f"{i}. {rule}" for i, rule in enumerate(HOW_TO_RUN, 1)]
    L += ["", "## Module", "",
          f"- Application: {module.get('application') or '-'}",
          f"- Pillar: {module.get('pillar') or '-'}",
          f"- Module: {name} ({prefix})",
          f"- Release: {guide.get('target_release') or '-'}", "",
          "## Candidate configuration tasks", ""]
    tasks = config_tasks(catalog)
    if not tasks:
        L += ["No configuration tasks were found in this module's catalog.", ""]
    for area, proc in tasks:
        L += _task_lines(catalog, area, proc, facts, answers)
    L += ["## Result to return", "",
          "| Task ID | Task | Needed (Yes / No / Unknown) | Reason (quote the answer or fact) | Open parameters | Suggested owner |",
          "|---|---|---|---|---|---|"]
    L += [f"| {_cell(proc['id'])} | {_cell(proc.get('name') or proc['id'])} |  |  |  |  |" for _, proc in tasks]
    L += ["", "### Passed or unanswered", "", "- (list each task or parameter the business passed on or could not answer)", ""]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(L), encoding="utf-8")
    return out_path
