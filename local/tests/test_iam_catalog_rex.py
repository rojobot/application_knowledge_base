# local/tests/test_iam_catalog_rex.py
"""The REX half of test_iam_catalog.py: the ISC catalog's backlog row records the identity provider decision (ISC-01).
docs/BACKLOG.md is REX's discovery backlog, so this check lives in REX only."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKLOG = REPO / "docs" / "BACKLOG.md"


class IamBacklogTests(unittest.TestCase):
    def test_the_backlog_records_the_decision(self):
        backlog = BACKLOG.read_text(encoding="utf-8")
        self.assertIn("identity provider decided 2026-11-08: Microsoft Entra ID, ISC-01", backlog)
        self.assertNotIn("ISC and RMC (identity provider decision)", backlog)


if __name__ == "__main__":
    unittest.main()
