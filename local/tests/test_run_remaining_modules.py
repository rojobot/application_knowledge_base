"""run_remaining_modules: which processes become tasks, without the model or the real catalogs."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "generator"))

import run_remaining_modules as rr  # noqa: E402


def cat():
    return {"guide": {"id": "CFG", "source_file": "main.pdf"},
            "refs": {"other": {"file": "other.pdf"}, "gone": {"file": "gone.pdf"}},
            "areas": [{"id": "CFG-ENT", "name": "Enterprise", "processes": [
                {"id": "CFG-OVW-00", "name": "Overview", "node_type": "process"},
                {"id": "CFG-ENT-01", "name": "Model the enterprise", "page": 2, "node_type": "process"},
                {"id": "CFG-ENT-02", "name": "Already built", "page": 8, "node_type": "process",
                 "steps": [{"id": "S01"}]},
                {"id": "CFG-ENT-10", "name": "A reference", "page": 12, "node_type": "reference"},
                {"id": "CFG-ENT-11", "name": "No file", "page": 3, "node_type": "process", "doc": "gone"},
            ]}, {"id": "CFG-APR", "name": "Approvals", "doc": "other", "processes": [
                {"id": "CFG-APR-01", "name": "Rules", "page": 20, "node_type": "process"},
            ]}]}


class Classify(unittest.TestCase):
    def test_ready_rows_need_a_pdf_and_skip_reference_overview_and_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.pdf").write_bytes(b"%PDF")
            (root / "other.pdf").write_bytes(b"%PDF")
            ready, skipped = rr.classify(cat(), root)
        self.assertEqual([r["id"] for r in ready], ["CFG-ENT-01", "CFG-APR-01"])
        self.assertEqual(ready[1]["source_file"], "other.pdf")
        self.assertEqual(skipped, [{"id": "CFG-ENT-11", "reason": "source file missing: gone.pdf"}])

    def test_new_tasks_skip_ids_already_in_the_backlog_and_keep_old_numbers(self):
        rows = [
            {"id": "CFG-ENT-01", "name": "One", "page": 2, "type": "process", "area": "CFG-ENT",
             "area_name": "Enterprise", "source_file": "main.pdf"},
            {"id": "CFG-ENT-03", "name": "Three", "page": 9, "type": "process", "area": "CFG-ENT",
             "area_name": "Enterprise", "source_file": "main.pdf"},
        ]
        existing = [{"id": "L4B-CFG-04", "l3": [{"id": "CFG-ENT-01"}]}]
        made = rr.make_tasks("CFG", "ERP", "data/collected/catalog/cfg.yaml",
                             [r for r in rows if r["id"] not in rr.tasked_ids(existing)], rr.next_seq(existing))
        self.assertEqual(made[0]["id"], "L4B-CFG-05")
        self.assertEqual([x["id"] for x in made[0]["l3"]], ["CFG-ENT-03"])

    def test_a_merged_skip_is_run_again_until_the_attempt_limit(self):
        tasks = [{"id": "L4B-CFG-01", "l3": [{"id": "CFG-ENT-01"}]},
                 {"id": "L4B-CFG-02", "l3": [{"id": "CFG-ENT-02"}]}]
        ready = {"CFG-ENT-01", "CFG-ENT-02"}
        states = {"L4B-CFG-01": {"status": "merged", "attempts": 1},
                  "L4B-CFG-02": {"status": "merged", "attempts": 2}}
        run, held = rr.open_task_ids(tasks, ready, states, max_attempts=2)
        self.assertEqual(run, ["L4B-CFG-01"])
        self.assertEqual(held, ["L4B-CFG-02"])

    def test_append_keeps_the_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.yaml"
            path.write_text("tasks:\n- id: L4B-OLD-01\n", encoding="utf-8", newline="")
            rr.append_tasks(path, [{"id": "L4B-CFG-01", "module": "CFG", "l3": []}])
            text = path.read_text(encoding="utf-8")
        self.assertIn("L4B-OLD-01", text)
        self.assertIn("L4B-CFG-01", text)


if __name__ == "__main__":
    unittest.main()
