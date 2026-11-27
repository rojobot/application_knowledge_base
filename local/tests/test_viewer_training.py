"""Training files in the admin viewer: listing by module and process, and serving them safely."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
import catalog_index  # noqa: E402  (server.py put its folder on the path; the index lives here)


def touch(path: Path, data: bytes = b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for module in (server, catalog_index):   # module_training is in catalog_index, module_output_file in server
            self.addCleanup(setattr, module, "OUTPUT", module.OUTPUT)
            module.OUTPUT = Path(self.tmp.name)
        self.mod = server.OUTPUT / "by_application" / "OFC" / "ERP" / "TST"
        touch(self.mod / "Training" / "TST-01" / "Quick_Guide.pdf", b"%PDF-1")
        touch(self.mod / "Training" / "TST-01" / "~$lock.docx")
        touch(self.mod / "Training" / "TST-01" / "run.exe")
        touch(self.mod / "Training" / "STRAY-9" / "x.pdf")
        touch(self.mod / "Training" / "Module_Intro.pptx", b"deck")
        touch(self.mod / "ERP_TST_review.md", b"# r")

    def test_lists_module_and_process_files_only_for_real_processes_and_types(self):
        found = server.module_training("OFC", "TST", {"TST-01", "TST-02"})
        self.assertEqual([f["title"] for f in found["module_files"]], ["Module Intro"])
        self.assertEqual(list(found["processes"]), ["TST-01"])
        self.assertEqual([f["title"] for f in found["processes"]["TST-01"]], ["Quick Guide"])
        self.assertEqual(found["processes"]["TST-01"][0]["path"], "output/published/OFC/TST/Training/TST-01/Quick_Guide.pdf")
        self.assertEqual(found["processes"]["TST-01"][0]["size_label"], "6 B")

    def test_no_training_folder_gives_empty_lists(self):
        self.assertEqual(server.module_training("OFC", "NOPE", set()), {"module_files": [], "processes": {}})

    def test_serving_resolves_only_allowed_training_files(self):
        get = lambda rel: server.module_output_file("OFC", "TST", rel)
        self.assertIsNotNone(get("Training/TST-01/Quick_Guide.pdf"))
        self.assertIsNotNone(get("Training/Module_Intro.pptx"))
        self.assertIsNone(get("Training/TST-01/run.exe"))            # type not allowed
        self.assertIsNone(get("Training/../ERP_TST_review.md"))      # no climbing out of Training
        self.assertIsNone(get("Training/TST-01/../../ERP_TST_review.md"))
        self.assertIsNone(get("Training/a/b/c.pdf"))                 # only one level of process folder
        self.assertIsNotNone(get("ERP_TST_review.md"))               # module documents still resolve

    def test_html_and_office_files_download_instead_of_opening(self):
        self.assertIn(".html", server.TRAINING_ATTACH)
        self.assertNotIn(".pdf", server.TRAINING_ATTACH)
        self.assertNotIn(".mp4", server.TRAINING_ATTACH)

    def test_module_output_files_carry_sizes(self):
        files = server.module_output_files("OFC", "TST")
        self.assertEqual(files[0]["name"], "ERP_TST_review.md")
        self.assertEqual(files[0]["size_label"], "3 B")


if __name__ == "__main__":
    unittest.main()
