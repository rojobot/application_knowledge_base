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
        # numeric step pages: cite the L3 doc (never the help topic's release); the help topic stays in Sources
        self.assertEqual((f.guide, f.part_no, f.release, f.printed_pages, f.url),
                         ("faxyz", "G00000-01", "26D", "2-4", "https://docs.oracle.com/xyz/implementing-things.pdf"))
        self.assertEqual(f.flags, [])
        self.assertNotIn("catalog/xyz.yaml#XYZ-ABS-02/flow", self.by_id)

    def _flow(self, mutate):
        cat = yaml.safe_load(CATALOG)
        mutate(cat["areas"][0]["processes"][0]["steps"], cat)
        flows = [c for c in parse_catalog(cat, "catalog/xyz.yaml", "sha", "public") if c.kind == "l4_flow"]
        self.assertEqual(len(flows), 1)
        return flows[0]

    def test_help_topic_only_flow_cites_the_first_ref_with_no_guide_or_pages(self):
        def m(steps, cat):
            for st in steps:
                st.pop("page", None)
            steps[0]["ref"] = "help_topic"
        f = self._flow(m)
        self.assertEqual((f.guide, f.part_no, f.printed_pages, f.release, f.url),
                         ("", "", "", "12.4", "https://help.example.com/things/1"))
        self.assertEqual(f.flags, ["page:none"])
        self.assertIn("Sources: Things / Defining things", f.text)

    def test_no_numeric_page_and_no_ref_leaves_the_pages_empty_and_flags_page_none(self):
        def m(steps, cat):
            for st in steps:
                st.pop("page", None)
                st.pop("ref", None)
        f = self._flow(m)
        self.assertEqual((f.printed_pages, f.guide, f.flags), ("", "faxyz", ["page:none"]))  # never the L3 page 2

    def test_non_numeric_step_page_adds_page_none(self):
        def m(steps, cat):
            steps[1]["page"] = "see chapter"
        f = self._flow(m)
        self.assertEqual(f.printed_pages, "2-4")
        self.assertEqual(f.flags, ["page:none"])

    def test_step_ref_naming_another_pdf_leaves_pages_empty_and_flags_mixed_doc(self):
        def m(steps, cat):
            steps[1]["ref"] = "using"
        f = self._flow(m)
        self.assertEqual(f.printed_pages, "")
        self.assertEqual(f.flags, ["cite:mixed-doc"])
        self.assertEqual(f.guide, "faxyz")
        self.assertIn("Using Things (https://docs.oracle.com/xyz/using-things.pdf)", f.text)

    def _steps(self, mutate=None):
        cat = yaml.safe_load(CATALOG)
        if mutate:
            mutate(cat["areas"][0]["processes"][0]["steps"], cat)
        chunks = parse_catalog(cat, "catalog/xyz.yaml", "sha", "public")
        return {c.id.split("#")[1]: c for c in chunks if c.kind == "l4_step"}

    def test_task_steps_get_a_chunk_each_and_events_and_gateways_none(self):
        steps = self._steps()
        self.assertEqual(sorted(steps), ["XYZ-ABS-01/S02", "XYZ-ABS-01/S04"])
        # the L3 and flow chunks and their IDs are unchanged
        self.assertIn("catalog/xyz.yaml#XYZ-ABS-01", self.by_id)
        self.assertIn("catalog/xyz.yaml#XYZ-ABS-01/flow", self.by_id)
        s = steps["XYZ-ABS-01/S04"]
        self.assertEqual((s.id, s.kind, s.item_ids), ("catalog/xyz.yaml#XYZ-ABS-01/S04", "l4_step",
                                                      ["XYZ-ABS-01", "XYZ-ABS-01/S04"]))
        self.assertEqual(s.heading_path, "Things Management > Absence Plans > Define accrual rules > S04 Define carryover")

    def test_step_chunk_text_has_one_fact_per_line(self):
        s = self._steps()["XYZ-ABS-01/S02"]
        self.assertEqual(s.text.split("\n"), [
            "XYZ-ABS-01/S02 Define the accrual rule",
            "Type: userTask; lane HR_APP_ADMIN",
            "Process: XYZ-ABS-01 Define accrual rules",
            "Area: XYZ-ABS Absence Plans",
            "Reached from: Accruals are needed",
            "Next: Carry over?",
            "Rate and frequency.",
            "Sources: Things / Defining things (https://help.example.com/things/1)"])
        s4 = self._steps()["XYZ-ABS-01/S04"]
        self.assertIn("Reached from: Carry over? (Yes)", s4.text)
        self.assertIn("Next: Accrual rules in place", s4.text)
        self.assertNotIn("Sources:", s4.text)

    def test_step_chunk_lists_every_predecessor_with_its_edge_label(self):
        def m(steps, cat):
            steps[0]["next"] = [{"to": "S02", "label": "Record an absence"}]
            steps[3]["next"] = ["S02"]
        s = self._steps(m)["XYZ-ABS-01/S02"]
        self.assertIn("Reached from: Accruals are needed (Record an absence); Define carryover", s.text)

    def test_step_citation_is_its_own_page_and_follows_the_flow_rules(self):
        steps = self._steps()
        s2, s4 = steps["XYZ-ABS-01/S02"], steps["XYZ-ABS-01/S04"]
        self.assertEqual((s2.guide, s2.part_no, s2.release, s2.printed_pages, s2.flags),
                         ("faxyz", "G00000-01", "26D", "3", []))
        self.assertEqual(s4.printed_pages, "4")

        def no_page(steps, cat):
            steps[3].pop("page")
        s = self._steps(no_page)["XYZ-ABS-01/S04"]
        self.assertEqual((s.printed_pages, s.flags), ("", ["page:none"]))  # never the L3 page

        def other_pdf(steps, cat):
            steps[3]["ref"] = "using"
        s = self._steps(other_pdf)["XYZ-ABS-01/S04"]
        self.assertEqual((s.printed_pages, s.flags, s.guide), ("", ["cite:mixed-doc"], "faxyz"))

        def help_only(steps, cat):
            steps[1].pop("page")
        s = self._steps(help_only)["XYZ-ABS-01/S02"]
        self.assertEqual((s.guide, s.part_no, s.printed_pages, s.release, s.flags),
                         ("", "", "", "12.4", ["page:none"]))

    def test_a_step_with_no_type_is_a_task_and_type_endings_are_case_sensitive(self):
        def m(steps, cat):
            steps[0].pop("type")
            steps[2]["type"] = "inclusivegateway"
        steps = self._steps(m)
        self.assertIn("XYZ-ABS-01/S01", steps)
        self.assertIn("Type: task", steps["XYZ-ABS-01/S01"].text)
        self.assertIn("XYZ-ABS-01/S03", steps)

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

    def test_fingerprint_changes_with_the_parser_version(self):
        import rag.context as rc
        from unittest import mock
        before = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        with mock.patch.object(rc, "PARSER_VERSION", "next"):
            after = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        self.assertNotEqual(before, after)

    def test_step_chunks_add_nothing_to_the_catalog_words(self):
        ctx = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache")
        self.assertNotIn("reached", ctx.words_for(["XYZ-ABS-01"]))
        self.assertEqual(ctx.words_for(["XYZ-ABS-01/S04"]), ctx.words_for(["XYZ-ABS-01/S04"]))

    def test_fingerprint_changes_with_the_catalog(self):
        before = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        (self.cat_dir / "xyz.yaml").write_text(CATALOG.replace("set the rate", "set the daily rate"), encoding="utf-8")
        after = build_context("public", self.cat_dir, Path(self.tmp.name) / "cache").fingerprint
        self.assertTrue(before and after and before != after)


if __name__ == "__main__":
    unittest.main()
