import sys
from pathlib import Path

import pytest

from server.services.answer_rules import (ATTR_TO_FIELD, CHOICES, FIELDS, AnswerValidationError,
                                          validate_updates)

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ for viewer_import
from viewer_import import load_viewer_server  # noqa: E402


def test_rules_match_the_viewer():
    viewer = load_viewer_server()
    limits = {name: limit for name, (_attr, limit) in FIELDS.items()}
    assert limits == dict(viewer.ANSWER_FIELDS)
    assert {k: set(v) for k, v in CHOICES.items()} == {k: set(v) for k, v in viewer.ANSWER_CHOICES.items()}


def test_enums_match_the_generator_lists():
    import answers  # generator/answers.py; on sys.path once viewer/server.py has been imported

    load_viewer_server()
    for field, allowed in answers.LISTS.items():
        assert CHOICES[field] - {""} == set(allowed)


def test_valid_updates_map_to_attributes():
    values, restamp = validate_updates({"Answer": "yes", "Interview Date": "2026-10-06",
                                        "Answer Source": "BA", "Re-stamp?": "Yes"})
    assert values["answer"] == "yes"
    assert str(values["interview_date"]) == "2026-10-06"
    assert values["answer_source"] == "BA" and restamp is True
    assert "Re-stamp?" not in ATTR_TO_FIELD.values()


def test_empty_string_clears_a_field():
    values, _ = validate_updates({"Interview Date": "", "Respondent": ""})
    assert values == {"interview_date": None, "respondent": ""}


@pytest.mark.parametrize("updates, message", [
    ({}, "at least one"),
    ("nope", "at least one"),
    ({"Answer Status": "x"}, "Unsupported answer fields"),
    ({"Answer": 5}, "must be text"),
    ({"Answer": "x" * 50001}, "50000 character limit"),
    ({"Interview Date": "06/10/2026"}, "YYYY-MM-DD"),
    ({"Answer Source": "Robot"}, "unsupported value"),
    ({"Agrees with Fact(s)?": "Maybe"}, "unsupported value"),
    ({"Carry into Oracle?": "Sure"}, "unsupported value"),
    ({"Re-stamp?": "No"}, "unsupported value"),
])
def test_invalid_updates_are_rejected(updates, message):
    with pytest.raises(AnswerValidationError, match=message):
        validate_updates(updates)
