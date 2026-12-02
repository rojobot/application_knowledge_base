"""rag.chunk and rag.parsers.common: chunk records, IDs, token budget, split, merge, finalise."""
import sys
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import Chunk, SourceFile  # noqa: E402
from rag.parsers import common  # noqa: E402

SRC = SourceFile("public", Path("x.md"), "docs/x.md", "abc", "markdown", "reference")


class ChunkRecord(unittest.TestCase):
    def test_header_carries_heading_guide_part_and_pages(self):
        c = Chunk("a#b", "public", "guide_topic", "pdf/a.pdf", "s", "Body",
                  heading_path="ABS > Absence Plans > Accrual Rules", guide="faiam", part_no="G34709-01",
                  printed_pages="47-49")
        self.assertEqual(c.header(), "ABS > Absence Plans > Accrual Rules (faiam G34709-01, p.47-49)")
        self.assertEqual(c.embed_text(), "ABS > Absence Plans > Accrual Rules (faiam G34709-01, p.47-49)\n\nBody")

    def test_header_without_citation_is_the_heading(self):
        c = Chunk("a", "private", "answer", "data/a.md", "s", "Body", heading_path="answers > Q1")
        self.assertEqual(c.header(), "answers > Q1")

    def test_unknown_index_or_kind_is_refused(self):
        with self.assertRaises(ValueError):
            Chunk("a", "shared", "answer", "p", "s", "t")
        with self.assertRaises(ValueError):
            Chunk("a", "public", "essay", "p", "s", "t")

    def test_gitignore_keeps_indexes_out_of_git(self):
        lines = (LOCAL.parent / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("/data/index/", [ln.strip() for ln in lines])


class Ids(unittest.TestCase):
    def test_only_known_ids_in_order_of_first_mention(self):
        known = {"ABS-PLN-01", "ABS-PLN-01/S02", "ATN-EAM"}
        text = "See ABS-PLN-01/S02 then ATN-EAM and ABS-PLN-01; ignore G34709-01 and ABS-PLN-01 again"
        self.assertEqual(common.ids_in_text(text, known), ["ABS-PLN-01/S02", "ATN-EAM", "ABS-PLN-01"])

    def test_step_ids_with_a_letter_suffix_are_whole_refs(self):
        # c2c.yaml has a step S02a; it must match as one step ID, not fall back to its process ID
        self.assertEqual(common.ITEM_REF.findall("at C2C-ABC-01/S02a and C2C-ABC-01/S02"),
                         ["C2C-ABC-01/S02a", "C2C-ABC-01/S02"])

    def test_placeholder_and_file_code(self):
        self.assertTrue(common.is_placeholder("  Steps are to be  completed. "))
        self.assertTrue(common.is_placeholder("\n"))
        self.assertFalse(common.is_placeholder("Define the plan."))
        self.assertEqual(common.file_code("faiam_implementing-absence-management.pdf"), "faiam")


class Budget(unittest.TestCase):
    def test_short_text_is_one_piece(self):
        self.assertEqual(common.split_text("a b c", 10), ["a b c"])

    def test_split_at_paragraphs_within_budget(self):
        paras = [" ".join(["w"] * 50) for _ in range(4)]
        pieces = common.split_text("\n\n".join(paras), 140)
        self.assertEqual(len(pieces), 2)
        self.assertTrue(all(common.approx_tokens(p) <= 140 for p in pieces))

    def test_one_huge_paragraph_is_split_by_words(self):
        pieces = common.split_text(" ".join(["w"] * 1000), 130)
        self.assertTrue(all(common.approx_tokens(p) <= 130 for p in pieces))
        self.assertEqual(sum(len(p.split()) for p in pieces), 1000)


class Merge(unittest.TestCase):
    def test_small_siblings_merge_under_their_parent(self):
        parts = [common.Part("G > A", "alpha text", ["X-1"], printed=(1, 1)),
                 common.Part("G > B", "beta text", ["X-2"], printed=(2, 3))]
        out = common.merge_small(parts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].heading, "G")
        self.assertEqual(out[0].text, "A\nalpha text\n\nB\nbeta text")
        self.assertEqual(out[0].item_ids, ["X-1", "X-2"])
        self.assertEqual(out[0].printed, (1, 3))

    def test_parent_followed_by_child_keeps_parent_heading(self):
        out = common.merge_small([common.Part("G > A", "intro"), common.Part("G > A > B", "child")])
        self.assertEqual([(p.heading, p.text) for p in out], [("G > A", "intro\n\nB\nchild")])

    def test_large_parts_stay_apart(self):
        big = " ".join(["w"] * 200)
        self.assertEqual(len(common.merge_small([common.Part("G > A", big), common.Part("G > B", big)])), 2)

    def test_unrelated_parts_stay_apart(self):
        self.assertEqual(len(common.merge_small([common.Part("G > A", "x"), common.Part("H > B", "y")])), 2)


class Finalise(unittest.TestCase):
    def test_ids_are_unique_and_placeholders_dropped(self):
        parts = [common.Part("x > Same", "one"), common.Part("x > Same", "two"),
                 common.Part("x > Gap", "Steps are to be completed.")]
        chunks = common.finalise(parts, SRC)
        self.assertEqual([c.id for c in chunks], [f"docs/x.md#{common.locator('x > Same')}",
                                                 f"docs/x.md#{common.locator('x > Same')}-2"])
        self.assertTrue(all(c.kind == "reference" and c.index == "public" for c in chunks))

    def test_siblings_with_a_long_shared_prefix_get_distinct_stable_ids(self):
        prefix = "Configure the very long shared topic name " * 3
        a, b, c = (common.Part(f"g > {prefix}{t}", f"text {t}") for t in ("alpha", "beta", "gamma"))
        two = [x.id for x in common.finalise([a, b], SRC)]
        three = [x.id for x in common.finalise([a, c, b], SRC)]
        self.assertEqual(len(set(two)), 2)
        self.assertEqual([two[0], two[1]], [three[0], three[2]])  # inserting a topic renumbers nobody
        self.assertEqual(len(set(three)), 3)

    def test_split_pieces_are_flagged(self):
        chunks = common.finalise([common.Part("x > Long", " ".join(["w"] * 1000))], SRC)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0].flags, [f"split:1/{len(chunks)}"])

    def test_pages_are_formatted(self):
        c = common.finalise([common.Part("x", "t", printed=(4, 4), pdf=(10, 12))], SRC)[0]
        self.assertEqual((c.printed_pages, c.pdf_pages), ("4", "10-12"))


if __name__ == "__main__":
    unittest.main()
