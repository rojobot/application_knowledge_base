# local/tests/test_applications_split.py
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import visibility  # noqa: E402

APPS = visibility.APPLICATIONS    # applications.yaml in the content root (data/collected here, content/ in BPH)
SITE = REPO / "local" / "viewer" / "site_visibility.yaml"


class SplitTests(unittest.TestCase):
    def test_grouping_has_no_publishing_rules(self):
        doc = yaml.safe_load(APPS.read_text(encoding="utf-8"))
        for app in doc["applications"]:
            self.assertNotIn("hidden_in", app)
            self.assertNotIn("redact", app)

    def test_site_rules_name_known_applications(self):
        apps = {a["id"] for a in yaml.safe_load(APPS.read_text(encoding="utf-8"))["applications"]}
        rules = yaml.safe_load(SITE.read_text(encoding="utf-8"))["applications"]
        self.assertLessEqual(set(rules), apps)

    def test_merged_document_keeps_hidden_in(self):
        merged = visibility.load_rules(APPS, SITE)
        posse = next(a for a in merged["applications"] if a["id"] == "POSSE")
        self.assertIn("hidden_in", posse)
        self.assertIn("redact", posse)


class StrictMergeTests(unittest.TestCase):
    def _load(self, rules_text):
        with tempfile.TemporaryDirectory() as tmp:
            apps = Path(tmp) / "applications.yaml"
            rules = Path(tmp) / "site_visibility.yaml"
            apps.write_text("applications:\n- id: AAA\n  name: Alpha\n  pillars: []\n", encoding="utf-8")
            rules.write_text(rules_text, encoding="utf-8")
            return visibility.load_rules(apps, rules)

    def test_merges_only_hidden_in_and_redact(self):
        doc = self._load("applications:\n  AAA:\n    hidden_in: [lite]\n    redact: {as: X}\n")
        app = doc["applications"][0]
        self.assertEqual(app["hidden_in"], ["lite"])
        self.assertEqual(app["name"], "Alpha")

    def test_other_key_is_an_error(self):
        with self.assertRaises(ValueError) as ctx:
            self._load("applications:\n  AAA:\n    name: Other\n")
        self.assertIn("name", str(ctx.exception))

    def test_unknown_application_is_an_error(self):
        with self.assertRaises(ValueError) as ctx:
            self._load("applications:\n  ZZZ:\n    hidden_in: [lite]\n")
        self.assertIn("ZZZ", str(ctx.exception))

    def test_errors_name_the_real_source(self):
        doc = {"applications": [{"id": "AAA", "hidden_in": ["nowhere"]}]}
        with self.assertRaises(ValueError) as ctx:
            visibility.Visibility.from_pillars(doc, "lite", visibility.rules_source(Path("my.yaml")))
        self.assertTrue(str(ctx.exception).startswith("my.yaml:"))
        with self.assertRaises(ValueError) as ctx:
            visibility.Visibility.from_pillars(doc, "lite")
        self.assertTrue(str(ctx.exception).startswith("visibility rules:"))


if __name__ == "__main__":
    unittest.main()
