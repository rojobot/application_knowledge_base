#!/usr/bin/env python3
"""
import_questionnaire -- convert a questionnaire .md (the team's original format) into pipeline YAML, keeping
question wording unchanged and giving every question a process-based ID.

    python import_questionnaire.py ../../data/collected/questionnaires/source/05_SCM_Procurement_Assessment.md \\
        --out ../../data/collected/questionnaires/prc_questions.yaml --process-map prc_processes.yaml --worksheet-code PRO-VOL

Every section needs a process code: either a suffix on its heading in the source ('## Requisitions [PRO-REQ]')
or an entry in --process-map (a YAML file: {section name: code}). A section with no code is an error, and the
import lists them all. Question IDs become '<code>-Q<n>' in document order; the source ID is kept in `was:`.
Several sections may share one code (numbering continues). A worksheet needs --worksheet-code (its ID becomes
'<code>-Q1').

Handles: '## ' and '### ' section headers, '- **XXX-nn** — text' questions, '- SHARED-..' reference lines,
indented '*Feeds: ...*' lines (kept as analyst notes), '*(...)*' asides (analyst notes), and a trailing
volume table whose composite ID is given as 'ID: **XXX-nn**'.

Question IDs mentioned in the text of the same file are rewritten to the new IDs. SHARED-nn references are
rewritten too when questionnaires/id_map.yaml (next to --out) knows them.
"""
import argparse
import re
from collections import OrderedDict
from pathlib import Path

import yaml

QRE = re.compile(r"^- \*\*([A-Z]+)-(\d+)\*\* — (.*)$")
CODE_SUFFIX = re.compile(r"^(.*?)\s*\[([A-Z0-9]+(?:-[A-Z0-9]+)*)\]\s*$")


def parse(md: str, process_map=None, worksheet_code=None, title_override=None, extra_id_map=None):
    """Returns the question doc. Raises ValueError listing every section that has no process code, or a
    worksheet with no --worksheet-code."""
    process_map = process_map or {}
    lines = md.split("\n")
    title = next((l[2:].strip() for l in lines if l.startswith("# ")), "Questionnaire")
    sections, cur, prefix, last_q = [], None, None, None
    ws, in_ws, header = None, False, None
    for raw in lines:
        s = raw.strip()
        if raw.startswith("## ") or raw.startswith("### "):
            name = s.lstrip("#").strip()
            if "Worksheet" in name or "Transaction Volume" in name:
                ws = {"text": "Please complete the worksheet below (approximate figures are fine).", "rows": []}
                in_ws, cur = True, None
                continue
            in_ws = False  # a section after the worksheet (e.g. Inventory "Other Considerations")
            code = None
            m = CODE_SUFFIX.match(name)
            if m:
                name, code = m.group(1).strip(), m.group(2)
            code = code or process_map.get(name)
            cur = {"name": name, "process": code, "questions": []}
            sections.append(cur)
            last_q = None
            continue
        if in_ws:
            m = re.search(r"ID:\s*\*\*([A-Z]+-\d+)\*\*", s)
            if m:
                ws["id"] = m.group(1)
            if s.startswith("|") and not re.match(r"^\|[-\s|]+\|$", s):
                cells = [c.strip() for c in s.strip("|").split("|")]
                if header is None:
                    header = cells
                    ws["columns"] = header
                else:
                    ws["rows"].append(cells[0])
            continue
        if cur is None:
            continue
        m = QRE.match(s)
        if m:
            prefix = prefix or m.group(1)
            asides = re.findall(r"\*\((.*?)\)\*", m.group(3))
            text = re.sub(r"\s*\*\(.*?\)\*", "", m.group(3)).strip()
            q = {"id": f"{m.group(1)}-{int(m.group(2)):02d}", "text": text,
                 "catalog_note": "not yet linked to a catalog"}
            if asides:
                q["note"] = "; ".join(a[0].upper() + a[1:] for a in asides)
            cur["questions"].append(q)
            last_q = q
            continue
        if s.startswith("- SHARED-"):
            cur.setdefault("shared", []).extend(x.strip() for x in re.split(r",\s*(?=SHARED-)", s[2:]))
            continue
        fm = re.match(r"^\*Feeds:\s*(.*)\*$", s)
        if fm and last_q is not None:
            last_q["feeds"] = [x.strip() for x in fm.group(1).split(",")]
            continue
        if s.startswith("*(") and s.endswith(")*"):
            cur["analyst_note"] = s[2:-2]
    sections = [x for x in sections if x["questions"] or x.get("shared")]

    problems = [f"section {x['name']!r} has no process code (add ' [CODE]' to its heading or put it in --process-map)"
                for x in sections if not x["process"]]
    if ws and not worksheet_code:
        problems.append("the worksheet needs --worksheet-code (its ID becomes <code>-Q1)")
    if problems:
        raise ValueError("cannot import:\n  " + "\n  ".join(problems))

    # new IDs: <code>-Q<n>, numbered in document order per code; the source ID goes to `was`
    counters, id_map = {}, {}
    for sec in sections:
        for q in sec["questions"]:
            counters[sec["process"]] = counters.get(sec["process"], 0) + 1
            new = f"{sec['process']}-Q{counters[sec['process']]}"
            id_map[q["id"]] = new
            q["was"] = q["id"]
            q["id"] = new
    if ws:
        ws["was"] = ws.get("id")
        ws["id"] = f"{worksheet_code}-Q1"
        if ws["was"]:
            id_map[ws["was"]] = ws["id"]

    # rewrite ID mentions in the text: this file's own IDs first, then any known from other files (SHARED-nn)
    full = dict(extra_id_map or {})
    full.update(id_map)
    pat = re.compile(r"(?<![A-Za-z0-9-])([A-Z]+-\d{2,3})(?![0-9A-Za-z])")
    fix = lambda t: pat.sub(lambda m: full.get(m.group(1), m.group(1)), t) if isinstance(t, str) else t
    for sec in sections:
        if sec.get("analyst_note"):
            sec["analyst_note"] = fix(sec["analyst_note"])
        if sec.get("shared"):
            sec["shared"] = [fix(x) for x in sec["shared"]]
        for q in sec["questions"]:
            for k in ("text", "note"):
                if k in q:
                    q[k] = fix(q[k])
    doc = {"prefix": prefix, "title": title_override or title, "version": "v1",
           "business_intro": ("This questionnaire helps us understand how your area works today, so we can compare it with "
                              "how the new Oracle system works. Please answer in your own words; approximate numbers are "
                              "fine. If a question doesn't apply to your area, say so."),
           "sections": [OrderedDict(name=x["name"], process=x["process"],
                                    **{k: x[k] for k in ("analyst_note", "shared") if x.get(k)},
                                    questions=x["questions"]) for x in sections]}
    if ws:
        doc["worksheet"] = ws
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--process-map", type=Path, help="YAML file: {section name: process code}")
    ap.add_argument("--worksheet-code", help="process code for the volume worksheet, e.g. PRO-VOL")
    a = ap.parse_args()
    pm = yaml.safe_load(a.process_map.read_text(encoding="utf-8")) if a.process_map else {}
    idm_path = a.out.parent / "id_map.yaml"
    extra = yaml.safe_load(idm_path.read_text(encoding="utf-8")) if idm_path.exists() else {}
    try:
        doc = parse(a.src.read_text(encoding="utf-8"), pm, a.worksheet_code, extra_id_map=extra)
    except ValueError as e:
        raise SystemExit(str(e))
    n = sum(len(s["questions"]) for s in doc["sections"])
    hdr = (f"# Imported from {a.src.name} with question wording unchanged and IDs reassigned by process.\n"
           "# Every section has `process:` and every question ID is <process code>-Q<n>; `was:` holds the source ID.\n"
           "# IDs are FROZEN once the questionnaire has gone out. Catalog links: add when the module is scoped.\n")
    a.out.write_text(hdr + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=130), encoding="utf-8")
    print(f"{a.src.name}: {n} questions in {len(doc['sections'])} sections"
          + (f" + worksheet {doc['worksheet']['id']}" if doc.get("worksheet") else ""))


if __name__ == "__main__":
    main()
