import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "local" / "generator"))

from l4_scope_audit import (  # noqa: E402
    atomic_write_text,
    align_scope,
    inspect_downloaded_modules,
    load_scope,
    missing_bpmn,
    write_scope,
)


class L4ScopeAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.root = self.repo / "data" / "collected"
        self.root.mkdir(parents=True)
        (self.root / "catalog").mkdir()
        (self.root / "source" / "oracle_pdf").mkdir(parents=True)
        (self.root / "scope").mkdir(parents=True)
        (self.root / "discovery.yaml").write_text(
            "catalogs:\n  - catalog: catalog/abc.yaml\n",
            encoding="utf-8",
        )
        (self.root / "catalog" / "abc.yaml").write_text(
            """
guide:
  id: ABC
  source_file: abc.pdf
areas:
  - id: ABC-AREA
    processes:
      - id: ABC-AREA-01
        node_type: process
        steps:
          - {id: S01, type: startEvent}
      - id: ABC-AREA-02
        node_type: process
      - id: ABC-AREA-03
        node_type: reference
""".lstrip(),
            encoding="utf-8",
        )
        (self.root / "source" / "oracle_pdf" / "abc.pdf").write_bytes(b"pdf")
        self.flags_path = self.root / "scope" / "process_flags.yaml"
        self.flags_path.write_text(
            """
processes:
  ABC-AREA-01: {in_scope: true, admin_only: false}
  ABC-AREA-02: {in_scope: true, admin_only: true}
steps_out:
  - ABC-AREA-01/S02
""".lstrip(),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_downloaded_processes_are_classified_by_nonempty_steps(self):
        coverage = inspect_downloaded_modules(self.root)
        self.assertEqual(1, len(coverage))
        self.assertEqual(("ABC-AREA-01",), coverage[0].with_l4)
        self.assertEqual(("ABC-AREA-02",), coverage[0].without_l4)

    def test_missing_l4_is_out_of_scope_and_other_settings_survive(self):
        coverage = inspect_downloaded_modules(self.root)
        flags, steps_out = load_scope(self.flags_path)
        aligned, changed = align_scope(flags, coverage)

        self.assertEqual(1, changed)
        self.assertFalse(aligned["ABC-AREA-02"]["in_scope"])
        self.assertTrue(aligned["ABC-AREA-02"]["admin_only"])
        self.assertTrue(aligned["ABC-AREA-01"]["in_scope"])

        write_scope(self.flags_path, aligned, steps_out)
        persisted = yaml.safe_load(self.flags_path.read_text(encoding="utf-8"))
        self.assertFalse(persisted["processes"]["ABC-AREA-02"]["in_scope"])
        self.assertTrue(persisted["processes"]["ABC-AREA-02"]["admin_only"])
        self.assertEqual(["ABC-AREA-01/S02"], persisted["steps_out"])

    def test_catalog_without_local_primary_source_is_not_downloaded(self):
        (self.root / "source" / "oracle_pdf" / "abc.pdf").unlink()
        self.assertEqual([], inspect_downloaded_modules(self.root))

    def test_missing_generated_bpmn_is_reported(self):
        coverage = inspect_downloaded_modules(self.root)
        self.assertEqual(["ABC-AREA-01"], missing_bpmn(self.root, coverage))

        bpmn = self.repo / "dist" / "web" / "output" / "by_application" / "OFC" / "UNASSIGNED" / "ABC" / "bpmn" / "ABC-AREA-01.bpmn"
        bpmn.parent.mkdir(parents=True)
        bpmn.write_text("<definitions />", encoding="utf-8")
        self.assertEqual([], missing_bpmn(self.root, coverage))

    def test_atomic_text_write_replaces_existing_content(self):
        report = self.root / "reviews" / "report.md"
        atomic_write_text(report, "first\n")
        atomic_write_text(report, "second\n")
        self.assertEqual("second\n", report.read_text(encoding="utf-8"))
        self.assertEqual([], list(report.parent.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
