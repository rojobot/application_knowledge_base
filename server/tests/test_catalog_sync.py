from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db.base import Base
from server.db.models import CatalogGuide, Process, Question
from server.db.session import make_engine
from server.services.catalog_sync import sync_catalog

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def db():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_sync_loads_glg_and_gl(db):
    report = sync_catalog(db, ROOT, only=["glg"], questionnaires=["gl"])
    assert report.guides == 1 and report.processes > 0
    assert report.modules == 1 and report.questions > 0
    assert db.get(CatalogGuide, "GLG").name == "General Ledger"
    assert db.get(Process, "GLG-ENT-01").name == "Model the Enterprise and Ledger Structure"
    q = db.get(Question, "GLG-ENT-Q1")
    assert q.module_prefix == "GL" and q.process_code == "GLG-ENT"
    assert "GLG-ENT-01" in q.catalog_refs


def test_sync_is_idempotent(db):
    sync_catalog(db, ROOT, only=["glg"], questionnaires=["gl"])
    n_proc = db.scalar(select(func.count()).select_from(Process))
    n_q = db.scalar(select(func.count()).select_from(Question))
    sync_catalog(db, ROOT, only=["glg"], questionnaires=["gl"])
    assert db.scalar(select(func.count()).select_from(Process)) == n_proc
    assert db.scalar(select(func.count()).select_from(Question)) == n_q


def test_missing_questions_are_retired_not_deleted(db):
    sync_catalog(db, ROOT, only=["glg"], questionnaires=["gl"])
    db.add(Question(id="GLG-ENT-Q999", module_prefix="GL", text="gone"))
    db.commit()
    sync_catalog(db, ROOT, only=["glg"], questionnaires=["gl"])
    assert db.get(Question, "GLG-ENT-Q999").retired is True
    assert db.get(Question, "GLG-ENT-Q1").retired is False


def test_bad_files_are_skipped_and_reported(db, tmp_path):
    (tmp_path / "data" / "collected" / "catalog").mkdir(parents=True)
    (tmp_path / "data" / "collected" / "questionnaires").mkdir()
    (tmp_path / "data" / "collected" / "roles").mkdir()
    (tmp_path / "data" / "collected" / "roles" / "oracle_roles.yaml").write_text(
        (ROOT / "data" / "collected" / "roles" / "oracle_roles.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "data" / "collected" / "catalog" / "bad.yaml").write_text("not: a catalog", encoding="utf-8")
    (tmp_path / "data" / "collected" / "questionnaires" / "x_questions.yaml").write_text("prefix: X", encoding="utf-8")
    report = sync_catalog(db, tmp_path)
    assert report.guides == 0 and report.modules == 0
    assert any("bad.yaml" in s for s in report.skipped)
    assert any("x_questions.yaml" in s for s in report.skipped)
