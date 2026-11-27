"""Tests for consistent alphabetical module ordering in the local viewer."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

from viewer_import import load_viewer_server  # noqa: E402

CatalogIndex = load_viewer_server().CatalogIndex


class ViewerModuleSortTests(unittest.TestCase):
    def test_modules_sort_by_name_within_each_pillar(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            index = CatalogIndex(Path(temp_dir))
            index.errors = []
            index.extra_module = None
            apps = [{
                "id": "APP",
                "name": "Application",
                "pillars": [
                    {"id": "FIRST", "name": "First", "modules": ["ZED", "ALPHA", "BETA"]},
                    {"id": "SECOND", "name": "Second", "modules": ["DELTA", "CHARLIE"]},
                ],
            }]
            modules = {
                "ZED": {"id": "ZED", "name": "Omega", "areas": []},
                "ALPHA": {"id": "ALPHA", "name": "alpha", "areas": []},
                "BETA": {"id": "BETA", "name": "Beta", "areas": []},
                "DELTA": {"id": "DELTA", "name": "Delta", "areas": []},
                "CHARLIE": {"id": "CHARLIE", "name": "Charlie", "areas": []},
            }

            result = index._tree(apps, modules)["applications"][0]

        self.assertEqual([p["id"] for p in result["pillars"]], ["FIRST", "SECOND"])
        self.assertEqual([m["name"] for m in result["pillars"][0]["modules"]], ["alpha", "Beta", "Omega"])
        self.assertEqual([m["name"] for m in result["pillars"][1]["modules"]], ["Charlie", "Delta"])

    def test_unassigned_modules_sort_by_name(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            index = CatalogIndex(Path(temp_dir))
            index.errors = []
            index.extra_module = None
            result = index._tree([], {
                "ZED": {"id": "ZED", "name": "Zulu", "areas": []},
                "ALPHA": {"id": "ALPHA", "name": "Alpha", "areas": []},
            })["applications"][0]["pillars"][0]

        self.assertEqual([m["name"] for m in result["modules"]], ["Alpha", "Zulu"])


if __name__ == "__main__":
    unittest.main()
