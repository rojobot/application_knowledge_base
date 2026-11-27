#!/usr/bin/env python3
"""
render_questionnaire -- one question list, two editions.

    python render_questionnaire.py ../../data/collected/questionnaires/rcv_questions.yaml --out ../../data/collected/questionnaires

Writes <Title>_<version>_business.md (questions only) and <Title>_<version>_analyst.md
(questions + *Catalog:* links + analyst notes + v2->v3 ID map). Feed the analyst edition
to rexflow --questionnaire. IDs are numbered in document order at render time.
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

import yaml


# HCM questionnaires keep the legacy '<prefix>-<nn>' ids until they are reorganized by process (remove a prefix
# from this set then). A file can also opt in with `id_scheme: legacy`.
LEGACY_PREFIXES = {"HRS", "PRL"}


def is_legacy(q: dict) -> bool:
    return q["prefix"] in LEGACY_PREFIXES or q.get("id_scheme") == "legacy"


def question_items(q: dict):
    """Returns (items, worksheet_id, total) where items = [(section_name, question_dict, id)].
    IDs are '<process code>-Q<n>' (for example C2C-PAY-Q4); every section carries `process: <code>`.
    Questionnaires not yet reorganized by process (HCM, see LEGACY_PREFIXES) keep the legacy '<prefix>-<nn>' ids.
    Every other questionnaire must give every section a `process:`; a missing one is an error.
    Questions keep the id stored in the YAML. Questions without one get the next free number for their
    section's process code, or after the highest legacy number (never a gap left by a retired question).
    Duplicate ids are an error."""
    pfx = q["prefix"]
    if not is_legacy(q):
        missing = [sec["name"] for sec in q["sections"] if not sec.get("process")]
        if missing:
            raise ValueError(f"{pfx}: sections without `process:` (every section needs a process code): {missing}")
    pat = re.compile(r"^(.+)-Q(\d+)$")
    legacy = re.compile(rf"^{re.escape(pfx)}-(\d+)$")
    used, ids, legacy_used = {}, [], []
    all_q = [(sec.get("process"), it) for sec in q["sections"] for it in sec["questions"]]
    if q.get("worksheet"):
        all_q.append((None, q["worksheet"]))
    for _, it in all_q:
        if it.get("id"):
            sid = str(it["id"])
            ids.append(sid)
            m, lm = pat.match(sid), legacy.match(sid)
            if m:
                used[m.group(1)] = max(used.get(m.group(1), 0), int(m.group(2)))
            elif lm:
                legacy_used.append(int(lm.group(1)))
            else:
                raise ValueError(f"bad question id {sid} (expected <process code>-Q<n> or {pfx}-nn)")
    dup = sorted({x for x in ids if ids.count(x) > 1})
    if dup:
        raise ValueError(f"duplicate question ids: {dup}")
    nxt = max(legacy_used, default=0)

    def qid(proc, it):
        nonlocal nxt
        if it.get("id"):
            return str(it["id"])
        if proc:
            used[proc] = used.get(proc, 0) + 1
            return f"{proc}-Q{used[proc]}"
        if q.get("worksheet") is it and not legacy_used:
            raise ValueError("the worksheet needs an id (<code>-Q1)")
        nxt += 1
        return f"{pfx}-{nxt:02d}"

    items = [(sec["name"], it, qid(sec.get("process"), it)) for sec in q["sections"] for it in sec["questions"]]
    ws_id = qid(None, q["worksheet"]) if q.get("worksheet") else None
    return items, ws_id, len(items) + (1 if ws_id else 0)


def render(src: Path, out: Path, facts=None):
    """facts: a facts.Facts instance, or None. Questions may contain {{fact:key}} placeholders;
    without facts they are left as-is (and flagged)."""
    q = yaml.safe_load(src.read_text(encoding="utf-8"))
    pfx = q["prefix"]
    items, ws_id, n = question_items(q)
    ws = q.get("worksheet")

    def qtext(it, audience):
        return facts.render(it["text"], audience) if facts else it["text"]
    ids = {id(it): qid for _, it, qid in items}
    shared = sorted({s for sec in q["sections"] for s in sec.get("shared", [])})

    def body(analyst: bool):
        L = [f"# {q['title']}" + (" — analyst edition" if analyst else ""), ""]
        if analyst:
            L += [f"*Version {q['version']}. Same questions as the business edition, plus a *Catalog:* line for each "
                  "question linking it to process IDs in the fit-gap workbook, and analyst notes. Generated from "
                  f"`{src.name}`; edit that file, not this one.*", ""]
        else:
            L += [q["business_intro"].strip(), ""]
        for sec in q["sections"]:
            L += [f"## {sec['name']}" + (f" (`{sec['process']}`)" if analyst and sec.get("process") else ""), ""]
            if sec.get("gate"):
                L += [f"*{sec['gate']}*", ""]
            if analyst and sec.get("analyst_note"):
                L += [f"*Analyst note:* {sec['analyst_note']}", ""]
            if sec.get("shared"):
                L += ["- " + ", ".join(sec["shared"]), ""]
            for it in sec["questions"]:
                L.append(f"- **{ids[id(it)]}** — {qtext(it, 'analyst' if analyst else 'business')}")
                if analyst:
                    cat = ", ".join(it["catalog"]) if it.get("catalog") else it.get("catalog_note", "")
                    L.append(f"  *Catalog:* {cat}")
                    if facts and facts.keys_in(it["text"]):
                        L.append(f"  *Reads facts:* {', '.join(facts.keys_in(it['text']))}")
                    if it.get("note"):
                        L.append(f"  *Note:* {it['note']}")
            if sec["questions"]:
                L.append("")
            elif not sec.get("shared"):
                L += ["*(No questions in this section.)*", ""]
        if ws:
            L += ["## Transaction Volume Worksheet", "", f"- **{ws_id}** — {ws['text']}"]
            if analyst:
                L.append(f"  *Catalog:* {ws.get('catalog_note', '')}")
            cols = ws.get("columns") or ["Metric", "Current Volume", "Target Volume"]
            L += ["", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
            L += ["| " + r + " |" + " |" * (len(cols) - 1) for r in ws["rows"]]
            L.append("")
        L += ["---", "", f"**Total: {n} questions + {len(shared)} shared-question references**", ""]
        if analyst:
            L += id_map(q, items, ws, ws_id)
        return "\n".join(L)

    stem = re.sub(r"[^A-Za-z0-9]+", "_", q["title"]).strip("_")
    out.mkdir(parents=True, exist_ok=True)
    b = out / f"{stem}_{q['version']}_business.md"
    a = out / f"{stem}_{q['version']}_analyst.md"
    b.write_text(body(False), encoding="utf-8")
    a.write_text(body(True), encoding="utf-8")
    return b, a, n


def id_map(q, items, ws, ws_id):
    """Analyst-edition tables: previous ID (before the 2026-10-04 reorganization by process) -> current ID,
    and the older v2 -> v3 map where a questionnaire has one."""
    L = []
    prev = [(it["was"], qid) for _, it, qid in items if it.get("was")]
    if ws and ws.get("was"):
        prev.append((ws["was"], ws_id))
    if prev:
        L += ["## ID map (previous → current)", "",
              "Questions were regrouped by business process on 2026-10-04 and renumbered. Use this table to carry "
              "over anything recorded against a previous ID.", "", "| Previous | Current |", "|---|---|"]
        L += [f"| {a} | {b} |" for a, b in prev]
        L.append("")
    old_to_new = defaultdict(list)
    for _, it, qid in items:
        for old in it.get("v2", []):
            old_to_new[old].append(qid)
    if ws:
        for old in ws.get("v2", []):
            old_to_new[old].append(ws_id)
    if old_to_new:
        L += ["## ID map (v2 → current)", "",
              "Use this to carry over anything recorded against the original v2 IDs. Where one v2 question maps to "
              "two current questions, it was split; where two v2 questions map to one, they were merged.", "",
              "| v2 | Current |", "|---|---|"]
        for old in sorted(old_to_new, key=lambda s: (s.split("-")[0], int(s.split("-")[1]))):
            L.append(f"| {old} | {', '.join(old_to_new[old])} |")
        L.append("")
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    b, an, n = render(a.src, a.out, None)
    print(f"{n} questions\nwrote {b}\nwrote {an}")


if __name__ == "__main__":
    main()
