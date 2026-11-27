# local/tests/test_catalog_index_module.py
"""The catalog index is its own module (split plan Task 6): the static build loads it without the laptop app (server.py),
and it imports no REX-only module. rexflow and layout are shared with the Hub (owner, 2026-11-18), so it may use them."""
import ast
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))


class CatalogIndexModuleTests(unittest.TestCase):
    # export_static is BPH-only; its "does not import server" check is in test_export_static_imports.py (bph).

    def test_catalog_index_imports_no_answer_or_questionnaire_module(self):
        tree = ast.parse((REPO / "local/viewer/catalog_index.py").read_text(encoding="utf-8"))
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertFalse(mods & {"answers", "questionnaire_workbook", "render_questionnaire", "interview_answers"})

    def test_class_is_importable(self):
        import catalog_index
        self.assertTrue(hasattr(catalog_index, "CatalogIndex"))


if __name__ == "__main__":
    unittest.main()
