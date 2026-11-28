"""rag.parsers.guide_pdf: outline reading, topic cutting, rejoining, page citations and catalog links."""
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import SourceFile  # noqa: E402
from rag.context import GuideMeta, ParseContext  # noqa: E402
from rag.parsers import guide_pdf as g  # noqa: E402
from rag.parsers.page_map import build_page_map  # noqa: E402

FILE = "faxyz_26d_implementing-things.pdf"
HEAD = "Oracle Fusion Cloud\nImplementing Things"
BODIES = {
    1: "Absence Plans\nAbsence plans define how time\nis accrued.\nAccrual Rules\nAccrual rules set the rate.",
    2: "More accrual detail on page 2.",
    3: "More accrual detail on page 3.",
    4: "Carryover\nCarryover moves balances.",
}


def pages():
    front = ["Title and Copyright Information\nCopyright text", "Contents\nAbsence Plans ... 1"]
    return front + [f"{HEAD}\n{BODIES.get(n, f'Filler text {n}.')}\n{n}" for n in range(1, 11)]


OUTLINE = [g.OutlineItem(0, "Title and Copyright Information", 1), g.OutlineItem(1, "Copyright", 1),
           g.OutlineItem(0, "Absence Plans", 3), g.OutlineItem(1, "Accrual Rules", 3), g.OutlineItem(1, "Carryover", 6)]


def ctx(tmp):
    return ParseContext("public", Path(tmp), known_ids={"XYZ-ABS-01"}, l3_pages={FILE: [(2, "XYZ-ABS-01")]})


SRC = SourceFile("public", Path(FILE), f"pdf/{FILE}", "sha", "guide_pdf", "guide_topic")
META = GuideMeta("faxyz", "Implementing Things", "G00000-01", "26D", "https://docs.oracle.com/xyz.pdf")


class Outline(unittest.TestCase):
    def test_read_outline_levels_and_one_based_pages(self):
        w = PdfWriter()
        for _ in range(4):
            w.add_blank_page(width=200, height=200)
        ch = w.add_outline_item("Chapter 1", 1)
        w.add_outline_item("Topic A", 2, parent=ch)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "o.pdf"
            with path.open("wb") as f:
                w.write(f)
            items = g.read_outline(PdfReader(str(path)))
        self.assertEqual(items, [g.OutlineItem(0, "Chapter 1", 2), g.OutlineItem(1, "Topic A", 3)])

    def test_front_matter_and_its_children_are_dropped(self):
        self.assertEqual([i.title for i in g.drop_front_matter(OUTLINE)],
                         ["Absence Plans", "Accrual Rules", "Carryover"])


class Topics(unittest.TestCase):
    def setUp(self):
        texts = pages()
        commons = g.common_lines(texts)
        self.clean = [g.clean_page(t, commons) for t in texts]
        self.topics = g.topic_texts(g.drop_front_matter(OUTLINE), self.clean)

    def test_each_topic_holds_only_its_own_text(self):
        plans, rules, carry = self.topics
        self.assertEqual(plans.path, "Absence Plans")
        self.assertEqual(g.rejoin(plans.text), "Absence plans define how time is accrued.")
        self.assertEqual((plans.start, plans.end), (3, 3))
        self.assertEqual(rules.path, "Absence Plans > Accrual Rules")
        self.assertIn("Accrual rules set the rate.", rules.text)
        self.assertIn("page 3", rules.text)
        self.assertNotIn("Carryover", rules.text)
        self.assertEqual((rules.start, rules.end), (3, 5))
        self.assertTrue(g.rejoin(carry.text).startswith("Carryover moves balances."))
        self.assertEqual((carry.start, carry.end), (6, 12))

    def test_missing_title_falls_back_to_the_page_and_is_flagged(self):
        topics = g.topic_texts([g.OutlineItem(0, "Not On The Page", 3), g.OutlineItem(0, "Carryover", 6)], self.clean)
        self.assertEqual(topics[0].flags, ["start:page"])
        self.assertEqual((topics[0].start, topics[0].end), (3, 5))

    def test_rejoin_lines_keeps_lists_and_sentences(self):
        self.assertEqual(g.rejoin("Define the\nplan.\n\u2022 First\n\u2022 Second\nNext line"),
                         "Define the plan.\n\u2022 First\n\u2022 Second Next line")
        self.assertEqual(g.rejoin("accru-\nal rules."), "accrual rules.")

    def test_page_windows(self):
        w = g.page_windows(["a", "b", "c", "d"], size=3)
        self.assertEqual([(t.path, t.start, t.end, t.flags) for t in w],
                         [("Pages 1-3", 1, 3, ["structure:pages"]), ("Pages 4-4", 4, 4, ["structure:pages"])])


class Chunks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_chunks_cite_printed_pages_and_link_l3_by_page(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), OUTLINE, texts, build_page_map(texts), META)
        first = chunks[0]
        self.assertTrue(first.heading_path.startswith("Implementing Things > Absence Plans"))
        self.assertEqual((first.guide, first.part_no, first.release), ("faxyz", "G00000-01", "26D"))
        self.assertIn("XYZ-ABS-01", first.item_ids)
        self.assertTrue(first.printed_pages.startswith("1"))
        self.assertTrue(all("Oracle Fusion Cloud" not in c.text for c in chunks))

    def test_page_map_failure_is_flagged_not_guessed(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), OUTLINE, texts, [None] * len(texts), META)
        self.assertTrue(all(c.printed_pages == "" and "page_map:failed" in c.flags for c in chunks))
        self.assertTrue(all("XYZ-ABS-01" not in c.item_ids for c in chunks))

    def test_no_outline_uses_page_windows(self):
        texts = pages()
        chunks = g.build_chunks(SRC, ctx(self.tmp.name), [], texts, build_page_map(texts), META)
        self.assertTrue(chunks and all("structure:pages" in c.flags for c in chunks))

    def test_guide_meta_falls_back_to_the_file_name(self):
        meta = g.guide_meta("faabc_26c_using-widgets.pdf", ctx(self.tmp.name), ["Part G12345-02 text"])
        self.assertEqual(meta, GuideMeta("faabc", "Using widgets", "G12345-02", "26C", ""))


if __name__ == "__main__":
    unittest.main()
