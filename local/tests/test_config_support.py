"""Configuration & Support is computed from the catalog tree and rebuilt on each load."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

from config_support import configuration_support, visible_support  # noqa: E402


def proc(pid, name, node_type="process", doc="", status="l4-draft"):
    return {"id": pid, "name": name, "node_type": node_type, "status": status, "has_map": False, "doc": doc}


def area(aid, name, *processes):
    return {"id": aid, "name": name, "processes": list(processes)}


def module(mid, name, *areas, overview=None):
    return {"id": mid, "name": name, "overview": overview or [], "areas": list(areas)}


def app(*pillars):
    return {"id": "OFC", "name": "Oracle Fusion Cloud", "pillars": list(pillars)}


def pillar(pid, name, *modules):
    return {"id": pid, "name": name, "modules": list(modules)}


def find_link(group, pillar_id, module_id, name):
    pillar = next(item for item in group["pillars"] if item["id"] == pillar_id)
    module = next(item for item in pillar["modules"] if item["id"] == module_id)
    return next(item for item in module["links"] if item["name"] == name)


class ConfigurationSupportTests(unittest.TestCase):
    def test_name_match_is_included_and_a_normal_process_is_not(self):
        group = configuration_support(app(pillar("ERP", "ERP", module(
            "C2C", "Credit to Cash",
            area("C2C-BIL", "Manage Customer Billing", proc("C2C-BIL-01", "Create a bill")),
            area("C2C-COL", "Collections", proc("C2C-COL-28", "Review and Update Collectors Setup")),
        ))))
        self.assertEqual([link["id"] for link in group["pillars"][0]["modules"][0]["links"]], ["C2C-COL-28"])

    def test_area_name_includes_every_process_and_a_reference_row(self):
        group = configuration_support(app(pillar("ERP", "ERP", module(
            "AHB", "Accounting Hub",
            area("AHB-CFG", "Accounting Configuration",
                 proc("AHB-CFG-01", "Post journals"),
                 proc("AHB-CFG-02", "Configure and extend the application", node_type="reference")),
        ))))
        ids = [link["id"] for link in group["pillars"][0]["modules"][0]["links"]]
        self.assertEqual(ids, ["AHB-CFG-01", "AHB-CFG-02"])

    def test_cfg_module_is_included_without_the_words(self):
        group = configuration_support(app(pillar("ERP", "ERP", module(
            "CFG", "Configuration",
            area("CFG-ENT", "Enterprise", proc("CFG-ENT-01", "Model the Enterprise and Legal Entities")),
        ))))
        self.assertEqual(group["pillars"][0]["modules"][0]["links"][0]["id"], "CFG-ENT-01")

    def test_overview_and_questions_are_excluded_and_an_empty_application_has_no_group(self):
        group = configuration_support(app(pillar("ERP", "ERP", module(
            "C2C", "Credit to Cash",
            area("C2C-OVW", "Overview", proc("C2C-OVW-00", "Overview")),
            area("C2C-Q", "Questions", proc("C2C-Q-01", "Setup questions", node_type="questions")),
        ))))
        self.assertIsNone(group)
        self.assertIsNone(configuration_support({"id": "EAM", "pillars": []}))

    def test_deep_links_stay_in_hcm_with_a_pointer_on_the_later_module(self):
        group = configuration_support(app(pillar("HCM", "HCM",
            module("ABS", "Absence", area("ABS-RUE", "Responsive User Experience Setup", proc("ABS-RUE-01", "Deep Links"))),
            module("BEN", "Benefits", area("BEN-RUE", "Responsive User Experience Setup",
                                            proc("BEN-RUE-01", "Deep Links"),
                                            proc("BEN-RUE-02", "Search Logic Profile Options"))),
            module("CMP", "Compensation", area("CMP-RUE", "Responsive User Experience Setup",
                                               proc("CMP-RUE-01", "Search Logic Profile Options"))),
        )))
        self.assertEqual([item["id"] for item in group["pillars"]], ["HCM"])
        home = find_link(group, "HCM", "ABS", "Deep Links")
        self.assertFalse(home["pointer"])
        self.assertEqual([item["module_id"] for item in home["also"]], ["BEN"])
        pointer = find_link(group, "HCM", "BEN", "Deep Links")
        self.assertTrue(pointer["pointer"])
        self.assertEqual(pointer["id"], "ABS-RUE-01")
        self.assertEqual(pointer["source_id"], "BEN-RUE-01")
        search = find_link(group, "HCM", "BEN", "Search Logic Profile Options")
        self.assertFalse(search["pointer"])
        self.assertEqual([item["module_id"] for item in search["also"]], ["CMP"])

    def test_same_guide_across_pillars_goes_under_common_once(self):
        name = "Configure and extend the application (shared Oracle reference)"
        group = configuration_support(app(
            pillar("ERP", "ERP", module("AHB", "Accounting Hub", area("AHB-IAH", "Implementing", proc("AHB-IAH-09", name, doc="cfx", node_type="reference")))),
            pillar("HCM", "HCM", module("ABS", "Absence", area("ABS-AMI", "Absence Management", proc("ABS-AMI-06", name, doc="cfx", node_type="reference")))),
            pillar("XCT", "Cross-cutting", module("ARP", "Analytics", area("ARP-OVE", "Overview", proc("ARP-OVE-06", name, doc="cfx", node_type="reference")))),
        ))
        self.assertEqual(group["pillars"][0]["id"], "COMMON")
        link = find_link(group, "COMMON", "AHB", name)
        self.assertEqual(link["also_count"], 2)
        self.assertEqual([item["module_id"] for item in link["also"]], ["ABS", "ARP"])
        self.assertEqual([item["id"] for item in group["pillars"]], ["COMMON"])

    def test_same_name_with_a_different_guide_stays_in_each_pillar(self):
        group = configuration_support(app(
            pillar("ERP", "ERP", module("AHB", "Accounting Hub", area("AHB-SET", "Setup tasks", proc("AHB-SET-01", "Define calendars", doc="faigl")))),
            pillar("HCM", "HCM", module("GHR", "Global HR", area("GHR-SET", "Worker setup", proc("GHR-SET-01", "Define calendars", doc="hcm")))),
        ))
        self.assertEqual([item["id"] for item in group["pillars"]], ["ERP", "HCM"])

    def test_a_task_from_another_application_is_not_included(self):
        oracle = configuration_support(app(pillar("ERP", "ERP", module(
            "CFG", "Configuration", area("CFG-ENT", "Enterprise", proc("CFG-ENT-01", "Model the enterprise"))))))
        other = configuration_support({"id": "UKG", "name": "UKG", "pillars": [
            pillar("WFM", "Workforce", module("UKG-WFM", "Workforce", area("UKG-WFM-SET", "Setup", proc("UKG-1", "Set up time"))))]})
        self.assertEqual(oracle["pillars"][0]["modules"][0]["links"][0]["id"], "CFG-ENT-01")
        self.assertEqual(other["pillars"][0]["modules"][0]["links"][0]["id"], "UKG-1")

    def test_hidden_process_drops_its_link_and_an_empty_group(self):
        group = configuration_support(app(pillar("ERP", "ERP", module(
            "CFG", "Configuration", area("CFG-ENT", "Enterprise", proc("CFG-ENT-01", "Model the enterprise"))))))
        self.assertIsNone(visible_support(group, lambda pid: pid == "CFG-ENT-01"))
        kept = visible_support(group, lambda pid: False)
        self.assertEqual(kept["pillars"][0]["modules"][0]["links"][0]["id"], "CFG-ENT-01")


if __name__ == "__main__":
    unittest.main()
