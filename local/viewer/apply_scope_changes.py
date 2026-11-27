#!/usr/bin/env python3
"""Apply a scope-changes file exported from the static site (dist/web admin mode) on the desktop.

The static site cannot save anything. An administrator ticks processes and steps in or out of scope in the
browser, then uses "Export scope changes" to download a JSON file. This command applies that file through the
same code as the live viewer (process_flags.yaml, scope_changes.jsonl), so the rules and the change log are identical.

    python local/viewer/apply_scope_changes.py scope_changes_DOMAIN-name_2026-10-21.json --dry-run
    python local/viewer/apply_scope_changes.py scope_changes_DOMAIN-name_2026-10-21.json
    python local/viewer/apply_scope_changes.py FILE --force            apply even where the flag changed since the export
    python local/viewer/apply_scope_changes.py FILE --approved-by "Name"

A change is skipped, and listed, when the current flag no longer matches the "previous" value in the file (someone
else changed it after the export), unless --force is given. Then run publish_static.py to republish the site.

File format (version 1):
    {"format": "rex-scope-changes", "version": 1, "exported": "<ISO time>", "user": "<signed-in user>",
     "reason": "<text>", "changes": [{"level": "process", "id": "ABS-AAP-01", "in_scope": true, "previous": false},
                                    {"level": "step", "id": "ABS-AAP-01/S03", "in_scope": false, "previous": true}]}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

FORMAT = "rex-scope-changes"
MAX_CHANGES = 5000
META_MAX = 300


def load_file(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path.name}: cannot read as JSON ({exc})") from exc
    if not isinstance(doc, dict) or doc.get("format") != FORMAT or doc.get("version") != 1:
        raise ValueError(f"{path.name}: not a version 1 {FORMAT} file")
    changes = doc.get("changes")
    if not isinstance(changes, list) or not changes:
        raise ValueError(f"{path.name}: no changes listed")
    if len(changes) > MAX_CHANGES:
        raise ValueError(f"{path.name}: more than {MAX_CHANGES} changes")
    for key in ("reason", "user", "exported"):
        if not isinstance(doc.get(key, ""), str):
            raise ValueError(f"{path.name}: {key} must be text")
    return doc


def plan_changes(changes: list, current) -> dict:
    """Sort changes into apply / unchanged / conflict / invalid.

    current(level, id) returns the present in_scope value, or None when the process or step is unknown.
    A repeated ID keeps its last entry."""
    last: dict = {}
    for item in changes:
        if not isinstance(item, dict):
            last[repr(item)] = item
            continue
        last[(item.get("level"), item.get("id"))] = item
    plan = {"apply": [], "unchanged": [], "conflict": [], "invalid": []}
    for item in last.values():
        if (not isinstance(item, dict) or item.get("level") not in ("process", "step")
                or not isinstance(item.get("id"), str) or not isinstance(item.get("in_scope"), bool)
                or ("previous" in item and not isinstance(item["previous"], bool))
                or (item["level"] == "step" and item["id"].count("/") != 1)):
            plan["invalid"].append(item)
            continue
        now = current(item["level"], item["id"])
        if now is None:
            plan["invalid"].append({**item, "why": "unknown process or step"})
        elif now == item["in_scope"]:
            plan["unchanged"].append(item)
        elif "previous" in item and item["previous"] != now:
            plan["conflict"].append({**item, "now": now})
        else:
            plan["apply"].append(item)
    return plan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="show what would change; write nothing")
    ap.add_argument("--force", action="store_true", help="also apply changes whose flag moved since the export")
    ap.add_argument("--approved-by", default="", help="recorded in the change log; default is the user in the file")
    args = ap.parse_args(argv)

    try:
        doc = load_file(args.file)
    except ValueError as exc:
        print(exc)
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import server  # the live viewer's flag and change-log code
    index = server.INDEX
    index.reload()

    def current(level, ident):
        if level == "process":
            return bool(index.flag(ident)["in_scope"]) if ident in index._procs else None
        pid, step = ident.split("/")
        if pid not in index._procs or step not in {s["id"] for s in index._procs[pid]["step_list"]}:
            return None
        return ident not in index.steps_out

    plan = plan_changes(doc["changes"], current)
    todo = plan["apply"] + (plan["conflict"] if args.force else [])
    print(f"{args.file.name}: {len(todo)} to apply, {len(plan['unchanged'])} already set, "
          f"{len(plan['conflict'])} changed since export{' (applying: --force)' if args.force else ' (skipped)'}, "
          f"{len(plan['invalid'])} invalid")
    for item in plan["conflict"]:
        print(f"  conflict {item['level']} {item['id']}: file expects {item.get('previous')}, now {item['now']}, wants {item['in_scope']}")
    for item in plan["invalid"]:
        print(f"  invalid {item}")
    if args.dry_run:
        return 0 if not plan["invalid"] else 1

    reason = (doc.get("reason", "").strip() + f" [via static site, exported {doc.get('exported', '?')}]").strip()[:META_MAX]
    meta = {"reason": reason, "approved_by": args.approved_by or doc.get("user") or "unknown"}
    done = 0
    for item in todo:
        try:
            if item["level"] == "process":
                index.set_flag(item["id"], {"in_scope": item["in_scope"]}, meta)
            else:
                pid, step = item["id"].split("/")
                index.set_flag(pid, {"step": step, "in_scope": item["in_scope"]}, meta)
            done += 1
        except (KeyError, ValueError, OSError) as exc:
            print(f"  failed {item['level']} {item['id']}: {exc}")
    print(f"Applied {done} change(s) to process_flags.yaml and scope_changes.jsonl. "
          "Run publish_static.py to republish the site.")
    return 0 if done == len(todo) and not plan["invalid"] else 1


if __name__ == "__main__":
    sys.exit(main())
