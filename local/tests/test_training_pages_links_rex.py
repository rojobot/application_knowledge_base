"""Training step pages (which guide page a step came from) and training links (videos and tutorials in the guides): the
generator half of test_training_pages_links.py (REX / BPH split)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "local" / "generator"))

import training_links  # noqa: E402
import training_step_pages as pages  # noqa: E402


class StepPageTests(unittest.TestCase):
    def test_steps_keep_their_order_and_take_the_best_matching_page(self):
        guide = ["Step 1 Open the Billing work area", "Step 2 Select Create Customer", "Step 3 Enter the organization name",
                 "Step 4 Click Save and Close", "Step 5 Review the audit report"]
        steps = ["Open the Billing work area", "Select Create Customer then enter the organization name", "Save and Close", "Review the audit report"]
        placed = pages.align(steps, guide)
        self.assertEqual([p for p, _ in placed], [1, 2, 4, 5])
        self.assertEqual(sorted(p for p, _ in placed), [p for p, _ in placed])

    def test_a_step_that_matches_nothing_scores_below_the_cut_off(self):
        placed = pages.align(["zzzz qqqq"], ["Step 1 Open the work area", "Step 2 Click Save"])
        self.assertLess(placed[0][1], pages.MIN_SCORE)

    def test_repeated_header_and_footer_lines_are_dropped(self):
        raw = [f"Guide Title\nStep {i} do thing {i}\nCopyright 2026\n{i}/6" for i in range(1, 7)]
        cleaned = pages.clean_pages(raw)
        self.assertTrue(all("Guide Title" not in text and "Copyright" not in text for text in cleaned))
        self.assertIn("do thing 3", cleaned[2])


class TrainingLinkTests(unittest.TestCase):
    def test_only_video_and_tutorial_links_count(self):
        self.assertTrue(training_links.is_training("https://videohub.oracle.com/media/Basics+of+X/1_abc/123"))
        self.assertTrue(training_links.is_training("https://youtu.be/WSmkCFaNdu0"))
        self.assertTrue(training_links.is_training("https://www.oracle.com/webfolder/technetwork/tutorials/obe/fusionapps/HCM/X_OBE/html/index.html"))
        self.assertFalse(training_links.is_training("https://www.oracle.com/education/"))
        self.assertFalse(training_links.is_training("https://docs.oracle.com/en/cloud/saas/index.html"))
        self.assertFalse(training_links.is_training("https://education.oracle.com/"))

    def test_titles_come_from_the_address(self):
        self.assertEqual(training_links.title_for("https://videohub.oracle.com/media/Basics+of+Knowledge/1_ee7gdtbp/294325302"),
                         "Basics of Knowledge (Oracle video)")
        self.assertIn("JWT API Authentication OBE", training_links.title_for(
            "https://www.oracle.com/webfolder/technetwork/tutorials/obe/fusionapps/HCM/JWT_API_Authentication_OBE/html/index.html"))
        self.assertEqual(training_links.title_for("https://youtu.be/abc123"), "YouTube video abc123")


if __name__ == "__main__":
    unittest.main()
