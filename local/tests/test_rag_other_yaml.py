"""rag.parsers.other_yaml: one chunk per record, keyed maps, lists, ID links, merging, JSON."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import SourceFile  # noqa: E402
from rag.context import ParseContext  # noqa: E402
from rag.parsers import other_yaml as oy  # noqa: E402

ROLES = "pillars:\n  HCM:\n    - HR_APP_ADMIN\n    - HR_SPEC\nmodules:\n  WFS: [SCHEDULER]\n"
SCOPE = ("processes:\n  XYZ-ABS-01:\n    admin_only: false\n    in_scope: true\n"
         "  XYZ-ABS-02:\n    admin_only: false\n    in_scope: false\n")
NAV = ("navigation:\n  - navigation_id: NAV-1\n    target_page_name: Create Batch\n"
       "  - navigation_id: NAV-2\n    target_page_name: Review XYZ-ABS-01\n")
KNOWN = {"XYZ-ABS-01", "XYZ-ABS-02"}


class Records(unittest.TestCase):
    def test_record_id_prefers_id_then_any_underscore_id(self):
        self.assertEqual(oy.record_id({"id": "A-1", "x_id": "B"}), "A-1")
        self.assertEqual(oy.record_id({"navigation_id": "NAV-1"}), "NAV-1")
        self.assertIsNone(oy.record_id({"name": "x"}))
        self.assertIsNone(oy.record_id({"a_id": "A", "b_id": "B"}))  # two candidates: never pick the first

    def test_keyed_map_records_link_their_ids(self):
        parts = oy.parts_for(yaml.safe_load(SCOPE), "process_flags", KNOWN)
        self.assertEqual([p.heading for p in parts], ["process_flags > processes > XYZ-ABS-01",
                                                      "process_flags > processes > XYZ-ABS-02"])
        self.assertEqual(parts[0].item_ids, ["XYZ-ABS-01"])
        self.assertIn("in_scope: true", parts[0].text)

    def test_lists_of_strings_are_one_record(self):
        parts = oy.parts_for(yaml.safe_load(ROLES), "lane_pools", KNOWN)
        self.assertEqual([p.heading for p in parts], ["lane_pools > pillars > HCM", "lane_pools > modules > WFS"])
        self.assertIn("- HR_SPEC", parts[0].text)


class Parse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ctx = ParseContext("public", Path(self.tmp.name), known_ids=KNOWN)

    def tearDown(self):
        self.tmp.cleanup()

    def src(self, name, text, kind):
        p = Path(self.tmp.name) / name
        p.write_text(text, encoding="utf-8")
        return SourceFile("public", p, f"x/{name}", "s", "yaml", kind)

    def test_small_records_merge_under_their_parent(self):
        chunks, arts = oy.parse(self.src("process_flags.yaml", SCOPE, "scope"), self.ctx)
        self.assertEqual(arts, [])
        self.assertEqual(len(chunks), 1)
        self.assertEqual((chunks[0].kind, chunks[0].heading_path), ("scope", "process_flags > processes"))
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01", "XYZ-ABS-02"])

    def test_ids_named_in_values_are_linked(self):
        chunks, _ = oy.parse(self.src("navigation.yaml", NAV, "reference"), self.ctx)
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01"])

    def test_json_and_empty_files(self):
        chunks, _ = oy.parse(self.src("ref.json", '{"links": [{"id": "L-1", "title": "XYZ-ABS-02"}]}', "reference"),
                             self.ctx)
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-02"])
        self.assertEqual(oy.parse(self.src("empty.yaml", "# nothing\n", "reference"), self.ctx), ([], []))


if __name__ == "__main__":
    unittest.main()
