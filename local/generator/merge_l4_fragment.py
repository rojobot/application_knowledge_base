#!/usr/bin/env python3
"""merge_l4_fragment -- validate an L4 fragment and merge it into a catalog.

A fragment is written by a person or a model for one backlog task (docs/sprints/L4_Build_Tasks.yaml):

    REC-OVR-04:
      status: ok                  # or: skip
      notes: optional L3 note     # added only if the L3 has no notes yet
      steps:
        - {id: S01, name: "...", type: startEvent, lane: HR_APP_ADMIN, page: 12, next: [S02]}
        - {id: S02, name: "...", type: userTask, lane: HR_APP_ADMIN, page: 12, next: [E01]}
        - {id: E01, name: "...", type: endEvent, lane: HR_APP_ADMIN, page: 12}
    REC-OVR-05:
      status: skip
      reason: reference table, no process steps in the text

    python merge_l4_fragment.py --catalog ../../data/collected/catalog/rec.yaml \\
        --fragment fragment.yaml --roles ../../data/collected/roles/oracle_roles.yaml

What it does:
  * validates each L3 in the fragment; an invalid L3 is rejected and the rest still merge (use --strict
    to merge nothing if anything is rejected);
  * refuses L3 rows that already have steps (existing flows are never overwritten);
  * inserts the steps as text, so the rest of the catalog (comments, quoting, line endings) is untouched;
    a flow-style L3 entry (`- {id: ...}`) is rewritten as a block entry to hold its steps;
  * sets the L3 status to l4-draft;
  * runs `rexflow.py --check` on the result and writes the catalog only if it passes;
  * keeps a copy of the previous catalog in <catalog dir>/.backup/.

Prints a JSON result. Exit codes: 0 all merged or skipped, 2 catalog check failed (nothing written),
3 some L3 rows were rejected, 4 bad input.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l4_coord  # noqa: E402

STEP_TYPES ={"startEvent", "endEvent", "userTask", "serviceTask", "manualTask",
              "exclusiveGateway", "parallelGateway"}
STEP_ID = re.compile(r"^[SE]\d{2,3}$")
STEP_KEYS = ["id", "name", "type", "lane", "page", "ref", "app_service", "notes", "next"]
GENERATOR_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------------------- validation

def next_targets(step) -> list[tuple[str, str | None]]:
    out = []
    for n in step.get("next") or []:
        if isinstance(n, dict):
            out.append((str(n.get("to")), n.get("label")))
        else:
            out.append((str(n), None))
    return out


def validate_steps(steps, roles: set[str], refs: set[str]) -> list[str]:
    errs: list[str] = []
    if not isinstance(steps, list) or not steps:
        return ["steps must be a non-empty list"]
    ids = []
    for i, s in enumerate(steps):
        if not isinstance(s, dict):
            errs.append(f"step {i + 1} is not a mapping")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not STEP_ID.match(sid):
            errs.append(f"step {i + 1}: id {sid!r} must look like S01 or E01")
            continue
        if sid in ids:
            errs.append(f"{sid}: duplicate step id")
        ids.append(sid)
    if errs:
        return errs
    byid = {s["id"]: s for s in steps}
    for s in steps:
        sid = s["id"]
        if not str(s.get("name") or "").strip():
            errs.append(f"{sid}: name is empty")
        t = s.get("type")
        if t not in STEP_TYPES:
            errs.append(f"{sid}: type {t!r} is not one of {sorted(STEP_TYPES)}")
        if s.get("lane") not in roles:
            errs.append(f"{sid}: lane {s.get('lane')!r} is not a role in the roles file")
        page, ref = s.get("page"), s.get("ref")
        if page is None and ref is None:
            errs.append(f"{sid}: needs page or ref")
        if page is not None and not (isinstance(page, int) and not isinstance(page, bool) and page > 0):
            errs.append(f"{sid}: page must be a positive integer (printed page), got {page!r}")
        if ref is not None and ref not in refs:
            errs.append(f"{sid}: ref {ref!r} is not in the catalog refs")
        outs = next_targets(s)
        for to, _ in outs:
            if to not in byid:
                errs.append(f"{sid}: next target {to!r} does not exist")
        if t == "endEvent" and outs:
            errs.append(f"{sid}: an endEvent has no next")
        if t != "endEvent" and not outs:
            errs.append(f"{sid}: needs next (only an endEvent may end a path)")
        if t == "exclusiveGateway":
            if len(outs) < 2:
                errs.append(f"{sid}: exclusive gateway needs at least two branches")
            for to, label in outs:
                if not str(label or "").strip():
                    errs.append(f"{sid}: branch to {to} needs a label")
    starts = [s["id"] for s in steps if s.get("type") == "startEvent"]
    ends = [s["id"] for s in steps if s.get("type") == "endEvent"]
    if len(starts) != 1:
        errs.append(f"needs exactly one startEvent, found {len(starts)}")
    if not ends:
        errs.append("needs at least one endEvent")
    if len(starts) == 1 and not errs:
        seen, stack = set(), [starts[0]]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack += [to for to, _ in next_targets(byid[cur])]
        for sid in byid:
            if sid not in seen:
                errs.append(f"{sid}: not reachable from the startEvent")
    return errs


# ---------------------------------------------------------------- text formatting

_PLAIN = re.compile(r"^[A-Za-z][A-Za-z0-9_./ -]*$")
_RESERVED = {"true", "false", "yes", "no", "null", "on", "off", "~"}


def fmt_scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if v is None:
        return "null"
    s = str(v)
    if _PLAIN.match(s) and s.lower() not in _RESERVED and not s.endswith(" "):
        return s
    return json.dumps(s, ensure_ascii=False)


def fmt_next(nexts) -> str:
    parts = []
    for n in nexts:
        if isinstance(n, dict):
            parts.append("{to: %s, label: %s}" % (fmt_scalar(n["to"]), fmt_scalar(n.get("label", ""))))
        else:
            parts.append(fmt_scalar(n))
    return "[" + ", ".join(parts) + "]"


def fmt_step(s: dict) -> str:
    items = []
    keys = [k for k in STEP_KEYS if k in s] + [k for k in s if k not in STEP_KEYS]
    for k in keys:
        v = s[k]
        if k == "next":
            items.append("next: " + fmt_next(v or []))
        else:
            items.append(f"{k}: {fmt_scalar(v)}")
    return "{" + ", ".join(items) + "}"


def fmt_value(v) -> str:
    if isinstance(v, list):
        return "[" + ", ".join(fmt_scalar(x) if not isinstance(x, (dict, list))
                               else json.dumps(x, ensure_ascii=False) for x in v) + "]"
    if isinstance(v, dict):
        return json.dumps(v, ensure_ascii=False)
    return fmt_scalar(v)


# ---------------------------------------------------------------- locating entries

def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def find_entry(lines: list[str], l3id: str):
    """Return (start, end_exclusive, style) for an L3 entry, or None."""
    blk = re.compile(r"^\s*- id:\s*[\"']?" + re.escape(l3id) + r"[\"']?\s*$")
    flw = re.compile(r"^\s*- \{\s*id:\s*[\"']?" + re.escape(l3id) + r"[\"']?\s*[,}]")
    for i, line in enumerate(lines):
        text = line.rstrip("\r\n")
        if blk.match(text):
            n = indent_of(text)
            j = i + 1
            last = i
            while j < len(lines):
                t = lines[j].rstrip("\r\n")
                if t.strip() and indent_of(t) <= n:
                    break
                if t.strip() and not t.strip().startswith("#"):
                    last = j
                j += 1
            return i, last + 1, "block"
        if flw.match(text):
            depth, quote, j, k = 0, None, i, text.index("{")
            while j < len(lines):
                t = lines[j].rstrip("\r\n")
                while k < len(t):
                    ch = t[k]
                    if quote:
                        if ch == "\\" and quote == '"':
                            k += 1
                        elif ch == quote:
                            quote = None
                    elif ch in "\"'":
                        quote = ch
                    elif ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            return i, j + 1, "flow"
                    k += 1
                j += 1
                k = 0
            return None
    return None


def block_from_flow(lines: list[str], start: int, end: int) -> list[str]:
    n = indent_of(lines[start])
    text = "".join(x.rstrip("\r\n") + " " for x in lines[start:end])
    body = text[text.index("{"):text.rindex("}") + 1]
    data = yaml.safe_load(body)
    pad = " " * n
    out = [f"{pad}- id: {fmt_scalar(data['id'])}"]
    for k, v in data.items():
        if k != "id":
            out.append(f"{pad}  {k}: {fmt_value(v)}")
    return out


def insert_steps(lines: list[str], l3id: str, steps: list[dict], notes: str | None, nl: str) -> list[str]:
    loc = find_entry(lines, l3id)
    if loc is None:
        raise KeyError(l3id)
    start, end, style = loc
    if style == "flow":
        entry = [x + nl for x in block_from_flow(lines, start, end)]
    else:
        entry = [x.rstrip("\r\n") + nl for x in lines[start:end]]
    pad = " " * (indent_of(entry[0]) + 2)
    has_status = False
    has_notes = any(re.match(r"^\s*notes:", x) for x in entry)
    for idx, x in enumerate(entry):
        if re.match(r"^\s*status:", x):
            entry[idx] = f"{pad}status: l4-draft{nl}"
            has_status = True
    if not has_status:
        entry.append(f"{pad}status: l4-draft{nl}")
    if notes and not has_notes:
        entry.append(f"{pad}notes: {json.dumps(notes, ensure_ascii=False)}{nl}")
    entry.append(f"{pad}steps:{nl}")
    for s in steps:
        entry.append(f"{pad}  - {fmt_step(s)}{nl}")
    return lines[:start] + entry + lines[end:]


def add_note(lines: list[str], l3id: str, note: str, nl: str) -> list[str]:
    """Add a notes line to an L3 entry that has none (flow-style entries become block entries)."""
    loc = find_entry(lines, l3id)
    if loc is None:
        raise KeyError(l3id)
    start, end, style = loc
    entry = ([x + nl for x in block_from_flow(lines, start, end)] if style == "flow"
             else [x.rstrip("\r\n") + nl for x in lines[start:end]])
    if any(re.match(r"^\s*notes:", x) for x in entry):
        return lines
    entry.append(" " * (indent_of(entry[0]) + 2) + "notes: " + json.dumps(note, ensure_ascii=False) + nl)
    return lines[:start] + entry + lines[end:]


# ---------------------------------------------------------------- merge

def load_catalog_index(cat: dict) -> dict:
    index = {}
    for a in cat.get("areas", []):
        for p in a.get("processes", []) or []:
            index[p["id"]] = p
    return index


def merge(catalog: Path, fragment: Path, roles_path: Path, dry_run=False, strict=False, run_check=True,
          backup=True, lock=True) -> tuple[dict, int]:
    """Merge under an exclusive lock on the catalog, so several agents can merge into the same catalog:
    each one reads the file after the previous one has finished writing it."""
    if not lock:
        return _merge(catalog, fragment, roles_path, dry_run, strict, run_check, backup)
    with l4_coord.file_lock(catalog.with_name(catalog.name + ".lock")):
        return _merge(catalog, fragment, roles_path, dry_run, strict, run_check, backup)


def _merge(catalog: Path, fragment: Path, roles_path: Path, dry_run=False, strict=False, run_check=True,
           backup=True) -> tuple[dict, int]:
    raw = catalog.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    cat = yaml.safe_load(raw)
    index = load_catalog_index(cat)
    refs = set((cat.get("refs") or {}).keys())
    roles = set((yaml.safe_load(roles_path.read_text(encoding="utf-8")) or {}).get("roles", {}).keys())
    frag = yaml.safe_load(fragment.read_text(encoding="utf-8"))
    result = {"catalog": str(catalog), "merged": [], "skipped": [], "rejected": [], "check": "not run",
              "written": False}
    if not isinstance(frag, dict) or not frag:
        result["error"] = "fragment must be a mapping of L3 id to {status, steps}"
        return result, 4
    good: dict[str, dict] = {}
    skips: dict[str, str] = {}
    for l3id, body in frag.items():
        l3id = str(l3id)
        errs: list[str] = []
        if l3id not in index:
            errs.append("L3 id is not in the catalog")
        elif index[l3id].get("steps"):
            errs.append("L3 already has steps; existing flows are never overwritten")
        if not isinstance(body, dict):
            errs.append("entry must be a mapping with status and steps")
            result["rejected"].append({"id": l3id, "errors": errs})
            continue
        status = body.get("status", "ok")
        if status == "skip":
            if not str(body.get("reason") or "").strip():
                errs.append("skip needs a reason")
            if errs:
                result["rejected"].append({"id": l3id, "errors": errs})
            else:
                result["skipped"].append({"id": l3id, "reason": body["reason"]})
                skips[l3id] = str(body["reason"]).strip().rstrip(".")
            continue
        if status != "ok":
            errs.append(f"status must be ok or skip, got {status!r}")
        if not errs:
            errs += validate_steps(body.get("steps"), roles, refs)
        if errs:
            result["rejected"].append({"id": l3id, "errors": errs})
        else:
            good[l3id] = body
    if strict and result["rejected"]:
        return result, 3
    lines = raw.splitlines(keepends=True)
    for l3id, body in good.items():
        lines = insert_steps(lines, l3id, body["steps"], body.get("notes"), nl)
    for l3id, reason in skips.items():
        lines = add_note(lines, l3id, f"No L4 flow built: {reason}. Confirm at review.", nl)
    new_text = "".join(lines)
    try:
        idx2 = load_catalog_index(yaml.safe_load(new_text))
        for l3id, body in good.items():
            if [s["id"] for s in idx2[l3id].get("steps", [])] != [s["id"] for s in body["steps"]]:
                raise ValueError(f"{l3id}: steps do not round-trip")
    except Exception as exc:  # noqa: BLE001
        result["check"] = f"failed: result does not parse: {exc}"
        return result, 2
    if (good or skips) and run_check:
        cand = catalog.with_name("_candidate_" + catalog.name)
        cand.write_bytes(new_text.encode("utf-8"))
        try:
            proc = subprocess.run([sys.executable, str(GENERATOR_DIR / "rexflow.py"), "--catalog", str(cand),
                                   "--roles", str(roles_path), "--check"], capture_output=True, text=True,
                                  cwd=str(GENERATOR_DIR))
        finally:
            cand.unlink(missing_ok=True)
        if proc.returncode != 0:
            result["check"] = "failed"
            result["check_output"] = (proc.stdout + proc.stderr).strip()[-2000:]
            return result, 2
        result["check"] = "ok"
    elif good or skips:
        result["check"] = "skipped"
    for l3id, body in good.items():
        result["merged"].append({"id": l3id, "steps": len(body["steps"])})
    if (good or skips) and not dry_run:
        if backup:
            bdir = catalog.parent / ".backup"
            bdir.mkdir(exist_ok=True)
            stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copy2(catalog, bdir / f"{catalog.stem}_{stamp}{catalog.suffix}")
        catalog.write_bytes(new_text.encode("utf-8"))
        result["written"] = True
    return result, (3 if result["rejected"] else 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate an L4 fragment and merge it into a catalog.")
    ap.add_argument("--catalog", required=True, type=Path)
    ap.add_argument("--fragment", required=True, type=Path)
    ap.add_argument("--roles", required=True, type=Path)
    ap.add_argument("--dry-run", action="store_true", help="validate and check, write nothing")
    ap.add_argument("--strict", action="store_true", help="merge nothing if any L3 is rejected")
    ap.add_argument("--no-check", action="store_true", help="skip rexflow --check (tests only)")
    ap.add_argument("--no-backup", action="store_true")
    a = ap.parse_args(argv)
    try:
        result, code = merge(a.catalog, a.fragment, a.roles, a.dry_run, a.strict, not a.no_check, not a.no_backup)
    except (OSError, yaml.YAMLError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 4
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
