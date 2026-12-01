"""Private index: answer workbooks, DOCX uploads, source selection and strict separation from the public index."""
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import docx
from openpyxl import Workbook

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_ingest, sources  # noqa: E402
from rag.chunk import SourceFile  # noqa: E402
from rag.context import ParseContext, build_context  # noqa: E402
from rag.parsers import private  # noqa: E402
from rag.store import Store, StoreError  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


def make_xlsx(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    ws.append(["question_id", "answer"])
    ws.append(["XYZ-ABS-Q1", "We accrue monthly."])
    ws.append([None, None])
    ws.append(["XYZ-ABS-Q2", "Balances are reviewed yearly."])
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
        (col / "questionnaires" / "xyz_questions.yaml").write_text(
            "prefix: XYZ\nsections:\n- name: S\n  process: XYZ-ABS\n  questions:\n"
            "  - id: XYZ-ABS-Q1\n    text: How do you accrue?\n  - id: XYZ-ABS-Q2\n    text: How often reviewed?\n",
            encoding="utf-8")
        (col / "questionnaires" / "sub").mkdir()
        (col / "questionnaires" / "sub" / "x.yaml").write_text(
            "sections:\n- questions:\n  - id: XYZ-ABS-Q9\n    text: nested file is not top level\n", encoding="utf-8")
        (col / "questionnaires" / "q_business.md").write_text("# Q\n\nRendered edition text.\n", encoding="utf-8")
        make_docx(self.data / "uploaded" / "note.docx")
        (self.data / "uploaded" / ".gitkeep").write_text("", encoding="utf-8")
        self.root = self.base / "index"
        self.ctx = build_context("private", col / "catalog", self.base / "cache")

    def tearDown(self):
        self.tmp.cleanup()


class Parsers(Base):
    def test_xlsx_one_chunk_per_row_with_question_ids(self):
        p = self.data / "collected" / "answers" / "w.xlsx"
        chunks, _ = private.parse_xlsx(SourceFile("private", p, "data/collected/answers/w.xlsx", "s", "xlsx",
                                                  "answer"), self.ctx)
        self.assertEqual([c.item_ids for c in chunks], [["XYZ-ABS-Q1"], ["XYZ-ABS-Q2"]])
        self.assertEqual(chunks[0].text, "question_id: XYZ-ABS-Q1\nanswer: We accrue monthly.")
        self.assertEqual(chunks[0].heading_path, "w > Answers > row 2")

    def test_question_ids_come_from_top_level_questionnaire_yaml_only(self):
        self.assertTrue({"XYZ-ABS-Q1", "XYZ-ABS-Q2", "XYZ-ABS-01"} <= self.ctx.known_ids)
        self.assertNotIn("XYZ-ABS-Q9", self.ctx.known_ids)
        before = self.ctx.fingerprint
        (self.data / "collected" / "questionnaires" / "xyz_questions.yaml").write_text(
            "sections:\n- questions:\n  - id: XYZ-ABS-Q3\n", encoding="utf-8")
        again = build_context("private", self.data / "collected" / "catalog", self.base / "cache")
        self.assertIn("XYZ-ABS-Q3", again.known_ids)
        self.assertNotEqual(again.fingerprint, before)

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

    def test_xlsx_extra_cells_get_col_labels_and_integer_floats_drop_point_zero(self):
        p = self.base / "extra.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "S"
        ws.append(["question_id", "answer"])
        ws.append(["XYZ-ABS-01", "Yes", "spill over", 5.0, 2.5])
        wb.save(p)
        chunks, _ = private.parse_xlsx(SourceFile("private", p, "data/collected/answers/extra.xlsx", "s", "xlsx",
                                                  "answer"), self.ctx)
        self.assertEqual(chunks[0].text,
                         "question_id: XYZ-ABS-01\nanswer: Yes\ncol3: spill over\ncol4: 5\ncol5: 2.5")

    def test_cell_text_renders_integer_floats_without_point_zero(self):
        self.assertEqual([private._cell_text(v) for v in (5.0, 2.5, 7, None, " x ", True)],
                         ["5", "2.5", "7", "", "x", "True"])

    def test_docx_table_stays_under_its_heading_as_markdown_table(self):
        p = self.base / "t.docx"
        d = docx.Document()
        d.add_heading("First", level=1)
        d.add_paragraph("Intro.")
        t = d.add_table(rows=2, cols=2)
        for i, v in enumerate(["Rule", "Days", "Carry", "5"]):
            t.cell(i // 2, i % 2).text = v
        d.add_heading("Second", level=1)
        d.add_paragraph("After the table.")
        d.add_paragraph("Title text", style="Title")
        d.save(p)
        md = private.docx_to_markdown(p).splitlines()
        i_first, i_tab, i_second = md.index("# First"), md.index("| Rule | Days |"), md.index("# Second")
        self.assertLess(i_first, i_tab)
        self.assertLess(i_tab, i_second)
        self.assertEqual(md[i_tab + 1], "| --- | --- |")
        self.assertEqual(md[i_tab + 2], "| Carry | 5 |")
        self.assertIn("# Title text", md)

    def test_docx_merged_cells_collapse_and_heading_levels_cap_at_six(self):
        p = self.base / "m.docx"
        d = docx.Document()
        t = d.add_table(rows=2, cols=3)
        t.cell(0, 0).merge(t.cell(0, 1)).text = "Wide"
        t.cell(0, 2).text = "C"
        for i, v in enumerate(["a", "b", "c"]):
            t.cell(1, i).text = v
        d.save(p)
        md = private.docx_to_markdown(p).splitlines()
        self.assertIn("| Wide | C |", md)
        self.assertIn("| a | b | c |", md)


class Selection(Base):
    def test_private_sources_skip_tracked_question_yaml_and_unknown_files(self):
        got = {(s.rel, s.parser, s.kind) for s in sources.private_sources(self.data)}
        self.assertEqual(got, {
            ("data/collected/answers/a.md", "markdown", "answer"),
            ("data/collected/answers/w.xlsx", "xlsx", "answer"),
            ("data/collected/facts/f.yaml", "yaml", "fact"),
            ("data/collected/questionnaires/q_business.md", "markdown", "questionnaire"),
            ("data/collected/questionnaires/sub/x.yaml", "yaml", "questionnaire"),
            ("data/uploaded/note.docx", "docx", "upload"),
        })
        self.assertTrue(all(s.index == "private" for s in sources.private_sources(self.data)))

    def test_export_manifest_in_data_is_refused(self):
        (self.data / "collected" / "answers" / "manifest.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(sources.SourceError):
            sources.private_sources(self.data)


class Separation(Base):
    PRIV = ("PRIVXLSXSENT", "PRIVDOCXSENT", "PRIVEDITIONSENT")
    PUB = "PUBEXPORTSENT"

    def _chunk_texts(self, store):
        return [store.chunk(r).text for (r,) in store.db.execute("SELECT rid FROM chunks")]

    @mock.patch("rag.store._git_ignored", return_value=True)  # the temp folder stands in for data/index
    def test_both_indexes_end_to_end_stay_apart(self, _ignored):
        col, up = self.data / "collected", self.data / "uploaded"
        wb = Workbook()
        ws = wb.active
        ws.append(["question_id", "answer"])
        ws.append(["XYZ-ABS-01", "Answer mentions PRIVXLSXSENT"])
        wb.save(col / "answers" / "w.xlsx")
        d = docx.Document()
        d.add_heading("Memo", level=1)
        d.add_paragraph("Memo mentions PRIVDOCXSENT")
        d.save(up / "note.docx")
        (col / "questionnaires" / "q_business.md").write_text("# Q\n\nEdition PRIVEDITIONSENT\n", encoding="utf-8")
        cfg = fake_config(self.base / "config.yaml")
        export = write_export(self.base / "export", {
            "catalog/xyz.yaml": CATALOG.replace("Accrual rules set the rate.", f"Accrual rules set the rate {self.PUB}.")})
        common = ["--config", str(cfg), "--index-root", str(self.root), "--data-root", str(self.data)]
        self.assertEqual(rex_ingest.main(["--index", "private"] + common), 0)
        self.assertEqual(rex_ingest.main(["--index", "public", "--from", str(export)] + common), 0)
        with Store("public", root=self.root, readonly=True) as pub:
            self.assertTrue(pub.source_paths())
            self.assertFalse([p for p in pub.source_paths() if p.startswith("data/")])
            texts = self._chunk_texts(pub)
            self.assertTrue(any(self.PUB in t for t in texts))
            for sent in self.PRIV:
                self.assertFalse([t for t in texts if sent in t], sent)
                self.assertEqual(pub.keyword_search(sent, 10), [], sent)
        with self.assertRaises(StoreError):
            Store("private", root=self.root)
        with Store("private", root=self.root, private_ok=True, readonly=True, _allow_any_root=True) as priv:
            paths = priv.source_paths()
            self.assertIn("data/collected/answers/w.xlsx", paths)
            self.assertTrue(all(p.startswith("data/") for p in paths))
            texts = self._chunk_texts(priv)
            for sent in self.PRIV:
                self.assertTrue([t for t in texts if sent in t], sent)
                self.assertTrue(priv.keyword_search(sent, 10), sent)
            self.assertFalse([t for t in texts if self.PUB in t])
            self.assertEqual(priv.keyword_search(self.PUB, 10), [])
        self.assertTrue((self.root / "private" / "private.db").exists())


if __name__ == "__main__":
    unittest.main()
