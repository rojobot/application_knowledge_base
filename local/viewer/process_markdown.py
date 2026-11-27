"""A business process as a narrative and as a Markdown file that can be loaded as a prompt (2026-11-11).

narrative() writes a short plain-language account of what a process does and how it ends, from the catalog: the start
event, the lanes, the decisions and the end events. A process can carry its own `narrative:` in the catalog, which is used
as written. The viewer shows the narrative above the process map.

render() turns one process detail record (the viewer's, already redacted for the site) into Markdown: context for an AI
assistant, where the process sits, a summary, the narrative, the description, the lanes, the steps with their branches,
the process map as Mermaid, the sources and a key. Links to other processes point into the Hub (process.html#<ID>,
relative to the site root); links from the catalog's references stay as published. No training or test links.
"""
from __future__ import annotations

import re

STEP_TYPES = {
    "startEvent": "start event",
    "endEvent": "end event",
    "userTask": "user task (a person does it)",
    "manualTask": "manual task (done outside a system)",
    "serviceTask": "service task (a system does it)",
    "exclusiveGateway": "decision (exactly one branch is taken)",
    "parallelGateway": "parallel split or join (all branches run)",
}
NOT_TASKS = {"startEvent", "endEvent", "exclusiveGateway", "parallelGateway"}
DISCLAIMER = "This data presents a representative company, not an actual company."
_PROCESS_ID = re.compile(r"\b[A-Z][A-Z0-9]{1,9}(?:-[A-Z0-9]{2,8}){1,3}-\d{2}\b")


def _lower_first(text: str) -> str:
    """'A request arrives' -> 'a request arrives'; 'ITSM sends' stays."""
    text = (text or "").strip().rstrip(".")
    if len(text) > 1 and text[0].isupper() and not text[1].isupper():
        return text[0].lower() + text[1:]
    return text


def _join(items: list) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def narrative(proc: dict, roles: dict, area_name: str, module_name: str) -> str:
    """What the process does, who takes part, what it decides and how it ends. proc is the catalog process."""
    if proc.get("narrative"):
        return " ".join(str(proc["narrative"]).split())
    name = proc.get("name") or proc.get("id") or ""
    where = f"part of {area_name} in {module_name}" if area_name else f"part of {module_name}"
    steps = proc.get("steps") or []
    if not steps:
        return (f"\"{name}\" is {where}. Its level 4 steps have not been drafted yet, so the catalogue records the process "
                "but not how it runs.")

    def lane_name(key: str) -> str:
        return ((roles.get(key) or {}).get("name") or key or "").strip()

    def kind(key: str) -> str:
        return (roles.get(key) or {}).get("kind") or ""

    lanes = []
    for s in steps:
        if s.get("lane") and s["lane"] not in lanes:
            lanes.append(s["lane"])
    primary = proc.get("primary_role") or ""
    lead_name = lane_name(primary) if primary else ""
    people = []
    for k in lanes:   # two role keys can share a name (Buyer in Octave and in NetSuite): name each person once
        if kind(k) != "system" and k != primary and lane_name(k) not in people + [lead_name]:
            people.append(lane_name(k))
    systems = [lane_name(k) for k in lanes if kind(k) == "system"]
    starts = [s for s in steps if s.get("type") == "startEvent"]
    ends = [s for s in steps if s.get("type") == "endEvent"]
    decisions = [s for s in steps if s.get("type") == "exclusiveGateway"]
    tasks = sum(1 for s in steps if s.get("type") not in NOT_TASKS)

    parts = [f"\"{name}\" is {where}."]
    if starts:
        parts.append(f"It starts when {_lower_first(starts[0].get('name'))}.")
    lead = lane_name(primary) if primary else ""
    sentence = f"The {lead} leads it" if lead else ""
    if people:
        sentence += (" with the " if sentence else "It involves the ") + _join(people)
    if systems:
        sentence += (", using " if sentence else "It uses ") + _join(systems)
    if sentence:
        parts.append(sentence + ".")
    if tasks or decisions:
        text = f"It has {_plural(tasks, 'task')}"
        if decisions:
            text += f" and {_plural(len(decisions), 'decision')}: " + " ".join(
                (d.get("name") or "").strip().rstrip("?") + "?" for d in decisions)
        else:
            text += "."
        parts.append(text)
    if ends:
        parts.append(f"The intended outcome: {_lower_first(ends[0].get('name'))}.")
        if len(ends) > 1:
            parts.append("It can also end with: " + "; ".join(_lower_first(e.get("name")) for e in ends[1:]) + ".")
    return " ".join(parts)


def _cell(text) -> str:
    return " ".join(str(text if text is not None else "").split())


def _link_ids(text: str, known: set, self_id: str) -> str:
    """Process IDs named in the text become links into the Hub."""
    if not text or not known:
        return text or ""
    return _PROCESS_ID.sub(lambda m: f"[{m.group(0)}](process.html#{m.group(0)})"
                           if m.group(0) in known and m.group(0) != self_id else m.group(0), text)


def _strip_clicks(mermaid: str) -> str:
    return "\n".join(line for line in (mermaid or "").splitlines() if not line.strip().startswith("click ")).strip()


def _hub(ref: dict, known: set) -> str:
    text = f"{ref['id']} {_cell(ref.get('name'))}".strip()
    return f"[{text}](process.html#{ref['id']})" if ref["id"] in known else text


def _legacy(detail: dict, known: set) -> list:
    """Legacy applications (legacy_map.py): the marker, the replacement processes and the step map; or, on a replacement
    process, the legacy processes it replaces and its new steps."""
    out = []
    if detail.get("legacy_app"):
        names = " and ".join(a.get("name") or a.get("id") for a in detail["legacy_app"].get("replaced_by") or [])
        out += [f"> **Legacy application.** {detail.get('application') or 'This application'} is being replaced"
                + (f" by {names}" if names else "") + ". This process records how the work is done today.", ""]
    steps = detail.get("steps") or detail.get("step_list") or []
    targets = detail.get("replaced_by") or []
    if targets:
        out += ["## Replaced by", ""] + [f"- {_hub(t, known)}" for t in targets] + [""]
        own = "Legacy step" if detail.get("legacy_app") else "Interim step"
        out += ["### Step map (step → replacement steps)", "",
                f"| {own} | " + " | ".join(t["id"] for t in targets) + " |",
                "|---|" + "---|" * len(targets)]
        for s in steps:
            first = f"{s['id']} {_cell(s.get('name'))}".replace("|", "/")
            mapped = s.get("maps_to") or []
            if not s.get("mapped"):
                cells = ["Not mapped yet"] + [""] * (len(targets) - 1)
            elif not mapped:
                cells = ["No equivalent" + (f": {_cell(s.get('notes'))}" if s.get("notes") else "")] + [""] * (len(targets) - 1)
            else:
                cells = ["; ".join(f"{m['step']} {_cell(m['name'])}" for m in mapped if m["process"] == t["id"]) or "—"
                         for t in targets]
            out.append(f"| {first} | " + " | ".join(c.replace("|", "/") for c in cells) + " |")
        out.append("")
    if detail.get("replaces"):
        out += ["## Replaces (legacy and interim)", ""] + [f"- {_hub(r, known)}" for r in detail["replaces"]] + [""]
        new = [f"{s['id']} {_cell(s.get('name'))}" for s in steps if not s.get("legacy_steps")]
        if new:
            out += ["New steps (no legacy step maps to them):", ""] + [f"- {n}" for n in new] + [""]
    return out


def render(detail: dict, known_ids=None, build: str = "", date_text: str = "", questions: list | None = None) -> str:
    """The Markdown file for one process detail record (see the module docstring)."""
    known = set(known_ids or ())
    pid = detail.get("id") or ""

    def link(text):
        return _link_ids(text, known, pid)

    out = [f"# Business process {pid}: {detail.get('name') or ''}", "",
           "> **Context for an AI assistant.** This file describes one business process from the Business Process Hub, a "
           "catalogue of business processes for a representative company, not an actual company. It is a design record, "
           "not live data. Treat it as the source of truth for this process. When a question needs something this file "
           "does not state, say so rather than guess. IDs such as ITSM-SVM-CHG-01 refer to other processes in the same "
           "catalogue; where the Hub holds them they are linked.", ""]

    out += ["## Where it sits", ""]
    for label, value in (("Application", detail.get("application")), ("Capability", detail.get("pillar")),
                         ("Module", f"{detail.get('module_id') or ''} {detail.get('module_name') or ''}".strip()),
                         ("Area", f"{detail.get('area_id') or ''} {detail.get('area_name') or ''}".strip())):
        if value:
            out.append(f"- {label}: {value}")
    out += ["- Levels: L1 module > L2 area > L3 process (this file) > L4 steps (below)",
            f"- In the Hub: [{pid}](process.html#{pid})", ""]

    status = detail.get("status") or ""
    status_text = {"skeleton": "skeleton: the process is recorded, its steps are not drafted",
                   "l4-draft": "l4-draft: steps drafted, not yet reviewed by a person",
                   "reviewed": "reviewed: checked by a person"}.get(status, status)
    relevance = detail.get("relevance") or ""
    if detail.get("relevance_note"):
        relevance = f"{relevance}: {detail['relevance_note']}"
    role = detail.get("role") or ""
    if detail.get("role_key"):
        role = f"{role} ({detail['role_key']})" if role else detail["role_key"]
    out += ["## Summary", "", "| Field | Value |", "|---|---|", f"| Process ID | {pid} (frozen; never reused) |"]
    for label, value in (("Status", status_text), ("Node type", detail.get("node_type")), ("Primary role", role),
                         ("Relevance", relevance), ("Source page", detail.get("page"))):
        if value:
            out.append(f"| {label} | {_cell(value).replace('|', '/')} |")
    out.append("")

    out += _legacy(detail, known)
    if detail.get("narrative"):
        out += ["## What this process does", "", link(detail["narrative"]), ""]
    if detail.get("notes"):
        out += ["## Description", "", link(_cell(detail["notes"])), ""]

    steps = detail.get("steps") or detail.get("step_list") or []
    lanes, seen = [], set()
    for s in steps:
        key = s.get("lane") or ""
        if key and key not in seen:
            seen.add(key)
            lanes.append((key, s.get("lane_name") or key, s.get("lane_kind") or ""))
    if lanes:
        out += ["## Roles and systems (lanes)", ""]
        out += [f"- {name} ({key}){': ' + kind if kind else ''}" for key, name, kind in lanes]
        out.append("")

    if steps:
        names = {s["id"]: s.get("name") or "" for s in steps}
        out += ["## Steps (L4)", ""]
        for n, s in enumerate(steps, 1):
            kind = STEP_TYPES.get(s.get("type") or "", s.get("type") or "step")
            lane = s.get("lane_name") or s.get("lane") or ""
            head = f"{n}. **{s['id']}**, {kind}{', ' + lane if lane else ''}: {link(_cell(s.get('name')))}"
            nexts = s.get("next") or []
            labelled = [x for x in nexts if x.get("label")]
            if nexts and not labelled:
                head = head.rstrip(".") + ("" if head.endswith("?") else ".") + " Next: " + ", ".join(x["to"] for x in nexts) + "."
            out.append(head)
            for x in labelled:
                target = x["to"]
                out.append(f"   - \"{x['label']}\" → {target}" + (f" ({_cell(names[target])})" if target in names else ""))
            if s.get("notes"):
                out.append(f"   - Notes: {link(_cell(s['notes']))}")
            ref = s.get("ref_title") or ""
            if ref:
                url = s.get("ref_url") or ""
                ref = f"[{ref}]({url})" if re.match(r"^https?://", url) else link(ref)
                out.append(f"   - Reference: {ref}{', p. ' + str(s['page']) if s.get('page') else ''}")
            elif s.get("page"):
                out.append(f"   - Source page: {s['page']}")
        out.append("")

    if detail.get("mermaid"):
        out += ["## Process map (Mermaid)", "", "```mermaid", _strip_clicks(detail["mermaid"]), "```", ""]

    sources = detail.get("sources") or []
    if sources:
        out += ["## Sources", ""]
        for src in sources:
            title = _cell(src.get("title") or src.get("file") or "Source")
            url = src.get("url") or ""
            text = f"[{title}]({url})" if url else title
            release = str(src.get("release") or "")   # an unquoted release such as 12.4 is read as a number
            release = "" if release in ("unrecorded", "not-applicable") else release
            extra = ", ".join(x for x in (release, f"p. {src['page']}" if src.get("page") else "") if x)
            out.append(f"- {text}{' (' + extra + ')' if extra else ''}")
        out.append("")

    if questions:
        out += ["## Interview questions", ""]
        for q in questions:
            out.append(f"- {_cell(q.get('id'))}: {_cell(q.get('text') or q.get('question'))}")
        out.append("")

    out += ["## How to read this file", "",
            "- Step types: start event (where it begins), user task (a person does it), service task (a system does it), "
            "decision (exactly one branch is taken), end event (an outcome).",
            "- Status: skeleton (L3 only, no steps), l4-draft (steps drafted, unreviewed), reviewed (checked by a person).",
            "- Relevance: standard, or review (needs a decision from the business; the note says why).",
            "- Links that start with process.html point to other processes in the Business Process Hub.", "",
            "---", "",
            "Exported from the Business Process Hub" + (f", build {build}" if build else "")
            + (f", {date_text}" if date_text else "") + ". " + DISCLAIMER, ""]
    return "\n".join(out)
