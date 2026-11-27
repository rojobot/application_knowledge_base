from datetime import date

import pytest
from sqlalchemy import select

from server.db.models import Answer, AnswerHistory, AuditLog, Fact, FactVersion
from server.services.answers import (AnswerNotFound, AnswerRetired, VersionConflict, get_answer,
                                     list_answers, save_answer)
from server.services.fact_logic import norm, vhash

from .factories import add_fact, add_question

D1, D2 = date(2026, 10, 1), date(2026, 10, 3)


def _seed(db, *, fact_status="Draft", versions=()):
    add_fact(db, "business_units", value=["CLIENT_BU", "CLIENT_HOUSING_BU"], status=fact_status, type="list",
             versions=versions)
    add_question(db, "ZZZ-A-Q1", reads=["business_units"])
    add_question(db, "ZZZ-A-Q2")
    db.commit()


def test_unanswered_question_has_version_zero(mem_db):
    _seed(mem_db)
    view = get_answer(mem_db, "ZZZ-A-Q1")
    assert view["version"] == 0 and view["status"] == "Unanswered"
    assert view["fields"]["Answer"] == "" and view["history"] == []


def test_first_save_stamps_the_facts_shown(mem_db):
    _seed(mem_db)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes", "Respondent": "Bob"}, 0)
    assert view["version"] == 1 and view["status"] == "Captured"
    row = mem_db.get(Answer, "ZZZ-A-Q1")
    assert row.fact_versions_used == f"business_units@draft#{vhash(['CLIENT_BU', 'CLIENT_HOUSING_BU'])}"
    assert row.facts_shown_stamp == row.fact_versions_used
    assert row.updated_by == "ann"


def test_editing_a_draft_fact_does_not_make_answers_stale(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    mem_db.get(Fact, "business_units").value = ["CLIENT_BU", "NEW"]
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Captured"


def test_confirming_the_same_value_does_not_make_answers_stale(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.status = "Confirmed"
    mem_db.add(FactVersion(fact_key="business_units", v=1, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Captured"


def test_confirming_a_changed_value_makes_only_dependent_answers_stale(mem_db):
    _seed(mem_db, fact_status="Confirmed", versions=[(["CLIENT_BU", "CLIENT_HOUSING_BU"], D1)])
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    save_answer(mem_db, "ann", "ZZZ-A-Q2", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.value = ["CLIENT_BU", "CLIENT_HOUSING_BU", "RMRCH"]
    mem_db.add(FactVersion(fact_key="business_units", v=2, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    stale = get_answer(mem_db, "ZZZ-A-Q1")
    assert stale["status"] == "Stale"
    assert "business_units confirmed as v2" in stale["stale_reason"]
    assert get_answer(mem_db, "ZZZ-A-Q2")["status"] == "Captured"  # reads no facts: never stale


def test_restamp_clears_stale_and_flag_is_not_stored(mem_db):
    _seed(mem_db, fact_status="Confirmed", versions=[(["CLIENT_BU", "CLIENT_HOUSING_BU"], D1)])
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    fact = mem_db.get(Fact, "business_units")
    fact.value = ["CLIENT_BU"]
    mem_db.add(FactVersion(fact_key="business_units", v=2, hash=vhash(fact.value),
                           value=norm(fact.value), confirmed_by="GL", date=D2))
    mem_db.commit()
    assert get_answer(mem_db, "ZZZ-A-Q1")["status"] == "Stale"
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Re-stamp?": "Yes"}, 1)
    assert view["status"] == "Captured" and view["version"] == 2
    assert "Re-stamp?" not in view["fields"]


def test_version_conflict(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    with pytest.raises(VersionConflict) as err:
        save_answer(mem_db, "bob", "ZZZ-A-Q1", {"Answer": "No"}, 0)
    assert err.value.current == 1
    assert mem_db.get(Answer, "ZZZ-A-Q1").answer == "Yes"


def test_history_records_old_and_new_values(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    save_answer(mem_db, "bob", "ZZZ-A-Q1", {"Answer": "No", "Interview Date": "2026-10-06"}, 1)
    history = get_answer(mem_db, "ZZZ-A-Q1")["history"]
    assert [h["version"] for h in history] == [2, 1]
    assert history[0]["changed_by"] == "bob"
    assert history[0]["changes"]["Answer"] == ["Yes", "No"]
    assert history[0]["changes"]["Interview Date"] == ["", "2026-10-06"]


def test_saving_nothing_new_does_not_bump_the_version(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 1)
    assert view["version"] == 1
    assert len(list(mem_db.scalars(select(AnswerHistory)))) == 1


def test_empty_first_save_creates_no_row(mem_db):
    _seed(mem_db)
    view = save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Respondent": ""}, 0)
    assert view["version"] == 0 and mem_db.get(Answer, "ZZZ-A-Q1") is None


def test_unknown_and_retired_questions(mem_db):
    _seed(mem_db)
    add_question(mem_db, "ZZZ-A-Q9", retired=True)
    mem_db.commit()
    with pytest.raises(AnswerNotFound):
        save_answer(mem_db, "ann", "NOPE-Q1", {"Answer": "x"}, 0)
    with pytest.raises(AnswerRetired):
        save_answer(mem_db, "ann", "ZZZ-A-Q9", {"Answer": "x"}, 0)


def test_save_writes_answer_history_and_audit_atomically(mem_db, monkeypatch):
    _seed(mem_db)

    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr("server.services.answers.record", boom)
    with pytest.raises(RuntimeError):
        save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    mem_db.rollback()
    assert mem_db.get(Answer, "ZZZ-A-Q1") is None
    assert list(mem_db.scalars(select(AnswerHistory))) == []
    assert list(mem_db.scalars(select(AuditLog))) == []


def test_successful_save_writes_one_audit_row(mem_db):
    _seed(mem_db)
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    rows = list(mem_db.scalars(select(AuditLog)))
    assert [(r.actor, r.action) for r in rows] == [("ann", "answer_saved")]


def test_list_answers_returns_every_active_question_with_status(mem_db):
    _seed(mem_db)
    add_question(mem_db, "ZZZ-A-Q9", retired=True)
    mem_db.commit()
    save_answer(mem_db, "ann", "ZZZ-A-Q1", {"Answer": "Yes"}, 0)
    rows = list_answers(mem_db, "ZZ")
    assert [(r["question_id"], r["status"]) for r in rows] == [
        ("ZZZ-A-Q1", "Captured"), ("ZZZ-A-Q2", "Unanswered")]
    assert list_answers(mem_db, "NOPE") == []
