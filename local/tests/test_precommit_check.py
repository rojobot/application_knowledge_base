# local/tests/test_precommit_check.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
import precommit_check as pc  # noqa: E402
import frozen_ids  # noqa: E402
import rex_export  # noqa: E402

OLD = "areas: [{id: A-B, processes: [{id: A-B-01, steps: [{id: S00}]}, {id: A-B-02}]}]\n"
NEW = "areas: [{id: A-B, processes: [{id: A-B-01, steps: [{id: S00}]}]}]\n"


class PrivateTests(unittest.TestCase):
    def test_private_folders_and_env_files_are_refused(self):
        bad = ["data/collected/answers/c2c.yaml", "data/collected/Facts/x.yaml", "server/.env",
               ".env.local", "data/collected/uploaded/a.pdf"]
        self.assertEqual(len(pc.private_problems(bad)), len(bad))

    def test_tracked_question_yaml_passes_but_rendered_editions_do_not(self):
        self.assertEqual(pc.private_problems(["data/collected/questionnaires/abs_questions.yaml"]), [])
        bad = ["data/collected/questionnaires/rendered/x.docx", "data/collected/questionnaires/x.docx",
               "data/collected/questionnaires/archive/old.yaml", "questionnaires/x.xlsx"]
        self.assertEqual(len(pc.private_problems(bad)), len(bad))
        self.assertEqual(pc.private_problems(["questionnaires/q.yaml"]), [])

    def test_source_uploaded_index_and_legacy_root_folders_are_refused(self):
        bad = ["data/collected/source/g.txt", "data/uploaded/a.pdf", "data/index/x.db", "answers/a.yaml",
               "facts/f.yaml", "uploads/u.pdf", "source/s.txt"]
        self.assertEqual(len(pc.private_problems(bad)), len(bad))
        self.assertEqual(pc.private_problems(["data/uploaded/.gitkeep"]), [])

    def test_ordinary_paths_pass(self):
        self.assertEqual(pc.private_problems(["data/collected/catalog/c2c.yaml", "local/generator/x.py",
                                              "docs/policy_notes_for_devs.md", ".github/workflows/ci.yml"]), [])


class SharedTupleTests(unittest.TestCase):
    def test_private_tuple_matches_the_export_guard(self):
        self.assertEqual(pc.PRIVATE, rex_export.PRIVATE)


class RemovedIdTests(unittest.TestCase):
    def test_id_moved_between_staged_catalogs_is_not_missing(self):
        moved = "areas: [{id: A-B, processes: [{id: A-B-01, steps: [{id: S00}]}]}]\n"
        other_old = "areas: [{id: C-D, processes: [{id: C-D-01}]}]\n"
        other_new = "areas: [{id: C-D, processes: [{id: C-D-01}, {id: A-B-02}]}]\n"
        probs = pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, moved),
                                        "data/collected/catalog/c.yaml": (other_old, other_new)}, set())
        self.assertEqual(probs, [])

    def test_removed_process_is_refused(self):
        probs = pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, NEW)}, set())
        self.assertEqual(len(probs), 1)
        self.assertIn("A-B-02", probs[0])

    def test_retired_removal_and_new_files_pass(self):
        self.assertEqual(pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, NEW)}, {"A-B-02"}), [])
        self.assertEqual(pc.removed_id_problems({"data/collected/catalog/a.yaml": (None, NEW)}, set()), [])

    def test_deleted_catalog_needs_every_id_retired(self):
        probs = pc.removed_id_problems({"data/collected/catalog/a.yaml": (OLD, None)}, set())
        self.assertEqual(len(probs), 4)


class _R:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "", code


class MainTests(unittest.TestCase):
    def test_staged_deletion_of_a_catalog_without_retirement_exits_1(self):
        def run(cmd, **kw):
            args = cmd[3:]
            if args[0] == "diff":
                self.assertIn("--no-renames", args)
                return _R("data/collected/catalog/a.yaml\n")
            if args[:2] == ["show", "HEAD:data/collected/catalog/a.yaml"]:
                return _R(OLD)
            return _R("", 128)   # staged copy and retired file absent
        self.assertEqual(pc.main(run=run), 1)

    def test_unstaging_a_working_paper_is_allowed_but_adding_one_is_not(self):
        def make(filt_files):
            def run(cmd, **kw):
                args = cmd[3:]
                if args[0] == "diff":
                    return _R(filt_files["ACMR" if "--diff-filter=ACMR" in args else "ACMRD"])
                return _R("", 128)
            return run
        removal = {"ACMR": "", "ACMRD": "data/collected/answers/c2c.yaml\n"}
        self.assertEqual(pc.main(run=make(removal)), 0)
        addition = {"ACMR": "data/collected/answers/c2c.yaml\n", "ACMRD": "data/collected/answers/c2c.yaml\n"}
        self.assertEqual(pc.main(run=make(addition)), 1)

    def test_failed_git_listing_exits_1(self):
        self.assertEqual(pc.main(run=lambda cmd, **kw: _R("", 128)), 1)


class MissingIdsTests(unittest.TestCase):
    def test_missing_ids(self):
        self.assertEqual(frozen_ids.missing_ids({"a", "b", "c"}, {"a"}, {"c"}), ["b"])
