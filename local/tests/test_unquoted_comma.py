"""An unquoted comma in a flow mapping must not silently shorten a name."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import rexflow  # noqa: E402
import yaml  # noqa: E402


def _proc(catalog, pid):
    data = yaml.safe_load(catalog.read_text(encoding="utf-8"))
    for area in data["areas"]:
        for proc in area.get("processes") or []:
            if proc["id"] == pid:
                return proc
    raise AssertionError(pid)


class UnquotedCommaTests(unittest.TestCase):
    def test_named_processes_keep_the_text_after_the_comma(self):
        ghr = _proc(REPO / "data/collected/catalog/ghr.yaml", "GHR-EMP-05")
        i2p = _proc(REPO / "data/collected/catalog/i2p.yaml", "I2P-INV-11")
        self.assertEqual(ghr["name"], "Work Measures - FTE, Adjusted FTE and Headcount")
        self.assertEqual(i2p["name"], "Transfer Invoice Data to Assets, Projects and Costing")
        self.assertNotIn("Adjusted FTE and Headcount", ghr)
        self.assertNotIn("Projects and Costing", i2p)

    def test_check_rejects_a_name_split_by_an_unquoted_comma(self):
        raw = {
            "roles": {},
            "areas": [{
                "id": "GHR-EMP",
                "processes": [{
                    "id": "GHR-EMP-05",
                    "name": "Work Measures - FTE",
                    "Adjusted FTE and Headcount": None,
                    "page": 154,
                    "node_type": "reference",
                    "relevance": "standard",
                    "steps": [],
                }],
            }],
        }
        with self.assertRaises(rexflow.CatalogError) as caught:
            rexflow.validate(raw)
        self.assertIn("unknown fields", str(caught.exception))
        self.assertIn("Adjusted FTE and Headcount", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
