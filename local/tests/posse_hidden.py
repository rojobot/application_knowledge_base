"""A lite-site visibility that hides POSSE, for the tests of the hiding machinery on real content.

Owner 2026-11-21: the WordPress (lite) site publishes every application and its admin page decides which are shown, so
site_visibility.yaml hides nothing on any site. The tests that check pages, the CMDB, identity and the overview with an
application left out still need one hidden: these helpers read the real rules (applications.yaml and
site_visibility.yaml, POSSE's redact block included) and add lite to POSSE's hidden_in in memory.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viewer"))

from visibility import Visibility, pillars_doc  # noqa: E402


def pillars_with_posse_hidden() -> dict:
    doc = pillars_doc()
    for app in doc.get("applications") or []:
        if app["id"] == "POSSE":
            app["hidden_in"] = list(dict.fromkeys(list(app.get("hidden_in") or []) + ["lite"]))
    return doc


def posse_hidden_lite() -> Visibility:
    return Visibility.from_pillars(pillars_with_posse_hidden(), "lite")
