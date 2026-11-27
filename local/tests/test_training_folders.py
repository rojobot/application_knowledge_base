import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))

import training_folders  # noqa: E402


CATALOG = {"guide": {"id": "C2C"}, "areas": [{"id": "A", "processes": [{"id": "C2C-BIL-01"}, {"id": "C2C-BIL-02"}]}]}


class TrainingFolderTests(unittest.TestCase):
    def test_creates_one_folder_per_process_and_leaves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            created, orphaned = training_folders.ensure_training_folders(CATALOG, out)
            self.assertEqual(sorted(p.name for p in created), ["C2C-BIL-01", "C2C-BIL-02"])
            self.assertEqual(orphaned, [])
            root = out / "by_application" / "OFC" / "ERP" / "C2C" / "Training"
            self.assertTrue((root / "C2C-BIL-01").is_dir())
            (root / "C2C-BIL-01" / "guide.pdf").write_bytes(b"x")
            (root / "OLD-01").mkdir()
            created, orphaned = training_folders.ensure_training_folders(CATALOG, out)
            self.assertEqual(created, [])
            self.assertEqual([p.name for p in orphaned], ["OLD-01"])
            self.assertTrue((root / "C2C-BIL-01" / "guide.pdf").is_file())
            self.assertTrue((root / "OLD-01").is_dir())

    def test_dry_run_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            created, _ = training_folders.ensure_training_folders(CATALOG, Path(tmp), dry_run=True)
            self.assertEqual(len(created), 2)
            self.assertFalse((Path(tmp) / "by_application").exists())

    def test_a_new_process_gets_its_folder_on_the_next_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            training_folders.ensure_training_folders(CATALOG, Path(tmp))
            bigger = {"guide": {"id": "C2C"}, "areas": [{"id": "A", "processes": CATALOG["areas"][0]["processes"] + [{"id": "C2C-BIL-03"}]}]}
            created, _ = training_folders.ensure_training_folders(bigger, Path(tmp))
            self.assertEqual([p.name for p in created], ["C2C-BIL-03"])


if __name__ == "__main__":
    unittest.main()
