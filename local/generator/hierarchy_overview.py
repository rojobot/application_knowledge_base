"""Application and pillar overview pages (Mermaid) that drill down to the module review pages.

    by_application/<APP>/<APP>_overview.md                application -> pillars -> modules
    by_application/<APP>/<PILLAR>/<PILLAR>_overview.md    pillar -> modules, with each module's L2 areas in its own section

Every box that has detail opens it: an application page opens the pillar pages and the module overviews, a pillar
page opens the module overview and each area section of the module review page (<PILLAR>/<MODULE>/<PILLAR>_<MODULE>_review.md,
written by rexflow --formats mermaid). A box is only made clickable when the page it opens exists, so run rexflow
for the modules first; modules without a review page are listed in the output.

    python hierarchy_overview.py [--out ../../dist/web/output] [--application OFC]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import yaml

import rexflow
import layout as ws_layout


def _mid(s) -> str:
    return rexflow._mid(s)


def _lab(s) -> str:
    return rexflow._mlabel(s)


def _grid(lines, prefix, nodes, per_row, indent="    "):
    """Lay `nodes` (already declared elsewhere by id) out in rows of per_row using invisible links; returns nothing.
    Rows are chained top to bottom through their first node."""
    first = None
    for r in range(0, len(nodes), per_row):
        row = nodes[r:r + per_row]
        for a, b in zip(row, row[1:]):
            lines.append(f"{indent}{a} ~~~ {b}")
        if first is not None:
            lines.append(f"{indent}{first} ~~~ {row[0]}")
        first = row[0]


def module_facts(catalog: Path, roles: Path):
    cat = rexflow.load(catalog, roles)
    n3 = sum(len(a["processes"]) for a in cat["areas"])
    flows = sum(1 for _, p in rexflow.iter_processes(cat) if rexflow.is_process_flow(p))
    return cat, {"areas": len(cat["areas"]), "l3": n3, "flows": flows}


def review_path(mid: str, out: Path) -> Path:
    return ws_layout.module_dir(mid, out) / ws_layout.module_filename(mid, "review.md")


def build(out: Path, pillars: Path, catalog_dir: Path, roles: Path, only_app: str | None = None,
          only_modules: set | None = None):
    doc = yaml.safe_load(pillars.read_text(encoding="utf-8")) or {}
    written, missing_pages, unreadable = [], [], []
    for app in doc.get("applications") or []:
        if only_app and app["id"] != only_app:
            continue
        mods = {}
        for pil in app.get("pillars") or []:
            for mid in pil.get("modules") or []:
                if only_modules and mid not in only_modules:
                    continue
                cp = catalog_dir / f"{mid.lower()}.yaml"
                if not cp.exists():
                    continue
                try:
                    mods[mid] = module_facts(cp, roles)
                except Exception as e:  # a catalog that does not validate is reported, not hidden
                    unreadable.append(f"{mid}: {str(e).splitlines()[0][:120]}")
        if not mods:
            continue
        app_dir = out / "by_application" / app["id"]
        app_dir.mkdir(parents=True, exist_ok=True)

        def link(mid, frag="", base=app_dir):
            """Link, relative to the page in `base`, to a module review page; None when it has not been generated."""
            f = review_path(mid, out)
            if not f.exists():
                if mid not in missing_pages:
                    missing_pages.append(mid)
                return None
            return f"{os.path.relpath(f, base).replace(os.sep, '/')}{frag}"

        # ---- application page
        lines = ["flowchart TB", f'  APP["{_lab(app["name"])}"]']
        clicks, first_nodes = [], []
        for pil in app["pillars"]:
            have = [m for m in pil.get("modules") or [] if m in mods]
            if not have:
                continue
            ps = _mid("pil_" + pil["id"])
            lines += [f'  subgraph {ps}[" "]', "    direction TB",
                      f'    P_{_mid(pil["id"])}["{_lab(pil["name"])}<br/>{len(have)} modules"]']
            clicks.append(f'  click P_{_mid(pil["id"])} href "{pil["id"]}/{pil["id"]}_overview.md" "Open the pillar overview"')
            nodes = []
            for mid in have:
                f = mods[mid][1]
                lines.append(f'    M_{_mid(mid)}["{_lab(mid + " " + mods[mid][0]["guide"]["name"])}<br/>'
                             f'{f["areas"]} areas · {f["l3"]} L3 · {f["flows"]} flows"]')
                nodes.append(f"M_{_mid(mid)}")
                href = link(mid, "#module-overview")
                if href:
                    clicks.append(f'  click M_{_mid(mid)} href "{href}" "Open the module overview"')
            lines.append(f'    P_{_mid(pil["id"])} ~~~ {nodes[0]}')
            _grid(lines, "m", nodes, 3)
            lines.append("  end")
            first_nodes.append(f"P_{_mid(pil['id'])}")
        for n in first_nodes:
            lines.append(f"  APP ~~~ {n}")
        lines += clicks
        md = [f"# {app['name']} — application overview", "",
              "Click a pillar to open its overview, or a module to open its review page. "
              "The lists below do the same in any viewer.", "", "```mermaid", "\n".join(lines), "```", ""]
        for pil in app["pillars"]:
            have = [m for m in pil.get("modules") or [] if m in mods]
            if not have:
                continue
            md += [f"## [{pil['name']}]({pil['id']}/{pil['id']}_overview.md)", ""]
            for mid in have:
                f = mods[mid][1]
                href = link(mid, "#module-overview")
                name = f"{mid} {mods[mid][0]['guide']['name']}"
                md.append(f"- {'[' + name + '](' + href + ')' if href else name}: {f['areas']} areas, {f['l3']} L3, {f['flows']} L4 flows")
            md.append("")
        p = app_dir / f"{app['id']}_overview.md"
        p.write_text("\n".join(md), encoding="utf-8")
        written.append(p)

        # ---- pillar pages
        for pil in app["pillars"]:
            have = [m for m in pil.get("modules") or [] if m in mods]
            if not have:
                continue
            top = ["flowchart TB", f'  PIL["{_lab(pil["name"])}"]']
            tclicks, nodes = [], []
            for mid in have:
                f = mods[mid][1]
                top.append(f'  M_{_mid(mid)}["{_lab(mid + " " + mods[mid][0]["guide"]["name"])}<br/>{f["areas"]} areas · {f["flows"]} flows"]')
                nodes.append(f"M_{_mid(mid)}")
                tclicks.append(f'  click M_{_mid(mid)} href "#{rexflow.anchor("module", mid)}" "Open the module section"')
            top.append(f"  PIL ~~~ {nodes[0]}")
            _grid(top, "m", nodes, 4, indent="  ")
            md = ['<a id="pillar-top"></a>', f"# {pil['name']} — pillar overview ({app['name']})", "",
                  f"[↑ Application overview](../{app['id']}_overview.md)", "",
                  "Click a module to jump to its section; in a section, click an area to open it in the module review page.", "",
                  "```mermaid", "\n".join(top + tclicks), "```", ""]
            pil_dir = ws_layout.pillar_dir(app["id"], pil["id"], out)
            for mid in have:
                cat, f = mods[mid]
                href = link(mid, "#module-overview", pil_dir)
                head = f"{mid} {cat['guide']['name']}"
                md += [f'<a id="{rexflow.anchor("module", mid)}"></a>',
                       f"## {head}", "",
                       ("[Open the module overview](" + href + ")" if href else "Module review page not generated yet.")
                       + f" · {f['areas']} areas, {f['l3']} L3, {f['flows']} L4 flows · [↑ Pillar overview](#pillar-top)", ""]
                sec = ["flowchart TB", f'  MOD["{_lab(head)}"]']
                aclicks, an = [], []
                for a in cat["areas"]:
                    n_proc = sum(1 for p in a["processes"] if p["node_type"] == "process")
                    nid = f"A_{_mid(a['id'])}"
                    sec.append(f'  {nid}["{_lab(a["id"] + " " + a["name"])}<br/>{n_proc} processes"]')
                    an.append(nid)
                    ah = link(mid, "#" + rexflow.anchor("area", a["id"]), pil_dir)
                    if ah:
                        aclicks.append(f'  click {nid} href "{ah}" "Open the area"')
                sec.append(f"  MOD ~~~ {an[0]}")
                _grid(sec, "a", an, 4, indent="  ")
                if href:
                    aclicks.append(f'  click MOD href "{href}" "Open the module overview"')
                md += ["```mermaid", "\n".join(sec + aclicks), "```", ""]
            pil_dir.mkdir(parents=True, exist_ok=True)
            p = pil_dir / f"{pil['id']}_overview.md"
            p.write_text("\n".join(md), encoding="utf-8")
            written.append(p)
    return written, missing_pages, unreadable


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ws_layout.OUTPUT)
    ap.add_argument("--application")
    ap.add_argument("--modules", help="comma-separated module IDs; default all")
    ap.add_argument("--pillars", type=Path, default=ws_layout.APPLICATIONS)
    ap.add_argument("--catalogs", type=Path, default=ws_layout.COLLECTED / "catalog")
    ap.add_argument("--roles", type=Path, default=ws_layout.COLLECTED / "roles" / "oracle_roles.yaml")
    a = ap.parse_args(argv)
    written, missing, unreadable = build(a.out, a.pillars, a.catalogs, a.roles, a.application,
                                          set(a.modules.upper().split(",")) if a.modules else None)
    for p in written:
        print("wrote", p)
    if missing:
        print(f"{len(missing)} module(s) have no review page yet, so their boxes are not clickable: {', '.join(missing)}")
    for u in unreadable:
        print("catalog not readable:", u)
    return 0


if __name__ == "__main__":
    sys.exit(main())
