"""Release register rules for ITIL-03.

A release is one or more scope lines. A scope line is
``{application}-{pillar}-{module}-{vendor release}-{scope number}``.
REX assigns the scope number; a file that skips or repeats one is rejected.
``in_scope`` does not place a process on a line.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml


class RegisterError(ValueError):
    """The release register breaks the ITIL-03 identifier rule."""


def placements(pillars: dict) -> tuple[dict, list]:
    """Module id to its application and pillar, and the application list, from applications.yaml."""
    placed, apps, seen = {}, [], set()
    for app in pillars.get("applications") or []:
        app_id = str(app.get("id") or "").strip()
        if not app_id:
            raise RegisterError("An application in applications.yaml has no id.")
        apps.append({"id": app_id, "name": app.get("name") or app_id})
        for pillar in app.get("pillars") or []:
            pillar_id = str(pillar.get("id") or "").strip()
            if not pillar_id:
                raise RegisterError(f"Application {app_id} has a pillar with no id.")
            for module in pillar.get("modules") or []:
                module_id = str(module).strip()
                if module_id in seen:
                    raise RegisterError(f"Module {module_id} is listed under more than one pillar.")
                seen.add(module_id)
                placed[module_id] = {
                    "application": app_id,
                    "application_name": app.get("name") or app_id,
                    "pillar": pillar_id,
                    "pillar_name": pillar.get("name") or pillar_id,
                }
    return placed, apps


def load(path: Path) -> dict:
    """Read the register. A missing file is an empty register, not a populated release."""
    if not path.exists():
        return {"releases": []}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise RegisterError("The release register must be a mapping.")
    return data


def parse_scope_line(text: str, placed: dict) -> dict:
    """Match a scope line to one module in applications.yaml. The longest module prefix wins."""
    raw = str(text or "").strip()
    matches = []
    for module, home in placed.items():
        prefix = f"{home['application']}-{home['pillar']}-{module}-"
        if raw.startswith(prefix):
            matches.append((len(prefix), module, home, prefix))
    if not matches:
        raise RegisterError(
            f"{raw or '(blank)'} is not a scope line for a module in applications.yaml.")
    matches.sort(key=lambda item: item[0], reverse=True)
    _, module, home, prefix = matches[0]
    rest = raw[len(prefix):]
    found = re.fullmatch(r"(.+)-([1-9][0-9]*)", rest)
    if not found:
        raise RegisterError(
            f"{raw} must end with a vendor release and a scope number, for example {prefix}26D-1.")
    vendor, number = found.group(1), int(found.group(2))
    line_id = f"{home['application']}-{home['pillar']}-{module}-{vendor}-{number}"
    if raw != line_id:
        raise RegisterError(f"{raw} does not match the scope line {line_id}.")
    return {
        "id": line_id,
        "application": home["application"],
        "application_name": home["application_name"],
        "pillar": home["pillar"],
        "pillar_name": home["pillar_name"],
        "module": module,
        "vendor_release": vendor,
        "scope_number": number,
    }


def validate(doc: dict, placed: dict, processes: dict | None = None) -> dict:
    """Check the register. ``processes`` maps a process id to ``{"module", "name", "in_scope"}``."""
    if not isinstance(doc, dict):
        raise RegisterError("The release register must be a mapping.")
    raw_releases = doc.get("releases") or []
    if not isinstance(raw_releases, list):
        raise RegisterError("releases must be a list.")
    known = processes or {}
    releases, seen_lines, seen_processes = [], set(), set()
    numbers: dict[tuple, set] = {}
    for index, release in enumerate(raw_releases, 1):
        if not isinstance(release, dict):
            raise RegisterError(f"Release {index} must be a mapping.")
        raw_lines = release.get("lines")
        if not isinstance(raw_lines, list) or not raw_lines:
            raise RegisterError(f"Release {index} must list one or more scope lines.")
        production_for = release.get("production_for") or []
        if isinstance(production_for, str) or not isinstance(production_for, list):
            raise RegisterError(f"Release {index} production_for must be a list of application ids.")
        lines = []
        for raw_line in raw_lines:
            if not isinstance(raw_line, dict):
                raise RegisterError(f"Release {index} has a scope line that is not a mapping.")
            parsed = parse_scope_line(raw_line.get("id"), placed)
            if parsed["id"] in seen_lines:
                raise RegisterError(f"Scope line {parsed['id']} is on more than one release.")
            seen_lines.add(parsed["id"])
            key = (parsed["application"], parsed["pillar"], parsed["module"], parsed["vendor_release"])
            numbers.setdefault(key, set()).add(parsed["scope_number"])
            proc_ids = raw_line.get("processes") or []
            if not isinstance(proc_ids, list) or any(not isinstance(pid, str) or not pid.strip() for pid in proc_ids):
                raise RegisterError(f"{parsed['id']} processes must be a list of process ids.")
            cleaned = []
            for pid in proc_ids:
                pid = pid.strip()
                if pid in seen_processes:
                    raise RegisterError(f"Process {pid} is on more than one scope line.")
                seen_processes.add(pid)
                info = known.get(pid)
                if known and info is None:
                    raise RegisterError(f"Process {pid} on {parsed['id']} is not in the catalog.")
                module = (info or {}).get("module")
                if module and module != parsed["module"]:
                    raise RegisterError(f"Process {pid} belongs to {module}, not {parsed['module']}.")
                if module is None and not (pid == parsed["module"] or pid.startswith(parsed["module"] + "-")):
                    raise RegisterError(f"Process {pid} does not belong to {parsed['module']}.")
                cleaned.append(pid)
            lines.append({**parsed, "processes": cleaned})
        apps_on_release = {line["application"] for line in lines}
        for app_id in production_for:
            if app_id not in apps_on_release:
                raise RegisterError(
                    f"Release {index} is marked in production for {app_id}, which has no scope line on it.")
        releases.append({"production_for": [str(app) for app in production_for], "lines": lines})
    for key, found in numbers.items():
        expected = set(range(1, max(found) + 1))
        if found != expected:
            label = "-".join(key)
            missing = ", ".join(str(n) for n in sorted(expected - found))
            raise RegisterError(
                f"Scope numbers for {label} must run from 1 with none skipped. Missing: {missing}.")
    owners: dict[str, int] = {}
    for index, release in enumerate(releases):
        for app_id in release["production_for"]:
            if app_id in owners:
                raise RegisterError(f"{app_id} has more than one production version.")
            owners[app_id] = index
    _annotate(releases)
    return {"releases": releases}


def _annotate(releases: list) -> None:
    """Mark each line in production, future, or waiting because the application has no production version."""
    production_release = {}
    for release in releases:
        for app_id in release["production_for"]:
            production_release[app_id] = release
    for release in releases:
        for line in release["lines"]:
            current = production_release.get(line["application"])
            if current is None:
                line["state"] = "no production version"
                continue
            on_production = line in current["lines"]
            held = [
                other["scope_number"] for other in current["lines"]
                if (other["application"], other["pillar"], other["module"], other["vendor_release"])
                == (line["application"], line["pillar"], line["module"], line["vendor_release"])
            ]
            if on_production or (held and line["scope_number"] <= max(held)):
                line["state"] = "in production"
            else:
                line["state"] = "future"


def report(doc: dict, pillars: dict, processes: dict) -> dict:
    """Register plus in-scope processes that are on no scope line."""
    placed, apps = placements(pillars)
    parsed = validate(doc, placed, processes)
    assigned = {pid for release in parsed["releases"] for line in release["lines"] for pid in line["processes"]}
    groups: dict[tuple, list] = {}
    for pid, info in sorted(processes.items()):
        if not info.get("in_scope") or pid in assigned:
            continue
        home = placed.get(info.get("module") or "")
        key = (
            home["application"] if home else "",
            home["pillar"] if home else "",
            info.get("module") or "",
        )
        groups.setdefault(key, []).append({"id": pid, "name": info.get("name") or ""})
    unassigned = []
    for (app_id, pillar_id, module_id), procs in groups.items():
        home = placed.get(module_id) or {}
        unassigned.append({
            "application": app_id,
            "application_name": home.get("application_name") or app_id,
            "pillar": pillar_id,
            "pillar_name": home.get("pillar_name") or pillar_id,
            "module": module_id,
            "processes": procs,
        })
    production = []
    for app in apps:
        match = next((r for r in parsed["releases"] if app["id"] in r["production_for"]), None)
        production.append({
            "id": app["id"],
            "name": app["name"],
            "release": [line["id"] for line in match["lines"]] if match else [],
            "state": "in production" if match else "unset",
        })
    return {
        "exit_criteria": "proposed",
        "scope_line_count": sum(len(r["lines"]) for r in parsed["releases"]),
        "releases": parsed["releases"],
        "production": production,
        "unassigned_count": sum(len(g["processes"]) for g in unassigned),
        "unassigned": unassigned,
        "errors": [],
    }
