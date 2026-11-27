"""Focused tests for local viewer answer capture."""
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

REPO = Path(__file__).resolve().parents[1]

from viewer_import import load_viewer_server  # noqa: E402

_viewer = load_viewer_server()
AnswerSaveError = _viewer.AnswerSaveError
save_answer = _viewer.save_answer


HEADERS = [
    "Question ID",
    "Answer",
    "Evidence / Interview Notes",
    "Respondent",
    "Interview Date",
    "Answer Source",
    "Agrees with Fact(s)?",
    "Disagreement Detail",
    "Carry into Oracle?",
    "Re-stamp?",
    "Answer Status",
    "Facts Shown Stamp",
]


class ViewerAnswerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "FIN_answers.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Answers"
        sheet.append(HEADERS)
        sheet.append(["FIN-ORG-Q1", "Old answer", None, None, None, None, None, None, None, None,
                      "Captured", "facts-v2"])
        sheet.append(["FIN-ORG-Q2", "Keep this", None, None, None, None, None, None, None, None,
                      "Stale", "facts-v1"])
        workbook.save(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_updates_answer_and_preserves_pipeline_fields_and_other_rows(self):
        save_answer(self.path, "FIN-ORG-Q1", {
            "Answer": "Updated answer",
            "Evidence / Interview Notes": "Reviewed with the BA",
            "Interview Date": "2026-10-06",
            "Answer Source": "BA",
        })

        workbook = load_workbook(self.path, data_only=False)
        sheet = workbook["Answers"]
        self.assertEqual(sheet["B2"].value, "Updated answer")
        self.assertEqual(sheet["C2"].value, "Reviewed with the BA")
        self.assertEqual(sheet["E2"].value, "2026-10-06")
        self.assertEqual(sheet["F2"].value, "BA")
        self.assertEqual(sheet["K2"].value, "Captured")
        self.assertEqual(sheet["L2"].value, "facts-v2")
        self.assertEqual(sheet["B3"].value, "Keep this")
        self.assertEqual(sheet["K3"].value, "Stale")
        backups = list((self.path.parent / ".backup").glob("FIN_answers_viewer_*.xlsx"))
        self.assertEqual(len(backups), 1)

    def test_invalid_choice_does_not_modify_workbook(self):
        original = self.path.read_bytes()
        with self.assertRaises(AnswerSaveError):
            save_answer(self.path, "FIN-ORG-Q1", {"Answer Source": "Not a supported source"})
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse((self.path.parent / ".backup").exists())

    def test_invalid_date_does_not_modify_workbook(self):
        original = self.path.read_bytes()
        with self.assertRaises(AnswerSaveError):
            save_answer(self.path, "FIN-ORG-Q1", {"Interview Date": "06/10/2026"})
        self.assertEqual(self.path.read_bytes(), original)

    def test_unknown_question_is_rejected_without_modifying_workbook(self):
        original = self.path.read_bytes()
        with self.assertRaisesRegex(AnswerSaveError, "not in the answer workbook"):
            save_answer(self.path, "FIN-ORG-Q9", {"Answer": "No row"})
        self.assertEqual(self.path.read_bytes(), original)

    def test_pipeline_managed_fields_cannot_be_written(self):
        original = self.path.read_bytes()
        with self.assertRaisesRegex(AnswerSaveError, "Unsupported answer fields"):
            save_answer(self.path, "FIN-ORG-Q1", {"Answer Status": "Captured"})
        self.assertEqual(self.path.read_bytes(), original)

    def test_missing_workbook_is_rejected(self):
        missing = self.path.parent / "missing.xlsx"
        with self.assertRaisesRegex(AnswerSaveError, "does not exist"):
            save_answer(missing, "FIN-ORG-Q1", {"Answer": "No workbook"})


if __name__ == "__main__":
    unittest.main()
