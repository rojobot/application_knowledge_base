"""The fast libyaml loader gives the same result as yaml.safe_load on every catalog (data is not changed)."""
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import layout  # noqa: E402

COLLECTED = REPO / "data" / "collected"
CATALOGS = sorted((COLLECTED / "catalog").glob("*.yaml"))
# Other large files read with the fast loader: roles, generated test scripts and the questionnaires.
OTHERS = sorted((COLLECTED / "roles").glob("*.yaml")) + sorted((COLLECTED / "questionnaires").rglob("*.yaml"))     + sorted((REPO / "dist" / "web" / "output" / "by_application").glob("*/*/*/*_test_scripts.yaml"))


class YamlLoaderTests(unittest.TestCase):
    def test_catalogs_exist(self):
        self.assertTrue(CATALOGS)

    def test_every_catalog_identical_to_safe_loader(self):
        for path in CATALOGS:
            with self.subTest(catalog=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(yaml.load(text, Loader=yaml.SafeLoader), layout.load_yaml(text))

    def test_roles_questions_and_test_scripts_identical(self):
        for path in OTHERS:
            with self.subTest(file=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(yaml.load(text, Loader=yaml.SafeLoader), layout.load_yaml(text))

    def test_path_and_text_agree(self):
        path = CATALOGS[0]
        self.assertEqual(layout.load_yaml(path), layout.load_yaml(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
