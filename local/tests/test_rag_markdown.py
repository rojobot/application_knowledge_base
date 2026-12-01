"""rag.parsers.markdown and artifacts: heading sections, generated-text de-duplication, artifact links."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.chunk import Artifact, SourceFile  # noqa: E402
from rag.context import ParseContext, build_context  # noqa: E402
from rag.parsers.common import Part  # noqa: E402
from rag.parsers import artifacts, markdown  # noqa: E402
from rag_fixtures import CATALOG  # noqa: E402

SOP = """# XYZ standard operating procedures

## HR Application Administrator

<a id="role-hr_app_admin"></a>

### XYZ-ABS-01 Define accrual rules

1. S01 Accruals are needed
2. S02 Define the accrual rule
3. S03 Carry over?

### XYZ-ABS-02 Review balances

Steps are to be completed.
"""

REVIEW = """# XYZ review

### XYZ-ABS-01 Define accrual rules

Finding: the union agreement caps carryover at five days.

```text
# not a heading
```
"""


FENCED = """# Notes

### XYZ-ABS-01 Real heading

Body text.

```text
# XYZ-ABS-02
```
"""


class Sections(unittest.TestCase):
    def test_heading_paths_anchors_fences_and_placeholders(self):
        parts = markdown.sections(SOP, "x_sop")
        self.assertEqual([p.heading for p in parts],
                         ["x_sop > XYZ standard operating procedures > HR Application Administrator > "
                          "XYZ-ABS-01 Define accrual rules"])
        self.assertTrue(parts[0].text.startswith("1. S01"))
        review = markdown.sections(REVIEW, "x_review")
        self.assertIn("# not a heading", review[0].text)
        self.assertEqual(len(review), 1)


class IsRepeat(unittest.TestCase):
    REF = "apple berry cherry damson elder fig grape hazel iris jade".split()

    def ctx(self):
        return ParseContext("public", Path("."), known_ids={"A-1", "B-2"},
                            catalog_words={"A-1": set(self.REF[:5]), "B-2": set(self.REF[5:])})

    def part(self, text, ids):
        return Part("h", text, ids)

    def test_ninety_percent_is_a_repeat_and_eighty_five_is_not(self):
        c = self.ctx()
        nine = " ".join(self.REF[:9] + ["zebra"])   # 9 of 10 words are catalog words
        self.assertTrue(markdown.is_repeat(self.part(nine, ["A-1", "B-2"]), c))
        seventeen = " ".join((self.REF * 2)[:17] + ["x1y", "x2y", "x3y"])   # 17 of 20
        self.assertFalse(markdown.is_repeat(self.part(seventeen, ["A-1", "B-2"]), c))

    def test_reference_set_is_the_union_of_the_items_catalog_words(self):
        c = self.ctx()
        text = "apple jade iris berry"
        self.assertTrue(markdown.is_repeat(self.part(text, ["A-1", "B-2"]), c))
        self.assertFalse(markdown.is_repeat(self.part(text, ["A-1"]), c))

    def test_numbers_only_section_is_not_a_repeat(self):
        self.assertFalse(markdown.is_repeat(self.part("12 345 S01 S02 6.5", ["A-1"]), self.ctx()))

    def test_section_without_item_ids_is_not_a_repeat(self):
        self.assertFalse(markdown.is_repeat(self.part("apple berry cherry", []), self.ctx()))


class Generated(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base / "catalog").mkdir()
        (base / "catalog" / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        self.ctx = build_context("public", base / "catalog", base / "cache")
        self.base = base

    def tearDown(self):
        self.tmp.cleanup()

    def src(self, rel, text, parser="generated_md", kind="generated_section"):
        p = self.base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return SourceFile("public", p, rel, "s", parser, kind)

    def test_sop_that_repeats_the_catalog_is_linked_not_embedded(self):
        chunks, arts = markdown.parse_generated(self.src("output/by_application/X/XYZ/XYZ_sop.md", SOP), self.ctx)
        self.assertEqual(chunks, [])
        self.assertEqual({a.item_id for a in arts}, {"XYZ", "XYZ-ABS-01", "XYZ-ABS-02"})
        self.assertTrue(all(a.kind == "md" for a in arts))

    def test_review_with_new_text_is_embedded(self):
        chunks, arts = markdown.parse_generated(self.src("output/by_application/X/XYZ/XYZ_review.md", REVIEW),
                                                self.ctx)
        self.assertEqual(len(chunks), 1)
        self.assertEqual((chunks[0].kind, chunks[0].item_ids), ("generated_section", ["XYZ-ABS-01"]))
        self.assertIn("union agreement", chunks[0].text)
        self.assertIn(Artifact("XYZ-ABS-01", "output/by_application/X/XYZ/XYZ_review.md", "md"), arts)

    def test_plain_markdown_is_embedded_with_ids(self):
        chunks, arts = markdown.parse(self.src("docs/notes.md", REVIEW, "markdown", "reference"), self.ctx)
        self.assertEqual((len(chunks), arts), (1, []))
        self.assertEqual(chunks[0].item_ids, ["XYZ-ABS-01"])

    def test_heading_inside_a_code_fence_creates_no_artifact_link(self):
        text = FENCED
        _, arts = markdown.parse_generated(self.src("output/notes.md", text), self.ctx)
        self.assertEqual({a.item_id for a in arts}, {"XYZ-ABS-01"})

    def test_path_ids_ignore_lowercase_longer_tokens_and_paths_without_ids(self):
        known = {"XYZ-ABS-01"}
        self.assertEqual(artifacts.item_ids_for_path("output/xyz-abs-01.bpmn", known), [])
        self.assertEqual(artifacts.item_ids_for_path("output/XYZ-ABS-010.bpmn", known), [])
        self.assertEqual(artifacts.item_ids_for_path("output/notes.txt", known), [])

    def test_artifact_ids_come_from_the_path(self):
        self.assertEqual(artifacts.item_ids_for_path("output/bpmn/XYZ-ABS-01.bpmn", self.ctx.known_ids),
                         ["XYZ-ABS-01"])
        chunks, arts = artifacts.parse(self.src("output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "x",
                                                "artifact", "artifact"), self.ctx)
        self.assertEqual((chunks, arts),
                         ([], [Artifact("XYZ", "output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "xlsx")]))


if __name__ == "__main__":
    unittest.main()
