import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
import frozen_ids  # noqa: E402

CAT = {"guide": {"id": "ABS"}, "areas": [{"id": "ABS-AMI", "processes": [
    {"id": "ABS-AMI-01", "steps": [{"id": "S00"}, {"id": "S01"}, {"id": "E01"}]},
    {"id": "ABS-AMI-02"}]}]}


class CatalogIdsTests(unittest.TestCase):
    def test_areas_processes_and_steps_are_listed(self):
        self.assertEqual(frozen_ids.catalog_ids(CAT), {
            "ABS-AMI", "ABS-AMI-01", "ABS-AMI-02", "ABS-AMI-01/S00", "ABS-AMI-01/S01", "ABS-AMI-01/E01"})

    def test_published_ids_reads_every_catalog_and_skips_subfolders(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "abs.yaml").write_text("areas: [{id: A-B, processes: [{id: A-B-01}]}]\n", encoding="utf-8")
            (Path(d) / "crosswalk").mkdir()
            (Path(d) / "crosswalk" / "x.yaml").write_text("areas: [{id: X-Y}]\n", encoding="utf-8")
            self.assertEqual(frozen_ids.published_ids(Path(d)), {"A-B", "A-B-01"})

    def test_retired_ids_missing_file_is_empty(self):
        self.assertEqual(frozen_ids.retired_ids(Path("no/such/file.yaml")), set())

    def test_retired_ids_reads_the_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "retired_ids.yaml"
            p.write_text("retired:\n  ABS-AMI-02: {date: 2026-12-12, note: merged into ABS-AMI-01}\n", encoding="utf-8")
            self.assertEqual(frozen_ids.retired_ids(p), {"ABS-AMI-02"})


class IdProblemsTests(unittest.TestCase):
    def test_unchanged_and_added_ids_pass(self):
        self.assertEqual(frozen_ids.id_problems({"A"}, {"A", "B"}, set()), [])

    def test_a_removed_id_without_retirement_is_a_problem(self):
        self.assertEqual(frozen_ids.id_problems({"A", "B"}, {"A"}, set()),
                         ["B: published before, now missing, and not in data/collected/retired_ids.yaml"])

    def test_a_retired_removal_passes(self):
        self.assertEqual(frozen_ids.id_problems({"A", "B"}, {"A"}, {"B"}), [])

    def test_a_retired_id_in_use_again_is_a_problem(self):
        self.assertEqual(frozen_ids.id_problems(set(), {"B"}, {"B"}),
                         ["B: retired in data/collected/retired_ids.yaml and must not be reused"])
