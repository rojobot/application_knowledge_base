"""The application overview graphic: app_connections.yaml is the data, app_overview.py draws it as inline SVG. The Hub's
pages and export are checked in test_app_overview_hub.py (REX / BPH split)."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

import app_overview  # noqa: E402
from visibility import Visibility  # noqa: E402
from posse_hidden import posse_hidden_lite  # noqa: E402
from viewer_import import load_viewer_server  # noqa: E402

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
REPO = Path(__file__).resolve().parents[2]
SVG_NS = "{http://www.w3.org/2000/svg}"

CONFIG = yaml.safe_load((VIEWER / "app_connections.yaml").read_text(encoding="utf-8"))
APPS = yaml.safe_load((REPO / "data" / "collected" / "applications.yaml").read_text(encoding="utf-8"))["applications"]
APP_IDS = {a["id"] for a in APPS}
DRAWN = APP_IDS - {"REX", "XAP", "ENTRA"}   # XAP is drawn as the lines and ENTRA as the identity band; neither is a box


def titles(svg: str) -> list:
    return [t.text or "" for t in ET.fromstring(svg).iter(SVG_NS + "title")]


class DataTests(unittest.TestCase):
    def test_every_end_is_an_application_or_allowed_id(self):
        allowed = APP_IDS | {"ALL", "AIS", "PURVIEW"}
        for conn in CONFIG["connections"]:
            self.assertIn(conn["from"], allowed, conn)
            self.assertIn(conn["to"], allowed, conn)
            self.assertNotEqual(conn["from"], "REX")
            self.assertNotEqual(conn["to"], "REX")

    def test_every_via_is_a_hub_or_direct(self):
        hubs = {h["id"] for h in CONFIG["hubs"]}
        self.assertEqual(hubs, {"OIC", "AIS"})
        for conn in CONFIG["connections"]:
            self.assertIn(conn["via"], {"OIC", "AIS", "direct"}, conn)

    def test_integration_rule(self):
        # Oracle at one end: OIC. Other Microsoft connections: AIS. Direct for Dataverse and Purview to Fabric, and (owner
        # 2026-11-10: the direct connection when one is available) for the ArcGIS links.
        for conn in CONFIG["connections"]:
            ends = {conn["from"], conn["to"]}
            if "OFC" in ends:
                self.assertEqual(conn["via"], "OIC", conn)
            elif conn["via"] == "direct":
                # Legacy (2026-11-11): a link between two legacy applications is today's vendor connector, not a hub.
                self.assertTrue(ends in ({"D365", "FABRIC"}, {"PURVIEW", "FABRIC"}) or "ARCGIS" in ends
                                or ends <= {"NETSUITE", "BASWARE", "PSFIN", "PEOPLESOFT"}, conn)
            else:
                self.assertEqual(conn["via"], "AIS", conn)

    def test_every_catalog_is_registered_in_discovery(self):
        discovery = yaml.safe_load((REPO / "data" / "collected" / "discovery.yaml").read_text(encoding="utf-8"))
        registered = {Path(e["catalog"]).stem.upper() for e in discovery["catalogs"]}
        for conn in CONFIG["connections"]:
            self.assertIn(conn["catalog"], registered, conn)

    def test_projects_flows_connect_oracle_ppm_and_azure_devops(self):
        # Projects spec (2026-11-08): PPM, Azure DevOps and ITSM form the Change and delivery tier; the flows are XAP-PPM.
        delivery = next(t for t in CONFIG["tiers"] if t["id"] == "delivery")
        self.assertEqual(delivery, {"id": "delivery", "name": "Change and delivery", "apps": ["PPM", "ADO", "ITSM"]})
        self.assertEqual([t["id"] for t in CONFIG["tiers"]], ["front", "online", "middle", "back", "reporting", "delivery", "legacy"])
        self.assertNotIn("ITSM", next(t for t in CONFIG["tiers"] if t["id"] == "back")["apps"])
        mine = [(c["from"], c["to"], c["via"], c["what"]) for c in CONFIG["connections"] if c["catalog"] == "XAP-PPM"]
        self.assertEqual(mine, [
            ("OFC", "PPM", "OIC", "Project created in Oracle Project Management"),
            ("PPM", "ADO", "AIS", "Business process scope published as Azure Boards work items"),
            ("ADO", "PPM", "AIS", "Work item status and progress"),
            ("PPM", "OFC", "OIC", "Percent complete and milestone status for the Oracle project")])
        self.assertEqual((CONFIG["nodes"]["PPM"], CONFIG["nodes"]["ADO"]), ({"label": "PPM"}, {"label": "Azure DevOps"}))


class DrawingTests(unittest.TestCase):
    def setUp(self):
        self.payload = app_overview.app_overview_payload(APPS)
        self.root = ET.fromstring(self.payload["svg"])

    def test_one_node_per_application_plus_hubs_and_purview(self):
        nodes = [g.get("data-node") for g in self.root.iter(SVG_NS + "g") if g.get("data-node")]
        self.assertEqual(sorted(nodes), sorted(DRAWN | {"OIC", "AIS", "PURVIEW"}))
        self.assertNotIn("REX", nodes)

    def test_each_connection_carries_its_text_as_a_title(self):
        shown = titles(self.payload["svg"])
        for conn in CONFIG["connections"]:
            self.assertTrue(any(conn["what"] in t for t in shown), conn["what"])
        links = [a for a in self.root.iter(SVG_NS + "a") if a.get("data-module")]   # the lines; boxes carry data-app
        self.assertEqual(len(links), len(CONFIG["connections"]))
        self.assertEqual(len(self.payload["connections"]), len(CONFIG["connections"]))

    def test_connections_name_their_module_and_hub(self):
        for a in self.root.iter(SVG_NS + "a"):
            if a.get("data-app"):
                continue                                   # an application box, not a line
            # Every line is an XAP module, except the ITSM line (ITSM-SVM, ITIL-18) and the direct ArcGIS links, which are
            # modelled in the GIS areas of the Octave EAM and POSSE catalogs.
            self.assertTrue(a.get("data-module", "").startswith("XAP-") or a.get("data-module") in ("ITSM-SVM", "ATN-EAM", "POS-PLS", "NS-PRO"))
            self.assertIn(a.get("data-via"), {"OIC", "AIS", "direct"})

    def test_fits_a_phone(self):
        head = re.match(r"<svg[^>]*>", self.payload["svg"]).group(0)
        self.assertRegex(head, r'viewBox="0 0 \d+ \d+"')
        self.assertNotRegex(head, r'\swidth="')
        self.assertIn(".ao-svg{width:100%", self.payload["svg"])

    def test_each_application_box_links_to_its_application(self):
        tree = [{"id": "OFC", "pillars": []},
                {"id": "FABRIC", "pillars": [{"id": "GOV", "modules": [{"id": "PUR-GOV", "areas": []}]}]}]
        payload = app_overview.app_overview_payload(APPS, tree)
        boxes = re.findall(r'<a class="ao-app" data-app="([^"]+)"', payload["svg"])
        self.assertIn("OFC", boxes)
        self.assertIn("PURVIEW", boxes)
        self.assertEqual(payload["app_links"]["OFC"], {"path": "OFC"})
        self.assertEqual(payload["app_links"]["PURVIEW"], {"path": "FABRIC/GOV/PUR-GOV"})
        self.assertNotIn("UKG", payload["app_links"])          # not in the tree: no link
        self.assertEqual(len(re.findall(r'<a class="ao-conn ao-(?:oic|ais|direct)', payload["svg"])),
                         len(payload["connections"]))           # the lines are unchanged

    def test_front_office_back_office_reporting_over_the_integration_bars(self):
        svg = self.payload["svg"]
        tiers = re.findall(r'class="ao-tiername"[^>]*>([^<]+)<', svg)
        self.assertEqual(tiers, ["Front office", "Online services", "Middle office", "Back office", "Reporting and analytics",
                                 "Change and delivery", "Legacy (being replaced)", "Integration"])
        self.assertIn('data-node="ARCGIS"', svg)                 # owner 2026-11-10: ArcGIS in the middle office
        self.assertEqual(next(t for t in CONFIG["tiers"] if t["id"] == "middle")["apps"], ["ARCGIS"])
        x = {n: float(re.search(rf'data-node="{n}"><rect class="ao-box" x="([\d.]+)"', svg).group(1))
             for n in ("D365", "OFC", "FABRIC")}
        self.assertLess(x["D365"], x["OFC"])
        self.assertLess(x["OFC"], x["FABRIC"])
        y = {n: float(re.search(rf'data-node="{n}"><rect class="ao-box" x="[\d.]+" y="([\d.]+)"', svg).group(1))
             for n in ("OFC", "OIC", "AIS")}
        self.assertLess(y["OFC"], y["OIC"])          # the integration bars lie below the tiers
        self.assertLess(y["OIC"], y["AIS"])

    def test_colours_come_from_site_tokens(self):
        self.assertIn("var(--ink", self.payload["svg"])
        self.assertIn("var(--card", self.payload["svg"])


class IdentityBandTests(unittest.TestCase):
    """ISC-01 (Entra identity spec, 2026-11-08): sign-in is one band across the top of the drawing, not a line per application."""

    def setUp(self):
        self.payload = app_overview.app_overview_payload(APPS)
        self.svg = self.payload["svg"]

    def test_the_register_names_every_drawn_application(self):
        self.assertEqual({e["app"] for e in CONFIG["identity"]}, DRAWN | {"PURVIEW"})
        self.assertEqual([r["app"] for r in self.payload["identity"]], [e["app"] for e in CONFIG["identity"]])
        oracle = next(r for r in self.payload["identity"] if r["app"] == "OFC")
        self.assertEqual((oracle["name"], oracle["sign_in"], oracle["provisioning"]), ("Oracle Fusion Cloud", "SAML", "SCIM"))

    def test_one_band_above_the_tiers_with_each_application_in_its_title(self):
        band = re.search(r'<g class="ao-identity" data-identity="ENTRA"><rect class="ao-idband" x="[\d.]+" y="(\d+)"', self.svg)
        self.assertIsNotNone(band)
        tier_y = [float(y) for y in re.findall(r'<rect class="ao-band" x="[\d.]+" y="([\d.]+)"', self.svg)]
        self.assertTrue(tier_y and all(float(band.group(1)) < y for y in tier_y))
        self.assertIn(">Identity and sign-in: Microsoft Entra ID</text>", self.svg)
        tip = next(t for t in titles(self.svg) if t.startswith("Identity and sign-in: Microsoft Entra ID."))
        self.assertIn("Oracle Fusion Cloud: SAML sign-in, SCIM provisioning", tip)
        self.assertIn("Microsoft Fabric: native sign-in, native provisioning", tip)
        self.assertNotIn('data-node="ENTRA"', self.svg)                                        # not a box
        self.assertFalse(any("ENTRA" in (c["from"], c["to"]) for c in self.payload["connections"]))   # and no lines

    def test_no_register_no_band(self):
        config = {k: v for k, v in CONFIG.items() if k != "identity"}
        payload = app_overview.app_overview_payload(APPS, config=config)
        self.assertEqual(payload["identity"], [])
        self.assertNotIn("ao-identity", payload["svg"])
        self.assertIn('<rect class="ao-band" x="14.0" y="14"', payload["svg"])                   # the tiers keep their place

    def test_lite_leaves_the_hidden_application_out_of_the_band(self):
        vis = posse_hidden_lite()
        payload = app_overview.app_overview_payload(APPS, visibility=vis)
        self.assertNotIn("POSSE", [r["app"] for r in payload["identity"]])
        self.assertEqual(vis.find_terms(json.dumps(payload)), [])


# appoverview.js under node with a small stand-in for the page: the lists under the drawing.
AO_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
class El {
  constructor(tag) { this.tagName = tag; this.children = []; this.className = ""; this._text = ""; this.style = {}; this.hidden = false;
    this.attrs = {}; this.dataset = {}; this._html = ""; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  set innerHTML(v) { this._html = String(v); }
  get innerHTML() { return this._html; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = []; this._text = ""; this.append(...nodes); }
  querySelectorAll() { return []; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  walk() { return [this, ...this.children.flatMap((c) => c.walk())]; }
}
const ctx = { console, document: { createElement: (t) => new El(t) } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.rexAppOverview = rexAppOverview;", ctx);
const payload = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
(async () => {
  const target = new El("div");
  await ctx.rexAppOverview.mount(target, { load: async () => payload, href: () => "" });
  const all = target.walk();
  const id = all.find((n) => n.className === "ao-list ao-identity-list");
  console.log(JSON.stringify({
    summaries: all.filter((n) => n.tagName === "summary").map((n) => n.textContent),
    identity: id ? id.walk().filter((n) => n.tagName === "tr").slice(1).map((tr) => tr.children.map((td) => td.textContent)) : null,
  }));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class IdentityListScriptTests(unittest.TestCase):
    def mount(self, payload: dict) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            harness, data = Path(tmp) / "harness.js", Path(tmp) / "payload.json"
            harness.write_text(AO_HARNESS, encoding="utf-8")
            data.write_text(json.dumps(payload), encoding="utf-8")
            run = subprocess.run(["node", str(harness), str(VIEWER / "static" / "appoverview.js"), str(data)],
                                 capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        return json.loads(run.stdout)

    def test_the_list_view_gives_each_application_its_sign_in_and_provisioning(self):
        payload = app_overview.app_overview_payload(APPS)
        out = self.mount(payload)
        self.assertEqual(out["summaries"], [f"Connections as a list ({len(payload['connections'])})",
                                            f"Sign-in as a list ({len(payload['identity'])})"])
        self.assertIn(["Oracle Fusion Cloud", "SAML", "SCIM",
                       "Oracle Fusion single sign-on federated with Entra ID; users provisioned from Entra ID. Owner 2026-11-10: Oracle roles stay in the Oracle Security Console and are shared so other applications can link functionality and reporting to them."],
                      out["identity"])
        self.assertEqual(len(out["identity"]), len(payload["identity"]))

    def test_an_older_payload_has_no_sign_in_list(self):
        payload = {k: v for k, v in app_overview.app_overview_payload(APPS).items() if k != "identity"}
        out = self.mount(payload)
        self.assertEqual(len(out["summaries"]), 1)
        self.assertIsNone(out["identity"])


class EscapingTests(unittest.TestCase):
    def test_quotes_and_angle_brackets_keep_the_svg_well_formed(self):
        config = {"nodes": CONFIG["nodes"], "hubs": CONFIG["hubs"], "connections": [
            {"from": "EAM", "to": "OFC", "via": "OIC", "what": 'Bad "what" <b> & more', 'catalog': 'XAP-"X"<1>'}]}
        payload = app_overview.app_overview_payload(APPS, config=config)
        root = ET.fromstring(payload["svg"])
        anchor = next(root.iter(SVG_NS + "a"))
        self.assertEqual(anchor.get("data-module"), 'XAP-"X"<1>')
        self.assertIn('Bad "what" <b> & more', "".join(titles(payload["svg"])))
        data = app_overview.overview_data(APPS, config={**config, "nodes": {**CONFIG["nodes"], "OIC": {"x": 1, "y": 1}}})
        data["nodes"]['E"V<L'] = {**data["nodes"]["OIC"], "id": 'E"V<L', "kind": "hub"}
        ET.fromstring(app_overview.render_svg(data))

    def test_xap_is_not_a_box_and_the_legend_explains_the_lines(self):
        svg = app_overview.app_overview_payload(APPS)["svg"]
        self.assertNotIn('data-node="XAP"', svg)
        self.assertIn("Each line is a cross-application process (XAP); click it to open the process.", svg)


class HidingTests(unittest.TestCase):
    def test_hidden_application_and_its_connections_go(self):
        data = app_overview.overview_data(APPS, hidden=frozenset({"FABRIC"}))
        self.assertNotIn("FABRIC", data["nodes"])
        self.assertNotIn("PURVIEW", data["nodes"])
        for conn in data["connections"]:
            self.assertNotIn("FABRIC", (conn["from"], conn["to"]))
            self.assertNotIn("PURVIEW", (conn["from"], conn["to"]))
        self.assertIn("OIC", data["nodes"])

    def test_visible_apps_never_returns_rex(self):
        self.assertNotIn("REX", [a["id"] for a in app_overview.visible_apps(APPS)])


class WiringTests(unittest.TestCase):
    def test_server_payload_and_module_links(self):
        server = load_viewer_server()
        server.INDEX.reload()
        payload = app_overview.app_overview_payload(server.INDEX.pillar_apps, server.INDEX.public_tree(False)["applications"])
        link = payload["links"]["XAP-FIN"]
        self.assertEqual(link["path"], "XAP/FCL/XAP-FIN")
        self.assertTrue(link["process"].startswith("XAP-FIN"))

    def test_pages_load_the_script(self):
        self.assertIn("/api/app-overview", (VIEWER / "static" / "applications.html").read_text(encoding="utf-8"))
        self.assertTrue((VIEWER / "static" / "appoverview.js").is_file())
