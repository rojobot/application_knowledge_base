"""rag.synonyms: whole-word, case-insensitive expansion that never touches item IDs, and a safe missing file."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.synonyms import SYNONYMS_FILE, expand, load_groups  # noqa: E402

from rag.synonyms import Group  # noqa: E402

GROUPS = [["worker", "employee", "person"], ["enter", "record"],
          Group(["on behalf of"], ["on behalf of", "for"])]


class Expand(unittest.TestCase):
    def test_inline_form_adds_the_other_members_in_place(self):
        e = expand("enter absence on behalf of a worker", GROUPS)
        self.assertEqual(e.inline, "enter or record absence on behalf of or for a worker or employee or person")
        self.assertEqual(e.extra, ["record", "for", "employee", "person"])

    def test_one_way_adds_in_one_direction_only(self):
        self.assertEqual(expand("act on behalf of a manager", GROUPS).extra, ["for"])
        self.assertEqual(expand("record an absence for an employee", GROUPS).extra,
                         ["enter", "worker", "person"])  # "for" does not gain "on behalf of"

    def test_appended_form_keeps_the_original_and_adds_the_terms_at_the_end(self):
        e = expand("record an absence for an employee", GROUPS)
        self.assertEqual(e.appended, "record an absence for an employee enter worker person")

    def test_whole_words_only_and_any_case(self):
        self.assertEqual(expand("Workers and formats", GROUPS).extra, [])
        self.assertEqual(expand("ENTER the Worker", GROUPS).extra, ["record", "employee", "person"])

    def test_members_already_in_the_query_are_not_added_again(self):
        e = expand("employee or worker", GROUPS)
        self.assertEqual(e.extra, ["person"])

    def test_item_ids_are_never_altered_or_matched_inside(self):
        e = expand("ABS-ABM-01/S04 enter", GROUPS)
        self.assertTrue(e.inline.startswith("ABS-ABM-01/S04 "))
        self.assertEqual(expand("FOR-WORKER-01", GROUPS).extra, [])
        self.assertEqual(expand("FOR-WORKER-01", GROUPS).inline, "FOR-WORKER-01")

    def test_no_match_changes_nothing(self):
        e = expand("accrual plan", GROUPS)
        self.assertEqual((e.inline, e.appended, e.extra), ("accrual plan",) * 2 + ([],))


class Load(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.yaml"
            if text is not None:
                f.write_text(text, encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                groups = load_groups(f)
        return groups, err.getvalue()

    def test_the_tracked_file_has_the_seed_groups_and_the_one_way_entry(self):
        self.assertEqual(load_groups(SYNONYMS_FILE), [
            Group(["worker", "employee", "person"], ["worker", "employee", "person"]),
            Group(["enter", "record"], ["enter", "record"]), GROUPS[2]])

    def test_missing_or_malformed_file_logs_to_stderr_and_gives_no_groups(self):
        for text in (None, "- [a, b\n", "just: a mapping\n", "- [only-one]\n", "- [a, 3]\n",
                     "groups: 3\n", "one_way: nope\n"):
            groups, err = self.load(text)
            self.assertEqual(groups, [], text)
            self.assertIn("without synonyms", err, text)

    def test_valid_file_gives_no_message(self):
        groups, err = self.load("- [a, b]\n")
        self.assertEqual((groups, err), ([Group(["a", "b"], ["a", "b"])], ""))
        groups, err = self.load("groups:\n  - [a, b]\none_way:\n  - {from: x y, add: [z]}\n")
        self.assertEqual((groups, err), ([Group(["a", "b"], ["a", "b"]), Group(["x y"], ["x y", "z"])], ""))

    def test_a_malformed_one_way_entry_is_skipped_with_a_message(self):
        groups, err = self.load("groups: []\none_way:\n  - {from: x}\n  - nope\n  - {from: p, add: [q]}\n")
        self.assertEqual(groups, [Group(["p"], ["p", "q"])])
        self.assertIn("one_way entry 1", err)
        self.assertIn("one_way entry 2", err)


if __name__ == "__main__":
    unittest.main()
