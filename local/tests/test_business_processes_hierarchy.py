"""The Business Processes page (processes.html, app.js) draws the /api/tree payload as application, pillar, module,
processes. This pins that payload to data/collected/applications.yaml, the same source the Home catalogue uses. The
Hub's list and tile views are checked in test_business_processes_hierarchy_hub.py (REX / BPH split)."""
import tempfile
import unittest
from pathlib import Path

import yaml

from viewer_import import load_viewer_server

SERVER = load_viewer_server()


_CACHE = []


def real_tree():
    if not _CACHE:
        SERVER.INDEX.reload()
        _CACHE.append(SERVER.INDEX.public_tree(True)["applications"])
    return _CACHE[0]


class BusinessProcessesHierarchyTests(unittest.TestCase):
    def test_pillar_order_follows_pillars_yaml(self):
        # Applications follow the Map tiers (server.tier_order, 2026-11-12, tested in test_attestations_and_tree_order);
        # each application's pillars keep their applications.yaml order.
        apps = {a["id"]: a for a in real_tree()}
        listed = SERVER.pillars_doc()["applications"]
        for entry in listed:
            if entry["id"] not in apps:
                continue
            pillars = [p["id"] for p in apps[entry["id"]]["pillars"]]
            self.assertEqual(pillars, [p["id"] for p in entry["pillars"] if p["id"] in pillars])

    def test_fabric_and_xap_nesting(self):
        apps = {a["id"]: a for a in real_tree()}
        ana = next(p for p in apps["FABRIC"]["pillars"] if p["id"] == "ANA")
        self.assertEqual([m["id"] for m in ana["modules"]], ["FAB-ANA"])
        rpt = next(p for p in apps["XAP"]["pillars"] if p["id"] == "RPT")
        self.assertEqual([m["id"] for m in rpt["modules"]], ["XAP-RPT"])
        ids = [a["id"] for a in real_tree()]
        self.assertLess(ids.index("FABRIC"), ids.index("XAP"))

    def test_every_module_holds_areas_with_processes(self):
        for app in real_tree():
            for pillar in app["pillars"]:
                for module in pillar["modules"]:
                    self.assertIn("areas", module)

    def test_catalog_missing_from_pillars_yaml_is_unassigned(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            index = SERVER.CatalogIndex(Path(temp_dir))
            index.errors = []
            index.extra_module = None
            out = index._tree([], {"NEW": {"id": "NEW", "name": "New", "areas": []}})["applications"]
        self.assertEqual(out[-1]["name"], "Unassigned")
        self.assertEqual([m["id"] for m in out[-1]["pillars"][0]["modules"]], ["NEW"])

    def test_planned_application_without_catalogs_is_a_placeholder(self):
        # Existing, documented behaviour (applications.yaml header, Home, app.js "Planned"): a planned application with
        # no catalog stays as a labelled placeholder with no pillars; an active one with none is dropped.
        with tempfile.TemporaryDirectory() as temp_dir:
            index = SERVER.CatalogIndex(Path(temp_dir))
            index.errors = []
            index.extra_module = None
            out = index._tree([
                {"id": "PLAN", "name": "Plan", "status": "planned", "pillars": []},
                {"id": "GONE", "name": "Gone", "pillars": [{"id": "P", "name": "P", "modules": ["MISSING"]}]},
            ], {})["applications"]
        self.assertEqual([(a["id"], a["pillars"]) for a in out], [("PLAN", [])])
        self.assertEqual(out[0]["status"], "planned")


if __name__ == "__main__":
    unittest.main()
