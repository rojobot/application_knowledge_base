#!/usr/bin/env python3
"""
Workshop briefing packs: one document per pillar (ERP, SCM, HCM) that gathers what a workshop has to decide.

    cd generator
    python workshop_briefing.py --config ../../data/collected/discovery.yaml --spec ../../docs/sprints/workshop_briefings.yaml
    node briefing_docx.js ../../dist/web/output/by_application/OFC/_shared/briefings/Workshop_Briefing_ERP.md     (optional Word copy; needs `npm install docx`)

Each pack lists the pillar's modules and their scope status, the scope decisions (module and row, from the same
logic as scope_workshop_pack.py, with any decision already typed into dist/web/output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx), the open
issues and dependencies kept in the spec file, the shared facts to confirm, the questionnaires and how ready they
are, and the identity and security questions specific to the pillar. Everything except the spec file's issues is
read from the catalogs, questionnaires and facts, so a rerun keeps the packs current.
"""
import argparse
import re
import datetime
import layout
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import scope_workshop_pack as swp
from render_questionnaire import question_items

# Identity and Security Controls areas taken from a pillar's own security guide (catalog/isc.yaml refs).
ISC_DOC_PILLAR = {"securing_erp": "ERP", "securing_scm": "SCM", "securing_hcm": "HCM", "securing_pscr": "PSR"}
# A question also has to name the pillar's business, so general questions (sign-on, integrations, the service desk)
# stay with the cross-cutting security session even when Oracle documents them in a pillar's guide.
ISC_WORDS = {"ERP": r"financ|ledger|payables|receivables|project|procure|purchas",
             "SCM": r"supply chain|inventory|stores|receiving",
             "HCM": r"\bHR\b|employee|payroll|talent|succession|worker",
             "PSR": r"permit|licen|planning|inspect|public sector|agency"}
XCT = "XCT"  # the cross-cutting pillar: its pack takes the ISC questions no other pillar claims


def _isc_pillar(it, isc_doc):
    """The pillar an ISC question belongs to, or None when it is general."""
    docs = Counter(ISC_DOC_PILLAR.get(isc_doc.get(p)) for p in it.get("catalog") or [])
    top = docs.most_common(1)[0][0] if docs else None
    return top if top and re.search(ISC_WORDS[top], it["text"], re.I) else None


def _natural(qid):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", qid)]


def _one_line(text) -> str:
    return " ".join(str(text or "").split()).replace("|", "/")


def load(cfg_path: Path):
    root = cfg_path.parent
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    pillar_of, pillar_name, module_order = {}, {}, {}
    for app in yaml.safe_load(layout.APPLICATIONS.read_text(encoding="utf-8"))["applications"]:
        for p in app.get("pillars") or []:
            pillar_name[p["id"]] = p["name"]
            for i, mid in enumerate(p["modules"]):
                pillar_of[mid], module_order[mid] = p["id"], i
    cats, owner, isc_doc = {}, {}, {}
    for e in cfg["catalogs"]:
        c = yaml.safe_load((root / e["catalog"]).read_text(encoding="utf-8"))
        gid = c["guide"]["id"]
        cats[gid] = c
        for a in c["areas"]:
            for p in a.get("processes", []):
                owner[p["id"]] = gid
                if gid == "ISC":
                    isc_doc[p["id"]] = a.get("doc")
    quests = []
    for m in cfg["modules"]:
        q = yaml.safe_load((root / m["questions"]).read_text(encoding="utf-8"))
        items = question_items(q)[0]
        hits = Counter(owner[pid] for _, it, _ in items for pid in it.get("catalog") or [] if pid in owner)
        by_pillar = Counter()
        for gid, n in hits.items():
            by_pillar[pillar_of.get(gid, "?")] += n
        quests.append({"prefix": m["prefix"], "title": q.get("title") or m["prefix"], "items": items,
                       "catalogs": [g for g, _ in hits.most_common()],
                       "pillar": by_pillar.most_common(1)[0][0] if by_pillar else "ERP"})
    return root, cats, pillar_of, pillar_name, module_order, quests, isc_doc


def build_pack(spec, common, ctx, modules, rows, kept, facts, today):
    root, cats, pillar_of, pillar_name, module_order, quests, isc_doc = ctx
    pid = spec["pillar"]
    pname = pillar_name[pid]
    mods = sorted((m for m in cats if pillar_of.get(m) == pid), key=lambda m: module_order[m])
    mdec = {m["Module ID"]: m for m in modules if m["Pillar"] == pname}
    rdec = [r for r in rows if r["Pillar"] == pname]
    phase2, first = set(common["phase2"]), set(common["first_issue"])
    decided = lambda sheet, key: (kept.get((sheet, key)) or {}).get("Decision")

    def status(mid):
        if mid in phase2:
            return "Phase 2"
        if mid in mdec:
            return "Awaiting scope decision" if mdec[mid]["Scope status"] == "Not assessed" else \
                "Likely out of scope, to confirm"
        return "In scope"

    pq = [q for q in quests if q["pillar"] == pid]
    n_q = sum(len(q["items"]) for q in pq)
    my_facts = [(k, f) for k, f in facts.items() if f["owner"] in spec["fact_owners"] and f["status"] != "Retired"]
    open_facts = [k for k, f in my_facts if f["status"] != "Confirmed"]
    open_mdec = [m for m in mdec if not decided("Module decisions", m)]
    open_rdec = [r for r in rdec if not decided("Row decisions", r["Process ID"])]
    issues = list(spec.get("issues", [])) + [i for i in common.get("common_issues", [])
                                            if i["id"] not in spec.get("skip_common", [])]
    st = Counter(status(m) for m in mods)

    L = [f"# {spec['title']}", "",
         f"*Generated {today} by generator/workshop_briefing.py from the catalogs, questionnaires, shared facts and "
         "the scope workshop pack. Internal draft. Privileged and confidential.*", "",
         "## 1. Purpose", "",
         f"This pack brings together everything the {pname} workshops need to settle before questionnaires are "
         "issued to the business: which Oracle modules and features are in scope, the open issues, the shared facts "
         "the questionnaires depend on, and which questionnaires are ready. Read sections 2 and 3 before the first "
         "session. Record scope decisions in `dist/web/output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx`; this pack shows them on the next run.",
         "", "## 2. At a glance", "",
         "| Item | Count |", "|---|---|",
         f"| Oracle modules in the pillar | {len(mods)} |"]
    L += [f"| Modules: {k.lower()} | {v} |" for k, v in sorted(st.items())]
    L += [f"| Module scope decisions still open | {len(open_mdec)} of {len(mdec)} |",
          f"| Feature (row) scope decisions still open | {len(open_rdec)} of {len(rdec)} |",
          f"| Open issues | {len(issues)} |",
          f"| Shared facts to confirm | {len(open_facts)} of {len(my_facts)} |",
          f"| Questionnaires | {len(pq)} ({n_q} questions) |", ""]

    L += ["## 3. Who should attend", ""] + [f"- {a}" for a in spec.get("attendees", [])] + [""]

    L += ["## 4. Scope decisions", "",
          "Nothing is in or out of scope until the business confirms it. The analysts' proposals are below with "
          "their reasons; each points to the question whose answer informs the decision.", "",
          "**4.1 Module decisions**", ""]
    if mdec:
        L += ["| Module | Status | Why it needs a decision | Opening question | Decision |", "|---|---|---|---|---|"]
        for mid in sorted(mdec, key=lambda m: (mdec[m]["Scope status"], module_order[m])):
            m = mdec[mid]
            L.append(f"| {mid} {m['Module']} | {status(mid)} | {_one_line(m['Why it needs a decision'])} | "
                     f"{m['Scope question ID']}: {_one_line(m['Scope question'])} | "
                     f"{decided('Module decisions', mid) or 'Open'} |")
    else:
        L.append("None.")
    L += ["", "**4.2 Feature decisions inside in-scope modules**", "",
          "Rows with the same reason are grouped. The full list, one row per guide section, is on the Row decisions "
          "sheet of the scope workshop pack.", ""]
    notes = {p["id"]: p.get("relevance_note") for c in cats.values() for a in c["areas"] for p in a.get("processes", [])}
    groups = defaultdict(list)
    for r in rdec:
        why = r["Why it needs a decision"]
        see = re.fullmatch(r"See (\S+)", why.strip())
        groups[(r["Module ID"], notes.get(see.group(1)) or why if see else why)].append(r)
    if groups:
        L += ["| Module | Rows | Why they need a decision | Examples | Linked questions | Open |",
              "|---|---|---|---|---|---|"]
        for (mid, why), rs in sorted(groups.items(), key=lambda g: (module_order.get(g[0][0], 99), -len(g[1]))):
            ex = "; ".join(r["Process"] for r in rs[:3]) + (f"; and {len(rs) - 3} more" if len(rs) > 3 else "")
            qs = sorted({q for r in rs for q in r["Linked questions"].split(", ") if q != "None"}, key=_natural)
            qtxt = ", ".join(qs[:6]) + (f" and {len(qs) - 6} more" if len(qs) > 6 else "") if qs else "None"
            n_open = sum(not decided("Row decisions", r["Process ID"]) for r in rs)
            L.append(f"| {mid} | {len(rs)} | {_one_line(why)} | {_one_line(ex)} | {qtxt} | {n_open} |")
    else:
        L.append("None.")
    L.append("")

    L += ["## 5. Open issues", "", "| ID | Issue | Status | Detail |", "|---|---|---|---|"]
    L += [f"| {i['id']} | {_one_line(i['title'])} | {i['status']} | {_one_line(i['detail'])} |" for i in issues]
    L += ["", "**Dependencies on other pillars**", ""] + [f"- {_one_line(d)}" for d in spec.get("dependencies", [])]
    L.append("")

    L += ["## 6. Shared facts to confirm", "",
          "The questionnaires show these values to the business, so they are confirmed first. Values describe the "
          "The business today (mostly the interim NetSuite design), not Oracle design decisions. Record a confirmation in "
          "`facts/shared_facts.yaml`.", "",
          "| Fact | Owner | Current value | Source | Status |", "|---|---|---|---|---|"]
    for k, f in my_facts:
        v = "; ".join(map(str, f["value"])) if isinstance(f["value"], list) else str(f["value"])
        L.append(f"| {f['label']} (`{k}`) | {f['owner']} | {_one_line(v)} | {_one_line(f.get('source', '-'))} | "
                 f"{f['status']} |")
    if not my_facts:
        L[-4:] = ["None. " + _one_line(spec.get("facts_note", "No shared fact is owned by this pillar's groups."))]
    L.append("")

    L += ["## 7. Questionnaires", "",
          "Each questionnaire is placed in the pillar most of its links point to. Readiness: *first issue* means "
          "link-checked against the guides and planned for issue first; *guide-checked* means the wording was "
          "checked against the linked guide sections; *after scope decision* means it is refined only if the module "
          "stays in scope. Every questionnaire still needs a BA read before issue.", "",
          "| Questionnaire | Questions | Feeds catalogs | Readiness |", "|---|---|---|---|"]
    for q in sorted(pq, key=lambda q: (q["prefix"] not in first, module_order.get(q["catalogs"][0], 99)
                                       if q["catalogs"] else 99, q["prefix"])):
        cs = [c for c in q["catalogs"] if pillar_of.get(c) == pid] or q["catalogs"]
        main = cs[0] if cs else None
        if q["prefix"] in first:
            ready = "First issue"
        elif main in phase2:
            ready = "Phase 2"
        elif q["prefix"] in common.get("not_checked", []):
            ready = "Not yet guide-checked"
        elif main in mdec:
            ready = "After scope decision"
        else:
            ready = "Guide-checked"
        L.append(f"| {q['prefix']} {_one_line(q['title'])} | {len(q['items'])} | {', '.join(q['catalogs'][:6])} | "
                 f"{ready} |")
    L.append("")

    isc = next((q for q in quests if q["prefix"] == "ISC"), None)
    mine = [(qid, it) for _, it, qid in (isc["items"] if isc else []) if _isc_pillar(it, isc_doc) == (
        None if pid == XCT else pid)]
    mine.sort(key=lambda m: _natural(m[0]))
    L += ["## 8. Security questions for this pillar", ""]
    if pid == XCT:
        L += ["These Identity and Security Controls (ISC) questions belong to no single pillar (sign-on, user "
              "accounts, integrations, auditing), so this session answers them. Pillar-specific security questions "
              "are in each pillar's pack.", ""]
    else:
        L += ["Identity and Security Controls (ISC) is one cross-pillar questionnaire. These questions link mainly to "
              f"Oracle's security guide for {pname} and are best answered in this workshop; the rest of ISC (sign-on, "
              "user accounts, auditing) goes to the cross-cutting security session.", ""]
    L += [f"- **{qid}:** {_one_line(it['text'])}" for qid, it in mine] or ["None."]
    L.append("")

    L += ["## 9. Before the workshop", "",
          "- Attendees read sections 4 and 5 and bring any current policy or by-law that settles a decision.",
          "- Fact owners check the values in section 6 and come ready to confirm or correct them.",
          "- After the workshop: type decisions into `dist/web/output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx`, update the facts file, and "
          "rerun the pipeline and this generator.", ""]
    out = root / spec["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8")
    return out, {"modules": len(mods), "module_decisions": len(open_mdec), "row_decisions": len(open_rdec),
                 "issues": len(issues), "facts": len(open_facts), "questionnaires": len(pq), "questions": n_q,
                 "isc": len(mine)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(layout.DISCOVERY))
    ap.add_argument("--spec", default=str(layout.REPO / "docs" / "sprints" / "workshop_briefings.yaml"))
    ap.add_argument("--pack", default=str(layout.BY_APPLICATION / "OFC" / layout.SHARED / "Scope_Workshop_Pack.xlsx"), help="scope pack holding typed decisions")
    a = ap.parse_args()
    cfg_path = Path(a.config).resolve()
    spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8"))
    ctx = load(cfg_path)
    root = ctx[0]
    cats, pillars, links, first_q = swp._load(cfg_path)
    modules, rows = swp.build_rows(cats, pillars, links, first_q)
    kept = swp._typed(Path(a.pack).resolve())
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    facts = yaml.safe_load((root / cfg["facts"]).read_text(encoding="utf-8"))["facts"]
    today = datetime.date.today().isoformat()
    for p in spec["packs"]:
        out, n = build_pack(p, spec, ctx, modules, rows, kept, facts, today)
        print(f"{out.name}: " + ", ".join(f"{k} {v}" for k, v in n.items()))


if __name__ == "__main__":
    main()
