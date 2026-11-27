"""REX holds no Hub (BPH) code (spec 2026-11-18-rex-bph-split-design.md, step 2). After the split, nothing of the Hub
may come back into this repository: the static site, the WordPress plugin, the deploy and sync tools, content/.
In the combined repository (tools/split/manifest.yaml present) there is nothing to check, so the test skips."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPLIT = REPO / "tools" / "split" / "manifest.yaml"

BPH_PATHS = ("wordpress", "local/wordpress", "local/viewer/web", "local/viewer/export_static.py",
             "local/viewer/app_visibility.py", "local/viewer/sync_content.py", "content", "media")
BPH_MODULES = ("export_static", "app_visibility", "sync_content", "deploy_wp")
IMPORT = re.compile(r"^\s*(?:import|from)\s+(" + "|".join(BPH_MODULES) + r")\b", re.M)


@unittest.skipIf(SPLIT.exists(), "the combined repository still holds both sides")
class NoBphCodeTests(unittest.TestCase):
    def test_no_bph_folder_or_script_is_present(self):
        self.assertEqual([p for p in BPH_PATHS if (REPO / p).exists()], [])

    def test_no_python_file_imports_a_bph_module(self):
        bad = []
        for path in REPO.rglob("*.py"):
            parts = path.relative_to(REPO).parts
            if any(p.startswith(".") or p in ("node_modules", "__pycache__") for p in parts):
                continue
            if path.name == Path(__file__).name:
                continue
            for match in IMPORT.finditer(path.read_text(encoding="utf-8", errors="replace")):
                bad.append(f"{path.relative_to(REPO).as_posix()}: {match.group(1)}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
