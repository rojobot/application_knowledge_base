"""Layer rules for the XAP-RPT catalog (Microsoft Fabric reporting, MDM and Purview control, proposal 2026-11-07)."""
from pathlib import Path

import pytest
import yaml

CAT = Path(__file__).resolve().parents[2] / "data" / "collected" / "catalog" / "xap-rpt.yaml"
SOURCE_LANES = {"SYS_GL", "SYS_EAM", "SYS_UKG", "SYS_D365", "SYS_POSSE"}


@pytest.fixture(scope="module")
def cat():
    return yaml.safe_load(CAT.read_text(encoding="utf-8"))


def processes(cat, area_suffix=None):
    for area in cat["areas"]:
        if area_suffix is None or area["id"].endswith(area_suffix):
            yield from area["processes"]


def notes_of(p):
    return " ".join(s.get("notes", "") for s in p["steps"])


def test_every_step_has_a_known_ref(cat):
    for p in processes(cat):
        for s in p["steps"]:
            assert s.get("ref") in cat["refs"], (p["id"], s["id"])


def test_every_process_is_a_reviewable_proposal(cat):
    for p in processes(cat):
        assert p["status"] == "l4-draft" and p["relevance"] == "review", p["id"]


def test_only_bronze_and_mds_touch_application_lanes(cat):
    for p in processes(cat):
        if p["id"].startswith(("XAP-RPT-BRZ", "XAP-RPT-MDS")):
            continue
        assert not {s["lane"] for s in p["steps"]} & SOURCE_LANES, p["id"]


def test_one_bronze_feed_per_source(cat):
    found = sorted(next(iter({s["lane"] for s in p["steps"]} & SOURCE_LANES)) for p in processes(cat, "-BRZ"))
    assert found == sorted(SOURCE_LANES)


def test_mds_publishes_golden_records_with_tbd_subscribers(cat):
    for p in processes(cat, "-MDS"):
        assert "open question 8" in p["notes"], p["id"]   # unconfirmed: points to the numbered open question
        assert any(s["type"] == "exclusiveGateway" for s in p["steps"]), p["id"]
        assert "XAP-RPT-SLV-" in notes_of(p), p["id"]


def test_purview_governs_every_gov_flow(cat):
    for p in processes(cat, "-GOV"):
        assert "SYS_PURVIEW" in {s["lane"] for s in p["steps"]}, p["id"]


def test_access_requests_route_through_purview(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-OPS-04")
    assert "XAP-RPT-GOV-04" in notes_of(p)


def test_reports_read_gold_only(cat):
    for p in processes(cat, "-EXM"):
        text = notes_of(p)
        assert "XAP-RPT-GLD-" in text, p["id"]
        assert not any(k in text for k in ("XAP-RPT-BRZ-", "XAP-RPT-SLV-", "XAP-RPT-MDS-")), p["id"]


def test_location_mdm_inputs_are_tbd(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-SLV-06")
    assert "open question 6" in p["notes"] and "shared" in p["notes"].lower()


def test_expected_counts(cat):
    counts = {a["id"]: len(a["processes"]) for a in cat["areas"]}
    assert counts == {"XAP-RPT-BRZ": 5, "XAP-RPT-SLV": 6, "XAP-RPT-MDS": 6, "XAP-RPT-GLD": 5,
                      "XAP-RPT-OPS": 5, "XAP-RPT-GOV": 6, "XAP-RPT-EXM": 9}


def test_ukg_keeps_its_oic_worker_feed(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-MDS-03")
    assert "XAP-UKG-WRK-01" in p["notes"] and "not a subscriber" in p["notes"]


def test_location_candidates_listed_but_inputs_still_tbd(cat):
    p = next(p for p in processes(cat) if p["id"] == "XAP-RPT-SLV-06")
    for source in ("Octave EAM", "POSSE", "Oracle", "Dynamics 365"):
        assert source in p["notes"], source
    assert "open question 6" in p["notes"] and "candidate" in p["notes"].lower()
