"""Non-process catalog entries remain visible without generating L4 process flows."""
import contextlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from openpyxl import Workbook, load_workbook

REPO = Path(__file__).resolve().parents[2]
GENERATOR = REPO / "local" / "generator"
sys.path.insert(0, str(GENERATOR))

import rexflow  # noqa: E402


class FlowScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog_path = REPO / "data" / "collected" / "catalog" / "pyc.yaml"
        cls.roles_path = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
        cls.catalog = rexflow.load(cls.catalog_path, cls.roles_path)
        cls.reference = next(
            p for _, p in rexflow.iter_processes(cls.catalog) if p["id"] == "PYC-RPT-02"
        )
        cls.process = next(
            p for _, p in rexflow.iter_processes(cls.catalog)
            if rexflow.is_process_flow(p)
        )

    def test_reference_steps_are_not_classified_as_process_flow(self):
        self.assertEqual(self.reference["node_type"], "reference")
        self.assertEqual(len(self.reference["steps"]), 9)
        self.assertFalse(rexflow.is_process_flow(self.reference))
        self.assertTrue(
            rexflow.is_process_flow(
                {"node_type": "process", "steps": [{"id": "S01"}]}
            )
        )

    def test_generated_outputs_exclude_reference_flow_but_retain_reference_entry(self):
        process_flow_ids = {
            p["id"] for _, p in rexflow.iter_processes(self.catalog)
            if rexflow.is_process_flow(p)
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            mod = out / "by_application" / "OFC" / "HCM" / "PYC"
            mod.mkdir(parents=True)
            legacy = Workbook()
            sheet = legacy.active
            sheet.title = "Process Catalog"
            sheet.append(["Catalog ID", "L3 Process", "L4 Step", "Fit Status"])
            sheet.append(["PYC-RPT-02", "Common Report Features", "", "Gap"])
            legacy.save(mod / "PYC_fit_gap.xlsx")
            legacy.close()
            (mod / "PYC_review.md").write_text("earlier review", encoding="utf-8")
            (mod / "PYC_process_flows.vsdx").write_bytes(b"earlier visio")
            with contextlib.redirect_stdout(io.StringIO()):
                result = rexflow.main([
                    "--catalog", str(self.catalog_path),
                    "--roles", str(self.roles_path),
                    "--out", str(out),
                    "--formats", "xlsx,archimate,mermaid,bpmn,vsdx,preview",
                ])
            self.assertEqual(result, 0)

            bpmn_ids = {path.stem for path in (mod / "bpmn").glob("*.bpmn")}
            self.assertEqual(bpmn_ids, process_flow_ids)
            self.assertNotIn("PYC-RPT-02", bpmn_ids)
            preview_ids = {path.stem for path in (mod / "preview").glob("*.png")}
            self.assertEqual(preview_ids, process_flow_ids)

            review = (mod / "HCM_PYC_review.md").read_text(encoding="utf-8")
            self.assertIn("PYC-RPT-02 Common Report Features (reference)", review)
            self.assertNotIn("### PYC-RPT-02 Common Report Features — status:", review)
            self.assertFalse((mod / "PYC_review.md").exists())
            self.assertFalse((mod / "PYC_process_flows.vsdx").exists())
            self.assertFalse((mod / "PYC_fit_gap.xlsx").exists())

            workbook = load_workbook(mod / "HCM_PYC_fit_gap.xlsx", read_only=True, data_only=True)
            try:
                workbook_values = {
                    str(cell.value)
                    for sheet in workbook.worksheets
                    for row in sheet.iter_rows()
                    for cell in row
                    if cell.value is not None
                }
            finally:
                workbook.close()
            self.assertIn("PYC-RPT-02", workbook_values)
            self.assertIn("Gap", workbook_values)

            with zipfile.ZipFile(mod / "HCM_PYC_process_flows.vsdx") as vsdx:
                pages_xml = vsdx.read("visio/pages/pages.xml").decode("utf-8")
            self.assertNotIn('Name="PYC-RPT-02"', pages_xml)

            archimate = (out / "archimate" / "OFC_HCM_PYC_archimate.xml").read_text(encoding="utf-8")
            self.assertIn("PYC-RPT-02", archimate)
            self.assertNotIn("PYC-RPT-02-S01", archimate)
            self.assertNotIn('viewRef ref="id-view-PYC_RPT_02"', archimate)
            self.assertIn(self.process["steps"][0]["full_id"], archimate)
            self.assertIn(
                f'viewRef ref="id-view-{self.process["id"].replace("-", "_")}"',
                archimate,
            )

        self.assertEqual(len(self.reference["steps"]), 9)


if __name__ == "__main__":
    unittest.main()
