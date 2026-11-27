"""apply_scope_changes sorts an exported change file into apply, unchanged, conflict and invalid."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))

import apply_scope_changes as asc  # noqa: E402

STATE = {("process", "A-B-01"): False, ("process", "A-B-02"): True, ("step", "A-B-01/S01"): True}


def current(level, ident):
    return STATE.get((level, ident))


class PlanTests(unittest.TestCase):
    def test_sorts_changes(self):
        plan = asc.plan_changes([
            {"level": "process", "id": "A-B-01", "in_scope": True, "previous": False},    # apply
            {"level": "process", "id": "A-B-02", "in_scope": True, "previous": False},    # already set
            {"level": "step", "id": "A-B-01/S01", "in_scope": False, "previous": False},  # moved since export
            {"level": "process", "id": "X-Y-09", "in_scope": True},                       # unknown
            {"level": "step", "id": "no-slash", "in_scope": True},                        # malformed
            {"level": "area", "id": "A-B", "in_scope": True},                             # level not supported
        ], current)
        self.assertEqual([c["id"] for c in plan["apply"]], ["A-B-01"])
        self.assertEqual([c["id"] for c in plan["unchanged"]], ["A-B-02"])
        self.assertEqual([c["id"] for c in plan["conflict"]], ["A-B-01/S01"])
        self.assertEqual(len(plan["invalid"]), 3)

    def test_without_previous_the_change_applies(self):
        plan = asc.plan_changes([{"level": "process", "id": "A-B-01", "in_scope": True}], current)
        self.assertEqual(len(plan["apply"]), 1)

    def test_last_entry_for_an_id_wins(self):
        plan = asc.plan_changes([
            {"level": "process", "id": "A-B-01", "in_scope": True, "previous": False},
            {"level": "process", "id": "A-B-01", "in_scope": False, "previous": False}], current)
        self.assertEqual(plan["apply"], [])
        self.assertEqual(len(plan["unchanged"]), 1)

    def test_non_boolean_values_are_invalid(self):
        plan = asc.plan_changes([{"level": "process", "id": "A-B-01", "in_scope": "yes"}], current)
        self.assertEqual(len(plan["invalid"]), 1)


class LoadTests(unittest.TestCase):
    def write(self, td, doc):
        p = Path(td) / "f.json"
        p.write_text(json.dumps(doc), encoding="utf-8")
        return p

    def test_accepts_version_1_and_rejects_other_files(self):
        with tempfile.TemporaryDirectory() as td:
            good = {"format": asc.FORMAT, "version": 1, "user": "u", "exported": "t",
                    "changes": [{"level": "process", "id": "A-B-01", "in_scope": True}]}
            self.assertEqual(asc.load_file(self.write(td, good))["user"], "u")
            for bad in ({**good, "version": 2}, {**good, "format": "other"}, {**good, "changes": []},
                        {**good, "reason": 5}):
                with self.assertRaises(ValueError):
                    asc.load_file(self.write(td, bad))
            broken = Path(td) / "b.json"
            broken.write_text("{nope", encoding="utf-8")
            with self.assertRaises(ValueError):
                asc.load_file(broken)


if __name__ == "__main__":
    unittest.main()
