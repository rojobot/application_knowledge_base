"""rag.parsers.guide_pdf: outline reading, topic cutting, rejoining, page citations and catalog links."""
import re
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


BIG_OUTLINE = [g.OutlineItem(0, "Absence Plans", 3), g.OutlineItem(1, "Accrual Rules", 4),
               g.OutlineItem(1, "Carryover", 6)]


def words(tag, n=130):
    return "\n".join(" ".join(f"{tag}{i}" for i in range(k, k + 10)) for k in range(0, n, 10))


def big_pages():
    """Like pages(), but each topic's first page is long enough that no topic is merged into its neighbour."""
    bodies = {1: f"Absence Plans\n{words('plans')}", 2: f"Accrual Rules\n{words('rules')}",
              4: f"Carryover\n{words('carry')}"}
    front = ["Title and Copyright Information\nCopyright text", "Contents\nAbsence Plans ... 1"]
    return front + [f"{HEAD}\n{bodies.get(n, f'Filler text {n}.')}\n{n}" for n in range(1, 11)]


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


    def test_front_matter_is_matched_exactly_not_by_prefix(self):
        items = [g.OutlineItem(0, "  PREFACE. ", 1), g.OutlineItem(1, "Audience", 1),
                 g.OutlineItem(0, "Preface Rules for Accruals", 2), g.OutlineItem(1, "Contents Mapping", 2),
                 g.OutlineItem(0, "Get Help", 3)]
        self.assertEqual([i.title for i in g.drop_front_matter(items)],
                         ["Preface Rules for Accruals", "Contents Mapping"])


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
        # Oracle guides are ragged-right: a hyphen at a line end is usually a real hyphen, so keep it
        self.assertEqual(g.rejoin("accru-\nal rules."), "accru-al rules.")
        self.assertEqual(g.rejoin("Use self-\nservice pages."), "Use self-service pages.")

    def test_same_page_next_title_not_found_sets_both_flags(self):
        # pins current behaviour: neither title is on the shared page, so the start and the end are both flagged
        topics = g.topic_texts([g.OutlineItem(0, "Missing A", 3), g.OutlineItem(0, "Missing B", 3)], self.clean)
        self.assertEqual(topics[0].flags, ["start:page", "end:page"])
        self.assertEqual((topics[0].start, topics[0].end), (3, 3))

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
        self.assertTrue(all("Oracle Fusion Cloud" not in c.text for c in chunks))

    def test_root_bookmark_equal_to_the_title_is_not_doubled(self):
        texts = big_pages()
        for root in ("Implementing Things", " implementing  THINGS "):
            outline = [g.OutlineItem(0, root, 3), g.OutlineItem(1, "Accrual Rules", 4)]
            chunks = g.build_chunks(SRC, ctx(self.tmp.name), outline, texts, build_page_map(texts), META)
            self.assertTrue(chunks)
            for c in chunks:
                self.assertEqual(c.heading_path.lower().count("implementing"), 1, c.heading_path)

    def test_exact_printed_pages_pdf_pages_and_l3_links_per_chunk(self):
        texts = big_pages()
        cx = ParseContext("public", Path(self.tmp.name), known_ids={"XYZ-ABS-01", "XYZ-ABS-02"},
                          l3_pages={FILE: [(2, "XYZ-ABS-01"), (8, "XYZ-ABS-02")]})
        chunks = g.build_chunks(SRC, cx, BIG_OUTLINE, texts, build_page_map(texts), META)
        by_leaf = {c.heading_path.rsplit(" > ", 1)[-1]: c for c in chunks}
        self.assertEqual(sorted(by_leaf), ["Absence Plans", "Accrual Rules", "Carryover"])
        plans, rules, carry = by_leaf["Absence Plans"], by_leaf["Accrual Rules"], by_leaf["Carryover"]
        self.assertEqual((plans.printed_pages, plans.pdf_pages), ("1", "3"))
        self.assertEqual((rules.printed_pages, rules.pdf_pages), ("2-3", "4-5"))
        self.assertEqual((carry.printed_pages, carry.pdf_pages), ("4-10", "6-12"))
        self.assertEqual(rules.item_ids, ["XYZ-ABS-01"])   # printed page 2 is inside 2-3
        self.assertEqual(plans.item_ids, [])               # page 2 is outside 1-1; page 8 is outside too
        self.assertEqual(carry.item_ids, ["XYZ-ABS-02"])   # page 8 is inside 4-10, page 2 is outside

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


def text_pdf(path, pages, outline):
    """Write a real PDF with extractable text (Helvetica, no extra dependency) and an outline.

    pages: list of line lists. outline: (title, 1-based page, parent index or None) in order.
    """
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    w = PdfWriter()
    font = w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
    for lines in pages:
        page = w.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        body = "BT /F1 10 Tf 12 TL 40 750 Td " + " T* ".join(f"({ln}) Tj" for ln in lines) + " ET"
        stream = DecodedStreamObject()
        stream.set_data(body.encode("latin-1"))
        page[NameObject("/Contents")] = w._add_object(stream)
    refs = []
    for title, number, parent in outline:
        refs.append(w.add_outline_item(title, number - 1, parent=None if parent is None else refs[parent]))
    with Path(path).open("wb") as f:
        w.write(f)


def e2e_pages():
    """8 pages: an unnumbered front page, then printed pages 1-7. Every page has the running header."""
    head = "Oracle Fusion Cloud Implementing Things"
    starts = {2: ("Chapter One", "chone"), 3: ("Topic Alpha", "alpha"), 5: ("Topic Beta", "beta"),
              6: ("Chapter Two", "chtwo")}
    pages = [[head, "Title and Copyright Information", "Copyright text."]]
    for n in range(2, 9):
        title, tag = starts.get(n, (None, None))
        body = ([title] + words(tag).split("\n")) if title else [f"Filler sentence {n}."]
        pages.append([head] + body + [str(n - 1)])
    return pages


E2E_OUTLINE = [("Title and Copyright Information", 1, None), ("Copyright", 1, 0), ("Chapter One", 2, None),
               ("Topic Alpha", 3, 2), ("Topic Beta", 5, 2), ("Chapter Two", 6, None)]


class EndToEnd(unittest.TestCase):
    """A real PDF with text and bookmarks, parsed through the registry entries."""

    def setUp(self):
        from rag.parsers.registry import PARSERS
        self.parsers = PARSERS
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / FILE
        text_pdf(self.path, e2e_pages(), E2E_OUTLINE)
        self.cache = Path(self.tmp.name) / "cache"

    def tearDown(self):
        self.tmp.cleanup()

    def cx(self, **kw):
        return ParseContext("public", self.cache, known_ids={"XYZ-ABS-01"}, l3_pages={FILE: [(2, "XYZ-ABS-01")]},
                            guides={FILE: META}, **kw)

    def test_guide_pdf_topics_pages_header_and_no_loss_or_duplication(self):
        src = SourceFile("public", self.path, f"pdf/{FILE}", "e2e1", "guide_pdf", "guide_topic")
        chunks, artifacts = self.parsers["guide_pdf"](src, self.cx())
        self.assertEqual(artifacts, [])
        got = {c.heading_path: (c.printed_pages, c.pdf_pages) for c in chunks}
        self.assertEqual(got, {
            "Implementing Things > Chapter One": ("1", "2"),
            "Implementing Things > Chapter One > Topic Alpha": ("2-3", "3-4"),
            "Implementing Things > Chapter One > Topic Beta": ("4", "5"),
            "Implementing Things > Chapter Two": ("5-7", "6-8")})
        self.assertTrue(all("Oracle Fusion Cloud" not in c.text for c in chunks))
        # the front matter is dropped; every other word of every topic appears in exactly one chunk
        self.assertTrue(all("Copyright text" not in c.text for c in chunks))
        joined = "\n".join(c.text for c in chunks)
        for tag in ("chone", "alpha", "beta", "chtwo"):
            owners = [c for c in chunks if re.search(rf"(?<!\w){tag}0(?!\w)", c.text)]
            self.assertEqual(len(owners), 1, tag)
            for i in range(130):
                self.assertEqual(len(re.findall(rf"\b{tag}{i}\b", joined)), 1, f"{tag}{i}")
        alpha = next(c for c in chunks if c.heading_path.endswith("Topic Alpha"))
        self.assertNotIn("Topic Beta", alpha.text)
        self.assertNotIn("beta0", alpha.text)
        self.assertEqual(alpha.item_ids, ["XYZ-ABS-01"])  # printed page 2 is inside 2-3

    def test_upload_pdf_chunks_by_page_window_without_catalog_links(self):
        src = SourceFile("private", self.path, f"data/uploaded/{FILE}", "e2e2", "upload_pdf", "upload")
        chunks, _ = self.parsers["upload_pdf"](src, self.cx())
        self.assertTrue(chunks)
        stem = Path(FILE).stem
        self.assertTrue(all(c.heading_path.startswith(stem) for c in chunks))
        self.assertTrue(all(c.printed_pages == "" for c in chunks))
        self.assertTrue(all(c.item_ids == [] for c in chunks))  # no catalog links by page
        self.assertTrue(all("structure:pages" in c.flags for c in chunks))
        self.assertTrue(all((c.guide, c.part_no, c.release, c.url) == ("", "", "", "") for c in chunks))
        self.assertTrue(all(c.pdf_pages for c in chunks))


if __name__ == "__main__":
    unittest.main()
