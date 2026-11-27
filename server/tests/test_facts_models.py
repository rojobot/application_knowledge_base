import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.db.base import Base
from server.db.models import (Answer, AnswerHistory, Fact, FactOwnerAssignment, FactVersion,
                              Question, User)
from server.db.session import make_engine
from server.services.catalog_sync import sync_catalog

from .factories import add_fact, add_question

ROOT = Path(__file__).resolve().parents[2]


def test_question_reads_and_confirms_facts_roundtrip(mem_db):
    add_question(mem_db, reads=["business_units"], confirms=["accounting_calendar"])
    q = mem_db.get(Question, "ZZZ-A-Q1")
    assert q.reads_facts == ["business_units"] and q.confirms_facts == ["accounting_calendar"]


def test_fact_versions_are_unique_per_fact(mem_db):
    add_fact(mem_db, "k", versions=[("a", date(2026, 10, 1))])
    mem_db.add(FactVersion(fact_key="k", v=1, hash="deadbeef", value="a", confirmed_by="", date=date(2026, 10, 2)))
    with pytest.raises(IntegrityError):
        mem_db.flush()


def test_fact_check_constraints(mem_db):
    mem_db.add(Fact(key="bad", label="b", owner="GL", type="blob", status="Draft", value="x"))
    with pytest.raises(IntegrityError):
        mem_db.flush()
    mem_db.rollback()
    mem_db.add(Fact(key="bad2", label="b", owner="GL", type="text", status="Maybe", value="x"))
    with pytest.raises(IntegrityError):
        mem_db.flush()


def test_owner_assignment_and_answer_rows(mem_db):
    mem_db.add(User(username="ann", password_hash="h", role="editor"))
    mem_db.flush()
    uid = mem_db.scalar(select(User.id))
    mem_db.add(FactOwnerAssignment(user_id=uid, owner="GL"))
    add_question(mem_db)
    mem_db.add(Answer(question_id="ZZZ-A-Q1", answer="yes", evidence="", respondent="", answer_source="",
                      agrees_with_facts="", disagreement_detail="", carry_into_oracle="",
                      fact_versions_used="", facts_shown_stamp="", superseded_answer="",
                      version=1, updated_by="ann"))
    mem_db.add(AnswerHistory(question_id="ZZZ-A-Q1", version=1, changed_by="ann",
                             changes={"Answer": ["", "yes"]}))
    mem_db.commit()
    assert mem_db.get(Answer, "ZZZ-A-Q1").interview_date is None
    assert mem_db.get(FactOwnerAssignment, (uid, "GL")) is not None


def _tmp_root(tmp_path):
    shutil.copytree(ROOT / "local" / "generator", tmp_path / "local" / "generator",
                    ignore=shutil.ignore_patterns("__pycache__"))
    col = tmp_path / "data" / "collected"
    (col / "roles").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "collected" / "roles" / "oracle_roles.yaml", col / "roles" / "oracle_roles.yaml")
    (col / "catalog").mkdir()
    (col / "questionnaires").mkdir()
    return tmp_path


def test_sync_records_reads_facts_and_confirms_facts(mem_db, tmp_path):
    root = _tmp_root(tmp_path)
    (root / "data" / "collected" / "questionnaires" / "zz_questions.yaml").write_text(yaml.safe_dump({
        "prefix": "ZZ", "title": "Test", "version": "v1",
        "sections": [{"name": "S", "process": "ZZZ-A", "questions": [
            {"id": "ZZZ-A-Q1", "text": "Do you use {{fact:business_units}} and {{fact:accounting_calendar}}?",
             "confirms_facts": ["business_units"]},
            {"id": "ZZZ-A-Q2", "text": "No facts here"},
        ]}],
    }), encoding="utf-8")
    report = sync_catalog(mem_db, root)
    assert report.skipped == [] and report.questions == 2
    q1, q2 = mem_db.get(Question, "ZZZ-A-Q1"), mem_db.get(Question, "ZZZ-A-Q2")
    assert q1.reads_facts == ["accounting_calendar", "business_units"]
    assert q1.confirms_facts == ["business_units"]
    assert q2.reads_facts == [] and q2.confirms_facts == []
