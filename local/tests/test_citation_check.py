import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import citation_check as cc  # noqa: E402

PAGES = ["Front matter", "Manage absence plans\nCreate an absence plan and enter the accrual rules\n1",
         "Approve absence requests\nRoute the request to the line manager for approval\n2"]
PRINTED = [None, 1, 2]


def cat(steps, status="l4-draft", refs=None):
    return {"guide": {"id": "ABS", "source_file": "x.pdf"}, "refs": refs or {},
            "areas": [{"id": "ABS-A", "processes": [{"id": "ABS-A-01", "status": status, "steps": steps}]}]}


class ScoreTests(unittest.TestCase):
    def test_matching_page_scores_high_and_other_page_low(self):
        idf = cc.idf_weights(PAGES)
        self.assertGreater(cc.step_score("Create the accrual rules", PAGES[1], idf), 0.6)
        self.assertLess(cc.step_score("Create the accrual rules", PAGES[2], idf), 0.2)

    def test_step_with_no_scorable_words_scores_one(self):
        self.assertEqual(cc.step_score("Go on", PAGES[1], cc.idf_weights(PAGES)), 1.0)


class CheckCatalogTests(unittest.TestCase):
    def test_right_page_passes_and_page_outside_the_guide_is_flagged(self):
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Route the request to the line manager", "page": 1}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual([(r["step"], r["reason"]) for r in rows], [])   # page 1 + next page 2 covers it
        # pdf_index_for estimates an unmapped page from the offset; page 99 lands past the end of the guide
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Route the request to the line manager", "page": 99}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual(rows[0]["reason"], "printed page not in the guide")

    def test_unrelated_text_is_flagged_low_score(self):
        rows = cc.check_catalog(cat([{"id": "S01", "name": "Reconcile supplier invoices", "page": 1}]),
                                PAGES, PRINTED, 0.34)
        self.assertEqual(rows[0]["reason"], "low match")
        self.assertEqual(rows[0]["process"], "ABS-A-01")

    def test_reviewed_processes_and_events_are_skipped(self):
        steps = [{"id": "S00", "name": "Start: x", "type": "startEvent", "page": 1},
                 {"id": "S01", "name": "Reconcile supplier invoices", "page": 1}]
        self.assertEqual(cc.check_catalog(cat(steps, status="reviewed"), PAGES, PRINTED, 0.34), [])
        self.assertEqual(len(cc.check_catalog(cat(steps), PAGES, PRINTED, 0.34)), 1)


class RefTests(unittest.TestCase):
    def test_cited_ref_without_release_or_url_is_flagged(self):
        c = cat([{"id": "S01", "name": "x", "ref": "nv"}], refs={"nv": {"title": "Navigator", "url": "https://x"}})
        self.assertEqual([r["reason"] for r in cc.ref_problems(c)], ["ref nv has no release"])

    def test_uncited_ref_is_ignored(self):
        self.assertEqual(cc.ref_problems(cat([], refs={"nv": {"title": "x"}})), [])
