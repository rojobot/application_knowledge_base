"""The laptop app (REX admin tool) shows the attestation line on the process page: its own static/app.js and app.css.
The Hub's copy is checked in test_integrations_page.py."""
import unittest
from pathlib import Path

VIEWER = Path(__file__).resolve().parents[1] / "viewer"


def read(path):
    return path.read_text(encoding="utf-8")


class LaptopAppAttestationTests(unittest.TestCase):
    def test_the_laptop_app_shows_the_attestation_line(self):
        self.assertIn("attestationLine(proc,", read(VIEWER / "static" / "app.js"))
        self.assertIn(".attest-line", read(VIEWER / "static" / "app.css"))


if __name__ == "__main__":
    unittest.main()
