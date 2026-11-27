"""Diagram checks and drill-down: no clipped or overlapping text, clickable Mermaid boxes, and the application and
pillar overview pages."""
import contextlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import diagram_check  # noqa: E402
import rexflow  # noqa: E402
import hierarchy_overview  # noqa: E402

ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
CATALOGS = REPO / "data" / "collected" / "catalog"
MERMAID_JS = REPO / "local" / "viewer" / "static" / "mermaid.min.js"


def run_rexflow(catalog, out, formats):
    with contextlib.redirect_stdout(io.StringIO()):
        code = rexflow.main(["--catalog", str(catalog), "--roles", str(ROLES), "--out", str(out), "--formats", formats])
    assert code == 0


class TextFitTests(unittest.TestCase):
    def test_longer_text_needs_more_lines_and_narrower_boxes_need_more_height(self):
        text = "Create the transaction and enter the header, lines, distributions and sales credits"
        wide = diagram_check.needed_height(text, 300)[0]
        narrow = diagram_check.needed_height(text, 100)[0]
        self.assertLess(wide, narrow)

    def test_fit_box_widens_before_it_grows_taller(self):
        short_w, short_h = rexflow.fit_box("[S01] Start", rexflow.TASK_WIDTHS, 80)
        self.assertEqual((short_w, short_h), (130, 80))
        long_w, long_h = rexflow.fit_box("[S02] " + "Enter header details and review the distributions " * 3,
                                         rexflow.TASK_WIDTHS, 80)
        self.assertGreater(long_w, 130)
        self.assertGreaterEqual(long_h, 80)

    def test_a_process_arrow_is_taller_than_the_label_it_holds(self):
        text = "Define the purchasing clauses used on a contract"
        width, height = diagram_check.fit_figure("BusinessProcess", text, (220,), 44)
        lines, need = diagram_check.needed_height(text, width * diagram_check.SHAFT_W)
        self.assertGreaterEqual(height * diagram_check.SHAFT_H, need)
        self.assertGreaterEqual(lines, 1)

    def test_checker_flags_a_box_too_small_for_its_label(self):
        xml = ('<model xmlns="http://www.opengroup.org/xsd/archimate/3.0/" '
               'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><elements>'
               '<element identifier="e1" xsi:type="BusinessProcess"><name>A very long process name that cannot fit in a '
               'tiny box at all</name></element></elements><views><diagrams><view identifier="v" xsi:type="Diagram">'
               '<name>V</name><node identifier="n1" elementRef="e1" xsi:type="Element" x="0" y="0" w="60" h="30"/>'
               '</view></diagrams></views></model>')
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "m.xml"
            f.write_text(xml, encoding="utf-8")
            issues = diagram_check.check_archimate(f)
        self.assertTrue(any(i.startswith("CLIPPED") for i in issues))


class ArchimateFitTests(unittest.TestCase):
    def test_c2c_archimate_has_no_clipped_or_overlapping_text(self):
        with tempfile.TemporaryDirectory() as td:
            run_rexflow(CATALOGS / "c2c.yaml", td, "archimate")
            files = list((Path(td) / "archimate").rglob("*C2C_archimate.xml"))
            self.assertEqual(len(files), 1)
            self.assertEqual(diagram_check.check_archimate(files[0]), [])
            self.assert_overview_columns_hug_their_boxes(files[0])

    def assert_overview_columns_hug_their_boxes(self, path):
        ns = "{http://www.opengroup.org/xsd/archimate/3.0/}"
        root = ET.parse(path).getroot()
        view = next(v for v in root.iter(ns + "view") if "Overview" in (v.find(ns + "name").text or ""))
        areas = list(view.find(ns + "node").findall(ns + "node"))
        self.assertGreaterEqual(len(areas), 2)
        for area in areas:
            kids = list(area.findall(ns + "node"))
            if not kids:
                continue
            kid_h = sum(int(k.get("h")) for k in kids) + 8 * (len(kids) - 1)
            self.assertLessEqual(int(area.get("h")), kid_h + 80)
            top = min(int(k.get("y")) for k in kids)
            self.assertLess(top - int(area.get("y")), 80)


class MermaidDrillDownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name)
        run_rexflow(CATALOGS / "c2c.yaml", cls.out, "mermaid")
        cls.page = next((cls.out / "by_application").rglob("*C2C_review.md"))
        cls.text = cls.page.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_every_click_target_exists(self):
        self.assertEqual(diagram_check.check_links(self.page), [])

    def test_module_overview_is_a_tree_of_areas_and_l3_with_links_into_flows(self):
        overview = diagram_check.mermaid_blocks(self.page)[0]["code"]
        self.assertTrue(overview.startswith("flowchart LR"))
        self.assertIn("C2C_BIL --> C2C_BIL_01", overview)
        self.assertIn('click C2C_BIL_01 href "#flow-c2c-bil-01"', overview)
        self.assertIn('click C2C_BIL href "#area-c2c-bil"', overview)

    def test_a_step_that_names_another_process_opens_that_flow(self):
        self.assertIn('href "#flow-c2c-bil-04"', self.text)  # C2C-BIL-01 E01: "...: to C2C-BIL-04 Present Bill"
        self.assertIn("**Continues in:**", self.text)

    def test_every_step_has_a_detail_row_anchor(self):
        steps = re.findall(r'<a id="(step-[^"]+)"></a>', self.text)
        self.assertGreater(len(steps), 600)
        self.assertEqual(len(steps), len(set(steps)))

    def test_server_diagram_has_no_click_directives_by_default(self):
        cat = rexflow.load(CATALOGS / "c2c.yaml", ROLES)
        proc = next(p for _, p in rexflow.iter_processes(cat) if rexflow.is_process_flow(p))
        self.assertNotIn("click ", rexflow.mermaid_flow(cat, proc))
        self.assertIn("click ", rexflow.mermaid_flow(cat, proc, clicks=True))

    def test_continuation_is_not_invented_for_unknown_or_own_process(self):
        cat = rexflow.load(CATALOGS / "c2c.yaml", ROLES)
        proc = next(p for _, p in rexflow.iter_processes(cat) if p["id"] == "C2C-BIL-01")
        own = {"name": "Back to C2C-BIL-01 Create and Process Transactions"}
        ghost = {"name": "to C2C-ZZZ-99 Does Not Exist"}
        self.assertIsNone(rexflow.continuation_target(cat, proc, own))
        self.assertIsNone(rexflow.continuation_target(cat, proc, ghost))

    @unittest.skipUnless(diagram_check.find_browser(), "needs Edge or Chrome")
    def test_rendered_pages_have_no_overlapping_text_and_all_links(self):
        blocks = diagram_check.mermaid_blocks(self.page)[:6]  # overview, first areas and first flows
        self.assertEqual(diagram_check.check_mermaid(blocks, MERMAID_JS), [])


class RenderCheckReliabilityTests(unittest.TestCase):
    """DGM-11: the render check retries once and says why it failed (timeout, exit code and output)."""

    def run_check(self, results):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            r = results[min(len(calls), len(results)) - 1]
            if isinstance(r, Exception):
                raise r
            return r

        blocks = [{"name": "x", "code": "flowchart LR\n a-->b"}]
        with mock.patch.object(diagram_check, "find_browser", return_value="browser.exe"), \
                mock.patch.object(diagram_check.subprocess, "run", side_effect=fake_run):
            return diagram_check.check_mermaid(blocks, MERMAID_JS, timeout=7), calls

    @staticmethod
    def done(stdout="", stderr="", code=0):
        return subprocess.CompletedProcess([], code, stdout, stderr)

    def test_a_failed_first_attempt_is_retried_once(self):
        issues, calls = self.run_check([self.done("", "browser did not start", 4),
                                        self.done('{"diagrams": 1, "issues": []}')])
        self.assertEqual(issues, [])
        self.assertEqual(len(calls), 2)

    def test_a_timeout_is_reported_as_a_timeout(self):
        issues, calls = self.run_check([subprocess.TimeoutExpired("node", 7)])
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(issues), 1)
        self.assertIn("timed out after 7s", issues[0])

    def test_a_failure_reports_exit_code_and_output(self):
        issues, _ = self.run_check([self.done("", "ReferenceError: WebSocket is not defined", 4)])
        self.assertEqual(len(issues), 1)
        self.assertIn("exit code 4", issues[0])
        self.assertIn("WebSocket is not defined", issues[0])

    def test_empty_output_is_not_an_empty_message(self):
        issues, _ = self.run_check([self.done("", "", 0)])
        self.assertIn("no output", issues[0])


class HierarchyOverviewTests(unittest.TestCase):
    def test_application_and_pillar_pages_link_only_to_existing_review_pages(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            run_rexflow(CATALOGS / "c2c.yaml", out, "mermaid")
            written, missing, unreadable = hierarchy_overview.build(
                out, REPO / "data" / "collected" / "applications.yaml", CATALOGS, ROLES, "OFC", {"C2C", "I2P"})
            self.assertEqual(unreadable, [])
            names = {p.name for p in written}
            self.assertIn("OFC_overview.md", names)
            self.assertIn("ERP_overview.md", names)
            self.assertEqual(missing, ["I2P"])  # in scope for the page but its review page was not generated
            app = (out / "by_application" / "OFC" / "OFC_overview.md").read_text(encoding="utf-8")
            self.assertIn('click P_ERP href "ERP/ERP_overview.md"', app)
            self.assertIn('click M_C2C href "ERP/C2C/ERP_C2C_review.md#module-overview"', app)
            self.assertNotIn("click M_I2P", app)  # no dead link
            for page in written:
                self.assertEqual(diagram_check.check_links(page), [], page.name)
            pillar = (out / "by_application" / "OFC" / "ERP" / "ERP_overview.md").read_text(encoding="utf-8")
            self.assertIn('href "C2C/ERP_C2C_review.md#area-c2c-bil"', pillar)


if __name__ == "__main__":
    unittest.main()
