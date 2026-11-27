"""Legacy applications: their processes mapped to the replacement processes (owner, 2026-11-11).

A legacy application is marked in applications.yaml (`legacy: {replaced_by: [application IDs]}`). Its catalog's L3 processes
name the replacement L3s (`replaced_by`) and their L4 steps the replacement steps (`maps_to: [<process ID>/<step ID>]`,
an empty list meaning the step has no equivalent). rexflow.py checks the form inside one catalog; resolve() checks the
targets across catalogs and links both ways, so the replacement process shows what it replaces and which of its steps
are new.
"""
from __future__ import annotations


def _ref(detail: dict) -> dict:
    return {"id": detail["id"], "name": detail.get("name") or "", "module_id": detail.get("module_id") or ""}


def resolve(procs: dict, loaded_modules: set) -> list:
    """Turn the raw IDs left by the index (detail["replaced_by"], step["maps_to"]) into records, add "replaces" to each
    replacement process and "legacy_steps" to each replacement step. A target in a module this site does not load is
    dropped quietly; a target missing from a loaded module is an error. Returns the errors."""
    errors = []

    def known(target: str, where: str) -> bool:
        if target in procs:
            return True
        module = target.rsplit("-", 2)[0]
        if module in loaded_modules:
            errors.append(f"{where}: replacement {target} is not in its catalog")
        return False

    legacy = [d for d in procs.values() if d.get("replaced_by")]
    for detail in legacy:
        pid = detail["id"]
        targets = [t for t in detail["replaced_by"] if isinstance(t, str) and known(t, pid)]
        detail["replaced_by"] = [_ref(procs[t]) for t in targets]
        for t in targets:
            replaces = procs[t].setdefault("replaces", [])
            if pid not in {r["id"] for r in replaces}:
                replaces.append(_ref(detail))
        for step in detail.get("step_list") or []:
            raw = step.get("maps_to")
            if raw is None:
                continue
            mapped = []
            for ref in raw:
                proc_id, _, step_id = ref.partition("/")
                if proc_id not in targets:
                    continue
                target_steps = {s["id"]: s for s in procs[proc_id].get("step_list") or []}
                if step_id not in target_steps:
                    errors.append(f"{pid}/{step['id']}: maps to {ref}, which is not a step of {proc_id}")
                    continue
                mapped.append({"process": proc_id, "step": step_id, "name": target_steps[step_id].get("name") or ""})
                back = target_steps[step_id].setdefault("legacy_steps", [])
                back.append({"process": pid, "step": step["id"], "name": step.get("name") or ""})
            step["maps_to"] = mapped
            step["mapped"] = True
    return errors


def coverage(detail: dict) -> dict:
    """For a replacement process: how many of its steps a legacy step maps to, and which are new."""
    steps = detail.get("step_list") or detail.get("steps") or []
    new = [s["id"] for s in steps if not s.get("legacy_steps")]
    return {"steps": len(steps), "mapped": len(steps) - len(new), "new": new}
