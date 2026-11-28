"""rag.parsers.catalog_yaml and rag.context on a synthetic catalog."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.context import build_context  # noqa: E402
from rag.parsers.catalog_yaml import parse_catalog  # noqa: E402
from rag_fixtures import CATALOG  # noqa: E402


class CatalogChunks(unittest.TestCase):
    def setUp(self):
        self.chunks = parse_catalog(yaml.safe_load(CATALOG), "catalog/xyz.yaml", "sha", "public")
        self.by_id = {c.id: c for c in self.chunks}

    def test_one_l3_chunk_per_process_cited_from_guide_or_doc_ref(self):
        a = self.by_id["catalog/xyz.yaml#XYZ-ABS-01"]
        self.assertEqual((a.kind, a.heading_path),
                         ("l3_process", "Things Management > Absence Plans > Define accrual rules"))
        self.assertEqual((a.guide, a.part_no, a.release, a.printed_pages, a.url),
                         ("faxyz", "G00000-01", "26D", "2", "https://docs.oracle.com/xyz/implementing-things.pdf"))
        self.assertIn("status: l4-draft", a.text)
        self.assertIn("Accrual rules set the rate.", a.text)
        b = self.by_id["catalog/xyz.yaml#XYZ-ABS-02"]
        self.assertEqual((b.guide, b.part_no, b.printed_pages), ("fuxyz", "G00000-02", "10"))

    def test_flow_chunk_keeps_order_branches_notes_and_step_ids(self):
        f = self.by_id["catalog/xyz.yaml#XYZ-ABS-01/flow"]
        self.assertEqual(f.kind, "l4_flow")
        self.assertIn("S03 [exclusiveGateway] Carry over? (lane HR_APP_ADMIN) -> Yes: S04; No: E01", f.text)
        self.assertIn("S02 [userTask] Define the accrual rule (lane HR_APP_ADMIN)\n  Rate and frequency.", f.text)
        self.assertLess(f.text.index("S01 "), f.text.index("S04 "))
        self.assertIn("Sources: Things / Defining things (https://help.example.com/things/1)", f.text)
        self.assertEqual(f.item_ids, ["XYZ-ABS-01", "XYZ-ABS-01/S01", "XYZ-ABS-01/S02", "XYZ-ABS-01/S03",
                                      "XYZ-ABS-01/S04", "XYZ-ABS-01/E01"])
        self.assertEqual((f.printed_pages, f.url, f.release), ("2-4", "https://help.example.com/things/1", "12.4"))
        self.assertNotIn("catalog/xyz.yaml#XYZ-ABS-02/flow", self.by_id)

    def test_long_flow_splits_by_step_ranges(self):
        chunks = parse_catalog(yaml.safe_load(CATALOG), "catalog/xyz.yaml", "sha", "public", max_tokens=12)
        flows = [c for c in chunks if c.kind == "l4_flow"]
        self.assertGreater(len(flows), 1)
        self.assertTrue(flows[0].id.endswith("/flow-1"))
        self.assertEqual(flows[0].flags, [f"split:1/{len(flows)}"])
        self.assertEqual(sum(len(c.item_ids) - 1 for c in flows), 5)


class Context(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cat_dir = Path(self.tmp.name) / "catalog"
        self.cat_dir.mkdir()
        (self.cat_dir / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        (self.cat_dir / "broken.yaml").write_text("guide: [unclosed", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_known_ids_guides_pages_and_words(self):
        ctx = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache")
        self.assertTrue({"XYZ", "XYZ-ABS", "XYZ-ABS-01", "XYZ-ABS-01/S01", "XYZ-ABS-02"} <= ctx.known_ids)
        self.assertEqual(ctx.guides["faxyz_26d_implementing-things.pdf"].part_no, "G00000-01")
        self.assertEqual(ctx.guides["fuxyz_26d_using-things.pdf"].title, "Using Things")
        self.assertEqual(ctx.l3_for_pages("faxyz_26d_implementing-things.pdf", 1, 3), ["XYZ-ABS-01"])
        self.assertEqual(ctx.l3_for_pages("fuxyz_26d_using-things.pdf", 1, 9), [])
        self.assertIn("accrual", ctx.words_for(["XYZ-ABS-01"]))

    def test_fingerprint_changes_with_the_catalog(self):
        before = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        (self.cat_dir / "xyz.yaml").write_text(CATALOG.replace("set the rate", "set the daily rate"), encoding="utf-8")
        after = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        self.assertTrue(before and after and before != after)


if __name__ == "__main__":
    unittest.main()
