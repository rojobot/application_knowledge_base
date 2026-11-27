#!/usr/bin/env python3
"""
run_discovery -- one pipeline run for the files-based discovery workflow.

    python run_discovery.py --config ../../data/collected/discovery.yaml

1. Load shared facts; record newly confirmed values as versions (facts/.fact_state.json).
2. For each module: render business + analyst questionnaires with current facts, then rebuild the answer
   capture workbook, keeping everything BAs typed and flagging stale answers.
3. Rebuild the fit-gap workbook, keeping everything typed into it, with a Linked Answers column.
4. Write the run report, one context pack per questionnaire module, and one <GUIDE>_config_context.md per catalog
   (answers folder only: the file carries interview answers, so it never goes into the published output tree).
5. Create a missing Training/<L3-ID>/ folder in each module's output folder for every L3 process.
The fact state is saved only after every step succeeds, so a failed run can simply be re-run.
"""
import argparse
import sys
from pathlib import Path

import yaml

import answers
import config_context
import id_check
import questionnaire_workbook
import policy_register
import training_folders
import facts_session_pack
from render_questionnaire import question_items
from rexflow import CatalogError, iter_processes, load, load_questionnaire, write_xlsx
from facts import Facts, FactsError
from render_questionnaire import render


def _catalog_entries(cfg):
    """New form: catalogs: [{catalog, fit_gap}, ...]. Old single-catalog form still accepted."""
    if "catalogs" in cfg:
        return cfg["catalogs"]
    return [{"catalog": cfg["catalog"], "fit_gap": cfg["fit_gap"]}]


def _hierarchy():
    """Guide ID -> (application name, pillar name) from data/collected/applications.yaml."""
    out = {}
    for app in yaml.safe_load(id_check.APPLICATIONS.read_text(encoding="utf-8")).get("applications") or []:
        for pillar in app.get("pillars") or []:
            for mid in pillar.get("modules") or []:
                out[mid] = (app.get("name") or app["id"], pillar.get("name") or pillar["id"])
    return out


def _write_config_contexts(cats, cfg, root, facts, qinfo):
    """One <GUIDE>_config_context.md per catalog: answers folder only."""
    where = _hierarchy()
    confirmed = {k: {"label": f.get("label"), "owner": f.get("owner"), "value": facts.display(k, "business")}
                 for k, f in facts.facts.items() if f["status"] == "Confirmed" and facts.latest_confirmed(k)}
    written = []
    for c, _fg in cats:
        gid = c["guide"]["id"]
        app_name, pillar_name = where.get(gid, ("Unassigned", "Unassigned"))
        module = {"id": gid, "name": c["guide"].get("name") or gid, "application": app_name, "pillar": pillar_name}
        name = f"{gid}_config_context.md"
        path = config_context.write_config_context(module, c, confirmed, qinfo, root / cfg["answers_dir"] / name)
        written.append(path)
    return written


def run(config: Path, today: str | None = None) -> dict:
    root = config.parent
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    P = lambda k: root / cfg[k]
    facts = Facts(P("facts"), P("fact_state"))
    changes = facts.update_state(today)

    cats = []
    for e in _catalog_entries(cfg):
        cats.append((load(root / e["catalog"], P("roles")), root / e["fit_gap"]))
    gids = [c["guide"]["id"] for c, _ in cats]
    for c, fit_gap in cats:
        # Training/<L3-ID>/ for new processes; never removes anything. Only for catalogs whose workbook is written
        # under the repository's output folder, so a run on a scratch copy of the config creates nothing there.
        if fit_gap.resolve().is_relative_to(training_folders.layout.OUTPUT.resolve()):
            training_folders.ensure_training_folders(c)
    if len(set(gids)) != len(gids):
        raise CatalogError(f"duplicate guide IDs across catalogs: {gids}")
    # Registered catalog IDs against applications, pillars and questionnaire prefixes. Unregistered files in the catalog
    # folder are left to `python id_check.py`, so a stray copy does not stop a run.
    registered = {c["guide"]["id"]: [Path(e["catalog"]).name]
                  for e, (c, _) in zip(_catalog_entries(cfg), cats)}
    id_errors, _ = id_check.check_ids(registered, yaml.safe_load(id_check.APPLICATIONS.read_text(encoding="utf-8")),
                                      cfg.get("modules") or [])
    if id_errors:
        raise CatalogError("ID collisions:\n  " + "\n  ".join(id_errors))
    # Area and process IDs must also be unique across catalogs: question links resolve by ID alone, so a repeated ID
    # silently sends a question to the wrong catalog (PRJ uses PEM-*, PJC-* and PJB-* area codes, for example).
    owners = {}
    for e, (c, _) in zip(_catalog_entries(cfg), cats):
        for area in c["areas"]:
            owners.setdefault(area["id"], []).append(e["catalog"])
        for _, p in iter_processes(c):
            owners.setdefault(p["id"], []).append(e["catalog"])
    clashes = {k: v for k, v in owners.items() if len(v) > 1}
    if clashes:
        raise CatalogError("duplicate area or process IDs across catalogs: "
                           + "; ".join(f"{k} in {', '.join(v)}" for k, v in sorted(clashes.items())))
    names, known = {}, set()
    for c, _ in cats:
        for _, p in iter_processes(c):
            names[p["id"]] = p["name"]
            known.add(p["id"])

    # Question IDs must be unique across every registered questionnaire: status and context are keyed by ID.
    seen = {}
    for m in cfg["modules"]:
        qd = yaml.safe_load((root / m["questions"]).read_text(encoding="utf-8"))
        for sec in qd.get("sections", []):
            for it in sec.get("questions", []):
                if "id" in it:
                    seen.setdefault(it["id"], []).append(m["questions"])
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    if dups:
        raise ValueError("duplicate question IDs across questionnaires: "
                         + "; ".join(f"{k} in {', '.join(v)}" for k, v in sorted(dups.items())))
    module_rows, l3_to_q_all, status_all, notes = {}, {}, {}, []
    qinfo = {}   # question ID -> business wording, answer, status and fact keys, for the configuration context files
    # reverse sync: answers typed in the questionnaire workbook (BA capture point) flow into the answer workbooks
    typed = (questionnaire_workbook.typed_by_module(root, cfg["questionnaire_workbook"])
             if cfg.get("questionnaire_workbook") else {})
    for m in cfg["modules"]:
        qpath = root / m["questions"]
        _, analyst_md, _ = render(qpath, root / cfg["questionnaire_out"], facts)
        out = root / cfg["answers_dir"] / f"{m['prefix']}_answers.xlsx"
        prefill = root / m["prefill"] if m.get("prefill") else None
        rel = (Path(cfg["answers_dir"]) / f"{m['prefix']}_answers.xlsx").as_posix()   # config uses '/', Windows str() gives '\\'
        rows, _ = answers.build(qpath, facts, prefill, out, today, overrides=typed.get(rel, {}), notes=notes)
        module_rows[m["prefix"]] = rows
        status_all.update(answers.status_by_question(rows))
        q_to_l3, l3_to_q, missing = load_questionnaire(analyst_md, gids)
        for q, refs in q_to_l3.items():
            for r in refs or []:
                if r not in known:
                    notes.append(f"{m['prefix']}: {q} references unknown process {r}")
        notes += [f"{m['prefix']}: {q} has no *Catalog:* line" for q in missing]
        for k, v in l3_to_q.items():
            l3_to_q_all.setdefault(k, []).extend(v)
        qdoc = yaml.safe_load(qpath.read_text(encoding="utf-8"))
        title = qdoc["title"]
        by_id = {r["Question ID"]: r for r in rows}
        for _sec, it, qid in question_items(qdoc)[0]:
            r = by_id.get(qid, {})
            qinfo[qid] = {"text": facts.render(it["text"], "business"), "answer": r.get("Answer"),
                          "status": r.get("Answer Status"), "facts": facts.keys_in(it["text"]),
                          "processes": list(q_to_l3.get(qid) or [])}
        answers.context_pack(m["prefix"], title, rows, facts, root / cfg["answers_dir"] / f"{m['prefix']}_context_pack.md", names,
                            link_base=cfg.get("archimate_link_base"))

    config_files = _write_config_contexts(cats, cfg, root, facts, qinfo)
    coverage = []
    for c, fg in cats:
        fg.parent.mkdir(parents=True, exist_ok=True)
        write_xlsx(c, fg, l3_to_q_all, status_all)
        gaps = [f"{p['id']} {p['name']}" + (" (relevance: review)" if p["relevance"] == "review" else "")
                for _, p in iter_processes(c) if p["node_type"] != "reference" and not l3_to_q_all.get(p["id"])]
        n3 = sum(1 for _, p in iter_processes(c) if p["node_type"] != "reference")
        coverage.append((c["guide"]["id"], n3 - len(gaps), n3, gaps))
    wb_info = None
    if cfg.get("questionnaire_workbook"):
        wb_out, wb_counts, wb_notes = questionnaire_workbook.build(root, cfg["questionnaire_workbook"], facts, today)
        notes += [f"questionnaire workbook: {n}" for n in wb_notes]
        wb_info = (wb_out, wb_counts)
    pol_info = None
    if cfg.get("policy_register"):
        qfiles = {m["questions"] for m in cfg["modules"]}
        qfiles |= {s["questions"] for s in (cfg.get("questionnaire_workbook") or {}).get("sheets", [])}
        known_q = set()
        for f in qfiles:
            qd = yaml.safe_load((root / f).read_text(encoding="utf-8"))
            items, ws_id, _ = question_items(qd)
            known_q |= {qid for *_, qid in items} | ({ws_id} if ws_id else set())
        out, n, pol_problems = policy_register.build(root, cfg["policy_register"], known_q, known, facts, today)
        notes += pol_problems
        pol_info = (out, n)
    packs = []
    for sp in cfg.get("session_packs", []):
        qfiles = {m["questions"] for m in cfg["modules"]}
        qfiles |= {s["questions"] for s in (cfg.get("questionnaire_workbook") or {}).get("sheets", [])}
        packs.append(facts_session_pack.build(root, sp, facts, qfiles, today))
    answers.report(module_rows, facts, P("report"), today, coverage=coverage, problems=notes)
    facts.save_state()
    return {"changes": changes, "rows": module_rows, "coverage": coverage, "problems": notes, "workbook": wb_info, "policy": pol_info, "packs": packs, "config_files": config_files}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, required=True)
    a = ap.parse_args()
    try:
        res = run(a.config.resolve())
    except (FactsError, CatalogError) as e:
        print(e, file=sys.stderr)
        return 2
    for k, old, new in res["changes"]:
        print(f"fact confirmed: {k} v{old} -> v{new}")
    for pfx, rows in res["rows"].items():
        c = {s: sum(r["Answer Status"] == s for r in rows) for s in ("Captured", "Stale", "Unanswered")}
        print(f"{pfx}: {c['Captured']} captured, {c['Stale']} stale, {c['Unanswered']} unanswered")
    for gid, got, n, gaps in res["coverage"]:
        print(f"{gid}: {got}/{n} processes covered by at least one question")
    if res.get("workbook"):
        out, counts = res["workbook"]
        print(f"questionnaire workbook: {out.name} — " + ", ".join(f"{k}: {v}" for k, v in counts.items()))
    if res.get("policy"):
        print(f"policy register: {res['policy'][0].name} — {res['policy'][1]} requirements")
    for out, n in res.get("packs", []):
        print(f"session pack: {out.name} — {n} facts")
    if res.get("config_files"):
        print(f"configuration context files: {len(res['config_files'])}")
    for p in res["problems"]:
        print("PROBLEM", p)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
