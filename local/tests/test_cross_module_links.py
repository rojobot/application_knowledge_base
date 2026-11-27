"""DGM-01 / DGM-02: a box that names a process in another module opens that module's review page; a box with no
target is listed on the page instead of being left as a dead link."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import diagram_check  # noqa: E402
import rexflow  # noqa: E402

ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
CATALOGS = REPO / "data" / "collected" / "catalog"


def generate(catalog, out):
    with contextlib.redirect_stdout(io.StringIO()):
        assert rexflow.main(["--catalog", str(catalog), "--roles", str(ROLES), "--out", str(out), "--formats", "mermaid"]) == 0
    return next((Path(out) / "by_application").rglob(f"*{Path(catalog).stem.upper()}_review.md"))


class CrossModuleLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        out = Path(cls.temp.name)
        cls.pyc_first = generate(CATALOGS / "pyc.yaml", out)       # target module generated before the source module
        cls.ghr = generate(CATALOGS / "ghr.yaml", out)
        cls.text = cls.ghr.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_hand_over_to_another_module_links_to_its_review_page(self):
        # GHR-EMP-12 E01: "Eligible job recorded: to PYC-CAL-01 Element Entries for the pay difference"
        self.assertIn('href "../PYC/HCM_PYC_review.md#flow-pyc-cal-01"', self.text)
        self.assertIn("[PYC-CAL-01](../PYC/HCM_PYC_review.md#flow-pyc-cal-01) (from E01)", self.text)

    def test_every_click_target_exists_including_other_files(self):
        self.assertEqual(diagram_check.check_links(self.ghr), [])

    def test_unknown_target_is_listed_not_linked(self):
        # DSK-ENA-01 E01 names GHR-ENA-02, which is in no catalog
        with tempfile.TemporaryDirectory() as td:
            page = generate(CATALOGS / "dsk.yaml", td)
            text = page.read_text(encoding="utf-8")
            self.assertIn("## References that could not be linked", text)
            self.assertIn("| DSK-ENA-01-E01 | GHR-ENA-02 | - | the process ID is not in any catalog |", text)
            self.assertNotIn("flow-ghr-ena-02", text)
            self.assertEqual(diagram_check.check_links(page), [])
        self.assertNotIn("## References that could not be linked", self.text)  # all three PYC targets resolved

    def test_target_page_not_generated_is_listed_not_linked(self):
        with tempfile.TemporaryDirectory() as td:
            page = generate(CATALOGS / "ghr.yaml", td)  # PYC was not generated here
            text = page.read_text(encoding="utf-8")
            self.assertNotIn("HCM_PYC_review.md", text)
            self.assertIn("PYC review page with that flow has not been generated", text)
            self.assertEqual(diagram_check.check_links(page), [])

    def test_stray_catalog_copy_is_not_indexed(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "aaa.yaml").write_text("guide: {id: AAA}\nareas:\n- id: AAA-X\n  processes:\n"
                                        "  - {id: AAA-X-01, node_type: process, steps: [{id: S1}]}\n", encoding="utf-8")
            (d / "aaa-copy.yaml").write_text("guide: {id: AAA}\nareas:\n- id: AAA-Y\n  processes:\n"
                                             "  - {id: AAA-Y-01, node_type: process, steps: [{id: S1}]}\n", encoding="utf-8")
            idx = rexflow.reference_index(d)
            self.assertEqual(idx["flows"], {"AAA-X-01": "AAA"})


class ModuleServiceAndViewerLinkTests(unittest.TestCase):
    def test_app_service_naming_another_module_opens_its_overview(self):
        # C2C-PAY-07 S45: app_service "Channel Revenue Management", the exact name of module CRV
        with tempfile.TemporaryDirectory() as td:
            generate(CATALOGS / "crv.yaml", td)
            page = generate(CATALOGS / "c2c.yaml", td)
            text = page.read_text(encoding="utf-8")
            self.assertRegex(text, r'click S45 href "[^"]*CRV_review\.md#module-overview"')
            self.assertEqual(diagram_check.check_links(page), [])

    def test_module_service_without_the_target_page_is_listed(self):
        with tempfile.TemporaryDirectory() as td:
            text = generate(CATALOGS / "c2c.yaml", td).read_text(encoding="utf-8")
            self.assertIn("| C2C-PAY-07-S45 | CRV | CRV | CRV review page has not been generated |", text)

    def test_viewer_diagram_links_a_hand_over_to_the_target_process_by_id(self):
        cat = rexflow.load(CATALOGS / "c2c.yaml", ROLES)
        proc = next(p for _, p in rexflow.iter_processes(cat) if p["id"] == "C2C-BIL-01")
        code = rexflow.mermaid_flow(cat, proc, clicks=True, handovers=rexflow.Handovers(cat, viewer=True))
        self.assertIn('href "#C2C-BIL-04"', code)
        self.assertNotIn("#step-", code)  # the viewer has no step-detail anchors

    def test_viewer_diagram_links_across_modules(self):
        cat = rexflow.load(CATALOGS / "ghr.yaml", ROLES)
        proc = next(p for _, p in rexflow.iter_processes(cat) if p["id"] == "GHR-EMP-12")
        code = rexflow.mermaid_flow(cat, proc, clicks=True, handovers=rexflow.Handovers(cat, viewer=True))
        self.assertIn('href "#PYC-CAL-01"', code)


if __name__ == "__main__":
    unittest.main()
