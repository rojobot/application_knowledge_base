"""ITIL-06: every real scope change is logged with its previous value, new value, reason and approver."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_viewer_flags import make_index  # noqa: E402
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
import catalog_index  # noqa: E402  (server.py put its folder on the path; the index lives here)
META = {"reason": "Licensed in the HCM SKU document", "approved_by": "R. Johnston"}


class ScopeLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for module in (server, catalog_index):   # the index reads and writes catalog_index.FLAGS
            self.addCleanup(setattr, module, "FLAGS", module.FLAGS)
            module.FLAGS = Path(self.temp.name) / "process_flags.yaml"  # the log sits beside the flags file
        self.index = make_index(self.temp.name)
        self.log = Path(self.temp.name) / "scope_changes.jsonl"

    def lines(self):
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines()]

    def test_process_change_records_previous_new_reason_and_approver(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        (entry,) = self.lines()
        self.assertEqual((entry["level"], entry["id"], entry["field"], entry["previous"], entry["new"]),
                         ("process", "A1", "in_scope", False, True))
        self.assertEqual((entry["reason"], entry["approved_by"]), (META["reason"], META["approved_by"]))
        self.assertRegex(entry["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")

    def test_missing_approver_is_recorded_as_unknown_not_blank(self):
        self.index.set_flag("A1", {"in_scope": True})
        (entry,) = self.lines()
        self.assertEqual((entry["approved_by"], entry["reason"]), ("unknown", ""))

    def test_a_save_that_changes_nothing_is_not_logged(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        self.index.set_flag("A1", {"in_scope": True}, META)
        self.assertEqual(len(self.lines()), 1)

    def test_each_changed_field_gets_its_own_entry(self):
        self.index.set_flag("A1", {"in_scope": True, "admin_only": True}, META)
        self.assertEqual({(e["field"], e["new"]) for e in self.lines()}, {("in_scope", True), ("admin_only", True)})

    def test_step_change_is_logged_against_the_step(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        self.index.set_flag("A1", {"step": "S02", "in_scope": False}, META)
        step = self.lines()[-1]
        self.assertEqual((step["level"], step["id"], step["process"], step["previous"], step["new"]),
                         ("step", "A1/S02", "A1", True, False))

    def test_module_change_logs_only_the_processes_that_changed_under_one_batch(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        self.log.unlink()
        self.assertEqual(self.index.set_module_scope("M", True, META), 2)
        entries = self.lines()
        self.assertEqual([e["process"] for e in entries], ["A2"])  # A1 was already in scope
        self.assertEqual(entries[0]["level"], "module")
        self.index.set_area_scope("AR1", False, META)
        area = self.lines()[-1]
        self.assertEqual((area["level"], area["process"], area["previous"], area["new"]), ("area", "A1", True, False))

    def test_log_is_appended_never_rewritten(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        first = self.log.read_text(encoding="utf-8")
        self.index.set_flag("A1", {"in_scope": False}, META)
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith(first))

    def test_read_is_newest_first_and_filters_by_process(self):
        self.index.set_flag("A1", {"in_scope": True}, META)
        self.index.set_flag("A2", {"in_scope": True}, META)
        self.index.set_flag("A1", {"in_scope": False}, META)
        found = server.read_scope_log("A1")
        self.assertEqual([e["new"] for e in found], [False, True])
        self.assertEqual(len(server.read_scope_log(limit=2)), 2)

    def test_unwritable_log_is_reported_after_the_flags_were_saved(self):
        self.log.mkdir()  # a directory where the file should be
        with self.assertRaises(server.ScopeLogError):
            self.index.set_flag("A1", {"in_scope": True}, META)
        self.assertTrue(self.index.flag("A1")["in_scope"])

    def test_meta_is_validated_and_removed_from_the_payload(self):
        payload, meta = server.split_meta({"in_scope": True, "reason": " why ", "approved_by": ""})
        self.assertEqual(payload, {"in_scope": True})
        self.assertEqual(meta, {"reason": "why", "approved_by": "unknown"})
        for bad in ({"reason": 5}, {"approved_by": "x" * 301}):
            with self.assertRaises(ValueError):
                server.split_meta(bad)


if __name__ == "__main__":
    unittest.main()
