# local/tests/test_scope_location.py
from pathlib import Path
import unittest

from viewer_import import load_viewer_server

REPO = Path(__file__).resolve().parents[2]


class ScopeLocationTests(unittest.TestCase):
    def test_flags_are_rex_content(self):
        self.assertTrue((REPO / "data" / "collected" / "scope" / "process_flags.yaml").is_file())

    def test_readers_name_the_new_place(self):
        text = (REPO / "local" / "generator" / "rexflow.py").read_text(encoding="utf-8")
        self.assertNotIn('"process_flags.yaml"', text.replace('"scope" / "process_flags.yaml"', ""))
        flags = load_viewer_server().FLAGS
        self.assertEqual((flags.parent.name, flags.name), ("scope", "process_flags.yaml"))


if __name__ == "__main__":
    unittest.main()
