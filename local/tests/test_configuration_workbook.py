"""Configuration setup tasks are one grid, and a shared value has one answer."""
import sys
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "generator"))

import write_section7_drafts as drafts  # noqa: E402

ITEMS = [
    {"id": "SHARED-CFG-01", "section": "Enterprise and organizational structure",
     "name": "Business Units", "modules": ["C2C", "I2P"]},
    {"id": "SHARED-CFG-11", "section": "Currency and accounting basics",
     "name": "Ledger currency", "modules": ["C2C", "I2P"]},
    {"id": "C2C-CFG-001", "section": "Currency and accounting basics",
     "name": "Transaction currencies allowed", "modules": ["C2C"]},
]


class SetupAnswerTests(unittest.TestCase):
    def test_shared_value_is_answered_once(self):
        module_answers = {
            "C2C": {"SHARED-CFG-01": "City departments and boards"},
            "I2P": {},
        }
        _local, shared, conflicts = drafts.reconcile_answers(ITEMS, module_answers, {})
        self.assertEqual(shared["SHARED-CFG-01"], "City departments and boards")
        self.assertEqual(conflicts, {})
        c2c = "\n".join(drafts._setup_rows("C2C", ITEMS, {}, shared))
        i2p = "\n".join(drafts._setup_rows("I2P", ITEMS, {}, shared))
        self.assertIn("| SHARED-CFG-01 |", c2c)
        self.assertIn("| SHARED-CFG-01 |", i2p)
        self.assertIn("Shared answer: City departments and boards", c2c)
        self.assertIn("Shared answer: City departments and boards", i2p)
        self.assertIn("C2C-CFG-001", c2c)
        self.assertNotIn("C2C-CFG-001", i2p)
        shared_book = drafts.shared_workbook(ITEMS, shared)
        self.assertIn("| SHARED-CFG-01 | Enterprise and organizational structure | Business Units | C2C, I2P | City departments and boards |", shared_book)
        self.assertNotIn("C2C-CFG-001", shared_book)

    def test_displayed_shared_answer_is_not_a_second_answer(self):
        shown = drafts._setup_rows("I2P", ITEMS, {}, {"SHARED-CFG-11": "CAD"})
        parsed = drafts.parse_setup_answers("## Setup tasks\n\n" + "\n".join(shown))
        self.assertEqual(parsed, {})
        _local, shared, conflicts = drafts.reconcile_answers(ITEMS, {"I2P": parsed}, {"SHARED-CFG-11": "CAD"})
        self.assertEqual(shared["SHARED-CFG-11"], "CAD")
        self.assertEqual(conflicts, {})

    def test_conflicting_module_answers_are_not_kept(self):
        module_answers = {
            "C2C": {"SHARED-CFG-11": "CAD"},
            "I2P": {"SHARED-CFG-11": "USD"},
        }
        _local, shared, conflicts = drafts.reconcile_answers(ITEMS, module_answers, {})
        self.assertNotIn("SHARED-CFG-11", shared)
        self.assertIn("C2C", conflicts)
        self.assertIn("I2P", conflicts)

    def test_shared_workbook_wins_when_it_already_has_an_answer(self):
        module_answers = {"C2C": {"SHARED-CFG-11": "USD"}}
        _local, shared, conflicts = drafts.reconcile_answers(
            ITEMS, module_answers, {"SHARED-CFG-11": "CAD"})
        self.assertEqual(shared["SHARED-CFG-11"], "CAD")
        self.assertIn("was not kept: USD", conflicts["C2C"][0])

    def test_local_answer_stays_on_its_module(self):
        module_answers = {"C2C": {"C2C-CFG-001": "CAD and USD"}}
        local, shared, conflicts = drafts.reconcile_answers(ITEMS, module_answers, {})
        self.assertEqual(local["C2C"]["C2C-CFG-001"], "CAD and USD")
        self.assertNotIn("C2C-CFG-001", shared)
        self.assertEqual(conflicts, {})

    def test_repo_checklist_shares_business_units_with_invoice_to_pay(self):
        items = drafts.load_setup_tasks()
        units = next(item for item in items if item["name"] == "Business Units")
        self.assertEqual(units["id"], "SHARED-CFG-01")
        self.assertEqual(units["modules"], ["C2C", "I2P"])
        self.assertTrue(any(item["id"] == "C2C-CFG-001" and item["modules"] == ["C2C"] for item in items))


if __name__ == "__main__":
    unittest.main()
