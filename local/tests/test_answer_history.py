"""ITIL-11 / REX item 12: every answer on a question is kept, with the time it was received."""
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_viewer_answers import HEADERS  # noqa: E402
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
EMPTY = {f: "" for f in server.ANSWER_FIELDS}


def answer(text):
    return {**EMPTY, "Answer": text}


class RecordAnswerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "answers" / "answer_history.jsonl"

    def history(self, qid="FIN-Q1"):
        return server.read_answer_history(self.path).get(qid, [])

    def test_each_answer_is_added_in_order_with_a_received_time(self):
        server.record_answer("FIN-Q1", "FIN", EMPTY, answer("first"), self.path)
        server.record_answer("FIN-Q1", "FIN", answer("first"), answer("second"), self.path)
        found = self.history()
        self.assertEqual([e["fields"]["Answer"] for e in found], ["first", "second"])
        self.assertEqual([e["seq"] for e in found], [1, 2])
        for e in found:
            self.assertRegex(e["received_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")

    def test_an_answer_typed_before_the_history_is_kept_as_a_baseline(self):
        server.record_answer("FIN-Q1", "FIN", answer("old"), answer("new"), self.path)
        old, new = self.history()
        self.assertTrue(old["baseline"])
        self.assertIsNone(old["received_at"])
        self.assertEqual((old["fields"]["Answer"], new["fields"]["Answer"], new["seq"]), ("old", "new", 2))

    def test_saving_the_same_values_again_adds_nothing(self):
        server.record_answer("FIN-Q1", "FIN", EMPTY, answer("same"), self.path)
        added = server.record_answer("FIN-Q1", "FIN", answer("same"), answer("same"), self.path)
        self.assertEqual(added, [])
        self.assertEqual(len(self.history()), 1)

    def test_clearing_an_answer_is_a_new_entry_and_the_old_one_stays(self):
        server.record_answer("FIN-Q1", "FIN", EMPTY, answer("keep me"), self.path)
        server.record_answer("FIN-Q1", "FIN", answer("keep me"), EMPTY, self.path)
        self.assertEqual([e["fields"]["Answer"] for e in self.history()], ["keep me", ""])

    def test_the_history_file_is_only_ever_appended_to(self):
        server.record_answer("FIN-Q1", "FIN", EMPTY, answer("a"), self.path)
        first = self.path.read_text(encoding="utf-8")
        server.record_answer("FIN-Q2", "FIN", EMPTY, answer("b"), self.path)
        server.record_answer("FIN-Q1", "FIN", answer("a"), answer("c"), self.path)
        self.assertTrue(self.path.read_text(encoding="utf-8").startswith(first))

    def test_questions_do_not_share_history(self):
        server.record_answer("FIN-Q1", "FIN", EMPTY, answer("a"), self.path)
        server.record_answer("FIN-Q2", "FIN", EMPTY, answer("b"), self.path)
        self.assertEqual(len(self.history("FIN-Q1")), 1)
        self.assertEqual(self.history("FIN-Q2")[0]["fields"]["Answer"], "b")

    def test_unwritable_history_is_reported(self):
        self.path.parent.mkdir(parents=True)
        self.path.mkdir()  # a directory where the file should be
        with self.assertRaises(server.AnswerHistoryError):
            server.record_answer("FIN-Q1", "FIN", EMPTY, answer("a"), self.path)

    def test_bad_lines_are_skipped_on_read(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('not json\n{"question_id": "Q", "seq": 1, "fields": {}}\n\n[1]\n', encoding="utf-8")
        self.assertEqual(len(server.read_answer_history(self.path)["Q"]), 1)

    def test_view_uses_row_style_keys(self):
        view = server.history_view([{"seq": 1, "received_at": "t", "fields": {"Answer": "x", "Interview Date": "2026-10-01"}}])
        self.assertEqual(view, [{"seq": 1, "received_at": "t", "baseline": False, "answer": "x", "interview_date": "2026-10-01"}])


class SaveAnswerReturnsBeforeAndAfterTests(unittest.TestCase):
    def test_before_and_after_cover_the_input_columns(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "FIN_answers.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Answers"
            ws.append(HEADERS)
            ws.append(["FIN-Q1", "Old", "notes"] + [None] * 9)
            wb.save(path)
            saved = server.save_answer(path, "FIN-Q1", {"Answer": "New", "Respondent": "Pat"})
            self.assertEqual((saved["before"]["Answer"], saved["before"]["Respondent"]), ("Old", ""))
            self.assertEqual((saved["after"]["Answer"], saved["after"]["Respondent"]), ("New", "Pat"))
            self.assertEqual(saved["after"]["Evidence / Interview Notes"], "notes")  # not sent, so it carries over
            self.assertEqual(load_workbook(path)["Answers"]["B2"].value, "New")


def make_index(history):
    """Two modules whose processes both carry question Q1; Q2 belongs to the first module only."""
    index = server.CatalogIndex(Path("."))
    index.extra_module = None
    index.errors = []

    def row(qid, text):
        return {"id": qid, "module": "FIN", "text": text, "answer": "", "status": "Unanswered", "editable": True,
                "history": server.history_view(history.get(qid, []))}

    q1, q2 = row("Q1", "Shared"), row("Q2", "Only A")
    index._procs = {
        "A1": {"module_id": "MA", "area_id": "AA", "step_list": [], "sources": [], "questions": [q1, q2]},
        "B1": {"module_id": "MB", "area_id": "AB", "step_list": [], "sources": [], "questions": [q1]},
    }
    mods = lambda *ids: [{"id": i, "name": f"Module {i}", "areas": []} for i in ids]  # noqa: E731
    index.tree_payload = {"applications": [{"id": "APP", "name": "App", "status": "active", "note": "", "pillars": [
        {"id": "P1", "name": "Pillar 1", "modules": mods("MA")}, {"id": "P2", "name": "Pillar 2", "modules": mods("MB")}]}],
        "errors": []}
    return index


class SharedQuestionPageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "h.jsonl"
        server.record_answer("Q1", "FIN", EMPTY, answer("first"), path)
        server.record_answer("Q1", "FIN", answer("first"), answer("second"), path)
        self.index = make_index(server.read_answer_history(path))

    def test_overview_groups_by_application_pillar_and_module(self):
        data = self.index.qa_overview(True)
        (app,) = data["applications"]
        self.assertEqual([(p["id"], [(m["id"], m["questions"], m["answered"]) for m in p["modules"]])
                          for p in app["pillars"]], [("P1", [("MA", 2, 1)]), ("P2", [("MB", 1, 1)])])

    def test_shared_question_shows_every_answer_under_each_module(self):
        for module in ("MA", "MB"):
            q1 = next(q for q in self.index.qa_module(module, True)["questions"] if q["id"] == "Q1")
            self.assertEqual([h["answer"] for h in q1["history"]], ["first", "second"])
            self.assertEqual([h["seq"] for h in q1["history"]], [1, 2])
        a = next(q for q in self.index.qa_module("MA", True)["questions"] if q["id"] == "Q1")
        self.assertEqual([m["id"] for m in a["also_in"]], ["MB"])

    def test_question_in_one_module_has_no_also_in(self):
        q2 = next(q for q in self.index.qa_module("MA", True)["questions"] if q["id"] == "Q2")
        self.assertEqual((q2["also_in"], q2["history"]), ([], []))

    def test_unknown_module_is_none(self):
        self.assertIsNone(self.index.qa_module("NOPE", True))


if __name__ == "__main__":
    unittest.main()
