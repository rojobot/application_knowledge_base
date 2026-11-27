#!/usr/bin/env python3
"""run_l4_task -- draft L4 flows for backlog tasks with a local model (LM Studio, OpenAI-compatible API).

    python run_l4_task.py --task L4B-WFS-01                  # draft, validate, write the fragment; catalog untouched
    python run_l4_task.py --task L4B-WFS-01 --merge          # also merge the valid flows into the catalog
    python run_l4_task.py --module WFS --limit 3             # the next 3 unfinished tasks of a module
    python run_l4_task.py --list                             # task counts by state

For each L3 in a task it builds a prompt (rules, role list, two example flows from a built catalog, the source
text from extract_guide_section), asks the model for JSON, validates it with merge_l4_fragment, and on errors
sends the errors back once. Valid flows are written to a fragment file; with --merge they go through
merge_l4_fragment (which runs rexflow --check and refuses to overwrite existing steps).

State per task is kept in docs/sprints/L4_Build_State.json (the large tasks file is never rewritten):
drafted (fragment written), merged, partial (some L3 rejected), blocked (nothing usable).
Everything a model produces stays `l4-draft` and unreviewed.

LM Studio: start the local server, load the model with a context of at least 16k tokens, and pass --model if
more than one model is listed.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_guide_section as ex  # noqa: E402
import l4_coord as co  # noqa: E402
import merge_l4_fragment as mg  # noqa: E402

REPO = ex.REPO
TASKS = REPO / "docs" / "sprints" / "L4_Build_Tasks.yaml"
LEGACY_STATE = REPO / "docs" / "sprints" / "L4_Build_State.json"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
LANE_POOLS = REPO / "data" / "collected" / "roles" / "lane_pools.yaml"
WORK = REPO / "scratch" / "l4_work"
CHARS_PER_TOKEN = 3.3

RULES = """You turn one section of an Oracle Fusion Cloud user guide into an L4 process flow for a catalog.

Rules:
- Use ONLY what the source text says. Do not invent steps, systems, roles, decisions or outcomes.
- If the section is not a complete business process (a feature list, an overview, a single setting), model the steps the text supports and end at the last supported step. Say in "notes" what the text does not state. Return status "skip" ONLY for text with nothing a person or the system configures, decides or performs (for example a pure introduction or a diagram caption). Configuration information is NEVER a skip: a list or table of what can be configured (rules, formula types, options, settings, lookups, error handling) is modelled as a configuration flow. Start with the startEvent, then an exclusiveGateway naming the thing being configured ("Which rule to configure?") with one labelled branch per item in the table, each branch a userTask that says what the administrator sets and putting the table's detail in the step's notes, ending in an endEvent. A section that explains how to create, set up, run, review or fix something is likewise modelled, even if short.
- When the text gives a table or list of OPTIONS for one action (for example three ways to generate schedules), model one exclusiveGateway for the choice with a labelled branch per option, and put each option's effect in the step it leads to.
- Also model what the system does automatically when the text says so (checks, validations, notifications) as serviceTask steps.
- If the section is mainly a reference (a table of delivered alerts, fields, codes or settings with no procedure to follow), return status "skip" with the reason "reference table".
- If the section describes several independent tasks with no stated order, do not put them in a sequence. Start with the startEvent, then an exclusiveGateway named "Which task?" with one labelled branch per task, and let each branch end in its own endEvent.
- "notes" and "reason" describe the process or the guide ("the guide does not state ..."). Never mention yourself, "the model" or "the text".
- Step ids: S01, S02 ... for steps and E01, E02 ... for end events. Exactly one startEvent, at least one endEvent.
- type is one of: startEvent, endEvent, userTask, serviceTask, manualTask, exclusiveGateway, parallelGateway.
- A step done by a person is a userTask; done automatically by the application is a serviceTask (add app_service naming the Oracle capability). A decision is an exclusiveGateway with 2+ outgoing branches, and EVERY branch has a short label (for example "Yes", "No", "Approved").
- lane must be one of the allowed lanes below. page is the PRINTED page number shown in the "=== printed page N" marker where the step is described.
- next lists the step ids that follow, as objects {"to": "S02"}, with "label" on gateway branches only. Every step except endEvent has next. Every step must be reachable from the startEvent.
- Use at most 15 steps. If the text lists many similar settings or tasks, give them one step and put the list in that step's "notes".
- Keep step names short and action-led ("Select the transaction", "Review the log"). Put conditions, prerequisites and tips from the text in "notes".
- Reply with one JSON object only: {"status": "ok" | "skip", "reason": "", "notes": "", "steps": [...]}"""


# ---------------------------------------------------------------- model

class ReplyTruncated(Exception):
    """The model hit max_tokens before finishing; retrying with the same budget would fail the same way."""


def lm_models(base: str) -> list[str]:
    """Chat models that are loaded right now. Naming a model that is not loaded makes LM Studio load it (and
    possibly unload another), so the runner never picks one for you."""
    root = base.rstrip("/")
    root = root[:-3] if root.endswith("/v1") else root
    with urllib.request.urlopen(root + "/api/v0/models", timeout=10) as r:
        data = json.load(r)["data"]
    return [m["id"] for m in data if m.get("state") == "loaded" and m.get("type") != "embeddings"
            and "embed" not in m["id"]]


def schema(lanes: list[str]) -> dict:
    step = {
        "type": "object",
        "properties": {
            "id": {"type": "string"}, "name": {"type": "string"},
            "type": {"type": "string", "enum": sorted(mg.STEP_TYPES)},
            "lane": {"type": "string", "enum": lanes},
            "page": {"type": "integer"}, "app_service": {"type": "string"}, "notes": {"type": "string"},
            "next": {"type": "array", "items": {"type": "object", "properties": {
                "to": {"type": "string"}, "label": {"type": "string"}}, "required": ["to"]}},
        },
        "required": ["id", "name", "type", "lane", "page"],
    }
    return {"type": "object", "properties": {
        "status": {"type": "string", "enum": ["ok", "skip"]}, "reason": {"type": "string"},
        "notes": {"type": "string"}, "steps": {"type": "array", "items": step}},
        "required": ["status"]}


def chat(base: str, model: str, messages: list[dict], lanes: list[str], use_schema: bool, max_tokens: int,
         timeout: int) -> str:
    body = {"model": model, "messages": messages, "temperature": 0.1, "max_tokens": max_tokens}
    if use_schema:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "l4_flow", "strict": True, "schema": schema(lanes)}}
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    choice = data["choices"][0]
    content = choice["message"].get("content") or ""
    if choice.get("finish_reason") == "length":
        raise ReplyTruncated(f"reply cut off at max_tokens={max_tokens} ({len(content)} visible characters); a "
                             "thinking model may have spent the budget on reasoning. Raise --max-tokens, use "
                             "--no-think, or pick a non-thinking model")
    return content


def parse_reply(text: str):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    fence = re.search(r"```(?:json|yaml)?\s*(.*?)```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in the reply")
    return json.loads(text[start:end + 1])


def normalise(reply: dict) -> dict:
    """JSON reply -> fragment body; branch objects without a label become plain targets."""
    steps = []
    for s in reply.get("steps") or []:
        s = {k: v for k, v in s.items() if v not in (None, "")}
        nxt = []
        for n in s.get("next") or []:
            if isinstance(n, dict):
                nxt.append({"to": n["to"], "label": n["label"]} if n.get("label") else n["to"])
            else:
                nxt.append(n)
        if s.get("type") == "endEvent":
            s.pop("next", None)           # an end event never has a next; the model often adds an empty one
        else:
            s["next"] = nxt
        steps.append(s)
    body = {"status": reply.get("status", "ok")}
    for k in ("reason", "notes"):
        if reply.get(k):
            body[k] = reply[k]
    if body["status"] == "ok":
        body["steps"] = steps
    return body


# ---------------------------------------------------------------- prompt pieces

def examples(cat_path: Path, n=2) -> str:
    """Two compact real flows (one with a decision) rendered in the reply format."""
    cat = yaml.safe_load(cat_path.read_bytes().decode("utf-8"))
    flows = [p for a in cat["areas"] for p in a.get("processes") or [] if p.get("steps")]
    flows = [p for p in flows if 5 <= len(p["steps"]) <= 12 and all("page" in s for s in p["steps"])]
    with_gw = [p for p in flows if any(s.get("type") == "exclusiveGateway" for s in p["steps"])]
    linear = [p for p in flows if p not in with_gw]
    pick = (with_gw[:1] + linear[:1] + flows)[:n]
    out = []
    for p in pick:
        steps = []
        for s in p["steps"]:
            d = {k: s[k] for k in ("id", "name", "type", "lane", "page", "app_service", "notes") if k in s}
            d["next"] = [{"to": t["to"], "label": t["label"]} if isinstance(t, dict) else {"to": t}
                         for t in s.get("next") or []]
            steps.append(d)
        out.append(f"Example (process: {p['name']}):\n" + json.dumps(
            {"status": "ok", "notes": "", "steps": steps}, ensure_ascii=False))
    return "\n\n".join(out)


_SELF_REFERENCE = re.compile(r"\b(the model|this model|the text|as an ai|i (?:have|will|cannot|can't|used|chose))\b",
                             re.IGNORECASE)


def add_missing_start(body: dict, l3_name: str) -> dict:
    """If the model forgot the startEvent, add one in front of the first step (its most common slip)."""
    steps = body.get("steps") or []
    if not steps or any(s.get("type") == "startEvent" for s in steps):
        return body
    first = steps[0]
    if first.get("id") == "S00" or first.get("type") == "endEvent":
        return body
    start = {"id": "S00", "name": f"Start: {l3_name}", "type": "startEvent", "lane": first.get("lane"),
             "page": first.get("page"), "next": [first["id"]]}
    return dict(body, steps=[start] + steps)


def wording_errors(body: dict) -> list[str]:
    """Catalog text describes the process or the guide, never the author. Returns errors to feed back."""
    errs = []
    fields = [("notes", body.get("notes")), ("reason", body.get("reason"))]
    fields += [(f"{s.get('id')} notes", s.get("notes")) for s in body.get("steps") or []]
    fields += [(f"{s.get('id')} name", s.get("name")) for s in body.get("steps") or []]
    for label, text in fields:
        m = _SELF_REFERENCE.search(text or "")
        if m:
            errs.append(f"{label} says \"{m.group(0)}\"; describe the process or write \"the guide\" instead")
    return errs


def role_list(roles: dict) -> str:
    return "\n".join(f"{k}: {v.get('name', k)}" for k, v in sorted(roles.items()))


_PILLAR_LANES: dict[str, set[str]] = {}


def pillar_lanes(task: dict, roles: dict, cat: dict) -> dict:
    """Roles offered to the model: lanes used by built catalogs of the same pillar, this catalog's proposed
    roles, and external parties. Keeps an HCM flow from using finance roles. Falls back to all roles when the
    pillar has too few built flows to learn from."""
    pillar = task.get("pillar")
    pools = {}
    if LANE_POOLS.exists():
        pools = yaml.safe_load(LANE_POOLS.read_text(encoding="utf-8")) or {}
    pool = (pools.get("pillars") or {}).get(pillar)
    if pool:           # a person-edited list wins over anything computed
        own_roles = {p.get("primary_role") for a in cat.get("areas", []) for p in a.get("processes") or [] or []}
        extra = (pools.get("modules") or {}).get(task.get("module"), [])
        keep = {k for k in set(pool) | set(extra) | own_roles if k in roles}
        if keep:
            return {k: roles[k] for k in keep}
    if pillar not in _PILLAR_LANES:
        used: set[str] = set()
        try:
            pil = yaml.safe_load((REPO / "data" / "collected" / "applications.yaml").read_text(encoding="utf-8"))
            mods = [m for ap in pil["applications"] for p in ap.get("pillars", []) if p["id"] == pillar
                    for m in p["modules"]]
            for m in mods:
                f = REPO / "data" / "collected" / "catalog" / f"{m.lower()}.yaml"
                if not f.exists():
                    continue
                c = yaml.safe_load(f.read_bytes().decode("utf-8"))
                for a in c.get("areas", []):
                    for p in a.get("processes") or [] or []:
                        if p.get("steps"):
                            used.add(p.get("primary_role"))
                            used.update(s.get("lane") for s in p["steps"])
        except (OSError, yaml.YAMLError, KeyError):
            used = set()
        _PILLAR_LANES[pillar] = {u for u in used if u in roles}
    own = {p.get("primary_role") for a in cat.get("areas", []) for p in a.get("processes") or [] or []}
    keep = _PILLAR_LANES[pillar] | {o for o in own if o in roles} | {k for k, v in roles.items()
                                                                     if v.get("kind") == "external"}
    if len(keep) < 6:
        return roles
    return {k: roles[k] for k in keep}


def split_sections(text: str) -> dict[str, str]:
    parts = re.split(r"(?m)^##### L3 (\S+) \|", text)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def build_messages(rules_ctx: str, ex_text: str, task: dict, l3: dict, source: str, errors: list[str] | None,
                   prior: str | None) -> list[dict]:
    user = (f"Process: {l3['id']} {l3['name']}\nModule: {task['module']}, area {task['area']} "
            f"{task.get('area_name') or ''}\nStarts on printed page {l3['page']}.\n"
            + (f"Proposed main role for this process: {l3['proposed_role']}. Use it for steps done by whoever "
               f"sets up or runs the process, unless the source text names a different role.\n"
               if l3.get("proposed_role") else "") + "\n"
            + (f"The NEXT section is titled \"{l3['next_name']}\" (it starts on printed page {l3['next_page']}). "
               f"Ignore everything from that heading onward; it is a different process.\n"
               if l3.get("next_name") else "") +
            f"Source text (the section starts partway down the first page and may include the start of the "
            f"next section at the end):\n{source}\n\nReturn the JSON object for {l3['id']}.")
    msgs = [{"role": "system", "content": RULES + "\n\nAllowed lanes (use the key):\n" + rules_ctx + "\n\n" + ex_text},
            {"role": "user", "content": user}]
    if errors:
        msgs += [{"role": "assistant", "content": prior or ""},
                 {"role": "user", "content": "That reply failed validation:\n- " + "\n- ".join(errors[:12]) +
                  "\nFix these problems and return the full corrected JSON object."}]
    return msgs


# ---------------------------------------------------------------- state

def load_state() -> dict:
    """All task states, from one small file per task (see l4_coord). Folds in the old single-file state once."""
    co.migrate_legacy(LEGACY_STATE)
    return co.all_states()


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- one task

def draft_l3(a, task, l3, src, rules_ctx, ex_text, lanes, roles, refs, log):
    """Return (outcome, body). outcome is ok, skip, or an error/rejected string."""
    errors, prior, raw = None, None, ""
    for attempt in (1, 2, 3):
        msgs = build_messages(rules_ctx, ex_text, task, l3, src, errors, prior)
        if getattr(a, "no_think", True):
            msgs[0] = dict(msgs[0], content="/no_think\n" + msgs[0]["content"])
        try:
            raw = a.chat(a.base, a.model, msgs, lanes, not a.no_schema, a.max_tokens, a.timeout)
            body = normalise(parse_reply(raw))
        except ReplyTruncated as exc:
            if attempt == 3:
                return f"error: {exc}", None
            errors = ["your reply was too long and was cut off; return at most 10 steps, put long lists of "
                      "similar settings in one step with the details in its notes, and keep notes short"]
            prior = "(the previous reply was cut off)"
            log.write(json.dumps({"l3": l3["id"], "attempt": attempt, "errors": errors}) + "\n")
            continue
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return f"error: model call failed: {exc}", None
        except (ValueError, KeyError, TypeError) as exc:
            errors, prior = [f"reply was not usable JSON: {exc}"], raw
            log.write(json.dumps({"l3": l3["id"], "attempt": attempt, "errors": errors}) + "\n")
            continue
        if body["status"] == "skip":
            return "skip", body
        body = add_missing_start(body, l3.get("name") or l3["id"])
        errors = mg.validate_steps(body.get("steps"), set(roles), refs) + wording_errors(body)
        log.write(json.dumps({"l3": l3["id"], "attempt": attempt, "errors": errors,
                              "steps": len(body.get("steps") or [])}) + "\n")
        if not errors:
            return "ok", body
        prior = raw
    return "rejected: " + "; ".join(errors or ["no valid reply"])[:300], None


def run_task(task: dict, a, roles: dict) -> dict:
    cat_path = REPO / task["catalog"]
    cat = yaml.safe_load(cat_path.read_bytes().decode("utf-8"))
    refs = set((cat.get("refs") or {}).keys())
    proposed = {p["id"]: p.get("primary_role") for ar in cat.get("areas", []) for p in ar.get("processes") or [] or []}
    built = {p["id"] for ar in cat.get("areas", []) for p in ar.get("processes") or [] or [] if p.get("steps")}
    flat = ex.ordered_l3(cat)
    nxt = {}
    for row in flat:
        if not isinstance(row.get("page"), int):
            continue
        later = ex.next_section(flat, row["id"])
        if later:
            nxt[row["id"]] = {"next_name": later["name"], "next_page": later["page"]}
    roles = pillar_lanes(task, roles, cat)
    lanes = sorted(roles)
    work = a.work / task["id"]
    work.mkdir(parents=True, exist_ok=True)
    ex.extract(cat_path, [x["id"] for x in task["l3"]], work, task["id"] + "_source", f"##### TASK {task['id']}")
    sections = split_sections((work / (task["id"] + "_source.txt")).read_text(encoding="utf-8"))
    ex_text = examples(REPO / a.examples_catalog)
    rules_ctx = role_list(roles)
    fixed = len(RULES) + len(rules_ctx) + len(ex_text) + 700
    budget_chars = int((a.context - a.max_tokens) * CHARS_PER_TOKEN) - fixed
    fragment: dict = {}
    results: dict[str, str] = {}
    seconds: dict[str, int] = {}
    with (work / "log.jsonl").open("a", encoding="utf-8") as log:
        for l3 in task["l3"]:
            lid = l3["id"]
            if lid in built:
                results[lid] = "ok (already has steps)"
                continue
            l3 = dict(l3, proposed_role=proposed.get(lid) if a.role_hint else None, **nxt.get(lid, {}))
            src = sections.get(lid)
            if not src:
                results[lid] = "error: no source text (see extractor warnings)"
                print(f"  {lid}: {results[lid]}")
                continue
            trunc = ""
            if len(src) > budget_chars:
                src = src[:max(budget_chars, 2000)]
                trunc = " (source truncated to fit the context)"
            co.heartbeat(task["id"], a.agent)             # keep the claim alive during a long task
            t0 = time.time()
            outcome, body = draft_l3(a, task, l3, src, rules_ctx, ex_text, lanes, roles, refs, log)
            seconds[lid] = round(time.time() - t0)
            if outcome == "ok":
                fragment[lid] = body
                if trunc:
                    fragment[lid]["notes"] = (fragment[lid].get("notes", "") +
                                              " Drafted from truncated source text.").strip()
            elif outcome == "skip":
                fragment[lid] = {"status": "skip", "reason": body.get("reason") or "no process steps in the text"}
            results[lid] = outcome + trunc
            print(f"  {lid}: {results[lid]} [{seconds[lid]}s]")
    frag_path = work / (task["id"] + "_fragment.yaml")
    frag_path.write_text(yaml.safe_dump(fragment, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8")
    bad = [v for v in results.values() if v.startswith(("rejected", "error"))]
    good = [v for v in results.values() if v.split(" ")[0] in ("ok", "skip")]
    status = "blocked" if not good else ("partial" if bad else "drafted")
    entry = {"status": status, "updated": now(), "model": a.model, "fragment": str(frag_path), "l3": results,
             "seconds": seconds}
    if a.merge and fragment:
        res, code = mg.merge(cat_path, frag_path, ROLES, dry_run=False, strict=False, run_check=True)
        entry["merge"] = {"code": code, "merged": [m["id"] for m in res["merged"]], "check": res["check"],
                          "rejected": res["rejected"], "written": res["written"]}
        if res["written"]:
            entry["status"] = "partial" if (bad or res["rejected"]) else "merged"
        elif code == 2:
            entry["status"] = "blocked"
            entry["merge"]["check_output"] = res.get("check_output", res["check"])
    entry["agent"] = a.agent
    entry["attempts"] = co.read_state(task["id"]).get("attempts", 0) + 1
    co.write_state(task["id"], entry)
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Draft L4 flows for backlog tasks with a local model.")
    ap.add_argument("--task", action="append", default=[])
    ap.add_argument("--module")
    ap.add_argument("--limit", type=int, default=1)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--merge", action="store_true", help="merge valid flows into the catalog (default: draft only)")
    ap.add_argument("--base", default="http://localhost:1234/v1")
    ap.add_argument("--model")
    ap.add_argument("--context", type=int, default=16384, help="context tokens the loaded model has")
    ap.add_argument("--max-tokens", type=int, default=5000, help="reply budget (includes any hidden thinking)")
    ap.add_argument("--think", dest="no_think", action="store_false",
                    help="do not send /no_think (Qwen3-style models then reason first, which needs a larger "
                         "--max-tokens)")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--no-schema", action="store_true", help="do not send a JSON schema (if the server rejects it)")
    ap.add_argument("--examples-catalog", default="data/collected/catalog/ghr.yaml")
    ap.add_argument("--work", type=Path, default=WORK)
    ap.add_argument("--role-hint", action="store_true",
                    help="tell the model each process's proposed role as a default (off: it pulls every step into that lane)")
    ap.add_argument("--max-attempts", type=int, default=None,
                    help="leave a task alone once it has been tried this many times without finishing")
    ap.add_argument("--redo", action="store_true", help="run tasks even if already drafted or merged")
    ap.add_argument("--pillar", help="only tasks of this pillar (HCM, ERP, SCM, PSR, XCT)")
    ap.add_argument("--agent", default=f"{socket.gethostname()}-{os.getpid()}",
                    help="name for the claim on each task; give each agent a different one")
    ap.add_argument("--claim-minutes", type=int, default=co.DEFAULT_TTL)
    a = ap.parse_args(argv)
    a.chat = chat
    tasks = yaml.safe_load(TASKS.read_text(encoding="utf-8"))["tasks"]
    state = load_state()
    if a.list:
        c = collections.Counter(state.get(t["id"], {}).get("status", "not-started") for t in tasks)
        print(json.dumps(dict(c), indent=1))
        for cl in co.active_claims():
            print(f"  claimed: {cl['task']} ({cl['role']}) by {cl['agent']} until {cl['expires_at']}")
        return 0
    if a.task:
        ids = set(a.task)
        todo = [t for t in tasks if t["id"] in ids]
    else:
        todo = co.pick_tasks(tasks, state, "draft", a.module, a.pillar, a.redo, max_attempts=a.max_attempts)
    if not todo:
        print("no matching tasks")
        return 4
    roles = yaml.safe_load(ROLES.read_text(encoding="utf-8"))["roles"]
    if not a.model:
        try:
            ms = [m for m in lm_models(a.base) if "embed" not in m]
        except OSError as exc:
            print(f"cannot reach LM Studio at {a.base}: {exc}")
            return 4
        if len(ms) != 1:
            print("expected exactly one loaded chat model in LM Studio, found "
                  f"{len(ms)}: {ms}. Load one, or name it with --model (naming a model that is not loaded "
                  "makes LM Studio load it)")
            return 4
        a.model = ms[0]
        print(f"model: {a.model} (the loaded model)")
    done = 0
    for t in todo:
        if done >= (len(todo) if a.task else a.limit):
            break
        if not co.claim(t["id"], a.agent, "draft", a.claim_minutes):
            owner = (co.read_claim(t["id"]) or {}).get("agent", "another agent")
            print(f"{t['id']}: claimed by {owner}, skipped")
            continue
        try:
            print(f"{t['id']} ({t['module']} {t['area']}, {len(t['l3'])} L3) as {a.agent}")
            entry = run_task(t, a, roles)
            print(f"  -> {entry['status']}" + (f", merged: {entry['merge']['merged']}" if "merge" in entry else ""))
            done += 1
        finally:
            co.release(t["id"], a.agent)
    if done == 0:
        print("nothing run: every matching task is claimed by another agent")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
