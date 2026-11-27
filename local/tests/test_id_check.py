"""DGM-10: catalog, application, pillar and questionnaire IDs must not collide."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import id_check  # noqa: E402

PILLARS = {"applications": [
    {"id": "OFC", "pillars": [{"id": "ERP", "modules": ["C2C"]}, {"id": "PSR", "modules": ["PSR"]}]},
    {"id": "EAM", "pillars": []}]}
MODULES = [{"prefix": "C2C", "questions": "questionnaires/c2c_questions.yaml"},
           {"prefix": "RCV", "questions": "questionnaires/rcv_questions.yaml"}]


class IdCheckTests(unittest.TestCase):
    def check(self, cat_ids, pillars=PILLARS, modules=MODULES):
        return id_check.check_ids(cat_ids, pillars, modules)

    def test_clean_input_has_no_errors(self):
        errors, _ = self.check({"C2C": ["c2c.yaml"], "AST": ["ast.yaml"]})
        self.assertEqual(errors, [])

    def test_duplicate_catalog_id_is_an_error(self):
        errors, _ = self.check({"C2C": ["c2c.yaml", "c2c-copy.yaml"]})
        self.assertTrue(any("C2C is declared by 2 files" in e for e in errors))

    def test_catalog_id_equal_to_application_id_is_an_error(self):
        errors, _ = self.check({"EAM": ["eam.yaml"]})
        self.assertTrue(any("EAM equals an application ID" in e for e in errors))

    def test_module_with_the_id_of_its_own_pillar_is_only_a_warning(self):
        errors, warnings = self.check({"PSR": ["psr.yaml"]})
        self.assertEqual(errors, [])
        self.assertTrue(any("PSR" in w for w in warnings))

    def test_catalog_id_equal_to_an_unrelated_pillar_is_an_error(self):
        errors, _ = self.check({"ERP": ["erp.yaml"]})
        self.assertTrue(any("ERP equals a pillar ID" in e for e in errors))

    def test_prefix_equal_to_another_catalogs_id_is_an_error(self):
        other = [{"prefix": "RCV", "questions": "questionnaires/other_questions.yaml"}]
        errors, _ = self.check({"RCV": ["rcv.yaml"]}, modules=other)
        self.assertTrue(any("prefix RCV equals catalog ID RCV" in e for e in errors))

    def test_prefix_of_the_catalogs_own_questionnaire_is_fine(self):
        errors, _ = self.check({"C2C": ["c2c.yaml"]})
        self.assertEqual(errors, [])

    def test_catalog_ids_read_from_files(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.yaml").write_text("# c\nguide:\n  id: AAA\n  name: A\nareas: []\n", encoding="utf-8")
            (d / "a-copy.yaml").write_text("guide:\n  id: AAA\n  name: A\n", encoding="utf-8")
            (d / "b.yaml").write_text("guide:\n  id: 'BBB'\n", encoding="utf-8")
            self.assertEqual(id_check.catalog_ids(d), {"AAA": ["a-copy.yaml", "a.yaml"], "BBB": ["b.yaml"]})

    def test_repository_has_no_id_collisions(self):
        errors, _ = id_check.check_repository()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
