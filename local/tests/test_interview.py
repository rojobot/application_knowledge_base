"""Interview answers: one shared value, and an attachment is checked against the question."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
sys.path.insert(0, str(VIEWER))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))

import interview_answers as interview  # noqa: E402

ITEMS = [
    {"id": "SHARED-CFG-01", "section": "Enterprise and organizational structure",
     "name": "Business Units", "modules": ["C2C", "I2P"]},
    {"id": "C2C-CFG-001", "section": "Currency and accounting basics",
     "name": "Transaction currencies allowed", "modules": ["C2C"]},
]


def grid(rows: str) -> str:
    return "\n".join([
        "# workbook",
        "",
        "- Module: C2C Credit to Cash",
        "",
        "## Setup tasks",
        "",
        "| ID | Section | Setup task | Shared with | Answer |",
        "|---|---|---|---|---|",
        rows,
        "",
    ])


def docx(text: str) -> bytes:
    xml = (
        "<?xml version='1.0' encoding='UTF-8' standalone='yes'?>"
        "<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'>"
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as book:
        book.writestr("word/document.xml", xml)
    return buf.getvalue()


class InterviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.shared = root / "shared.md"
        self.c2c = root / "c2c.md"
        self.i2p = root / "i2p.md"
        self.answers = root / "answers.yaml"
        self.upload = root / "upload"
        self.shared.write_text(grid(
            "| SHARED-CFG-01 | Enterprise and organizational structure | Business Units | C2C, I2P |  |"
        ), encoding="utf-8")
        self.c2c.write_text(grid("\n".join([
            "| SHARED-CFG-01 | Enterprise and organizational structure | Business Units | I2P | Shared answer: |",
            "| C2C-CFG-001 | Currency and accounting basics | Transaction currencies allowed |  |  |",
        ])), encoding="utf-8")
        self.i2p.write_text(grid(
            "| SHARED-CFG-01 | Enterprise and organizational structure | Business Units | C2C | Shared answer: |"
        ).replace("- Module: C2C Credit to Cash", "- Module: I2P Invoice to Pay"), encoding="utf-8")
        interview.load_setup_tasks = lambda path=None: ITEMS
        interview.answers_path = lambda: self.answers
        interview.upload_root = lambda: self.upload
        interview.shared_config_path = lambda: self.shared
        interview.module_config_path = lambda module: self.c2c if module == "C2C" else self.i2p

    def tearDown(self):
        self.tmp.cleanup()

    def test_shared_answer_is_stored_once(self):
        interview.save_answer("C2C", "SHARED-CFG-01", "City departments")
        self.assertIn("| SHARED-CFG-01 | Enterprise and organizational structure | Business Units | C2C, I2P | City departments |", self.shared.read_text(encoding="utf-8"))
        self.assertIn("Shared answer: City departments", self.c2c.read_text(encoding="utf-8"))
        self.assertIn("Shared answer: City departments", self.i2p.read_text(encoding="utf-8"))
        page = interview.detail("I2P")
        self.assertEqual(page["sections"][0]["questions"][0]["answer"], "City departments")

    def test_attachment_that_mentions_the_task_is_relevant(self):
        record = interview.save_attachment("C2C", "SHARED-CFG-01", "units.docx", docx("The business units are the departments."))
        self.assertEqual(record["relevance"], "relevant")
        self.assertIn("business", record["note"])
        page = interview.detail("I2P")
        self.assertEqual(page["sections"][0]["questions"][0]["attachments"][0]["relevance"], "relevant")

    def test_attachment_that_does_not_mention_the_task_is_not_relevant(self):
        record = interview.save_attachment("C2C", "C2C-CFG-001", "other.docx", docx("Vacation policy for the parks department."))
        self.assertEqual(record["relevance"], "not_relevant")

    def test_unreadable_attachment_stays_to_be_processed(self):
        record = interview.save_attachment("C2C", "C2C-CFG-001", "scan.pdf", b"%PDF-1.4 not text")
        self.assertEqual(record["relevance"], "pending")
        self.assertIn("still to be processed", record["note"])
