# local/tests/test_split_bph_side.py
"""The Hub (BPH) side of the shared modules (split plan Task 6): layout finds a content export through BPH_CONTENT, and the
catalog index reads no answers or questions where the REX-only reader modules are absent."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
sys.path.insert(0, str(REPO / "local" / "generator"))

PROBE = "import layout; print(layout.COLLECTED); print(layout.OUTPUT); print(layout.FLAGS); print(layout.BY_APPLICATION)"


class LayoutContentExportTests(unittest.TestCase):
    def probe(self, env_extra: dict) -> list:
        """Import layout in a fresh process, so this process's modules stay as they are."""
        env = {k: v for k, v in os.environ.items() if k != "BPH_CONTENT"}
        env.update(env_extra)
        out = subprocess.run([sys.executable, "-c", PROBE], cwd=REPO / "local" / "generator", env=env,
                             capture_output=True, text=True, check=True).stdout
        return [Path(line) for line in out.splitlines()]

    def test_bph_content_points_layout_at_the_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text("{}", encoding="utf-8")
            collected, output, flags, by_app = self.probe({"BPH_CONTENT": str(root)})
            self.assertEqual(collected, root)
            self.assertEqual(output, root / "output")
            self.assertEqual(flags, root / "scope" / "process_flags.yaml")
            self.assertEqual(by_app, root / "output" / "by_application")

    def test_equivalent_spelling_of_the_rex_folder_keeps_rex_output(self):
        spelled = str(REPO / "local" / ".." / "data" / "collected")
        collected, output, _flags, _by_app = self.probe({"BPH_CONTENT": spelled})
        self.assertNotIn("collected", output.parts)   # REX output stays out of data/collected

    def test_without_bph_content_layout_is_unchanged_for_rex(self):
        collected, _output, _flags, _by_app = self.probe({})
        if not (REPO / "content" / "manifest.json").is_file():
            self.assertEqual(collected, REPO / "data" / "collected")


class GuidePdfFolderTests(unittest.TestCase):
    """catalog_index.PDFS: pdf/ in a REX export (BPH), source/oracle_pdf in REX."""
    PROBE = "import catalog_index; print(catalog_index.PDFS)"

    def pdfs(self, env_extra: dict) -> Path:
        env = {k: v for k, v in os.environ.items() if k != "BPH_CONTENT"}
        env.update(env_extra)
        out = subprocess.run([sys.executable, "-c", self.PROBE], cwd=REPO / "local" / "viewer", env=env,
                             capture_output=True, text=True, check=True).stdout
        return Path(out.splitlines()[-1])

    def test_an_export_serves_guide_pdfs_from_its_pdf_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text("{}", encoding="utf-8")
            self.assertEqual(self.pdfs({"BPH_CONTENT": str(root)}), root / "pdf")

    def test_rex_keeps_source_oracle_pdf(self):
        if (REPO / "content" / "manifest.json").is_file():
            self.skipTest("content/ is a synced export here")
        self.assertEqual(self.pdfs({}), REPO / "data" / "collected" / "source" / "oracle_pdf")


class OptionalReaderTests(unittest.TestCase):
    def test_answers_and_questions_are_empty_without_the_reader_modules(self):
        import catalog_index
        index = object.__new__(catalog_index.CatalogIndex)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "answers").mkdir()
            (root / "answers" / "AAA_answers.xlsx").write_bytes(b"not a workbook")   # present, must not be read
            index.root = root
            index._procs = {}
            index.modules = {}
            cfg = {"modules": [{"prefix": "AAA", "questions": "q/AAA.yaml"}], "answers_dir": "answers"}
            with mock.patch.object(catalog_index, "read_answer_book", None), \
                    mock.patch.object(catalog_index, "question_items", None):
                self.assertEqual(index._answers(cfg), {})
                linked, orphans, qerrors = index._questions(cfg, {}, {})
            self.assertEqual((linked, orphans, qerrors), ({}, [], []))


if __name__ == "__main__":
    unittest.main()
