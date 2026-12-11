"""layout reads data/collected/applications.yaml once and reuses it until the file changes. The viewer's role list calls
module_dir once per module and role; parsing the file on every call made INDEX.reload() take minutes."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))

import layout  # noqa: E402

DOC = """applications:
  - id: OFC
    name: Oracle Fusion Cloud
    pillars:
      - id: ERP
        modules: [C2C]
"""


class PlacementCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "applications.yaml"
        self.path.write_text(DOC, encoding="utf-8")
        patcher = mock.patch.object(layout, "APPLICATIONS", self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_file_is_parsed_once_for_many_lookups(self):
        with mock.patch.object(layout, "load_yaml", wraps=layout.load_yaml) as parse:
            for _ in range(50):
                self.assertEqual(layout.module_dir("C2C", Path("out")), Path("out/by_application/OFC/ERP/C2C"))
                self.assertEqual(layout.application_name("OFC"), "Oracle Fusion Cloud")
        self.assertEqual(parse.call_count, 1)

    def test_a_changed_file_is_read_again(self):
        self.assertEqual(layout.pillar_of("C2C"), "ERP")
        self.path.write_text(DOC.replace("id: ERP", "id: SCM"), encoding="utf-8")
        st = self.path.stat()
        os.utime(self.path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
        self.assertEqual(layout.pillar_of("C2C"), "SCM")

    def test_unlisted_module_falls_back(self):
        self.assertEqual(layout.application_of("ZZZ"), "OFC")
        self.assertEqual(layout.pillar_of("ZZZ"), layout.UNASSIGNED)


if __name__ == "__main__":
    unittest.main()
