"""The application overview graphic: every application, the two integration hubs (OIC and AIS) and the connections between
them, drawn as one inline SVG from app_connections.yaml and the applications in applications.yaml. Nothing here needs a browser
or an outside library. The local viewer serves the result at /api/app-overview and the static export writes it to
data/app_overview.json; appoverview.js puts it on the page.

Which applications are drawn is decided in one place, visible_apps(), from the `hidden` IDs and the site's Visibility
(visibility.py, site_visibility.yaml `hidden_in`). A hidden application is left out with every connection to or from it, and
every remaining text is redacted.

Sign-in is not a line per application: the identity register (app_connections.yaml identity, ISC-01) is drawn as one band
across the top, "Identity and sign-in: Microsoft Entra ID", whose title lists each drawn application's sign-in and
provisioning, and the payload carries the same rows for the list under the drawing."""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

import yaml

import identity

HERE = Path(__file__).resolve().parent
CONNECTIONS = HERE / "app_connections.yaml"

NOT_DRAWN = frozenset({"REX", "XAP", identity.PROVIDER})   # REX is the product itself; XAP holds the cross-application processes,
# each drawn as a line; ENTRA, the identity provider, is the band across the top (ISC-01), not a box
HUB_IDS = ("OIC", "AIS")
VIAS = frozenset({"OIC", "AIS", "direct"})
PURVIEW = "PURVIEW"                     # the PUR-GOV module inside FABRIC, drawn as a node attached to Fabric
BOX_W, BOX_H = 170, 44         # an application box; it grows taller when many lines meet it
SLOT, LANE = 7, 5               # spacing of the lines along a box side, and of the parallel lines in a gutter or on a bar
TOP, GAP_Y, MARGIN = 70, 18, 14
ID_BAND_H, ID_BAND_GAP = 28, 10   # the identity band across the top of the drawing, and the space under it
DEFAULT_TIER = "back"           # an application no tier lists is drawn in the back office
LEGEND_NOTE = "Each line is a cross-application process (XAP); click it to open the process."


def attr(value) -> str:
    """An attribute value for the SVG: markup characters and double quotes escaped."""
    return escape(str(value), {'"': "&quot;"})


def token(value) -> str:
    """A value used inside a class name or an id: letters, digits, underscore and hyphen only."""
    return re.sub(r"[^A-Za-z0-9_-]", "", str(value))


def load_config(path: Path = CONNECTIONS) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def visible_apps(apps: list, hidden=frozenset(), visibility=None) -> list:
    """The applications.yaml applications that appear in the graphic. This is the one place that decides it: REX is never drawn,
    `hidden` lists application IDs a site leaves out (export_static HIDDEN_APPS), and so does the site's Visibility."""
    hidden = set(hidden) | (visibility.hidden_apps if visibility else set())
    return [app for app in apps if app["id"] not in NOT_DRAWN and app["id"] not in hidden]


def _nodes(config: dict, apps: list) -> dict:
    """{id: {id, kind, label, title}} for the applications, Purview and the hubs. Where they sit is worked out when drawing."""
    placed = dict(config.get("nodes") or {})
    hubs = {hub["id"]: hub for hub in config.get("hubs") or []}
    out = {}
    ids = [(app["id"], app["name"]) for app in apps]
    if any(app["id"] == "FABRIC" for app in apps):
        ids.append((PURVIEW, "Microsoft Purview (governance and control of Fabric)"))
    for node_id, name in ids:
        out[node_id] = {"id": node_id, "kind": "app", "label": (placed.get(node_id) or {}).get("label") or name, "title": name}
    for hub_id in HUB_IDS:
        hub = hubs.get(hub_id, {"id": hub_id, "name": hub_id, "services": []})
        out[hub_id] = {"id": hub_id, "kind": "hub", "label": hub["name"],
                       "title": f"{hub['name']} ({hub_id}): " + ", ".join(hub.get("services") or [])}
    return out


def _tiers(config: dict, nodes: dict) -> list:
    """[{id, name, apps}] left to right: front office, back office, reporting. Only drawn applications are listed, an
    application no tier names joins the back office, and an empty tier is left out."""
    tiers = [{"id": tier["id"], "name": tier["name"], "apps": [a for a in tier.get("apps") or [] if a in nodes]}
             for tier in config.get("tiers") or [{"id": DEFAULT_TIER, "name": "Applications"}]]
    listed = {a for tier in tiers for a in tier["apps"]}
    spare = [n for n, node in nodes.items() if node["kind"] == "app" and n not in listed]
    home = next((tier for tier in tiers if tier["id"] == DEFAULT_TIER), tiers[-1])
    home["apps"] += spare
    return [tier for tier in tiers if tier["apps"]]


def overview_data(apps: list, hidden=frozenset(), config: dict | None = None, visibility=None) -> dict:
    """The graphic's data: nodes and the connections whose ends are both drawn. apps is the applications.yaml application list.
    A connection to or from a hidden application, or modelled in a hidden module, is dropped."""
    config = config if config is not None else load_config()
    shown = visible_apps(apps, hidden, visibility)
    nodes = _nodes(config, shown)
    hidden_modules = visibility.hidden_modules if visibility else set()
    conns = []
    for conn in config.get("connections") or []:
        if conn.get("catalog") in hidden_modules:
            continue
        ends = [conn["from"]] + ([conn["to"]] if conn["to"] != "ALL" else [])
        if all(end in nodes for end in ends):
            conns.append(conn)
    data = {"nodes": nodes, "connections": conns, "hubs": config.get("hubs") or [], "tiers": _tiers(config, nodes),
            "identity": _identity_rows(config, nodes)}
    return visibility.redact_value(data) if visibility else data


def _identity_rows(config: dict, nodes: dict) -> list:
    """[{app, name, sign_in, provisioning, note}] for the band: the identity entries (app_connections.yaml identity, ISC-01)
    of the applications drawn, in file order. A hidden or absent application is not drawn, so it is left out."""
    rows = []
    for entry in config.get("identity") or []:
        node = nodes.get(entry.get("app"))
        if node and node["kind"] == "app":
            rows.append({"app": entry["app"], "name": node["title"], "sign_in": identity.protocol_label(entry.get("protocol")),
                         "provisioning": identity.provisioning_label(entry.get("provisioning")), "note": entry.get("note") or ""})
    return rows


def _offset(data: dict) -> int:
    """How far the tiers move down to make room for the identity band (0 without one)."""
    return ID_BAND_H + ID_BAND_GAP if data.get("identity") else 0


STYLE = """<style>
.ao-svg{width:100%;height:auto;display:block}
.ao-svg text{font-family:"Segoe UI",system-ui,sans-serif;fill:var(--ink,#1c2430)}
.ao-box{fill:var(--card,#fff);stroke:var(--line,#d5dbe3);stroke-width:1.5}
.ao-hub .ao-box{stroke-width:2.5}
.ao-hub-oic .ao-box{stroke:var(--amber,#7a3412);fill:var(--amber-bg,#f8efe6)}
.ao-hub-ais .ao-box{stroke:var(--navy,#0b3a5b);fill:var(--navy-soft,#e7eef5)}
.ao-name{font-size:14px;font-weight:600;text-anchor:middle}
.ao-hubname{font-size:13px;font-weight:700;text-anchor:end}
.ao-band{fill:var(--paper,#f4f6f8);stroke:var(--line,#d5dbe3);stroke-width:1}
.ao-tiername{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;fill:var(--muted,#5c6770)!important}
.ao-hub .ao-box{fill-opacity:.55}
.ao-idband{fill:var(--navy-soft,#e7eef5);stroke:var(--navy,#0b3a5b);stroke-width:1.5}
.ao-idname{font-size:13px;font-weight:700;text-anchor:middle}
.ao-app{cursor:pointer}
.ao-app:hover .ao-box,.ao-app:focus .ao-box{stroke:var(--accent,#1f5f8b);stroke-width:2.5}
.ao-sub{font-size:12px;fill:var(--muted,#5c6770)}
.ao-conn path{fill:none;stroke-width:2.2;stroke-linejoin:round}
.ao-conn:hover path,.ao-conn:focus path{stroke-width:4}
.ao-oic path{stroke:var(--amber,#7a3412)}
.ao-ais path{stroke:var(--navy,#0b3a5b)}
.ao-direct path{stroke:var(--green,#1f6b45);stroke-dasharray:6 4}
.ao-tbd path{stroke-dasharray:2 5}
.ao-conn path.ao-hit,.ao-conn:hover path.ao-hit{stroke:transparent!important;stroke-width:12px!important;stroke-dasharray:none!important}
.ao-m-oic{fill:var(--amber,#7a3412)}.ao-m-ais{fill:var(--navy,#0b3a5b)}.ao-m-direct{fill:var(--green,#1f6b45)}
html[data-theme="dark"] .ao-ais path{stroke:var(--accent,#9ec5e6)}
html[data-theme="dark"] .ao-m-ais{fill:var(--accent,#9ec5e6)}
html[data-theme="dark"] .ao-hub-ais .ao-box{stroke:var(--accent,#9ec5e6)}
html[data-theme="dark"] .ao-idband{stroke:var(--accent,#9ec5e6)}
</style>"""


def _marker(via: str) -> str:
    via = token(via)
    return (f'<marker id="ao-arrow-{via}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ao-m-{via}"/></marker>')


def _layout(data: dict) -> tuple:
    """Place the tiers, boxes and integration bars, and route every connection.

    The tiers are columns (front office, back office, reporting). Each column has a gutter on the left of its boxes; a line
    leaves the side of its box, runs down its own lane of the gutter to its integration bar (OIC or AIS) below the tiers,
    along the bar to the target's gutter, and up into the side of the target box. Higher boxes take the outer lanes, so no
    line crosses another inside a gutter. A direct link runs above the boxes, or straight down within one column."""
    nodes, conns = data["nodes"], data["connections"]
    geo = {}
    ends = {}                                           # node ID -> [(connection index, "from" | "to")]
    for i, conn in enumerate(conns):
        if conn["via"] not in HUB_IDS:
            continue
        ends.setdefault(conn["from"], []).append((i, "from"))
        if conn["to"] != "ALL":
            ends.setdefault(conn["to"], []).append((i, "to"))
    slot, lane_x = {}, {}                               # (connection index, end) -> y on the box side / x of its lane
    x = MARGIN
    tiers = []
    top = TOP + _offset(data)
    bottom = top
    for tier in data["tiers"]:
        order = [end for n in tier["apps"] for end in ends.get(n, [])]
        gutter = max(1, len(order)) * LANE + 8
        left = x + 10 + gutter + 12
        y = top
        for n in tier["apps"]:
            mine = ends.get(n, [])
            h = max(BOX_H, 12 + len(mine) * SLOT)
            geo[n] = {"x": left + BOX_W / 2, "y": y + h / 2, "w": BOX_W, "h": h, "left": left, "top": y}
            for k, end in enumerate(mine):
                slot[end] = y + (k + 1) * h / (len(mine) + 1)
            y += h + GAP_Y
        for j, end in enumerate(order):
            lane_x[end] = x + 14 + j * LANE
        width = 10 + gutter + 12 + BOX_W + 12
        tiers.append({"name": tier["name"], "x": x, "w": width})
        bottom = max(bottom, y - GAP_Y)
        x += width + MARGIN
    width = x
    band_bottom = bottom + 16
    bars, y = {}, band_bottom + 26
    for hub_id in HUB_IDS:
        mine = [i for i, c in enumerate(conns) if c["via"] == hub_id]
        h = 12 + max(1, len(mine)) * LANE
        bars[hub_id] = {"x": MARGIN, "y": y, "w": width - 2 * MARGIN, "h": h,
                        "lane": {i: y + 8 + k * LANE for k, i in enumerate(mine)}}
        y += h + 16
    height = y + 44
    paths = []
    over = 0
    for i, conn in enumerate(conns):
        a = geo[conn["from"]]
        if conn["via"] in HUB_IDS:
            by = bars[conn["via"]]["lane"][i]
            lx = lane_x[(i, "from")]
            pts = [(a["left"], slot[(i, "from")]), (lx, slot[(i, "from")]), (lx, by)]
            if conn["to"] == "ALL":
                pts.append((lx - 60, by))
            else:
                b = geo[conn["to"]]
                tx, ty = lane_x[(i, "to")], slot[(i, "to")]
                pts += [(tx, by), (tx, ty), (b["left"] - 1, ty)]
        else:
            b = geo[conn["to"]]
            if abs(a["x"] - b["x"]) < 1:                # the same column: straight down or up between the boxes
                if a["y"] < b["y"]:
                    pts = [(a["x"], a["top"] + a["h"]), (b["x"], b["top"] - 1)]
                else:
                    pts = [(a["x"], a["top"]), (b["x"], b["top"] + b["h"] + 1)]
            else:                                       # across columns: above the boxes
                line = top - 14 - over * LANE
                over += 1
                pts = [(a["x"], a["top"]), (a["x"], line), (b["x"], line), (b["x"], b["top"] - 1)]
        paths.append("M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts))
    return geo, tiers, band_bottom, bars, paths, width, height


def render_svg(data: dict) -> str:
    """The graphic as one inline SVG: front office, back office and reporting tiers side by side, and the integration bars
    (OIC, AIS) below them that move the data. Each connection is an <a> with its text in a <title> and a data-module the
    page turns into a link to the XAP module."""
    nodes, conns = data["nodes"], data["connections"]
    geo, tiers, band_bottom, bars, paths, width, height = _layout(data)
    out = [f'<svg class="ao-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" role="img" '
           f'aria-label="Application overview: front office, back office and reporting applications, with the data moved '
           f'between them by Oracle Integration Cloud and Azure Integration Services">',
           STYLE, "<defs>" + "".join(_marker(v) for v in ("oic", "ais", "direct")) + "</defs>"]
    off = _offset(data)
    if data.get("identity"):
        # Sign-in is one band across the top (ISC-01), not a line to every application; its title lists each application.
        tip = "; ".join(f"{r['name']}: {r['sign_in']} sign-in, {r['provisioning']} provisioning" for r in data["identity"])
        out.append(f'<g class="ao-identity" data-identity="{attr(identity.PROVIDER)}"><rect class="ao-idband" x="{MARGIN}" '
                   f'y="14" width="{width - 2 * MARGIN:.1f}" height="{ID_BAND_H}" rx="6"/><text class="ao-idname" '
                   f'x="{width / 2:.1f}" y="{14 + ID_BAND_H / 2 + 5:.1f}">{escape(identity.BAND_TEXT)}</text>'
                   f'<title>{escape(identity.BAND_TEXT + ". " + tip)}</title></g>')
    for tier in tiers:
        out.append(f'<g class="ao-tier"><rect class="ao-band" x="{tier["x"]:.1f}" y="{14 + off}" width="{tier["w"]:.1f}" '
                   f'height="{band_bottom - 14 - off:.1f}" rx="8"/><text class="ao-tiername" x="{tier["x"] + 12:.1f}" '
                   f'y="{36 + off}">{escape(tier["name"])}</text></g>')
    # The integration heading sits on the right, under the reporting boxes, where no line runs.
    out.append(f'<text class="ao-tiername" x="{width - MARGIN - 4:.1f}" y="{band_bottom + 18:.1f}" text-anchor="end">'
               f'Integration</text>')
    for hub_id, bar in bars.items():
        node = nodes[hub_id]
        out.append(f'<g class="ao-node ao-hub ao-hub-{token(hub_id).lower()}" data-node="{attr(hub_id)}"><rect class="ao-box" '
                   f'x="{bar["x"]:.1f}" y="{bar["y"]:.1f}" width="{bar["w"]:.1f}" height="{bar["h"]:.1f}" rx="6"/>'
                   f'<text class="ao-hubname" x="{bar["x"] + bar["w"] - 10:.1f}" y="{bar["y"] + bar["h"] / 2 + 5:.1f}">'
                   f'{escape(node["label"])}</text><title>{escape(node["title"])}</title></g>')
    lines = []
    for conn, d in zip(conns, paths):
        via = token(conn["via"]).lower()
        tbd = " ao-tbd" if "TBD" in conn["what"] else ""
        end = "all subscribers" if conn["to"] == "ALL" else nodes[conn["to"]]["title"]
        tip = f"{nodes[conn['from']]['title']} to {end} via {conn['via']}: {conn['what']} ({conn['catalog']})"
        lines.append(
            f'<a class="ao-conn ao-{via}{tbd}" data-module="{attr(conn["catalog"])}" data-via="{attr(conn["via"])}" '
            f'data-from="{attr(conn["from"])}" data-to="{attr(conn["to"])}" href="#">'
            f'<path d="{d}" marker-end="url(#ao-arrow-{via})"/><path class="ao-hit" d="{d}"/>'
            f'<title>{escape(tip)}</title></a>')
    out.append('<g class="ao-lines">' + "".join(lines) + "</g>")
    for node_id, node in nodes.items():
        if node["kind"] != "app":
            continue
        g = geo[node_id]
        # Each application box is a link (data-app); the page points it at that application in its catalogue.
        out.append(f'<a class="ao-app" data-app="{attr(node_id)}" href="#">'
                   f'<g class="ao-node" data-node="{attr(node_id)}"><rect class="ao-box" x="{g["left"]:.1f}" y="{g["top"]:.1f}" '
                   f'width="{g["w"]}" height="{g["h"]:.1f}" rx="6"/>'
                   f'<text class="ao-name" x="{g["x"]:.1f}" y="{g["y"] + 5:.1f}">{escape(node["label"])}</text>'
                   f'<title>{escape(node["title"])}</title></g></a>')
    ly = height - 30
    legend = [("oic", "Oracle Integration Cloud (OIC)", MARGIN + 6), ("ais", "Azure Integration Services (AIS)", MARGIN + 286),
              ("direct", "Direct link", MARGIN + 586)]
    for via, text, lx in legend:
        out.append(f'<g class="ao-conn ao-{via}"><path d="M{lx},{ly} L{lx + 36},{ly}"/></g>'
                   f'<text class="ao-sub" x="{lx + 44}" y="{ly + 4}">{escape(text)}</text>')
    out.append(f'<text class="ao-sub" x="{MARGIN + 6}" y="{ly + 22}">{escape(LEGEND_NOTE)}</text>')
    out.append("</svg>")
    return "".join(out)


def module_links(tree_apps: list | None) -> dict:
    """{module ID: {path, process}} from the viewer tree: the Home hash path of each module and its first process, so the page
    can link a connection to its XAP module whichever way the site opens a module."""
    links = {}
    for app in tree_apps or []:
        for pillar in app.get("pillars") or []:
            for module in pillar.get("modules") or []:
                procs = [p["id"] for p in module.get("overview") or []]
                procs += [p["id"] for area in module.get("areas") or [] for p in area.get("processes") or []]
                links[module["id"]] = {"path": f"{app['id']}/{pillar['id']}/{module['id']}", "process": procs[0] if procs else ""}
    return links


def app_links(nodes: dict, tree_apps: list | None) -> dict:
    """{node ID: {path}}: where each application box leads. An application opens its own view in the catalogue; Purview,
    drawn as its own box, opens its module (PUR-GOV). A node with nothing in the tree gets no link."""
    in_tree = {app["id"] for app in tree_apps or []}
    modules = module_links(tree_apps)
    links = {}
    for node_id, node in nodes.items():
        if node["kind"] != "app":
            continue
        if node_id == PURVIEW and "PUR-GOV" in modules:
            links[node_id] = {"path": modules["PUR-GOV"]["path"]}
        elif node_id in in_tree:
            links[node_id] = {"path": node_id}
    return links


def drawing_inputs(data: dict) -> dict:
    """What render_svg needs, as plain JSON: appoverview.js draws the same SVG from it when the page hides applications and the
    drawing has to be laid out again for the rest. It holds only what the SVG already shows (the data is redacted by now),
    and the constants of the layout, so the rules stay here. Nodes are a list to keep their order."""
    return {"nodes": [{k: n[k] for k in ("id", "kind", "label", "title")} for n in data["nodes"].values()],
            "connections": [{k: c[k] for k in ("from", "to", "via", "what", "catalog")} for c in data["connections"]],
            "tiers": [{"name": t["name"], "apps": list(t["apps"])} for t in data["tiers"]],
            "identity": [{k: r[k] for k in ("app", "name", "sign_in", "provisioning")} for r in data.get("identity") or []],
            "constants": {"BOX_W": BOX_W, "BOX_H": BOX_H, "SLOT": SLOT, "LANE": LANE, "TOP": TOP, "GAP_Y": GAP_Y, "MARGIN": MARGIN,
                          "ID_BAND_H": ID_BAND_H, "ID_BAND_GAP": ID_BAND_GAP, "HUB_IDS": list(HUB_IDS)},
            "band_text": identity.BAND_TEXT, "provider": identity.PROVIDER, "legend_note": LEGEND_NOTE}


def app_overview_payload(pillar_apps: list, tree_apps: list | None = None, hidden=frozenset(),
                         config: dict | None = None, visibility=None) -> dict:
    """What /api/app-overview and data/app_overview.json hold: the SVG, the connection list, module links (for the lines)
    and application links (for the boxes), and the drawing's inputs (drawing_inputs) for a redraw."""
    data = overview_data(pillar_apps, hidden, config, visibility)
    nodes = data["nodes"]
    rows = [{"from": c["from"], "to": c["to"], "via": c["via"], "what": c["what"], "catalog": c["catalog"],
             "from_name": nodes[c["from"]]["title"],
             "to_name": "Subscribing applications" if c["to"] == "ALL" else nodes[c["to"]]["title"],
             # The areas of the catalog the line is modelled in, when it names them (the Integrations page).
             **({"areas": list(c["areas"])} if c.get("areas") else {})}
            for c in data["connections"]]
    return {"svg": render_svg(data), "connections": rows, "links": module_links(tree_apps),
            "app_links": app_links(nodes, tree_apps),
            "applications": [n["id"] for n in nodes.values() if n["kind"] == "app"],
            "identity": data["identity"], "drawing": drawing_inputs(data)}
