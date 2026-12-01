"""rag.parsers.page_map: one implementation shared with extract_guide_section, cached by sha."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(LOCAL / "generator"))

import extract_guide_section as x  # noqa: E402
from rag.parsers import page_map as pm  # noqa: E402


class Shared(unittest.TestCase):
    def test_extract_guide_section_uses_the_shared_functions(self):
        for name in ("read_pdf_texts", "printed_candidates", "build_page_map", "pdf_index_for", "common_lines",
                     "clean_page"):
            self.assertIs(getattr(x, name), getattr(pm, name), name)

    def test_cache_is_keyed_by_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            texts = ["front"] + [f"body {n}\n{n}" for n in range(1, 8)]
            with mock.patch.object(pm, "read_pdf_texts", return_value=texts) as reader:
                first = pm.load_pdf_cached(Path("guide.pdf"), "abc", cache)
                second = pm.load_pdf_cached(Path("guide.pdf"), "abc", cache)
            self.assertEqual(reader.call_count, 1)
            self.assertEqual(first, second)
            self.assertEqual(first["printed"][1], 1)
            self.assertEqual(json.loads((cache / "abc.json").read_text(encoding="utf-8"))["texts"], texts)


if __name__ == "__main__":
    unittest.main()
