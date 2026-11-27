import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "viewer"))
import content_root  # noqa: E402


class ContentRootTests(unittest.TestCase):
    def test_environment_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(content_root.resolve({"BPH_CONTENT": tmp}), Path(tmp))

    def test_content_folder_with_manifest_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "content").mkdir()
            (Path(tmp) / "content" / "manifest.json").write_text("{}", encoding="utf-8")
            self.assertEqual(content_root.resolve({}, repo=Path(tmp)), Path(tmp) / "content")

    def test_falls_back_to_data_collected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(content_root.resolve({}, repo=Path(tmp)), Path(tmp) / "data" / "collected")

    def test_docs_come_from_the_export_when_content_is_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            export, repo = Path(tmp) / "export", Path(tmp) / "repo"
            export.mkdir()
            self.assertFalse(content_root.is_export(export))
            self.assertEqual(content_root.docs_root(export, repo=repo), repo / "docs")
            (export / "manifest.json").write_text("{}", encoding="utf-8")
            self.assertTrue(content_root.is_export(export))
            self.assertEqual(content_root.docs_root(export, repo=repo), export / "docs")


if __name__ == "__main__":
    unittest.main()
