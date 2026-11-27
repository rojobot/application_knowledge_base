"""Configuration & Support: a computed group of setup, configuration and support tasks.

The group is not a catalog. It is built from the application tree the viewer already
has, and the same function runs again whenever that tree is reloaded.
"""
from __future__ import annotations

import re

WORD = re.compile(r"\b(?:set[\s-]?up|configur(?:e|ation|ing)|support)\b", re.IGNORECASE)


def configuration_support(app: dict) -> dict | None:
    """Pillars, then modules, then setup links. None when the application has no matches."""
    tasks = _collect(app)
    if not tasks:
        return None
    groups = _groups(tasks)
    buckets: dict[tuple, dict] = {}
    for members in groups:
        members.sort(key=lambda task: (task["pillar_index"], task["module_name"].casefold(), task["module_id"].casefold(), task["seq"]))
        home = members[0]
        pillars = {task["pillar_id"] for task in members}
        shared = len(pillars) > 1
        also = [_ref(task) for task in members[1:]]
        buckets.setdefault(_slot(shared, home), {"name": home["module_name"], "source_pillar_id": home["pillar_id"], "links": []})
        buckets[_slot(shared, home)]["links"].append((home["seq"], _link(home, also, pointer=False)))
        if not shared:
            for task in members[1:]:
                slot = (task["pillar_id"], task["module_id"])
                buckets.setdefault(slot, {"name": task["module_name"], "source_pillar_id": task["pillar_id"], "links": []})
                buckets[slot]["links"].append((task["seq"], _link(home, [], pointer=True, source=task)))
    pillars_out = []
    common = _pillar("COMMON", "Common", buckets)
    if common:
        pillars_out.append(common)
    for pillar in app.get("pillars") or []:
        built = _pillar(pillar["id"], pillar["name"], buckets)
        if built:
            pillars_out.append(built)
    if not pillars_out:
        return None
    return {"id": "CONFIG", "name": "Configuration & Support", "pillars": pillars_out}


def visible_support(group: dict | None, hidden) -> dict | None:
    """Drop links whose process is hidden, and drop modules and pillars that then have nothing."""
    if not group:
        return None
    pillars = []
    for pillar in group.get("pillars") or []:
        modules = []
        for module in pillar.get("modules") or []:
            links = []
            for link in module.get("links") or []:
                if hidden(link["id"]) or hidden(link.get("source_id") or link["id"]):
                    continue
                also = [item for item in link.get("also") or [] if not hidden(item["id"])]
                links.append({**link, "also": also, "also_count": len(also)})
            if links:
                modules.append({**module, "links": links})
        if modules:
            pillars.append({**pillar, "modules": modules})
    if not pillars:
        return None
    return {**group, "pillars": pillars}


def support_lines(app_name: str, group: dict | None) -> list[str]:
    """Summary lines for viewer --check. Counts only; the module list stays on the link."""
    if not group:
        return []
    pillars = group["pillars"]
    common = any(pillar["id"] == "COMMON" for pillar in pillars)
    real = len(pillars) - (1 if common else 0)
    modules = sum(len(pillar["modules"]) for pillar in pillars)
    links = sum(len(module["links"]) for pillar in pillars for module in pillar["modules"])
    head = "Common plus " if common else ""
    lines = [f"{app_name} / Configuration & Support: {head}{real} pillars, {modules} modules, {links} links"]
    for pillar in pillars:
        for module in pillar["modules"]:
            for link in module["links"]:
                if link.get("pointer"):
                    continue
                if pillar["id"] == "COMMON" and link.get("also_count"):
                    lines.append(f"{pillar['id']} / {module['id']} / {link['name']}: {link['also_count']} other modules")
                elif link.get("also"):
                    names = ", ".join(item["module_id"] for item in link["also"])
                    lines.append(f"{pillar['id']} / {module['id']} / {link['name']}: same task also on {names}")
    return lines


def module_task_processes(module: dict) -> list[tuple[dict, dict]]:
    """(area, process) pairs in one module that count as configuration tasks. The one place the rule is applied."""
    areas = []
    if module.get("overview"):
        areas.append({"id": module["id"] + "-OVW", "name": "Overview", "processes": module["overview"]})
    areas.extend(module.get("areas") or [])
    found = []
    for area in areas:
        for proc in area.get("processes") or []:
            if _eligible(proc, area.get("name") or "", module.get("id") or ""):
                found.append((area, proc))
    return found


def _collect(app: dict) -> list[dict]:
    tasks = []
    for index, pillar in enumerate(app.get("pillars") or []):
        if pillar.get("id") in ("COMMON", "CONFIG"):
            continue
        for module in pillar.get("modules") or []:
            for area, proc in module_task_processes(module):
                tasks.append({
                    "seq": len(tasks),
                    "pillar_index": index,
                    "pillar_id": pillar["id"],
                    "pillar_name": pillar.get("name") or pillar["id"],
                    "module_id": module["id"],
                    "module_name": module.get("name") or module["id"],
                    "area_id": area.get("id") or "",
                    "area_name": area.get("name") or "",
                    "proc": proc,
                })
    return tasks


def _eligible(proc: dict, area_name: str, module_id: str) -> bool:
    if (proc.get("node_type") or "") == "questions":
        return False
    if (proc.get("name") or "").strip().casefold() == "overview":
        return False
    if module_id.upper() == "CFG":
        return True
    return bool(WORD.search(f"{proc.get('name') or ''} {area_name}"))


def _groups(tasks: list[dict]) -> list[list[dict]]:
    parent = list(range(len(tasks)))

    def find(item: int) -> int:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: int, right: int) -> None:
        left, right = find(left), find(right)
        if left != right:
            parent[right] = left

    by_chapter: dict[tuple, list[int]] = {}
    by_guide: dict[tuple, list[int]] = {}
    for index, task in enumerate(tasks):
        by_chapter.setdefault(_chapter_key(task), []).append(index)
        guide = _guide_key(task)
        if guide:
            by_guide.setdefault(guide, []).append(index)
    for indexes in list(by_chapter.values()) + list(by_guide.values()):
        for index in indexes[1:]:
            union(indexes[0], index)
    grouped: dict[int, list[dict]] = {}
    for index, task in enumerate(tasks):
        grouped.setdefault(find(index), []).append(task)
    return list(grouped.values())


def _chapter_key(task: dict) -> tuple:
    module_id = task["module_id"]
    area_id = task["area_id"]
    prefix = module_id + "-"
    suffix = area_id[len(prefix):] if area_id.startswith(prefix) else area_id
    return (suffix.casefold(), task["area_name"].casefold(), (task["proc"].get("name") or "").casefold())


def _guide_key(task: dict) -> tuple | None:
    doc = (task["proc"].get("doc") or "").strip()
    if not doc:
        return None
    return ("doc", doc.casefold(), (task["proc"].get("name") or "").casefold())


def _slot(shared: bool, home: dict) -> tuple:
    return ("COMMON", home["module_id"]) if shared else (home["pillar_id"], home["module_id"])


def _ref(task: dict) -> dict:
    proc = task["proc"]
    return {
        "id": proc["id"],
        "name": proc.get("name") or proc["id"],
        "module_id": task["module_id"],
        "module_name": task["module_name"],
        "pillar_id": task["pillar_id"],
        "area_id": task["area_id"],
    }


def _link(home: dict, also: list, pointer: bool, source: dict | None = None) -> dict:
    proc = home["proc"]
    opened = source["proc"] if source else proc
    return {
        "id": proc["id"],
        "source_id": opened["id"],
        "name": proc.get("name") or proc["id"],
        "status": opened.get("status") or proc.get("status") or "",
        "node_type": proc.get("node_type") or "process",
        "has_map": bool(proc.get("has_map")),
        "in_scope": bool(proc.get("in_scope")),
        "area_id": home["area_id"],
        "pillar_id": home["pillar_id"],
        "module_id": home["module_id"],
        "module_name": home["module_name"],
        "pointer": pointer,
        "home_id": proc["id"],
        "also": also,
        "also_count": len(also),
    }


def _pillar(pillar_id: str, name: str, buckets: dict) -> dict | None:
    modules = []
    for (bucket_pillar, module_id), bucket in buckets.items():
        if bucket_pillar != pillar_id:
            continue
        links = [link for _seq, link in sorted(bucket["links"], key=lambda item: item[0])]
        modules.append({
            "id": module_id,
            "name": bucket["name"],
            "source_pillar_id": bucket["source_pillar_id"],
            "links": links,
        })
    if not modules:
        return None
    modules.sort(key=lambda module: (module["name"].casefold(), module["id"].casefold()))
    return {"id": pillar_id, "name": name, "modules": modules}
