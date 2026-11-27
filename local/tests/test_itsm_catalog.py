"""The ITSM application (ITIL-18, 2026-11-08): the ITSM-SVM catalog, its roles and lane pool, and its registration in
applications.yaml, discovery.yaml and app_connections.yaml. The Hub's capabilities-data.js is checked in
test_itsm_catalog_hub.py (REX / BPH split)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CAT = REPO / "data" / "collected" / "catalog" / "itsm-svm.yaml"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
POOLS = REPO / "data" / "collected" / "roles" / "lane_pools.yaml"
DISCOVERY = REPO / "data" / "collected" / "discovery.yaml"
PILLARS = REPO / "data" / "collected" / "applications.yaml"
CONNECTIONS = REPO / "local" / "viewer" / "app_connections.yaml"
NEW_ROLES = ["SERVICE_DESK", "SUPPORT_ANALYST", "PROBLEM_MGR", "CHANGE_MGR", "DEVOPS_ENG", "PROCESS_OWNER"]
# CHG-05 and CHG-06 added 2026-11-14 (owner): a configuration change from the Hub, and through the ITSM assistant.
AREAS = {"ITSM-SVM-INT": 3, "ITSM-SVM-INC": 2, "ITSM-SVM-CHG": 6, "ITSM-SVM-REQ": 4, "ITSM-SVM-CMDB": 3}


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load(CAT)
        cls.roles = load(ROLES)["roles"]
        cls.procs = [p for a in cls.cat["areas"] for p in a["processes"]]

    def test_rexflow_check_passes(self):
        run = subprocess.run([sys.executable, "rexflow.py", "--catalog", str(CAT), "--roles", str(ROLES), "--check"],
                             cwd=REPO / "local" / "generator", capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("catalog OK: ITSM-SVM", run.stdout)
        self.assertIn("5 areas, 18 L3 entries", run.stdout)

    def test_five_areas_in_order(self):
        self.assertEqual({a["id"]: len(a["processes"]) for a in self.cat["areas"]}, AREAS)
        self.assertEqual([a["id"] for a in self.cat["areas"]], list(AREAS))
        self.assertEqual(self.cat["guide"]["id"], "ITSM-SVM")

    def test_every_process_is_a_reviewable_l4_proposal(self):
        for p in self.procs:
            self.assertEqual((p["node_type"], p["status"], p["relevance"]), ("process", "l4-draft", "review"), p["id"])
            self.assertTrue(p["steps"], p["id"])
            self.assertIn(p["primary_role"], self.roles, p["id"])

    def test_new_roles_exist_and_are_lanes(self):
        lanes = {s["lane"] for p in self.procs for s in p["steps"]}
        for key in NEW_ROLES + ["SYS_ITSM", "SYS_ADO"]:
            self.assertIn(key, self.roles, key)
            self.assertIn(key, lanes, key)

    def test_change_enablement_runs_through_azure_devops(self):
        chg = [p for a in self.cat["areas"] if a["id"] == "ITSM-SVM-CHG" for p in a["processes"]]
        refs = {s["ref"] for p in chg for s in p["steps"]}
        self.assertTrue({"ado_boards", "ado_pr", "ado_pipelines", "ado_approvals"} <= refs)
        gate = next(s for p in chg if p["id"] == "ITSM-SVM-CHG-03" for s in p["steps"] if s["id"] == "S02")
        labels = [n["label"] for n in gate["next"]]
        self.assertEqual(labels, ["Standard (pre-approved)", "Normal (CAB)", "Emergency (ECAB)"])

    def test_questions_go_to_the_process_owner(self):
        p = next(p for p in self.procs if p["id"] == "ITSM-SVM-REQ-02")
        self.assertEqual(p["primary_role"], "PROCESS_OWNER")

    def test_fabric_access_needs_the_manager_then_the_data_owner_and_is_granted_by_group(self):
        p = next(p for p in self.procs if p["id"] == "ITSM-SVM-REQ-03")
        steps = {s["id"]: s for s in p["steps"]}
        self.assertEqual(steps["S04"]["lane"], "LINE_MGR")
        self.assertEqual({steps["S08"]["lane"], steps["S09"]["lane"]}, {"REPORT_OWNER", "DATA_STEWARD"})
        self.assertEqual(steps["S11"]["lane"], "SYS_ENTRA")                     # Entra group, no direct grant in Fabric
        self.assertNotIn("SYS_FABRIC", {s["lane"] for s in p["steps"]})
        self.assertEqual([(n["label"], n["to"]) for n in steps["S12"]["next"]], [("Yes", "S13"), ("No", "S14")])
        self.assertIn("ITSM-SVM-CHG-01", steps["S15"]["name"])                  # a new report is a change


class RegistrationTests(unittest.TestCase):
    def test_pillars_register_the_application(self):
        app = next(a for a in load(PILLARS)["applications"] if a["id"] == "ITSM")
        self.assertEqual(app["name"], "ITSM (ticketing system)")
        self.assertEqual(app["pillars"], [{"id": "SVM", "name": "Service Management", "modules": ["ITSM-SVM"]}])

    def test_discovery_registers_the_catalog(self):
        self.assertIn("catalog/itsm-svm.yaml", [e["catalog"] for e in load(DISCOVERY)["catalogs"]])

    def test_lane_pool_offers_the_new_roles(self):
        pool = load(POOLS)["pillars"]["SVM"]
        for key in NEW_ROLES + ["SYS_ITSM", "SYS_ADO"]:
            self.assertIn(key, pool)

    def test_itsm_is_in_the_delivery_tier_with_one_connection(self):
        # Projects spec (2026-11-08): ITSM moved from the back office to the Change and delivery tier, and Azure DevOps is
        # now the ADO application, connected to PPM only (catalog XAP-PPM).
        doc = load(CONNECTIONS)
        delivery = next(t for t in doc["tiers"] if t["id"] == "delivery")
        self.assertIn("ITSM", delivery["apps"])
        self.assertNotIn("ITSM", next(t for t in doc["tiers"] if t["id"] == "back")["apps"])
        mine = [c for c in doc["connections"] if "ITSM" in (c["from"], c["to"])]
        self.assertEqual(mine, [{"from": "ITSM", "to": "ALL", "via": "AIS", "what": "Tickets reference CMDB CIs (the catalog export)",
                                 "catalog": "ITSM-SVM"}])
        ado = [c for c in doc["connections"] if "ADO" in (c["from"], c["to"])]
        self.assertEqual({c["catalog"] for c in ado}, {"XAP-PPM"})
        self.assertTrue(all("PPM" in (c["from"], c["to"]) for c in ado))


if __name__ == "__main__":
    unittest.main()
