"""ITIL-03: scope lines follow the identifier rule, and in-scope processes stay unassigned until placed."""
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))
import releases  # noqa: E402
from content_root import CONTENT  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PILLARS = {
    "applications": [
        {"id": "OFC", "name": "Oracle Fusion Cloud", "pillars": [
            {"id": "HCM", "name": "HCM", "modules": ["PYC", "GHR"]},
            {"id": "ERP", "name": "ERP / Finance", "modules": ["C2C"]},
        ]},
        {"id": "EAM", "name": "Octave EAM", "pillars": [
            {"id": "AMO", "name": "Asset and Maintenance Operations", "modules": ["ATN-EAM"]},
        ]},
    ]
}


class ReleaseRegisterTests(unittest.TestCase):
    def test_repo_register_is_empty_and_valid(self):
        pillars = yaml.safe_load((CONTENT / "applications.yaml").read_text(encoding="utf-8"))
        doc = releases.load(REPO / "local" / "viewer" / "releases.yaml")
        found = releases.report(doc, pillars, {})
        self.assertEqual(found["scope_line_count"], 0)
        self.assertEqual(found["exit_criteria"], "proposed")
        self.assertTrue(all(row["state"] == "unset" for row in found["production"]))

    def test_parses_a_scope_line_and_a_hyphenated_module(self):
        placed, _apps = releases.placements(PILLARS)
        oracle = releases.parse_scope_line("OFC-HCM-PYC-26D-1", placed)
        self.assertEqual((oracle["module"], oracle["vendor_release"], oracle["scope_number"]), ("PYC", "26D", 1))
        eam = releases.parse_scope_line("EAM-AMO-ATN-EAM-12.4-1", placed)
        self.assertEqual(eam["module"], "ATN-EAM")

    def test_rejects_a_line_for_the_wrong_pillar(self):
        placed, _apps = releases.placements(PILLARS)
        with self.assertRaises(releases.RegisterError):
            releases.parse_scope_line("OFC-ERP-PYC-26D-1", placed)

    def test_rejects_a_skipped_scope_number(self):
        placed, _apps = releases.placements(PILLARS)
        doc = {"releases": [{"lines": [{"id": "OFC-HCM-PYC-26D-2", "processes": ["PYC-GEO-01"]}]}]}
        with self.assertRaises(releases.RegisterError) as caught:
            releases.validate(doc, placed, {"PYC-GEO-01": {"module": "PYC"}})
        self.assertIn("Missing: 1", str(caught.exception))

    def test_one_production_version_and_a_later_number_is_future(self):
        known = {
            "PYC-GEO-01": {"module": "PYC", "name": "Geography", "in_scope": True},
            "PYC-GEO-02": {"module": "PYC", "name": "Tax", "in_scope": True},
            "GHR-WFR-06": {"module": "GHR", "name": "Activity centers", "in_scope": True},
            "C2C-PAY-02": {"module": "C2C", "name": "Receipts", "in_scope": True},
        }
        doc = {"releases": [
            {"production_for": ["OFC"], "lines": [
                {"id": "OFC-HCM-PYC-26D-1", "processes": ["PYC-GEO-01"]},
            ]},
            {"lines": [
                {"id": "OFC-HCM-PYC-26D-2", "processes": ["PYC-GEO-02"]},
                {"id": "OFC-HCM-GHR-26D-1", "processes": ["GHR-WFR-06"]},
            ]},
        ]}
        found = releases.report(doc, PILLARS, known)
        states = {line["id"]: line["state"] for release in found["releases"] for line in release["lines"]}
        self.assertEqual(states["OFC-HCM-PYC-26D-1"], "in production")
        self.assertEqual(states["OFC-HCM-PYC-26D-2"], "future")
        self.assertEqual(states["OFC-HCM-GHR-26D-1"], "future")
        self.assertEqual([p["id"] for g in found["unassigned"] for p in g["processes"]], ["C2C-PAY-02"])

    def test_a_lower_scope_number_stays_in_production(self):
        placed, _apps = releases.placements(PILLARS)
        known = {
            "PYC-GEO-01": {"module": "PYC"},
            "PYC-GEO-02": {"module": "PYC"},
        }
        doc = {"releases": [
            {"lines": [{"id": "OFC-HCM-PYC-26D-1", "processes": ["PYC-GEO-01"]}]},
            {"production_for": ["OFC"], "lines": [
                {"id": "OFC-HCM-PYC-26D-2", "processes": ["PYC-GEO-02"]},
            ]},
        ]}
        found = releases.validate(doc, placed, known)
        states = {line["id"]: line["state"] for release in found["releases"] for line in release["lines"]}
        self.assertEqual(states["OFC-HCM-PYC-26D-1"], "in production")
        self.assertEqual(states["OFC-HCM-PYC-26D-2"], "in production")

    def test_unset_production_assigns_no_line_to_production(self):
        known = {"PYC-GEO-01": {"module": "PYC", "name": "Geography", "in_scope": True}}
        doc = {"releases": [{"lines": [{"id": "OFC-HCM-PYC-26D-1", "processes": ["PYC-GEO-01"]}]}]}
        found = releases.report(doc, PILLARS, known)
        self.assertEqual(found["releases"][0]["lines"][0]["state"], "no production version")
        self.assertEqual(found["unassigned_count"], 0)
        oracle = next(row for row in found["production"] if row["id"] == "OFC")
        self.assertEqual(oracle["state"], "unset")

    def test_rejects_a_process_on_two_lines_and_a_second_production_version(self):
        placed, _apps = releases.placements(PILLARS)
        known = {"PYC-GEO-01": {"module": "PYC"}}
        with self.assertRaises(releases.RegisterError):
            releases.validate({"releases": [{"lines": [
                {"id": "OFC-HCM-PYC-26D-1", "processes": ["PYC-GEO-01"]},
                {"id": "OFC-HCM-PYC-26D-2", "processes": ["PYC-GEO-01"]},
            ]}]}, placed, known)
        with self.assertRaises(releases.RegisterError):
            releases.validate({"releases": [
                {"production_for": ["OFC"], "lines": [
                    {"id": "OFC-HCM-PYC-26D-1", "processes": ["PYC-GEO-01"]}]},
                {"production_for": ["OFC"], "lines": [
                    {"id": "OFC-HCM-GHR-26D-1", "processes": ["GHR-WFR-06"]}]},
            ]}, placed, {"PYC-GEO-01": {"module": "PYC"}, "GHR-WFR-06": {"module": "GHR"}})


if __name__ == "__main__":
    unittest.main()
