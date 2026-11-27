"""
facts_session_pack -- a confirmation pack for the owners of shared facts, generated from the facts file
and the questionnaires so it can't drift from them.

For each fact owned by the selected owners: current value and source, the questions that confirm it
('confirms_facts' in the question YAML), the questions whose text depends on it ({{fact:key}}), and how
to record the decision.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import Path

import yaml

from render_questionnaire import question_items


def build(root: Path, spec: dict, facts, question_files, today=None):
    today = today or dt.date.today().isoformat()
    confirms, reads, texts = defaultdict(list), defaultdict(list), {}
    for f in sorted(question_files):
        q = yaml.safe_load((root / f).read_text(encoding="utf-8"))
        for _, it, qid in question_items(q)[0]:
            texts[qid] = facts.render(it["text"], "business")
            for k in it.get("confirms_facts", []):
                confirms[k].append(qid)
            for k in facts.keys_in(it["text"]):
                reads[k].append(qid)
    owners = spec["owners"]
    keys = [k for k, f in facts.facts.items() if f["owner"] in owners and f["status"] != "Retired"]
    L = [f"# {spec['title']}", "",
         f"*Generated {today} from facts/shared_facts.yaml and the questionnaires. Internal.*", "",
         "## Purpose", "",
         f"Confirm the shared facts owned by {', '.join(owners)} before the first workshop, so the business "
         "questionnaires show confirmed values instead of '[to be confirmed by …]' placeholders.", "",
         "## What 'confirmed' means", "",
         "- **Current-state facts** (structure, calendar, currencies): the value correctly describes how the business "
         "operates today. It isn't a design decision for Oracle. Oracle design choices, such as how business units "
         "map to Oracle structures, are made later.",
         "- **Policy facts:** the value is the policy currently in force.",
         "- A fact can be confirmed as is, corrected and then confirmed, or deferred with a named follow-up.", "",
         "## How to record the outcome", "",
         "In `facts/shared_facts.yaml`, for each fact: correct `value` if needed, set `status: Confirmed`, and fill "
         "`confirmed_by` and `confirmed_date`. Then run `run_discovery.py`. Business editions and the questionnaire "
         "workbook pick up the confirmed values, and any answer already given against a different value is flagged Stale.", "",
         f"## Agenda (about {max(30, 5 * len(keys))} minutes)", ""]
    L += [f"{i}. {facts.facts[k]['label']} ({k})" for i, k in enumerate(keys, 1)]
    L += ["", "## Facts to confirm", ""]
    for k in keys:
        f = facts.facts[k]
        val = f["value"] if isinstance(f["value"], list) else [f["value"]]
        L += [f"### {f['label']} — `{k}`", "",
              f"**Owner:** {f['owner']} · **Status:** {f['status']} · **Source:** {f.get('source', '-')}", "",
              "**Current value:**", ""] + [f"- {v}" for v in val] + [""]
        if f.get("note"):
            L += [f"**Note:** {f['note']}", ""]
        if confirms.get(k):
            L += ["**Questions that confirm it:**", ""] + [f"- {q}: {texts[q]}" for q in sorted(set(confirms[k]))] + [""]
        if reads.get(k):
            L += [f"**Questions that show this value to the business:** {', '.join(sorted(set(reads[k])))}", ""]
        L += ["**Decision:** ☐ Confirm as is ☐ Correct to: ______________________ ☐ Defer (owner/date): ______________", ""]
    other = sorted({f["owner"] for f in facts.facts.values()} - set(owners))
    L += ["## Not in this session", "",
          "Facts owned by other groups, confirmed separately: " + ", ".join(other) + ".", ""]
    out = root / spec["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8")
    return out, len(keys)
