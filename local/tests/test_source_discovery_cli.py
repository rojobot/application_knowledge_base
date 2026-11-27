"""Command-line contract for configured source discovery."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "generator"))

import run_source_discovery  # noqa: E402


class SourceDiscoveryCliTests(unittest.TestCase):
    def test_help_requires_application_and_module_request_shape(self):
        result = subprocess.run(
            [sys.executable, "generator/run_source_discovery.py", "--help"],
            cwd=REPO,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--application", result.stdout)
        self.assertIn("--module", result.stdout)
        self.assertIn("--download", result.stdout)

    def test_default_state_follows_custom_config_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "discovery_sources.yaml"
            self.assertEqual(
                run_source_discovery.state_path_for(config, None),
                Path(tmp).resolve() / "source/.discovery_state.json",
            )


if __name__ == "__main__":
    unittest.main()
