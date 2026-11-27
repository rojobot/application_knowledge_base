import unittest
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()


class UploadHelperTests(unittest.TestCase):
    def test_safe_name_strips_paths_and_odd_characters(self):
        self.assertEqual(server.safe_upload_name("..\\..\\evil dir/My File (1).docx"), "My_File_1_.docx")
        self.assertEqual(server.safe_upload_name("../"), "")

    def test_allowed_types_exclude_executables(self):
        self.assertNotIn(".exe", server.UPLOAD_TYPES)
        self.assertIn(".docx", server.UPLOAD_TYPES)


if __name__ == "__main__":
    unittest.main()
