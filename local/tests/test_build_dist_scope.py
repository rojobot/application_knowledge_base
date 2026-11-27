"""The laptop package puts the empty scope files at data/collected/scope, not under a doubled data path."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

import build_dist  # noqa: E402


class BuildDistScopeTests(unittest.TestCase):
    def test_scope_files_land_at_the_package_data_root(self):
        saved = (build_dist.DEST_ROOT, build_dist.LOCAL, build_dist.DATA)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dist"
            build_dist.DEST_ROOT = root
            build_dist.LOCAL = root / "local"
            build_dist.DATA = root / "data" / "collected"
            try:
                build_dist.main()
            finally:
                build_dist.DEST_ROOT, build_dist.LOCAL, build_dist.DATA = saved
            scope = root / "data" / "collected" / "scope"
            self.assertTrue((scope / "process_flags.yaml").is_file())
            self.assertTrue((scope / "scope_changes.jsonl").is_file())
            self.assertFalse((root / "data" / "collected" / "data").exists())


if __name__ == "__main__":
    unittest.main()
