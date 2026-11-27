"""Module overview files stay inside that module's output folder."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
import catalog_index  # noqa: E402  (server.py put its folder on the path; the index lives here)


class ModuleOverviewFilesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for module in (server, catalog_index):   # module_output_files is in catalog_index, module_output_file in server
            self.addCleanup(setattr, module, "OUTPUT", module.OUTPUT)
            module.OUTPUT = Path(self.temp.name)
        module = server.OUTPUT / "by_application" / "OFC" / "ERP" / "C2C"
        (module / "bpmn").mkdir(parents=True)
        (module / "preview").mkdir()
        (module / ".backup").mkdir()
        (module / "ERP_C2C_review.md").write_text("review", encoding="utf-8")
        (module / "bpmn" / "C2C-BIL-01.bpmn").write_text("<xml/>", encoding="utf-8")
        (module / "preview" / "C2C-BIL-01.png").write_bytes(b"png")
        (module / ".backup" / "old.yaml").write_text("no", encoding="utf-8")
        (module / "notes.txt").write_text("no", encoding="utf-8")
        archi = server.OUTPUT / "archimate"
        archi.mkdir()
        (archi / "OFC_ERP_C2C_archimate.xml").write_text("<xml/>", encoding="utf-8")
        (archi / "OFC_ERP_I2P_archimate.xml").write_text("<xml/>", encoding="utf-8")

    def test_lists_module_files_bpmn_and_previews(self):
        files = server.module_output_files("OFC", "C2C")
        self.assertEqual(
            [item["path"] for item in files],
            ["ERP_C2C_review.md", "bpmn/C2C-BIL-01.bpmn", "preview/C2C-BIL-01.png", "archimate/OFC_ERP_C2C_archimate.xml"],
        )

    def test_rejects_paths_outside_the_module_folder(self):
        self.assertIsNone(server.module_output_file("OFC", "C2C", "../C2C/ERP_C2C_review.md"))
        self.assertIsNone(server.module_output_file("OFC", "C2C", ".backup/old.yaml"))
        self.assertIsNotNone(server.module_output_file("OFC", "C2C", "bpmn/C2C-BIL-01.bpmn"))
        self.assertIsNotNone(server.module_output_file("OFC", "C2C", "archimate/OFC_ERP_C2C_archimate.xml"))
        self.assertIsNone(server.module_output_file("OFC", "C2C", "archimate/OFC_ERP_I2P_archimate.xml"))

    def test_lists_an_application_prefixed_archimate_file(self):
        module = server.OUTPUT / "by_application" / "EAM" / "AMO" / "ATN-EAM"
        module.mkdir(parents=True)
        archi = server.OUTPUT / "archimate"
        archi.mkdir(exist_ok=True)
        (archi / "EAM_AMO_ATN-EAM_archimate.xml").write_text("<xml/>", encoding="utf-8")
        (archi / "OFC_AMO_ATN-EAM_archimate.xml").write_text("<xml/>", encoding="utf-8")
        files = server.module_output_files("EAM", "ATN-EAM")
        self.assertEqual([item["path"] for item in files], ["archimate/EAM_AMO_ATN-EAM_archimate.xml"])
        self.assertIsNotNone(server.module_output_file("EAM", "ATN-EAM", "archimate/EAM_AMO_ATN-EAM_archimate.xml"))
        self.assertIsNone(server.module_output_file("EAM", "ATN-EAM", "archimate/OFC_AMO_ATN-EAM_archimate.xml"))


if __name__ == "__main__":
    unittest.main()
