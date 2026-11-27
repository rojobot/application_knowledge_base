"""regenerate_all_outputs lists the catalogs discovery.yaml names, and nothing else."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import regenerate_all_outputs as regen  # noqa: E402


class CatalogListTests(unittest.TestCase):
    def test_lists_discovery_catalogs_and_keeps_a_missing_file_visible(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            collected = root / "collected"
            (collected / "catalog").mkdir(parents=True)
            (collected / "catalog" / "c2c.yaml").write_text("guide: {id: C2C}\n", encoding="utf-8")
            discovery = collected / "discovery.yaml"
            discovery.write_text(
                "catalogs:\n  - catalog: catalog/c2c.yaml\n  - catalog: catalog/exp.yaml\n",
                encoding="utf-8")
            paths = regen.registered_catalogs(discovery, collected)
        self.assertEqual([p.name for p in paths], ["c2c.yaml", "exp.yaml"])

    def test_validation_args_follow_the_files_that_exist(self):
        with tempfile.TemporaryDirectory() as td:
            xsd = Path(td)
            self.assertEqual(regen.validation_args(xsd), [])
            (xsd / "BPMN20.xsd").write_text("<xsd/>", encoding="utf-8")
            (xsd / "archimate3_Diagram.xsd").write_text("<xsd/>", encoding="utf-8")
            (xsd / "archi-5.7").mkdir()
            args = regen.validation_args(xsd)
        self.assertIn("--xsd", args)
        self.assertIn("--archi-rules", args)


if __name__ == "__main__":
    unittest.main()
