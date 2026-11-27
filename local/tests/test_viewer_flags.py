import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
import catalog_index  # noqa: E402  (server.py put its folder on the path; the index lives here)


def make_index(temp_dir):
    index = server.CatalogIndex(Path(temp_dir))
    index.errors = []
    index.extra_module = None
    steps = [{"id": "S01", "name": "Start"}, {"id": "S02", "name": "Next"}]
    index._procs = {"A1": {"module_id": "M", "area_id": "AR1", "step_list": steps, "sources": []}, "A2": {"module_id": "M", "area_id": "AR2", "step_list": [], "sources": []}}
    areas = [{"id": "AR", "name": "Area", "shared_with": "",
              "processes": [{"id": "A1", "name": "One"}, {"id": "A2", "name": "Two"}]}]
    index.tree_payload = {"applications": [{"id": "APP", "name": "App", "status": "active", "note": "", "pillars": [
        {"id": "P", "name": "Pillar", "modules": [{"id": "M", "name": "Mod", "areas": areas}]}]}], "errors": []}
    return index


def procs(tree):
    return tree["applications"][0]["pillars"][0]["modules"][0]["areas"][0]["processes"]


class FlagTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for module in (server, catalog_index):   # the index reads and writes catalog_index.FLAGS
            self.addCleanup(setattr, module, "FLAGS", module.FLAGS)
            module.FLAGS = Path(self.temp.name) / "process_flags.yaml"
        self.index = make_index(self.temp.name)

    def test_defaults_are_out_of_scope_and_visible(self):
        found = procs(self.index.public_tree(False))
        self.assertEqual([p["id"] for p in found], ["A1", "A2"])
        self.assertFalse(found[0]["in_scope"])
        self.assertFalse(found[0]["admin_only"])

    def test_admin_only_is_hidden_from_non_admins_but_not_admins(self):
        self.index.set_flag("A2", {"admin_only": True})
        self.assertEqual([p["id"] for p in procs(self.index.public_tree(False))], ["A1"])
        self.assertEqual([p["id"] for p in procs(self.index.public_tree(True))], ["A1", "A2"])
        self.assertIsNone(self.index.process("A2", False))

    def test_flags_persist_and_reload(self):
        self.index.set_flag("A1", {"in_scope": True})
        self.assertEqual(server.load_flags(), {"A1": {"in_scope": True, "admin_only": False}})

    def test_scope_and_visibility_are_independent(self):
        self.index.set_flag("A1", {"in_scope": True})
        self.index.set_flag("A1", {"admin_only": True})
        self.assertEqual(self.index.flag("A1"), {"in_scope": True, "admin_only": True})
        self.index.set_flag("A1", {"in_scope": False})
        self.assertEqual(self.index.flag("A1"), {"in_scope": False, "admin_only": True})

    def test_rejects_bad_input(self):
        with self.assertRaises(KeyError):
            self.index.set_flag("NOPE", {"in_scope": True})
        for bad in ({}, {"in_scope": "yes"}, {"other": True}):
            with self.assertRaises(ValueError):
                self.index.set_flag("A1", bad)

    def test_steps_follow_process_unless_unticked(self):
        self.index.set_flag("A1", {"in_scope": True})
        self.assertEqual(self.index.set_flag("A1", {"step": "S02", "in_scope": False}), {"step": "S02", "in_scope": False})
        detail = self.index.process("A1")
        self.assertEqual([(s["id"], s["in_scope"]) for s in detail["steps"]], [("S01", True), ("S02", False)])
        self.assertEqual(server.load_steps_out(), {"A1/S02"})
        self.assertEqual(server.load_flags()["A1"]["in_scope"], True)
        self.index.set_flag("A1", {"step": "S02", "in_scope": True})
        self.assertEqual(server.load_steps_out(), set())

    def test_steps_are_out_when_process_is_out(self):
        detail = self.index.process("A1")
        self.assertEqual([s["in_scope"] for s in detail["steps"]], [False, False])

    def test_process_flag_change_keeps_excluded_steps(self):
        self.index.set_flag("A1", {"step": "S01", "in_scope": False})
        self.index.set_flag("A1", {"in_scope": True})
        self.assertEqual(server.load_steps_out(), {"A1/S01"})

    def test_rejects_bad_step_input(self):
        with self.assertRaises(KeyError):
            self.index.set_flag("A1", {"step": "S99", "in_scope": True})
        with self.assertRaises(ValueError):
            self.index.set_flag("A1", {"step": "S01", "admin_only": True})

    def test_module_scope_sets_every_process_in_the_module(self):
        self.assertEqual(self.index.set_module_scope("M", True), 2)
        self.assertTrue(self.index.flag("A1")["in_scope"] and self.index.flag("A2")["in_scope"])
        self.index.set_module_scope("M", False)
        self.assertFalse(self.index.flag("A1")["in_scope"] or self.index.flag("A2")["in_scope"])

    def test_module_scope_keeps_admin_only_and_rejects_bad_input(self):
        self.index.set_flag("A1", {"admin_only": True})
        self.index.set_module_scope("M", True)
        self.assertTrue(self.index.flag("A1")["admin_only"])
        with self.assertRaises(KeyError):
            self.index.set_module_scope("NOPE", True)
        with self.assertRaises(ValueError):
            self.index.set_module_scope("M", "yes")

    def test_area_scope_sets_only_that_area(self):
        self.assertEqual(self.index.set_area_scope("AR1", True), 1)
        self.assertTrue(self.index.flag("A1")["in_scope"])
        self.assertFalse(self.index.flag("A2")["in_scope"])
        with self.assertRaises(KeyError):
            self.index.set_area_scope("NOPE", True)
        with self.assertRaises(ValueError):
            self.index.set_area_scope("AR1", 1)


if __name__ == "__main__":
    unittest.main()
