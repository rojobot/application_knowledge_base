"""Drillable maps for the viewer: all applications, one application, one pillar, one module.

Built from the viewer's tree (CatalogIndex.public_tree), so they follow the same visibility rules. A box is a link only
when there is another diagram behind it:

    home         applications                          -> application map (not for a planned application with no pillars)
    application  application -> pillars -> modules     -> pillar map, module map
    pillar       pillar -> modules                     -> module map
    module       L1 -> L2 areas -> L3, like the ArchiMate module overview
                                                       -> a process that has an L4 flow opens in the viewer (/#PROCESS-ID)

Links to other maps are hashes on the maps page (#application/OFC, #pillar/OFC/HCM, #module/GHR).
"""
from __future__ import annotations

import re


def _mid(s) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", str(s))


def _lab(s) -> str:
    return str(s).replace('"', "#quot;")


def _counts(module: dict, scope_only: bool = False) -> dict:
    procs = [p for a in module["areas"] for p in a["processes"] if not scope_only or p.get("in_scope")]
    return {"areas": len(module["areas"]), "l3": len(procs),
            "flows": sum(1 for p in procs if p["node_type"] == "process" and p["has_map"])}


def _facts(c: dict) -> str:
    return f"{c['areas']} areas · {c['l3']} L3 · {c['flows']} flows"


def _page(kind, title, crumbs, lines, links, legend=""):
    return {"kind": kind, "title": title, "crumbs": crumbs, "mermaid": "\n".join(lines), "links": links, "legend": legend}


HOME = {"label": "All applications", "href": "#home"}


def home_map(tree: dict) -> dict:
    lines = ["flowchart LR", '  ALL["All applications"]']
    clicks, links = [], []
    for app in tree["applications"]:
        n = _mid("A_" + app["id"])
        mods = sum(len(p["modules"]) for p in app["pillars"])
        planned = not app["pillars"]
        lines.append(f'  ALL --> {n}["{_lab(app["name"])}<br/>' + ("planned, not cataloged yet" if planned else
                                                                  f'{len(app["pillars"])} pillars · {mods} modules') + '"]')
        if planned:
            lines.append(f"  class {n} planned")
        else:
            clicks.append(f'  click {n} href "#application/{app["id"]}" "Open the application map"')
            links.append({"label": app["name"], "href": f"#application/{app['id']}"})
    lines.append("  classDef planned fill:#f4f4f4,stroke:#888,stroke-dasharray:4 3")
    return _page("home", "Applications", [], lines + clicks, links,
                 "Click an application to see its pillars and modules. Dashed = planned, not cataloged yet.")


def application_map(tree: dict, app_id: str) -> dict | None:
    app = next((a for a in tree["applications"] if a["id"] == app_id), None)
    if app is None:
        return None
    lines = ["flowchart LR", f'  APP["{_lab(app["name"])}"]']
    clicks, links = [], []
    for pil in app["pillars"]:
        pn = _mid("P_" + pil["id"])
        lines.append(f'  APP --> {pn}["{_lab(pil["name"])}<br/>{len(pil["modules"])} modules"]')
        clicks.append(f'  click {pn} href "#pillar/{app_id}/{pil["id"]}" "Open the pillar map"')
        links.append({"label": pil["name"], "href": f"#pillar/{app_id}/{pil['id']}"})
        for mod in pil["modules"]:
            mn = _mid("M_" + mod["id"])
            lines.append(f'  {pn} --> {mn}["{_lab(mod["id"] + " " + mod["name"])}"]')
            clicks.append(f'  click {mn} href "#module/{mod["id"]}" "Open the module map"')
            links.append({"label": f"{mod['id']} {mod['name']}", "href": f"#module/{mod['id']}"})
    if app["pillars"]:
        lines += ["  classDef pillar stroke-width:3px",
                  "  class " + ",".join(_mid("P_" + p["id"]) for p in app["pillars"]) + " pillar"]
    return _page("application", app["name"], [HOME], lines + clicks, links,
                 "Click a pillar for its modules, or a module for its process map.")


def pillar_map(tree: dict, app_id: str, pillar_id: str) -> dict | None:
    app = next((a for a in tree["applications"] if a["id"] == app_id), None)
    pil = next((p for p in (app or {"pillars": []})["pillars"] if p["id"] == pillar_id), None)
    if pil is None:
        return None
    lines = ["flowchart LR", f'  PIL["{_lab(pil["name"])}"]']
    clicks, links = [], []
    for mod in pil["modules"]:
        mn = _mid("M_" + mod["id"])
        lines.append(f'  PIL --> {mn}["{_lab(mod["id"] + " " + mod["name"])}<br/>{_facts(_counts(mod))}"]')
        clicks.append(f'  click {mn} href "#module/{mod["id"]}" "Open the module map"')
        links.append({"label": f"{mod['id']} {mod['name']}", "href": f"#module/{mod['id']}"})
    crumbs = [HOME, {"label": app["name"], "href": f"#application/{app_id}"}]
    return _page("pillar", pil["name"], crumbs, lines + clicks, links, "Click a module to open its process map.")


def module_map(tree: dict, module_id: str, scope_only: bool = False) -> dict | None:
    found = next(((a, p, m) for a in tree["applications"] for p in a["pillars"] for m in p["modules"]
                  if m["id"] == module_id), None)
    if found is None:
        return None
    app, pil, mod = found
    root = _mid("MOD_" + mod["id"])
    lines = ["flowchart LR", f'  {root}["{_lab(mod["id"] + " " + mod["name"])}"]']
    clicks, links, l4, nonproc = [], [], [], []
    for area in mod["areas"]:
        procs = [p for p in area["processes"] if not scope_only or p.get("in_scope")]
        if not procs:
            continue
        an = _mid("AREA_" + area["id"])
        n_proc = sum(1 for p in procs if p["node_type"] == "process")
        lines.append(f'  {root} --> {an}["{_lab(area["id"] + " " + area["name"])}<br/>{n_proc} processes"]')
        for p in procs:
            pn = _mid("L3_" + p["id"])
            tag = "" if p["node_type"] == "process" else f" ({p['node_type']})"
            lines.append(f'  {an} --> {pn}["{_lab(p["id"] + " " + p["name"] + tag)}"]')
            if p["node_type"] != "process":
                nonproc.append(pn)
            if p["has_map"]:
                l4.append(pn)
                clicks.append(f'  click {pn} href "/#{p["id"]}" "Open the L4 flow"')
                links.append({"label": f"{p['id']} {p['name']}", "href": f"/#{p['id']}"})
    lines += ["  classDef nonproc fill:#f4f4f4,stroke:#888,stroke-dasharray:2 2",
              "  classDef l4 stroke:#2e7d32,stroke-width:3px"]
    if nonproc:
        lines.append("  class " + ",".join(nonproc) + " nonproc")
    if l4:
        lines.append("  class " + ",".join(l4) + " l4")
    crumbs = [HOME, {"label": app["name"], "href": f"#application/{app['id']}"},
              {"label": pil["name"], "href": f"#pillar/{app['id']}/{pil['id']}"}]
    legend = ("L1 module → L2 areas → L3 processes. Thick green border = an L4 flow exists; click it to open the flow. "
              "Grey dashed = report, inquiry or reference (not a process flow).")
    page = _page("module", f"{mod['id']} {mod['name']}", crumbs, lines + clicks, links, legend)
    page["facts"] = _facts(_counts(mod, scope_only))
    return page


def build_map(tree: dict, kind: str, app: str = "", pillar: str = "", module: str = "", scope_only: bool = False):
    """The map for kind home | application | pillar | module, or None when the ID is unknown."""
    if kind == "home":
        return home_map(tree)
    if kind == "application":
        return application_map(tree, app)
    if kind == "pillar":
        return pillar_map(tree, app, pillar)
    if kind == "module":
        return module_map(tree, module, scope_only)
    return None
