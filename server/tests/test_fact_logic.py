import json
from pathlib import Path

import pytest
import yaml

from server.services import fact_logic as fl
from server.services.generator_bridge import load_generator_module

ROOT = Path(__file__).resolve().parents[2]
GEN = load_generator_module(ROOT, "facts")

FACTS = {
    "business_units": {"label": "BUs", "owner": "GL", "type": "list", "status": "Confirmed",
                       "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"]},
    "accounting_calendar": {"label": "Cal", "owner": "GL", "type": "text", "status": "Draft",
                            "value": "13 periods"},
    "grants_use": {"label": "Grants", "owner": "Finance", "type": "text", "status": "Confirmed",
                   "value": "Uses grants (edited since confirmation)"},
    "retired_one": {"label": "Old", "owner": "HR", "type": "text", "status": "Retired", "value": "x"},
}


def _state():
    return {
        "business_units": {"versions": [
            {"v": 1, "hash": GEN.vhash(["CLIENT_BU", "CLIENT_HOUSING_BU"]), "value": ["CLIENT_BU", "CLIENT_HOUSING_BU"],
             "date": "2026-10-01", "confirmed_by": "GL"}]},
        "grants_use": {"versions": [
            {"v": 1, "hash": GEN.vhash("Uses grants"), "value": "Uses grants",
             "date": "2026-10-02", "confirmed_by": "Finance"}]},
    }


@pytest.fixture
def pair(tmp_path):
    (tmp_path / "f.yaml").write_text(yaml.safe_dump({"facts": FACTS}, sort_keys=False), encoding="utf-8")
    (tmp_path / "s.json").write_text(json.dumps(_state()), encoding="utf-8")
    gen = GEN.Facts(tmp_path / "f.yaml", tmp_path / "s.json")
    state = _state()
    views = {
        k: fl.FactView(
            key=k, owner=f["owner"], status=f["status"], value=f["value"],
            versions=tuple(fl.FactVersionView(v=x["v"], hash=x["hash"], value=x["value"],
                                              confirmed_by=x["confirmed_by"], date=x["date"])
                           for x in state.get(k, {}).get("versions", [])))
        for k, f in FACTS.items()
    }
    return gen, views


def test_vhash_matches_generator():
    for value in (["a", " b "], "text ", 5):
        assert fl.vhash(value) == GEN.vhash(value)


def test_placeholder_keys():
    text = "Use {{fact:business_units}} and {{fact:business_units}} and {{fact:accounting_calendar}}"
    assert fl.placeholder_keys(text) == ["accounting_calendar", "business_units"]


@pytest.mark.parametrize("keys", [
    ["business_units"], ["accounting_calendar"], ["grants_use"],
    ["grants_use", "business_units", "accounting_calendar"], [],
])
def test_stamp_matches_generator(pair, keys):
    gen, views = pair
    assert fl.stamp(views, keys) == gen.stamp(keys)


def test_stamp_labels(pair):
    _, views = pair
    stamp = fl.stamp(views, ["business_units", "accounting_calendar", "grants_use"])
    assert "business_units@v1#" in stamp
    assert "accounting_calendar@draft#" in stamp
    assert "grants_use@draft#" in stamp  # value changed after the last confirmation


def test_unknown_key_is_skipped_when_stamping(pair):
    _, views = pair
    assert fl.stamp(views, ["no_such_fact"]) == ""


@pytest.mark.parametrize("stamp", [
    "business_units@v1#00000000",                       # stale: hash differs from confirmed v1
    "business_units@draft#" + GEN.vhash(["CLIENT_BU", "CLIENT_HOUSING_BU"]),  # same hash as confirmed: fine
    "accounting_calendar@draft#deadbeef",               # never confirmed: never stale
    "grants_use@draft#00000000; business_units@v1#00000000",
    "garbage",
    "",
])
def test_stale_reasons_match_generator(pair, stamp):
    gen, views = pair
    assert fl.stale_reasons(views, stamp) == gen.stale_reasons(stamp)


def test_stale_reason_text_names_the_version_and_owner(pair):
    _, views = pair
    reasons = fl.stale_reasons(views, "business_units@draft#00000000")
    assert reasons == ["business_units confirmed as v1 by GL on 2026-10-01 (answer given against draft)"]


@pytest.mark.parametrize("key", list(FACTS))
@pytest.mark.parametrize("audience", ["business", "analyst"])
def test_display_matches_generator(pair, key, audience):
    gen, views = pair
    assert fl.display(views[key], audience) == gen.display(key, audience)
