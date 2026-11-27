"""Octave EAM stays visible in the viewer after its catalog is registered."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()


def _index():
    return server.CatalogIndex(Path("."))


class EamViewerTests(unittest.TestCase):
    def test_tests_page_keeps_a_cataloged_application_that_has_no_scripts(self):
        index = _index()
        index._procs = {"ATN-EAM-PUR-01": {"id": "ATN-EAM-PUR-01", "test_scripts": []}}
        index.tree_payload = {"applications": [
            {"id": "EAM", "name": "Octave EAM", "status": "active", "note": "", "pillars": [
                {"id": "AMO", "name": "Asset and Maintenance Operations", "modules": [
                    {"id": "ATN-EAM", "name": "Octave Attune EAM", "areas": [
                        {"id": "ATN-EAM-PUR", "name": "Purchasing", "processes": [
                            {"id": "ATN-EAM-PUR-01", "name": "Create purchase orders"}]}]}],
                }]},
            {"id": "UKG", "name": "UKG", "status": "planned", "note": "later", "pillars": []},
        ]}
        apps = {app["id"]: app for app in index._tests()["applications"]}
        self.assertIn("EAM", apps)
        self.assertEqual(apps["EAM"]["pillars"], [])
        self.assertIn("UKG", apps)

    def test_questions_for_a_hyphenated_module_stay_on_that_module(self):
        index = _index()
        index._procs = {}
        modules = {"ATN-EAM": {"id": "ATN-EAM", "name": "Octave Attune EAM", "areas": []},
                   "C2C": {"id": "C2C", "name": "Order to Cash", "areas": []}}
        row = {"id": "ATN-EAM-SCP-Q3", "section": "Scope, ownership and users"}
        loose = index._place_orphans([("ATN-EAM-SCP", row)], modules)
        self.assertEqual(loose, [])
        self.assertEqual(modules["ATN-EAM"]["areas"][0]["processes"], ["ATN-EAM-SCP"])
        self.assertEqual(modules["C2C"]["areas"], [])


if __name__ == "__main__":
    unittest.main()
