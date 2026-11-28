"""Private index: answer workbooks, DOCX uploads, source selection and strict separation from the public index."""
import sys
import tempfile
import unittest
from pathlib import Path

import docx
from openpyxl import Workbook

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_ingest, sources  # noqa: E402
from rag.chunk import SourceFile  # noqa: E402
from rag.context import ParseContext  # noqa: E402
from rag.parsers import private  # noqa: E402
from rag.store import Store, StoreError  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


def make_xlsx(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    ws.append(["question_id", "answer"])
    ws.append(["XYZ-ABS-01", "We accrue monthly."])
    ws.append([None, None])
    ws.append(["XYZ-ABS-02", "Balances are reviewed yearly."])
    wb.save(path)


def make_docx(path):
    d = docx.Document()
    d.add_heading("Leave policy", level=1)
    d.add_paragraph("Staff accrue leave under XYZ-ABS-01.")
    d.add_heading("Carryover", level=2)
    d.add_paragraph("Five days carry over.")
    d.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.data = self.base / "data"
        col = self.data / "collected"
        for sub in ("catalog", "answers", "facts", "questionnaires", "reviews"):
            (col / sub).mkdir(parents=True)
        (self.data / "uploaded").mkdir()
        (col / "catalog" / "xyz.yaml").write_text(CATALOG, encoding="utf-8")
        (col / "answers" / "a.md").write_text("## XYZ-ABS-01 answer\n\nWe accrue monthly.\n", encoding="utf-8")
        make_xlsx(col / "answers" / "w.xlsx")
        (col / "facts" / "f.yaml").write_text("facts:\n  - id: F-1\n    text: Union rules apply to XYZ-ABS-01\n",
                                              encoding="utf-8")
        (col / "questionnaires" / "q.yaml").write_text("questions: []\n", encoding="utf-8")
        (col / "questionnaires" / "q_business.md").write_text("# Q\n\nRendered edition text.\n", encoding="utf-8")
        make_docx(self.data / "uploaded" / "note.docx")
        (self.data / "uploaded" / ".gitkeep").write_text("", encoding="utf-8")
        self.root = self.base / "index"
        self.ctx = ParseContext("private", self.base / "cache", known_ids={"XYZ-ABS-01", "XYZ-ABS-02"})

    def tearDown(self):
        self.tmp.cleanup()


class Parsers(Base):
    def test_xlsx_one_chunk_per_row_with_question_ids(self):
        p = self.data / "collected" / "answers" / "w.xlsx"
        chunks, _ = private.parse_xlsx(SourceFile("private", p, "data/collected/answers/w.xlsx", "s", "xlsx",
                                                  "answer"), self.ctx)
        self.assertEqual([c.item_ids for c in chunks], [["XYZ-ABS-01"], ["XYZ-ABS-02"]])
        self.assertEqual(chunks[0].text, "question_id: XYZ-ABS-01\nanswer: We accrue monthly.")
        self.assertEqual(chunks[0].heading_path, "w > Answers > row 2")

    def test_docx_headings_become_sections(self):
        self.assertEqual(private.docx_to_markdown(self.data / "uploaded" / "note.docx").splitlines()[:2],
                         ["# Leave policy", "Staff accrue leave under XYZ-ABS-01."])
        p = self.data / "uploaded" / "note.docx"
        chunks, _ = private.parse_docx(SourceFile("private", p, "data/uploaded/note.docx", "s", "docx", "upload"),
                                       self.ctx)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].kind, "upload")
        self.assertIn("XYZ-ABS-01", chunks[0].item_ids)
        self.assertIn("Five days carry over.", chunks[0].text)


class Selection(Base):
    def test_private_sources_skip_tracked_question_yaml_and_unknown_files(self):
        got = {(s.rel, s.parser, s.kind) for s in sources.private_sources(self.data)}
        self.assertEqual(got, {
            ("data/collected/answers/a.md", "markdown", "answer"),
            ("data/collected/answers/w.xlsx", "xlsx", "answer"),
            ("data/collected/facts/f.yaml", "yaml", "fact"),
            ("data/collected/questionnaires/q_business.md", "markdown", "questionnaire"),
            ("data/uploaded/note.docx", "docx", "upload"),
        })
        self.assertTrue(all(s.index == "private" for s in sources.private_sources(self.data)))

    def test_export_manifest_in_data_is_refused(self):
        (self.data / "collected" / "answers" / "manifest.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(sources.SourceError):
            sources.private_sources(self.data)


class Separation(Base):
    def test_both_indexes_end_to_end_stay_apart(self):
        cfg = fake_config(self.base / "config.yaml")
        export = write_export(self.base / "export", {"catalog/xyz.yaml": CATALOG})
        common = ["--config", str(cfg), "--index-root", str(self.root), "--data-root", str(self.data)]
        self.assertEqual(rex_ingest.main(["--index", "private"] + common), 0)
        self.assertEqual(rex_ingest.main(["--index", "public", "--from", str(export)] + common), 0)
        with Store("public", root=self.root, readonly=True) as pub:
            self.assertTrue(pub.source_paths())
            self.assertFalse([p for p in pub.source_paths() if p.startswith("data/")])
        with self.assertRaises(StoreError):
            Store("private", root=self.root)
        with Store("private", root=self.root, private_ok=True, readonly=True) as priv:
            paths = priv.source_paths()
            self.assertIn("data/collected/answers/w.xlsx", paths)
            self.assertTrue(all(p.startswith("data/") for p in paths))
        self.assertTrue((self.root / "private" / "private.db").exists())


if __name__ == "__main__":
    unittest.main()
