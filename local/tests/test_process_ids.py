"""Process IDs named in a step name (rexflow.process_ids): three-part and four-part IDs, leading parts, unknown IDs."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
import rexflow  # noqa: E402


def _cat():
    def proc(pid, steps=True):
        return {"id": pid, "node_type": "process", "steps": [{"id": "S01"}] if steps else []}
    return {"areas": [{"processes": [proc("ATN-EAM-PUR-03"), proc("ATN-EAM-PUR-05"), proc("C2C-BIL-02"),
                                     proc("ATN-EAM-PUR-07", steps=False)]}]}


class ProcessIdTests(unittest.TestCase):
    def test_three_part_id_is_unchanged(self):
        self.assertEqual(rexflow.process_ids("Pending: to C2C-BIL-02 Control"), ["C2C-BIL-02"])
        self.assertEqual(rexflow.process_ids("Pending: to C2C-BIL-02 Control", {"C2C-BIL-02"}), ["C2C-BIL-02"])

    def test_four_part_id_is_found_whole_when_known(self):
        self.assertEqual(rexflow.process_ids("to ATN-EAM-PUR-03 Create", {"ATN-EAM-PUR-03"}), ["ATN-EAM-PUR-03"])

    def test_four_part_id_not_cut_to_its_last_three_parts_when_known(self):
        self.assertNotIn("EAM-PUR-03", rexflow.process_ids("to ATN-EAM-PUR-03 Create", {"ATN-EAM-PUR-03"}))

    def test_leading_part_that_is_not_in_the_id_is_dropped(self):
        known = {"DSK-QSE-08"}
        self.assertEqual(rexflow.process_ids("created: to GHR-DSK-QSE-08 Create skill recommendations", known), ["DSK-QSE-08"])

    def test_longest_known_tail_wins(self):
        known = {"EAM-PUR-03", "ATN-EAM-PUR-03"}
        self.assertEqual(rexflow.process_ids("to ATN-EAM-PUR-03", known), ["ATN-EAM-PUR-03"])

    def test_unknown_token_falls_back_to_the_last_three_parts(self):
        self.assertEqual(rexflow.process_ids("to ATN-EAM-ZZZ-09 x", {"C2C-BIL-02"}), ["EAM-ZZZ-09"])
        self.assertEqual(rexflow.process_ids("to ATN-EAM-ZZZ-09 x"), ["EAM-ZZZ-09"])

    def test_text_without_an_id_names_nothing(self):
        self.assertEqual(rexflow.process_ids("Approve the purchase order", {"C2C-BIL-02"}), [])
        self.assertEqual(rexflow.process_ids(""), [])

    def test_two_ids_in_one_name(self):
        known = {"ATN-EAM-PUR-03", "C2C-BIL-02"}
        self.assertEqual(rexflow.process_ids("ATN-EAM-PUR-03 then C2C-BIL-02", known), ["ATN-EAM-PUR-03", "C2C-BIL-02"])

    def test_continuation_target_follows_a_four_part_id_that_has_a_flow(self):
        cat = _cat()
        own = {"id": "S09", "name": "Order created: to ATN-EAM-PUR-05 Update purchase orders"}
        proc = {"id": "ATN-EAM-PUR-03"}
        self.assertEqual(rexflow.continuation_target(cat, proc, own), "ATN-EAM-PUR-05")

    def test_continuation_target_ignores_a_four_part_id_without_a_flow_or_itself(self):
        cat = _cat()
        proc = {"id": "ATN-EAM-PUR-03"}
        self.assertIsNone(rexflow.continuation_target(cat, proc, {"id": "S1", "name": "to ATN-EAM-PUR-07 Skeleton"}))
        self.assertIsNone(rexflow.continuation_target(cat, proc, {"id": "S2", "name": "again ATN-EAM-PUR-03 itself"}))


if __name__ == "__main__":
    unittest.main()
