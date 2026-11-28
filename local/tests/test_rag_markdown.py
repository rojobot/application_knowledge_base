"""rag.parsers.markdown and artifacts: heading sections, generated-text de-duplication, artifact links."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.chunk import Artifact, SourceFile  # noqa: E402
from rag.context import build_context  # noqa: E402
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

    def test_artifact_ids_come_from_the_path(self):
        self.assertEqual(artifacts.item_ids_for_path("output/bpmn/XYZ-ABS-01.bpmn", self.ctx.known_ids),
                         ["XYZ-ABS-01"])
        chunks, arts = artifacts.parse(self.src("output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "x",
                                                "artifact", "artifact"), self.ctx)
        self.assertEqual((chunks, arts),
                         ([], [Artifact("XYZ", "output/by_application/X/XYZ/AMO_XYZ_fit_gap.xlsx", "xlsx")]))


if __name__ == "__main__":
    unittest.main()
