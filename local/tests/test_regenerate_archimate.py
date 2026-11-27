"""regenerate_archimate takes every catalog discovery.yaml names, including ones outside Oracle."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "local" / "generator"))

import regenerate_archimate as archi  # noqa: E402


class CatalogSelectionTests(unittest.TestCase):
    def test_includes_non_oracle_catalogs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            collected = root / "collected"
            (collected / "catalog").mkdir(parents=True)
            for name in ("c2c.yaml", "evd.yaml", "atn-eam.yaml"):
                (collected / "catalog" / name).write_text("guide: {}\n", encoding="utf-8")
            discovery = collected / "discovery.yaml"
            discovery.write_text(
                "roles: roles/oracle_roles.yaml\n"
                "catalogs:\n"
                "  - catalog: catalog/c2c.yaml\n"
                "  - catalog: catalog/evd.yaml\n"
                "  - catalog: catalog/atn-eam.yaml\n",
                encoding="utf-8")
            paths, missing = archi.catalog_paths(discovery, collected, None)
        self.assertEqual([p.stem for p in paths], ["c2c", "evd", "atn-eam"])
        self.assertEqual(missing, [])

    def test_module_filter_reports_a_name_that_is_not_registered(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            collected = root / "collected"
            (collected / "catalog").mkdir(parents=True)
            (collected / "catalog" / "evd.yaml").write_text("guide: {}\n", encoding="utf-8")
            discovery = collected / "discovery.yaml"
            discovery.write_text("catalogs:\n  - catalog: catalog/evd.yaml\n", encoding="utf-8")
            paths, missing = archi.catalog_paths(discovery, collected, "EVD,C2C")
        self.assertEqual([p.stem for p in paths], ["evd"])
        self.assertEqual(missing, ["C2C"])


if __name__ == "__main__":
    unittest.main()
