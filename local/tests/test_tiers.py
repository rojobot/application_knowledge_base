"""The tier lists in conftest.py name real test files, so a renamed file cannot drop out of its tier unnoticed."""
import unittest
from pathlib import Path

import conftest

HERE = Path(__file__).resolve().parent


class TierTests(unittest.TestCase):
    def test_every_listed_file_exists(self):
        for name in sorted(conftest.SLOW | conftest.NEEDS_DATA):
            with self.subTest(name=name):
                self.assertTrue((HERE / name).is_file())

    def test_ci_fast_files_are_in_the_fast_tier(self):
        fast = {"test_layout_placement.py", "test_rex_export.py", "test_yaml_loader.py", "test_rag_store.py",
                "test_rag_search.py", "test_rag_synonyms.py", "test_frozen_ids.py", "test_precommit_check.py",
                "test_citation_check.py", "test_tiers.py"}
        self.assertFalse(fast & (conftest.SLOW | conftest.NEEDS_DATA))
