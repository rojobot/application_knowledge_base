"""extract_guide_section: printed-to-PDF page mapping, bounds and cleaning (synthetic pages, no PDFs)."""
import sys
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "generator"))

import extract_guide_section as x  # noqa: E402


def make_pages(front=5, body=40, footer=True):
    """front-matter pages with no number, then body pages numbered 1.. at the bottom (or top)."""
    pages = [f"Title or contents page {i}\nsome text" for i in range(front)]
    for n in range(1, body + 1):
        head = "Oracle Fusion Cloud\nUsing Things\nChapter 1"
        body_text = f"Section text on printed page {n}\nmore text"
        pages.append(f"{head}\n{body_text}\n{n}" if footer else f"{n}\n{head}\n{body_text}")
    return pages


class PageMap(unittest.TestCase):
    def test_offset_is_found_and_front_matter_is_unmapped(self):
        texts = make_pages()
        printed = x.build_page_map(texts)
        self.assertEqual(printed[5], 1)
        self.assertEqual(printed[44], 40)
        self.assertIsNone(printed[0])

    def test_number_at_top_of_page_also_works(self):
        printed = x.build_page_map(make_pages(footer=False))
        self.assertEqual(printed[10], 6)

    def test_one_misread_number_is_ignored(self):
        texts = make_pages()
        texts[20] = texts[20].rsplit("\n", 1)[0] + "\n7"
        printed = x.build_page_map(texts)
        self.assertIsNone(printed[20])            # the bad number is not trusted
        self.assertEqual(printed[19], 15)         # neighbours are unaffected
        self.assertEqual(printed[21], 17)
        self.assertEqual(x.pdf_index_for(printed, 16), (20, True))   # and the page is estimated

    def test_page_without_number_gets_none_but_neighbours_hold(self):
        texts = make_pages()
        texts[20] = texts[20].rsplit("\n", 1)[0]
        printed = x.build_page_map(texts)
        self.assertIsNone(printed[20])
        self.assertEqual(printed[21], 17)

    def test_index_lookup_exact_and_estimated(self):
        printed = x.build_page_map(make_pages())
        idx, est = x.pdf_index_for(printed, 12)
        self.assertEqual((idx, est), (16, False))
        printed[16] = None
        idx, est = x.pdf_index_for(printed, 12)
        self.assertEqual((idx, est), (16, True))
        self.assertEqual(x.pdf_index_for(printed, 5000)[0], None)


class Cleaning(unittest.TestCase):
    def test_running_headers_and_page_numbers_removed_body_kept(self):
        texts = make_pages()
        commons = x.common_lines(texts)
        self.assertIn("Oracle Fusion Cloud", commons)
        cleaned = x.clean_page(texts[10], commons)
        self.assertNotIn("Oracle Fusion Cloud", cleaned)
        self.assertIn("Section text on printed page 6", cleaned)
        self.assertNotRegex(cleaned.splitlines()[-1], r"^\d+$")

    def test_numbers_inside_the_body_are_kept(self):
        texts = make_pages()
        texts[10] = texts[10].replace("more text", "1. First step\n2\n3. Third")
        cleaned = x.clean_page(texts[10], x.common_lines(texts))
        self.assertIn("1. First step", cleaned)
        self.assertIn("\n2\n", "\n" + cleaned + "\n")


class Bounds(unittest.TestCase):
    ROWS = [
        {"id": "A-01", "page": 10, "file": "g.pdf", "area": "A", "name": "one"},
        {"id": "A-02", "page": 14, "file": "g.pdf", "area": "A", "name": "two"},
        {"id": "A-03", "page": 14, "file": "g.pdf", "area": "A", "name": "same page"},
        {"id": "B-01", "page": 3, "file": "other.pdf", "area": "B", "name": "other doc"},
        {"id": "B-02", "page": 1, "file": "other.pdf", "area": "B", "name": "backwards"},
    ]

    def test_end_is_next_l3_in_same_document(self):
        self.assertEqual(x.bounds(self.ROWS, "A-01")[:2], (10, 14))

    def test_same_page_start_gives_single_page(self):
        self.assertEqual(x.bounds(self.ROWS, "A-02")[:2], (14, 14))

    def test_other_document_does_not_bound(self):
        start, end, warns = x.bounds(self.ROWS, "A-03")
        self.assertEqual((start, end), (14, None))
        self.assertTrue(any("no later L3" in w for w in warns))

    def test_earlier_page_later_in_the_catalog_does_not_truncate(self):
        start, end, warns = x.bounds(self.ROWS, "B-01")
        self.assertEqual((start, end), (3, None))
        self.assertTrue(any("no later L3" in w for w in warns))

    def test_next_bound_is_the_next_higher_page(self):
        rows = [
            {"id": "T-01", "page": 10, "file": "g.pdf", "area": "T", "name": "a"},
            {"id": "T-02", "page": 40, "file": "g.pdf", "area": "T", "name": "c"},
            {"id": "T-03", "page": 20, "file": "g.pdf", "area": "T", "name": "b"},
        ]
        self.assertEqual(x.bounds(rows, "T-01")[:2], (10, 20))
        self.assertEqual(x.bounds(rows, "T-03")[:2], (20, 40))

    def test_missing_page_is_an_error(self):
        rows = [{"id": "Z-01", "page": None, "file": "g.pdf", "area": "Z", "name": "n"}]
        with self.assertRaises(ValueError):
            x.bounds(rows, "Z-01")


class SourceFile(unittest.TestCase):
    def test_doc_key_selects_ref_file_else_guide_file(self):
        cat = {"guide": {"source_file": "main.pdf"},
               "refs": {"using": {"file": "using.pdf"}, "nofile": {"title": "t"}}}
        self.assertEqual(x.source_file_for(cat, {"id": "A"}, {"id": "A-1"}), "main.pdf")
        self.assertEqual(x.source_file_for(cat, {"id": "A", "doc": "using"}, {"id": "A-1"}), "using.pdf")
        self.assertEqual(x.source_file_for(cat, {"id": "A", "doc": "using"}, {"id": "A-1", "doc": "nofile"}),
                         "main.pdf")


if __name__ == "__main__":
    unittest.main()
